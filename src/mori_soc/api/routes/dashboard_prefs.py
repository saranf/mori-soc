"""Dashboard preferences routes (Task J-4b10).

Registers the per-user / admin dashboard-preference endpoints on ``ctx.app``.
Handler bodies are verbatim from the original ``create_app`` closures except for
``admin_dashboard_preferences``: it is *rebound* by two handlers and also read by
the ``/ui`` / ``/admin`` page routes that remain in ``server.py``. To keep a
single shared source of truth the ``nonlocal`` local is replaced by the
:class:`RouteContext` attribute ``ctx.admin_dashboard_preferences`` (write-back),
which the page routes also read — behaviour is identical.
"""
from __future__ import annotations

import json
from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.payloads import (
    _dashboard_preferences_response,
    _merge_dashboard_preferences,
)
from mori_soc.api.routes.context import ADMIN, RouteContext


# 영속 키 — ui_settings 에 JSON 으로 저장해 재시작 후에도 유지(B12). 부팅 때 server.py 가 복원한다.
ADMIN_PREFS_KEY = "dashprefs:__admin__"
USER_PREFS_PREFIX = "dashprefs:"


def register_dashboard_prefs(ctx: RouteContext) -> None:
    app = ctx.app
    _get_session_username = ctx.get_session_username
    user_dashboard_prefs = ctx.user_dashboard_prefs

    def _persist(key: str, prefs: dict[str, Any], by: str) -> None:
        ctx.settings[key] = json.dumps(prefs, ensure_ascii=False, sort_keys=True)
        if ctx.persist_setting:
            ctx.persist_setting(key, by or "system")

    # #redesign-georu 7단계 S3: 모든 사용자 기본값 · 남의 개인 설정은 admin 전용(auth off 데모는 통과).
    _admin_only = [ctx.role_dep(ADMIN, "대시보드 기본값 관리는 admin 전용입니다.")]

    @app.get("/dashboard/preferences")
    def dashboard_preferences_get(request: Request) -> dict[str, Any]:
        """현재 사용자의 대시보드 설정 조회 (개인 설정 → 관리자 기본값 순)."""
        username = _get_session_username(request)
        if username and username in user_dashboard_prefs:
            return _dashboard_preferences_response(user_dashboard_prefs[username])
        return _dashboard_preferences_response(ctx.admin_dashboard_preferences)

    @app.post("/dashboard/preferences")
    def dashboard_preferences_update(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
        """현재 사용자의 대시보드 설정 저장 (개인별)."""
        username = _get_session_username(request)
        if username:
            base = user_dashboard_prefs.get(username, dict(ctx.admin_dashboard_preferences))
            try:
                user_dashboard_prefs[username] = _merge_dashboard_preferences(base, payload)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            _persist(USER_PREFS_PREFIX + username, user_dashboard_prefs[username], username)
            return _dashboard_preferences_response(user_dashboard_prefs[username])
        # 인증 미사용 환경: 글로벌 설정 업데이트
        try:
            ctx.admin_dashboard_preferences = _merge_dashboard_preferences(ctx.admin_dashboard_preferences, payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        _persist(ADMIN_PREFS_KEY, ctx.admin_dashboard_preferences, "")
        return _dashboard_preferences_response(ctx.admin_dashboard_preferences)

    @app.get("/admin/dashboard/preferences", tags=["Admin"], dependencies=_admin_only)
    def admin_dashboard_preferences_get() -> dict[str, Any]:
        """관리자 기본 대시보드 설정 조회 (모든 사용자 기본값)."""
        return _dashboard_preferences_response(ctx.admin_dashboard_preferences)

    @app.post("/admin/dashboard/preferences", tags=["Admin"], dependencies=_admin_only)
    def admin_dashboard_preferences_update(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """관리자 기본 대시보드 설정 변경 (모든 사용자 기본값). ui_settings 에 영속(B12)."""
        try:
            ctx.admin_dashboard_preferences = _merge_dashboard_preferences(ctx.admin_dashboard_preferences, payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        _persist(ADMIN_PREFS_KEY, ctx.admin_dashboard_preferences, _get_session_username(request) or "admin")
        return _dashboard_preferences_response(ctx.admin_dashboard_preferences)

    @app.get("/admin/dashboard/user-preferences", tags=["Admin"], dependencies=_admin_only)
    def admin_user_prefs_list() -> dict[str, Any]:
        """모든 사용자의 개인 설정 목록 조회 (관리자용)."""
        return {
            "users": {
                uname: _dashboard_preferences_response(prefs)
                for uname, prefs in user_dashboard_prefs.items()
            }
        }

    @app.delete("/admin/dashboard/user-preferences/{username}", tags=["Admin"], dependencies=_admin_only)
    def admin_user_prefs_reset(username: str) -> dict[str, Any]:
        """특정 사용자의 개인 설정 초기화 (관리자 기본값으로 복원)."""
        removed = user_dashboard_prefs.pop(username, None)
        return {"username": username, "reset": removed is not None}


__all__ = ["register_dashboard_prefs"]
