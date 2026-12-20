"""Alert triage routes (Task J-4b2).

Registers ``GET /alerts`` and ``PATCH /alerts/{alert_id}/triage`` on ``ctx.app``.
Handler bodies are verbatim from the original ``create_app`` closures; only the
unpacking preamble (binding shared state + the ``get_query_service`` /
``get_session_username`` helpers from :class:`RouteContext`) is new.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.payloads import _alert_detail_rows, _isoformat, _notify_all_webhooks
from mori_soc.api.routes.context import RouteContext
from mori_soc.api.schemas import TriageBody
from mori_soc.services.metrics import z_times


def register_alerts(ctx: RouteContext) -> None:
    app = ctx.app
    get_query_service = ctx.get_query_service
    triage_store = ctx.triage_store
    webhooks = ctx.webhooks
    sessions = ctx.sessions
    _get_session_username = ctx.get_session_username
    _persist_triage = ctx.persist_triage
    _zabbix_writeback_comment = ctx.zabbix_writeback_comment
    _zabbix_writeback_suppress = ctx.zabbix_writeback_suppress

    def _find_alert(alert_id: str) -> Any:
        store = get_query_service().store
        return next((a for a in store.alerts if a.alert_id == alert_id), None)

    def _require_writeback_actor(request: Request) -> str:
        """Suppress/unsuppress 는 실운영 억제라 admin·security 전용."""
        if ctx.auth_enabled:
            token = request.cookies.get("mori_session", "")
            sess = sessions.get(token) if sessions else None
            role = sess.get("role") if sess else None
            if role not in {"admin", "security"}:
                raise HTTPException(status_code=403, detail="Zabbix suppress는 admin·security 전용입니다.")
        return _get_session_username(request) or "unknown"

    @app.get("/alerts", tags=["Alerts"])
    def alerts_list(request: Request, days: int = 7) -> dict[str, Any]:
        ctx.require_tab(request, "triage", detail="경보 목록은 분류 탭 권한이 있는 사용자만 볼 수 있습니다.")
        # 분류 화면은 30초마다 다시 부른다 — 전체 이력이 아니라 최근 N일(기본 7, 최대 90)과
        # 아직 검토 중인 알림, 원천(Zabbix)에서 아직 열린 문제만 보낸다(수만 건이 쌓여도 응답 크기가 일정).
        # code_review 는 통제 카탈로그/코드리뷰 증적에서 다루는 정적 코드 결함이라
        # 운영 경보(Zabbix·Wazuh 등) 중심의 Alert Triage 에는 노출하지 않는다.
        # 모집단·버킷·건수는 지표 스냅샷(triage_view) — 화면은 counts 와 행의 triage_bucket 을 그대로 쓴다(J-07).
        snap = ctx.metric_snapshot()
        view = snap.triage_view(days)
        hostnames = {host.host_id: host.hostname for host in snap.store.hosts}
        rows = _alert_detail_rows(view["alerts"], hostnames)
        for row in rows:
            row["triage"] = z_times(triage_store.get(row["alert_id"], {"status": "pending"}))
            row["triage_bucket"] = view["bucket_of"][row["alert_id"]]
        return {"alerts": rows, "total": len(rows), "counts": view["counts"]}

    @app.patch("/alerts/{alert_id}/triage", tags=["Alerts"])
    def alert_triage_update(alert_id: str, body: TriageBody, request: Request) -> dict[str, Any]:
        payload = body.as_payload()
        ctx.require_tab(request, "triage", detail="알림 분류는 분류 탭 권한이 있는 사용자만 할 수 있습니다.")
        status = payload.get("status", "")
        valid_statuses = {"pending", "reviewing", "resolved"}
        if status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"status must be one of: {', '.join(sorted(valid_statuses))}")
        entry = triage_store.setdefault(alert_id, {})
        prev_status = entry.get("status", "pending")
        entry["status"] = status
        entry["analyst"] = payload.get("analyst", "")
        entry["note"] = payload.get("note", entry.get("note", ""))
        entry["updated_at"] = _isoformat(datetime.now(tz=timezone.utc))
        # 변경자: 세션 사용자(본문 actor 위조 차단 — Zabbix ack 코멘트에도 남는다), 인증 off 면 본문값
        changed_by = ctx.actor(request, payload.get("actor"))
        entry["changed_by"] = changed_by
        # history: 상태 변경 이력
        history = entry.setdefault("history", [])
        history.append({
            "from_status": prev_status,
            "to_status": status,
            "analyst": entry["analyst"],
            "note": entry["note"],
            "changed_by": changed_by,
            "changed_at": entry["updated_at"],
        })
        _persist_triage(alert_id)
        # 처리 이력(ui_triage_state)은 고칠 수 있는 표다 — 누가 무엇을 바꿨는지는 해시체인 원장에도 남긴다.
        if ctx.log_action:
            assignee = f" 담당={entry['analyst']}" if entry["analyst"] else ""
            ctx.log_action(changed_by, "TRIAGE_UPDATE", f"{alert_id}: {prev_status}→{status}{assignee}")

        # Alert 객체는 Zabbix write-back(모든 상태)과 Slack 알림(reviewing/resolved)이
        # 공유한다 — 둘 중 하나라도 필요하면 한 번만 조회한다.
        need_slack = status in {"reviewing", "resolved"} and bool(webhooks)
        alert_obj = None
        if _zabbix_writeback_comment is not None or need_slack:
            store = get_query_service().store
            alert_obj = next((a for a in store.alerts if a.alert_id == alert_id), None)

        # Zabbix write-back (Level 1 comment / Level 2 ack) — 활성화 시에만, 실패해도 triage 응답 유지.
        # payload의 zabbix_ack(bool)로 상태와 무관하게 ack 강제/해제(프론트 버튼용). 없으면 상태 기반.
        if alert_obj is not None and _zabbix_writeback_comment is not None:
            raw_ack = payload.get("zabbix_ack")
            explicit_ack = bool(raw_ack) if isinstance(raw_ack, bool) else None
            _zabbix_writeback_comment(alert_obj, entry, changed_by, explicit_ack)

        # Slack 알림: reviewing/resolved 전환 시
        if need_slack and alert_obj is not None:
            label = {"reviewing": "검토중", "resolved": "조치예정/완료"}.get(status, status)
            msg = f":mag: [MORI Triage] `{alert_id}` → *{label}*\n*Alert:* {alert_obj.message}\n*담당자:* {entry['analyst'] or 'unknown'}"
            _notify_all_webhooks(webhooks, msg)
        return {"alert_id": alert_id, "triage": entry}

    # ── Zabbix suppress/unsuppress (Level 3) ──────────────────────────────────
    # 명시적 예외 승인/철회 액션 — triage 와 분리, admin·security 전용.
    # MORI_ZABBIX_WRITEBACK_MODE=suppress 로 켜졌을 때만 실제 반영된다.
    def _resolve_suppress_target(alert_id: str, request: Request) -> Any:
        actor = _require_writeback_actor(request)
        if _zabbix_writeback_suppress is None:
            raise HTTPException(status_code=503, detail="Zabbix write-back이 구성되지 않았습니다.")
        alert_obj = _find_alert(alert_id)
        if alert_obj is None:
            raise HTTPException(status_code=404, detail="alert not found")
        return actor, alert_obj

    def _finish_suppress(alert_id: str, result: dict[str, Any]) -> dict[str, Any]:
        if not result.get("enabled"):
            raise HTTPException(status_code=409, detail=result.get("error", "suppress write-back not enabled"))
        if not result.get("ok"):
            raise HTTPException(status_code=502, detail=result.get("error", "Zabbix suppress failed"))
        return {"alert_id": alert_id, **result}

    @app.post("/alerts/{alert_id}/zabbix/suppress", tags=["Alerts"])
    def alert_zabbix_suppress(alert_id: str, request: Request, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        """Zabbix problem event 억제(예외 승인). minutes 미지정/0 → 무기한. admin·security."""
        actor, alert_obj = _resolve_suppress_target(alert_id, request)
        body = payload or {}
        minutes = body.get("minutes")
        until = 0
        if isinstance(minutes, (int, float)) and not isinstance(minutes, bool) and minutes > 0:
            until = int(datetime.now(tz=timezone.utc).timestamp()) + int(minutes) * 60
        reason = str(body.get("reason", "")).strip()
        result = _zabbix_writeback_suppress(alert_obj, until=until, reason=reason, acting_user=actor)
        return _finish_suppress(alert_id, result)

    @app.post("/alerts/{alert_id}/zabbix/unsuppress", tags=["Alerts"])
    def alert_zabbix_unsuppress(alert_id: str, request: Request, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        """Zabbix problem event 억제 해제(예외 철회). admin·security."""
        actor, alert_obj = _resolve_suppress_target(alert_id, request)
        reason = str((payload or {}).get("reason", "")).strip()
        result = _zabbix_writeback_suppress(alert_obj, until=0, reason=reason, acting_user=actor, unsuppress=True)
        return _finish_suppress(alert_id, result)


__all__ = ["register_alerts"]
