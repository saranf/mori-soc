"""공통 상수 + i18n 런타임 임포트 (MORI SOC 템플릿 페이지 모듈 공용).

templates.py 를 페이지별(console/dashboard/auth_pages)로 분리하며 추출.
"""
import functools
import hashlib
import json
import os
import re

from mori_soc.api.i18n import (
    _ADMIN_I18N,
    _DASHBOARD_I18N,
    _LOGIN_I18N,
    _SIGNUP_I18N,
    _i18n_script,
    _i18n_toggle_html,
)
from mori_soc.api.templates._theme import (
    DEFAULT_THEME,
    normalize_theme,
    theme_picker_html,
)
from mori_soc.services.intent_parser import QUERY_GUIDE_EXAMPLES
from mori_soc.version import __version__


def _url_env(name: str, default: str = "") -> str:
    """URL 환경변수. `.env` 의 `KEY=# 예: https://…` 처럼 주석이 값으로 읽힌 경우는 빈 값(링크 숨김)으로 본다."""
    value = (os.getenv(name) or default or "").strip()   # 빈 값도 미설정으로 본다(기본값 적용)
    return "" if value.startswith("#") else value


def docs_portal_default() -> str:
    """문서 포털 링크 기본값 — 운영 모드에서 env 가 비면 빈 값(링크 숨김, '빈 값 = 미설정' 규칙), 데모면 로컬 포털.

    예전엔 운영에서도 코드 기본값 http://localhost:37854/ 가 링크로 떴는데 경고도 없었다(B15).
    """
    from mori_soc._env import production_mode
    return _url_env("MORI_DOCS_PORTAL_URL", "" if production_mode() else "http://localhost:37854/")


DOCS_PORTAL_URL = docs_portal_default()
FLEET_UI_URL = _url_env("MORI_FLEET_UI_URL")
ZABBIX_UI_URL = _url_env("MORI_ZABBIX_UI_URL")
WAZUH_UI_URL = _url_env("MORI_WAZUH_UI_URL")
GRAFANA_UI_URL = _url_env("MORI_GRAFANA_URL")
USER_DASHBOARD_CARD_LABELS = {
    "total_hosts": "Total Hosts",
    "offline_hosts": "Offline Hosts",
    "alerts_24h": "High Alerts 24h",
    "critical_vulns": "Critical Vulns",
    "sources_reporting": "Sources Reporting",
    "sources_healthy": "Healthy Collectors",
    "ingested_records": "Ingested Records",
}
USER_DASHBOARD_SECTION_LABELS = {
    "security_hero": "Security Overview",
    "infra_status": "Infra Status (24h/12h)",
    "fleet_status": "PC Assets (Fleet)",
    "zabbix_status": "서버 자산 현황",
    "trivy_status": "취약점 현황",
    "source_coverage": "Source Coverage",
    "latest_status": "Latest Host Status",
    "risk_summary": "Risk Summary",
    "recent_activity": "Recent Activity",
}
USER_DASHBOARD_ASSET_COLUMN_LABELS = {
    "show_importance": "중요도 컬럼",
    "show_isms_control": "ISMS-P 통제 컬럼",
    "show_iso27001_control": "ISO 27001 통제 컬럼",
}
USER_DASHBOARD_GUIDE_LABELS = {
    "zabbix_setup": "Zabbix 에이전트 설정",
    "fleet_install": "Fleet 에이전트 설치",
    "isms_criteria": "ISMS-P 심사 기준",
    "iso27001_criteria": "ISO 27001 기준",
    "ldap_setup": "LDAP 통합 설정",
    "incident_response": "인시던트 대응 절차",
    "security_policy": "보안 정책 가이드",
    "risk_methodology": "위험성 평가 기준",
}
DEFAULT_USER_DASHBOARD_PREFERENCES = {
    # 기본 화면은 시안 중심(상태 헤더·셋업 레일·보안 히어로·증적 공백)만 노출.
    # 요약 카드·인프라 패널은 기본 off — 사용자가 '패널 편집'에서 언제든 다시 켤 수 있음(정보 손실 아님).
    "cards": {
        "total_hosts": False,
        "offline_hosts": False,
        "alerts_24h": False,
        "critical_vulns": False,
        "sources_reporting": False,
        "sources_healthy": False,
        "ingested_records": False,
    },
    "sections": {
        "security_hero": True,
        "infra_status": False,
        "fleet_status": False,
        "zabbix_status": False,
        "trivy_status": False,
        "source_coverage": False,
        "latest_status": False,
        "risk_summary": False,
        "recent_activity": False,
    },
    "asset_columns": {
        "show_importance": True,
        "show_isms_control": True,
        "show_iso27001_control": True,
    },
    "guides": {
        "zabbix_setup": True,
        "fleet_install": True,
        "isms_criteria": True,
        "iso27001_criteria": True,
        "ldap_setup": True,
        "incident_response": True,
        "security_policy": True,
        "risk_methodology": True,
    },
}


DEFAULT_UI_PAYLOAD = {
    "intent": "offline_hosts",
    "scope": {"time_range": "24h"},
    "filters": {},
}


# 정적 자산 캐시 무효화 — /static/x.css → /static/x.css?v=<내용 해시 8자리>.
# CSS/JS 를 바꿔 배포해도 브라우저가 옛 파일을 쓰지 않게 한다 (개편 중 색이 섞여 보이는 문제 방지).
_STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")


def _asset_hash(rel: str) -> str:
    # 파일이 바뀌면(개발 중 바인드 마운트 · --reload) 새 해시 — 캐시 키에 수정 시각을 넣는다.
    # ?v= 응답은 1년 immutable 이라, 옛 해시에 새 내용이 실리면 브라우저가 영영 옛 파일을 쓴다.
    path = os.path.join(_STATIC_DIR, rel)
    try:
        mtime = os.stat(path).st_mtime_ns
    except OSError:
        return "0"
    return _asset_hash_at(path, mtime)


@functools.lru_cache(maxsize=128)
def _asset_hash_at(path: str, mtime_ns: int) -> str:
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()[:8]
    except OSError:
        return "0"


# 쪽 전체(/ui ≈ 240KB)를 정규식으로 훑으면 요청마다 ~1.2ms 가 든다 → "/static/" 자리만 str.find 로 찾고
# 그 뒤만 짧게 맞춰 본다. 결과는 예전 정규식 치환과 같다(같은 따옴표로 닫힌 *.css · *.js 만, 겹침 없음 — 테스트로 대조).
_STATIC_PREFIX = "/static/"
_ASSET_TAIL_RE = re.compile(r'([\w./-]+\.(?:css|js))(["\'])')


def with_asset_versions(html: str) -> str:
    """HTML 안의 /static/*.css · *.js 참조에 ?v=<해시> 를 붙인다."""
    out: list[str] = []
    last = 0      # 내보낸 끝 위치
    consumed = 0  # 앞 매치가 닫는 따옴표까지 썼으면, 그 따옴표는 다음 매치의 여는 따옴표가 될 수 없다
    pos = html.find(_STATIC_PREFIX)
    while pos != -1:
        quote = html[pos - 1] if pos - 1 >= consumed else ""
        m = _ASSET_TAIL_RE.match(html, pos + len(_STATIC_PREFIX)) if quote in ('"', "'") else None
        if m and m.group(2) == quote:
            out.append(html[last:m.start(2)])
            out.append(f"?v={_asset_hash(m.group(1))}")
            last, consumed = m.start(2), m.end()
            pos = html.find(_STATIC_PREFIX, consumed)
        else:
            pos = html.find(_STATIC_PREFIX, pos + 1)
    if not out:
        return html
    out.append(html[last:])
    return "".join(out)


def page_head(title_key: "str | None", title: str, theme: str,
              css: "tuple[str, ...]" = ("tokens.css", "auth.css"), extra: str = "") -> str:
    """독립 쪽(로그인 · 가입 요청 · 오류 · 부품 미리보기) 공용 ``<!DOCTYPE html> … </head>``.

    title_key 가 있으면 언어 전환 때 문서 제목도 바뀐다(data-i18n-doctitle). css 는 /static/css/ 아래 파일 이름,
    extra 는 스타일시트 뒤 ``</head>`` 앞에 그대로 넣는다(robots meta · 쪽 전용 <style> 등).
    """
    doctitle = f' data-i18n-doctitle="{title_key}"' if title_key else ""
    links = "".join(f'  <link rel="stylesheet" href="/static/css/{name}" />\n' for name in css)
    return with_asset_versions(f"""<!DOCTYPE html>
<html lang="ko" data-theme="{normalize_theme(theme)}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title{doctitle}>{title}</title>
{links}{extra}</head>""")


def page_foot(cls: str, *, tag: str = "div", sep: bool = False, api_link: bool = True) -> str:
    """쪽 아래 "MORI SOC <버전> · API 문서" 줄 (로그인 · 가입 요청 · 오류 쪽 공용)."""
    parts = f"<span>MORI SOC {__version__}</span>"
    if sep:
        parts += '<span class="sep" aria-hidden="true"></span>'
    if api_link:
        parts += '<a href="/docs" target="_blank" rel="noreferrer" data-i18n="auth.foot.api">API 문서</a>'
    return f'<{tag} class="{cls}">{parts}</{tag}>'


# 정적 i18n 사전 · UI 키트 부트스트랩은 프로세스 안에서 바뀌지 않는다(사전 합치기는 import 때 끝남)
# → 요청마다 json.dumps(~140KB) 하지 않게 이름으로 한 번만 만든다. dict 는 해시가 안 돼 이름을 키로 쓴다.
_I18N_BY_NAME = {
    "dashboard": _DASHBOARD_I18N,
    "admin": _ADMIN_I18N,
    "login": _LOGIN_I18N,
    "signup": _SIGNUP_I18N,
}


@functools.lru_cache(maxsize=None)
def cached_i18n_script(name: str) -> str:
    """_i18n_script(<사전>) 결과를 캐시해 돌려준다. name: dashboard · admin · login · signup."""
    return _i18n_script(_I18N_BY_NAME[name])


@functools.lru_cache(maxsize=1)
def cached_ui_kit_script_tag() -> str:
    """_ui_kit.ui_kit_script_tag() 결과 캐시 (상태표 · 아이콘은 코드 상수)."""
    from mori_soc.api._ui_kit import ui_kit_script_tag

    return ui_kit_script_tag()



__all__ = [
    'json',
    'os',
    '_i18n_script',
    '_i18n_toggle_html',
    '_DASHBOARD_I18N',
    '_ADMIN_I18N',
    '_LOGIN_I18N',
    '_SIGNUP_I18N',
    'QUERY_GUIDE_EXAMPLES',
    'DEFAULT_THEME',
    'normalize_theme',
    'theme_picker_html',
    'with_asset_versions',
    'page_head',
    'page_foot',
    'cached_i18n_script',
    'cached_ui_kit_script_tag',
    'DOCS_PORTAL_URL',
    'FLEET_UI_URL',
    'ZABBIX_UI_URL',
    'WAZUH_UI_URL',
    'GRAFANA_UI_URL',
    'USER_DASHBOARD_CARD_LABELS',
    'USER_DASHBOARD_SECTION_LABELS',
    'USER_DASHBOARD_ASSET_COLUMN_LABELS',
    'USER_DASHBOARD_GUIDE_LABELS',
    'DEFAULT_USER_DASHBOARD_PREFERENCES',
    'DEFAULT_UI_PAYLOAD',
]
