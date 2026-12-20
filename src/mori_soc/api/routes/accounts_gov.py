"""Account governance routes — server/PC local accounts × LDAP × approvals.

- ``POST /ingest/accounts``       osquery(Fleet) push of a host's local accounts (token auth)
- ``GET  /accounts/overview``     governance findings + unified account list + IP list (admin·security)
- ``GET  /accounts/host/{key}``   one host's accounts (for the server/PC detail section)
- ``GET/POST/DELETE /accounts/approvals``  approval allow-list CRUD (admin·security)
- ``GET  /accounts/overview.csv`` access-review evidence export
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.auth import _ALL_ROLES, parse_account_view_roles
from mori_soc.api.payloads import _isoformat
from mori_soc.api.routes.context import RouteContext
from mori_soc.api.schemas import HostLinkBody
from mori_soc.services.account_recon import FINDING_KINDS, normalize_account
from mori_soc.services.csv_export import csv_streaming_response
from mori_soc.services.metrics import (
    HOST_LINK_PREFIX,
    account_governance,
    asset_hostname,
    dormant_days,
    host_links,
    pending_account_approvals,
    unlinked_account_hosts,
    z_times,
)

# 계정 수집 설정(ui_settings, schema/008). admin 이 어드민 콘솔에서 조정.
_COLLECT_ENABLED_KEY = "account_collect_enabled"   # "true"(기본) | "false"
_COLLECT_SOURCE_KEY = "account_collect_source"     # "fleet"(기본) | "script"


def register_accounts_gov(ctx: RouteContext) -> None:
    app = ctx.app
    sessions = ctx.sessions
    host_accounts = ctx.host_accounts
    account_approvals = ctx.account_approvals

    def _gov_role(request: Request) -> str | None:
        return ctx.session_role(request)   # C1 공용 추출

    def _require_gov(request: Request) -> str:
        ctx.require_account_view(request)  # 열람 역할은 동적(admin 이 조정)
        return ctx.session_username(request)

    def _require_gov_write(request: Request) -> str:
        # 열람 역할(동적)은 쓰기 권한이 아니다 — 승인 등록·승인·반려·삭제는 admin/security.
        ctx.require_admin_or_security(request, detail="계정 승인 등록·처리는 admin/security 전용입니다.")
        return ctx.session_username(request)

    def _require_admin(request: Request) -> str:
        ctx.require_role(request, {"admin"}, detail="열람 역할 조정은 admin 전용입니다.")  # C1 공용 게이트
        return ctx.session_username(request)

    def _collection_enabled() -> bool:
        """계정 수집 마스터 스위치(admin). 미설정 시 기본 켬."""
        raw = str(ctx.settings.get(_COLLECT_ENABLED_KEY, "true")).strip().lower()
        return raw not in ("false", "0", "no", "off")

    def _collection_source() -> str:
        """수집 경로. 기본 fleet(osquery via Fleet), 대안 script(push)."""
        raw = str(ctx.settings.get(_COLLECT_SOURCE_KEY, "fleet")).strip().lower()
        return raw if raw in ("fleet", "script") else "fleet"

    def _require_ingest(request: Request) -> None:
        # 수집이 꺼져 있으면 민감한 로컬 계정 인벤토리를 아예 받지 않는다(fail-closed).
        if not _collection_enabled():
            raise HTTPException(status_code=403, detail="account collection is disabled by admin")
        ctx.require_ingest_auth(request)

    def _ip_list() -> list[dict[str, Any]]:
        try:
            store = ctx.get_query_service().store
        except Exception:
            return []
        owners = ctx.asset_owners or {}
        rows = []
        for h in getattr(store, "hosts", []) or []:
            o = owners.get(h.hostname, {}) or {}
            rows.append({"hostname": h.hostname, "primary_ip": getattr(h, "primary_ip", "") or "",
                         "host_id": h.host_id, "status": getattr(h, "status", ""),
                         "team": o.get("team", "") or "", "category": o.get("category", "") or "",
                         "importance": o.get("importance", "") or ""})
        rows.sort(key=lambda r: r["hostname"])
        return rows

    def _dormant_days() -> int:
        return dormant_days(ctx.settings)

    # ── Ingest (osquery push) ─────────────────────────────────────────────────
    @app.post("/ingest/accounts", tags=["Sources"])
    def ingest_accounts(payload: dict[str, Any], request: Request,
                        hostname: str | None = None) -> dict[str, Any]:
        """osquery(Fleet) 로컬 계정 인벤토리 push. 한 호스트의 계정 집합을 통째로 교체.

        payload: {hostname|host_id, host_type?, accounts:[{username, uid, groups, sudo,
        last_login, pwd_last_change, disabled, shell, home}, ...]}
        """
        _require_ingest(request)
        host_key = (
            (hostname or "").strip()
            or request.headers.get("x-mori-hostname", "").strip()
            or str(payload.get("hostname", "")).strip()
            or str(payload.get("host_id", "")).strip()
        )
        if not host_key:
            raise HTTPException(status_code=400, detail="hostname (또는 host_id) 가 필요합니다.")
        host_type = str(payload.get("host_type", "server")).strip() or "server"
        raw = payload.get("accounts")
        if not isinstance(raw, list):
            raise HTTPException(status_code=400, detail="accounts 배열이 필요합니다.")
        accounts = [normalize_account(a, host_type) for a in raw if str(a.get("username", "")).strip()]
        host_accounts[host_key] = accounts
        if ctx.persist_host_accounts:
            ctx.persist_host_accounts(host_key)
        return {"ok": True, "host_key": host_key, "host_type": host_type, "count": len(accounts)}

    # ── Overview (governance) ─────────────────────────────────────────────────
    def _overview() -> dict[str, Any]:
        ctx.refresh_host_accounts()   # 워커(Fleet 수집기)가 DB 에 쓴 계정을 반영 — 예전엔 API 를 다시 띄워야 보였다
        now = datetime.now(tz=timezone.utc)
        # 대사 계산은 지표 서비스 한 곳(account_governance) — 계정/권한 리포트·월간 리포트가 같은 함수를 쓴다(N5).
        try:
            dir_store = ctx.get_query_service().store   # LDAP/AD 디렉터리(없으면 디렉터리 없이 대사)
        except Exception:
            dir_store = None
        result = account_governance(dir_store, host_accounts, account_approvals, ctx.settings, now)
        # 계정 호스트가 자산(Zabbix/Fleet)과 이름으로 연결되는지 — 화면에 "자산 미연결" 표시(B16)
        try:
            from mori_soc.api.payloads import asset_name_keys
            known = asset_name_keys(ctx.get_query_service().store, ctx.settings)
        except Exception:
            known = None
        links = host_links(ctx.settings)
        for row in result.get("accounts", []):
            key = str(row.get("host_key", "")).strip().lower()
            row["asset_linked"] = None if known is None else key in known
            # 관리자가 이 수집 호스트를 자산에 연결했으면 그 자산 이름(이름이 같아 저절로 이어진 것은 빈 값)
            row["linked_asset"] = links.get(key, "") if (known is not None and key in known) else ""
        result["asset_link"] = unlinked_account_hosts(host_accounts, known)
        result["host_links"] = [{"host_key": k, "asset": v} for k, v in sorted(links.items())]
        result["ip_list"] = _ip_list()
        result["dormant_days"] = _dormant_days()
        # 화면이 목록을 세지 않게 서버가 싣는다(J-18). local_privileged = privileged 의 분명한 이름 —
        # 리포트·대사의 directory_privileged_accounts(디렉터리 계정)와 다른 모집단(D-21)
        summary = result.setdefault("summary", {})
        summary["pending_approvals"] = pending_account_approvals(account_approvals)
        summary["local_privileged"] = summary.get("privileged", 0)
        return result

    @app.get("/accounts/overview", tags=["Accounts"])
    def accounts_overview(request: Request) -> dict[str, Any]:
        """접근권한 거버넌스 — findings + 통합 계정 목록 + IP 리스트. admin·security 전용."""
        _require_gov(request)
        return z_times(_overview())

    @app.get("/accounts/access-trail", tags=["Accounts"])
    def accounts_access_trail(request: Request, limit: int = 30) -> dict[str, Any]:
        """접속 발자취 — 최근 로그인·sudo 기록 **미리보기**(전체 아님, 전체는 Loki/Grafana).

        Loki(보는 층)에 최근 접속기록만 질의해 '누가·언제·어디서' 표를 만든다. 계정 거버넌스와
        같은 화면에서 계정↔실제 접속을 대조. env ``MORI_LOKI_URL`` 미설정 시 available=False.
        """
        _require_gov(request)
        from mori_soc.api.payloads import grafana_explore_expr_url
        from mori_soc.services.loki_client import access_log_recent, access_selector
        n = max(1, min(int(limit or 30), 100))
        rec = access_log_recent(limit=n)
        sel = access_selector()
        return {"available": bool(rec.get("available")), "entries": rec.get("entries", []),
                "shown": len(rec.get("entries", [])), "selector": sel,
                "grafana_url": grafana_explore_expr_url(sel)}

    def _require_known_host(host_key: str) -> None:
        """자산에도 계정 수집 기록에도 없는 호스트 키는 404.

        자산 상세가 자산마다 이 경로를 부르므로, **아는 자산인데 계정이 0건**인 경우는 전처럼 200(이유를 함께 싣는다).
        자산 목록을 못 읽으면 404 로 단정하지 않는다.
        """
        key = host_key.strip().lower()
        if any(str(k).strip().lower() == key for k in host_accounts):
            return
        try:
            from mori_soc.api.payloads import asset_name_keys
            known = asset_name_keys(ctx.get_query_service().store, ctx.settings)
        except Exception:
            return
        if key not in known:
            raise HTTPException(status_code=404, detail=f"host '{host_key}' not found")

    def _keys_for_asset(host_key: str) -> set[str]:
        """이 이름이 가리키는 자산에 속한 계정 수집 호스트 키(소문자) — 이름 그대로 + 관리자가 그 자산에 연결한 키."""
        keys = {host_key.strip().lower()}
        try:
            asset = asset_hostname(ctx.get_query_service().store, host_key)
        except Exception:
            asset = None
        if asset:
            keys |= {k for k, target in host_links(ctx.settings).items() if target.lower() == asset.lower()}
        return keys

    def _can_link(request: Request) -> bool:
        return (not ctx.auth_enabled) or ctx.session_role(request) in ("admin", "security")

    @app.get("/accounts/host/{host_key}", tags=["Accounts"])
    def accounts_for_host(host_key: str, request: Request) -> dict[str, Any]:
        """한 호스트의 계정(서버/PC 자산 상세 섹션용). admin·security 전용. 모르는 호스트는 404."""
        _require_gov(request)
        _require_known_host(host_key)
        ov = _overview()
        keys = _keys_for_asset(host_key)
        rows = [a for a in ov["accounts"] if a["host_key"] == host_key or str(a["host_key"]).strip().lower() in keys]
        linked = sorted(keys - {host_key.strip().lower()})
        # 계정이 0건일 때 화면이 진짜 이유를 말하게: 수집 자체가 없는지 / 수집 호스트명이 자산명과 달라 안 이어졌는지(N8)
        # linked_hosts = 관리자가 이 자산에 연결한 수집 호스트(그 계정이 위 목록에 들어 있다), can_link = 연결·해제 권한
        return {"host_key": host_key, "accounts": rows, "count": len(rows),
                "flagged": sum(1 for a in rows if a["findings"]), **ov["asset_link"],
                "linked_hosts": linked, "can_link": _can_link(request)}

    # ── 계정 수집 호스트 ↔ 자산 연결 (이름이 달라 저절로 이어지지 않을 때 관리자가 직접 잇는다) ─────────────
    @app.get("/accounts/host-links", tags=["Accounts"])
    def list_host_links(request: Request) -> dict[str, Any]:
        """연결 목록 + 아직 어느 자산과도 이어지지 않은 수집 호스트. 계정 열람 역할."""
        _require_gov(request)
        ov = _overview()
        return {"links": ov["host_links"], "unlinked": ov["asset_link"]}

    @app.put("/accounts/host-links/{host_key}", tags=["Accounts"])
    def set_host_link(host_key: str, body: HostLinkBody, request: Request) -> dict[str, Any]:
        """계정 수집 호스트를 자산에 연결 {asset: 자산 호스트명·host_id·별칭}. admin·security.

        수집 호스트는 계정 수집 기록에 있는 키여야 하고(404), 자산은 수집된 자산이어야 한다(404).
        이미 자산 이름과 같은 키는 연결할 필요가 없다(400).
        """
        payload = body.as_payload()
        actor = _require_gov_write(request)
        key = host_key.strip().lower()
        if not any(str(k).strip().lower() == key for k in host_accounts):
            raise HTTPException(status_code=404, detail=f"account host '{host_key}' not found")
        store = ctx.get_query_service().store
        if asset_hostname(store, host_key):
            raise HTTPException(status_code=400, detail="이 호스트는 이미 자산 이름과 일치합니다 — 연결할 필요가 없습니다.")
        asset = asset_hostname(store, payload.get("asset"))
        if not asset:
            raise HTTPException(status_code=404, detail=f"asset '{payload.get('asset')}' not found")
        ctx.settings[HOST_LINK_PREFIX + key] = asset
        if ctx.persist_setting:
            ctx.persist_setting(HOST_LINK_PREFIX + key, actor)
        if ctx.log_action:
            ctx.log_action(actor or "anonymous", "ACCOUNT_HOST_LINK", f"{key} → {asset}")
        return {"ok": True, "host_key": key, "asset": asset}

    @app.delete("/accounts/host-links/{host_key}", tags=["Accounts"])
    def clear_host_link(host_key: str, request: Request) -> dict[str, Any]:
        """연결 해제. admin·security."""
        actor = _require_gov_write(request)
        key = host_key.strip().lower()
        previous = host_links(ctx.settings).get(key)
        if previous is None:
            raise HTTPException(status_code=404, detail=f"no link for '{host_key}'")
        ctx.settings[HOST_LINK_PREFIX + key] = ""   # 빈 값 = 연결 없음(설정은 지우지 않고 덮어쓴다)
        if ctx.persist_setting:
            ctx.persist_setting(HOST_LINK_PREFIX + key, actor)
        if ctx.log_action:
            ctx.log_action(actor or "anonymous", "ACCOUNT_HOST_UNLINK", f"{key} (was → {previous})")
        return {"ok": True, "host_key": key}

    # ── Approvals allow-list ──────────────────────────────────────────────────
    @app.get("/accounts/approvals", tags=["Accounts"])
    def list_approvals(request: Request) -> dict[str, Any]:
        _require_gov(request)
        items = sorted(account_approvals.values(), key=lambda a: (a.get("username", ""), a.get("kind", "")))
        return {"approvals": items, "total": len(items), "pending": pending_account_approvals(account_approvals)}

    @app.post("/accounts/approvals", tags=["Accounts"])
    def add_approval(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """허용 계정/sudo 승인 등록 {username, kind, scope?, host_key?, reason?, expires?}."""
        actor = _require_gov_write(request)
        username = str(payload.get("username", "")).strip()
        if not username:
            raise HTTPException(status_code=400, detail="username 이 필요합니다.")
        kind = str(payload.get("kind", "account")).strip()
        if kind not in ("account", "sudo"):
            raise HTTPException(status_code=400, detail="kind must be account | sudo")
        scope = str(payload.get("scope", "global")).strip() or "global"
        rec = {
            "id": str(uuid.uuid4()), "scope": scope,
            "host_key": str(payload.get("host_key", "")).strip() if scope == "host" else "",
            "username": username, "kind": kind,
            "reason": str(payload.get("reason", "")).strip(),
            "approver": actor or "unknown",
            "expires": str(payload.get("expires", "")).strip(),
            "created_at": _isoformat(datetime.now(tz=timezone.utc)),
            "status": "approved", "requested_by": "",  # admin·보안 직접 등록 = 즉시 승인
        }
        account_approvals[rec["id"]] = rec
        if ctx.persist_account_approval:
            ctx.persist_account_approval(rec["id"])
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "ACCOUNT_APPROVAL_ADD", f"{username} ({kind}, {scope})")
        return rec

    @app.delete("/accounts/approvals/{approval_id}", tags=["Accounts"])
    def delete_approval(approval_id: str, request: Request) -> dict[str, Any]:
        actor = _require_gov_write(request)
        if approval_id not in account_approvals:
            raise HTTPException(status_code=404, detail="승인 항목을 찾을 수 없습니다.")
        rec = account_approvals.pop(approval_id)
        if ctx.delete_account_approval:
            ctx.delete_account_approval(approval_id)
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "ACCOUNT_APPROVAL_DELETE", f"{rec.get('username')} ({rec.get('kind')})")
        return {"ok": True, "id": approval_id}

    # ── 승인 요청 워크플로우 (인프라 팝업 요청 → admin·보안 승인/거절) ─────────────
    def _require_login(request: Request) -> str:
        u = ctx.get_session_username(request) if ctx.get_session_username else None
        if ctx.auth_enabled and not u:
            raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
        return u or ""

    @app.get("/accounts/host/{host_key}/privileged", tags=["Accounts"])
    def host_privileged_accounts(host_key: str, request: Request) -> dict[str, Any]:
        """호스트의 특권/sudo 계정 + 승인 상태 (서버 팝업 승인요청용).

        계정 열람 역할, 또는 admin·security 가 지정한 그 호스트의 담당자(asset_owners.owner)만.
        프로필의 담당 서버(assigned_servers)는 본인이 적는 값이라 권한 근거로 쓰지 않는다.
        """
        uname = _require_login(request)
        try:
            ctx.require_account_view(request)
        except HTTPException:
            owner = str((ctx.asset_owners or {}).get(host_key, {}).get("owner", "")).strip()
            if not uname or owner != uname:
                raise
        _require_known_host(host_key)
        ov = _overview()
        keys = _keys_for_asset(host_key)   # 이 자산에 연결된 수집 호스트의 계정도 함께
        rows = [a for a in ov["accounts"]
                if (a["host_key"] == host_key or str(a["host_key"]).strip().lower() in keys) and a.get("is_privileged")]

        def _status_for(username: str, kind: str) -> str:
            for ap in account_approvals.values():
                if ap.get("username") != username or ap.get("kind") not in (kind, "account"):
                    continue
                if ap.get("scope") == "host" and (ap.get("host_key") or "") not in ("", host_key):
                    continue
                return ap.get("status", "approved")
            return "none"

        out = [{
            "username": a["username"], "is_sudo": bool(a.get("is_sudo")),
            "kind": "sudo" if a.get("is_sudo") else "account",
            "findings": a.get("findings", []),
            "approval_status": _status_for(a["username"], "sudo" if a.get("is_sudo") else "account"),
        } for a in rows]
        return {"host_key": host_key, "privileged": out, "count": len(out)}

    @app.post("/accounts/approval-requests", tags=["Accounts"])
    def create_approval_request(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """인프라 담당자가 서버 팝업에서 sudo/특권 계정 승인 요청 (status=pending). 로그인 필요."""
        actor = _require_login(request)
        username = str(payload.get("username", "")).strip()
        if not username:
            raise HTTPException(status_code=400, detail="username 이 필요합니다.")
        kind = str(payload.get("kind", "sudo")).strip()
        if kind not in ("account", "sudo"):
            kind = "sudo"
        host_key = str(payload.get("host_key", "")).strip()
        # 이미 대기중인 동일 요청이면 중복 생성 방지
        for ap in account_approvals.values():
            if (ap.get("status") == "pending" and ap.get("username") == username
                    and ap.get("kind") == kind and (ap.get("host_key") or "") == host_key):
                raise HTTPException(status_code=409, detail="이미 대기중인 승인 요청이 있습니다.")
        rec = {
            "id": str(uuid.uuid4()),
            "scope": "host" if host_key else "global", "host_key": host_key,
            "username": username, "kind": kind,
            "reason": str(payload.get("reason", "")).strip(),
            "approver": "", "expires": "",
            "created_at": _isoformat(datetime.now(tz=timezone.utc)),
            "status": "pending", "requested_by": actor or "unknown",
        }
        account_approvals[rec["id"]] = rec
        if ctx.persist_account_approval:
            ctx.persist_account_approval(rec["id"])
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "ACCOUNT_APPROVAL_REQUEST",
                           f"{username} ({kind}) @ {host_key or 'global'}")
        return rec

    @app.post("/accounts/approvals/{approval_id}/approve", tags=["Accounts"])
    def approve_request(approval_id: str, request: Request) -> dict[str, Any]:
        """대기 요청 승인 (admin·보안). status→approved 로 전환하면 이상 검출에서 제외."""
        actor = _require_gov_write(request)
        rec = account_approvals.get(approval_id)
        if not rec:
            raise HTTPException(status_code=404, detail="요청을 찾을 수 없습니다.")
        rec["status"] = "approved"
        rec["approver"] = actor or "unknown"
        if ctx.persist_account_approval:
            ctx.persist_account_approval(approval_id)
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "ACCOUNT_APPROVAL_APPROVE",
                           f"{rec.get('username')} ({rec.get('kind')})")
        return rec

    @app.post("/accounts/approvals/{approval_id}/reject", tags=["Accounts"])
    def reject_request(approval_id: str, request: Request) -> dict[str, Any]:
        """대기 요청 거절 (admin·보안). 레코드 삭제."""
        actor = _require_gov_write(request)
        rec = account_approvals.pop(approval_id, None)
        if not rec:
            raise HTTPException(status_code=404, detail="요청을 찾을 수 없습니다.")
        if ctx.delete_account_approval:
            ctx.delete_account_approval(approval_id)
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "ACCOUNT_APPROVAL_REJECT",
                           f"{rec.get('username')} ({rec.get('kind')})")
        return {"ok": True, "id": approval_id}

    # ── 계정 수집 설정 (admin 조정) ────────────────────────────────────────────
    # 로컬 계정 인벤토리는 민감정보라 "수집 자체"를 admin 이 끄고 켤 수 있어야 한다.
    # source: fleet(기본, osquery via Fleet) | script(Fleet 없는 호스트용 push 스크립트)
    @app.get("/accounts/collection", tags=["Accounts"])
    def get_collection_config(request: Request) -> dict[str, Any]:
        """계정 수집 on/off + 수집 경로 조회. admin 전용."""
        _require_admin(request)
        return {
            "enabled": _collection_enabled(),
            "source": _collection_source(),
            "sources": ["fleet", "script"],
        }

    @app.post("/accounts/collection", tags=["Accounts"])
    def set_collection_config(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """계정 수집 설정 {enabled: bool, source: 'fleet'|'script'}. admin 전용."""
        actor = _require_admin(request)
        if "enabled" in payload:
            ctx.settings[_COLLECT_ENABLED_KEY] = "true" if bool(payload.get("enabled")) else "false"
            if ctx.persist_setting:
                ctx.persist_setting(_COLLECT_ENABLED_KEY, actor)
        if "source" in payload:
            src = str(payload.get("source", "")).strip().lower()
            if src not in ("fleet", "script"):
                raise HTTPException(status_code=400, detail="source 는 fleet 또는 script 여야 합니다.")
            ctx.settings[_COLLECT_SOURCE_KEY] = src
            if ctx.persist_setting:
                ctx.persist_setting(_COLLECT_SOURCE_KEY, actor)
        if ctx.log_action:
            ctx.log_action(actor or "anonymous", "ACCOUNT_COLLECTION_SET",
                           f"enabled={_collection_enabled()} source={_collection_source()}")
        return {"enabled": _collection_enabled(), "source": _collection_source()}

    # ── 열람 역할 설정 (admin 조정) ────────────────────────────────────────────
    @app.get("/accounts/view-roles", tags=["Accounts"])
    def get_view_roles(request: Request) -> dict[str, Any]:
        """계정 거버넌스 열람 역할 조회. admin 전용."""
        _require_admin(request)
        return {"roles": parse_account_view_roles(ctx.settings),
                "all_roles": list(_ALL_ROLES), "locked": ["admin"]}

    @app.post("/accounts/view-roles", tags=["Accounts"])
    def set_view_roles(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """계정 거버넌스 열람 역할 설정 {roles:[...]}. admin 항상 포함. admin 전용."""
        actor = _require_admin(request)
        raw = payload.get("roles")
        if not isinstance(raw, list):
            raise HTTPException(status_code=400, detail="roles 배열이 필요합니다.")
        roles = [r for r in ("admin", *[str(x).strip() for x in raw]) if r in _ALL_ROLES]
        # 중복 제거(순서 유지)
        seen: set[str] = set()
        roles = [r for r in roles if not (r in seen or seen.add(r))]
        ctx.settings["account_view_roles"] = ",".join(roles)
        if ctx.persist_setting:
            ctx.persist_setting("account_view_roles", actor)
        if ctx.log_action:
            ctx.log_action(actor or "anonymous", "ACCOUNT_VIEW_ROLES_SET", ",".join(roles))
        return {"roles": roles}

    # ── CSV evidence export ───────────────────────────────────────────────────
    @app.get("/accounts/overview.csv", tags=["Accounts"])
    def accounts_csv(request: Request) -> Any:
        _require_gov(request)
        ov = _overview()
        # 머리글은 사람이 읽는 이름, 값은 화면 문구(예 · 발견 사항 이름), 시각은 표시 시간대 — 예전엔 host_key · Y 같은
        # 내부 표기가 그대로 나갔다(QA 2026-12-19).
        from mori_soc.services.labels import status_label
        from mori_soc.util import display_tz_label, fmt_local, request_lang
        lang = request_lang(request)
        en, tz = lang == "en", display_tz_label()

        def yes(value: Any) -> str:
            return status_label("bool", True, lang) if value else ""
        header_map = {
            "host_key": "Host" if en else "호스트", "host_type": "Host type" if en else "호스트 유형",
            "username": "Account" if en else "계정", "uid": "UID",
            "privileged": "Privileged" if en else "특권", "sudo": "sudo",
            "in_directory": "In directory" if en else "디렉터리 등록",
            "last_login": f"Last login ({tz})" if en else f"마지막 로그인 ({tz})",
            "login_age_days": "Days since login" if en else "로그인 경과일",
            "pwd_last_change": "Password changed" if en else "비밀번호 변경일",
            "findings": "Findings" if en else "발견 사항",
        }
        rows_csv = [{
            "host_key": a["host_key"], "host_type": status_label("host_kind", a["host_type"], lang),
            "username": a["username"], "uid": a.get("uid") or "",
            "privileged": yes(a["is_privileged"]), "sudo": yes(a["is_sudo"]), "in_directory": yes(a["in_directory"]),
            "last_login": fmt_local(a.get("last_login") or ""),
            "login_age_days": a.get("login_age_days") if a.get("login_age_days") is not None else "",
            "pwd_last_change": fmt_local(a.get("pwd_last_change") or ""),
            "findings": ", ".join(status_label("account", f, lang) for f in a["findings"]),
        } for a in ov["accounts"]]
        return csv_streaming_response(rows_csv, header_map, "mori-accounts")

__all__ = ["register_accounts_gov"]
