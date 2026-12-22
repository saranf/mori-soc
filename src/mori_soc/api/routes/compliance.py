"""Compliance routes (Task J-4b8).

Registers the PDCA / crosscheck / evidence-report endpoints on ``ctx.app``.
Handler bodies are verbatim from the original ``create_app`` closures; only the
unpacking preamble (binding shared stores + the ``get_query_service`` helper from
:class:`RouteContext`) is new.
"""
from __future__ import annotations

import logging
import os
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse

from mori_soc.api.http_helpers import pdf_response, require_format
from mori_soc.api.payloads import (
    _isoformat,
    build_crosscheck_payload,
    build_pdca_payload,
)
from mori_soc.api.routes.context import RouteContext
from mori_soc.api.schemas import EvidenceVoidBody
from mori_soc.services.control_catalog import (
    SOURCE_CONNECTED,
    SOURCE_ERROR,
    SOURCE_NOT_COLLECTED,
    source_metric,
)
from mori_soc.services.csv_export import (
    csv_streaming_response,
    csv_text_response,
    safe_writer,
)
from mori_soc.services.evidence import classify_as_reference
from mori_soc.services.evidence_approval import (
    canonical_evidence_json,
    evidence_set,
    evidence_set_hash,
    verify_approval_snapshot,
)
from mori_soc.services.evidence_approval import (
    current_approval_status as _current_approval_status,
)
from mori_soc.services.metrics import (
    MetricSnapshot,
    account_governance,
    counts_as_evidence,
    source_rows,
    to_z,
    z_times,
)
from mori_soc.services.reports import (
    REPORT_TYPES,
    build_risk_register_report,
    generate_report,
    report_to_csv,
    report_to_pdf,
)
from mori_soc.util import file_stamp, to_utf8_bom
from mori_soc.util import now_iso as _now_iso

logger = logging.getLogger("mori_soc.api.compliance")

# M2-7: 통제 이행 상태 허용값 (ISMS-P 자율점검 관점)
_CONTROL_STATUSES = {"미정", "이행", "부분이행", "미이행", "해당없음"}

# M2-8: 법령 NLP 임포트용 Claude API 키를 어드민이 저장하는 ui_settings 키.
# env(MORI_ANTHROPIC_API_KEY/ANTHROPIC_API_KEY) 가 있으면 그게 우선한다.
ANTHROPIC_KEY_SETTING = "anthropic_api_key"



# ── 증적 정직성(B3) ─────────────────────────────────────────────────────────────
# 증적 소스가 없거나 draft 인 통제(예: 1.1.1 경영진 참여)에 호스트 목록 스냅샷을 찍으면, 관리 통제가
# 서버 목록만으로 '증적 있음'이 된다. 일괄 스냅샷은 이런 통제를 건너뛰고(scope 와 무관), 이미 생긴
# 기록은 지우지 않고 classification="reference"(참고 기록)로 재분류해 증적 집계에서 뺀다. 원본 기록
# (source·reference)과 content_hash 는 건드리지 않는다(BUG-01 — 판정은 services.evidence 단일 헬퍼).
def snapshot_eligible(control: dict[str, Any]) -> bool:
    """일괄 스냅샷 대상 — 증적 소스가 있고 draft 가 아닌 통제만."""
    return bool(control.get("evidence_sources")) and str(control.get("status") or "").lower() != "draft"


def bulk_snapshot_targets(catalog: dict[str, Any]) -> list[str]:
    return [str(c["id"]) for c in catalog.get("controls", []) if c.get("id") and snapshot_eligible(c)]


def unmapped_snapshot_records(evidence: dict[str, dict[str, Any]], catalog: dict[str, Any]) -> list[dict[str, Any]]:
    """증적 소스 없는·draft 통제에 찍힌 자동 스냅샷(source=auto) — 재분류 대상."""
    by_id = {str(c.get("id")): c for c in catalog.get("controls", []) if c.get("id")}
    out = []
    for rec in evidence.values():
        if str(rec.get("source") or "") != "auto" or not counts_as_evidence(rec):
            continue  # 이미 참고 기록이면 다시 잡지 않는다(멱등)
        ctrl = by_id.get(str(rec.get("control_id") or ""))
        if ctrl is None or not snapshot_eligible(ctrl):
            out.append(rec)
    return sorted(out, key=lambda r: (str(r.get("control_id")), str(r.get("created_at"))))

def register_compliance(ctx: RouteContext) -> None:
    app = ctx.app
    get_query_service = ctx.get_query_service
    vuln_actions = ctx.vuln_actions
    asset_owners = ctx.asset_owners
    triage_store = ctx.triage_store
    sessions = ctx.sessions

    def _evidence_role(request: Request) -> str | None:
        # 공용 RouteContext.session_role 로 위임(쿠키→세션→role 파싱 단일화, 공통화 C3).
        return ctx.session_role(request)

    def _require_ev(request: Request) -> None:
        """admin·security 전용 자원 공통 게이트(공용 ctx 위임). 미충족 시 403."""
        ctx.require_admin_or_security(request, detail="admin 또는 security 권한이 필요합니다.")

    def _persist_evidence(rec: dict[str, Any]) -> dict[str, Any]:
        """증적 레코드 저장 공통 보일러플레이트(메모리+영속) + provenance 스탬프(#21)."""
        from mori_soc.services.evidence import stamp_evidence
        stamp_evidence(rec)   # content_hash·version·generated_at
        ctx.control_evidence[rec["id"]] = rec
        if ctx.persist_control_evidence:
            ctx.persist_control_evidence(rec["id"])
        return rec

    def _require_catalog_admin(request: Request) -> str:
        """카탈로그 정본 편집(추가/수정/삭제·NLP 임포트)은 admin 전용."""
        if ctx.auth_enabled and _evidence_role(request) != "admin":
            raise HTTPException(status_code=403, detail="카탈로그 편집은 admin 전용입니다.")
        user = ""
        if ctx.get_session_username:
            user = ctx.get_session_username(request) or ""
        return user or "admin"

    _merged_catalog = ctx.merged_catalog   # 통제 카탈로그 병합본(정본 governance + 오버레이) — 정의는 RouteContext

    def _evidence_for(control_id: str) -> list[dict[str, Any]]:
        return [r for r in (ctx.control_evidence or {}).values()
                if r.get("control_id") == control_id and counts_as_evidence(r)]

    def _evidence_document(control_id: str, user: str, host_lists: dict | None = None,
                           metrics: dict | None = None,
                           catalog: dict | None = None,
                           scan_hosts: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
        """다운로드용 '증적 문서' 구조 — 통제 팩이 아니라 증적(자산 인벤토리 + 문서화 증적)만.

        fleet/zabbix 는 실제 호스트 인벤토리 표로, 그 외 소스는 짧은 요약으로. 수기·자동 증적
        레코드는 일자·유형·제목·수집자·참조 표로. (매핑·결함은 증적이 아니라 제외)
        ``host_lists``/``metrics``/``catalog`` 를 주면 재계산 생략(ZIP 일괄 생성용).
        """
        cat = catalog or _merged_catalog()
        control = next((c for c in cat.get("controls", []) if c.get("id") == control_id), None)
        if control is None:
            return None
        srcs = control.get("evidence_sources") or []
        if host_lists is None:
            host_lists = _evidence_host_lists()
        inventory: list[dict[str, str]] = []
        for src in ("fleet", "zabbix"):
            if src in srcs:
                for r in host_lists.get(src, []):
                    inventory.append({"hostname": r.get("hostname", ""), "ip": r.get("ip", ""),
                                      "status": r.get("status", ""), "source": src})
        inv_sources = [x for x in srcs if x in ("fleet", "zabbix")]
        inventory_reason = "" if inventory else ("no_hosts" if inv_sources else "no_inventory_source")
        if scan_hosts is None:
            scan_hosts = _trivy_scan_hosts() if "trivy" in srcs else []
        if metrics is None:
            metrics = _source_metrics(limit=200)
        live: list[dict[str, str]] = []
        for src in srcs:
            if src in ("fleet", "zabbix"):
                continue  # 이미 인벤토리 표로 나옴
            summ = source_metric(control_id, src, metrics).get("summary_ko") or ""
            if summ:
                live.append({"label": src, "summary": summ})
        records = []
        for r in sorted(_evidence_for(control_id),
                        key=lambda x: str(x.get("collected_at") or x.get("created_at") or ""), reverse=True):
            records.append({"collected_at": r.get("collected_at", ""),
                            "kind": "자동" if r.get("source") == "auto" else "수기",
                            "title": r.get("title", ""), "collected_by": r.get("collected_by", ""),
                            "reference": r.get("reference", ""), "body": r.get("body", "")})
        return {
            "control": {"id": control.get("id"), "title_ko": control.get("title_ko", ""),
                        "title_en": control.get("title_en", ""), "framework": control.get("framework", ""),
                        "intent_ko": control.get("intent_ko", "")},
            "status": ctx.control_status.get(control_id, {}).get("status") or "미정",
            "generated_at": datetime.now(tz=timezone.utc).isoformat(),
            "collector": user or "", "sources": list(srcs), "inventory": inventory,
            "inventory_reason": inventory_reason, "scan_hosts": scan_hosts if "trivy" in srcs else [],
            "live": live, "records": records,
        }

    def _trivy_scan_hosts() -> list[dict[str, Any]]:
        """Trivy 로 스캔돼 열린 취약점이 있는 호스트(호스트명 · 열린 건수 · Critical · High) — 지표 스냅샷의 건 단위."""
        try:
            store = get_query_service().store
            opened = ctx.metric_snapshot().vulns.open
        except Exception:
            return []
        names = {h.host_id: h.hostname for h in getattr(store, "hosts", [])}
        acc: dict[str, dict[str, Any]] = {}
        for v in opened:
            if getattr(v, "source", "") != "trivy":
                continue
            name = str(names.get(v.host_id, v.host_id))
            row = acc.setdefault(name.lower(), {"hostname": name, "open": 0, "critical": 0, "high": 0})
            row["open"] += 1
            sev = str(getattr(v, "severity", "")).rsplit(".", 1)[-1].lower()
            if sev in ("critical", "high"):
                row[sev] += 1
        return sorted(acc.values(), key=lambda r: (-r["open"], r["hostname"]))

    def _control_status_default(control_id: str) -> dict[str, Any]:
        return {
            "control_id": control_id, "status": "미정", "owner": "",
            "exception_reason": "", "improvement_plan": "", "due_date": "",
            "updated_at": None, "updated_by": "",
        }

    def _parse_date(value: Any) -> "date | None":
        try:
            return date.fromisoformat(str(value)[:10])
        except (TypeError, ValueError):
            return None

    @app.get("/dashboard/host-remediation/{hostname}", tags=["Compliance"])
    def host_remediation(hostname: str) -> dict[str, Any]:
        """'내 담당 서버' 상세창용 — 한 호스트의 미조치 항목을 5버킷으로 분류.

        예외 만료 / 조치기한 초과 / 조치 계획 없음 / 조치 예정(기한 전) / 미해결 경보. 심사관이 서버 더블클릭 →
        조치현황을 바로 볼 수 있도록 통제·분류 컬럼 대신 '지금 뭘 해야 하나'를 요약한다.
        활성 예외(만료 전)는 수용된 것으로 보고 미조치에서 제외한다.
        예전 "기타 위험"은 계획 없음 · 조치 예정 · 경보가 섞인 버킷이라 이름만으로 뜻을 알 수 없었다 → 모집단대로 나눔(N9).
        같은 CVE 가 패키지마다 한 줄이므로 항목에 패키지 · 버전을 싣는다(없으면 화면이 같은 줄 반복으로 보인다).
        """
        store_ = get_query_service().store
        host = next((h for h in store_.hosts if h.hostname == hostname), None)
        if host is None:
            host = next((h for h in store_.hosts if h.host_id == hostname), None)
        if host is None:
            raise HTTPException(status_code=404, detail=f"host not found: {hostname}")
        # 조치 상태는 지표 스냅샷(vulns.state_of — metrics.remediation_state) 하나: 조치 화면 · 미조치 목록과 같은 판정.
        # 같은 호스트명의 host_id 는 한 호스트로 본다(위험점수 · 취약점 수와 같은 범위).
        vm = ctx.metric_snapshot().vulns
        host_ids = {h.host_id for h in store_.hosts if h.hostname == host.hostname}
        buckets: dict[str, list[dict[str, Any]]] = {
            "exception_expired": [], "overdue": [], "no_plan": [], "planned": [], "alerts": [],
        }
        for v in vm.open:
            if v.host_id not in host_ids:
                continue
            if getattr(v, "severity", "info") not in ("critical", "high"):
                continue
            state, action = vm.state_of[v.vuln_id], vm.action_of[v.vuln_id]
            if state == "exception":
                continue  # 활성 예외 → 수용됨, 미조치 아님
            item = {
                "kind": "vuln", "id": v.vuln_id, "label": getattr(v, "cve", None) or v.vuln_id,
                "severity": getattr(v, "severity", "info"), "remediation_state": state,
                "package_name": v.package_name or "", "installed_version": v.installed_version or "",
                "fixed_version": v.fixed_version or "", "locations": vm.locations(v.vuln_id),
                "exception_until": to_z(str(action.get("exception_until", "") or "")),
                "plan_target_date": to_z(str(action.get("plan_target_date", "") or "")),
            }
            buckets[state].append(item)   # state ∈ exception_expired | overdue | planned | no_plan (exception 은 위에서 뺌)
        for a in store_.alerts:
            if a.host_id not in host_ids or a.resolved_at is not None:
                continue
            if getattr(a, "severity", "info") not in ("critical", "high"):
                continue
            buckets["alerts"].append({
                "kind": "alert", "id": a.alert_id,
                "label": getattr(a, "rule_name", None) or (a.message or "")[:60],
                "severity": getattr(a, "severity", "info"),
                "exception_until": "", "plan_target_date": "",
            })
        out = {k: {"count": len(v), "items": v[:20]} for k, v in buckets.items()}
        return {
            "hostname": host.hostname,
            "buckets": out,
            "total": sum(len(v) for v in buckets.values()),
        }

    @app.get("/compliance/pdca", tags=["Compliance"])
    def compliance_pdca_summary() -> dict[str, Any]:
        """Compliance PDCA 대시보드 요약 데이터.

        화면 목록은 앞(기한 초과 우선) 500건까지 — 개수(pending_count 등)는 전체 기준, 전체 목록은 CSV 로.
        """
        try:
            snap = ctx.metric_snapshot()
            payload = build_pdca_payload(get_query_service(), metrics=snap)
            payload["pending_truncated"] = len(payload["pending_remediations"]) > 500
            payload["pending_remediations"] = payload["pending_remediations"][:500]
            # 통제 점검(control_check_results)과 통제 증적(control_evidence)은 별개 — 점검이 0 이어도
            # 증적 기록이 있는 통제 수를 따로 실어 "데이터 없음"으로 오해하지 않게(B18). 참고 기록은 제외.
            payload["controls_with_evidence"] = snap.evidence.controls_with_records
            return z_times(payload)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"compliance pdca unavailable: {exc}") from exc

    def _evidence_gaps_payload() -> tuple[dict[str, Any], MetricSnapshot]:
        """증적 공백 집계 (응답, 지표 스냅샷) — /dashboard/evidence-gaps 와 /onboarding/readiness 공용(B7)."""
        try:
            snap = ctx.metric_snapshot()   # PDCA·대사 두 계산이 같은 store 스냅샷을 쓴다
            g = snap.gaps
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"evidence gaps unavailable: {exc}") from exc
        # tiles: 타일별 건수 + 합계 포함 여부(in_total). total = in_total 타일의 합 — 기한 초과(미조치의 일부)와
        # 예외 만료 임박(아직 공백 아님)은 합계 밖이다. pending_total = 심사 준비 "미조치 합계"(= total − 미매핑 − 접속기록).
        return {"generated_at": _isoformat(snap.now), "gaps": dict(g.gaps), "tiles": g.tiles,
                "untriaged_alerts_all": g.untriaged_alerts_all, "total": g.total,
                # 검토 중인 높음 이상 경보(최근 7일 + 원천에서 열린 문제) — 미트리아지 타일·미조치 합계에 넣지 않고 따로 싣는다(D-07)
                "reviewing_alerts": snap.alerts.reviewing_high_7d,
                "pending_total": g.pending_total}, snap

    @app.get("/dashboard/evidence-gaps", tags=["Compliance"])
    def dashboard_evidence_gaps(request: Request) -> dict[str, Any]:
        """'오늘의 작업 큐' — 증적으로 이어지지 않은 미조치 항목 카운트.

        MORI 의 '증적 층' 정체성을 대시보드에 노출한다. 위험성 평가와 동일하게
        admin·security 롤 전용(인프라·헬프데스크는 조치 현황만). PDCA 집계
        (build_pdca_payload)를 재사용하고, 예외 만료 임박은 vuln_actions 에서 계산.
        """
        _require_ev(request)
        return _evidence_gaps_payload()[0]

    @app.get("/onboarding/readiness", tags=["Onboarding"])
    def onboarding_readiness(request: Request) -> dict[str, Any]:
        """심사 준비 진행도(대시보드) — 5단계 판정을 서버에서(B7). 예전엔 dashboard.js 가 직접 판정해 테스트 불가.

        sources: 보고 중인 소스 ≥1(콘솔 "보고 중인 소스" 카드와 같은 수) · owners: 담당자 없는 서버·PC 0대(B8 —
        예전엔 소스 미매핑 수로 판정) · controls: 통제 점검 결과 ≥1 · gaps: 증적 공백 0 · report: 공백 0 이고
        점검 실패·경고 0. 판정·건수는 지표 스냅샷(readiness_steps).
        """
        _require_ev(request)
        _, snap = _evidence_gaps_payload()
        steps = snap.readiness_steps
        done = sum(1 for s in steps if s["done"])
        return {"steps": steps, "done": done, "total": len(steps), "pct": round(done / len(steps) * 100),
                "assets": snap.hosts.assets_total, "hosts_without_owner": snap.hosts.without_owner}

    @app.get("/controls/tree", tags=["Compliance"])
    def controls_tree(request: Request) -> dict[str, Any]:
        """통제 카탈로그(ISMS-P × ISO) 트리 + lite/full 커버리지. admin·security 전용.

        정본 controls/*.yaml → 패키지 JSON 아티팩트를 읽어 framework→domain→section→
        controls 트리와 증적 소스 커버리지(lite/full)를 반환한다(한/영 병기).
        """
        _require_ev(request)
        # 장기 무재기동 서버도 일정 스냅샷이 돌도록 열람 시 도래 여부 확인(최선노력).
        _maybe_run_scheduled_snapshot()
        from mori_soc.services.control_catalog import build_tree
        try:
            # M2-8: base + admin/NLP 오버레이 병합본으로 트리 구성. 커버리지는 지금 보고 중인 소스 기준(connected).
            data = build_tree(_merged_catalog(), connected_sources=_connected_evidence_sources())
            # M2-7: 통제별 런타임 이행 상태(control_status)를 트리에 병기 → 화면에서 상태 뱃지/편집.
            data["status_map"] = {cid: dict(rec) for cid, rec in ctx.control_status.items()}
            data["can_edit"] = (not ctx.auth_enabled) or (_evidence_role(request) == "admin")
            return data
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"control catalog unavailable: {exc}") from exc

    def _connected_evidence_sources() -> set[str]:
        """이 환경에서 증적을 실제로 댈 수 있는 소스 — MORI 자체 기록 + 보고 중인 수집 소스(+ Loki 가 설정돼 있으면)."""
        import os
        connected = {"mori"}
        try:
            connected |= {str(r["source"]) for r in ctx.metric_snapshot().sources.reporting}
        except Exception:
            pass
        if os.getenv("MORI_LOKI_URL", "").strip():
            connected.add("loki")
        return connected

    def _control_evidence_state(control_id: str, recs: list[dict[str, Any]] | None = None) -> tuple[bool, str]:
        """통제 증적 '집합'의 존재 여부 + aggregate content_hash. 증적이 하나라도 바뀌면 해시가 달라진다.

        ``recs`` 를 주면(이미 통제별로 묶어 둔 경우) 전체 증적을 다시 훑지 않는다.
        참고 기록(classification=reference)은 증적이 아니므로 집합에 넣지 않는다 — 승인된 집합에
        속한 기록을 재분류하면 집합 해시가 달라져 상태가 draft 로 돌아간다(승인본 자체는 불변 보존).
        """
        if recs is None:
            recs = _control_recs(control_id)
        return bool(recs), evidence_set_hash(recs)

    def _control_recs(control_id: str) -> list[dict[str, Any]]:
        return evidence_set(ctx.control_evidence.values(), control_id)

    @app.get("/controls/evidence/{control_id}/approvals", tags=["Compliance"])
    def evidence_approvals_list(control_id: str, request: Request) -> dict[str, Any]:
        """통제 증적의 승인 버전 이력(#4). 과거 승인본은 불변으로 보존된다. admin·security."""
        _require_ev(request)
        repo = ctx.state_repo
        approvals = repo.load_evidence_approvals(control_id) if repo is not None else []
        _, cur_hash = _control_evidence_state(control_id)
        status, current = _current_approval_status(approvals, cur_hash)
        for a in approvals:   # 승인 당시 증적 원문으로 해시 재계산(스냅샷 없는 옛 행은 None)
            a["snapshot_verified"] = verify_approval_snapshot(a)
        return {"control_id": control_id, "current_status": status,
                "current": current, "approvals": approvals}

    @app.get("/controls/evidence-freshness", tags=["Compliance"])
    def evidence_freshness_all(request: Request) -> dict[str, Any]:
        """통제별 증적 신선도·데이터 품질(#11) — 자동 증적의 신뢰 품질 상태.

        증적이 있는 통제마다 최신 수집 시각·경과일·stale 여부·담당자 검토(승인) 신선도를 계산해
        '초록 Compliant' 대신 no_evidence/evidence_stale/review_required/human_verified 로 구분한다.
        """
        from datetime import datetime as _dt
        from datetime import timezone as _tz

        from mori_soc.services.evidence_freshness import compute_freshness
        _require_ev(request)
        now_iso = _dt.now(tz=_tz.utc).isoformat()
        repo = ctx.state_repo
        ev = ctx.metric_snapshot().evidence
        by_control = ev.by_control   # 참고 기록을 뺀, 통제 id 가 있는 증적 — "증적 연결 통제 수"와 같은 집합

        out: list[dict[str, Any]] = []
        # 승인 이력은 쿼리 한 번(통제마다 연결 65번이던 것), 해시는 묶어 둔 증적으로.
        all_approvals = repo.load_evidence_approvals_for(sorted(by_control)) if repo is not None else {}
        for cid, recs in sorted(by_control.items()):
            approvals = all_approvals.get(cid, [])
            _, cur_hash = _control_evidence_state(cid, recs)
            status, current = _current_approval_status(approvals, cur_hash)
            fr = compute_freshness(recs, now_iso, approval=current, approval_status=status)
            fr["control_id"] = cid
            out.append(fr)
        # 신뢰 품질이 낮은(=검토·갱신 필요한) 것부터 노출.
        order = {"evidence_stale": 0, "review_required": 1, "evidence_available": 2,
                 "human_verified": 3, "no_evidence": 4}
        out.sort(key=lambda r: (order.get(r["status"], 9), -(r["age_days"] or 0)))
        # integrity: 증적 기록 수 · 참고 기록 수 · 저장된 content_hash 가 내용과 다른 기록 id(정상이면 빈 목록)
        return z_times({"generated_at": now_iso, "controls": out, "integrity": ev.integrity()})

    @app.post("/controls/audit-sample", tags=["Compliance"])
    def audit_sample(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """위험 기반 감사 표본 추출(#13) — 모집단에서 결정적 표본 + 감사 패키지 메타.

        body: population(list[dict]) · control_id? · period? · risk_field? · high_cap? · sample_rate?
        · order_field?. 전체 내부감사 모듈이 아니라 표본 추출만(모리다움). 결정적(재현 가능).
        """
        from mori_soc.services.sampling import risk_based_sample
        _require_ev(request)
        pop = payload.get("population")
        if not isinstance(pop, list):
            raise HTTPException(status_code=400, detail="population(list)이 필요합니다.")
        res = risk_based_sample(
            [p for p in pop if isinstance(p, dict)],
            risk_field=str(payload.get("risk_field", "risk")),
            high_cap=int(payload.get("high_cap", 20)),
            sample_rate=float(payload.get("sample_rate", 0.1)),
            order_field=str(payload.get("order_field", "id")),
            expected_population=(int(payload["expected_population"])
                                 if str(payload.get("expected_population", "")).strip() not in ("", "None")
                                 else None),
        )
        res["control_id"] = str(payload.get("control_id", "") or "")
        res["period"] = str(payload.get("period", "") or "")
        return res

    @app.post("/controls/audit-sample.zip", tags=["Compliance"])
    def audit_sample_zip(payload: dict[str, Any], request: Request) -> Any:
        """감사 표본 패키지 ZIP(manifest.json + sample.csv)."""
        import io
        import json as _json
        import zipfile

        from fastapi.responses import Response as _Response

        from mori_soc.services.csv_export import render_csv
        from mori_soc.services.sampling import risk_based_sample
        _require_ev(request)
        pop = payload.get("population")
        if not isinstance(pop, list):
            raise HTTPException(status_code=400, detail="population(list)이 필요합니다.")
        res = risk_based_sample(
            [p for p in pop if isinstance(p, dict)],
            risk_field=str(payload.get("risk_field", "risk")),
            high_cap=int(payload.get("high_cap", 20)),
            sample_rate=float(payload.get("sample_rate", 0.1)),
            order_field=str(payload.get("order_field", "id")),
            expected_population=(int(payload["expected_population"])
                                 if str(payload.get("expected_population", "")).strip() not in ("", "None")
                                 else None),
        )
        res["control_id"] = str(payload.get("control_id", "") or "")
        res["period"] = str(payload.get("period", "") or "")
        from mori_soc.api.http_helpers import audit_chain_meta, bundle_signing
        from mori_soc.services.evidence_bundle import (
            bundle_headers,
            write_bundle_with_manifest,
        )
        secret, key_id = bundle_signing()   # 운영 모드 + 서명 키 없음 → 503(미서명 번들을 내주지 않는다)
        sample = res.pop("sample", [])
        cols: list[str] = []
        for item in sample:
            for kk in item:
                if kk not in cols:
                    cols.append(kk)
        files = {
            "manifest.json": _json.dumps(res, ensure_ascii=False, indent=2).encode("utf-8"),
            "sample.csv": to_utf8_bom(render_csv(sample, {c: c for c in cols})),   # zip 안 CSV 도 엑셀에서 열린다
        }
        now2 = datetime.now(tz=timezone.utc).isoformat()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            manifest = write_bundle_with_manifest(
                zf, files, generated_at=now2, secret=secret, key_id=key_id,
                extra={"bundle": "audit-sample", "control_id": res["control_id"], **audit_chain_meta(request)})
        fname = "mori-audit-sample" + (f"-{res['control_id']}" if res["control_id"] else "") + ".zip"
        return _Response(content=buf.getvalue(), media_type="application/zip",
                         headers={"Content-Disposition": f'attachment; filename="{fname}"', **bundle_headers(manifest)})

    @app.post("/controls/evidence/{control_id}/transition", tags=["Compliance"])
    def evidence_transition(control_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """증적 승인 상태 전이(#4): draft→reviewed→approved→superseded / revoked.

        승인(approved)하면 그 시점 스냅샷(증적 집합 content_hash·증적 레코드 canonical JSON·검토자·승인자)을
        불변 기록으로 고정하고, 이전 승인본은 superseded 로 대체한다(과거본 미삭제). revoked → draft 로 재검토.
        """
        from datetime import datetime as _dt
        from datetime import timezone as _tz

        from mori_soc.services.evidence_approval import (
            ROLE_FOR,
            STATUSES,
            build_approval,
            can_transition,
        )
        role = _evidence_role(request)
        target = str(payload.get("target", "")).strip()
        if target not in STATUSES:
            raise HTTPException(status_code=400, detail=f"target must be one of {', '.join(STATUSES)}")
        has_ev, cur_hash = _control_evidence_state(control_id)
        if not has_ev:
            raise HTTPException(status_code=404, detail="no evidence for this control yet")
        repo = ctx.state_repo
        approvals = repo.load_evidence_approvals(control_id) if repo is not None else []
        current_status, current = _current_approval_status(approvals, cur_hash)
        if ctx.auth_enabled and role not in ROLE_FOR.get(target, ()):
            raise HTTPException(status_code=403, detail=f"{target} 전이는 {'/'.join(ROLE_FOR.get(target, ()))} 권한이 필요합니다.")
        if not can_transition(current_status, target):
            raise HTTPException(status_code=400, detail=f"{current_status} → {target} 전이는 허용되지 않습니다.")
        now = _dt.now(tz=_tz.utc).isoformat()
        actor = (ctx.get_session_username(request) if ctx.get_session_username else "") or "unknown"
        if target == "approved":
            ctx.require_not_self_approval(str((current or {}).get("reviewer") or ""), actor, "증적 승인")
        approval = build_approval(
            control_id=control_id, evidence_id=control_id,
            content_hash=cur_hash, version=cur_hash[:12],
            status=target, actor=actor, reason=str(payload.get("reason", "")),
            # pdf_sha256 은 클라이언트가 보낸 값을 받지 않는다(서버가 검증 못 한 해시를 '승인본'으로 고정 금지).
            # 승인 대상은 서버가 계산한 content_hash 다.
            prev_approval_id=str((current or {}).get("approval_id") or ""),
            evidence_snapshot=canonical_evidence_json(_control_recs(control_id)),
            now=now)
        if repo is not None:
            repo.save_evidence_approval(approval["approval_id"], approval)
            # 승인 시: 직전 approved 본을 superseded 로 고정(불변 보존, 삭제 아님).
            if target == "approved":
                for a in approvals:
                    if a.get("status") == "approved" and a.get("approval_id") != approval["approval_id"]:
                        a2 = dict(a); a2["status"] = "superseded"
                        a2["supersede_reason"] = f"대체: {approval['version']}"
                        repo.save_evidence_approval(a2["approval_id"], a2)
        if ctx.log_action:
            ctx.log_action(actor, "EVIDENCE_TRANSITION", f"{control_id} {current_status}→{target}")
        return {"ok": True, **approval}

    # ── 기술 Gap 워크플로(#5): 후보→담당자 판단→조치→재검증 ──────────────────────
    @app.get("/gaps", tags=["Compliance"])
    def gaps_list(request: Request, status: str | None = None) -> dict[str, Any]:
        """기술 Gap 목록(#5). admin·security."""
        _require_ev(request)
        from mori_soc.services.gap_workflow import OPEN_STATUSES
        repo = ctx.state_repo
        gaps = repo.load_gaps(status) if repo is not None else []
        return {"gaps": gaps, "open": sum(1 for g in gaps if g.get("status") in OPEN_STATUSES),
                "total": len(gaps)}

    @app.get("/controls/change-report", tags=["Compliance"])
    def change_report(request: Request, month: str | None = None) -> dict[str, Any]:
        """월별 evidence change report(#15) — 새 증적·승인/대체·신규 Gap·조치/예외를 기간 집계.

        month=YYYY-MM(미지정 시 이번 달). 별도 BI 가 아니라 MORI 데이터에서 바로 도출(모리다움).
        """
        from datetime import datetime as _dt
        from datetime import timezone as _tz

        from mori_soc.services.change_report import (
            build_evidence_change_report,
            month_bounds,
        )
        _require_ev(request)
        if not month:
            month = _dt.now(tz=_tz.utc).strftime("%Y-%m")
        try:
            start, end = month_bounds(month)
        except ValueError:
            raise HTTPException(status_code=400, detail="month must be YYYY-MM") from None
        repo = ctx.state_repo
        approvals = repo.load_evidence_approvals(None) if repo is not None else []
        gaps = repo.load_gaps() if repo is not None else []
        evidence = ctx.metric_snapshot().evidence.records   # 참고 기록 제외
        rep = build_evidence_change_report(start, end, evidence=evidence,
                                           approvals=approvals, gaps=gaps)
        rep["month"] = month
        return rep

    @app.get("/gaps/deadlines", tags=["Compliance"])
    def gaps_deadlines(request: Request) -> dict[str, Any]:
        """Gap 조치 기한·예외 만료(#14) — 초과 조치·만료 예외·임박 예외를 표면화(자동연장 금지)."""
        from datetime import datetime as _dt
        from datetime import timezone as _tz

        from mori_soc.services.gap_workflow import evaluate_gap_deadlines
        _require_ev(request)
        repo = ctx.state_repo
        gaps = repo.load_gaps() if repo is not None else []
        now = _dt.now(tz=_tz.utc).isoformat()
        res = evaluate_gap_deadlines(gaps, now)
        res["generated_at"] = now
        return z_times(res)

    @app.post("/gaps", tags=["Compliance"])
    def gap_create(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """Gap 후보 생성(candidate). 스캔 gap·finding 에서 오거나 수동 입력. 결정적 id 로 중복 방지."""
        from datetime import datetime as _dt
        from datetime import timezone as _tz

        from mori_soc.services.gap_workflow import build_gap
        _require_ev(request)
        now = _dt.now(tz=_tz.utc).isoformat()
        actor = (ctx.get_session_username(request) if ctx.get_session_username else "") or "unknown"
        gap = build_gap(source=str(payload.get("source", "manual")),
                        control_id=str(payload.get("control_id", "")),
                        key=str(payload.get("key", "") or payload.get("title", "")),
                        title=str(payload.get("title", "")), detail=str(payload.get("detail", "")),
                        now=now, created_by=actor)
        repo = ctx.state_repo
        if repo is not None:
            repo.save_gap(gap["gap_id"], gap)
        if ctx.log_action:
            ctx.log_action(actor, "GAP_CREATE", f"{gap['control_id']} {gap['title']}")
        return gap

    @app.post("/gaps/{gap_id}/transition", tags=["Compliance"])
    def gap_transition(gap_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """Gap 상태 전이(#5): candidate→confirmed/false_positive/policy_review→remediation→resolved 등."""
        from datetime import datetime as _dt
        from datetime import timezone as _tz

        from mori_soc.services.gap_workflow import (
            RESOLUTION_TYPES,
            STATUSES,
            apply_transition,
            can_transition,
        )
        _require_ev(request)
        repo = ctx.state_repo
        gaps = repo.load_gaps() if repo is not None else []
        gap = next((g for g in gaps if g.get("gap_id") == gap_id), None)
        if gap is None:
            raise HTTPException(status_code=404, detail="gap not found")
        target = str(payload.get("target", "")).strip()
        if target not in STATUSES:
            raise HTTPException(status_code=400, detail=f"target must be one of {', '.join(STATUSES)}")
        if not can_transition(str(gap.get("status")), target):
            raise HTTPException(status_code=400, detail=f"{gap.get('status')} → {target} 전이는 허용되지 않습니다.")
        resolution_type = str(payload.get("resolution_type", "")).strip()
        if target == "resolved" and resolution_type and resolution_type not in RESOLUTION_TYPES:
            raise HTTPException(status_code=400,
                                detail=f"resolution_type 은 {', '.join(RESOLUTION_TYPES)} 중 하나여야 합니다.")
        now = _dt.now(tz=_tz.utc).isoformat()
        actor = (ctx.get_session_username(request) if ctx.get_session_username else "") or "unknown"
        apply_transition(gap, target, actor=actor, now=now,
                         assignee=str(payload.get("assignee", "")),
                         due_date=str(payload.get("due_date", "")),
                         note=str(payload.get("note", "")),
                         resolution_type=resolution_type,
                         verifying_scan=str(payload.get("verifying_scan", "")),
                         evidence_ref=str(payload.get("evidence_ref", "")))
        if repo is not None:
            repo.save_gap(gap_id, gap)
        if ctx.log_action:
            ctx.log_action(actor, "GAP_TRANSITION", f"{gap_id} →{target}")
        return gap

    @app.get("/controls/maturity", tags=["Compliance"])
    def controls_maturity(request: Request) -> dict[str, Any]:
        """통제 성숙도 요약(#46) — 레벨별(draft/reviewed/mapped/auto_evidence) 통제 수.

        194개를 수기 라벨링하지 않고 status·매핑·MORI 자동증적 신호에서 도출한다.
        '나머지는 언제?'에 대한 정직한 진척도 답. admin·security 전용.
        """
        _require_ev(request)
        from mori_soc.api.routes.privacy import PRIVACY_FLOW_CONTROL_IDS
        from mori_soc.services.code_review_dispatch import CODE_REVIEW_CONTROL_IDS
        from mori_soc.services.control_catalog import maturity_summary
        auto_ids = set(CODE_REVIEW_CONTROL_IDS) | set(PRIVACY_FLOW_CONTROL_IDS)
        try:
            return maturity_summary(auto_ids=auto_ids, catalog=_merged_catalog())
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"maturity unavailable: {exc}") from exc

    def _live_gaps() -> dict[str, Any]:
        """작업 큐 건수(통제 증적 팩의 결함 수치용) — /dashboard/evidence-gaps 와 같은 값. 실패 시 빈 dict."""
        try:
            return dict(ctx.metric_snapshot().gaps.gaps)
        except Exception:
            return {}

    # ── 접속기록 보존 현황 (안전성 확보조치 기준 제8조 / ISMS-P 2.9.4 / ISO A.8.15) ──
    _LOG_RETENTION_TARGET_KEY = "log_retention_target_days"
    _LOG_RETENTION_PERSONAL_KEY = "log_retention_personal"

    def _retention_cfg() -> tuple[int, bool]:
        """(목표 보존일, 개인정보처리 플래그). 기본 365일, 개인정보 처리 시 최소 730일."""
        s = ctx.settings or {}
        try:
            target = int(str(s.get(_LOG_RETENTION_TARGET_KEY, 365)).strip() or 365)
        except ValueError:
            target = 365
        personal = str(s.get(_LOG_RETENTION_PERSONAL_KEY, "")).strip().lower() in ("1", "true", "yes", "on")
        if personal:
            target = max(target, 730)
        return target, personal

    def _log_retention_status() -> dict[str, Any]:
        """접속기록 보존 현황 — MORI가 **실제 관측한 기록의 시간 범위**로 보존 하한을 추정.

        span_days·ok 는 Loki 가 연결돼 조회될 때만 값이 있다(미연결·오류 = None = 측정 불가).
        sources 의 경보·취약점 행과 event_span_days 는 'MORI 가 관측한 이벤트 범위'라는 참고 값일 뿐
        로그 보관기간이 아니다. 법정 보존기간 충족 판단은 로그시스템 retention 설정 증빙과 병행한다.
        """
        target, personal = _retention_cfg()
        now = datetime.now(tz=timezone.utc)
        try:
            store = get_query_service().store
        except Exception:
            return {"target_days": target, "personal": personal, "span_days": None,
                    "sources": [], "ok": False, "observed": False}

        def _norm(ts: Any) -> "datetime | None":
            if ts is None or not hasattr(ts, "tzinfo"):
                return None
            return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts

        per: dict[str, dict[str, Any]] = {}
        for a in getattr(store, "alerts", []) or []:
            src = getattr(a, "source", "") or "(unknown)"
            ts = _norm(getattr(a, "observed_at", None))
            d = per.setdefault(src, {"count": 0, "oldest": None})
            d["count"] += 1
            if ts is not None and (d["oldest"] is None or ts < d["oldest"]):
                d["oldest"] = ts
        vulns = [v for v in getattr(store, "vulnerabilities", []) or [] if getattr(v, "source", "") == "trivy"]
        if vulns:
            oldest = None
            for v in vulns:
                ts = _norm(getattr(v, "observed_at", None))
                if ts is not None and (oldest is None or ts < oldest):
                    oldest = ts
            per["trivy"] = {"count": len(vulns), "oldest": oldest}

        rows: list[dict[str, Any]] = []
        overall_oldest: "datetime | None" = None
        for src, d in per.items():
            old = d["oldest"]
            span = int((now - old).total_seconds() // 86400) if old else None
            rows.append({"source": src, "count": d["count"],
                         "oldest": old.strftime("%Y-%m-%d") if old else None, "span_days": span})
            if old and (overall_oldest is None or old < overall_oldest):
                overall_oldest = old
        event_oldest = overall_oldest
        # ── Loki 라이브 접속기록(설정 시): 관측 추정 대신 실쿼리 결과로 loki 행 승격 ──
        try:
            from mori_soc.services.loki_client import access_log_summary
            lk = access_log_summary(target, now=now)
        except Exception as exc:
            lk = {"available": False, "state": "error", "error": type(exc).__name__}
        if lk.get("available"):
            rows = [r for r in rows if r["source"] != "loki"]
            rows.append({"source": "loki", "count": lk.get("count", 0), "oldest": lk.get("oldest"),
                         "span_days": lk.get("span_days"), "accepted": lk.get("accepted"),
                         "failed": lk.get("failed"), "live": True})
        rows.sort(key=lambda r: (r["span_days"] is None, -(r["span_days"] or 0)))
        # 보관기간은 실제 로그 저장소(Loki) 조회값으로만 판정한다. 경보·취약점의 관측 범위는 로그 보관기간이
        # 아니므로 event_span_days(참고)로만 내보낸다 — Loki 미연결이면 span_days=None("측정 불가").
        event_span = int((now - event_oldest).total_seconds() // 86400) if event_oldest else None
        span_days = lk.get("span_days") if lk.get("available") else None
        return {"target_days": target, "personal": personal, "span_days": span_days,
                "event_span_days": event_span,
                "sources": rows, "ok": span_days is not None and span_days >= target,
                "observed": span_days is not None, "loki_live": bool(lk.get("available")),
                # Loki 연동 상태: ok · not_configured(주소 없음) · error(주소는 있는데 조회 실패) — 화면이 둘을 가려 적는다
                "loki_state": str(lk.get("state") or ("ok" if lk.get("available") else "not_configured")),
                "loki_error": str(lk.get("error") or "")}

    def _source_metrics(limit: int = 8) -> dict[str, Any]:
        """증적 소스별 라이브 실데이터 집계 + **호스트↔통제 단위 breakdown**.

        각 소스는 전역 요약(summary)에 더해, 어느 자산/엔티티가 그 증적을 갖는지
        상위 목록(breakdown: [{label, value}])을 붙인다 — 통제 상세에서 "어느 자산의
        그 통제 증적"까지 드릴다운. ``limit`` 는 breakdown 상위 개수(자동 스냅샷은 크게 줘서
        전 엔티티 상세 캡처).
        """
        from collections import defaultdict
        from datetime import timedelta
        try:
            svc = get_query_service()
            store = svc.store
        except Exception:
            return {}
        now = datetime.now(tz=timezone.utc)
        wk = now - timedelta(days=7)
        hostnames = {getattr(h, "host_id", ""): getattr(h, "hostname", "") for h in getattr(store, "hosts", [])}

        def _hn(hid: str) -> str:
            return hostnames.get(hid, "") or hid or "(unknown)"

        def _top(rows: list[dict], key: str, n: int = limit) -> tuple[list[dict], int]:
            rows.sort(key=lambda r: r.get(key, 0), reverse=True)
            return rows[:n], max(0, len(rows) - n)

        def _unusable(state: str, ko: str, en: str) -> dict[str, Any]:
            return {"count": None, "state": state, "summary_ko": ko, "summary_en": en, "breakdown": [], "more": 0}

        m: dict[str, Any] = {}
        # ── Trivy: 호스트별 미조치 Critical/High ──
        vulns = [v for v in getattr(store, "vulnerabilities", [])
                 if getattr(v, "source", "") == "trivy" and getattr(v, "resolved_at", None) is None]
        crit = sum(1 for v in vulns if getattr(v, "severity", "") == "critical")
        high = sum(1 for v in vulns if getattr(v, "severity", "") == "high")
        tb: dict[str, dict[str, int]] = defaultdict(lambda: {"critical": 0, "high": 0, "n": 0})
        for v in vulns:
            sev = getattr(v, "severity", "")
            if sev in ("critical", "high"):
                b = tb[getattr(v, "host_id", "") or ""]
                b[sev] += 1
                b["n"] += 1
        t_rows = [{"label": _hn(h), "value": f"C{d['critical']}·H{d['high']}", "n": d["n"]} for h, d in tb.items()]
        t_top, t_more = _top(t_rows, "n")
        m["trivy"] = {"count": len(vulns),
                      "summary_ko": f"미조치 취약점 {len(vulns)}건 (Critical {crit}·High {high})",
                      "summary_en": f"{len(vulns)} open vulns (Critical {crit} · High {high})",
                      "breakdown": [{"label": r["label"], "value": r["value"]} for r in t_top], "more": t_more}
        # ── Zabbix / Wazuh: 호스트별 최근 7일 경보/탐지 ──
        alerts = list(getattr(store, "alerts", []))

        def _alert_metric(source: str, ko_word: str, en_word: str) -> dict[str, Any]:
            d: dict[str, int] = defaultdict(int)
            for a in alerts:
                if getattr(a, "source", "") == source and getattr(a, "observed_at", now) >= wk:
                    d[getattr(a, "host_id", "") or ""] += 1
            total = sum(d.values())
            rows = [{"label": _hn(h), "value": f"{n}", "n": n} for h, n in d.items()]
            top, more = _top(rows, "n")
            return {"count": total, "summary_ko": f"최근 7일 {ko_word} {total}건",
                    "summary_en": f"{total} {en_word} (7d)",
                    "breakdown": [{"label": r["label"], "value": r["value"]} for r in top], "more": more}

        fleet_hosts = zbx_hosts = 0
        try:
            for chk in (build_crosscheck_payload(svc).get("checks", []) or []):
                if chk.get("id") == "zabbix_vs_fleet":
                    fleet_hosts = int(chk.get("fleet_count", 0) or 0)
                    zbx_hosts = int(chk.get("zabbix_count", 0) or 0)
        except Exception:
            pass
        m["zabbix"] = _alert_metric("zabbix", "경보", "alerts")
        m["zabbix"]["summary_ko"] += f" · 모니터링 자산 {zbx_hosts}"
        m["zabbix"]["summary_en"] += f" · {zbx_hosts} monitored hosts"
        m["wazuh"] = _alert_metric("wazuh", "탐지", "detections")
        m["fleet"] = {"count": fleet_hosts, "summary_ko": f"수집 자산 {fleet_hosts}",
                      "summary_en": f"{fleet_hosts} collected assets", "breakdown": [], "more": 0}
        # 연결 판정은 커버리지와 같은 source_rows 한 곳(P0-1): 미연결 소스의 "0건"은 수치가 아니라 "수집 안 됨",
        # 오류·오래된 소스도 정상 0건으로 취급하지 않는다. 연결된 소스의 0건만 증적이다.
        rows = {r["source"]: r for r in source_rows(store, now)}
        for src in ("trivy", "zabbix", "wazuh", "fleet"):
            row = rows.get(src)
            if row is None or not row["reporting"]:
                m[src] = _unusable(SOURCE_NOT_COLLECTED, "수집 안 됨 — 소스가 연결되지 않아 근거로 쓰지 않습니다",
                                   "Not collected — source is not connected, so it is not used as evidence")
            elif row["needs_attention"]:
                m[src] = _unusable(SOURCE_ERROR, "수집 오류 또는 오래된 데이터 — 수치를 근거로 쓰지 않습니다",
                                   "Collection error or stale data — figures are not used as evidence")
            else:
                m[src]["state"] = SOURCE_CONNECTED
        # ── Loki 접속기록 보관기간(안전조치 제8조) — Loki 조회값으로만. 미연결·오류면 측정 불가 ──
        ret = _log_retention_status()
        tgt = ret["target_days"]
        loki_state = ret.get("loki_state") or "not_configured"
        if loki_state == "error":
            why = ret.get("loki_error") or "unknown"
            m["loki"] = _unusable(SOURCE_ERROR, f"조회 오류({why}) — 로그 보관기간 측정 불가",
                                  f"Query failed ({why}) — log retention cannot be measured")
        elif not ret.get("loki_live"):
            m["loki"] = _unusable(SOURCE_NOT_COLLECTED, f"측정 불가 — Loki 미연결 (목표 보존 {tgt}일)",
                                  f"Cannot be measured — Loki is not connected (target {tgt}d)")
        elif ret.get("observed"):
            span = ret["span_days"]
            m["loki"] = {"count": span, "state": SOURCE_CONNECTED,
                         "summary_ko": f"Loki 보관 범위 {span}일 / 목표 {tgt}일 — {'충족' if ret['ok'] else '미달'}"
                                       " (로그시스템 retention 설정 증빙 병행)",
                         "summary_en": f"Loki retention span {span}d / target {tgt}d — {'meets' if ret['ok'] else 'below'}"
                                       " (attach log-system retention proof)",
                         "breakdown": [{"label": r["source"],
                                        "value": f"{r['oldest'] or '-'} · {r['span_days']}d · {r['count']}건"}
                                       for r in ret["sources"] if r.get("live")], "more": 0}
        else:
            m["loki"] = {"count": 0, "state": SOURCE_CONNECTED, "breakdown": [], "more": 0,
                         "summary_ko": f"Loki 연결됨 · 접속기록 0건 — 보관기간 측정 불가 (목표 {tgt}일)",
                         "summary_en": f"Loki connected · 0 access records — retention cannot be measured (target {tgt}d)"}
        # ── MORI 운영 기록: 종류별로만 센다. 어느 통제가 어느 종류를 근거로 쓰는지는 MORI_RECORD_KINDS ──
        inc_vals = [i for i in (ctx.incidents or {}).values() if not i.get("is_test")]   # 테스트 표시는 증적에서 제외
        inc_sorted = sorted(inc_vals, key=lambda x: str(x.get("updated_at") or x.get("created_at") or ""), reverse=True)
        inc_bd = [{"label": (i.get("title") or i.get("incident_id") or "-"), "value": str(i.get("status") or "")}
                  for i in inc_sorted[:limit]]
        status_n = sum(1 for v in (ctx.control_status or {}).values() if str(v.get("status") or "미정") != "미정")
        m["mori_kinds"] = {
            "incidents": {"count": len(inc_vals), "ko": "인시던트", "en": "incidents",
                          "breakdown": inc_bd, "more": max(0, len(inc_vals) - limit)},
            "vuln_actions": {"count": len(ctx.vuln_actions or {}), "ko": "취약점 조치 기록", "en": "remediation records"},
            "action_plans": {"count": len(ctx.action_plans or {}), "ko": "조치 계획", "en": "action plans"},
            "control_status": {"count": status_n, "ko": "통제 이행 상태 점검", "en": "control status reviews"},
            "account_approvals": {"count": len(ctx.account_approvals or {}), "ko": "계정 승인 대장", "en": "account approvals"},
        }
        # 계정 수집 데이터(2.5.1 · 2.5.5 · 2.5.6) — 계정 화면과 같은 함수(account_governance)의 같은 시점 값
        gov = account_governance(store, ctx.host_accounts or {}, ctx.account_approvals or {}, ctx.settings, now)
        gs, gc = gov["summary"], gov["counts"]
        if gs["accounts"]:
            n = gs["accounts"]
            m["mori_kinds"].update({
                "accounts": {"count": n,
                             "summary_ko": f"수집 계정 {n}개(호스트 {gs['hosts']}대) · 특권 {gs['privileged']}개",
                             "summary_en": f"{n} collected accounts ({gs['hosts']} hosts) · {gs['privileged']} privileged"},
                "privileged_accounts": {"count": n,
                                        "summary_ko": f"특권 계정 {gs['privileged']}개 · 미승인 sudo {gc['unapproved_sudo']}건"
                                                      f" · 미등록 특권 {gc['orphan_priv']}건 · 기본 관리자 계정(등록 필요) {gc['builtin_admin']}건",
                                        "summary_en": f"{gs['privileged']} privileged accounts · {gc['unapproved_sudo']} unapproved sudo"
                                                      f" · {gc['orphan_priv']} unregistered privilege · {gc['builtin_admin']} built-in admin (register)"},
                "account_findings": {"count": n,
                                     "summary_ko": f"계정 대사 {n}개 중 이상 {gs['flagged']}개(퇴사자 잔존 {gc['leaver']} · 미승인 sudo {gc['unapproved_sudo']}"
                                                   f" · 휴면 {gc['dormant']} · 휴면 판정 불가 {gs['dormant_undetermined']})",
                                     "summary_en": f"{gs['flagged']} of {n} reconciled accounts flagged ({gc['leaver']} leaver · {gc['unapproved_sudo']} unapproved sudo"
                                                   f" · {gc['dormant']} dormant · {gs['dormant_undetermined']} dormancy undetermined)"},
            })
        return m

    def _require_known_control(control_id: str) -> None:
        """카탈로그에 없는 통제 ID 로는 기록을 만들지 않는다 — 404(예전엔 고아 증적 + 원장 항목이 생겼다)."""
        valid_ids = {c.get("id") for c in _merged_catalog().get("controls", [])}
        if valid_ids and control_id not in valid_ids:
            raise HTTPException(status_code=404, detail=f"control '{control_id}' not found")

    @app.get("/controls/detail/{control_id}", tags=["Compliance"])
    def control_detail(control_id: str, request: Request) -> dict[str, Any]:
        """한 통제의 증적 상세(매핑·결함·증적 소스 + 라이브 실증적 + 현재 공백). admin·security 전용."""
        _require_ev(request)
        from mori_soc.services.control_catalog import build_control_detail
        detail = build_control_detail(control_id, gaps=_live_gaps(), metrics=_source_metrics(),
                                      catalog=_merged_catalog(), evidence_records=_evidence_for(control_id))
        if detail is None:
            raise HTTPException(status_code=404, detail=f"control '{control_id}' not found")
        # M2-7: 현재 이행 상태(편집 대상)를 상세에 병기.
        detail["runtime_status"] = ctx.control_status.get(control_id, _control_status_default(control_id))
        detail["can_edit"] = (not ctx.auth_enabled) or (_evidence_role(request) == "admin")
        return detail

    @app.put("/controls/status/{control_id}", tags=["Compliance"])
    def control_status_upsert(control_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """통제 이행 상태 편집(상태·담당자·예외사유·개선계획·기한). admin·security 전용.

        변경은 control_status 에 write-through 영속(재시작 후 유지)되고, action-audit-log 에 기록된다.
        """
        _require_ev(request)
        _require_known_control(control_id)
        status = str(payload.get("status", "")).strip() or "미정"
        if status not in _CONTROL_STATUSES:
            raise HTTPException(status_code=400, detail=f"status must be one of {sorted(_CONTROL_STATUSES)}")
        due = str(payload.get("due_date", "")).strip()
        if due:
            try:
                date.fromisoformat(due[:10])
            except ValueError:
                raise HTTPException(status_code=400, detail="due_date must be YYYY-MM-DD") from None
        user = ""
        if ctx.get_session_username:
            user = ctx.get_session_username(request) or ""
        old = ctx.control_status.get(control_id, {})
        record = {
            "control_id": control_id,
            "status": status,
            "owner": str(payload.get("owner", "")).strip(),
            "exception_reason": str(payload.get("exception_reason", "")).strip(),
            "improvement_plan": str(payload.get("improvement_plan", "")).strip(),
            "due_date": due,
            "updated_at": datetime.now(tz=timezone.utc).isoformat(),
            "updated_by": user or "unknown",
        }
        ctx.control_status[control_id] = record
        if ctx.persist_control_status:
            ctx.persist_control_status(control_id)
        if ctx.log_action:
            ctx.log_action(user or "unknown", "CONTROL_STATUS",
                           f"{control_id}: {old.get('status', '미정')} → {status}")
        return record

    @app.get("/controls/detail/{control_id}/evidence.pdf", tags=["Compliance"])
    def control_evidence_pdf_route(control_id: str, request: Request) -> Any:
        """증적 문서 PDF — 자산 인벤토리 + 문서화 증적을 표로. admin·security 전용."""
        _require_ev(request)
        from mori_soc.services.control_catalog import evidence_document_pdf
        user = ctx.get_session_username(request) if ctx.get_session_username else ""
        doc = _evidence_document(control_id, user or "")
        if doc is None:
            raise HTTPException(status_code=404, detail=f"control '{control_id}' not found")
        from mori_soc.util import request_lang
        try:
            pdf = evidence_document_pdf(doc, lang=request_lang(request))
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        safe = control_id.replace("/", "_")
        return pdf_response(pdf, f"mori-evidence-{safe}")

    @app.get("/controls/detail/{control_id}/evidence.csv", tags=["Compliance"])
    def control_evidence_csv_route(control_id: str, request: Request) -> Any:
        """증적 문서 CSV — 자산 인벤토리 표 + 문서화 증적 표. admin·security 전용."""
        _require_ev(request)
        from mori_soc.services.control_catalog import evidence_document_csv
        user = ctx.get_session_username(request) if ctx.get_session_username else ""
        doc = _evidence_document(control_id, user or "")
        if doc is None:
            raise HTTPException(status_code=404, detail=f"control '{control_id}' not found")
        safe = control_id.replace("/", "_")
        from mori_soc.util import request_lang
        return csv_text_response(evidence_document_csv(doc, request_lang(request)), f"mori-evidence-{safe}")

    def _fw_label(fw: str) -> str:
        return {"isms-p": "ISMS-P", "iso27001": "ISO27001"}.get(fw, fw or "기타")

    def _safe_name(s: str, n: int = 60) -> str:
        s = str(s or "").strip()
        for ch in '/\\:*?"<>|\n\r\t':
            s = s.replace(ch, "_")
        s = s.replace("..", "_").lstrip(".")  # ZIP 경로 탈출(zip-slip)·숨김 이름 방지
        return (s[:n] or "_").strip()

    @app.get("/controls/evidence-bundle.zip", tags=["Compliance"])
    def evidence_bundle_zip(request: Request, scope: str = "mapped") -> Any:
        """전 통제 증적 문서를 폴더별(프레임워크/통제)로 담은 ZIP 한방 다운로드. admin·security.

        scope=mapped(기본): 증적 소스가 있거나 문서화 증적이 있는 통제만. scope=all: 전 통제.
        각 통제 폴더에 evidence.pdf + evidence.csv, 루트에 INDEX.csv.
        """
        _require_ev(request)
        import io as io_mod
        import zipfile

        from mori_soc.api.http_helpers import audit_chain_meta, bundle_signing
        from mori_soc.services.control_catalog import (
            evidence_document_csv,
            evidence_document_pdf,
        )
        from mori_soc.services.evidence_bundle import (
            BundleWriter,
            bundle_headers,
            bundle_ledger_note,
        )
        secret, key_id = bundle_signing()   # 운영 모드 + 서명 키 없음 → 503(통제 문서를 만들기 전에 거절)
        user = ctx.get_session_username(request) if ctx.get_session_username else ""
        from mori_soc.util import request_lang
        bundle_lang = request_lang(request)
        catalog = _merged_catalog()
        host_lists = _evidence_host_lists()
        bundle_scan_hosts = _trivy_scan_hosts()
        metrics = _source_metrics(limit=200)
        ev_by_control: dict[str, int] = {}
        for r in (ctx.control_evidence or {}).values():
            if not counts_as_evidence(r):
                continue
            ev_by_control[r.get("control_id", "")] = ev_by_control.get(r.get("control_id", ""), 0) + 1
        want_all = str(scope).strip() == "all"
        index_rows = [["control_id", "title_ko", "framework", "assets", "records"]]
        n = 0
        now_ts = _now_iso()
        buf = io_mod.BytesIO()
        # 스트리밍(M2): 통제별 PDF/CSV 를 생성 즉시 ZIP 에 쓰고 바이트는 버린다(files dict 미보관 → 메모리 절약).
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            writer = BundleWriter(z, secret=secret, key_id=key_id)
            for c in catalog.get("controls", []):
                cid = c.get("id")
                if not cid:
                    continue
                has_ev = bool(c.get("evidence_sources"))
                has_rec = ev_by_control.get(cid, 0) > 0
                if not want_all and not (has_ev or has_rec):
                    continue
                doc = _evidence_document(cid, user or "", host_lists=host_lists,
                                         metrics=metrics, catalog=catalog, scan_hosts=bundle_scan_hosts)
                if doc is None:
                    continue
                folder = f"{_safe_name(_fw_label(c.get('framework')), 20)}/{_safe_name(cid, 24)}_{_safe_name(c.get('title_ko') or c.get('title_en'), 40)}"
                try:
                    writer.add(f"{folder}/evidence.pdf", evidence_document_pdf(doc, lang=bundle_lang))
                except RuntimeError:
                    pass  # reportlab 미설치 시 PDF 생략(CSV는 유지)
                writer.add(f"{folder}/evidence.csv", to_utf8_bom(evidence_document_csv(doc, bundle_lang)))
                index_rows.append([cid, c.get("title_ko", ""), _fw_label(c.get("framework")),
                                   len(doc["inventory"]), len(doc["records"])])
                n += 1
            sio = io_mod.StringIO()
            safe_writer(sio).writerows(index_rows)
            writer.add("INDEX.csv", to_utf8_bom(sio.getvalue()))
            manifest = writer.finalize(
                generated_at=now_ts,
                extra={"bundle": "evidence-bundle", "scope": str(scope), "controls": n, **audit_chain_meta(request)})
        if ctx.log_action:
            # 번들 해시 · 서명 여부 · 키를 원장에 — 나중에 들고 온 zip 이 그때 내보낸 그 번들인지 맞춰 볼 수 있다
            ctx.log_action(user or "system", "EVIDENCE_BUNDLE_ZIP", f"{scope}: {n}건 {bundle_ledger_note(manifest)}")
        # 온보딩 체크리스트 마지막 스텝(감사 패키지 내보내기) 완료 신호 — 최초 1회만 기록.
        if str(ctx.settings.get("onboarding_bundle_exported", "")).strip().lower() not in ("1", "true", "yes"):
            ctx.settings["onboarding_bundle_exported"] = "true"
            if ctx.persist_setting:
                try:
                    ctx.persist_setting("onboarding_bundle_exported", user or "system")
                except Exception:
                    pass  # 온보딩 진행 표기는 부가 기능 — 저장 실패로 번들 다운로드를 막지 않는다
        ts = file_stamp()[:8]   # 표시 시간대의 날짜(YYYYMMDD) — UTC 날짜면 한국 새벽에 받은 번들이 전날로 찍힌다
        return StreamingResponse(iter([buf.getvalue()]), media_type="application/zip",
                                 headers={"Content-Disposition": f'attachment; filename="mori-evidence-bundle-{ts}.zip"',
                                          **bundle_headers(manifest)})

    # ── M2-8: 카탈로그 정본 편집 (admin 전용) ─────────────────────────────────────
    _CATALOG_FIELDS = ("framework", "version", "domain", "section", "title_ko", "title_en",
                       "intent_ko", "intent_en", "evidence_hint_ko", "evidence_hint_en")

    def _save_catalog_control(payload: dict[str, Any], actor: str, origin: str = "manual") -> dict[str, Any]:
        control_id = str(payload.get("id", "")).strip()
        if not control_id:
            raise HTTPException(status_code=400, detail="id 가 필요합니다.")
        title = str(payload.get("title_ko", "")).strip() or str(payload.get("title_en", "")).strip()
        if not title:
            raise HTTPException(status_code=400, detail="title_ko(또는 title_en)가 필요합니다.")
        srcs = payload.get("evidence_sources") or []
        if isinstance(srcs, str):
            srcs = [s.strip() for s in srcs.replace(";", ",").split(",") if s.strip()]
        tags = payload.get("tags") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.replace(";", ",").split(",") if t.strip()]
        rec: dict[str, Any] = {"control_id": control_id, "op": "upsert",
                               "framework": str(payload.get("framework", "custom")).strip() or "custom",
                               "evidence_sources": [str(s).strip().lower() for s in srcs],
                               "tags": [str(t) for t in tags],
                               "status": str(payload.get("status", "draft")).strip() or "draft",
                               "origin": origin, "updated_by": actor}
        for f in _CATALOG_FIELDS:
            if f in payload:
                rec[f] = str(payload.get(f) or "").strip()
        ctx.catalog_edits[control_id] = rec
        if ctx.persist_catalog_edit:
            ctx.persist_catalog_edit(control_id)
        return rec

    @app.post("/controls", tags=["Compliance"])
    def create_or_edit_control(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """통제 추가/수정(오버레이 upsert). admin 전용. 재싱크에도 유지."""
        actor = _require_catalog_admin(request)
        rec = _save_catalog_control(payload, actor)
        if ctx.log_action:
            ctx.log_action(actor, "CATALOG_CONTROL_UPSERT", f"{rec['control_id']}: {rec.get('title_ko','')}")
        return rec

    @app.delete("/controls/{control_id}", tags=["Compliance"])
    def delete_control(control_id: str, request: Request) -> dict[str, Any]:
        """통제 삭제. admin 전용. admin이 만든 통제면 오버레이 제거, base 통제면 숨김(op=delete)."""
        actor = _require_catalog_admin(request)
        from mori_soc.services.control_catalog import load_catalog
        base_ids = {c.get("id") for c in load_catalog().get("controls", [])}
        existing = ctx.catalog_edits.get(control_id)
        if control_id in base_ids:
            ctx.catalog_edits[control_id] = {"control_id": control_id, "op": "delete",
                                             "framework": "", "origin": "manual", "updated_by": actor}
            if ctx.persist_catalog_edit:
                ctx.persist_catalog_edit(control_id)
            action = "hidden"
        elif existing is not None:
            ctx.catalog_edits.pop(control_id, None)
            if ctx.delete_catalog_edit:
                ctx.delete_catalog_edit(control_id)
            action = "deleted"
        else:
            raise HTTPException(status_code=404, detail=f"control '{control_id}' not found")
        if ctx.log_action:
            ctx.log_action(actor, "CATALOG_CONTROL_DELETE", f"{control_id} ({action})")
        return {"ok": True, "id": control_id, "action": action}

    def _env_claude_key() -> str:
        return (os.getenv("MORI_ANTHROPIC_API_KEY", "") or os.getenv("ANTHROPIC_API_KEY", "")).strip()

    def _resolved_claude_key() -> str:
        """env 우선 → 없으면 어드민이 저장한 DB 키(ui_settings)."""
        return _env_claude_key() or str((ctx.settings or {}).get(ANTHROPIC_KEY_SETTING, "") or "").strip()

    @app.get("/controls/claude-key", tags=["Compliance"])
    def get_claude_key(request: Request) -> dict[str, Any]:
        """Claude API 키 설정 상태(마스킹). admin 전용. 실제 키는 절대 반환하지 않음."""
        _require_catalog_admin(request)
        env_key = _env_claude_key()
        db_key = str((ctx.settings or {}).get(ANTHROPIC_KEY_SETTING, "") or "").strip()
        key = env_key or db_key
        source = "env" if env_key else ("db" if db_key else "none")
        return {
            "configured": bool(key),
            "source": source,
            "masked": (("…" + key[-4:]) if len(key) >= 4 else "····") if key else "",
            "env_locked": bool(env_key),  # env 로 잠겨 있으면 UI 저장은 비활성(env가 이김)
        }

    @app.put("/controls/claude-key", tags=["Compliance"])
    def put_claude_key(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """Claude API 키 저장/삭제(ui_settings). admin 전용. 빈 문자열이면 삭제."""
        actor = _require_catalog_admin(request)
        key = str(payload.get("api_key", "") or "").strip()
        ctx.settings[ANTHROPIC_KEY_SETTING] = key
        if ctx.persist_setting:
            ctx.persist_setting(ANTHROPIC_KEY_SETTING, actor)
        if ctx.log_action:
            ctx.log_action(actor, "CATALOG_CLAUDE_KEY", "set" if key else "cleared")
        return {"ok": True, "configured": bool(key)}

    @app.post("/controls/import-nlp", tags=["Compliance"])
    def import_controls_nlp(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """법령/고시 자연어 텍스트 → 통제 초안 변환 & 저장(draft). admin 전용.

        {text, framework?, id_prefix?}. Claude API 키가 있으면 정확 구조화, 없으면 휴리스틱.
        결과는 draft 로 저장되어 카탈로그에 바로 뜨고, admin이 검토·수정한다.
        """
        actor = _require_catalog_admin(request)
        from mori_soc.services.catalog_nlp import parse_regulation_text
        text = str(payload.get("text", "")).strip()
        if not text:
            raise HTTPException(status_code=400, detail="text 가 필요합니다.")
        framework = str(payload.get("framework", "custom")).strip() or "custom"
        prefix = str(payload.get("id_prefix", "REG")).strip() or "REG"
        result = parse_regulation_text(text, framework=framework, id_prefix=prefix,
                                       api_key=_resolved_claude_key())
        saved = []
        for c in result["controls"]:
            saved.append(_save_catalog_control(c, actor, origin="nlp"))
        if ctx.log_action:
            ctx.log_action(actor, "CATALOG_NLP_IMPORT", f"{result['method']}: {len(saved)}건 ({framework})")
        return {"method": result["method"], "count": len(saved),
                "controls": [{"id": c["control_id"], "title_ko": c.get("title_ko", "")} for c in saved]}

    # ── 코드 보안 리뷰 원격 트리거 (Option A — dispatch) ──────────────────────────
    @app.post("/controls/code-review/scan", tags=["Compliance"])
    def request_code_review_scan(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """고객 GitHub 레포의 보안 리뷰를 원격 실행. admin·security.

        {repo_url, github_token, ref?, workflow?}. GitHub workflow_dispatch 로 대상 레포의
        code-review-semgrep.yml(무료) 을 트리거하면, 스캔은 **그 레포 CI 러너**에서 돌고 결과는
        /ingest/code-review 로 돌아온다. MORI 는 코드를 clone/스캔하지 않으며 토큰도
        저장하지 않는다(이 호출에만 사용).
        """
        _require_ev(request)
        from mori_soc.services.code_review_dispatch import (
            dispatch_workflow,
            parse_github_repo,
        )

        repo_url = str(payload.get("repo_url", "")).strip()
        token = str(payload.get("github_token", "")).strip()
        ref = str(payload.get("ref", "") or "main").strip() or "main"
        # 온디맨드(UI) 스캔 기본 = 무료 Semgrep(SAST)로 기존 코드 전체 감사.
        # (유료 Claude 심층 리뷰를 원하면 payload.workflow=code-review-fullscan.yml)
        workflow = str(payload.get("workflow", "") or "code-review-semgrep.yml").strip() or "code-review-semgrep.yml"
        if not repo_url:
            raise HTTPException(status_code=400, detail="repo_url 이 필요합니다.")
        if not token:
            raise HTTPException(status_code=400, detail="github_token 이 필요합니다.")
        try:
            owner, repo = parse_github_repo(repo_url)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        # MORI 자기 URL 을 dispatch 입력으로 주입 → 고객은 MORI_INGEST_URL 시크릿 불필요(3→2).
        mori_url = str(payload.get("mori_ingest_url", "")).strip() or os.getenv("MORI_PUBLIC_URL", "").strip()
        inputs = {"mori_ingest_url": mori_url} if mori_url else None
        try:
            dispatch_workflow(owner, repo, token, ref=ref, workflow=workflow, inputs=inputs)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"GitHub 워크플로 실행 실패: {exc}") from exc
        user = ctx.get_session_username(request) if ctx.get_session_username else ""
        if ctx.log_action:
            # 토큰은 절대 기록하지 않는다 — owner/repo/ref 만.
            ctx.log_action(user or "system", "CODE_REVIEW_SCAN", f"{owner}/{repo}@{ref} ({workflow})")
        return {"ok": True, "owner": owner, "repo": repo, "workflow": workflow, "ref": ref}

    # ── M2-8: 통제별 수기 증적 레코드 (admin·security) ────────────────────────────
    @app.get("/controls/detail/{control_id}/evidence-records", tags=["Compliance"])
    def list_evidence_records(control_id: str, request: Request) -> dict[str, Any]:
        _require_ev(request)
        rows = sorted(_evidence_for(control_id),
                      key=lambda r: str(r.get("collected_at") or r.get("created_at") or ""), reverse=True)
        return {"control_id": control_id, "records": rows, "total": len(rows)}

    @app.post("/controls/detail/{control_id}/evidence-records", tags=["Compliance"])
    def add_evidence_record(control_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """수기 증적 기록 추가 {title, body?, collected_by?, collected_at?, reference?}. admin·security."""
        _require_ev(request)
        _require_known_control(control_id)
        import uuid
        title = str(payload.get("title", "")).strip()
        if not title:
            raise HTTPException(status_code=400, detail="title 이 필요합니다.")
        user = ""
        if ctx.get_session_username:
            user = ctx.get_session_username(request) or ""
        collected_at = str(payload.get("collected_at", "")).strip()
        if collected_at and _parse_date(collected_at) is None:
            raise HTTPException(status_code=400, detail="collected_at must be YYYY-MM-DD")
        rec = {
            "id": str(uuid.uuid4()), "control_id": control_id, "title": title,
            "body": str(payload.get("body", "")).strip(),
            "collected_by": str(payload.get("collected_by", "")).strip() or user,
            "collected_at": collected_at or datetime.now(tz=timezone.utc).strftime("%Y-%m-%d"),
            "reference": str(payload.get("reference", "")).strip(), "source": "manual",
            "created_at": datetime.now(tz=timezone.utc).isoformat(), "created_by": user or "unknown",
        }
        _persist_evidence(rec)
        if ctx.log_action:
            ctx.log_action(user or "unknown", "CONTROL_EVIDENCE_ADD", f"{control_id}: {title}")
        return rec

    # ── M2-8: 실증적 자동 스냅샷 (상세값 캡처 + 일정 자동화) ───────────────────────
    def _evidence_host_lists() -> dict[str, list[dict[str, str]]]:
        """소스별 실제 호스트 목록(hostname·ip·status) — 스냅샷에 '몇 개'가 아니라 '어떤 호스트'.

        crosscheck 와 동일하게 alias + host_id 접두어(pc-=fleet, server-=zabbix)로 분류.
        """
        try:
            store = get_query_service().store
        except Exception:
            return {}
        fleet_ids: set[str] = set()
        zbx_ids: set[str] = set()
        for alias in getattr(store, "host_aliases", []) or []:
            if getattr(alias, "source", "") == "fleet":
                fleet_ids.add(alias.host_id)
            elif getattr(alias, "source", "") == "zabbix":
                zbx_ids.add(alias.host_id)
        for h in getattr(store, "hosts", []):
            hid = getattr(h, "host_id", "")
            if hid.startswith("pc-") and hid not in fleet_ids and hid not in zbx_ids:
                fleet_ids.add(hid)
            elif hid.startswith("server-") and hid not in zbx_ids and hid not in fleet_ids:
                zbx_ids.add(hid)

        def _real(h: Any) -> bool:
            # 실제 인벤토리 자산만(스캔 아티팩트·미현행 항목 제외) — IP가 있거나 상태가 확인된 것
            return bool(getattr(h, "primary_ip", "")) or getattr(h, "status", "") in ("online", "offline", "stale")

        def _row(h: Any) -> dict[str, str]:
            return {"hostname": getattr(h, "hostname", "") or "(unknown)",
                    "ip": getattr(h, "primary_ip", "") or "-", "status": getattr(h, "status", "") or ""}
        hosts = [h for h in getattr(store, "hosts", []) if _real(h)]
        fleet = sorted((_row(h) for h in hosts if getattr(h, "host_id", "") in fleet_ids), key=lambda r: r["hostname"])
        zbx = sorted((_row(h) for h in hosts if getattr(h, "host_id", "") in zbx_ids), key=lambda r: r["hostname"])
        return {"fleet": fleet, "zabbix": zbx}

    def _compose_snapshot_body(detail: dict[str, Any], status: dict[str, Any],
                               host_lists: dict[str, list[dict[str, str]]]) -> str:
        """통제 detail(+상태)을 상세 증적 본문으로 조립 — 라이브 실호스트 목록 + 메타 + 이행상태."""
        c = detail.get("control", {})
        lines: list[str] = []
        head = f"[{c.get('id','')}] {c.get('title_ko') or c.get('title_en') or ''}"
        fw = "ISMS-P" if c.get("framework") == "isms-p" else ("ISO 27001:2022" if c.get("framework") == "iso27001" else str(c.get("framework", "")))
        lines.append(f"■ 통제: {head} ({fw})")
        if c.get("intent_ko"):
            lines.append(f"· 취지: {c.get('intent_ko')}")
        if c.get("evidence_hint_ko"):
            lines.append(f"· 증적 힌트: {c.get('evidence_hint_ko')}")
        st = (status or {}).get("status") or "미정"
        stmeta = " · ".join(x for x in [f"이행상태: {st}",
                 f"담당: {status.get('owner')}" if status.get("owner") else "",
                 f"기한: {status.get('due_date')}" if status.get("due_date") else ""] if x)
        lines.append(f"· {stmeta}")
        lines.append("")
        lines.append("■ 실증적 (수집 시점):")
        any_ev = False
        excluded: list[str] = []
        for e in detail.get("evidence_live", []):
            summ = e.get("summary_ko") or e.get("summary_en") or ""
            if e.get("state") != SOURCE_CONNECTED:
                # 미연결·오류·관련 기록 없음 — 근거가 아니다. 수치 대신 빠진 이유만 따로 적는다(P0-1·2)
                excluded.append(f"  ({e.get('label_ko') or e.get('source','')}) {summ}")
                continue
            if summ:
                any_ev = True
                lines.append(f"  [{e.get('label_ko') or e.get('source','')}] {summ}")
            # fleet/zabbix 는 '몇 개'가 아니라 실제 호스트 목록을 직접 나열
            src_hosts = host_lists.get(e.get("source", ""))
            if src_hosts:
                for hrow in src_hosts:
                    meta = " · ".join(x for x in [hrow.get("ip", ""), hrow.get("status", "")] if x and x != "-")
                    lines.append(f"    - {hrow['hostname']}" + (f" ({meta})" if meta else ""))
            else:
                for row in (e.get("breakdown") or []):
                    lines.append(f"    - {row.get('label','')}: {row.get('value','')}")
                if e.get("more"):
                    lines.append(f"    … 외 {e.get('more')}건")
        if not any_ev:
            lines.append("  (현재 수집된 라이브 증적 없음)")
        if excluded:
            lines += ["", "■ 근거에서 제외한 소스:", *excluded]
        return "\n".join(lines)

    def _snapshot_control(control_id: str, detail: dict[str, Any], user: str,
                          host_lists: dict[str, list[dict[str, str]]], kind: str = "auto") -> dict[str, Any] | None:
        """detail 로부터 상세 스냅샷 증적 레코드 생성·영속. kind: auto(수동) | scheduled(일정).

        근거로 쓸 수 있는 소스(연결됨)가 하나도 없으면 만들지 않고 None — 근거 없는 증적 금지(P0).
        """
        import uuid
        if not any(e.get("state") == SOURCE_CONNECTED for e in detail.get("evidence_live", [])):
            return None
        status = ctx.control_status.get(control_id, {})
        now = datetime.now(tz=timezone.utc)
        today = now.strftime("%Y-%m-%d")
        label = "실증적 자동 스냅샷" if kind == "auto" else "실증적 정기 스냅샷"
        rec = {
            "id": str(uuid.uuid4()), "control_id": control_id,
            "title": f"{label} ({today})", "body": _compose_snapshot_body(detail, status, host_lists),
            "collected_by": user or "system", "collected_at": today,
            "reference": f"auto:{kind} 라이브 증적 스냅샷", "source": "auto",
            "created_at": now.isoformat(), "created_by": user or "system",
        }
        _persist_evidence(rec)
        return rec

    @app.post("/controls/detail/{control_id}/evidence-records/auto", tags=["Compliance"])
    def auto_evidence_snapshot(control_id: str, request: Request) -> dict[str, Any]:
        """실증적(현재) 라이브 집계를 날짜 찍힌 **상세** 증적 레코드로 자동 스냅샷. admin·security.

        휘발성 라이브 증적(Fleet 자산·Zabbix 경보·계정·매핑 등)을 전 엔티티 상세로 캡처해
        수기 증적처럼 영속화한다. 심사 대비 '이 날 이만큼의 증적이 있었다' 시점 증거.
        """
        _require_ev(request)
        from mori_soc.services.control_catalog import build_control_detail
        detail = build_control_detail(control_id, gaps=_live_gaps(), metrics=_source_metrics(limit=200),
                                      catalog=_merged_catalog())
        if detail is None:
            raise HTTPException(status_code=404, detail=f"control '{control_id}' not found")
        user = ctx.get_session_username(request) if ctx.get_session_username else ""
        rec = _snapshot_control(control_id, detail, user or "", _evidence_host_lists(), kind="auto")
        if rec is None:
            why = " / ".join(f"{e.get('label_ko') or e.get('source')}: {e.get('summary_ko')}" for e in detail.get("evidence_live", []))
            raise HTTPException(status_code=409, detail="근거로 쓸 수 있는 증적 소스가 없어 스냅샷을 만들지 않았습니다. "
                                                        + (why or "이 통제에는 증적 소스가 매핑되어 있지 않습니다."))
        if ctx.log_action:
            ctx.log_action(user or "system", "CONTROL_EVIDENCE_AUTO", control_id)
        return rec

    # ── 일정 자동 스냅샷 (admin 설정 — off/daily/weekly/monthly) ───────────────────
    _SNAP_SCHEDULES = ("off", "daily", "weekly", "monthly")
    _SNAP_PERIOD_DAYS = {"daily": 1, "weekly": 7, "monthly": 30}
    _SNAP_SCHED_KEY = "evidence_snapshot_schedule"
    _SNAP_SCOPE_KEY = "evidence_snapshot_scope"
    _SNAP_LAST_KEY = "evidence_snapshot_last_run"

    def _snap_cfg() -> tuple[str, str, str]:
        s = ctx.settings or {}
        sched = str(s.get(_SNAP_SCHED_KEY, "off")).strip() or "off"
        if sched not in _SNAP_SCHEDULES:
            sched = "off"
        scope = str(s.get(_SNAP_SCOPE_KEY, "mapped")).strip() or "mapped"
        if scope not in ("mapped", "all"):
            scope = "mapped"
        return sched, scope, str(s.get(_SNAP_LAST_KEY, "")).strip()

    def _snap_due(now: datetime) -> bool:
        sched, _scope, last = _snap_cfg()
        if sched == "off":
            return False
        if not last:
            return True
        try:
            lastdt = datetime.fromisoformat(last.replace("Z", "+00:00"))
            if lastdt.tzinfo is None:
                lastdt = lastdt.replace(tzinfo=timezone.utc)
        except ValueError:
            return True
        return (now - lastdt).total_seconds() >= _SNAP_PERIOD_DAYS[sched] * 86400

    def _run_bulk_snapshot(user: str, kind: str) -> int:
        """전 통제(또는 매핑된 통제) 일괄 상세 스냅샷. 반환: 생성 건수."""
        from mori_soc.services.control_catalog import build_control_detail
        _sched, scope, _last = _snap_cfg()
        now = datetime.now(tz=timezone.utc)
        catalog = _merged_catalog()
        gaps = _live_gaps()
        metrics = _source_metrics(limit=200)
        host_lists = _evidence_host_lists()
        count = 0
        # scope 와 무관하게 증적 소스 없는·draft 통제는 건너뛴다(B3). "all" 은 이제 "mapped" 와 같은 대상.
        for cid in bulk_snapshot_targets(catalog):
            detail = build_control_detail(cid, gaps=gaps, metrics=metrics, catalog=catalog)
            if detail is None:
                continue
            if _snapshot_control(cid, detail, user or "system", host_lists, kind=kind) is not None:
                count += 1
        ctx.settings[_SNAP_LAST_KEY] = now.isoformat()
        if ctx.persist_setting:
            ctx.persist_setting(_SNAP_LAST_KEY, user or "system")
        if ctx.log_action:
            ctx.log_action(user or "system", "EVIDENCE_SNAPSHOT_BULK", f"{kind}: {count}건 ({scope})")
        return count

    @app.post("/controls/evidence/reclassify-unmapped", tags=["Compliance"])
    def reclassify_unmapped_snapshots(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """증적 소스 없는·draft 통제에 찍힌 자동 스냅샷을 참고 기록으로 재분류(B3 정리). admin 전용.

        {apply: false}(기본) = 대상 건수·ID 만 돌려준다(dry-run). {apply: true} = classification 을
        "reference" 로 적고 classification_history 에 누가·언제·왜를 남긴다. 원본 기록(source·reference)과
        content_hash 는 그대로다(삭제·수정 아님). 증적 집계에서만 빠진다. 감사 로그 EVIDENCE_RECLASSIFY 기록.
        apply 는 JSON boolean 만 받는다("false" 같은 문자열은 400).
        """
        ctx.require_role(request, {"admin"}, detail="증적 재분류는 admin 전용입니다.")
        apply = (payload or {}).get("apply", False)
        if not isinstance(apply, bool):
            raise HTTPException(status_code=400, detail="apply 는 JSON boolean(true/false)이어야 합니다.")
        return _reclassify_unmapped(ctx.session_username(request) or "admin", apply)

    def _reclassify_unmapped(user: str, apply: bool) -> dict[str, Any]:
        targets = unmapped_snapshot_records(ctx.control_evidence or {}, _merged_catalog())
        if apply and targets:
            now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for rec in targets:
                classify_as_reference(rec, by=user, reason="증적 소스 없는·draft 통제의 자동 스냅샷", at=now)
                if ctx.persist_control_evidence:
                    ctx.persist_control_evidence(rec["id"])
            if ctx.log_action:
                ctx.log_action(user, "EVIDENCE_RECLASSIFY", f"{len(targets)}건 → reference (증적 소스 없는·draft 통제)")
        controls = sorted({str(r.get("control_id")) for r in targets})
        return {"apply": apply, "count": len(targets), "controls": controls,
                "ids": [r.get("id") for r in targets][:500]}

    ctx.reclassify_unmapped_evidence = _reclassify_unmapped

    def _evidence_controls() -> list[str]:
        return sorted({str(r.get("control_id")) for r in (ctx.control_evidence or {}).values() if counts_as_evidence(r)})

    @app.post("/controls/evidence/void-invalid", tags=["Compliance"])
    def void_invalid_evidence(body: EvidenceVoidBody, request: Request) -> dict[str, Any]:
        """근거 없이 만들어진 증적을 '무효'로 표시(원본·해시 유지, 집계·내보내기에서 제외). admin 전용.

        대상: ① 연결된 적 없는 소스의 수치가 적힌 자동 스냅샷 ② 통제와 무관한 공통 운영 기록 요약이
        적힌 자동 스냅샷 ③ ``repos`` 로 지정한 심사 범위 밖 저장소의 코드 리뷰.
        {apply: false}(기본) = 대상 건수·통제 목록·사유와 적용 전후 '증적 있음' 통제 목록만 돌려준다.
        {apply: true} = classification="void" + classification_history 에 누가·언제·왜. 감사 로그 EVIDENCE_VOID.
        {undo: true} = 무효 기록을 되돌린다(이력은 남는다). {resnapshot: true} = 무효 처리한 통제 중
        연결된 소스가 있는 통제는 새 규칙으로 스냅샷을 다시 찍는다. apply·undo·resnapshot 은 JSON boolean 만(아니면 422).
        """
        ctx.require_role(request, {"admin"}, detail="증적 무효 처리는 admin 전용입니다.")
        flags = {"apply": body.apply, "undo": body.undo, "resnapshot": body.resnapshot}
        repos = body.repos
        from mori_soc.services.control_catalog import _SOURCE_META, build_control_detail
        from mori_soc.services.evidence import (
            classify_as_void,
            is_void_record,
            restore_void,
            void_reasons,
        )
        user = ctx.session_username(request) or "admin"
        now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        before = _evidence_controls()
        records = list((ctx.control_evidence or {}).values())
        metrics = _source_metrics(limit=200)
        if flags["undo"]:
            targets = [(r, ["무효 처리 되돌리기"]) for r in records if is_void_record(r)]
        else:
            # 지금 한 번도 수집된 적 없는 소스만 — 연결 상태를 알 수 없으면(metrics 없음) 아무것도 잡지 않는다
            labels = {_SOURCE_META[s]["ko"]: s for s in ("trivy", "zabbix", "wazuh", "fleet", "loki")
                      if (metrics.get(s) or {}).get("state") == SOURCE_NOT_COLLECTED}
            scope = frozenset(r.strip() for r in repos if r.strip())
            targets = [(r, why) for r in records if counts_as_evidence(r)
                       and (why := void_reasons(r, unconnected_labels=labels, out_of_scope_repos=scope))]
        targets.sort(key=lambda t: (str(t[0].get("control_id")), str(t[0].get("created_at"))))
        target_ids = {t[0].get("id") for t in targets}
        controls = sorted({str(r.get("control_id")) for r, _ in targets})
        if flags["undo"]:
            after = sorted(set(before) | set(controls))
        else:
            after = sorted({str(r.get("control_id")) for r in records
                            if counts_as_evidence(r) and r.get("id") not in target_ids})
        by_reason: dict[str, int] = {}
        for _r, why in targets:
            for w in why:
                by_reason[w] = by_reason.get(w, 0) + 1
        resnapshot: list[str] = []
        if flags["apply"] and targets:
            for rec, why in targets:
                (restore_void if flags["undo"] else classify_as_void)(rec, by=user, reason=" / ".join(why), at=now)
                if ctx.persist_control_evidence:
                    ctx.persist_control_evidence(rec["id"])
            if flags["resnapshot"] and not flags["undo"]:
                catalog, gaps, host_lists = _merged_catalog(), _live_gaps(), _evidence_host_lists()
                for cid in controls:
                    detail = build_control_detail(cid, gaps=gaps, metrics=metrics, catalog=catalog)
                    if detail and _snapshot_control(cid, detail, user, host_lists, kind="auto") is not None:
                        resnapshot.append(cid)
                after = sorted(set(after) | set(resnapshot))
            if ctx.log_action:
                ctx.log_action(user, "EVIDENCE_VOID", f"{len(targets)}건 {'void → evidence (되돌리기)' if flags['undo'] else '→ void'}"
                                                      f" · 통제 {len(controls)}개 · 재스냅샷 {len(resnapshot)}개")
        return {**flags, "count": len(targets), "controls": controls, "by_reason": by_reason,
                "evidence_controls_before": before, "evidence_controls_after": after,
                "controls_losing_evidence": sorted(set(before) - set(after)),
                "resnapshot_controls": resnapshot,
                "records": [{"id": r.get("id"), "control_id": r.get("control_id"), "title": r.get("title"),
                             "collected_at": r.get("collected_at"), "reasons": why} for r, why in targets][:500]}

    @app.get("/controls/evidence/voided", tags=["Compliance"])
    def list_voided_evidence(request: Request) -> dict[str, Any]:
        """무효 처리된 증적 목록 — 원본 기록과 무효 사유 이력(누가·언제·왜). admin·security."""
        _require_ev(request)
        from mori_soc.services.evidence import is_void_record
        rows = sorted((r for r in (ctx.control_evidence or {}).values() if is_void_record(r)),
                      key=lambda r: (str(r.get("control_id")), str(r.get("created_at"))))
        return {"total": len(rows), "records": rows}

    _snap_busy = threading.Lock()

    def _scheduled_snapshot_job() -> None:
        def _once() -> None:
            # 다른 프로세스가 방금 돌렸을 수 있다 — DB 의 마지막 실행 시각으로 다시 판단(중복 증적 방지).
            if ctx.state_repo is not None:
                last = ctx.state_repo.load_settings().get(_SNAP_LAST_KEY)
                if last:
                    ctx.settings[_SNAP_LAST_KEY] = last
            if _snap_due(datetime.now(tz=timezone.utc)):
                n = _run_bulk_snapshot("system", "scheduled")
                logger.info("[evidence] scheduled snapshot ran: %s controls", n)
        try:
            if ctx.state_repo is not None:
                ctx.state_repo.run_exclusive("evidence_snapshot", _once)
            else:
                _once()
        except Exception as exc:  # pragma: no cover - best effort
            logger.warning("[evidence] scheduled snapshot skipped: %s", exc)
        finally:
            _snap_busy.release()

    def _maybe_run_scheduled_snapshot() -> None:
        """부팅/열람 시 일정 도래하면 일괄 스냅샷(최선노력) — 화면 요청을 붙잡지 않게 백그라운드로."""
        if not _snap_due(datetime.now(tz=timezone.utc)) or not _snap_busy.acquire(blocking=False):
            return
        threading.Thread(target=_scheduled_snapshot_job, name="mori-evidence-snapshot", daemon=True).start()

    @app.get("/controls/evidence-snapshot/config", tags=["Compliance"])
    def get_snapshot_config(request: Request) -> dict[str, Any]:
        """일정 자동 스냅샷 설정 조회. admin 전용."""
        _require_catalog_admin(request)
        sched, scope, last = _snap_cfg()
        return {"schedule": sched, "scope": scope, "last_run": last,
                "schedules": list(_SNAP_SCHEDULES), "due": _snap_due(datetime.now(tz=timezone.utc))}

    @app.post("/controls/evidence-snapshot/config", tags=["Compliance"])
    def set_snapshot_config(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """일정 자동 스냅샷 설정 {schedule: off|daily|weekly|monthly, scope: mapped|all}. admin 전용."""
        actor = _require_catalog_admin(request)
        sched = str(payload.get("schedule", "")).strip()
        if sched not in _SNAP_SCHEDULES:
            raise HTTPException(status_code=400, detail=f"schedule must be one of {list(_SNAP_SCHEDULES)}")
        scope = str(payload.get("scope", "mapped")).strip()
        if scope not in ("mapped", "all"):
            scope = "mapped"
        ctx.settings[_SNAP_SCHED_KEY] = sched
        ctx.settings[_SNAP_SCOPE_KEY] = scope
        if ctx.persist_setting:
            ctx.persist_setting(_SNAP_SCHED_KEY, actor)
            ctx.persist_setting(_SNAP_SCOPE_KEY, actor)
        if ctx.log_action:
            ctx.log_action(actor, "EVIDENCE_SNAPSHOT_CONFIG", f"{sched} ({scope})")
        return {"schedule": sched, "scope": scope}

    @app.post("/controls/evidence-snapshot/run", tags=["Compliance"])
    def run_bulk_snapshot_now(request: Request) -> dict[str, Any]:
        """지금 전 통제(설정 scope) 일괄 스냅샷 실행. admin 전용."""
        actor = _require_catalog_admin(request)
        count = _run_bulk_snapshot(actor, "manual")
        return {"ok": True, "count": count}

    # ── 월간 접속기록 점검 (안전조치 제8조: 월 1회 이상 점검) ──────────────────────
    _LOG_REVIEW_CONTROLS = ("2.9.4", "A.8.15")

    def _log_review_records() -> list[dict[str, Any]]:
        return sorted([r for r in (ctx.control_evidence or {}).values() if r.get("source") == "log_review"],
                      key=lambda r: str(r.get("collected_at") or ""), reverse=True)

    @app.get("/compliance/log-review", tags=["Compliance"])
    def get_log_review(request: Request) -> dict[str, Any]:
        """접속기록 보존현황 + 월간 점검 이력. admin·security."""
        _require_ev(request)
        recs = _log_review_records()
        this_month = datetime.now(tz=timezone.utc).strftime("%Y-%m")
        done = any(str(r.get("collected_at", "")).startswith(this_month) for r in recs)
        return {"retention": _log_retention_status(), "this_month": this_month,
                "reviewed_this_month": done, "controls": list(_LOG_REVIEW_CONTROLS),
                "history": [{"month": str(r.get("collected_at", ""))[:7], "collected_at": r.get("collected_at"),
                             "by": r.get("collected_by"), "title": r.get("title"),
                             "control_id": r.get("control_id")} for r in recs][:24]}

    @app.post("/compliance/log-review/run", tags=["Compliance"])
    def run_log_review(request: Request) -> dict[str, Any]:
        """이번 달 접속기록 점검 수행 — 보존현황 스냅샷을 로그 통제 증적으로 적립. admin·security."""
        _require_ev(request)
        import uuid
        user = ctx.get_session_username(request) if ctx.get_session_username else ""
        ret = _log_retention_status()
        now = datetime.now(tz=timezone.utc)
        today, month = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m")
        badge = "충족" if ret.get("ok") else ("측정 불가" if not ret.get("observed") else "미달")
        lines = [f"■ 접속기록 월간 점검 ({month}) — 안전성 확보조치 기준 제8조",
                 f"· 목표 보존기간: {ret['target_days']}일" + (" (개인정보 처리: 2년 기준)" if ret.get("personal") else ""),
                 (f"· 로그 저장소(Loki) 보관 범위: {ret['span_days']}일 → {badge}" if ret.get("observed")
                  else f"· 로그 저장소(Loki) 보관 범위: 측정 불가 (Loki {ret.get('loki_state') or 'not_configured'})"),
                 "· 참고 — MORI 가 관측한 이벤트 범위(로그 보관기간 아님):"]
        for r in ret.get("sources", []):
            lines.append(f"   - {r['source']}: 최古 {r['oldest'] or '-'} · {r['span_days']}일 · {r['count']}건")
        lines.append("· 이상징후 검토: (심야접근·대량조회·미승인IP 등 검토 결과 기입)")
        lines.append("· 점검 결론: 로그시스템 retention 설정 증빙과 대조 후 적정성 판단")
        body = "\n".join(lines)
        ids = {c.get("id") for c in _merged_catalog().get("controls", [])}
        created = 0
        for cid in _LOG_REVIEW_CONTROLS:
            if cid not in ids:
                continue
            rec = {"id": str(uuid.uuid4()), "control_id": cid, "title": f"접속기록 월간 점검 ({month})",
                   "body": body, "collected_by": user or "system", "collected_at": today,
                   "reference": "log_review 제8조 월1회 점검", "source": "log_review",
                   "created_at": now.isoformat(), "created_by": user or "system"}
            _persist_evidence(rec)
            created += 1
        if ctx.log_action:
            ctx.log_action(user or "system", "LOG_REVIEW_RUN", f"{month}: {created} controls")
        return {"ok": True, "month": month, "created": created, "retention": ret}

    # ── SoA (ISO 27001 적용선언서, clause 6.1.3) — 카탈로그 + control_status 조립 ──────
    def _soa_rows() -> list[dict[str, Any]]:
        from mori_soc.services.soa import build_soa_rows
        # 증적 기록은 지표 스냅샷의 통제별 묶음(참고 기록 제외) — 통제 표 · PDCA 와 같은 숫자를 쓴다
        return build_soa_rows(_merged_catalog(), ctx.control_status, ctx.metric_snapshot().evidence.by_control)

    @app.get("/compliance/soa", tags=["Compliance"])
    def compliance_soa(request: Request) -> dict[str, Any]:
        """ISO 27001 적용선언서(SoA) — 통제별 적용여부·근거·이행상태·증적 기록. admin·security."""
        _require_ev(request)
        from mori_soc.services.soa import soa_summary
        rows = _soa_rows()
        return {"rows": rows, "summary": soa_summary(rows)}

    @app.get("/compliance/soa.csv", tags=["Compliance"])
    def compliance_soa_csv(request: Request) -> Any:
        _require_ev(request)
        from mori_soc.services.soa import soa_to_csv
        from mori_soc.util import request_lang
        return csv_text_response(soa_to_csv(_soa_rows(), request_lang(request)), "mori-soa")

    @app.get("/compliance/soa.pdf", tags=["Compliance"])
    def compliance_soa_pdf(request: Request) -> Any:
        _require_ev(request)
        from mori_soc.services.soa import soa_summary, soa_to_pdf
        from mori_soc.util import request_lang
        rows = _soa_rows()
        try:
            pdf = soa_to_pdf(rows, soa_summary(rows), request_lang(request))
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"SoA PDF unavailable: {exc}") from exc
        return pdf_response(pdf, "mori-soa")

    @app.delete("/controls/detail/{control_id}/evidence-records/{evidence_id}", tags=["Compliance"])
    def delete_evidence_record(control_id: str, evidence_id: str, request: Request) -> dict[str, Any]:
        _require_ev(request)
        rec = ctx.control_evidence.get(evidence_id)
        if rec is None or rec.get("control_id") != control_id:
            raise HTTPException(status_code=404, detail="증적 레코드를 찾을 수 없습니다.")
        # 현재 승인된 증적 집합에 속한 레코드는 지우지 않는다(승인본 근거 보존). 먼저 철회(revoked)해야 한다.
        # 참고 기록은 집합 밖이라 잠그지 않는다.
        if counts_as_evidence(rec):
            _, cur_hash = _control_evidence_state(control_id)
            approvals = ctx.state_repo.load_evidence_approvals(control_id) if ctx.state_repo is not None else []
            if _current_approval_status(approvals, cur_hash)[0] == "approved":
                raise HTTPException(status_code=409,
                                    detail="승인된 증적 집합에 속한 레코드는 삭제할 수 없습니다. 승인을 철회(revoked)한 뒤 삭제하세요.")
        ctx.control_evidence.pop(evidence_id, None)
        if ctx.delete_control_evidence:
            ctx.delete_control_evidence(evidence_id)
        user = ctx.get_session_username(request) if ctx.get_session_username else ""
        if ctx.log_action:
            ctx.log_action(user or "unknown", "CONTROL_EVIDENCE_DELETE", f"{control_id}: {rec.get('title','')}")
        return {"ok": True, "id": evidence_id}

    @app.get("/compliance/pdca/pending.csv", tags=["Compliance"])
    def compliance_pdca_pending_csv() -> Any:
        """미조치 / 기한 초과 항목(PDCA Do 단계)을 CSV로 다운로드."""
        from mori_soc.util import display_tz_label, fmt_local
        try:
            payload = build_pdca_payload(get_query_service(), metrics=ctx.metric_snapshot())
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"compliance pdca unavailable: {exc}") from exc
        header_map = {
            "source": "출처",
            "control_id": "통제ID",
            "entity_type": "대상유형",
            "entity_id": "대상",
            "status": "상태",
            "owner": "담당자",
            "checked_at": f"점검일시 ({display_tz_label()})",
            "remediation_due_at": "조치기한",
            "overdue": "기한초과",
            "note": "비고",
        }
        fieldnames = list(header_map.keys())
        rows_csv = []
        for item in payload.get("pending_remediations", []):
            row = {k: item.get(k, "") for k in fieldnames}
            row["overdue"] = "예" if item.get("overdue") else "아니오"
            row["checked_at"] = fmt_local(item.get("checked_at") or "")   # 표시 시간대(JSON 은 UTC 그대로)
            rows_csv.append(row)
        return csv_streaming_response(rows_csv, header_map, "mori-pdca-pending")

    @app.get("/compliance/crosscheck", tags=["Compliance"])
    def compliance_crosscheck() -> dict[str, Any]:
        """소스 간 교차 검증 데이터."""
        try:
            return build_crosscheck_payload(get_query_service(), metrics=ctx.metric_snapshot())
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"crosscheck unavailable: {exc}") from exc

    # ── Compliance Reports (증적 Export) ────────────────────────────────────
    @app.get("/compliance/reports", tags=["Compliance"])
    def compliance_reports_list(request: Request) -> dict[str, Any]:
        """사용 가능한 증적 리포트 타입 목록 — 이 사용자가 받을 수 있는 것만."""
        def _can(rt: str) -> bool:
            try:
                if rt == "risk_register":
                    ctx.require_admin_or_security(request, detail="")
                elif rt == "account_privilege":
                    ctx.require_account_view(request)
            except HTTPException:
                return False
            return True

        labels = {
            "asset_inspection": "자산 점검 리포트",
            "account_privilege": "계정/권한 점검 리포트",
            "log_collection_status": "로그 수집 상태 리포트",
            "vulnerability_assessment": "취약점 점검 리포트",
            "risk_register": "위험성 평가 대장",
            "monthly_operations": "월간 운영 리포트",
        }
        return {
            "report_types": [
                {
                    "id": rt,
                    "label": labels.get(rt, rt),
                    "url_json": f"/compliance/reports/{rt}",
                    "url_csv": f"/compliance/reports/{rt}?format=csv",
                    "url_pdf": f"/compliance/reports/{rt}?format=pdf",
                }
                for rt in REPORT_TYPES if _can(rt)
            ]
        }

    @app.get("/compliance/reports/{report_type}", tags=["Compliance"])
    def compliance_report_get(report_type: str, request: Request, format: str = "json") -> Any:
        """증적 리포트 생성. format=json|csv|pdf (그 밖의 값은 400), 없는 리포트 종류는 404."""
        if report_type not in REPORT_TYPES:
            raise HTTPException(status_code=404, detail=f"Unknown report type: {report_type}. Valid: {', '.join(REPORT_TYPES)}")
        format = require_format(format, "json", "csv", "pdf")
        # 화면 권한과 같은 선 — 위험 대장은 위험평가 역할, 계정 권한 보고서는 계정 열람 역할만.
        if report_type == "risk_register":
            ctx.require_admin_or_security(request, detail="위험 대장은 admin/security 전용입니다.")
        elif report_type == "account_privilege":
            ctx.require_account_view(request)
        try:
            if report_type == "risk_register":
                # 위험 대장은 store 밖 risk_register + asset_owners 를 함께 사용
                report = build_risk_register_report(
                    get_query_service(), ctx.risk_register, ctx.asset_owners, metrics=ctx.metric_snapshot(),
                )
            else:
                report = generate_report(report_type, get_query_service(), metrics=ctx.metric_snapshot())
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"report generation failed: {exc}") from exc
        if report_type == "monthly_operations":
            # 로컬 계정 수치는 계정 탭과 같은 선 — 계정 열람 역할이 아니면 싣지 않는다(디렉터리 계정 수는 그대로)
            try:
                ctx.require_account_view(request)
            except HTTPException:
                report["identity"] = {k: v for k, v in report["identity"].items() if not k.startswith("local_")}
        # 내려받는 파일은 화면 언어 하나로(?lang= · mori_lang 쿠키) — 머리글 · 상태 문구가 한국어 또는 영어
        from mori_soc.util import request_lang
        lang = request_lang(request)
        if format == "csv":
            return csv_text_response(report_to_csv(report, lang), f"mori-{report_type.replace('_', '-')}")
        if format == "pdf":
            try:
                pdf_bytes = report_to_pdf(report, lang)
            except RuntimeError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"PDF rendering failed: {exc}") from exc
            return pdf_response(pdf_bytes, f"mori-{report_type.replace('_', '-')}")
        return report

    # 부팅 시 일정 도래하면 일괄 스냅샷(재기동으로 월간 트리거 커버). 실패해도 앱 기동 계속.
    _maybe_run_scheduled_snapshot()


__all__ = ["register_compliance"]
