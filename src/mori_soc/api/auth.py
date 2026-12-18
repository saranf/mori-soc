"""Authentication, LDAP, RBAC, and session-management primitives.

Extracted from ``server.py`` (Task J-3). This module holds the *stateless*
auth logic — LDAP credential verification, environment-driven configuration,
the default RBAC table, local-account seeding, and a factory that builds the
session-auth middleware. Per-app mutable state (``sessions``, role overrides,
user profiles) stays owned by :func:`create_app` and is passed in where needed.

Dependency direction: ``i18n.py → templates.py → server.py`` with ``auth.py``
sitting alongside as a leaf used by ``server.py`` (no circular imports).
"""
from __future__ import annotations

import hmac
import os
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote as _url_quote
from urllib.parse import urlsplit as _urlsplit

from mori_soc.collectors.ldap_directory import ldaps_error_text, ldaps_tls

# CSRF: 쿠키 세션으로 인증된 상태변경 요청에만 Origin allowlist 를 적용한다.
_CSRF_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _isoformat_utc(ts: float) -> str:
    from datetime import datetime as _dt
    from datetime import timezone as _tz
    return _dt.fromtimestamp(ts, tz=_tz.utc).isoformat()


def _session_ttls() -> tuple[int, int]:
    """(idle 초, absolute 초) — 미활동/절대 수명. env 로 조정."""
    def _int(name: str, default: int) -> int:
        try:
            return max(1, int(os.environ.get(name, "").strip() or default))
        except ValueError:
            return default
    return _int("MORI_SESSION_IDLE_SECONDS", 28800), _int("MORI_SESSION_ABSOLUTE_SECONDS", 604800)


def _session_expired(sess: dict[str, Any], now_ts: float) -> bool:
    """idle(마지막 활동) 또는 absolute(생성) 수명 초과 여부."""
    from datetime import datetime as _dt
    idle, absolute = _session_ttls()

    def _age(key: str) -> float:
        raw = str(sess.get(key) or "")
        if not raw:
            return 0.0
        try:
            return now_ts - _dt.fromisoformat(raw).timestamp()
        except ValueError:
            return 0.0

    created_age = _age("created_at")
    last_age = _age("last_seen") if sess.get("last_seen") else created_age
    return created_age > absolute or last_age > idle


def _origin_allowed(origin: str, host_header: str) -> bool:
    """Origin(scheme://host:port) 이 자기 자신·MORI_PUBLIC_URL·MORI_ALLOWED_ORIGINS 중 하나인가."""
    origin_host = _urlsplit(origin).netloc.lower()
    if not origin_host:
        # 'null'(sandbox iframe · data: · 일부 리다이렉트) 이나 파싱 불가 값은 교차 출처로 본다 —
        # 예전엔 통과시켜 SameSite=Lax 하나에만 기대고 있었다.
        return False
    if origin_host == (host_header or "").lower():
        return True  # 동일 출처
    allowed: set[str] = set()
    pub = os.environ.get("MORI_PUBLIC_URL", "").strip().lower()
    if pub:
        allowed.add(_urlsplit(pub).netloc)
    for extra in os.environ.get("MORI_ALLOWED_ORIGINS", "").split(","):
        extra = extra.strip().lower()
        if extra:
            allowed.add(_urlsplit(extra).netloc if "://" in extra else extra)
    return origin_host in allowed

try:
    from ldap3 import (
        ALL as _LDAP_ALL,
    )
    from ldap3 import (
        MODIFY_ADD as _LDAP_MODIFY_ADD,
    )
    from ldap3 import (
        MODIFY_DELETE as _LDAP_MODIFY_DELETE,
    )
    from ldap3 import (
        MODIFY_REPLACE as _LDAP_MODIFY_REPLACE,
    )
    from ldap3 import (
        SUBTREE as _LDAP_SUBTREE,
    )
    from ldap3 import (
        Connection as _LdapConnection,
    )
    from ldap3 import (
        Server as _LdapServer,
    )
    LDAP3_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised by runtime guard tests
    _LdapServer = None
    _LdapConnection = None
    _LDAP_ALL = None
    _LDAP_SUBTREE = None
    _LDAP_MODIFY_REPLACE = None
    _LDAP_MODIFY_ADD = None
    _LDAP_MODIFY_DELETE = None
    LDAP3_AVAILABLE = False


# Role permissions: role -> list of allowed tab ids
DEFAULT_ROLE_PERMISSIONS: dict[str, list[str]] = {
    "admin": ["dashboard", "triage", "incidents", "assets", "compliance", "guides"],
    "security": ["dashboard", "triage", "incidents", "assets", "compliance", "guides"],
    "monitor": ["dashboard", "triage", "assets", "compliance", "guides"],
    "auditor": ["dashboard", "compliance", "guides"],
    "helpdesk": ["dashboard", "assets", "guides"],
    "user": ["dashboard", "assets", "guides"],
}

# 계정 거버넌스(계정 탭·호스트 상세 계정 섹션·/accounts/*) 열람 역할.
# 기본 admin·security. admin이 ui_settings의 account_view_roles 로 자유롭게 조정.
_ALL_ROLES = ("admin", "security", "monitor", "auditor", "helpdesk", "user")
DEFAULT_ACCOUNT_VIEW_ROLES: list[str] = ["admin", "security"]


def parse_account_view_roles(settings: dict[str, str] | None) -> list[str]:
    """``ui_settings['account_view_roles']`` (콤마 구분)를 유효 역할 목록으로 파싱.

    admin은 항상 포함(자기 자신 lock-out 방지). 값이 없으면 기본값.
    """
    raw = (settings or {}).get("account_view_roles", "") if settings else ""
    roles = [r.strip() for r in str(raw).replace(";", ",").split(",") if r.strip()]
    valid = [r for r in roles if r in _ALL_ROLES]
    if not valid:
        return list(DEFAULT_ACCOUNT_VIEW_ROLES)
    if "admin" not in valid:
        valid = ["admin", *valid]
    return valid


@dataclass
class AuthConfig:
    """Environment-driven authentication configuration."""

    ldap_url: str
    ldap_bind_dn: str
    ldap_bind_pw: str
    ldap_base_dn: str
    ldap_user_attr: str
    ldap_enabled: bool
    admin_user: str
    admin_password: str
    auth_enabled: bool


def _env_first(*names: str, default: str = "") -> str:
    """First non-empty env var among ``names`` (for MORI_LDAP_* → LDAP_* fallback)."""
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return default


def read_auth_config() -> AuthConfig:
    """Read auth-related environment variables into an :class:`AuthConfig`.

    LDAP is **opt-in**: it activates only when ``MORI_LDAP_ENABLED`` is truthy
    *and* an LDAP URL is set *and* ``ldap3`` is installed. Env var names accept the
    canonical ``MORI_LDAP_*`` form (as wired in docker-compose), falling back to the
    legacy unprefixed ``LDAP_*`` for backward compatibility.
    """
    ldap_url = _env_first("MORI_LDAP_URL", "LDAP_URL")
    ldap_bind_dn = _env_first("MORI_LDAP_BIND_DN", "LDAP_BIND_DN")
    ldap_bind_pw = _env_first("MORI_LDAP_BIND_PW", "MORI_LDAP_BIND_PASSWORD", "LDAP_BIND_PASSWORD")
    ldap_base_dn = _env_first("MORI_LDAP_BASE_DN", "LDAP_BASE_DN")
    ldap_user_attr = _env_first("MORI_LDAP_USER_ATTR", "LDAP_USER_ATTR", default="uid")
    ldap_flag = os.environ.get("MORI_LDAP_ENABLED", "").strip().lower() in ("1", "true", "yes", "on")
    ldap_enabled = bool(ldap_flag and ldap_url and LDAP3_AVAILABLE)
    admin_user = os.environ.get("MORI_ADMIN_USER", "admin")
    admin_password = os.environ.get("MORI_ADMIN_PASSWORD", "1234")
    auth_enabled = bool(os.environ.get("MORI_AUTH_ENABLED", "") or ldap_enabled)
    return AuthConfig(
        ldap_url=ldap_url,
        ldap_bind_dn=ldap_bind_dn,
        ldap_bind_pw=ldap_bind_pw,
        ldap_base_dn=ldap_base_dn,
        ldap_user_attr=ldap_user_attr,
        ldap_enabled=ldap_enabled,
        admin_user=admin_user,
        admin_password=admin_password,
        auth_enabled=auth_enabled,
    )


def default_local_users(admin_user: str, admin_password: str, *, include_demo: bool = True) -> dict[str, dict[str, str]]:
    """Predefined local accounts: username -> {password, role}.

    역할별 데모 계정(비밀번호 1234)은 데모 모드에서만 — 운영 모드에선 admin 만 남긴다.
    """
    users = {admin_user: {"password": admin_password, "role": "admin"}}
    if not include_demo:
        return users
    return {
        **users,
        "security": {"password": "1234", "role": "security"},
        "monitor": {"password": "1234", "role": "monitor"},
        "auditor": {"password": "1234", "role": "auditor"},
        "helpdesk": {"password": "1234", "role": "helpdesk"},
    }


# LDAP 필터·DN 에 그대로 들어가는 uid 는 안전 문자만 허용 — `*`·`(`·`,`·`=` 로 필터/DN 인젝션 차단.
_LDAP_UID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,63}")


def ldap_uid_ok(uid: str) -> bool:
    return bool(_LDAP_UID_RE.fullmatch(uid or ""))


def ldap_verify(
    username: str,
    password: str,
    ldap_url: str,
    bind_dn: str,
    bind_pw: str,
    base_dn: str,
    user_attr: str,
) -> bool:
    """Synchronous LDAP credential verification. Returns True if authenticated."""
    if not LDAP3_AVAILABLE or _LdapServer is None or not ldap_uid_ok(username):
        return False
    try:
        server = _LdapServer(ldap_url, get_info=_LDAP_ALL, connect_timeout=5, tls=ldaps_tls(ldap_url))
        user_dn: str
        if bind_dn and base_dn:
            # Search-then-bind: use service account to find the user DN
            admin_conn = _LdapConnection(server, bind_dn, bind_pw, auto_bind=True)
            # 'dn' 은 유효한 속성 타입이 아니므로 요청하지 않는다(entry_dn 은 항상 제공됨).
            admin_conn.search(base_dn, f"({user_attr}={username})", search_scope=_LDAP_SUBTREE, attributes=["cn"])
            if not admin_conn.entries:
                return False
            user_dn = str(admin_conn.entries[0].entry_dn)
        else:
            # Simple bind: construct DN directly
            user_dn = f"{user_attr}={username},{base_dn}" if base_dn else f"{user_attr}={username}"
        conn = _LdapConnection(server, user_dn, password, auto_bind=True)
        return conn.bound
    except Exception as exc:
        hinted = ldaps_error_text(ldap_url, exc)
        if hinted != str(exc):  # 인증서 검증 실패는 '비밀번호 틀림'과 구분되게 로그에 남긴다
            import logging
            logging.getLogger(__name__).error("LDAP login unavailable: %s", hinted)
        return False


_SCRYPT_PREFIX = "scrypt$"
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2 ** 14, 8, 1


def hash_password(password: str) -> str:
    """로컬 계정 비밀번호 → ``scrypt$<salt hex>$<hash hex>`` (평문은 저장 · 보관하지 않는다)."""
    import hashlib
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    return f"{_SCRYPT_PREFIX}{salt.hex()}${dk.hex()}"


def check_password(stored: str, password: str) -> bool:
    """scrypt 해시면 해시로, 아니면(env 로 받은 admin · 데모 계정) 상수 시간 비교."""
    import hashlib
    if stored.startswith(_SCRYPT_PREFIX):
        try:
            salt_hex, dk_hex = stored[len(_SCRYPT_PREFIX):].split("$", 1)
            dk = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex),
                                n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
        except ValueError:
            return False
        return hmac.compare_digest(dk.hex(), dk_hex)
    return hmac.compare_digest(stored.encode(), password.encode())


def verify_credentials(
    username: str,
    password: str,
    config: AuthConfig,
    local_users: dict[str, dict[str, str]],
) -> bool:
    """LDAP(설정 시) → 로컬 계정 순으로 인증.

    비밀번호를 가진 로컬 계정(admin 등) 이름은 로컬 비밀번호로만 인증한다 — 디렉터리에 같은 uid 를
    만들 수 있는 사람이 로컬 admin 역할을 가로채지 못하게(역할은 이름으로 조회되므로).
    """
    user = local_users.get(username)
    if config.ldap_enabled and not (user and user.get("password")):
        try:
            if ldap_verify(
                username,
                password,
                config.ldap_url,
                config.ldap_bind_dn,
                config.ldap_bind_pw,
                config.ldap_base_dn,
                config.ldap_user_attr,
            ):
                return True
        except Exception:
            pass
    return user is not None and bool(user["password"]) and check_password(str(user["password"]), str(password))


def ldap_add_user(
    config: AuthConfig,
    uid: str,
    password: str,
    cn: str = "",
    sn: str = "",
    mail: str = "",
) -> tuple[bool, str]:
    """Create an ``inetOrgPerson`` under the LDAP base DN. Returns (ok, error).

    Used by the approval-based signup flow to provision a real account that can
    then log in to MORI **and** any other service pointed at the same directory
    (Grafana/Zabbix/Fleet). Requires ``config.ldap_bind_dn`` to have write access.
    """
    if not config.ldap_enabled or not LDAP3_AVAILABLE or _LdapServer is None:
        return False, "LDAP is not enabled"
    if not ldap_uid_ok(uid):
        return False, "invalid uid"
    if not (config.ldap_bind_dn and config.ldap_base_dn):
        return False, "LDAP bind DN / base DN required for account creation"
    try:
        server = _LdapServer(config.ldap_url, get_info=_LDAP_ALL, connect_timeout=5, tls=ldaps_tls(config.ldap_url))
        conn = _LdapConnection(server, config.ldap_bind_dn, config.ldap_bind_pw, auto_bind=True)
        user_dn = f"{config.ldap_user_attr}={uid},{config.ldap_base_dn}"
        attrs: dict[str, Any] = {
            "objectClass": ["inetOrgPerson", "organizationalPerson", "person", "top"],
            "cn": cn or uid,
            "sn": sn or uid,
            "userPassword": password,
        }
        if mail:
            attrs["mail"] = mail
        ok = conn.add(user_dn, attributes=attrs)
        if not ok:
            return False, str(conn.result.get("description", conn.result))
        return True, ""
    except Exception as exc:  # pragma: no cover - network/dir errors
        return False, ldaps_error_text(config.ldap_url, exc)


def _ldap_admin_conn(config: AuthConfig):
    """Bind as the service account for admin operations. Returns (conn, error)."""
    if not config.ldap_enabled or not LDAP3_AVAILABLE or _LdapServer is None:
        return None, "LDAP is not enabled"
    if not (config.ldap_bind_dn and config.ldap_base_dn):
        return None, "LDAP bind DN / base DN required"
    try:
        server = _LdapServer(config.ldap_url, get_info=_LDAP_ALL, connect_timeout=5, tls=ldaps_tls(config.ldap_url))
        return _LdapConnection(server, config.ldap_bind_dn, config.ldap_bind_pw, auto_bind=True), ""
    except Exception as exc:  # pragma: no cover
        return None, ldaps_error_text(config.ldap_url, exc)


def ldap_list_users(config: AuthConfig, limit: int = 500) -> tuple[list[dict[str, str]], str]:
    """List directory users under the base DN. Returns (users, error)."""
    conn, err = _ldap_admin_conn(config)
    if conn is None:
        return [], err
    try:
        conn.search(
            config.ldap_base_dn, "(objectClass=inetOrgPerson)",
            search_scope=_LDAP_SUBTREE, attributes=["cn", "mail", config.ldap_user_attr],
            size_limit=max(1, int(limit)),
        )
        out: list[dict[str, str]] = []
        for e in conn.entries:
            attrs = e.entry_attributes_as_dict
            uid_vals = attrs.get(config.ldap_user_attr) or []
            cn_vals = attrs.get("cn") or []
            mail_vals = attrs.get("mail") or []
            out.append({
                "uid": str(uid_vals[0]) if uid_vals else "",
                "cn": str(cn_vals[0]) if cn_vals else "",
                "mail": str(mail_vals[0]) if mail_vals else "",
                "dn": str(e.entry_dn),
            })
        out.sort(key=lambda r: r["uid"])
        return out, ""
    except Exception as exc:  # pragma: no cover
        return [], str(exc)


def ldap_delete_user(config: AuthConfig, uid: str) -> tuple[bool, str]:
    """Delete ``uid=<uid>,<base_dn>``. Returns (ok, error)."""
    if not ldap_uid_ok(uid):
        return False, "invalid uid"
    conn, err = _ldap_admin_conn(config)
    if conn is None:
        return False, err
    try:
        user_dn = f"{config.ldap_user_attr}={uid},{config.ldap_base_dn}"
        ok = conn.delete(user_dn)
        if not ok:
            return False, str(conn.result.get("description", conn.result))
        return True, ""
    except Exception as exc:  # pragma: no cover
        return False, str(exc)


def ldap_set_password(config: AuthConfig, uid: str, password: str) -> tuple[bool, str]:
    """Reset ``userPassword`` for ``uid``. Returns (ok, error)."""
    if not ldap_uid_ok(uid):
        return False, "invalid uid"
    conn, err = _ldap_admin_conn(config)
    if conn is None:
        return False, err
    if _LDAP_MODIFY_REPLACE is None:
        return False, "ldap3 unavailable"
    try:
        user_dn = f"{config.ldap_user_attr}={uid},{config.ldap_base_dn}"
        ok = conn.modify(user_dn, {"userPassword": [(_LDAP_MODIFY_REPLACE, [password])]})
        if not ok:
            return False, str(conn.result.get("description", conn.result))
        return True, ""
    except Exception as exc:  # pragma: no cover
        return False, str(exc)


# ── 서비스 그룹 (groupOfNames) ──────────────────────────────────────────────────
# 같은 LDAP 을 보는 다른 서비스(Zabbix JIT 등)는 그룹 멤버십으로 권한을 정한다. 어드민 콘솔에서
# 사용자별 그룹을 직접 바꿀 수 있게 목록·변경 함수를 둔다. 그룹 위치는 MORI_LDAP_GROUP_BASE_DN,
# 없으면 사용자 OU 의 부모 아래 ou=groups (ou=users,dc=mori,dc=local → ou=groups,dc=mori,dc=local).

def ldap_group_base_dn(config: AuthConfig) -> str:
    explicit = os.getenv("MORI_LDAP_GROUP_BASE_DN", "").strip()
    if explicit:
        return explicit
    base = (config.ldap_base_dn or "").strip()
    parent = base.split(",", 1)[1].strip() if "," in base else base
    return f"ou=groups,{parent}" if parent else ""


def _dn_key(dn: str) -> str:
    return ",".join(part.strip().lower() for part in str(dn).split(","))


def _user_dn(config: AuthConfig, uid: str) -> str:
    return f"{config.ldap_user_attr}={uid},{config.ldap_base_dn}"


def ldap_list_groups(config: AuthConfig) -> tuple[list[dict[str, Any]], str]:
    """그룹 목록 [{cn, description, dn, members:[dn…]}]. Returns (groups, error)."""
    base = ldap_group_base_dn(config)
    if not base:
        return [], "group base DN 을 정할 수 없음 (MORI_LDAP_GROUP_BASE_DN)"
    conn, err = _ldap_admin_conn(config)
    if conn is None:
        return [], err
    try:
        conn.search(base, "(objectClass=groupOfNames)", search_scope=_LDAP_SUBTREE,
                    attributes=["cn", "description", "member"])
        out: list[dict[str, Any]] = []
        for e in conn.entries:
            a = e.entry_attributes_as_dict
            cn = (a.get("cn") or [""])[0]
            desc = (a.get("description") or [""])[0]
            out.append({"cn": str(cn), "description": str(desc), "dn": str(e.entry_dn),
                        "members": [str(m) for m in (a.get("member") or [])]})
        out.sort(key=lambda g: g["cn"])
        return out, ""
    except Exception as exc:  # pragma: no cover - network/dir errors
        return [], str(exc)


def ldap_user_groups(config: AuthConfig, uid: str, groups: list[dict[str, Any]]) -> list[str]:
    """``groups``(ldap_list_groups 결과) 중 ``uid`` 가 속한 그룹 cn 목록."""
    key = _dn_key(_user_dn(config, uid))
    return [g["cn"] for g in groups if any(_dn_key(m) == key for m in g.get("members", []))]


def ldap_set_user_groups(config: AuthConfig, uid: str, wanted: list[str]) -> tuple[list[str], str]:
    """``uid`` 의 그룹 멤버십을 ``wanted``(cn 목록)로 맞춘다. Returns (현재 그룹 cn 목록, error).

    groupOfNames 는 member 가 최소 1개여야 해서, 마지막 멤버를 빼야 하면 바인드 계정을
    자리표시 멤버로 먼저 넣는다(다른 서비스 권한엔 영향 없음 — 사람 계정이 아님).
    """
    if not ldap_uid_ok(uid):
        return [], "invalid uid"
    if _LDAP_MODIFY_ADD is None or _LDAP_MODIFY_DELETE is None:
        return [], "ldap3 unavailable"
    groups, err = ldap_list_groups(config)
    if err:
        return [], err
    known = {g["cn"]: g for g in groups}
    unknown = sorted(set(wanted) - set(known))
    if unknown:
        return [], "unknown group: " + ", ".join(unknown)
    conn, err = _ldap_admin_conn(config)
    if conn is None:
        return [], err
    user_dn = _user_dn(config, uid)
    key = _dn_key(user_dn)
    try:
        for cn, g in known.items():
            members = g.get("members", [])
            has = any(_dn_key(m) == key for m in members)
            if cn in wanted and not has:
                if not conn.modify(g["dn"], {"member": [(_LDAP_MODIFY_ADD, [user_dn])]}):
                    return [], f"{cn}: " + str(conn.result.get("description", conn.result))
            elif cn not in wanted and has:
                mine = [m for m in members if _dn_key(m) == key]
                if len(members) - len(mine) == 0 and config.ldap_bind_dn:
                    conn.modify(g["dn"], {"member": [(_LDAP_MODIFY_ADD, [config.ldap_bind_dn])]})
                if not conn.modify(g["dn"], {"member": [(_LDAP_MODIFY_DELETE, mine)]}):
                    return [], f"{cn}: " + str(conn.result.get("description", conn.result))
    except Exception as exc:  # pragma: no cover - network/dir errors
        return [], str(exc)
    after, err = ldap_list_groups(config)
    return (ldap_user_groups(config, uid, after) if not err else sorted(wanted)), ""


# 운영 모드(production_mode)에선 공개에서 빠지는 경로 — 전체 API 지도 · 내부 지표.
# /metrics 는 로그인 세션 또는 Authorization: Bearer $MORI_METRICS_TOKEN (Prometheus bearer_token) 로 연다.
PRODUCTION_PRIVATE_PATHS = {"/docs", "/openapi.json", "/redoc", "/metrics"}


def _is_public_path(path: str) -> bool:
    from mori_soc._env import production_mode
    if production_mode() and (path in PRODUCTION_PRIVATE_PATHS or path.startswith("/redoc")):
        return False
    return path in AUTH_PUBLIC_PATHS or path.startswith(("/redoc", "/static", "/ingest/"))


def _metrics_token_ok(request: Any) -> bool:
    want = os.environ.get("MORI_METRICS_TOKEN", "").strip()
    got = request.headers.get("authorization", "")
    return bool(want) and hmac.compare_digest(got.encode(), f"Bearer {want}".encode())


# Public paths that bypass the session-auth middleware.
AUTH_PUBLIC_PATHS = {
    "/login", "/signup-request",
    "/auth/login", "/auth/logout", "/auth/signup-request", "/auth/me",
    "/docs", "/openapi.json", "/redoc", "/health", "/health/live", "/health/ready", "/metrics",
    # CI 스캐너 자산(고객 GitHub Actions가 세션 없이 GET) — 시크릿 없음.
    # 무료 경로가 쓰는 pii-rules/flow-scanner, 유료 경로가 쓰는 fullscan 스크립트.
    "/privacy/pii-rules.yml", "/privacy/flow-scanner.py", "/code-review/fullscan.py",
    "/code-review/scanners/manifest.json",
}


def build_session_auth_middleware(sessions: dict[str, dict[str, Any]]):
    """Build a Starlette ``BaseHTTPMiddleware`` enforcing cookie-based sessions.

    The returned class closes over the live ``sessions`` dict owned by
    :func:`create_app`, so token revocation/expiry stays in sync without
    sharing module-level state.
    """
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.requests import Request as _StarletteRequest
    from starlette.responses import Response as _StarletteResponse

    class _SessionAuthMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: _StarletteRequest, call_next):  # type: ignore[override]
            path = request.url.path
            # ``/ingest/*`` push 엔드포인트는 자체 토큰(MORI_INGEST_TOKEN) 또는 세션
            # 인증을 핸들러에서 직접 강제한다 → 세션 미들웨어는 우회해야 무세션 토큰
            # push(에이전트/CSOP)가 가능. (조회용 /evidence 는 우회하지 않고 RBAC 적용.)
            if _is_public_path(path) or (path == "/metrics" and _metrics_token_ok(request)):
                return await call_next(request)
            token = request.cookies.get("mori_session", "")
            if token and token in sessions:
                # 세션 수명(#13): idle/absolute 초과면 서버측 무효화 → 미인증 처리.
                import time as _time
                _now = _time.time()
                if _session_expired(sessions[token], _now):
                    sessions.pop(token, None)
                else:
                    sessions[token]["last_seen"] = _isoformat_utc(_now)
                if token not in sessions:
                    token = ""  # 만료 → 아래 미인증 경로로
            if token and token in sessions:
                # CSRF: 쿠키 인증된 상태변경 요청에 '교차 출처' Origin 이 붙으면 차단한다.
                # (Origin 헤더가 아예 없는 비브라우저/서버-서버 호출은 통과 — SameSite=Lax 와 이중방어.
                #  'null' 은 위 _origin_allowed 가 교차 출처로 막는다.)
                if request.method in _CSRF_METHODS:
                    origin = request.headers.get("origin", "")
                    if origin and not _origin_allowed(origin, request.headers.get("host", "")):
                        return _StarletteResponse(
                            status_code=403,
                            content='{"detail":"CSRF: cross-origin state change blocked","code":"forbidden","retryable":false}',
                            media_type="application/json",
                        )
                return await call_next(request)
            # Not authenticated
            # 브라우저 화면 이동(GET/HEAD + Accept: text/html, XHR 아님)만 로그인 쪽으로 보낸다.
            # 돌아갈 주소(next)는 같은 사이트 경로 + 쿼리만 — safe_next_path 가 "//" · "/\\" 등을 걸러 낸다.
            from mori_soc.api.errors import safe_next_path, wants_html
            if wants_html(request):
                target = path + (f"?{request.url.query}" if request.url.query else "")
                return _StarletteResponse(
                    status_code=302,
                    headers={
                        "location": f"/login?next={_url_quote(safe_next_path(target), safe='')}",
                        "cache-control": "no-store",
                    },
                    content="",
                )
            return _StarletteResponse(
                status_code=401,
                content='{"detail":"Unauthorized. Please login at /login","code":"auth_required","retryable":false}',
                media_type="application/json",
            )

    return _SessionAuthMiddleware
