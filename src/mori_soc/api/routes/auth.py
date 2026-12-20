"""Auth routes (Task J-4b15).

Registers the login / signup HTML pages and the ``/auth/*`` JSON endpoints
(login, logout, signup-request CRUD, ``/auth/me`` and profile read/write) on
``ctx.app``. Handler bodies — and the block-local ``_user_profile`` helper — are
verbatim from the original ``create_app`` closures; only the unpacking preamble
(binding shared stores + the ``verify_credentials`` / ``log_action`` helpers from
:class:`RouteContext`) is new.
"""
from __future__ import annotations

import json
import os
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from mori_soc.api.auth import (
    DEFAULT_ROLE_PERMISSIONS,
    hash_password,
    ldap_add_user,
    parse_account_view_roles,
)
from mori_soc.api.payloads import _isoformat
from mori_soc.api.ratelimit import _client_ip
from mori_soc.api.routes.context import ADMIN, ADMIN_SECURITY, RouteContext
from mori_soc.api.schemas import LoginBody
from mori_soc.api.templates import render_login_html, render_signup_request_html
from mori_soc.api.templates._theme import theme_from_request
from mori_soc.util import AUDIT_USERNAME_MAX, audit_text


def _cookie_secure() -> bool:
    """세션 쿠키 Secure 속성 여부 — HTTPS 판정(_env.https_ok)과 같은 기준(B2).

    MORI_PUBLIC_URL=https · MORI_COOKIE_SECURE=true · MORI_BEHIND_TLS_PROXY=true 중 하나면 Secure.
    """
    from mori_soc._env import https_ok
    return https_ok()


# ── 로그인 브루트포스 완화(#14) — (username, ip) 별 최근 실패 타임스탬프 ────────────
# 단일 인스턴스 전제(세션도 인메모리). 다중 인스턴스면 공유 저장소가 필요(백로그).
_LOGIN_FAILURES: dict[str, list[float]] = {}


def _login_cfg() -> tuple[int, int]:
    """(최대 실패 횟수, 잠금/윈도우 초). env 로 조정."""
    try:
        max_fail = int(os.environ.get("MORI_LOGIN_MAX_FAILURES", "5"))
    except ValueError:
        max_fail = 5
    try:
        window = int(os.environ.get("MORI_LOGIN_LOCKOUT_SECONDS", "900"))
    except ValueError:
        window = 900
    return max(1, max_fail), max(1, window)




# 로그인 아이디 길이 상한 — 실제 계정명은 이보다 길 수 없다. 넘으면 원장·실패 카운터에 닿기 전에 400.
_USERNAME_MAX = 128
# 실패 카운터 키 수 상한 — 아이디를 바꿔 가며 실패하면 키가 끝없이 늘어난다(메모리 고갈). 넘으면 만료된 키부터 정리.
_LOGIN_FAILURE_KEYS_MAX = 10000


def _login_key(username: str, ip: str) -> str:
    return f"{username.lower()}|{ip}"


def _login_locked_seconds(username: str, ip: str) -> int:
    """현재 잠겨 있으면 남은 초, 아니면 0."""
    import time
    max_fail, window = _login_cfg()
    now = time.time()
    key = _login_key(username, ip)
    fails = [t for t in _LOGIN_FAILURES.get(key, []) if now - t < window]
    if fails:
        _LOGIN_FAILURES[key] = fails
    else:
        _LOGIN_FAILURES.pop(key, None)   # 실패 이력이 없는 키는 남기지 않는다(조회만으로 키가 쌓이던 것)
    if len(fails) >= max_fail:
        return int(window - (now - min(fails))) + 1
    return 0


def _prune_login_failures(now: float) -> None:
    """창 밖으로 나간 실패 이력을 지우고, 그래도 상한이면 가장 오래 조용한 키부터 10% 버린다."""
    _, window = _login_cfg()
    for key in [k for k, ts in _LOGIN_FAILURES.items() if not any(now - t < window for t in ts)]:
        _LOGIN_FAILURES.pop(key, None)
    if len(_LOGIN_FAILURES) >= _LOGIN_FAILURE_KEYS_MAX:
        oldest = sorted(_LOGIN_FAILURES, key=lambda k: max(_LOGIN_FAILURES[k], default=0.0))
        for key in oldest[: max(1, _LOGIN_FAILURE_KEYS_MAX // 10)]:
            _LOGIN_FAILURES.pop(key, None)


def _record_login_failure(username: str, ip: str) -> None:
    import time
    now = time.time()
    if len(_LOGIN_FAILURES) >= _LOGIN_FAILURE_KEYS_MAX:
        _prune_login_failures(now)
    _LOGIN_FAILURES.setdefault(_login_key(username, ip), []).append(now)


def _clear_login_failures(username: str, ip: str) -> None:
    _LOGIN_FAILURES.pop(_login_key(username, ip), None)


# 가입 승인 시 부여 가능한 역할
_SIGNUP_ROLES = {"admin", "security", "monitor", "auditor", "helpdesk", "user"}
# LDAP 사용자 역할을 재시작 후에도 유지하기 위한 settings 키 접두사
_LDAP_ROLE_PREFIX = "ldaprole:"
# 가입 승인으로 만든 로컬 계정({password: scrypt 해시, role}) — settings 로 영속, 부팅 때 server.py 가 복원
LOCAL_ACCOUNT_PREFIX = "localacct:"


def register_auth(ctx: RouteContext) -> None:
    app = ctx.app
    sessions = ctx.sessions
    local_users = ctx.local_users
    signup_requests = ctx.signup_requests
    user_profiles = ctx.user_profiles
    user_tab_permissions = ctx.user_tab_permissions
    role_permissions = ctx.role_permissions
    _verify_credentials = ctx.verify_credentials
    _log_action = ctx.log_action
    _persist_user_profile = ctx.persist_user_profile
    _DEFAULT_ROLE_PERMISSIONS = DEFAULT_ROLE_PERMISSIONS

    @app.get("/login", include_in_schema=False, response_class=HTMLResponse)
    def login_page(request: Request, next: str = "/ui") -> str:
        # next 는 같은 사이트 경로만 (오픈 리다이렉트 차단) — 그 밖의 값은 /ui 로.
        from mori_soc.api.errors import safe_next_path
        return render_login_html(next_url=safe_next_path(next), theme=theme_from_request(request))

    @app.post("/auth/login", tags=["Auth"])
    def auth_login(body: LoginBody, request: Request = None) -> dict[str, Any]:
        """로그인: {username, password} → 세션 쿠키 설정. 반복 실패 시 계정 잠금(brute-force 완화)."""
        payload = body.as_payload()
        username = str(payload.get("username", "")).strip()
        password = str(payload.get("password", ""))
        if not username or not password:
            raise HTTPException(status_code=400, detail="아이디와 비밀번호를 입력하세요.")
        if len(username) > _USERNAME_MAX:   # 원장·실패 카운터에 닿기 전에 거부(기록도 남기지 않는다)
            raise HTTPException(status_code=400, detail="아이디가 너무 깁니다.")
        ip = _client_ip(request)
        # 인증 전 입력은 행위자가 아니다 — 실패·잠금은 anonymous 로 남기고, 입력한 아이디는 상세에 잘라 적는다.
        # (아이디를 행위자 칸에 그대로 쓰면 밖에서 남의 이름으로 원장 항목을 만들 수 있다.)
        claimed = audit_text(username, AUDIT_USERNAME_MAX)
        locked_for = _login_locked_seconds(username, ip)
        if locked_for > 0:
            _log_action("anonymous", "LOGIN_LOCKED", f"user={claimed} ip={ip} {locked_for}s 남음")
            raise HTTPException(status_code=429,
                                detail=f"로그인 시도가 너무 많습니다. {locked_for}초 후 다시 시도하세요.")
        if not _verify_credentials(username, password):
            _record_login_failure(username, ip)
            _log_action("anonymous", "LOGIN_FAIL", f"user={claimed} ip={ip} 잘못된 비밀번호")
            raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 올바르지 않습니다.")
        _clear_login_failures(username, ip)   # 성공 시 실패 카운터 리셋
        token = secrets.token_urlsafe(32)   # 256비트 — 저장소엔 SHA-256 만 남는다(repositories)
        _role = local_users.get(username, {}).get("role", "user")
        _now = _isoformat(datetime.now(tz=timezone.utc))
        sessions[token] = {
            "username": username,
            "role": _role,
            "created_at": _now,
            "last_seen": _now,
        }
        _log_action(username, "LOGIN", f"role={_role}")
        from fastapi.responses import JSONResponse
        resp = JSONResponse({"ok": True, "username": username})
        # Secure 쿠키: MORI_PUBLIC_URL 이 https 면 자동 활성(운영자가 변수 빼먹어도 안전),
        # 또는 MORI_COOKIE_SECURE=true 로 강제. HTTP 데모에서는 off(그래야 로그인 유지).
        resp.set_cookie("mori_session", token, httponly=True, samesite="lax",
                        secure=_cookie_secure(), path="/", max_age=86400 * 7)
        return resp

    @app.get("/auth/logout", include_in_schema=False)
    def auth_logout(request: Request = None) -> Any:
        """로그아웃: 세션 쿠키 삭제 후 /login 리디렉션.

        request 를 ``Request`` 로 주입받아야 쿠키의 토큰을 읽어 서버 세션도 제거한다
        (``Any`` 이면 FastAPI 가 Request 를 주입하지 않아 서버 세션이 남는다 — 영속 백엔드에선
        DB 세션이 만료까지 잔존). login/me 와 동일한 주입 패턴.
        """
        token = ""
        if hasattr(request, "cookies"):
            token = request.cookies.get("mori_session", "")
        sess = sessions.pop(token, None) if token else None
        # 세션이 있었을 때만 기록한다 — 공개 GET 이라, 세션 없는 호출(외부 링크·이미지 태그)이 원장에 쌓이지 않게.
        if sess:
            _log_action(sess.get("username") or "unknown", "LOGOUT", "")
        resp = RedirectResponse(url="/login", status_code=302)
        resp.delete_cookie("mori_session")
        return resp

    @app.get("/signup-request", include_in_schema=False, response_class=HTMLResponse)
    def signup_request_page(request: Request) -> str:
        return render_signup_request_html(theme=theme_from_request(request))

    @app.post("/auth/signup-request", tags=["Auth"])
    def submit_signup_request(payload: dict[str, Any]) -> dict[str, Any]:
        """가입 요청 제출: {username, name, email, department, reason}.

        승인제(approval): 요청만 접수하고, admin 승인 시 계정이 실제로 생성된다.
        `username` 은 로그인 아이디(승인 시 LDAP uid / 로컬 계정명으로 사용).
        """
        # 무인증 공개 경로 — 필드 길이와 대기 건수에 상한(메모리 고갈 방지). 요청 수 제한은 ratelimit.
        def _f(key: str, cap: int) -> str:
            return str(payload.get(key, "")).strip()[:cap]
        username, name, email = _f("username", 64), _f("name", 100), _f("email", 254)
        if not name or not email:
            raise HTTPException(status_code=400, detail="이름과 이메일은 필수입니다.")
        if sum(1 for r in signup_requests if r.get("status") == "pending") >= 500:
            raise HTTPException(status_code=429, detail="대기 중인 가입 요청이 너무 많습니다. 운영자에게 문의하세요.")
        if username and username in local_users:
            raise HTTPException(status_code=409, detail="이미 사용 중인 아이디입니다.")
        req = {
            "id": str(uuid.uuid4()),
            "username": username or email.split("@")[0],
            "name": name,
            "email": email,
            "department": _f("department", 100),
            "reason": _f("reason", 1000),
            "status": "pending",
            "created_at": _isoformat(datetime.now(tz=timezone.utc)),
            "reviewed_at": None,
        }
        signup_requests.append(req)
        return {"ok": True, "message": "가입 요청이 접수되었습니다. 운영자 승인 후 안내드리겠습니다."}

    # #redesign-georu 7단계 S3: 가입 요청 조회 · 승인 · 거절은 admin·security 만(auth off 데모는 통과).
    _signup_admin = [ctx.role_dep(ADMIN_SECURITY, "가입 요청 관리는 admin·security 전용입니다.")]

    @app.get("/auth/signup-requests", tags=["Auth"], dependencies=_signup_admin)
    def list_signup_requests() -> dict[str, Any]:
        """가입 요청 목록 조회 (어드민용). admin·security 만."""
        return {"requests": signup_requests, "total": len(signup_requests)}

    @app.patch("/auth/signup-requests/{req_id}", tags=["Auth"], dependencies=_signup_admin)
    def update_signup_request(req_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """가입 요청 승인/거절 (어드민용). status: approved | rejected.

        승인 시 계정을 **실제로 생성**한다:
        - LDAP 활성(`MORI_LDAP_ENABLED=true`): `ldap_add_user` 로 디렉터리에 계정 생성 →
          같은 LDAP을 보는 다른 서비스(Grafana/Zabbix/Fleet)에서도 로그인 가능. 역할은
          `ui_settings`(`ldaprole:<user>`)에 영속되어 재시작 후에도 유지.
        - LDAP 비활성(기본): 로컬 계정(local_users)으로 생성(이번 세션 유지).
        승인 body: `{status:"approved", role?, password?}` — role 기본 `user`,
        password 미지정 시 랜덤 초기 비밀번호를 생성해 응답으로 1회 반환.
        LDAP 활성이면 admin 만 승인할 수 있고, password 는 무시하고 항상 랜덤 생성한다.
        """
        valid_statuses = {"approved", "rejected", "pending"}
        new_status = str(payload.get("status", "")).strip()
        if new_status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"status must be one of: {', '.join(sorted(valid_statuses))}")

        req = next((r for r in signup_requests if r["id"] == req_id), None)
        if req is None:
            raise HTTPException(status_code=404, detail="가입 요청을 찾을 수 없습니다.")
        if new_status == "pending" and req.get("status") == "approved":
            # 계정은 이미 만들어졌는데 요청만 대기로 돌아가면 화면과 실제가 어긋난다.
            raise HTTPException(status_code=400, detail="이미 승인된 요청은 대기로 되돌릴 수 없습니다.")

        actor = ctx.session_username(request)

        result: dict[str, Any] = {}
        if new_status == "approved" and req.get("status") != "approved":
            role = str(payload.get("role", "user")).strip() or "user"
            if role not in _SIGNUP_ROLES:
                raise HTTPException(status_code=400, detail=f"role must be one of: {', '.join(sorted(_SIGNUP_ROLES))}")
            if role == "admin":
                # D2: admin 역할 부여는 admin 만(security 는 admin 이 아닌 역할로만 승인).
                ctx.require_role(request, ADMIN, detail="admin 역할은 admin 만 줄 수 있습니다.")
            username = str(req.get("username", "")).strip()
            if not username:
                raise HTTPException(status_code=400, detail="가입 요청에 아이디가 없습니다.")
            if username in local_users:
                raise HTTPException(status_code=409, detail="이미 존재하는 계정입니다.")
            cfg = ctx.auth_config
            ldap_on = cfg is not None and getattr(cfg, "ldap_enabled", False)
            if ldap_on:
                # 디렉터리 계정은 다른 서비스(Grafana/Zabbix/Fleet)에도 통한다 → /admin/ldap/users 와 같은 admin 전용,
                # 비밀번호도 승인자가 고르지 못하게 항상 랜덤 생성.
                ctx.require_role(request, ADMIN, detail="LDAP 계정을 만드는 가입 승인은 admin 전용입니다.")
                password = secrets.token_urlsafe(12)
            else:
                password = str(payload.get("password", "")).strip() or secrets.token_urlsafe(12)

            if ldap_on:
                ok, err = ldap_add_user(
                    cfg, uid=username, password=password,
                    cn=req.get("name") or username, sn=req.get("name") or username,
                    mail=req.get("email", ""),
                )
                if not ok:
                    raise HTTPException(status_code=502, detail=f"LDAP 계정 생성 실패: {err}")
                # 역할만 로컬에 매핑(비밀번호는 LDAP이 검증) + settings에 영속
                local_users[username] = {"password": "", "role": role}
                ctx.settings[_LDAP_ROLE_PREFIX + username] = role
                if ctx.persist_setting:
                    ctx.persist_setting(_LDAP_ROLE_PREFIX + username, actor)
                result["backend"] = "ldap"
            else:
                # 평문 대신 scrypt 해시만 들고, 재시작해도 계정이 남도록 settings 로 영속한다.
                local_users[username] = {"password": hash_password(password), "role": role}
                ctx.settings[LOCAL_ACCOUNT_PREFIX + username] = json.dumps(local_users[username])
                if ctx.persist_setting:
                    ctx.persist_setting(LOCAL_ACCOUNT_PREFIX + username, actor)
                result["backend"] = "local"

            result["username"] = username
            result["role"] = role
            result["initial_password"] = password  # 1회 노출(운영자가 사용자에게 전달)
            if _log_action:
                _log_action(actor or "unknown", "SIGNUP_APPROVE",
                            f"{username} → role={role} ({result['backend']})")

        req["status"] = new_status
        req["reviewed_at"] = _isoformat(datetime.now(tz=timezone.utc))
        return {**req, **result}

    def _user_profile(uname: str) -> dict[str, Any]:
        """username → 프로필 dict (없으면 빈 기본값)."""
        p = user_profiles.get(uname, {})
        return {
            "display_name": p.get("display_name", ""),
            "department": p.get("department", ""),
            "assigned_servers": list(p.get("assigned_servers", [])),
        }

    @app.get("/auth/me", tags=["Auth"])
    def auth_me(request: Request) -> dict[str, Any]:
        """현재 로그인한 사용자 정보 조회."""
        token = request.cookies.get("mori_session", "")
        sess = sessions.get(token)
        acct_roles = parse_account_view_roles(ctx.settings)
        if not sess:
            return {
                "username": "anonymous",
                "role": "user",
                "allowed_tabs": _DEFAULT_ROLE_PERMISSIONS.get("user", ["dashboard", "assets", "guides"]),
                "account_view_roles": acct_roles,
                **_user_profile("anonymous"),
            }
        role = sess.get("role", "user")
        uname = sess["username"]
        # 유저별 개별 설정이 있으면 우선 적용, 없으면 역할 기본값
        if uname in user_tab_permissions:
            allowed = user_tab_permissions[uname]
        else:
            allowed = role_permissions.get(role, _DEFAULT_ROLE_PERMISSIONS.get(role, ["dashboard", "assets", "guides"]))
        return {
            "username": uname,
            "role": role,
            "allowed_tabs": allowed,
            "account_view_roles": acct_roles,
            **_user_profile(uname),
        }

    @app.get("/auth/profile", tags=["Auth"])
    def get_profile(request: Request) -> dict[str, Any]:
        """현재 로그인한 사용자의 프로필 조회."""
        token = request.cookies.get("mori_session", "")
        sess = sessions.get(token)
        if not sess:
            raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
        uname = sess["username"]
        return {"username": uname, **_user_profile(uname)}

    @app.post("/auth/profile", tags=["Auth"])
    def update_profile(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        """현재 로그인한 사용자의 프로필 업서트. {display_name, department, assigned_servers[]}"""
        token = request.cookies.get("mori_session", "")
        sess = sessions.get(token)
        if not sess:
            raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
        uname = sess["username"]
        display_name = str(payload.get("display_name", "")).strip()
        department = str(payload.get("department", "")).strip()
        raw_servers = payload.get("assigned_servers", [])
        if isinstance(raw_servers, str):
            raw_servers = [s for s in raw_servers.replace(",", "\n").splitlines()]
        assigned_servers = [str(s).strip() for s in raw_servers if str(s).strip()]
        user_profiles[uname] = {
            "display_name": display_name,
            "department": department,
            "assigned_servers": assigned_servers,
            "updated_at": _isoformat(datetime.now(tz=timezone.utc)),
        }
        _persist_user_profile(uname)
        return {"ok": True, "username": uname, **_user_profile(uname)}


__all__ = ["register_auth"]
