"""Asset routes (Task J-4b14).

Registers the asset collection board (``/assets`` + CSV export), the on-demand
refresh trigger (``/assets/refresh``), and the asset-owner CRUD endpoints
(``/assets/owners`` …) on ``ctx.app``. Handler bodies — including the lazy poller
imports inside ``/assets/refresh`` — are verbatim from the original ``create_app``
closures; only the unpacking preamble (binding shared stores + the
``get_query_service`` / ``get_session_username`` helpers from
:class:`RouteContext`) and the module-level ``logger`` are new.
"""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse

from mori_soc.api.http_helpers import require_format
from mori_soc.api.payloads import _assets_csv, _isoformat, build_assets_payload
from mori_soc.api.routes.context import RouteContext

logger = logging.getLogger("mori_soc.api")

_REFRESH_COOLDOWN_S = 30.0
_last_refresh: dict[str, float] = {}  # source -> monotonic 시각(동기 폴링 연타 방지)


def register_assets(ctx: RouteContext) -> None:
    app = ctx.app
    get_query_service = ctx.get_query_service
    asset_owners = ctx.asset_owners
    asset_audit_log = ctx.asset_audit_log
    action_plans = ctx.action_plans
    vuln_actions = ctx.vuln_actions
    _get_session_username = ctx.get_session_username
    _persist_asset_owner = ctx.persist_asset_owner
    _delete_asset_owner = ctx.delete_asset_owner
    _persist_asset_audit = ctx.persist_asset_audit

    # ── Asset Owners ─────────────────────────────────────────────────────────
    @app.get("/assets/owners", tags=["Assets"])
    def owners_list() -> Any:
        return {"owners": list(asset_owners.values())}

    # ── 인증범위 태그·커버리지(#12) — 인증범위 자산 중 기술 신호 커버 비율 ─────────────────
    @app.get("/assets/scope-coverage", tags=["Assets"])
    def scope_coverage() -> Any:
        """자산 범위 태그별 커버리지 + 인증범위 자산의 모니터링 커버 비율.

        풀 범위관리 모듈이 아니라 태그 + 커버리지만(모리다움 — 작게, 증적 중심).
        """
        from mori_soc.services.scope_coverage import (
            DEFAULT_SCOPE_TAGS,
            compute_scope_coverage,
        )
        store = None
        try:
            store = get_query_service().store
            monitored = [str(h.hostname) for h in store.hosts if h.hostname]
        except Exception:
            monitored = []
        cov = compute_scope_coverage(asset_owners.values(), monitored)
        cov["known_tags"] = list(DEFAULT_SCOPE_TAGS)
        # "담당자 없음" KPI 는 등록 자산이 아니라 수집된 전체 자산 기준(B8)
        hosts = ctx.metric_snapshot().hosts if store is not None else None
        cov["assets_without_owner"] = len(hosts.without_owner) if hosts is not None else 0
        # total_assets 는 담당자 기록 수(등록한 자산)다 — 수집된 자산 수(collected_assets)와 다른 모집단이라 같이 싣는다.
        # 예전엔 "등록 자산 0" 만 보여, 자산이 2대 수집돼 있는데 자산이 없는 것처럼 읽혔다(QA 2026-12-19).
        cov["collected_assets"] = hosts.assets_total if hosts is not None else 0
        return cov

    def _audit(hostname: str, field: str, old_val: str, new_val: str, changed_by: str, now_str: str) -> None:
        entry = {"log_id": str(uuid.uuid4()), "hostname": hostname, "field": field,
                 "old_value": old_val, "new_value": new_val, "changed_by": changed_by, "changed_at": now_str}
        asset_audit_log.append(entry)
        _persist_asset_audit(entry)

    def _upsert_owner(payload: dict[str, Any], changed_by: str) -> dict[str, Any]:
        """자산 담당자 1건 upsert(변경 감사 포함). 단건 API·CSV import 공통 사용."""
        hostname = str(payload.get("hostname", "")).strip()
        if not hostname:
            raise HTTPException(status_code=400, detail="hostname is required")
        now_str = _isoformat(datetime.now(tz=timezone.utc))
        old_entry = asset_owners.get(hostname, {})
        entry = {
            "hostname": hostname,
            "owner": str(payload.get("owner", old_entry.get("owner", ""))).strip(),
            "category": str(payload.get("category", old_entry.get("category", ""))).strip(),
            "importance": str(payload.get("importance", old_entry.get("importance", ""))).strip(),
            "exception_until": str(payload.get("exception_until", old_entry.get("exception_until", ""))).strip(),
            "exception_reason": str(payload.get("exception_reason", old_entry.get("exception_reason", ""))).strip(),
            "email": str(payload.get("email", old_entry.get("email", ""))).strip(),
            "team": str(payload.get("team", old_entry.get("team", ""))).strip(),
            "updated_at": now_str,
        }
        # 인증범위 태그(#12) — 값이 오면 정규화해 반영, 없으면 기존 유지.
        from mori_soc.services.scope_coverage import normalize_tags
        if "scope_tags" in payload:
            entry["scope_tags"] = normalize_tags(payload.get("scope_tags"))
        elif old_entry.get("scope_tags"):
            entry["scope_tags"] = normalize_tags(old_entry.get("scope_tags"))
        for field in ("owner", "category", "importance", "exception_until", "exception_reason"):
            old_val = old_entry.get(field, "")
            if entry[field] != old_val:
                _audit(hostname, field, old_val, entry[field], changed_by, now_str)
        asset_owners[hostname] = entry
        _persist_asset_owner(hostname)
        return entry

    @app.post("/assets/owners")
    def owners_upsert(payload: dict[str, Any], request: Request) -> Any:
        # 중요도·예외기한은 위험 판정·조치 목록을 바꾼다 — 취약점 예외와 같은 권한(admin·security).
        ctx.require_admin_or_security(request, detail="자산 담당자·중요도·예외 수정은 admin·security 전용입니다.")
        return _upsert_owner(payload, _get_session_username(request) or "unknown")

    # 자산 담당자 CSV 가져오기 — export(openCsvPreview)와 짝. 헤더는 한/영 별칭 허용.
    _OWNER_ALIASES: dict[str, list[str]] = {
        "hostname": ["호스트명", "host", "호스트", "장비명", "서버명"],
        "owner": ["담당자", "담당", "관리자"],
        "team": ["팀", "부서", "소속"],
        "email": ["이메일", "메일"],
        "category": ["구분", "분류", "카테고리", "용도"],
        "importance": ["중요도", "등급"],
        "scope_tags": ["인증범위", "범위태그", "scope", "범위"],
    }

    @app.get("/assets/owners/import-template.csv", tags=["Assets"])
    def owners_import_template() -> StreamingResponse:
        """자산 담당자 가져오기 양식(헤더 + 예시 1행)."""
        from mori_soc.services.csv_import import sample_csv
        example = {"hostname": "web-01", "owner": "홍길동", "team": "인프라팀",
                   "email": "hong@example.com", "category": "웹서버", "importance": "상"}
        body = sample_csv(_OWNER_ALIASES, example)
        return StreamingResponse(
            iter(["﻿" + body]), media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="mori-asset-owners-template.csv"'})

    @app.post("/assets/owners/import", tags=["Assets"])
    def owners_import(payload: dict[str, Any], request: Request) -> Any:
        """CSV 텍스트를 받아 자산 담당자를 일괄 upsert. admin·security 전용(대량 변경)."""
        ctx.require_admin_or_security(request, detail="자산 일괄 가져오기는 admin·security 전용입니다.")
        from mori_soc.services.csv_import import parse_csv
        rows, errors = parse_csv(str(payload.get("csv", "")), _OWNER_ALIASES, required=["hostname"])
        changed_by = _get_session_username(request) or "unknown"
        # 모리다움(정직): 현재 자산 목록에 없는 호스트를 표면화한다(배정은 저장하되 은폐하지 않음).
        try:
            known = {str(h.hostname).strip().lower() for h in get_query_service().store.hosts if h.hostname}
        except Exception:
            known = set()
        imported = 0
        unknown_hosts: list[str] = []
        for row in rows:
            try:
                _upsert_owner(row, changed_by)
                imported += 1
                hn = str(row.get("hostname", "")).strip()
                if known and hn.lower() not in known:
                    unknown_hosts.append(hn)
            except HTTPException as exc:
                errors.append(f"{row.get('hostname', '?')}: {exc.detail}")
        warnings: list[str] = []
        if unknown_hosts:
            shown = ", ".join(unknown_hosts[:10]) + (" …" if len(unknown_hosts) > 10 else "")
            warnings.append(
                f"현재 자산 목록에 없는 호스트 {len(unknown_hosts)}건({shown}) — 담당자 배정은 저장됐고, "
                "해당 호스트가 수집되면 자동 연결됩니다.")
        return {"imported": imported, "rows": len(rows), "errors": errors,
                "warnings": warnings, "unknown_hosts": unknown_hosts}

    @app.delete("/assets/owners/{hostname}")
    def owners_delete(hostname: str, request: Request) -> Any:
        ctx.require_admin_or_security(request, detail="자산 담당자 삭제는 admin·security 전용입니다.")
        if hostname not in asset_owners:
            raise HTTPException(status_code=404, detail="owner not found")
        old = asset_owners.pop(hostname)
        _audit(hostname, "deleted", str(old.get("owner", "")), "", _get_session_username(request) or "unknown",
               _isoformat(datetime.now(tz=timezone.utc)))
        _delete_asset_owner(hostname)
        return {"deleted": hostname}

    # ── Asset Collection Board ───────────────────────────────────────────────
    @app.get("/assets", tags=["Assets"])
    def assets_get(request: Request, format: str = "json", source: str = "all") -> Any:
        format = require_format(format, "json", "csv")
        try:
            service = get_query_service()
            snap = ctx.metric_snapshot(service)
            uname = ctx.session_username(request)
            payload = build_assets_payload(service, owners=asset_owners, plans=action_plans, vuln_actions=vuln_actions,
                                           host_risk=ctx.host_risk(request, metrics=snap), metrics=snap,
                                           profile=ctx.user_profiles.get(uname) if uname else None)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"assets unavailable: {exc}") from exc
        if format == "csv":
            valid_sources = {"fleet", "zabbix", "trivy"}
            if source not in valid_sources:
                raise HTTPException(status_code=400, detail=f"source must be one of: {', '.join(sorted(valid_sources))}")
            csv_content = _assets_csv(payload, source)
            timestamp = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            filename = f"mori-assets-{source}-{timestamp}.csv"
            return StreamingResponse(
                iter([csv_content]),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        return payload

    # ── On-demand 수집 (사용자 새로고침 시 즉시 폴링) ──────────────────────
    @app.post("/assets/refresh", tags=["Assets"])
    def assets_refresh(payload: dict[str, Any], request: Request) -> Any:
        """사용자가 새로고침 버튼을 누르면 해당 소스를 on-demand 수집한다.

        요청: ``{"source": "zabbix"}`` 또는 ``{"source": "fleet"}``
        응답: 수집 결과 상태
        """
        source = str(payload.get("source", "")).strip().lower()
        valid_sources = {"zabbix", "fleet", "wazuh", "trivy"}
        if source not in valid_sources:
            raise HTTPException(status_code=400, detail=f"source must be one of: {', '.join(sorted(valid_sources))}")
        ctx.require_tab(request, "assets", detail="수집 새로고침은 자산 탭 권한이 있는 사용자만 할 수 있습니다.")
        now = time.monotonic()
        if now - _last_refresh.get(source, -_REFRESH_COOLDOWN_S) < _REFRESH_COOLDOWN_S:
            raise HTTPException(status_code=429, detail=f"{source} 수집은 {int(_REFRESH_COOLDOWN_S)}초에 한 번만 요청할 수 있습니다.")
        _last_refresh[source] = now

        from mori_soc.pollers.fleet import FleetPoller
        from mori_soc.pollers.trivy import TrivyPoller
        from mori_soc.pollers.wazuh import WazuhPoller
        from mori_soc.pollers.zabbix import ZabbixPoller
        from mori_soc.services import EnvelopeEntityMapper as _EM

        poller_map: dict[str, type] = {
            "zabbix": ZabbixPoller,
            "fleet": FleetPoller,
            "wazuh": WazuhPoller,
            "trivy": TrivyPoller,
        }
        poller_cls = poller_map[source]
        poller = poller_cls()

        try:
            mapper = _EM()
            from mori_soc.pollers.base import _repository_from_env
            repository = _repository_from_env()
            result = poller.run_cycle(repository, mapper)
            username = _get_session_username(request) or "unknown"
            logger.info("[on-demand] %s refresh triggered by %s — %s", source, username, result.status)
            return {"status": result.status, "source": source, "message": result.message or "completed"}
        except Exception:
            logger.exception("[on-demand] %s refresh failed", source)  # 원문(내부 주소·자격 등)은 로그에만
            return {"status": "error", "source": source, "message": ""}  # 화면은 status(error) 로 표시


__all__ = ["register_assets"]
