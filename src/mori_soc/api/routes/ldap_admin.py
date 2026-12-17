"""Admin LDAP user-management routes.

Lets an **admin** manage the directory directly from the MORI admin console when
LDAP is enabled (`MORI_LDAP_ENABLED=true`): list / add / delete users and reset
passwords. All endpoints are admin-gated and no-op-safe when LDAP is disabled.
MORI role for an LDAP user is kept in ``local_users`` and persisted to
``ui_settings`` under ``ldaprole:<uid>`` so it survives restarts.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.auth import (
    ldap_add_user,
    ldap_delete_user,
    ldap_group_base_dn,
    ldap_list_groups,
    ldap_list_users,
    ldap_set_password,
    ldap_set_user_groups,
    ldap_user_groups,
)
from mori_soc.api.routes.context import RouteContext

_LDAP_ROLES = {"admin", "security", "monitor", "auditor", "helpdesk", "user"}
_LDAP_ROLE_PREFIX = "ldaprole:"


def register_ldap_admin(ctx: RouteContext) -> None:
    app = ctx.app
    sessions = ctx.sessions
    local_users = ctx.local_users
    settings = ctx.settings

    def _require_admin(request: Request) -> str:
        """Enforce admin role; return the acting username."""
        ctx.require_role(request, {"admin"}, detail="LDAP 관리는 admin 전용입니다.")  # C1 공용 게이트
        return ctx.session_username(request)

    def _cfg():
        cfg = ctx.auth_config
        if cfg is None or not getattr(cfg, "ldap_enabled", False):
            raise HTTPException(status_code=409, detail="LDAP이 비활성 상태입니다(MORI_LDAP_ENABLED=true).")
        return cfg

    def _protect(uid: str, actor: str) -> None:
        """#redesign-georu 7단계 잠김 방지(L3·L4) — 추가·역할 변경·삭제 전에 부른다.

        L3: 본인 계정의 역할을 낮추거나 지우면 지금 쓰는 admin 이 콘솔을 잃는다 → 400.
        L4: 내장 로컬 계정(비밀번호가 있는 local_users 항목, default_local_users)과 같은 uid 는
            ``local_users[uid]`` 를 덮어쓰거나 지워 LDAP 장애 때의 비상 로그인이 사라진다 → 409.
        """
        if actor and uid == actor:
            raise HTTPException(status_code=400, detail="내 계정의 역할·삭제는 여기서 바꿀 수 없습니다.")
        if (local_users.get(uid) or {}).get("password"):
            raise HTTPException(status_code=409, detail="내장 계정과 같은 이름이라 바꿀 수 없습니다.")

    def _role_of(uid: str) -> str:
        return (local_users.get(uid) or {}).get("role", "user")

    @app.get("/admin/ldap/status", tags=["Admin"])
    def ldap_status(request: Request) -> dict[str, Any]:
        """LDAP 활성 여부·접속 정보 요약(비밀번호 제외). admin 전용."""
        _require_admin(request)
        cfg = ctx.auth_config
        enabled = bool(cfg and getattr(cfg, "ldap_enabled", False))
        return {
            "enabled": enabled,
            "url": getattr(cfg, "ldap_url", "") if cfg else "",
            "base_dn": getattr(cfg, "ldap_base_dn", "") if cfg else "",
            "bind_dn": getattr(cfg, "ldap_bind_dn", "") if cfg else "",
            "user_attr": getattr(cfg, "ldap_user_attr", "uid") if cfg else "uid",
            "roles": sorted(_LDAP_ROLES),
        }

    @app.get("/admin/ldap/users", tags=["Admin"])
    def ldap_users(request: Request) -> dict[str, Any]:
        """디렉터리 사용자 목록 + MORI 역할. admin 전용."""
        _require_admin(request)
        cfg = _cfg()
        users, err = ldap_list_users(cfg)
        if err:
            raise HTTPException(status_code=502, detail=f"LDAP 조회 실패: {err}")
        groups, _gerr = ldap_list_groups(cfg)   # 그룹 조회 실패는 사용자 목록을 막지 않는다
        for u in users:
            u["role"] = _role_of(u.get("uid", ""))
            u["groups"] = ldap_user_groups(cfg, u.get("uid", ""), groups) if not _gerr else []
        return {"users": users, "total": len(users)}

    @app.get("/admin/ldap/groups", tags=["Admin"])
    def ldap_groups(request: Request) -> dict[str, Any]:
        """서비스 그룹(groupOfNames) 목록 — 같은 LDAP 을 보는 서비스(Zabbix JIT 등)의 권한 단위. admin 전용."""
        _require_admin(request)
        cfg = _cfg()
        groups, err = ldap_list_groups(cfg)
        if err:
            raise HTTPException(status_code=502, detail=f"LDAP 그룹 조회 실패: {err}")
        return {"base_dn": ldap_group_base_dn(cfg),
                "groups": [{"cn": g["cn"], "description": g["description"]} for g in groups]}

    @app.post("/admin/ldap/users/{uid}/groups", tags=["Admin"])
    def ldap_user_set_groups(uid: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """LDAP 사용자의 서비스 그룹 멤버십을 {groups:[cn…]} 으로 맞춘다. admin 전용."""
        actor = _require_admin(request)
        cfg = _cfg()
        wanted = payload.get("groups")
        if not isinstance(wanted, list) or not all(isinstance(g, str) for g in wanted):
            raise HTTPException(status_code=400, detail="groups 는 그룹 이름(cn) 목록이어야 합니다.")
        current, err = ldap_set_user_groups(cfg, uid, sorted({g.strip() for g in wanted if g.strip()}))
        if err:
            code = 400 if err.startswith(("unknown group", "invalid uid")) else 502
            raise HTTPException(status_code=code, detail=f"LDAP 그룹 변경 실패: {err}")
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "LDAP_USER_SET_GROUPS", f"{uid} → {', '.join(current) or '(없음)'}")
        return {"uid": uid, "groups": current, "ok": True}

    @app.post("/admin/ldap/users", tags=["Admin"])
    def ldap_user_add(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """LDAP 사용자 추가 {uid, cn?, mail?, password, role?}. admin 전용."""
        actor = _require_admin(request)
        uid = str(payload.get("uid", "")).strip()
        password = str(payload.get("password", "")).strip()
        role = str(payload.get("role", "user")).strip() or "user"
        if not uid or not password:
            raise HTTPException(status_code=400, detail="uid 와 password 는 필수입니다.")
        _protect(uid, actor)  # 잠김 방지는 LDAP 연결 확인보다 먼저(같은 이름이면 켜져 있어도 막힌다)
        cfg = _cfg()
        if role not in _LDAP_ROLES:
            raise HTTPException(status_code=400, detail=f"role must be one of: {', '.join(sorted(_LDAP_ROLES))}")
        ok, err = ldap_add_user(
            cfg, uid=uid, password=password,
            cn=str(payload.get("cn", "")).strip() or uid,
            sn=str(payload.get("cn", "")).strip() or uid,
            mail=str(payload.get("mail", "")).strip(),
        )
        if not ok:
            raise HTTPException(status_code=502, detail=f"LDAP 계정 생성 실패: {err}")
        local_users[uid] = {"password": "", "role": role}
        settings[_LDAP_ROLE_PREFIX + uid] = role
        if ctx.persist_setting:
            ctx.persist_setting(_LDAP_ROLE_PREFIX + uid, actor)
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "LDAP_USER_ADD", f"{uid} (role={role})")
        return {"uid": uid, "role": role, "ok": True}

    @app.post("/admin/ldap/users/{uid}/password", tags=["Admin"])
    def ldap_user_reset_pw(uid: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """LDAP 사용자 비밀번호 재설정 {password}. admin 전용."""
        actor = _require_admin(request)
        cfg = _cfg()
        password = str(payload.get("password", "")).strip()
        if not password:
            raise HTTPException(status_code=400, detail="password 는 필수입니다.")
        ok, err = ldap_set_password(cfg, uid, password)
        if not ok:
            raise HTTPException(status_code=502, detail=f"비밀번호 재설정 실패: {err}")
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "LDAP_USER_RESET_PW", uid)
        ctx.revoke_user_sessions(uid)
        return {"uid": uid, "ok": True}

    @app.post("/admin/ldap/users/{uid}/role", tags=["Admin"])
    def ldap_user_set_role(uid: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """LDAP 사용자 MORI 역할 변경 {role}. admin 전용."""
        actor = _require_admin(request)
        _protect(uid, actor)
        _cfg()
        role = str(payload.get("role", "")).strip()
        if role not in _LDAP_ROLES:
            raise HTTPException(status_code=400, detail=f"role must be one of: {', '.join(sorted(_LDAP_ROLES))}")
        local_users[uid] = {"password": "", "role": role}
        settings[_LDAP_ROLE_PREFIX + uid] = role
        if ctx.persist_setting:
            ctx.persist_setting(_LDAP_ROLE_PREFIX + uid, actor)
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "LDAP_USER_SET_ROLE", f"{uid} → {role}")
        ctx.revoke_user_sessions(uid)
        return {"uid": uid, "role": role, "ok": True}

    @app.delete("/admin/ldap/users/{uid}", tags=["Admin"])
    def ldap_user_delete(uid: str, request: Request) -> dict[str, Any]:
        """LDAP 사용자 삭제. admin 전용."""
        actor = _require_admin(request)
        _protect(uid, actor)
        cfg = _cfg()
        ok, err = ldap_delete_user(cfg, uid)
        if not ok:
            raise HTTPException(status_code=502, detail=f"LDAP 삭제 실패: {err}")
        local_users.pop(uid, None)
        settings[_LDAP_ROLE_PREFIX + uid] = ""  # 부팅 시드에서 빈 값은 건너뜀
        if ctx.persist_setting:
            ctx.persist_setting(_LDAP_ROLE_PREFIX + uid, actor)
        if ctx.log_action:
            ctx.log_action(actor or "unknown", "LDAP_USER_DELETE", uid)
        ctx.revoke_user_sessions(uid)
        return {"uid": uid, "ok": True}


__all__ = ["register_ldap_admin"]
