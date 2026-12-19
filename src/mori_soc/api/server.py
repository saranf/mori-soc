from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qs as _parse_qs

from mori_soc._env import production_mode, strict_profile
from mori_soc.api.auth import (
    DEFAULT_ROLE_PERMISSIONS,
    build_session_auth_middleware,
    default_local_users,
    read_auth_config,
    verify_credentials,
)
from mori_soc.api.payloads import (
    _default_dashboard_preferences,
    _isoformat,
    _merge_dashboard_preferences,
    build_dashboard_payload,
    build_pdca_payload,
    build_query_request,
    interpret_query_text,
)
from mori_soc.api.routes import RouteContext
from mori_soc.api.templates import (
    DEFAULT_UI_PAYLOAD,
    render_login_html,
    render_query_console_html,
    render_signup_request_html,
    render_user_dashboard_html,
)
from mori_soc.repositories import InMemoryStateRepository, StateRepository
from mori_soc.services.query_service import InMemoryQueryStore, QueryService
from mori_soc.util import (
    AUDIT_ACTION_MAX,
    AUDIT_DETAIL_MAX,
    AUDIT_USERNAME_MAX,
    audit_text,
)

try:
    from fastapi import FastAPI, HTTPException, Request
except ImportError:  # pragma: no cover - exercised by runtime guard tests
    FastAPI = None
    HTTPException = None


logger = logging.getLogger("mori_soc.api")


# Placeholder password patterns that indicate operators have not customised .env.
# Used by `_warn_insecure_defaults` at app startup to emit audit-visible warnings.
_INSECURE_PLACEHOLDER_PREFIXES = ("change_this_", "generate_with_")
# compose 기본값(LDAP_ADMIN_PASSWORD=admin 등) 그대로인 비밀번호 — 접두사가 없어도 약한 값.
_INSECURE_DEFAULT_VALUES = {"admin", "mori", "zabbix", "fleet", "password", "1234"}
_INSECURE_CHECKED_ENV_VARS = (
    "MORI_DB_PASSWORD",
    "MORI_LDAP_BIND_PASSWORD",
    "LDAP_ADMIN_PASSWORD",
    "ZABBIX_DB_PASSWORD",
    "FLEET_DB_PASSWORD",
    "FLEET_DB_ROOT_PASSWORD",
    "FLEET_SERVER_PRIVATE_KEY",
)


def _warn_insecure_defaults() -> list[str]:
    """Scan critical env vars for placeholder values and emit warning logs.

    Returns the list of variable names still using placeholders so callers
    (e.g. /health) can surface the result without re-reading the environment.
    """
    flagged: list[str] = []
    for name in _INSECURE_CHECKED_ENV_VARS:
        value = os.environ.get(name, "")
        if not value:
            continue
        if value in _INSECURE_DEFAULT_VALUES or any(value.startswith(p) for p in _INSECURE_PLACEHOLDER_PREFIXES):
            flagged.append(name)
    # compose 는 LDAP 미사용이어도 바인드 비밀번호를 'admin' 으로 채운다 — LDAP 를 켰을 때만 본다.
    if os.environ.get("MORI_LDAP_ENABLED", "").strip().lower() in ("1", "true", "yes", "on"):
        if os.environ.get("MORI_LDAP_BIND_PW", "") in _INSECURE_DEFAULT_VALUES:
            flagged.append("MORI_LDAP_BIND_PW")
    admin_pw = os.environ.get("MORI_ADMIN_PASSWORD", "1234")
    # .env.example 의 placeholder(change_this_admin_password)를 그대로 둔 것도 약한 값이다 — 누구나 아는 문자열
    if admin_pw in ("1234", "admin", "password") or any(admin_pw.startswith(p) for p in _INSECURE_PLACEHOLDER_PREFIXES):
        flagged.append("MORI_ADMIN_PASSWORD")
    # 인증이 꺼진 채로 뜨면 모든 API/대시보드가 무인증 공개다 — 조용히 넘기지 않고 크게 경고.
    _auth_env = os.environ.get("MORI_AUTH_ENABLED", "").strip()
    _ldap_on = bool(os.environ.get("MORI_LDAP_ENABLED", "").strip()
                    or os.environ.get("MORI_LDAP_URL", "").strip())
    if not _auth_env and not _ldap_on:
        logger.warning(
            "[security] AUTH DISABLED — 세션 인증이 꺼져 모든 API·대시보드가 무인증 공개 상태입니다. "
            "운영 배포 전 MORI_AUTH_ENABLED=true 를 반드시 설정하세요."
        )
        flagged.append("MORI_AUTH_ENABLED")
    if flagged:
        logger.warning(
            "[security] insecure default credentials detected for: %s — update .env before production use",
            ", ".join(flagged),
        )
    return flagged


def create_query_service(store: InMemoryQueryStore | None = None) -> QueryService:
    return QueryService(store or InMemoryQueryStore())


def create_query_service_from_env() -> QueryService:
    database_url = os.getenv("MORI_DATABASE_URL", "").strip()
    backend = os.getenv("MORI_QUERY_BACKEND", "postgres" if database_url else "memory").strip().lower()
    if backend == "memory":
        return create_query_service()
    if backend == "postgres":
        if not database_url:
            raise RuntimeError("MORI_DATABASE_URL must be set when MORI_QUERY_BACKEND=postgres")
        from mori_soc.repositories import PostgresRepository, snapshot_to_query_store

        repository = PostgresRepository(database_url)
        return QueryService(snapshot_to_query_store(repository.snapshot()))
    raise RuntimeError(f"Unsupported MORI_QUERY_BACKEND: {backend}")


def create_state_repository_from_env() -> StateRepository:
    """Select the operational-state backend from env (mirrors query-service selection).

    Defaults to in-memory unless ``MORI_DATABASE_URL`` is set; ``MORI_QUERY_BACKEND``
    forces the choice. Postgres requires ``MORI_DATABASE_URL``.
    """
    database_url = os.getenv("MORI_DATABASE_URL", "").strip()
    backend = os.getenv("MORI_QUERY_BACKEND", "postgres" if database_url else "memory").strip().lower()
    if backend == "memory":
        return InMemoryStateRepository()
    if backend == "postgres":
        if not database_url:
            raise RuntimeError("MORI_DATABASE_URL must be set when MORI_QUERY_BACKEND=postgres")
        from mori_soc.repositories import PostgresStateRepository

        return PostgresStateRepository(database_url)
    raise RuntimeError(f"Unsupported MORI_QUERY_BACKEND: {backend}")


# ── i18n shared runtime ──────────────────────────────────────────────────────
# The runtime script + translation dictionaries live in ``i18n.py`` and are
# imported at the top of this module (Task J-1 modularization). The login/signup
# page templates live in ``templates.py`` (Task J-2) and are imported above; the
# larger dashboard/console templates below embed the i18n runtime via
# :func:`_i18n_script`.


# 운영/데모 판정은 mori_soc._env 단일 출처 — 기존 이름은 호출부·테스트 호환용 별칭.
_strict_profile = strict_profile
_production_mode = production_mode


def _https_ok() -> bool:
    """HTTPS 로 노출되는가 — 판정은 ``mori_soc._env.https_ok`` 하나(쿠키 Secure 와 공용, B2)."""
    from mori_soc._env import https_ok
    return https_ok()


def _enforce_secure_boot(auth_enabled: bool, insecure_defaults: list[str] | None = None) -> None:
    """fail-closed: 운영 모드(MORI_DEMO_MODE=false)에서 안전하지 않은 구성이면 부팅을 거부한다.

    '증적 제품'이 demo admin/1234·AUTH off·placeholder 시크릿으로 운영에 뜨면 정체성과 정면충돌
    한다(리뷰 #26). 운영 모드에서는:
      - 세션 인증 꺼짐 → 거부
      - 약한 admin 비밀번호·placeholder 시크릿(change_this_ 등) → 거부
    데모는 관대(경고만). 의도적 예외는 MORI_ALLOW_INSECURE_AUTH=true 로만 허용(강한 비권장).
    """
    if not _production_mode():
        return
    override = os.getenv("MORI_ALLOW_INSECURE_AUTH", "").strip().lower() in ("1", "true", "yes", "on")
    problems: list[str] = []
    if not auth_enabled:
        problems.append("세션 인증 비활성화(MORI_AUTH_ENABLED)")
    for name in insecure_defaults or []:
        problems.append(f"안전하지 않은 기본값/시크릿({name})")
    # 운영 모드는 HTTPS 가 있어야 뜬다 — 로그인 비밀번호 · 세션 쿠키 · 증적이 평문으로 나가지 않게(QA 2026-12-19).
    # 예외는 이 컴퓨터 안에서만 여는 경우(MORI_BIND_ADDR=127.0.0.1, compose 기본값): 처음 설치해 둘러보는 단계다.
    # 엄격 프로파일(MORI_PROFILE=production)은 그 예외도 없다. 리버스 프록시 종단은 MORI_BEHIND_TLS_PROXY=true 로 인정.
    from mori_soc._env import local_only
    if not _https_ok() and (_strict_profile() or not local_only()):
        problems.append("HTTPS 미구성(MORI_PUBLIC_URL=https://… 또는 MORI_BEHIND_TLS_PROXY=true. "
                        "이 컴퓨터에서만 쓸 때는 MORI_BIND_ADDR=127.0.0.1)")
    if not problems:
        return
    if override:
        logger.warning("[security] 운영 모드 안전성 문제(%s)가 MORI_ALLOW_INSECURE_AUTH 로 강제 허용됨 — 위험",
                       ", ".join(problems))
        return
    raise RuntimeError(
        "[security] 운영 모드(MORI_DEMO_MODE=false)에서 안전하지 않은 구성으로 부팅을 중단합니다: "
        + "; ".join(problems)
        + ". MORI_AUTH_ENABLED=true·강한 MORI_ADMIN_PASSWORD·실제 시크릿·HTTPS 를 설정하세요. "
        "둘러보기용 데모는 ./scripts/mori-start-demo.sh(MORI_DEMO_MODE=true), "
        "의도적 예외라면 MORI_ALLOW_INSECURE_AUTH=true 를 설정하세요."
    )


def _compute_security_posture(auth_enabled: bool, insecure_defaults: list[str]) -> str:
    """/health 노출용 — 인증 꺼짐·약한 기본값·(운영 모드의)HTTPS 미구성이면 'insecure'.

    HTTPS 는 부팅을 (엄격 프로파일 외엔) 막지 않지만, 운영 모드에서 평문 노출이면
    태세 배지를 insecure 로 낮춰 온보딩 카드가 개선을 유도하게 한다(하드거부 아닌 신호).
    """
    if not auth_enabled or insecure_defaults:
        return "insecure"
    if _production_mode() and not _https_ok():
        return "insecure"   # 루프백 전용(local_only)은 부팅은 되지만 태세는 여전히 insecure — 외부에 열기 전에 HTTPS 를 붙이라는 신호
    return "hardened"


def _audit_entry_hash(prev_hash: str, entry: dict[str, Any]) -> str:
    """감사 항목 hash = sha256(prev_hash | canonical(seq,ts,username,action,detail))."""
    import hashlib
    import json
    payload = json.dumps(
        {k: entry.get(k) for k in ("seq", "ts", "username", "action", "detail")},
        sort_keys=True, ensure_ascii=False,
    )
    return hashlib.sha256(f"{prev_hash}|{payload}".encode()).hexdigest()


def verify_audit_chain(entries: list[dict[str, Any]], full: bool = False) -> dict[str, Any]:
    """보존된 감사 체인의 무결성 검증. 각 항목 해시 재계산 + 연속 항목 링크·seq 연속성 확인.

    반환: {ok, count, root_hash, broken_at(첫 불일치 seq 또는 None)}.
    ``full`` (전체 체인을 불러온 경우)이면 첫 항목이 seq 1·GENESIS 여야 한다 — 가장 오래된 행 삭제 감지.
    창(최근 N건)만 볼 때는 첫 항목의 genesis 링크를 검증하지 않는다.
    shortcut: 최신 행(꼬리) 삭제는 체인만으로 감지 불가 — 외부 앵커(번들에 서명된 head)가 업그레이드 경로.
    """
    broken_at = None
    prev_link: str | None = None
    prev_seq: int | None = None
    head_cut = full and entries and (entries[0].get("prev_hash") != "GENESIS" or entries[0].get("seq") != 1)
    if head_cut:
        broken_at = entries[0].get("seq")   # 맨 앞(가장 오래된) 항목이 잘려 나감
    for e in [] if head_cut else entries:
        recomputed = _audit_entry_hash(str(e.get("prev_hash", "")), e)
        if recomputed != e.get("hash"):
            broken_at = e.get("seq")
            break
        if prev_link is not None and (e.get("prev_hash") != prev_link or e.get("seq") != prev_seq + 1):
            broken_at = e.get("seq")   # 앞 항목과의 링크·순번 끊김(항목 삭제·재배열)
            break
        prev_link, prev_seq = e.get("hash"), int(e.get("seq") or 0)
    root = entries[-1].get("hash") if entries else "GENESIS"
    return {"ok": broken_at is None, "count": len(entries),
            "root_hash": root, "broken_at": broken_at}


def _load_file_secrets() -> None:
    """Docker secrets 규칙(#15): 환경변수 ``<NAME>_FILE`` 이 가리키는 파일 내용을
    ``<NAME>`` 으로 로드한다(``<NAME>`` 이 이미 설정돼 있으면 건너뜀). compose 에
    평문 시크릿을 넣지 않고 파일 마운트로 주입할 수 있게 한다."""
    for key in list(os.environ.keys()):
        if not key.endswith("_FILE"):
            continue
        base = key[:-5]
        if not base or os.environ.get(base):
            continue
        path = os.environ.get(key, "").strip()
        if not path:
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                os.environ[base] = fh.read().strip()
        except OSError as exc:
            logger.warning("[secrets] %s 파일을 읽지 못함: %s", key, exc)


# 로그에 값이 새면 마스킹할 시크릿 env 이름들(#15 — 로그 민감정보 방어).
_SECRET_ENV_NAMES = (
    "MORI_ADMIN_PASSWORD", "MORI_INGEST_TOKEN", "MORI_DATABASE_URL", "ANTHROPIC_API_KEY",
    "MORI_LDAP_PASSWORD", "MORI_ZABBIX_API_TOKEN", "MORI_ZABBIX_PASSWORD", "MORI_DB_PASSWORD",
    "MORI_FLEET_API_TOKEN",
)
_redaction_installed = False


class _SecretRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        try:
            msg = record.getMessage()
        except Exception:
            return True
        secrets = [os.environ.get(n, "") for n in _SECRET_ENV_NAMES]
        hit = [s for s in secrets if s and len(s) >= 4 and s in msg]
        if hit:
            for s in hit:
                msg = msg.replace(s, "***REDACTED***")
            record.msg, record.args = msg, ()
        return True


def _install_secret_redaction() -> None:
    """루트 로거·핸들러에 시크릿 마스킹 필터를 설치(멱등)."""
    global _redaction_installed
    if _redaction_installed:
        return
    root = logging.getLogger()
    filt = _SecretRedactionFilter()
    root.addFilter(filt)
    for h in root.handlers:
        h.addFilter(filt)
    _redaction_installed = True


# ── Swagger/OpenAPI 기능별 분류(#redesign-toss) ────────────────────────────
# 엔드포인트엔 이미 tags= 가 붙어 있어, 여기서 "표시 순서 + 그룹 설명"을 준다.
# 순서: 핵심 흐름(통제·증적) 먼저 → 버티컬 → 증적 소스 → 운영/관리.
MORI_API_DESCRIPTION = (
    "MORI SOC — 기존 도구(Zabbix·Fleet·Wazuh·Trivy·Loki) 위에 read-only 로 얹히는 "
    "ISMS-P / ISO 27001 **증적 층**. 소스→수집→사람의 판단→통제→증적 승인→감사 패키지.\n\n"
    "아래 엔드포인트는 **기능별로 그룹**돼 있습니다 — 핵심(통제·증적) → 버티컬(개인정보·계정·취약점) "
    "→ 증적 소스(ingest) → 운영/관리."
)
MORI_OPENAPI_TAGS = [
    {"name": "Health", "description": "헬스체크·상태 — 라이브니스/레디니스 프로브."},
    {"name": "Auth", "description": "인증·세션 — 로그인/로그아웃, 가입 승인 요청."},
    {"name": "Compliance", "description": "통제 점검·심사 준비 — PDCA, SoA(적용선언서), 증적 신선도·감사 표본·전체 증적 ZIP."},
    {"name": "Governance", "description": "통제 운영 플랫폼 — Framework·Version(불변)·AssuranceCycle·EvidenceContract, as-of 재현."},
    {"name": "Privacy", "description": "개인정보 3.x — 처리흐름도(SVG), 외부 수신자 구분, 개인정보 증적 패키지(PDF/CSV/ZIP)."},
    {"name": "Vulnerabilities", "description": "취약점 조치 — CVE 조치·예외·기한(예외 자동연장 금지)."},
    {"name": "Assets", "description": "자산·담당자 — 인벤토리, 중요도, 인증범위 커버리지."},
    {"name": "Accounts", "description": "계정 거버넌스 — 로컬 계정×LDAP×승인대장, 퇴사자·미승인 sudo·휴면 검출."},
    {"name": "Incidents", "description": "인시던트 — 확정 경보의 인시던트 승격·타임라인."},
    {"name": "Alerts", "description": "알림 분류(Triage) — 확정/예외/담당자, 옵트인 Zabbix write-back."},
    {"name": "Sources", "description": "증적 소스 수집(ingest) — Trivy·Wazuh·code-review·privacy-flow·evidence, OIDC 검증."},
    {"name": "Zabbix", "description": "증적 소스: Zabbix — 모니터링 호스트/트리거(read-only)."},
    {"name": "Trivy", "description": "증적 소스: Trivy — 컨테이너/이미지 취약점 스캔 결과."},
    {"name": "Fleet", "description": "증적 소스: Fleet/osquery — 엔드포인트 인벤토리."},
    {"name": "Admin", "description": "관리자 — 콘솔 운영, 사용자·시스템 관리."},
    {"name": "Settings", "description": "설정 — 소스 연결·가드레일·정기 증적 스냅샷."},
    {"name": "Onboarding", "description": "실사용 온보딩 — 첫 실행 체크리스트·커넥터 상태/연결 테스트·스캔 설정·데모→실전 전환·통제 추천."},
]

# 토스 테마 Swagger UI(#redesign-toss) — 기본 /docs 에 주입할 CSS. 6색만 사용(모리다움).
# CDN swagger CSS 뒤에 </head> 앞으로 주입 → 레이아웃 유지하며 색·타이포만 토스화.
_TOSS_SWAGGER_CSS = """<style>
  body{background:#F6F8FA}
  .swagger-ui .topbar{display:none}
  .swagger-ui,.swagger-ui .info .title,.swagger-ui .opblock-tag,.swagger-ui .opblock .opblock-summary-description{
    font-family:-apple-system,BlinkMacSystemFont,"Pretendard","Apple SD Gothic Neo","Malgun Gothic","Segoe UI",sans-serif}
  .swagger-ui .info .title{color:#1F2328;font-weight:800;letter-spacing:-.02em}
  .swagger-ui .info .description,.swagger-ui .opblock-description-wrapper p{color:#59636E}
  .swagger-ui .opblock-tag{color:#1F2328;font-weight:800;border-bottom:1px solid #D8DEE4}
  .swagger-ui .opblock-tag small{color:#69717C;font-weight:600}
  .swagger-ui .opblock{border-radius:14px;box-shadow:0 1px 3px rgba(15,23,42,.05);margin:0 0 12px}
  .swagger-ui .opblock.opblock-get{border-color:#0969DA;background:rgba(9,105,218,.04)}
  .swagger-ui .opblock.opblock-get .opblock-summary-method{background:#0969DA}
  .swagger-ui .opblock.opblock-post{border-color:#1A7F37;background:rgba(26,127,55,.05)}
  .swagger-ui .opblock.opblock-post .opblock-summary-method{background:#1A7F37}
  .swagger-ui .opblock.opblock-delete{border-color:#D1242F;background:rgba(209,36,47,.04)}
  .swagger-ui .opblock.opblock-delete .opblock-summary-method{background:#D1242F}
  .swagger-ui .opblock.opblock-patch .opblock-summary-method{background:#9A6700}
  .swagger-ui .btn.execute{background:#0969DA;border-color:#0969DA}
  .swagger-ui .btn.authorize{color:#0969DA;border-color:#0969DA}
  .swagger-ui .btn.authorize svg{fill:#0969DA}
  .swagger-ui .scheme-container{background:#ffffff;box-shadow:none;border-bottom:1px solid #D8DEE4}
  .swagger-ui select,.swagger-ui input[type=text]{border-radius:8px;border-color:#D8DEE4}
  .swagger-ui .filter .operation-filter-input{border-radius:10px;border-color:#D8DEE4}
</style>"""


def create_app(
    service: QueryService | None = None,
    service_factory=None,
    state_repo: StateRepository | None = None,
) -> Any:
    if FastAPI is None or HTTPException is None:
        raise RuntimeError(
            "FastAPI is not installed. Install fastapi and uvicorn to run MVC 1 HTTP server."
        )

    # Operational-state persistence backend (M2-1.0d). Defaults to in-memory,
    # which loads empty and write-throughs to nothing observable — identical to
    # the pre-persistence behaviour relied on by the unit tests / lossless gate.
    if state_repo is None:
        state_repo = InMemoryStateRepository()

    from mori_soc.version import __version__ as _app_version  # 단일 버전 출처
    app = FastAPI(
        title="MORI SOC — Audit-Ready Security Operations API",
        version=_app_version,
        description=MORI_API_DESCRIPTION,
        openapi_tags=MORI_OPENAPI_TAGS,
        # 기본 /docs 비활성 → 아래에서 토스 테마 주입본을 직접 서빙(#redesign-toss).
        docs_url=None,
        # Swagger UI 사용성: 태그 그룹만 펼치고(엔드포인트는 접힘), 상단 검색·필터 노출.
        # tagsSorter 미지정 → openapi_tags 에 정의한 논리적 그룹 순서를 그대로 유지.
        swagger_ui_parameters={
            "docExpansion": "none",
            "filter": True,
            "displayRequestDuration": True,
        },
    )

    # 토스 테마 Swagger UI — 기본 CSS 뒤에 6색 오버라이드 주입. openapi.json/redoc 는 그대로.
    from fastapi.openapi.docs import get_swagger_ui_html as _swagger_html
    from starlette.responses import HTMLResponse as _HTMLResp

    @app.get("/docs", include_in_schema=False)
    def _mori_swagger_ui() -> Any:  # noqa: ANN401
        resp = _swagger_html(
            openapi_url=app.openapi_url or "/openapi.json",
            title=f"{app.title} — API",
            swagger_ui_parameters=app.swagger_ui_parameters,
        )
        html = resp.body.decode("utf-8").replace("</head>", _TOSS_SWAGGER_CSS + "</head>")
        return _HTMLResp(html)

    # 정적 자산(#34 UI 분리): CSS 등 보간 없는 자산을 별도 파일로 서빙(/static, 무인증).
    try:
        from pathlib import Path as _Path

        from fastapi.staticfiles import StaticFiles

        class _VersionedStaticFiles(StaticFiles):
            """?v=<내용 해시> 가 붙은 요청(with_asset_versions 가 만든 주소)은 1년 immutable 캐시.

            내용이 바뀌면 해시(주소)가 바뀌므로 오래 캐시해도 옛 파일을 쓰지 않는다. ?v= 없는 요청은 지금처럼.
            ?v= 가 지금 이 인스턴스의 파일 해시와 다르면(롤링 배포 중 옛/새 인스턴스 섞임 · 파일이 없을 때 만든 v=0 등)
            immutable 을 붙이지 않는다 — 그 주소에 다른 내용이 1년 동안 묶이지 않게 no-cache 로.
            """

            async def get_response(self, path: str, scope: Any) -> Any:  # noqa: ANN401
                resp = await super().get_response(path, scope)
                if resp.status_code in (200, 304):
                    versions = _parse_qs(scope.get("query_string", b"").decode("latin-1")).get("v")
                    if versions:
                        from mori_soc.api.templates._common import _asset_hash

                        if versions[0] == _asset_hash(path.replace("\\", "/")):
                            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                        else:
                            resp.headers["Cache-Control"] = "no-cache"
                return resp

        _static_dir = _Path(__file__).resolve().parent / "static"
        if _static_dir.is_dir():
            app.mount("/static", _VersionedStaticFiles(directory=str(_static_dir)), name="static")
    except Exception as exc:  # pragma: no cover - static 마운트 실패해도 앱 기동은 계속
        logger.warning("[static] mount skipped: %s", exc)

    # 응답 압축: /ui ≈ 240KB · i18n 사전 등 큰 HTML/JS/CSS/JSON 을 gzip 으로. 1KB 미만은 그대로.
    # Starlette 기본 제외 목록이 text/event-stream · zip · 이미지 등을 건너뛴다(스트리밍 CSV 는 청크 단위로 압축).
    from starlette.middleware.gzip import GZipMiddleware as _GZipMiddleware

    app.add_middleware(_GZipMiddleware, minimum_size=1024)

    # 에러 택소노미(#39): 모든 에러 응답에 code·retryable 을 실어 UI 재시도 판단을 돕는다.
    # 오류 쪽(HTML): 브라우저로 주소를 직접 연 요청(GET/HEAD + Accept: text/html)에만 꾸민 화면을 준다.
    # fetch/XHR · API 클라이언트는 아래 JSON 본문 그대로 (프런트 · 테스트가 의존).
    from fastapi.exception_handlers import (
        request_validation_exception_handler as _default_validation_handler,
    )
    from fastapi.exceptions import RequestValidationError as _RequestValidationError
    from starlette.exceptions import HTTPException as _StarletteHTTPException
    from starlette.responses import JSONResponse as _JSONResponse
    from starlette.responses import PlainTextResponse as _PlainTextResponse

    from mori_soc.api.errors import error_body, wants_html
    from mori_soc.api.templates._theme import theme_from_request as _theme_from_request
    from mori_soc.api.templates.error_pages import render_error_html

    def _error_page(request, status_code, detail=None, headers=None):  # noqa: ANN001, ANN202
        # 쿼리까지 넘긴다 — 401 의 [로그인] next 가 미들웨어 302 와 같게 원래 주소(쿼리 포함)로 돌아오도록
        query = request.url.query
        page = render_error_html(
            status_code, theme=_theme_from_request(request), detail=detail,
            path=request.url.path + (f"?{query}" if query else ""),
        )
        out = dict(headers or {})
        out.setdefault("Cache-Control", "no-store")
        return _HTMLResp(page, status_code=status_code, headers=out)

    @app.exception_handler(_StarletteHTTPException)
    def _http_exc_handler(request, exc):  # noqa: ANN001
        headers = getattr(exc, "headers", None)
        if exc.status_code >= 400 and wants_html(request):
            return _error_page(request, exc.status_code, exc.detail, headers)
        body = error_body(exc.status_code, exc.detail)
        return _JSONResponse(status_code=exc.status_code, content=body, headers=headers)

    @app.exception_handler(_RequestValidationError)
    async def _validation_exc_handler(request, exc):  # noqa: ANN001
        # 주소창에 잘못된 쿼리값을 넣은 경우 등 — 화면 이동이면 오류 쪽, 아니면 FastAPI 기본 422 JSON.
        if wants_html(request):
            return _error_page(request, 422)
        return await _default_validation_handler(request, exc)

    @app.exception_handler(Exception)
    def _unhandled_exc_handler(request, exc):  # noqa: ANN001, ARG001
        # 처리 안 된 예외(500): 예외 내용은 화면에 내보내지 않는다 (로그는 Starlette 가 그대로 남김).
        # 화면 이동이 아니면 지금까지와 같은 평문 "Internal Server Error".
        if wants_html(request):
            return _error_page(request, 500)
        return _PlainTextResponse("Internal Server Error", status_code=500)

    _load_file_secrets()          # Docker secrets(_FILE) → env (경고 검사 전에 로드)
    _install_secret_redaction()   # 로그 시크릿 마스킹 설치(멱등)
    insecure_defaults = _warn_insecure_defaults()

    # ── 통제 카탈로그(Phase 2) → DB 싱크 (기동 시 최선노력; 실패해도 앱 기동 계속) ──
    _catalog_dsn = os.getenv("MORI_DATABASE_URL", "").strip()
    if _catalog_dsn:
        try:
            from mori_soc.services.control_catalog import sync_catalog_to_db
            _synced = sync_catalog_to_db(_catalog_dsn)
            logger.info("[controls] catalog synced to DB: %s", _synced)
        except Exception as exc:  # pragma: no cover - best effort
            logger.warning("[controls] catalog DB sync skipped: %s", exc)
    admin_dashboard_preferences = _default_dashboard_preferences()
    # Per-user dashboard preferences: username -> preferences dict
    user_dashboard_prefs: dict[str, dict[str, Any]] = {}

    # ── Auth configuration (env-driven; see auth.py) ──────────────────────────
    _auth_config = read_auth_config()
    _auth_enabled = _auth_config.auth_enabled
    _enforce_secure_boot(_auth_enabled, insecure_defaults)  # 운영 모드 안전성 게이트(fail-closed)
    _security_posture = _compute_security_posture(_auth_enabled, insecure_defaults)

    # Predefined local accounts: username -> {password, role}
    local_users: dict[str, dict[str, str]] = default_local_users(
        _auth_config.admin_user, _auth_config.admin_password, include_demo=not _production_mode()
    )

    # Sessions: token -> {username, role, created_at}
    # M10 Phase A: MORI_SESSION_BACKEND=postgres 면 영속 래퍼(재기동/다중 인스턴스 대비),
    # 기본(memory)은 평범한 dict 로 현행 동작 유지. login/logout/미들웨어는 무변경.
    from mori_soc.api.session_store import build_session_store
    sessions: dict[str, dict[str, Any]] = build_session_store(state_repo)
    # Signup requests: [{id, name, email, department, reason, status, created_at}]
    signup_requests: list[dict[str, Any]] = []
    # User action audit log: [{seq, ts, username, action, detail, prev_hash, hash}]
    action_audit_log: list[dict[str, Any]] = []
    # 영속 실패한 감사 항목(아직 체인에 못 들어감) — 다음 성공 때 새 head/seq 로 재기록. verify 가 건수를 보고.
    _audit_pending: list[dict[str, Any]] = []
    app.state.audit_pending = _audit_pending

    _audit_lock = threading.Lock()

    def _log_action(username: str, action: str, detail: str = "") -> None:
        """사용자 행동을 감사로그에 기록 (인메모리 최근 2000건 + DB 영속, #20).

        변조 감지: 각 항목은 이전 항목 해시에 연결된 hash chain 을 갖는다. 재시작 후에도
        DB 에서 이어지며, /admin/audit-log/verify 로 검증한다. DB 는 append-only.
        """
        def _builder(item: dict[str, Any]) -> Any:
            def _build(head: dict[str, Any] | None) -> dict[str, Any]:
                # head = 영속 저장소의 최신 항목(다른 프로세스가 쓴 것 포함). 없으면 인메모리 → GENESIS.
                if head:
                    prev, seq = head["hash"], int(head["seq"]) + 1
                elif action_audit_log:
                    prev, seq = action_audit_log[-1]["hash"], action_audit_log[-1]["seq"] + 1
                else:
                    prev, seq = "GENESIS", 1
                entry = {"seq": seq, **item, "prev_hash": prev}
                entry["hash"] = _audit_entry_hash(prev, entry)
                return entry
            return _build

        # 길이 상한·제어문자 제거는 여기 한 곳에서(호출부가 무엇을 넘기든 원장에는 정리된 값만 들어간다).
        item = {"ts": _isoformat(datetime.now(tz=timezone.utc)),
                "username": audit_text(username, AUDIT_USERNAME_MAX) or "anonymous",
                "action": audit_text(action, AUDIT_ACTION_MAX),
                "detail": audit_text(detail, AUDIT_DETAIL_MAX)}
        # head 읽기~append 직렬화 — 스레드는 _audit_lock, 프로세스 간은 저장소(advisory lock)가 맡는다.
        # 영속 실패 시 인메모리 체인을 전진시키지 않는다(DB 와 갈라진 seq 방지) — 보류했다가 다음에 재기록.
        # shortcut: 보류 목록은 프로세스 메모리뿐 — 복구 전에 프로세스가 죽으면 그 항목은 사라진다(로컬 spool 이 업그레이드 경로).
        with _audit_lock:
            todo = [*_audit_pending, item]
            _audit_pending.clear()
            for i, it in enumerate(todo):
                entry = None
                for _attempt in range(2):   # 1회 재시도
                    try:
                        entry = state_repo.chained_append("audit", _builder(it))
                        break
                    except Exception:  # noqa: BLE001 - 아래에서 보류로 처리
                        logger.warning("[audit] persist failed (attempt %d) for %s", _attempt + 1, it["action"])
                if entry is None:
                    _audit_pending.extend(todo[i:])
                    logger.error("[audit] %d event(s) pending persist — chain not advanced", len(_audit_pending))
                    return
                action_audit_log.append(entry)
            if len(action_audit_log) > 2000:
                del action_audit_log[:-2000]

    app.state.log_action = _log_action   # 미들웨어(내려받기 기록)·테스트가 같은 원장 기록 함수를 쓴다
    # 원장의 현재 끝 — 증적 번들 매니페스트에 싣는다(http_helpers.audit_chain_meta)
    app.state.audit_head = lambda: (action_audit_log[-1] if action_audit_log else None)

    # Role permissions: role -> list of allowed tab ids (defaults from auth.py)
    _DEFAULT_ROLE_PERMISSIONS = DEFAULT_ROLE_PERMISSIONS
    role_permissions: dict[str, list[str]] = {k: list(v) for k, v in _DEFAULT_ROLE_PERMISSIONS.items()}

    # Per-user tab overrides: username -> list of allowed tab ids (overrides role default)
    user_tab_permissions: dict[str, list[str]] = {}

    def _verify_credentials(username: str, password: str) -> bool:
        """LDAP(설정 시) → 로컬 계정 순으로 인증."""
        return verify_credentials(username, password, _auth_config, local_users)

    if _auth_enabled:
        app.add_middleware(build_session_auth_middleware(sessions))
    # rate limit(#12): 세션 auth 뒤에 등록 → 가장 바깥에서 먼저 평가(플러드를 인증 전에 차단).
    from mori_soc.api.ratelimit import build_rate_limit_middleware
    app.add_middleware(build_rate_limit_middleware())
    # 관측성 메트릭(#40): 가장 바깥에 등록해 모든 요청의 status·latency 를 집계.
    from mori_soc.api.metrics import Metrics, build_metrics_middleware
    _metrics = Metrics()
    app.add_middleware(build_metrics_middleware(_metrics))
    # 보안 헤더(CSP · X-Frame-Options · nosniff · Referrer-Policy · HSTS) — 가장 바깥이라 401/302/오류 응답에도 붙는다.
    from mori_soc.api.security_headers import SecurityHeadersMiddleware
    app.add_middleware(SecurityHeadersMiddleware)

    # Triage: alert_id -> {status, analyst, note, updated_at}
    triage_store: dict[str, dict[str, Any]] = {}
    # Slack webhooks: [{id, name, url, created_at}]
    webhooks: list[dict[str, Any]] = []
    # Incidents: incident_id -> {incident_id, title, status, alert_ids, notes, created_at, updated_at}
    incidents: dict[str, dict[str, Any]] = {}
    # Asset owners: hostname -> {owner, email, team, updated_at}
    asset_owners: dict[str, dict[str, Any]] = {}
    # Asset audit log: [{log_id, hostname, field, old_value, new_value, changed_by, changed_at}]
    asset_audit_log: list[dict[str, Any]] = []
    # Action plans: host_id -> {text, target_date, updated_by, updated_at}
    action_plans: dict[str, dict[str, Any]] = {}
    # Per-vulnerability actions: vuln_id -> {plan_text, plan_target_date, plan_updated_by,
    #                                        exception_until, exception_reason, exception_updated_by, updated_at}
    vuln_actions: dict[str, dict[str, Any]] = {}
    # Risk register (R-2): vuln_id -> {impact, likelihood, score, level, treatment,
    #   accept_reason, accept_approver, residual_level, review_due, assessed_by,
    #   assessed_at, updated_at}
    risk_register: dict[str, dict[str, Any]] = {}
    # User profiles: username -> {display_name, department, assigned_servers: [hostname...], updated_at}
    user_profiles: dict[str, dict[str, Any]] = {}
    # Org settings: key -> value string (e.g. risk_doa = "4")
    settings: dict[str, str] = {}
    # Control status (M2-7): control_id -> {status, owner, exception_reason, improvement_plan, due_date, ...}
    control_status: dict[str, dict[str, Any]] = {}
    # Host account inventory (osquery push): host_key -> [account, ...]
    host_accounts: dict[str, list[dict[str, Any]]] = {}
    # Account approvals (allow-list): id -> {scope, host_key, username, kind, reason, approver, expires}
    account_approvals: dict[str, dict[str, Any]] = {}
    # Catalog edits (admin/NLP overlay): control_id -> record; manual evidence: id -> record (M2-8)
    catalog_edits: dict[str, dict[str, Any]] = {}
    control_evidence: dict[str, dict[str, Any]] = {}
    personal_data_flow: dict[str, dict[str, Any]] = {}

    # ── Ensure schema before any load_* (self-healing on pre-existing volumes) ─
    # docker-entrypoint-initdb.d only runs on a *fresh* Postgres volume, so a DB
    # created before a table was added never gets it and the load_* below crash.
    # apply_schema() re-runs the idempotent DDL each boot (no-op for in-memory).
    state_repo.apply_schema()

    # ── Warm caches from the persistence backend (M2-1.0d) ────────────────────
    # Cache-aside: load persisted operational state once at boot so the dicts
    # above act as a read cache. The default in-memory backend returns empty,
    # leaving behaviour identical to the pre-persistence path; a Postgres backend
    # repopulates prior state before the demo seed (which only fills gaps).
    triage_store.update(state_repo.load_triage())
    incidents.update(state_repo.load_incidents())
    asset_owners.update(state_repo.load_asset_owners())
    asset_audit_log.extend(state_repo.load_asset_audit_log()[-2000:])
    # 행동 감사로그 최근 2000건(seq 오름차순 = 목록 순서) — 재시작 후에도 감사 화면이 비지 않게.
    action_audit_log[:] = state_repo.load_audit_events(limit=2000) or action_audit_log
    vuln_actions.update(state_repo.load_vuln_actions())
    risk_register.update(state_repo.load_risk_register())
    user_profiles.update(state_repo.load_user_profiles())
    settings.update(state_repo.load_settings())
    control_status.update(state_repo.load_control_status())
    host_accounts.update(state_repo.load_host_accounts())
    account_approvals.update(state_repo.load_account_approvals())
    catalog_edits.update(state_repo.load_catalog_edits())
    control_evidence.update(state_repo.load_control_evidence())
    # content_hash·version 등 컬럼 밖 필드는 저장소가 그대로 돌려준다(Postgres 는 extra JSONB — 036). 저장된 해시를
    # 부팅 때 덮어쓰지 않는다 — 덮어쓰면 "저장된 해시 = 내용에서 다시 계산한 해시"(증적 신선도 응답의 integrity)를
    # 검증할 수 없다. 해시가 없는 옛 행(036 이전)만 지금 내용으로 찍는다.
    from mori_soc.services.evidence import stamp_evidence as _stamp_evidence
    for _ev in control_evidence.values():
        if not _ev.get("content_hash"):
            _stamp_evidence(_ev)
    personal_data_flow.update(state_repo.load_personal_data_flow())
    # 대시보드 기본값·개인 설정 복원(B12 — 예전엔 메모리만이라 재시작 시 초기화)
    from mori_soc.api.routes.dashboard_prefs import ADMIN_PREFS_KEY, USER_PREFS_PREFIX
    for _skey, _sval in settings.items():
        if not (_skey.startswith(USER_PREFS_PREFIX) and _sval):
            continue
        try:
            _prefs = _merge_dashboard_preferences(_default_dashboard_preferences(), json.loads(_sval))
        except (ValueError, TypeError):
            logger.warning("[prefs] %s 값을 읽지 못함 — 기본값 사용", _skey)
            continue
        if _skey == ADMIN_PREFS_KEY:
            admin_dashboard_preferences = _prefs
        else:
            user_dashboard_prefs[_skey[len(USER_PREFS_PREFIX):]] = _prefs
    # LDAP 가입 승인으로 만든 계정의 역할을 복원(비밀번호는 LDAP이 검증하므로 role만).
    for _skey, _sval in settings.items():
        if _skey.startswith("ldaprole:") and _sval:  # 빈 값(삭제됨)은 건너뜀
            _luser = _skey[len("ldaprole:"):]
            local_users[_luser] = {"password": "", "role": _sval}
    # 역할별·사용자별 탭 권한 복원(routes/rbac.py 가 JSON 으로 저장). admin 은 항상 전체 — 덮지 않는다.
    try:
        for _role, _tabs in (json.loads(settings.get("role_permissions") or "{}") or {}).items():
            if _role != "admin" and _role in role_permissions and isinstance(_tabs, list) and _tabs:
                role_permissions[_role] = [str(t) for t in _tabs]
    except (ValueError, AttributeError):
        logger.warning("[rbac] role_permissions 설정이 JSON 객체가 아님 — 기본값 사용")
    for _skey, _sval in settings.items():
        if _skey.startswith("usertabs:") and _sval:
            try:
                _tabs = json.loads(_sval)
            except ValueError:
                continue
            if isinstance(_tabs, list) and _tabs:
                user_tab_permissions[_skey[len("usertabs:"):]] = [str(t) for t in _tabs]
    # 가입 승인으로 만든 로컬 계정 복원({password: scrypt 해시, role}). 내장 계정(admin · 데모)은 덮지 않는다.
    for _skey, _sval in settings.items():
        if _skey.startswith("localacct:") and _sval:
            _luser = _skey[len("localacct:"):]
            try:
                _acct = json.loads(_sval)
            except ValueError:
                logger.warning("[auth] localacct:%s 값이 JSON 이 아님 — 건너뜀", _luser)
                continue
            if _luser not in local_users and isinstance(_acct, dict) and str(_acct.get("password", "")).startswith("scrypt$"):
                local_users[_luser] = {"password": _acct["password"], "role": str(_acct.get("role") or "user")}

    # ── Demo seed (in-memory) ────────────────────────────────────────────────
    # triage_store / asset_owners / user_profiles 는 런타임 인메모리 저장소라 SQL 시드로
    # 채울 수 없다. MORI_DEMO_SEED 활성화 시에만 초기값을 주입해 데모 임팩트를 확보한다.
    # (hostname/alert_id 는 scripts/mori-seed-sample-data.sh 의 값과 일치)
    if os.environ.get("MORI_DEMO_SEED", "").strip().lower() in ("1", "true", "yes", "on"):
        _seed_now = _isoformat(datetime.now(tz=timezone.utc))
        _demo_triage = {
            "al-01": {"status": "reviewing", "analyst": "보안담당자", "note": "SSH 브루트포스 출처 IP 차단 진행 중"},
            "al-02": {"status": "resolved", "analyst": "보안담당자", "note": "루트킷 격리·재이미지 완료"},
            "al-03": {"status": "pending", "analyst": "", "note": ""},
            "al-07": {"status": "reviewing", "analyst": "운영자1", "note": "비정상 아웃바운드 트래픽 조사 중"},
        }
        for _aid, _t in _demo_triage.items():
            triage_store.setdefault(_aid, {
                "status": _t["status"],
                "analyst": _t["analyst"],
                "note": _t["note"],
                "changed_by": _t["analyst"] or "system",
                "updated_at": _seed_now,
                "history": [{"to_status": _t["status"], "analyst": _t["analyst"] or "system", "changed_at": _seed_now}],
            })
        _demo_owners = [
            {"hostname": "web-server-01", "owner": "보안담당자", "team": "보안팀", "category": "웹 서버", "importance": "상"},
            {"hostname": "web-server-02", "owner": "보안담당자", "team": "보안팀", "category": "웹 서버", "importance": "중"},
            {"hostname": "db-primary", "owner": "DBA", "team": "DBA팀", "category": "DB 서버", "importance": "상"},
            {"hostname": "app-server-01", "owner": "운영자1", "team": "인프라팀", "category": "앱 서버", "importance": "중"},
        ]
        for _o in _demo_owners:
            asset_owners.setdefault(_o["hostname"], {
                "hostname": _o["hostname"], "owner": _o["owner"], "category": _o["category"],
                "importance": _o["importance"], "exception_until": "", "exception_reason": "",
                "email": "", "team": _o["team"], "updated_at": _seed_now,
            })
        _demo_profiles = {
            "admin": {"display_name": "시스템관리자", "department": "IT팀",
                      "assigned_servers": ["web-server-01", "db-primary", "app-server-01"]},
            "security": {"display_name": "보안담당자", "department": "보안팀",
                         "assigned_servers": ["web-server-01", "web-server-02"]},
        }
        for _u, _p in _demo_profiles.items():
            user_profiles.setdefault(_u, {
                "display_name": _p["display_name"], "department": _p["department"],
                "assigned_servers": list(_p["assigned_servers"]), "updated_at": _seed_now,
            })

    # Guides: guide_id -> {id, title, content, updated_at}
    guides: dict[str, dict[str, Any]] = {
        "zabbix_setup": {
            "id": "zabbix_setup",
            "title": "Zabbix 에이전트 설정 방법",
            "content": """## Zabbix 에이전트 설치 가이드

### 1. 에이전트 다운로드
- Zabbix 공식 사이트(https://www.zabbix.com/download)에서 OS에 맞는 에이전트를 다운로드합니다.

### 2. 설치 (Linux - Ubuntu)
에이전트 버전은 **Zabbix 서버 버전에 맞춥니다**(서버 확인: 웹 콘솔 하단 또는 `zabbix_server -V`). 아래는 7.4 기준이며 Ubuntu 버전은 자동으로 읽습니다.
```bash
ZBX_VER=7.4                                     # Zabbix 서버 버전
UBU=$(. /etc/os-release && echo "$VERSION_ID")  # 22.04 / 24.04
wget "https://repo.zabbix.com/zabbix/${ZBX_VER}/release/ubuntu/pool/main/z/zabbix-release/zabbix-release_latest_${ZBX_VER}+ubuntu${UBU}_all.deb"
dpkg -i "zabbix-release_latest_${ZBX_VER}+ubuntu${UBU}_all.deb"
apt update && apt install -y zabbix-agent2
```

### 3. 설정 파일 편집
```bash
vi /etc/zabbix/zabbix_agent2.conf
```
주요 설정:
- `Server=<ZABBIX_SERVER_IP>` — Zabbix 서버 IP 입력
- `ServerActive=<ZABBIX_SERVER_IP>` — Active 모드 서버 IP
- `Hostname=<서버_호스트명>` — 서버 고유 이름 (대소문자 주의)

### 4. 서비스 시작
```bash
systemctl enable zabbix-agent2
systemctl start zabbix-agent2
```

### 5. Zabbix 웹 콘솔에서 호스트 등록
1. Data collection → Hosts → Create host (Zabbix 6.4 이하는 Configuration → Hosts)
2. Host name: 에이전트의 Hostname 값과 동일하게 입력 (MORI 계정 수집의 `MORI_HOSTNAME` 도 같은 값으로 — 계정↔자산 연결)
3. Groups: 적절한 그룹 선택
4. Agent interface에 서버 IP 입력

### 6. 확인
```bash
systemctl status zabbix-agent2
zabbix_agent2 -t system.uptime
```

> **ISMS 관련**: 서버 자산 등록 및 모니터링은 ISMS-P 2.10 시스템 및 서비스 보안, ISO 27001 A.8.16 모니터링활동에 해당합니다.""",
            "title_en": "How to Configure the Zabbix Agent",
            "content_en": """## Zabbix Agent Installation Guide

### 1. Download the Agent
- Download the agent that matches your OS from the official Zabbix site (https://www.zabbix.com/download).

### 2. Installation (Linux - Ubuntu)
Match the agent to your **Zabbix server version** (check the web console footer or `zabbix_server -V`). The example below is for 7.4; the Ubuntu version is read automatically.
```bash
ZBX_VER=7.4                                     # Zabbix server version
UBU=$(. /etc/os-release && echo "$VERSION_ID")  # 22.04 / 24.04
wget "https://repo.zabbix.com/zabbix/${ZBX_VER}/release/ubuntu/pool/main/z/zabbix-release/zabbix-release_latest_${ZBX_VER}+ubuntu${UBU}_all.deb"
dpkg -i "zabbix-release_latest_${ZBX_VER}+ubuntu${UBU}_all.deb"
apt update && apt install -y zabbix-agent2
```

### 3. Edit the Configuration File
```bash
vi /etc/zabbix/zabbix_agent2.conf
```
Key settings:
- `Server=<ZABBIX_SERVER_IP>` — Enter the Zabbix server IP
- `ServerActive=<ZABBIX_SERVER_IP>` — Active mode server IP
- `Hostname=<서버_호스트명>` — Unique server name (case-sensitive)

### 4. Start the Service
```bash
systemctl enable zabbix-agent2
systemctl start zabbix-agent2
```

### 5. Register the Host in the Zabbix Web Console
1. Data collection → Hosts → Create host (Configuration → Hosts on Zabbix 6.4 and older)
2. Host name: Enter the exact same value as the agent's Hostname (use the same value for `MORI_HOSTNAME` in MORI account collection so accounts link to the asset)
3. Groups: Select an appropriate group
4. Enter the server IP in the Agent interface

### 6. Verification
```bash
systemctl status zabbix-agent2
zabbix_agent2 -t system.uptime
```

> **ISMS note**: Server asset registration and monitoring maps to ISMS-P 2.10 System and Service Security, and ISO 27001 A.8.16 Monitoring Activities.""",
            "updated_at": None,
        },
        "fleet_install": {
            "id": "fleet_install",
            "title": "Fleet(osquery) 에이전트 설치 방법",
            "content": """## Fleet osquery 에이전트 설치 가이드

### 개요
Fleet는 osquery 기반 PC/서버 자산 관리 도구입니다. 설치 후 자동으로 Fleet 서버에 등록되어 자산 현황 대시보드에 표시됩니다.

### 1. Fleet 서버 주소 확인
IT 담당자에게 Fleet 서버 Enrollment 패키지 또는 URL을 요청합니다.

### 2. Windows 설치
1. Fleet 서버 콘솔 → Hosts → Add Hosts → Windows 선택
2. 제공되는 PowerShell 명령어를 관리자 권한으로 실행:
```powershell
# 예시 (실제 명령어는 Fleet 서버에서 생성)
Invoke-WebRequest -Uri "https://<FLEET_SERVER>/enroll" -OutFile "fleet-osquery.msi"
msiexec /i fleet-osquery.msi /quiet
```

### 3. macOS 설치
```bash
# Fleet 서버 콘솔에서 생성된 명령어 실행
sudo installer -pkg fleet-osquery.pkg -target /
```

### 4. Linux 설치 (Ubuntu/Debian)
```bash
sudo dpkg -i fleet-osquery_*.deb
sudo systemctl enable orbit
sudo systemctl start orbit
```

### 5. 설치 확인
- Fleet 콘솔 → Hosts 에서 해당 PC가 등록되었는지 확인
- 대시보드 → PC 자산(Fleet) 탭에서 온라인 상태 확인

### 6. 오프라인 PC 조치
오프라인 표시 시:
- PC가 켜져 있는지 확인
- orbit 서비스 재시작: `sudo systemctl restart orbit`
- 방화벽에서 Fleet 서버로의 아웃바운드 허용 확인

> **ISMS 관련**: PC 자산 관리는 ISMS-P 2.1 정보자산 식별, ISO 27001 A.8.1 사용자단말기 정책에 해당합니다.""",
            "title_en": "How to Install the Fleet (osquery) Agent",
            "content_en": """## Fleet osquery Agent Installation Guide

### Overview
Fleet is an osquery-based PC/server asset management tool. Once installed, it automatically enrolls with the Fleet server and appears on the asset status dashboard.

### 1. Confirm the Fleet Server Address
Ask your IT administrator for the Fleet server enrollment package or URL.

### 2. Windows Installation
1. Fleet server console → Hosts → Add Hosts → select Windows
2. Run the provided PowerShell command with administrator privileges:
```powershell
# Example (the actual command is generated by the Fleet server)
Invoke-WebRequest -Uri "https://<FLEET_SERVER>/enroll" -OutFile "fleet-osquery.msi"
msiexec /i fleet-osquery.msi /quiet
```

### 3. macOS Installation
```bash
# Run the command generated in the Fleet server console
sudo installer -pkg fleet-osquery.pkg -target /
```

### 4. Linux Installation (Ubuntu/Debian)
```bash
sudo dpkg -i fleet-osquery_*.deb
sudo systemctl enable orbit
sudo systemctl start orbit
```

### 5. Verify the Installation
- In the Fleet console → Hosts, confirm that the PC has been enrolled
- On the Dashboard → PC Assets (Fleet) tab, confirm the online status

### 6. Handling Offline PCs
If a PC shows as offline:
- Confirm the PC is powered on
- Restart the orbit service: `sudo systemctl restart orbit`
- Confirm that outbound traffic to the Fleet server is allowed through the firewall

> **ISMS note**: PC asset management maps to ISMS-P 2.1 Information Asset Identification, and ISO 27001 A.8.1 User Endpoint Devices Policy.""",
            "updated_at": None,
        },
        "isms_criteria": {
            "id": "isms_criteria",
            "title": "ISMS-P 인증 심사 대비 기준",
            "content": """## ISMS-P 인증 심사 대비 체크리스트

### 2.1 정보자산 식별 및 관리
- [ ] 전체 IT 자산 목록 (서버, PC, 네트워크 장비) 보유 여부
- [ ] 자산별 중요도(상/중/하) 분류 여부
- [ ] 자산별 담당자/소유자 지정 여부
- [ ] 자산 목록 최신화 주기 (분기/반기)

**증적 방법**: 대시보드 → 자산 현황 → CSV 내보내기 (분류·중요도·담당자 포함)

---

### 2.5 인증 및 접근통제
- [ ] 서버 접근 계정 목록 관리
- [ ] 퇴사자 계정 즉시 비활성화 절차
- [ ] 특수권한(관리자) 계정 별도 관리

**증적 방법**: Zabbix → 도메인컨트롤러/인증서버 모니터링 데이터

---

### 2.6 네트워크 보안
- [ ] 방화벽 정책 현황 문서화
- [ ] 내/외부 네트워크 분리 여부
- [ ] VPN 사용 현황

**증적 방법**: Zabbix → 네트워크 보안 장비 자산 목록

---

### 2.9 데이터베이스 보안
- [ ] DB 접근 계정 관리
- [ ] DB 접근 로그 보존
- [ ] 중요 데이터 암호화 여부

**증적 방법**: Trivy → DB 서버 취약점 스캔 결과 + 조치계획

---

### 2.10 시스템 및 서비스 보안
- [ ] 서버별 취약점 점검 주기 (분기 1회 이상)
- [ ] 패치 관리 현황
- [ ] 불필요 서비스 비활성화

**증적 방법**: Trivy 스캔 결과 CSV + 조치계획 등록

---

### 2.11 이벤트 처리
- [ ] 보안 이벤트 모니터링 현황
- [ ] 경보 발생 시 대응 절차 문서화
- [ ] 이벤트 로그 보존 기간 (최소 1년)

**증적 방법**: Alert Triage 현황 + 인시던트 목록

---

### 2.12 업무연속성 보안
- [ ] 백업 서버 운영 현황
- [ ] 백업 주기 및 복구 테스트 이력

**증적 방법**: Zabbix → 백업 서버 자산 모니터링 데이터""",
            "title_en": "Preparation Criteria for ISMS-P Certification Audit",
            "content_en": """## ISMS-P Certification Audit Preparation Checklist

### 2.1 Information Asset Identification and Management
- [ ] Maintain a full inventory of IT assets (servers, PCs, network devices)
- [ ] Classify each asset by importance (High/Medium/Low)
- [ ] Assign an owner/custodian to each asset
- [ ] Define an update cycle for the asset inventory (quarterly/semi-annually)

**Evidence method**: Dashboard → Asset Status → Export CSV (includes classification, importance, owner)

---

### 2.5 Authentication and Access Control
- [ ] Manage a list of server access accounts
- [ ] Procedure to immediately disable accounts of departing employees
- [ ] Manage privileged (administrator) accounts separately

**Evidence method**: Zabbix → Domain controller/authentication server monitoring data

---

### 2.6 Network Security
- [ ] Document the current firewall policy
- [ ] Separation of internal/external networks
- [ ] VPN usage status

**Evidence method**: Zabbix → Network security appliance asset inventory

---

### 2.9 Database Security
- [ ] Manage DB access accounts
- [ ] Retain DB access logs
- [ ] Encryption of sensitive data

**Evidence method**: Trivy → DB server vulnerability scan results + remediation plan

---

### 2.10 System and Service Security
- [ ] Vulnerability assessment cycle per server (at least once per quarter)
- [ ] Patch management status
- [ ] Disable unnecessary services

**Evidence method**: Trivy scan results CSV + registered remediation plan

---

### 2.11 Event Handling
- [ ] Security event monitoring status
- [ ] Document response procedures for when an alert occurs
- [ ] Event log retention period (at least 1 year)

**Evidence method**: Alert Triage status + incident list

---

### 2.12 Business Continuity Security
- [ ] Backup server operation status
- [ ] Backup cycle and recovery test history

**Evidence method**: Zabbix → Backup server asset monitoring data""",
            "updated_at": None,
        },
        "iso27001_criteria": {
            "id": "iso27001_criteria",
            "title": "ISO/IEC 27001:2022 대비 기준",
            "content": """## ISO/IEC 27001:2022 심사 대비 체크리스트

### A.5 조직 통제 (Organizational Controls)
#### A.5.12 정보 분류 / A.5.13 정보 레이블링
- [ ] 정보자산 중요도 분류 체계 수립 (상/중/하 또는 기밀/내부/공개)
- [ ] 서버/PC 자산에 중요도 레이블 부여

**증적**: 자산 현황 CSV (importance 컬럼)

#### A.5.15 접근통제 / A.5.16 신원 관리
- [ ] 접근통제 정책 문서화
- [ ] 사용자 계정 생애주기 관리 절차

---

### A.8 기술 통제 (Technological Controls)
#### A.8.1 사용자 단말기 정책
- [ ] PC 자산 전수 등록 및 모니터링
- [ ] 오프라인 PC 발생 시 조치 절차

**증적**: Fleet PC 자산 목록 + 오프라인 현황 CSV

#### A.8.2 특수 접근권한
- [ ] 관리자 계정 목록 및 주기적 검토

#### A.8.8 기술적 취약점 관리
- [ ] 분기별 취약점 스캔 실시
- [ ] CVE 기반 위험 평가 (Critical/High 우선)
- [ ] 취약점별 조치계획 수립 및 이행 추적

**증적**: Trivy 스캔 결과 CSV + 조치계획 (target_date, 담당자 포함)

#### A.8.13 정보 백업
- [ ] 백업 주기 및 보존 기간 정의
- [ ] 복구 테스트 주기적 실시

**증적**: 백업 서버 Zabbix 모니터링 데이터

#### A.8.15 로깅 / A.8.16 모니터링 활동
- [ ] 보안 이벤트 로그 수집 및 보존
- [ ] 이상 징후 모니터링 현황

**증적**: Alert Triage 이력 + Zabbix 이벤트 데이터

#### A.8.20 네트워크 보안 / A.8.22 네트워크 분리
- [ ] 네트워크 보안 장비 운영 현황
- [ ] 내/외부 네트워크 분리 구성

**증적**: Zabbix 네트워크 보안장비 자산 목록

#### A.8.31 개발·운영 환경 분리
- [ ] 개발/테스트 서버와 운영 서버 분리 여부

**증적**: 자산 현황 → 개발/테스트 서버 분류 확인""",
            "title_en": "Preparation Criteria for ISO/IEC 27001:2022",
            "content_en": """## ISO/IEC 27001:2022 Audit Preparation Checklist

### A.5 Organizational Controls
#### A.5.12 Classification of Information / A.5.13 Labelling of Information
- [ ] Establish an information asset importance classification scheme (High/Medium/Low or Confidential/Internal/Public)
- [ ] Apply importance labels to server/PC assets

**Evidence**: Asset status CSV (importance column)

#### A.5.15 Access Control / A.5.16 Identity Management
- [ ] Document the access control policy
- [ ] User account lifecycle management procedure

---

### A.8 Technological Controls
#### A.8.1 User Endpoint Devices
- [ ] Register and monitor all PC assets
- [ ] Response procedure when a PC goes offline

**Evidence**: Fleet PC asset inventory + offline status CSV

#### A.8.2 Privileged Access Rights
- [ ] Administrator account inventory and periodic review

#### A.8.8 Management of Technical Vulnerabilities
- [ ] Conduct quarterly vulnerability scans
- [ ] CVE-based risk assessment (prioritize Critical/High)
- [ ] Establish and track remediation plans for each vulnerability

**Evidence**: Trivy scan results CSV + remediation plan (includes target_date, owner)

#### A.8.13 Information Backup
- [ ] Define backup cycle and retention period
- [ ] Conduct recovery tests periodically

**Evidence**: Backup server Zabbix monitoring data

#### A.8.15 Logging / A.8.16 Monitoring Activities
- [ ] Collect and retain security event logs
- [ ] Anomaly monitoring status

**Evidence**: Alert Triage history + Zabbix event data

#### A.8.20 Networks Security / A.8.22 Segregation of Networks
- [ ] Network security appliance operation status
- [ ] Separation configuration of internal/external networks

**Evidence**: Zabbix network security appliance asset inventory

#### A.8.31 Separation of Development and Production Environments
- [ ] Separation of development/test servers from production servers

**Evidence**: Asset status → Confirm development/test server classification""",
            "updated_at": None,
        },
        "ldap_setup": {
            "id": "ldap_setup",
            "title": "LDAP 통합 인증 설정 가이드",
            "content": """## LDAP 통합 인증 설정 가이드

Grafana, Zabbix, Fleet, MORI SOC를 하나의 LDAP 서버로 통합 관리하면 계정 하나로 모든 도구에 로그인할 수 있습니다.

---

### Step 1. OpenLDAP 서버 설치 (Docker Compose)

```yaml
# docker-compose.ldap.yml
services:
  openldap:
    image: osixia/openldap:1.5.0
    environment:
      LDAP_ORGANISATION: "My Company"
      LDAP_DOMAIN: "company.local"
      LDAP_ADMIN_PASSWORD: "AdminSecret123"
    ports:
      - "389:389"
      - "636:636"
    volumes:
      - ldap_data:/var/lib/ldap
      - ldap_config:/etc/ldap/slapd.d

  phpldapadmin:
    image: osixia/phpldapadmin:0.9.0
    environment:
      PHPLDAPADMIN_LDAP_HOSTS: openldap
    ports:
      - "8080:80"

volumes:
  ldap_data:
  ldap_config:
```

```bash
docker compose -f docker-compose.ldap.yml up -d
# 관리 UI: http://localhost:8080  (Login DN: cn=admin,dc=company,dc=local)
```

---

### Step 2. Zabbix LDAP 설정

1. **Zabbix 웹 → Administration → Authentication → LDAP**
2. 아래 값 입력:

| 항목 | 값 |
|---|---|
| LDAP host | `ldap://openldap` (또는 서버 IP) |
| Port | 389 |
| Base DN | `dc=company,dc=local` |
| Search attribute | `uid` |
| Bind DN | `cn=admin,dc=company,dc=local` |
| Bind password | AdminSecret123 |

3. **Enable LDAP authentication** 체크 후 저장
4. 사용자 계정: Zabbix → Users → 해당 사용자 → **LDAP** 타입 선택

> **ISMS/ISO 27001**: 중앙집중식 접근통제 → A.5.15 / ISMS-P 2.5

---

### Step 3. Grafana LDAP 설정

`/etc/grafana/grafana.ini` 또는 환경변수 추가:

```ini
[auth.ldap]
enabled = true
config_file = /etc/grafana/ldap.toml
allow_sign_up = true
```

`/etc/grafana/ldap.toml`:

```toml
[[servers]]
host = "openldap"
port = 389
use_ssl = false
bind_dn = "cn=admin,dc=company,dc=local"
bind_password = "AdminSecret123"
search_filter = "(uid=%s)"
search_base_dns = ["dc=company,dc=local"]

[servers.attributes]
name = "cn"
username = "uid"
member_of = "memberOf"
email = "mail"

[[servers.group_mappings]]
group_dn = "cn=grafana-admins,ou=groups,dc=company,dc=local"
org_role = "Admin"

[[servers.group_mappings]]
group_dn = "*"
org_role = "Viewer"
```

```bash
# Docker 환경이면 환경변수로도 가능
GF_AUTH_LDAP_ENABLED=true
GF_AUTH_LDAP_CONFIG_FILE=/etc/grafana/ldap.toml
```

---

### Step 4. Fleet SSO (SAML/LDAP 대안)

Fleet는 직접 LDAP을 지원하지 않고 **SAML SSO**를 통해 IdP와 연동합니다. OpenLDAP + Keycloak 조합 권장:

1. **Keycloak** 설치 후 OpenLDAP을 User Federation으로 연결
2. Fleet → Settings → Single Sign-On → SAML 설정:
   - Identity Provider URL: Keycloak SAML endpoint
   - Issuer URI: Fleet 서버 URL

> 간단한 구성을 원하면 Keycloak 없이 Google Workspace / Azure AD를 SAML IdP로 사용하는 방법도 있습니다.

---

### Step 5. MORI SOC LDAP 인증 설정

MORI SOC는 환경변수로 LDAP 인증을 활성화합니다. `ldap3` 라이브러리가 필요합니다.

```bash
# MORI SOC 환경변수 (.env 또는 docker-compose)
LDAP_URL=ldap://openldap:389
LDAP_BASE_DN=dc=company,dc=local
LDAP_BIND_DN=cn=admin,dc=company,dc=local
LDAP_BIND_PASSWORD=AdminSecret123
LDAP_USER_ATTR=uid
```

**Docker Compose 예시 (`docker-compose.yml`):**

```yaml
services:
  mori-soc:
    image: mori-soc:latest
    environment:
      LDAP_URL: "ldap://openldap:389"
      LDAP_BASE_DN: "dc=company,dc=local"
      LDAP_BIND_DN: "cn=admin,dc=company,dc=local"
      LDAP_BIND_PASSWORD: "AdminSecret123"
      LDAP_USER_ATTR: "uid"
    depends_on:
      - openldap
```

LDAP이 설정되면 모든 API/UI 접근에 HTTP Basic Auth가 요구됩니다.
`/docs`, `/health`, `/openapi.json`은 인증 없이 접근 가능합니다.

---

### LDAP 사용자 추가 (phpLDAPadmin 또는 CLI)

```bash
# ldif 파일로 사용자 추가
cat > user.ldif << 'EOF'
dn: uid=alice,ou=people,dc=company,dc=local
objectClass: inetOrgPerson
uid: alice
cn: Alice Kim
sn: Kim
mail: alice@company.local
userPassword: {SSHA}hashedpassword
EOF

ldapadd -x -D "cn=admin,dc=company,dc=local" -w AdminSecret123 -f user.ldif
```

---

> **보안 권고**: 프로덕션 환경에서는 반드시 LDAPS(636포트, TLS) 또는 StartTLS를 사용하세요.""",
            "title_en": "LDAP Single Sign-On Setup Guide",
            "content_en": """## LDAP Single Sign-On Setup Guide

Managing Grafana, Zabbix, Fleet, and MORI SOC through a single LDAP server lets you sign in to every tool with one account.

---

### Step 1. Install the OpenLDAP Server (Docker Compose)

```yaml
# docker-compose.ldap.yml
services:
  openldap:
    image: osixia/openldap:1.5.0
    environment:
      LDAP_ORGANISATION: "My Company"
      LDAP_DOMAIN: "company.local"
      LDAP_ADMIN_PASSWORD: "AdminSecret123"
    ports:
      - "389:389"
      - "636:636"
    volumes:
      - ldap_data:/var/lib/ldap
      - ldap_config:/etc/ldap/slapd.d

  phpldapadmin:
    image: osixia/phpldapadmin:0.9.0
    environment:
      PHPLDAPADMIN_LDAP_HOSTS: openldap
    ports:
      - "8080:80"

volumes:
  ldap_data:
  ldap_config:
```

```bash
docker compose -f docker-compose.ldap.yml up -d
# 관리 UI: http://localhost:8080  (Login DN: cn=admin,dc=company,dc=local)
```

---

### Step 2. Configure LDAP in Zabbix

1. **Zabbix Web → Administration → Authentication → LDAP**
2. Enter the following values:

| Field | Value |
|---|---|
| LDAP host | `ldap://openldap` (or the server IP) |
| Port | 389 |
| Base DN | `dc=company,dc=local` |
| Search attribute | `uid` |
| Bind DN | `cn=admin,dc=company,dc=local` |
| Bind password | AdminSecret123 |

3. Check **Enable LDAP authentication** and save
4. User accounts: Zabbix → Users → the target user → select the **LDAP** type

> **ISMS/ISO 27001**: Centralized access control → A.5.15 / ISMS-P 2.5

---

### Step 3. Configure LDAP in Grafana

Add to `/etc/grafana/grafana.ini` or as environment variables:

```ini
[auth.ldap]
enabled = true
config_file = /etc/grafana/ldap.toml
allow_sign_up = true
```

`/etc/grafana/ldap.toml`:

```toml
[[servers]]
host = "openldap"
port = 389
use_ssl = false
bind_dn = "cn=admin,dc=company,dc=local"
bind_password = "AdminSecret123"
search_filter = "(uid=%s)"
search_base_dns = ["dc=company,dc=local"]

[servers.attributes]
name = "cn"
username = "uid"
member_of = "memberOf"
email = "mail"

[[servers.group_mappings]]
group_dn = "cn=grafana-admins,ou=groups,dc=company,dc=local"
org_role = "Admin"

[[servers.group_mappings]]
group_dn = "*"
org_role = "Viewer"
```

```bash
# Docker 환경이면 환경변수로도 가능
GF_AUTH_LDAP_ENABLED=true
GF_AUTH_LDAP_CONFIG_FILE=/etc/grafana/ldap.toml
```

---

### Step 4. Fleet SSO (SAML/LDAP Alternative)

Fleet does not support LDAP directly; instead it integrates with an IdP via **SAML SSO**. An OpenLDAP + Keycloak combination is recommended:

1. Install **Keycloak** and connect OpenLDAP as a User Federation source
2. Fleet → Settings → Single Sign-On → configure SAML:
   - Identity Provider URL: Keycloak SAML endpoint
   - Issuer URI: Fleet server URL

> If you want a simpler setup, you can also use Google Workspace / Azure AD as the SAML IdP without Keycloak.

---

### Step 5. Configure MORI SOC LDAP Authentication

MORI SOC enables LDAP authentication via environment variables. The `ldap3` library is required.

```bash
# MORI SOC 환경변수 (.env 또는 docker-compose)
LDAP_URL=ldap://openldap:389
LDAP_BASE_DN=dc=company,dc=local
LDAP_BIND_DN=cn=admin,dc=company,dc=local
LDAP_BIND_PASSWORD=AdminSecret123
LDAP_USER_ATTR=uid
```

**Docker Compose example (`docker-compose.yml`):**

```yaml
services:
  mori-soc:
    image: mori-soc:latest
    environment:
      LDAP_URL: "ldap://openldap:389"
      LDAP_BASE_DN: "dc=company,dc=local"
      LDAP_BIND_DN: "cn=admin,dc=company,dc=local"
      LDAP_BIND_PASSWORD: "AdminSecret123"
      LDAP_USER_ATTR: "uid"
    depends_on:
      - openldap
```

Once LDAP is configured, HTTP Basic Auth is required for all API/UI access.
`/docs`, `/health`, and `/openapi.json` remain accessible without authentication.

---

### Adding an LDAP User (phpLDAPadmin or CLI)

```bash
# ldif 파일로 사용자 추가
cat > user.ldif << 'EOF'
dn: uid=alice,ou=people,dc=company,dc=local
objectClass: inetOrgPerson
uid: alice
cn: Alice Kim
sn: Kim
mail: alice@company.local
userPassword: {SSHA}hashedpassword
EOF

ldapadd -x -D "cn=admin,dc=company,dc=local" -w AdminSecret123 -f user.ldif
```

---

> **Security recommendation**: In production environments, always use LDAPS (port 636, TLS) or StartTLS.""",
            "updated_at": None,
        },
        "incident_response": {
            "id": "incident_response",
            "title": "인시던트 대응 절차 가이드",
            "content": """## 인시던트 대응 절차 (Incident Response)

보안 이벤트 발생 시 아래 절차에 따라 신속하게 대응합니다.

---

### 1단계. 탐지 및 초기 분류 (Detection & Triage)

- [ ] Alert Triage 탭에서 미확인(🔴) 경보 확인
- [ ] 경보 유형, 영향 호스트, 심각도 파악
- [ ] 상태를 **검토중(🟡)** 으로 변경하고 담당자 지정
- [ ] 오탐 여부 1차 판단 (오탐 시 → `resolved` 처리 + 메모 기록)

---

### 2단계. 인시던트 생성 (Incident Creation)

실제 보안 사고로 판단되면 인시던트를 생성합니다:

1. **인시던트** 탭 → **+ 새 인시던트** 클릭
2. 제목, 심각도, 관련 Alert 연결
3. 담당자 지정 후 상태 → **조사중(investigating)**

---

### 3단계. 분석 및 봉쇄 (Analysis & Containment)

- [ ] 영향 호스트 목록 파악 (자산 현황 탭 참조)
- [ ] 네트워크 격리 또는 서비스 중단 여부 판단
- [ ] 공격 벡터 분석 (로그, Zabbix 이벤트, Fleet 쿼리 결과)
- [ ] 인시던트 **메모**에 분석 내용 지속 기록

---

### 4단계. 제거 및 복구 (Eradication & Recovery)

- [ ] 악성 파일/계정 제거
- [ ] 취약점 패치 적용 (Trivy 스캔 결과 → 조치계획 등록)
- [ ] 서비스 정상화 확인
- [ ] 상태 → **해결됨(resolved)**

---

### 5단계. 사후 분석 (Post-Incident Review)

- [ ] 인시던트 상태 → **종료(closed)**
- [ ] 근본 원인 분석(RCA) 작성 및 인시던트 메모에 첨부
- [ ] 재발 방지 대책 수립
- [ ] ISMS-P 2.11 이벤트 처리 / ISO 27001 A.5.26 증적으로 활용

---

> **ISMS-P 관련 통제**: 2.11 이벤트 처리, 2.12 업무연속성 보안
> **ISO 27001 관련 통제**: A.5.24 정보보안사고 관리 계획, A.5.26 정보보안사고 대응""",
            "title_en": "Incident Response Procedure Guide",
            "content_en": """## Incident Response Procedure

When a security event occurs, respond swiftly according to the procedure below.

---

### Stage 1. Detection & Triage

- [ ] Check for unreviewed (🔴) alerts on the Alert Triage tab
- [ ] Identify the alert type, affected hosts, and severity
- [ ] Change the status to **Reviewing (🟡)** and assign an owner
- [ ] Make an initial false-positive determination (if a false positive → mark as `resolved` + record a note)

---

### Stage 2. Incident Creation

If it is determined to be a real security incident, create an incident:

1. **Incidents** tab → click **+ New Incident**
2. Set the title, severity, and link the related alerts
3. Assign an owner and set the status to **investigating**

---

### Stage 3. Analysis & Containment

- [ ] Identify the list of affected hosts (refer to the Asset Status tab)
- [ ] Decide whether to isolate the network or suspend the service
- [ ] Analyze the attack vector (logs, Zabbix events, Fleet query results)
- [ ] Continuously record analysis findings in the incident **notes**

---

### Stage 4. Eradication & Recovery

- [ ] Remove malicious files/accounts
- [ ] Apply vulnerability patches (Trivy scan results → register a remediation plan)
- [ ] Confirm that services have returned to normal
- [ ] Set the status to **resolved**

---

### Stage 5. Post-Incident Review

- [ ] Set the incident status to **closed**
- [ ] Write a root cause analysis (RCA) and attach it to the incident notes
- [ ] Establish measures to prevent recurrence
- [ ] Use as evidence for ISMS-P 2.11 Event Handling / ISO 27001 A.5.26

---

> **Related ISMS-P controls**: 2.11 Event Handling, 2.12 Business Continuity Security
> **Related ISO 27001 controls**: A.5.24 Information Security Incident Management Planning, A.5.26 Response to Information Security Incidents""",
            "updated_at": None,
        },
        "security_policy": {
            "id": "security_policy",
            "title": "보안 정책 및 운영 가이드",
            "content": """## 보안 정책 및 운영 가이드

MORI SOC 플랫폼을 활용한 보안 운영 정책을 안내합니다.

---

### 1. 자산 관리 정책

| 항목 | 주기 | 담당 |
|---|---|---|
| 전체 자산 목록 갱신 | 분기 1회 | IT팀 |
| 자산 중요도 분류 검토 | 반기 1회 | 보안팀 |
| 담당자(Owner) 정보 업데이트 | 변경 발생 시 즉시 | 부서장 |
| 자산 현황 CSV 다운로드 (증적) | 심사 전 | 보안팀 |

---

### 2. 취약점 관리 정책

- **Critical/High 취약점**: 발견 후 **14일** 이내 조치 완료
- **Medium 취약점**: 발견 후 **30일** 이내 조치 완료
- **Low 취약점**: 분기별 일괄 검토 및 조치
- Trivy 스캔은 **주 1회** 실행 권장
- 조치계획은 반드시 MORI SOC 조치계획 탭에 등록

---

### 3. Alert 대응 정책

| 심각도 | 초기 대응 시간 | 에스컬레이션 |
|---|---|---|
| Critical | 15분 이내 | 즉시 팀장 보고 |
| High | 1시간 이내 | 2시간 내 미해결 시 팀장 보고 |
| Medium | 4시간 이내 | 당일 처리 원칙 |
| Low | 익일까지 | 주간 보고에 포함 |

---

### 4. 인시던트 관리 정책

- 보안 사고는 반드시 인시던트로 등록
- 인시던트 종료 후 **5일** 이내 사후 분석 보고서 작성
- 심각 인시던트(Critical)는 경영진 보고 필수
- 모든 인시던트 이력은 최소 **3년** 보존

---

### 5. 접근통제 정책

- 관리자 계정(admin)은 반드시 복잡한 비밀번호 사용
- LDAP 연동 시 그룹 기반 접근통제 적용
- 퇴사/부서 이동 시 즉시 계정 비활성화
- 비밀번호 변경 주기: **90일**

---

### 6. 로그 보존 정책

| 로그 종류 | 보존 기간 |
|---|---|
| 보안 이벤트 (Alert) | 1년 이상 |
| 인시던트 이력 | 3년 이상 |
| 접근 로그 | 6개월 이상 |
| 취약점 스캔 결과 | 2년 이상 |

---

> **ISMS-P 관련 통제**: 2.9 시스템 및 서비스 운영관리, 2.11 이벤트 처리
> **ISO 27001 관련 통제**: A.5.1 정보보안 정책, A.8.15 로깅""",
            "title_en": "Security Policy and Operations Guide",
            "content_en": """## Security Policy and Operations Guide

This guide describes security operations policies using the MORI SOC platform.

---

### 1. Asset Management Policy

| Item | Cycle | Owner |
|---|---|---|
| Update the full asset inventory | Once per quarter | IT team |
| Review asset importance classification | Once per half-year | Security team |
| Update owner information | Immediately upon change | Department head |
| Download asset status CSV (evidence) | Before an audit | Security team |

---

### 2. Vulnerability Management Policy

- **Critical/High vulnerabilities**: Complete remediation within **14 days** of discovery
- **Medium vulnerabilities**: Complete remediation within **30 days** of discovery
- **Low vulnerabilities**: Review and remediate in batches each quarter
- Running Trivy scans **once per week** is recommended
- Remediation plans must be registered on the MORI SOC remediation plan tab

---

### 3. Alert Response Policy

| Severity | Initial response time | Escalation |
|---|---|---|
| Critical | Within 15 minutes | Report to the team lead immediately |
| High | Within 1 hour | Report to the team lead if unresolved within 2 hours |
| Medium | Within 4 hours | Handle same-day as a rule |
| Low | By the next day | Include in the weekly report |

---

### 4. Incident Management Policy

- Security incidents must be registered as incidents
- Write the post-incident review report within **5 days** of closing the incident
- Critical incidents must be reported to executive management
- All incident history must be retained for at least **3 years**

---

### 5. Access Control Policy

- The administrator account (admin) must use a complex password
- Apply group-based access control when integrating with LDAP
- Disable accounts immediately upon departure/department transfer
- Password change cycle: **90 days**

---

### 6. Log Retention Policy

| Log type | Retention period |
|---|---|
| Security events (Alert) | 1 year or more |
| Incident history | 3 years or more |
| Access logs | 6 months or more |
| Vulnerability scan results | 2 years or more |

---

> **Related ISMS-P controls**: 2.9 System and Service Operations Management, 2.11 Event Handling
> **Related ISO 27001 controls**: A.5.1 Information Security Policies, A.8.15 Logging""",
            "updated_at": None,
        },
        "risk_methodology": {
            "id": "risk_methodology",
            "title": "위험성 평가 기준 (ISMS-P / ISO 27001)",
            "content": """## 취약점 위험성 평가 기준

MORI SOC의 CVE별 위험성 평가는 아래 방법론을 따릅니다.

### 위험도 산정식

> **위험도 = 영향도(Impact) × 발생가능성(Likelihood)**

- **영향도** = 자산 중요도(**상 / 중 / 하** → 3 / 2 / 1). `asset_classifier` 자동 분류 + 담당자 수동 재정의(override) 값을 사용합니다.
- **발생가능성** = 취약점 **심각도**(critical / high / medium / low → 3~1) + 보정계수(공개 패치 존재 시 ↑, 예외 만료 방치 시 ↑).
- **위험등급** = 점수(1~9)를 **낮음 / 중간 / 높음 / 매우높음** 4단계로 매핑(3×3 매트릭스).

### 심각도(severity) 기준은 KISA 척도인가?

**아니요.** 심각도 값은 **Trivy** 스캐너가 산출하며, 내부적으로 **CVSS(NVD/벤더 점수) + 배포판 보안권고**에 기반합니다. **KISA가 정한 고정 척도가 아닙니다.**

3×3 방법론(영향도×발생가능성)은 **ISMS-P 위험관리 / ISO 27001 6.1.2(위험평가)·8.8(기술적 취약점 관리)** 의 일반적 위험평가 방식입니다. **KISA ISMS-P는 위험도 산정표나 척도를 고정하지 않으며**, 조직이 **자체 산정기준 + DoA(수용가능 위험수준, Degree of Assurance)** 를 정의하도록 요구합니다.

### 조직 맞춤(DoA) 조정

- 평가 모달에서 영향도·발생가능성을 **수동 조정**해 조직 기준에 맞출 수 있습니다.
- **위험처리 결정**: 조치(Mitigate) / 수용(Accept) / 이관(Transfer) / 회피(Avoid) + 승인자·잔여위험·재평가일 기록.
- 필요 시 **K-ISMS식 3요소(자산가치 × 위협 × 취약성)** 산정표로 확장 가능합니다.

### 접근 권한

- 위험성 평가(등급 산정·수정)는 **admin · security 역할 전용**입니다.
- 인프라 · 헬프데스크는 자기 담당 서버의 **취약점 존재 여부와 조치율**만 열람합니다.

> **ISMS-P 관련 통제**: 2.10 시스템 및 서비스 보안(위험관리)
> **ISO 27001 관련 통제**: 6.1.2 정보보안 위험평가, 8.8 기술적 취약점 관리""",
            "title_en": "Risk Assessment Criteria (ISMS-P / ISO 27001)",
            "content_en": """## Vulnerability Risk Assessment Criteria

MORI SOC's per-CVE risk assessment follows the methodology below.

### Risk Scoring Formula

> **Risk = Impact × Likelihood**

- **Impact** = Asset importance (**High / Medium / Low** → 3 / 2 / 1). Uses the `asset_classifier` automatic classification plus the owner's manual override value.
- **Likelihood** = Vulnerability **severity** (critical / high / medium / low → 3–1) + adjustment factors (increased when a public patch exists, increased when an exception is left expired).
- **Risk grade** = The score (1–9) mapped into 4 levels — **Low / Medium / High / Very High** (3×3 matrix).

### Is the severity scale the KISA scale?

**No.** The severity value is produced by the **Trivy** scanner, based internally on **CVSS (NVD/vendor scores) + distribution security advisories**. **It is not a fixed scale defined by KISA.**

The 3×3 methodology (Impact × Likelihood) is the general risk assessment approach of **ISMS-P risk management / ISO 27001 6.1.2 (risk assessment) and 8.8 (management of technical vulnerabilities)**. **KISA ISMS-P does not fix a risk scoring table or scale**; it requires organizations to define their own **scoring criteria + DoA (Degree of Assurance, acceptable risk level)**.

### Organization-Specific (DoA) Adjustment

- In the assessment modal, you can **manually adjust** impact and likelihood to fit your organization's criteria.
- **Risk treatment decision**: Mitigate / Accept / Transfer / Avoid + record the approver, residual risk, and reassessment date.
- If needed, it can be extended into a **K-ISMS-style 3-factor (asset value × threat × vulnerability)** scoring table.

### Access Permissions

- Risk assessment (grade scoring and editing) is **restricted to the admin and security roles**.
- Infrastructure and help desk roles can only view the **presence of vulnerabilities and remediation rate** for the servers they are responsible for.

> **Related ISMS-P controls**: 2.10 System and Service Security (risk management)
> **Related ISO 27001 controls**: 6.1.2 Information Security Risk Assessment, 8.8 Management of Technical Vulnerabilities""",
            "updated_at": None,
        },
    }

    # ── Route context (Task J-4b) ─────────────────────────────────────────────
    # Shared in-memory state passed to the domain route modules in routes/.
    # Helper closures (get_query_service 등) are wired onto ctx as they are
    # defined below, immediately before the domain that first needs them.
    ctx = RouteContext(
        app=app,
        service=service,
        service_factory=service_factory,
        auth_config=_auth_config,
        auth_enabled=_auth_enabled,
        insecure_defaults=insecure_defaults,
        security_posture=_security_posture,
        metrics=_metrics,
        local_users=local_users,
        sessions=sessions,
        signup_requests=signup_requests,
        action_audit_log=action_audit_log,
        user_tab_permissions=user_tab_permissions,
        triage_store=triage_store,
        webhooks=webhooks,
        incidents=incidents,
        asset_owners=asset_owners,
        asset_audit_log=asset_audit_log,
        action_plans=action_plans,
        vuln_actions=vuln_actions,
        risk_register=risk_register,
        user_profiles=user_profiles,
        settings=settings,
        control_status=control_status,
        host_accounts=host_accounts,
        account_approvals=account_approvals,
        catalog_edits=catalog_edits,
        control_evidence=control_evidence,
        personal_data_flow=personal_data_flow,
        guides=guides,
        user_dashboard_prefs=user_dashboard_prefs,
        admin_dashboard_preferences=admin_dashboard_preferences,
        role_permissions=role_permissions,
        state_repo=state_repo,
    )
    ctx.log_action = _log_action

    # 파일 내려받기(첨부 응답)를 한 곳에서 원장에 남긴다 — 리포트·증적·SoA·개인정보·계정/자산/인시던트 CSV 전부.
    from mori_soc.api.export_audit import build_export_audit_middleware
    app.add_middleware(build_export_audit_middleware(_log_action, ctx.session_username, _auth_enabled))

    # ── Write-through hooks (M2-1.0d) ─────────────────────────────────────────
    # Handlers mutate the in-memory cache then call ctx.persist_*(key) to flush
    # that single record through to state_repo (no-op for the in-memory backend).
    def _persist_user_profile(username: str) -> None:
        state_repo.save_user_profile(username, user_profiles[username])

    def _persist_asset_owner(hostname: str) -> None:
        state_repo.save_asset_owner(hostname, asset_owners[hostname])

    def _delete_asset_owner(hostname: str) -> None:
        state_repo.delete_asset_owner(hostname)

    def _persist_asset_audit(record: dict[str, Any]) -> None:
        state_repo.append_asset_audit(record)
        # 메모리 사본은 통합 로그용 최근분만(감사로그와 같은 2000건) — 전체 이력 조회는 DB 에서.
        del asset_audit_log[:-2000]

    def _persist_vuln_action(vuln_id: str) -> None:
        state_repo.save_vuln_action(vuln_id, vuln_actions[vuln_id])

    def _persist_risk_assessment(vuln_id: str) -> None:
        state_repo.save_risk_assessment(vuln_id, risk_register[vuln_id])

    def _persist_triage(alert_id: str) -> None:
        state_repo.save_triage(alert_id, triage_store[alert_id])

    def _persist_incident(incident_id: str) -> None:
        state_repo.save_incident(incident_id, incidents[incident_id])

    def _persist_setting(key: str, updated_by: str = "") -> None:
        state_repo.save_setting(key, settings.get(key, ""), updated_by)

    def _persist_control_status(control_id: str) -> None:
        state_repo.save_control_status(control_id, control_status[control_id])

    def _persist_host_accounts(host_key: str) -> None:
        state_repo.save_host_accounts(host_key, host_accounts.get(host_key, []))

    def _persist_account_approval(approval_id: str) -> None:
        state_repo.save_account_approval(approval_id, account_approvals[approval_id])

    def _delete_account_approval(approval_id: str) -> None:
        state_repo.delete_account_approval(approval_id)

    def _persist_catalog_edit(control_id: str) -> None:
        state_repo.save_catalog_edit(control_id, catalog_edits[control_id])

    def _delete_catalog_edit(control_id: str) -> None:
        state_repo.delete_catalog_edit(control_id)

    def _persist_control_evidence(evidence_id: str) -> None:
        state_repo.save_control_evidence(evidence_id, control_evidence[evidence_id])

    def _delete_control_evidence(evidence_id: str) -> None:
        state_repo.delete_control_evidence(evidence_id)

    def _persist_personal_data_flow(flow_id: str) -> None:
        state_repo.save_personal_data_flow(flow_id, personal_data_flow[flow_id])

    def _delete_personal_data_flow(flow_id: str) -> None:
        state_repo.delete_personal_data_flow(flow_id)

    ctx.persist_user_profile = _persist_user_profile
    ctx.persist_asset_owner = _persist_asset_owner
    ctx.delete_asset_owner = _delete_asset_owner
    ctx.persist_asset_audit = _persist_asset_audit
    ctx.persist_vuln_action = _persist_vuln_action
    ctx.persist_risk_assessment = _persist_risk_assessment
    ctx.persist_triage = _persist_triage
    ctx.persist_incident = _persist_incident
    ctx.persist_setting = _persist_setting
    ctx.persist_control_status = _persist_control_status
    ctx.persist_host_accounts = _persist_host_accounts
    ctx.persist_account_approval = _persist_account_approval
    ctx.delete_account_approval = _delete_account_approval
    ctx.persist_catalog_edit = _persist_catalog_edit
    ctx.delete_catalog_edit = _delete_catalog_edit
    ctx.persist_control_evidence = _persist_control_evidence
    ctx.delete_control_evidence = _delete_control_evidence
    ctx.persist_personal_data_flow = _persist_personal_data_flow
    ctx.delete_personal_data_flow = _delete_personal_data_flow

    # ── Zabbix write-back (Level 1, comment-only) ─────────────────────────────
    # Read-only by default. When MORI_ZABBIX_WRITEBACK_ENABLED=true (and creds
    # are present), a triage update on a *Zabbix* alert also posts a [MORI]
    # comment onto the underlying problem event. Every attempt — success or
    # failure — is recorded as an evidence event, so the write-back is auditable
    # even when Zabbix rejects it (missing permission, resolved event, etc.).
    from mori_soc.integrations import (
        ZabbixWritebackConfig,
        build_zabbix_writeback_client,
    )
    from mori_soc.integrations.zabbix_transport import ZabbixApiError

    _zabbix_writeback_config = ZabbixWritebackConfig.from_env()
    _zabbix_writeback_client = build_zabbix_writeback_client(_zabbix_writeback_config)
    if _zabbix_writeback_config.enabled and _zabbix_writeback_client is None:
        logger.warning(
            "Zabbix write-back enabled but not operational (mode=%s, credentials=%s) — staying read-only",
            _zabbix_writeback_config.mode,
            _zabbix_writeback_config.has_credentials,
        )

    def _zabbix_writeback_comment(
        alert: Any,
        triage_entry: dict[str, Any],
        acting_user: str,
        explicit_ack: bool | None = None,
    ) -> None:
        """Write a MORI triage decision back onto a Zabbix problem event + audit it.

        Level 1 (comment_only) adds a [MORI] comment. Level 2 (ack_comment) also
        acknowledges the event on reviewing/resolved transitions — or whenever a
        triage payload's ``zabbix_ack`` (``explicit_ack``) forces it.

        Silently returns when write-back is disabled or the alert is not a
        Zabbix problem with a usable eventid. Never raises into the caller.
        """
        if _zabbix_writeback_client is None:
            return
        if getattr(alert, "source", None) != "zabbix":
            return
        event_id = getattr(alert, "source_event_id", None)
        if not event_id:
            return

        status = str(triage_entry.get("status", "")).strip()
        note = str(triage_entry.get("note", "")).strip()
        analyst = str(triage_entry.get("analyst", "")).strip()
        status_label = {"pending": "대기", "reviewing": "검토중", "resolved": "조치예정/완료"}.get(status, status)
        do_ack = _zabbix_writeback_config.should_acknowledge(status, explicit=explicit_ack)
        verb = "Acknowledged" if do_ack else "Triage"
        message = f"{verb} → {status_label} / 담당: {analyst or acting_user or 'unknown'}"
        if note:
            message += f" / {note}"

        action_name = "acknowledge" if do_ack else "add_comment"
        now_iso = _isoformat(datetime.now(tz=timezone.utc))
        outcome = "success"
        error_text = ""
        response: object = None
        if _zabbix_writeback_config.dry_run:
            # dry-run: 실제 API 호출 없이 의도를 감사만 남긴다(안전한 롤아웃 검증용).
            outcome = "dry_run"
            logger.info("Zabbix write-back DRY-RUN (%s) event %s: %s", action_name, event_id, message)
        else:
            try:
                if do_ack:
                    response = _zabbix_writeback_client.acknowledge(event_id, message)
                else:
                    response = _zabbix_writeback_client.add_comment(event_id, message)
            except ZabbixApiError as exc:
                outcome = "error"
                error_text = str(exc)
                logger.warning("Zabbix write-back (%s) failed for event %s: %s", action_name, event_id, exc)
            except Exception as exc:  # pragma: no cover - defensive: never break triage
                outcome = "error"
                error_text = str(exc)
                logger.exception("Unexpected Zabbix write-back error for event %s", event_id)

        alert_id = getattr(alert, "alert_id", "") or ""
        host_id = getattr(alert, "host_id", "") or ""
        seed = f"{alert_id}|{event_id}|{now_iso}|{action_name}|{outcome}"
        evidence_id = "zbxwb-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]
        record = {
            "id": evidence_id,
            "host_id": str(host_id),
            "artifact_name": "",
            "delta_type": "zabbix_writeback",
            "cve": "",
            "summary": message,
            "source": "zabbix_writeback",
            "envelope": {
                "action": action_name,
                "mode": _zabbix_writeback_config.mode,
                "prefix": _zabbix_writeback_config.prefix,
                "mori_alert_id": alert_id,
                "zabbix_eventid": str(event_id),
                "message": message,
                "status": outcome,
                "dry_run": _zabbix_writeback_config.dry_run,
                "error": error_text,
                "response": response,
                "requested_by": acting_user or "unknown",
                "requested_at": now_iso,
            },
            "received_at": now_iso,
        }
        try:
            state_repo.save_evidence_event(evidence_id, record)
        except Exception:  # pragma: no cover - audit write must not break triage
            logger.exception("Failed to persist Zabbix write-back evidence for event %s", event_id)

    ctx.zabbix_writeback_comment = _zabbix_writeback_comment

    def _zabbix_writeback_suppress(
        alert: Any,
        *,
        until: int,
        reason: str,
        acting_user: str,
        unsuppress: bool = False,
    ) -> dict[str, Any]:
        """Suppress/unsuppress a Zabbix problem event for a MORI exception (Level 3).

        Unlike the triage comment hook this is an *explicit* operational action:
        it returns a structured result (``enabled``/``ok``/``error``) so the
        calling endpoint can surface success or failure to the operator. Every
        attempt is recorded as an evidence event. Never raises.
        """
        action_name = "unsuppress" if unsuppress else "suppress"
        if _zabbix_writeback_client is None or not _zabbix_writeback_config.can_suppress:
            return {"enabled": False, "ok": False, "action": action_name,
                    "error": "suppress write-back not enabled (MORI_ZABBIX_WRITEBACK_MODE=suppress)"}
        if getattr(alert, "source", None) != "zabbix":
            return {"enabled": True, "ok": False, "action": action_name, "error": "not a Zabbix alert"}
        event_id = getattr(alert, "source_event_id", None)
        if not event_id:
            return {"enabled": True, "ok": False, "action": action_name, "error": "alert has no Zabbix eventid"}

        reason_text = str(reason or "").strip()
        if unsuppress:
            message = "Exception 철회 → unsuppress"
        elif until == 0:
            message = "Exception 승인 → suppress (무기한)"
        else:
            message = f"Exception 승인 → suppress (until {_isoformat(datetime.fromtimestamp(until, tz=timezone.utc))})"
        if reason_text:
            message += f" / 사유: {reason_text}"
        message += f" / 요청: {acting_user or 'unknown'}"

        now_iso = _isoformat(datetime.now(tz=timezone.utc))
        outcome = "success"
        error_text = ""
        response: object = None
        if _zabbix_writeback_config.dry_run:
            outcome = "dry_run"
            logger.info("Zabbix %s DRY-RUN event %s: %s", action_name, event_id, message)
        else:
            try:
                if unsuppress:
                    response = _zabbix_writeback_client.unsuppress(event_id, message)
                else:
                    response = _zabbix_writeback_client.suppress(event_id, message, until=until)
            except ZabbixApiError as exc:
                outcome = "error"
                error_text = str(exc)
                logger.warning("Zabbix %s failed for event %s: %s", action_name, event_id, exc)
            except Exception as exc:  # pragma: no cover - defensive
                outcome = "error"
                error_text = str(exc)
                logger.exception("Unexpected Zabbix %s error for event %s", action_name, event_id)

        alert_id = getattr(alert, "alert_id", "") or ""
        host_id = getattr(alert, "host_id", "") or ""
        seed = f"{alert_id}|{event_id}|{now_iso}|{action_name}|{outcome}"
        evidence_id = "zbxwb-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]
        record = {
            "id": evidence_id,
            "host_id": str(host_id),
            "artifact_name": "",
            "delta_type": "zabbix_writeback",
            "cve": "",
            "summary": message,
            "source": "zabbix_writeback",
            "envelope": {
                "action": action_name,
                "mode": _zabbix_writeback_config.mode,
                "prefix": _zabbix_writeback_config.prefix,
                "mori_alert_id": alert_id,
                "zabbix_eventid": str(event_id),
                "suppress_until": (None if unsuppress else int(until)),
                "reason": reason_text,
                "message": message,
                "status": outcome,
                "dry_run": _zabbix_writeback_config.dry_run,
                "error": error_text,
                "response": response,
                "requested_by": acting_user or "unknown",
                "requested_at": now_iso,
            },
            "received_at": now_iso,
        }
        try:
            state_repo.save_evidence_event(evidence_id, record)
        except Exception:  # pragma: no cover - audit write must not break the action
            logger.exception("Failed to persist Zabbix %s evidence for event %s", action_name, event_id)

        return {"enabled": True, "ok": outcome in ("success", "dry_run"),
                "dry_run": outcome == "dry_run", "action": action_name,
                "error": error_text, "evidence_id": evidence_id,
                "suppress_until": (None if unsuppress else int(until))}

    ctx.zabbix_writeback_suppress = _zabbix_writeback_suppress

    # F1: TTL 스냅샷 캐시(MORI_QUERY_CACHE_TTL, 기본 10초). 0 이면 매 호출 스냅샷.
    from mori_soc.api.query_cache import make_service_getter
    get_query_service = make_service_getter(service, service_factory, create_query_service)

    ctx.get_query_service = get_query_service

    ctx.verify_credentials = _verify_credentials

    # ── Auth routes (login / signup / me / profile) ───────────────────────────
    from mori_soc.api.routes.auth import register_auth
    register_auth(ctx)

    # ── RBAC: role / user-tab permissions ─────────────────────────────────────
    from mori_soc.api.routes.rbac import register_rbac
    register_rbac(ctx)

    # ── Audit logs (user action / asset change) ───────────────────────────────
    from mori_soc.api.routes.audit import register_audit
    register_audit(ctx)

    # ── Pages (/, /ui, /admin) + health + catalog ─────────────────────────────
    from mori_soc.api.routes.pages import register_pages
    register_pages(ctx)

    # ── Query / Interpret / Dashboard summary ────────────────────────────────
    from mori_soc.api.routes.query import register_query
    register_query(ctx)

    # ── Compliance (PDCA / crosscheck / 증적 리포트) ─────────────────────────
    from mori_soc.api.routes.compliance import register_compliance
    register_compliance(ctx)

    # ── Control governance (통제 운영 플랫폼 — 통제 신규 에픽) ──────────────────────
    from mori_soc.api.routes.control_governance import register_control_governance
    register_control_governance(ctx)

    # ── 세부점검 조회 (v0.6) — compliance.py 가 이미 90KB 라 신규는 새 파일로만 낸다 ──
    from mori_soc.api.routes.checks import register_checks
    register_checks(ctx)

    def _get_session_username(request: Request) -> str | None:
        """현재 세션의 사용자명을 반환 (미인증 시 None)."""
        token = request.cookies.get("mori_session", "")
        sess = sessions.get(token)
        return sess.get("username") if sess else None

    ctx.get_session_username = _get_session_username

    # ── Dashboard preferences (user / admin) ─────────────────────────────────
    from mori_soc.api.routes.dashboard_prefs import register_dashboard_prefs
    register_dashboard_prefs(ctx)

    # ── Alert Triage ────────────────────────────────────────────────────────────
    from mori_soc.api.routes.alerts import register_alerts
    register_alerts(ctx)

    # ── Slack Webhooks ───────────────────────────────────────────────────────────
    from mori_soc.api.routes.webhooks import register_webhooks
    register_webhooks(ctx)

    # ── Org settings (위험 DoA 기준 등) ──────────────────────────────────────────
    from mori_soc.api.routes.settings import register_settings
    register_settings(ctx)

    # ── LDAP 사용자 관리 (admin 전용, LDAP 활성 시) ──────────────────────────────
    from mori_soc.api.routes.ldap_admin import register_ldap_admin
    register_ldap_admin(ctx)

    # ── 계정 거버넌스 (서버/PC 로컬 계정 × LDAP × 승인대장) ──────────────────────
    from mori_soc.api.routes.accounts_gov import register_accounts_gov
    register_accounts_gov(ctx)

    # ── Incidents ────────────────────────────────────────────────────────────────
    from mori_soc.api.routes.incidents import register_incidents
    register_incidents(ctx)

    # ── Assets (collection board / owners / refresh) ──────────────────────────
    from mori_soc.api.routes.assets import register_assets
    register_assets(ctx)

    # ── Action Plans ──────────────────────────────────────────────────────────
    from mori_soc.api.routes.plans import register_plans
    register_plans(ctx)

    # ── Per-Vulnerability Actions (조치 계획 / 조치 예외) ─────────────────────
    from mori_soc.api.routes.vulnerabilities import register_vulnerabilities
    register_vulnerabilities(ctx)

    # ── Guides ───────────────────────────────────────────────────────────────
    from mori_soc.api.routes.guides import register_guides
    register_guides(ctx)

    # ── Per-source asset API (Fleet / Zabbix / Trivy) ─────────────────────────
    from mori_soc.api.routes.sources import register_sources
    register_sources(ctx)

    from mori_soc.api.routes.privacy import register_privacy
    register_privacy(ctx)

    from mori_soc.api.routes.onboarding import register_onboarding
    register_onboarding(ctx)

    # ── 부팅 데이터 정리 ───────────────────────────────────────────────────────
    # 예전 버그가 남긴 데이터(증적 소스 없는 통제의 자동 스냅샷 · Trivy 재스캔 중복 행)를 부팅 때마다 표시한다.
    # 삭제 없음 · 멱등 · 감사 로그에 system 으로 남는다. 판정은 admin API(dry-run)와 같은 함수. 끄려면 MORI_BOOT_DATA_CLEANUP=false.
    def _boot_data_cleanup() -> dict[str, Any]:
        out: dict[str, Any] = {}
        for name, fn in (("evidence_reclassified", ctx.reclassify_unmapped_evidence),
                         ("vulnerability_duplicates_marked", ctx.mark_duplicate_vulnerabilities)):
            try:
                out[name] = fn("system", True)["count"] if fn else 0
            except Exception as exc:  # 정리 실패가 부팅을 막지 않게
                out[name] = None
                logger.warning("[boot-cleanup] %s failed: %s", name, exc)
        logger.info("[boot-cleanup] %s", out)
        return out

    app.state.boot_data_cleanup = _boot_data_cleanup
    from mori_soc._env import env_flag
    if service is None and os.getenv("MORI_DATABASE_URL", "").strip() and env_flag("MORI_BOOT_DATA_CLEANUP", True):
        # 프로세스마다 돈다 — 증적은 각 프로세스 메모리에도 반영돼야 하고, 두 정리 모두 멱등이다.
        threading.Thread(target=_boot_data_cleanup, name="mori-boot-cleanup", daemon=True).start()

    return app


def create_app_from_env() -> Any:
    return create_app(
        service_factory=create_query_service_from_env,
        state_repo=create_state_repository_from_env(),
    )


__all__ = [
    "DEFAULT_UI_PAYLOAD",
    "build_dashboard_payload",
    "build_query_request",
    "create_app",
    "create_app_from_env",
    "create_query_service",
    "create_query_service_from_env",
    "create_state_repository_from_env",
    "interpret_query_text",
    "render_query_console_html",
    "render_user_dashboard_html",
]
