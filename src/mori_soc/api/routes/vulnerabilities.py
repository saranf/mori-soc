"""Per-vulnerability action routes (Task J-4b6).

Registers the vulnerability plan / exception endpoints on ``ctx.app``. Handler
bodies — and the four block-local helpers (``_vuln_action_default``,
``_vuln_exists``, ``_vuln_lookup``, ``_record_vuln_audit``) — are verbatim from
the original ``create_app`` closures; only the unpacking preamble (binding shared
stores + the ``get_query_service`` / ``get_session_username`` helpers from
:class:`RouteContext`) is new.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.payloads import _isoformat
from mori_soc.api.routes.context import RouteContext
from mori_soc.api.routes.settings import read_risk_doa
from mori_soc.api.schemas import VulnExceptionBody, VulnPlanBody, VulnRiskBody
from mori_soc.services.risk_assessment import (
    assess_risk,
    effective_importance,
    exception_expired,
    grade_from_axes,
    vuln_risk,
)

# 위험처리 결정 허용값: 조치/수용/이관/회피 (+ 미정)
_TREATMENTS = {"", "mitigate", "accept", "transfer", "avoid"}


def register_vulnerabilities(ctx: RouteContext) -> None:
    app = ctx.app
    get_query_service = ctx.get_query_service
    asset_audit_log = ctx.asset_audit_log
    vuln_actions = ctx.vuln_actions
    asset_owners = ctx.asset_owners
    risk_register = ctx.risk_register
    _get_session_username = ctx.get_session_username
    _persist_asset_audit = ctx.persist_asset_audit
    _persist_vuln_action = ctx.persist_vuln_action
    _persist_risk_assessment = ctx.persist_risk_assessment

    def _vuln_action_default(vuln_id: str) -> dict[str, Any]:
        return {
            "vuln_id": vuln_id,
            "plan_text": "", "plan_target_date": "", "plan_updated_by": "",
            "exception_until": "", "exception_reason": "", "exception_updated_by": "",
            "updated_at": None,
        }

    def _vuln_exists(vuln_id: str) -> bool:
        for v in get_query_service().store.vulnerabilities:
            if v.vuln_id == vuln_id:
                return True
        return False

    _actor = ctx.actor

    def _stored_action(vuln_id: str) -> dict[str, Any]:
        """그 취약점 **건**(호스트 · CVE · 패키지)에 저장된 조치 기록 사본 — 재스캔으로 행 id 가 바뀌어도 이어받는다.

        저장은 요청받은 vuln_id 아래에 하지만(가장 최근 기록이 그 건의 답), 읽을 때는 같은 건의 다른 행에 적힌 것도 본다.
        """
        stored = ctx.metric_snapshot().stored_action(vuln_id)
        return {**_vuln_action_default(vuln_id), **(stored or {}), "vuln_id": vuln_id}

    def _stored_risk(vuln_id: str) -> dict[str, Any] | None:
        stored = ctx.metric_snapshot().stored_risk(vuln_id)
        return {**stored, "vuln_id": vuln_id} if stored is not None else None

    def _vuln_lookup(vuln_id: str) -> tuple[Any, str, str]:
        """vuln_id → (vuln_obj, hostname, cve_label) 반환. 없으면 (None, "", vuln_id)."""
        store_ = get_query_service().store
        for v in store_.vulnerabilities:
            if v.vuln_id == vuln_id:
                hostname = next((h.hostname for h in store_.hosts if h.host_id == v.host_id), v.host_id)
                return v, hostname, (v.cve or vuln_id)
        return None, "", vuln_id

    def _record_vuln_audit(
        hostname: str,
        cve_label: str,
        old_entry: dict[str, Any],
        new_entry: dict[str, Any],
        changed_by: str,
        now_str: str,
        fields: tuple[str, ...],
    ) -> None:
        """vuln_actions 변경분을 asset_audit_log에 기록한다."""
        if not hostname:
            return
        for fld in fields:
            old_val = old_entry.get(fld, "")
            new_val = new_entry.get(fld, "")
            if old_val == new_val:
                continue
            audit_entry = {
                "log_id": str(uuid.uuid4()),
                "hostname": hostname,
                "field": f"vuln_{fld} [{cve_label}]",
                "old_value": old_val,
                "new_value": new_val,
                "changed_by": changed_by,
                "changed_at": now_str,
            }
            asset_audit_log.append(audit_entry)
            _persist_asset_audit(audit_entry)

    @app.get("/vulnerabilities/{vuln_id}/action", tags=["Vulnerabilities"])
    def vuln_action_get(vuln_id: str) -> Any:
        if not _vuln_exists(vuln_id):
            raise HTTPException(status_code=404, detail="vulnerability not found")
        return _stored_action(vuln_id)

    @app.put("/vulnerabilities/{vuln_id}/plan", tags=["Vulnerabilities"])
    def vuln_plan_upsert(vuln_id: str, body: VulnPlanBody, request: Request) -> Any:
        payload = body.as_payload()
        ctx.require_tab(request, "assets", detail="조치계획은 자산 탭 권한이 있는 사용자만 수정할 수 있습니다.")
        vuln_obj, hostname, cve_label = _vuln_lookup(vuln_id)
        if vuln_obj is None:
            raise HTTPException(status_code=404, detail="vulnerability not found")
        old_entry = _stored_action(vuln_id)
        entry = old_entry | {"vuln_id": vuln_id}
        entry["plan_text"] = str(payload.get("plan_text", "")).strip()
        entry["plan_target_date"] = str(payload.get("plan_target_date", "")).strip()
        entry["plan_updated_by"] = _actor(request, payload.get("plan_updated_by"))
        entry["updated_at"] = _isoformat(datetime.now(tz=timezone.utc))
        vuln_actions[vuln_id] = entry
        _persist_vuln_action(vuln_id)
        changed_by = entry["plan_updated_by"]
        _record_vuln_audit(hostname, cve_label, old_entry, entry, changed_by, entry["updated_at"], ("plan_text", "plan_target_date"))
        return entry

    @app.put("/vulnerabilities/{vuln_id}/exception", tags=["Vulnerabilities"])
    def vuln_exception_upsert(vuln_id: str, body: VulnExceptionBody, request: Request) -> Any:
        payload = body.as_payload()
        ctx.require_admin_or_security(request, detail="위험 예외 승인은 admin/security 전용입니다.")
        vuln_obj, hostname, cve_label = _vuln_lookup(vuln_id)
        if vuln_obj is None:
            raise HTTPException(status_code=404, detail="vulnerability not found")
        old_entry = _stored_action(vuln_id)
        entry = old_entry | {"vuln_id": vuln_id}
        entry["exception_until"] = str(payload.get("exception_until", "")).strip()
        entry["exception_reason"] = str(payload.get("exception_reason", "")).strip()
        entry["exception_updated_by"] = _actor(request, payload.get("exception_updated_by"))
        entry["updated_at"] = _isoformat(datetime.now(tz=timezone.utc))
        vuln_actions[vuln_id] = entry
        _persist_vuln_action(vuln_id)
        changed_by = entry["exception_updated_by"]
        _record_vuln_audit(hostname, cve_label, old_entry, entry, changed_by, entry["updated_at"], ("exception_until", "exception_reason"))
        return entry

    @app.delete("/vulnerabilities/{vuln_id}/exception", tags=["Vulnerabilities"])
    def vuln_exception_clear(vuln_id: str, request: Request) -> Any:
        ctx.require_admin_or_security(request, detail="위험 예외 해제는 admin/security 전용입니다.")
        vuln_obj, hostname, cve_label = _vuln_lookup(vuln_id)
        if vuln_obj is None:
            raise HTTPException(status_code=404, detail="vulnerability not found")
        if ctx.metric_snapshot().stored_action(vuln_id) is None:
            return {"ok": True}
        # 같은 건의 다른 행에 적힌 예외도 해제된다 — 지운 기록을 이 vuln_id 아래에 새로 적어 그것이 가장 최근 기록이 되게 한다
        old_entry = _stored_action(vuln_id)
        entry = dict(old_entry)
        entry["exception_until"] = ""
        entry["exception_reason"] = ""
        entry["exception_updated_by"] = ""
        entry["updated_at"] = _isoformat(datetime.now(tz=timezone.utc))
        vuln_actions[vuln_id] = entry
        _persist_vuln_action(vuln_id)
        changed_by = _get_session_username(request) or "unknown"
        _record_vuln_audit(hostname, cve_label, old_entry, entry, changed_by, entry["updated_at"], ("exception_until", "exception_reason"))
        return {"ok": True, "vuln_id": vuln_id}

    # ── 위험성 평가 (Risk Assessment, R-3) ────────────────────────────────────
    def _risk_default(vuln_id: str) -> dict[str, Any]:
        return {
            "vuln_id": vuln_id, "impact": 0, "likelihood": 0, "score": 0, "level": "",
            "treatment": "", "accept_reason": "", "accept_approver": "",
            "residual_level": "", "review_due": "", "assessed_by": "",
            "assessed_at": None, "updated_at": None,
        }

    def _effective_importance(hostname: str) -> tuple[str, str]:
        """자산 중요도와 그 출처를 반환.

        Returns:
            (importance, source) — source ∈ {"owner"(담당자 수동지정),
            "auto"(호스트명 자동분류)}. payloads.py의 override 규칙과 동일.
        """
        return effective_importance(hostname, asset_owners)

    def _exception_expired(vuln_id: str) -> bool:
        """등록된 예외(exception_until)가 오늘 이전이면 만료(통제 공백)로 본다 — 그 건에 저장된 예외 기준."""
        return exception_expired(vuln_id, {vuln_id: _stored_action(vuln_id)})

    def _suggest_risk(vuln_obj: Any, hostname: str, vuln_id: str) -> dict[str, Any]:
        """현재 데이터로 자동 산정한 위험등급(제안값). 저장하지 않는다.

        ``provenance``: 이 등급이 '어떤 데이터/소스 기반'인지 — 어드민이 근거를
        추적할 수 있도록 스캐너 소스·자산·패키지·버전·중요도 출처를 함께 싣는다.
        """
        importance, importance_source = _effective_importance(hostname)
        severity = getattr(vuln_obj, "severity", "info")
        fixed_version = getattr(vuln_obj, "fixed_version", None)
        fixed_available = bool(fixed_version)
        exception_expired = _exception_expired(vuln_id)
        assessment = assess_risk(
            importance, severity,
            fixed_available=fixed_available, exception_expired=exception_expired,
        )
        detected_at = getattr(vuln_obj, "detected_at", None)
        return {
            **assessment.to_dict(),
            "inputs": {
                "importance": importance, "severity": severity,
                "fixed_available": fixed_available, "exception_expired": exception_expired,
            },
            "provenance": {
                "data_source": getattr(vuln_obj, "source", ""),   # trivy / fleet (어떤 스캐너 DB 기반인지)
                "hostname": hostname,
                "host_id": getattr(vuln_obj, "host_id", ""),
                "cve": getattr(vuln_obj, "cve", None) or vuln_id,
                "package_name": getattr(vuln_obj, "package_name", None) or "",
                "installed_version": getattr(vuln_obj, "installed_version", None) or "",
                "fixed_version": fixed_version or "",
                "detected_at": _isoformat(detected_at) if detected_at else None,
                "importance": importance,
                "importance_source": importance_source,   # owner(담당자 지정) / auto(자동분류)
                "raw_ref": getattr(vuln_obj, "raw_ref", None) or "",
            },
        }

    @app.get("/vulnerabilities/{vuln_id}/risk", tags=["Vulnerabilities"])
    def vuln_risk_get(vuln_id: str, request: Request) -> Any:
        ctx.require_admin_or_security(request, detail="위험평가 열람은 admin/security 전용입니다.")
        vuln_obj, hostname, _cve = _vuln_lookup(vuln_id)
        if vuln_obj is None:
            raise HTTPException(status_code=404, detail="vulnerability not found")
        suggestion = _suggest_risk(vuln_obj, hostname, vuln_id)
        stored = _stored_risk(vuln_id)
        if stored is not None:
            return {**stored, "suggested": False, "suggestion": suggestion}
        # 미평가: 제안값을 기본 레코드에 얹어 돌려준다(저장 전).
        return {
            **_risk_default(vuln_id),
            "impact": suggestion["impact"], "likelihood": suggestion["likelihood"],
            "score": suggestion["score"], "level": suggestion["level"],
            "suggested": True, "suggestion": suggestion,
        }

    @app.put("/vulnerabilities/{vuln_id}/risk", tags=["Vulnerabilities"])
    def vuln_risk_upsert(vuln_id: str, body: VulnRiskBody, request: Request) -> Any:
        payload = body.as_payload()
        ctx.require_admin_or_security(request, detail="위험평가는 admin/security 전용입니다.")
        vuln_obj, hostname, cve_label = _vuln_lookup(vuln_id)
        if vuln_obj is None:
            raise HTTPException(status_code=404, detail="vulnerability not found")

        # 영향도·발생가능성: 둘 다 주어지면 수동 산정, 아니면 자동 제안값 사용.
        if payload.get("impact") is not None and payload.get("likelihood") is not None:
            try:
                impact_in = int(payload["impact"])
                likelihood_in = int(payload["likelihood"])
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="impact/likelihood must be integers 1..3") from exc
            if not (1 <= impact_in <= 3 and 1 <= likelihood_in <= 3):
                raise HTTPException(status_code=400, detail="impact/likelihood must be in 1..3")
            assessment = grade_from_axes(impact_in, likelihood_in)
        else:
            s = _suggest_risk(vuln_obj, hostname, vuln_id)
            assessment = grade_from_axes(s["impact"], s["likelihood"])

        treatment = str(payload.get("treatment", "")).strip()
        if treatment not in _TREATMENTS:
            raise HTTPException(status_code=400, detail=f"treatment must be one of {sorted(_TREATMENTS - {''})}")

        old_entry = _stored_risk(vuln_id) or _risk_default(vuln_id)
        now_str = _isoformat(datetime.now(tz=timezone.utc))
        assessed_by = _actor(request, payload.get("assessed_by"))
        entry = {
            "vuln_id": vuln_id,
            "impact": assessment.impact, "likelihood": assessment.likelihood,
            "score": assessment.score, "level": assessment.level,
            "treatment": treatment,
            "accept_reason": str(payload.get("accept_reason", "")).strip(),
            "accept_approver": str(payload.get("accept_approver", "")).strip(),
            "residual_level": str(payload.get("residual_level", "")).strip(),
            "review_due": str(payload.get("review_due", "")).strip(),
            "assessed_by": assessed_by,
            "assessed_at": old_entry.get("assessed_at") or now_str,
            "updated_at": now_str,
        }
        risk_register[vuln_id] = entry
        _persist_risk_assessment(vuln_id)
        _record_vuln_audit(
            hostname, cve_label, old_entry, entry, assessed_by, now_str,
            ("level", "treatment"),
        )
        return entry

    @app.get("/vulnerabilities/risk-summary", tags=["Vulnerabilities"])
    def vuln_risk_summary(request: Request, source: str = "") -> Any:
        """전체 취약점의 위험등급 집계 — 3×3 매트릭스 히트맵 + 등급별 카운트 + 목록.

        저장된 평가가 있으면 그 값을, 없으면 자동 제안값을 쓴다(assessed 플래그로 구분).
        matrix[r][c]: r = 영향도(상→0, 중→1, 하→2 행), c = 발생가능성(하→0, 중→1, 상→2 열).
        """
        ctx.require_admin_or_security(request, detail="위험평가 열람은 admin/security 전용입니다.")
        # 식·집계는 지표 스냅샷(risk) 하나 — 호스트 위험점수(risk.host)와 같은 행에서 나온다(I6).
        # cells: 칸별 점수·등급·건수·기본 수용 건수, level_by_score: 점수 → 등급(화면이 다시 계산하지 않게).
        return ctx.metric_snapshot().risk.summary(source.strip().lower())

    @app.post("/vulnerabilities/mark-duplicates", tags=["Vulnerabilities"])
    def vuln_mark_duplicates(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """재스캔 중복으로 닫힌 Trivy 취약점 행을 표시한다(scripts/cleanup_duplicate_vulnerabilities.py). admin 전용.

        {apply: false}(기본) = 대상 건수·호스트별 건수·ID 만 돌려준다(dry-run, 아무것도 바꾸지 않음).
        {apply: true} = 대상 행에 resolved_reason = "duplicate_superseded" 를 적는다. 행은 지우지 않고 resolved_at 도
        그대로다 — "해결" 통계(취약점 리포트·월간 리포트)에서만 빠진다. 감사 로그 VULN_DUPLICATE_MARK 기록.
        판정 규칙은 services/vuln_duplicates.py. apply 는 JSON boolean 만 받는다.
        """
        ctx.require_role(request, {"admin"}, detail="중복 취약점 정리는 admin 전용입니다.")
        apply = (payload or {}).get("apply", False)
        if not isinstance(apply, bool):
            raise HTTPException(status_code=400, detail="apply 는 JSON boolean(true/false)이어야 합니다.")
        return _mark_duplicates(ctx.session_username(request) or "admin", apply)

    def _mark_duplicates(user: str, apply: bool) -> dict[str, Any]:
        import os

        from mori_soc.services.vuln_duplicates import (
            DUPLICATE_SUPERSEDED,
            SOURCE,
            identity_row,
            superseded_duplicates,
        )

        # 고정 주입된 서비스(인메모리 · 테스트)면 그 스토어를, 아니면 조회와 같은 DB 를 본다
        db = "" if ctx.service is not None else os.getenv("MORI_DATABASE_URL", "").strip()
        repo, by_id = None, {}
        if db:
            from mori_soc.repositories import PostgresRepository
            repo = PostgresRepository(db)
            rows = repo.vulnerability_identity_rows(SOURCE)
        else:   # 인메모리 백엔드 — 스토어의 행을 그대로 본다
            store_ = get_query_service().store
            names = {h.host_id: h.hostname for h in store_.hosts}
            by_id = {v.vuln_id: v for v in store_.vulnerabilities if v.source == SOURCE}
            rows = [identity_row(v, names.get(v.host_id, v.host_id)) for v in by_id.values()]
        targets = superseded_duplicates(rows)
        ids = [r["vuln_id"] for r in targets]
        marked = 0
        if apply and ids:
            if repo is not None:
                marked = repo.mark_vulnerabilities_resolved_reason(ids, DUPLICATE_SUPERSEDED)
            else:
                for vid in ids:
                    by_id[vid].resolved_reason = DUPLICATE_SUPERSEDED
                marked = len(ids)
            if ctx.log_action:
                ctx.log_action(user, "VULN_DUPLICATE_MARK",
                               f"{marked}건 → resolved_reason={DUPLICATE_SUPERSEDED} (Trivy 재스캔 중복, 삭제 없음)")
        by_host: dict[str, int] = {}
        for r in targets:
            by_host[str(r["hostname"])] = by_host.get(str(r["hostname"]), 0) + 1
        resolved = [r for r in rows if r["resolved_at"] is not None]
        return {
            "apply": apply, "count": len(targets), "marked": marked, "reason": DUPLICATE_SUPERSEDED, "source": SOURCE,
            "resolved_rows": len(resolved),                                         # 닫힌 Trivy 행 전체
            "already_marked": sum(1 for r in resolved if r["resolved_reason"] == DUPLICATE_SUPERSEDED),
            "open_rows": len(rows) - len(resolved),
            "by_host": dict(sorted(by_host.items(), key=lambda kv: (-kv[1], kv[0]))), "ids": ids[:500],
        }

    ctx.mark_duplicate_vulnerabilities = _mark_duplicates

__all__ = ["register_vulnerabilities"]
