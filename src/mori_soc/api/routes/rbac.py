"""RBAC routes (Task J-4b11).

Registers role-permission and per-user tab-permission endpoints on ``ctx.app``.
Handler bodies are verbatim from the original ``create_app`` closures; the only
changes are the unpacking preamble and dropping the unnecessary ``nonlocal
role_permissions`` (the handler mutates the dict in place, so binding the shared
``ctx.role_permissions`` reference is equivalent). ``_DEFAULT_ROLE_PERMISSIONS``
is the module-level :data:`DEFAULT_ROLE_PERMISSIONS` from ``auth.py``.
"""
from __future__ import annotations

import json
from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.auth import DEFAULT_ROLE_PERMISSIONS
from mori_soc.api.routes.context import ADMIN, ADMIN_SECURITY, RouteContext


def register_rbac(ctx: RouteContext) -> None:
    app = ctx.app
    role_permissions = ctx.role_permissions
    user_tab_permissions = ctx.user_tab_permissions
    sessions = ctx.sessions
    local_users = ctx.local_users
    _log_action = ctx.log_action
    valid_tabs = {"dashboard", "triage", "incidents", "assets", "compliance", "guides"}

    # #redesign-georu 7단계 S3: 권한 관리 API 는 콘솔 화면과 같은 범위(admin·security)만.
    # auth 가 꺼진 데모에서는 통과한다(화면 동작 그대로).
    _admin_security_only = [ctx.role_dep(ADMIN_SECURITY, "권한 관리는 admin·security 전용입니다.")]

    def _actor(request: Request) -> str:
        """행위자(감사 로그용). 세션이 없으면(auth off) 'admin'(B14 이전 값)."""
        return ctx.session_username(request) or "admin"

    def _guard_admin_target(username: str, request: Request) -> None:
        # admin 계정의 개별 탭을 바꾸면 그 admin 이 /ui 탭을 잃을 수 있다 → admin 대상은 admin 만 (가입 승인 D2 와 같은 규칙)
        if local_users.get(username, {}).get("role") == "admin":
            ctx.require_role(request, ADMIN, detail="admin 계정의 탭 권한은 admin 만 바꿀 수 있습니다.")

    def _persist(key: str, value: Any, actor: str) -> None:
        # 재시작 후에도 유지 — 부팅 시 server.py 가 ui_settings 에서 복원. 빈 값 = 삭제(부팅 시 건너뜀).
        ctx.settings[key] = json.dumps(value, ensure_ascii=False) if value is not None else ""
        if ctx.persist_setting:
            ctx.persist_setting(key, actor)

    def _log(actor: str, action: str, detail: str) -> None:
        if _log_action:
            _log_action(actor, action, detail)

    @app.get("/admin/role-permissions", tags=["Admin"], dependencies=_admin_security_only)
    def get_role_permissions_api() -> dict[str, Any]:
        """역할별 탭 권한 조회."""
        return {"permissions": role_permissions}

    @app.post("/admin/role-permissions", tags=["Admin"], dependencies=_admin_security_only)
    def update_role_permissions_api(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """역할별 탭 권한 업데이트. {role: [tab_id, ...]}

        잠김 방지(L1·L2): admin 키 · 모르는 역할 · 빈 목록(거른 뒤)은 400 — **하나라도 틀리면
        아무것도 바꾸지 않는다**(일부만 저장되어 화면과 어긋나지 않게 먼저 전부 검사).
        """
        actor = _actor(request)
        cleaned: dict[str, list[str]] = {}
        for role_key, tabs in payload.items():
            if role_key == "admin":
                raise HTTPException(status_code=400, detail="admin 역할의 탭 권한은 바꿀 수 없습니다(항상 전체).")
            if role_key not in DEFAULT_ROLE_PERMISSIONS:
                raise HTTPException(status_code=400, detail=f"알 수 없는 역할입니다: {role_key}")
            if not isinstance(tabs, list):
                raise HTTPException(status_code=400, detail=f"tabs for {role_key} must be a list")
            kept = [t for t in tabs if t in valid_tabs]
            if not kept:
                raise HTTPException(status_code=400, detail=f"{role_key} 역할에 탭이 하나 이상 있어야 합니다.")
            cleaned[role_key] = kept
        for role_key, kept in cleaned.items():
            role_permissions[role_key] = kept
        _persist("role_permissions", role_permissions, actor)
        _log(actor, "ROLE_PERM_SET", " ".join(f"{r}={','.join(t)}" for r, t in cleaned.items()))  # B14: 기록이 없던 것
        return {"permissions": role_permissions}

    @app.get("/admin/user-tab-permissions", tags=["Admin"], dependencies=_admin_security_only)
    def get_user_tab_permissions_api() -> dict[str, Any]:
        """유저별 탭 권한 오버라이드 목록 + 전체 유저 목록 조회."""
        # 로컬 유저 + 로그인 이력이 있는 세션 유저
        all_users: dict[str, str] = {}
        for uname, info in local_users.items():
            all_users[uname] = info.get("role", "user")
        for _tok, sess in sessions.items():
            uname = sess.get("username", "")
            if uname and uname not in all_users:
                all_users[uname] = sess.get("role", "user")
        users_list = []
        for uname, role in sorted(all_users.items()):
            role_default = role_permissions.get(role, DEFAULT_ROLE_PERMISSIONS.get(role, ["dashboard", "assets", "guides"]))
            override = user_tab_permissions.get(uname)
            users_list.append({
                "username": uname,
                "role": role,
                "role_default_tabs": role_default,
                "user_tabs": override,  # None이면 역할 기본값 사용 중
                "has_override": override is not None,
            })
        return {"users": users_list}

    @app.post("/admin/user-tab-permissions/{username}", tags=["Admin"], dependencies=_admin_security_only)
    def set_user_tab_permissions_api(username: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """특정 유저의 탭 권한 개별 설정. {"tabs": ["dashboard","assets",...]} — 빈 목록은 400(L1)."""
        actor = _actor(request)
        _guard_admin_target(username, request)
        tabs = payload.get("tabs")
        if not isinstance(tabs, list):
            raise HTTPException(status_code=400, detail="tabs must be a list")
        kept = [t for t in tabs if t in valid_tabs]
        if not kept:
            raise HTTPException(status_code=400, detail="탭이 하나 이상 있어야 합니다.")
        user_tab_permissions[username] = kept
        _persist(f"usertabs:{username}", kept, actor)
        _log(actor, "USER_TAB_PERM_SET", f"user={username} tabs={kept}")  # B14: 실제 행위자
        return {"username": username, "tabs": user_tab_permissions[username]}

    @app.delete("/admin/user-tab-permissions/{username}", tags=["Admin"], dependencies=_admin_security_only)
    def reset_user_tab_permissions_api(username: str, request: Request) -> dict[str, Any]:
        """특정 유저의 탭 권한 개별 설정 초기화 (역할 기본값으로 복원)."""
        actor = _actor(request)
        _guard_admin_target(username, request)
        removed = user_tab_permissions.pop(username, None)
        _persist(f"usertabs:{username}", None, actor)
        _log(actor, "USER_TAB_PERM_RESET", f"user={username}")
        return {"username": username, "reset": removed is not None}


__all__ = ["register_rbac"]
