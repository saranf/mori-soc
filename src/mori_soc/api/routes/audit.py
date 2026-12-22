"""Audit-log routes (Task J-4b12).

Registers the user-action audit log (read/append), the asset-change audit log
(read), and the **unified activity log** (read, searchable) endpoints on
``ctx.app``. The unified log aggregates every history/audit source in MORI into
one normalized, searchable feed for the admin "Audit·Logs" tab.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.routes.context import LOG_VIEW, RouteContext
from mori_soc.services.evidence import is_reference_record, is_void_record

# action_audit_log 액션 중 인증(로그인) 계열 — 통합 로그에서 별도 분류로 표시.
_LOGIN_ACTIONS = {"LOGIN", "LOGIN_FAIL", "LOGIN_LOCKED", "LOGOUT"}
# 원장에도 남기지만 통합 로그에서는 원래 출처(처리 이력 · 인시던트 이력)로 이미 보이는 액션 — 두 번 나오지 않게 뺀다.
_LEDGER_MIRROR_PREFIXES = ("TRIAGE_", "INCIDENT_")
# POST /admin/action-audit-log 로 프런트가 남길 수 있는 UI 이벤트(console.js·dashboard.js logUserAction).
_CLIENT_AUDIT_ACTIONS = frozenset({"TAB_SWITCH", "QUERY", "INTERPRET"})

# 통합 로그가 노출하는 분류(프런트 select 와 동일 토큰).
_LOG_CATEGORIES = [
    "login", "action", "asset", "vuln", "triage",
    "incident", "evidence", "account", "control_evidence",
]



def register_audit(ctx: RouteContext) -> None:
    app = ctx.app
    action_audit_log = ctx.action_audit_log
    asset_audit_log = ctx.asset_audit_log
    sessions = ctx.sessions
    _log_action = ctx.log_action
    # 열람은 admin·security·auditor(LOG_VIEW). 예전엔 로그인만 하면 누구나 감사 로그를 읽을 수 있었다 (#redesign-georu 7단계)
    _audit_view = [ctx.role_dep(LOG_VIEW, "감사 로그는 admin·security·auditor 전용입니다.")]
    _unified_view = [ctx.role_dep(LOG_VIEW, "통합 로그는 admin·security·auditor 전용입니다.")]

    @app.get("/admin/action-audit-log", tags=["Admin"], dependencies=_audit_view)
    def get_action_audit_log(limit: int = 500, username: str = "") -> dict[str, Any]:
        """사용자 행동 감사 로그 조회 (최신순). ?username=xxx 로 필터 가능. admin·security·auditor 전용."""
        logs = list(reversed(action_audit_log))
        if username:
            logs = [e for e in logs if e["username"] == username]
        # scope: 이 total 은 메모리에 둔 최근 창(≤2000건)의 수 — 체인 검증 건수(/admin/audit-log/verify.count)와 다른 모집단
        return {"logs": logs[:limit], "total": len(logs), "scope": "memory_window"}

    @app.post("/admin/action-audit-log", tags=["Admin"])
    def record_action_audit(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """프런트엔드에서 탭 전환·쿼리 실행 등을 기록할 때 호출."""
        # request 를 Request 로 받아야 FastAPI 가 넣어 준다 — Any 이면 늘 None 이라 행위자가 모두 'anonymous' 로 남았다
        uname = ctx.session_username(request) or "anonymous"
        action = str(payload.get("action", ""))
        # 클라이언트가 쓸 수 있는 건 UI 이벤트뿐 — 서버 행위(LDAP_USER_ADD 등) 위장 기록을 막는다.
        if action not in _CLIENT_AUDIT_ACTIONS:
            raise HTTPException(status_code=400, detail=f"action must be one of {sorted(_CLIENT_AUDIT_ACTIONS)}")
        detail = str(payload.get("detail", ""))[:500]
        _log_action(uname, action, detail)
        return {"ok": True}

    @app.get("/admin/audit-log", tags=["Assets"], dependencies=_audit_view)
    def audit_log_list(hostname: str = "", field: str = "") -> Any:
        """자산 담당자/카테고리 변경 이력 조회. admin·security·auditor 전용."""
        # 전체 이력은 DB 정본에서(메모리 사본은 최근 2000건만 유지).
        full = ctx.state_repo.load_asset_audit_log() if ctx.state_repo is not None else asset_audit_log
        result = list(reversed(full))  # 최신 순
        if hostname:
            result = [r for r in result if r["hostname"] == hostname]
        if field:
            result = [r for r in result if r["field"] == field]
        return {"audit_log": result, "total": len(result)}

    # ── 통합 이력 로그 (검색 가능) ────────────────────────────────────────────
    @app.get("/admin/audit-log/verify", tags=["Assets"], dependencies=_unified_view)
    def audit_log_verify() -> dict[str, Any]:
        """행동 감사로그 hash chain 무결성 검증(#20 변조 감지). admin·security·auditor 전용.

        DB 영속 로그가 있으면 그 전체 체인을, 없으면 인메모리 최근 창을 검증한다.
        """
        from mori_soc.api.server import verify_audit_chain
        limit = 100000
        entries = action_audit_log
        source = "memory"
        repo = getattr(ctx, "state_repo", None)
        if repo is not None:
            try:
                persisted = repo.load_audit_events(limit=limit)
                if persisted:
                    entries, source = persisted, "db"
            except Exception:
                pass
        # DB 전체를 불러왔으면(limit 미만) 첫 항목이 GENESIS·seq 1 이어야 한다(가장 오래된 행 삭제 감지).
        full = source == "db" and len(entries) < limit
        result = verify_audit_chain(entries, full=full)
        result["source"] = source
        result["full"] = full   # False = 최근 창만 검증(체인 시작점 미확인)
        # 영속 실패로 아직 체인에 못 들어간 항목 수 — 0 이 아니면 DB 장애로 기록이 보류 중이다.
        result["unpersisted"] = len(getattr(app.state, "audit_pending", None) or [])
        # 검증 대상은 행동 감사로그(hash chain) 뿐 — 통합 이력(여러 저장소 조회)은 체인 대상이 아니다(B4)
        result["scope"] = "action_audit"
        return result

    def _ev(ts, actor, category, action, target, detail, source) -> dict[str, Any]:
        return {
            "ts": str(ts or ""), "actor": str(actor or ""), "category": category,
            "action": str(action or ""), "target": str(target or ""),
            "detail": str(detail or ""), "source": source,
        }

    def _collect_events() -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []

        # 1) 사용자 행동 + 로그인/로그아웃 (인메모리 action_audit_log)
        for e in action_audit_log:
            act = str(e.get("action", ""))
            if act.startswith(_LEDGER_MIRROR_PREFIXES):
                continue
            cat = "login" if act in _LOGIN_ACTIONS else "action"
            events.append(_ev(e.get("ts"), e.get("username"), cat, act, "", e.get("detail"), "action"))

        # 2) 자산/취약점 변경 이력 (vuln_* 필드는 취약점 분류로)
        for r in asset_audit_log:
            field = str(r.get("field", ""))
            cat = "vuln" if field.startswith("vuln_") else "asset"
            detail = f"{field}: {r.get('old_value') or '-'} → {r.get('new_value') or '-'}"
            events.append(_ev(r.get("changed_at"), r.get("changed_by"), cat, "변경", r.get("hostname"), detail, "asset"))

        # 3) 트리아지 상태 변경 이력 (alert 별 history[])
        for alert_id, entry in (ctx.triage_store or {}).items():
            for h in (entry.get("history") or []):
                action = f"{h.get('from_status', '')}→{h.get('to_status', '')}"
                events.append(_ev(h.get("changed_at"), h.get("changed_by"), "triage", action, alert_id, h.get("note"), "triage"))

        # 4) 인시던트 변경 이력 + 노트
        for inc in (ctx.incidents or {}).values():
            title = inc.get("title") or inc.get("incident_id") or ""
            for h in (inc.get("history") or []):
                bits = [f"{k}={v}" for k, v in h.items() if k not in ("event", "analyst", "changed_at")]
                events.append(_ev(h.get("changed_at"), h.get("analyst"), "incident", h.get("event"), title, ", ".join(bits), "incident"))
            for n in (inc.get("notes") or []):
                events.append(_ev(n.get("created_at"), n.get("analyst"), "incident", "note", title, n.get("text"), "incident"))

        # 5) 증적 이벤트 (CSOP diff + Zabbix write-back) — 영속 스토어 직접 조회
        try:
            evs = ctx.state_repo.load_evidence_events(limit=2000) if ctx.state_repo else []
        except Exception:
            evs = []
        for x in evs or []:
            if not isinstance(x, dict):
                continue
            envp = x.get("envelope") if isinstance(x.get("envelope"), dict) else {}
            events.append(_ev(
                x.get("received_at"), envp.get("requested_by"), "evidence",
                x.get("delta_type"), x.get("host_id") or x.get("cve"),
                x.get("summary"), x.get("source") or "evidence",
            ))

        # 6) 계정/sudo 승인 대장
        for a in (ctx.account_approvals or {}).values():
            target = f"{a.get('username', '')}@{a.get('host_key') or a.get('scope') or ''}"
            events.append(_ev(a.get("created_at"), a.get("approver"), "account", f"승인 {a.get('kind', '')}", target, a.get("reason"), "account"))

        # 7) 통제 증적(수기/자동 스냅샷)
        for c in (ctx.control_evidence or {}).values():
            ts = c.get("created_at") or c.get("collected_at")
            actor = c.get("created_by") or c.get("collected_by")
            events.append(_ev(ts, actor, "control_evidence", f"증적 {'void' if is_void_record(c) else 'reference' if is_reference_record(c) else c.get('source', '')}", c.get("control_id"), c.get("title"), "control_evidence"))

        return events

    @app.get("/admin/logs", tags=["Admin"], dependencies=_unified_view)
    def unified_logs(
        q: str = "",
        category: str = "",
        date_from: str = "",
        date_to: str = "",
        limit: int = 1000,
    ) -> dict[str, Any]:
        """모든 이력·감사 소스를 정규화해 한 피드로 통합 조회(최신순, 검색 가능).

        - q         : 행위자/액션/대상/상세/분류/소스 전체에 대한 부분일치(대소문자 무시)
        - category  : login|action|asset|vuln|triage|incident|evidence|account|control_evidence
        - date_from : ISO date/datetime 이상 (포함)
        - date_to   : ISO date/datetime 이하 (그날 포함)
        admin·security·auditor 전용.
        """
        events = _collect_events()
        if category:
            events = [e for e in events if e["category"] == category]
        if date_from:
            events = [e for e in events if e["ts"] >= date_from]
        if date_to:
            # date_to 가 날짜만이면 그날 전체 포함되도록 '~'(> 'T', 숫자) 로 상한 확장
            upper = date_to + "~"
            events = [e for e in events if e["ts"] <= upper]
        if q:
            ql = q.lower()
            events = [
                e for e in events
                if ql in f"{e['actor']} {e['action']} {e['target']} {e['detail']} {e['category']} {e['source']}".lower()
            ]
        events.sort(key=lambda e: e["ts"], reverse=True)
        total = len(events)
        # scope: total 은 출처별 최근 창을 합친 수(DB 전체 건수가 아니다) — 체인 검증 건수와 비교하지 않는다(D-20 · I10)
        return {"logs": events[: max(0, limit)], "total": total, "categories": _LOG_CATEGORIES,
                "scope": "unified_window"}


__all__ = ["register_audit"]
