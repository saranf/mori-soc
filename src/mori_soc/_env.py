"""환경변수 파싱 공용 헬퍼 (공통화 C10).

`_env_flag` 가 pollers/base 와 integrations/zabbix_writeback 에 중복 정의돼 있던 것을
한 곳으로 모은다. bool 플래그 해석 규칙(1/true/yes/on)을 단일화.
"""
from __future__ import annotations

import os

_TRUTHY = {"1", "true", "yes", "on"}


def strict_profile() -> bool:
    """엄격 운영 프로파일 — ``MORI_PROFILE=production`` (운영 모드 + HTTPS 부팅 게이트)."""
    return os.getenv("MORI_PROFILE", "").strip().lower() == "production"


def production_mode() -> bool:
    """운영 모드 = MORI_DEMO_MODE 가 명시적으로 거짓, 또는 MORI_PROFILE=production.

    **데모 모드의 단일 정의는 ``not production_mode()``** 다(미설정 = 데모). 데모 계정 생성·로그인 화면
    '데모 환경' 띠·미리보기 페이지·스키마 fail-fast 가 모두 이 판정을 따른다 — 예전엔 곳마다 달라
    1234 계정이 살아 있는데 데모 띠가 안 보이는 등 화면과 동작이 어긋났다.
    """
    return os.getenv("MORI_DEMO_MODE", "").strip().lower() in ("false", "0", "no", "off") or strict_profile()


def https_ok() -> bool:
    """HTTPS 로 노출되는가(또는 TLS 종단 프록시 뒤인가) — 단일 판정.

    MORI_PUBLIC_URL 이 https · MORI_COOKIE_SECURE=true · MORI_BEHIND_TLS_PROXY=true 중 하나면 참.
    운영 경고(server._https_ok)와 세션 쿠키 Secure(routes/auth._cookie_secure)가 같은 기준을 쓴다(B2):
    예전엔 쿠키 쪽이 BEHIND_TLS_PROXY 를 보지 않아, 경고는 사라졌는데 쿠키엔 Secure 가 안 붙었다.
    """
    if os.getenv("MORI_PUBLIC_URL", "").strip().lower().startswith("https://"):
        return True
    return env_flag("MORI_COOKIE_SECURE") or env_flag("MORI_BEHIND_TLS_PROXY")


def local_only() -> bool:
    """이 컴퓨터 안에서만 열리는가 — ``MORI_BIND_ADDR`` 이 루프백(127.0.0.1 · localhost · ::1)일 때만 참.

    docker-compose 가 포트를 묶는 주소를 그대로 컨테이너에 넘긴다(기본 127.0.0.1). 값이 없으면(compose 밖에서 직접
    띄운 경우) 어디에 열렸는지 알 수 없으므로 거짓 — 운영 모드의 HTTPS 게이트가 닫힌 쪽으로 판단한다.
    """
    return os.getenv("MORI_BIND_ADDR", "").strip().lower() in ("127.0.0.1", "localhost", "::1")


def env_flag(name: str, default: bool = False) -> bool:
    """환경변수를 bool 로 해석. 미설정 시 default. (1/true/yes/on → True)"""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in _TRUTHY
