"""색상 테마 (docs/redesign-georu-plan.md Phase 1B).

사용자가 고른 테마는 브라우저 쿠키 ``mori_theme`` 에 저장된다. 서버는 요청 쿠키를 읽어
첫 HTML 의 ``<html data-theme="…">`` 에 넣으므로, JS 가 뜨기 전에도 고른 색으로 그려진다.

보안: 쿠키값은 사용자가 마음대로 바꿀 수 있으므로 **허용 목록에 있는 값만** HTML 에 들어간다.
그 밖의 값은 기본 테마로 바뀐다 (그대로 넣지 않으므로 HTML 삽입 불가).
토큰 값 자체는 static/css/tokens.css 의 ``:root[data-theme=…]`` 블록에 있다.
"""
from __future__ import annotations

from typing import Any

from mori_soc.api._ui_kit import icon_svg
from mori_soc.api.i18n import _THEME_I18N

THEME_COOKIE = "mori_theme"
DEFAULT_THEME = "blue"

# (값, 이름 i18n 키, 미리보기 색) — 순서 = 고르기 목록 순서. 색은 tokens.css 의 --gr-primary 와 같아야 한다.
# 초록 · 빨강 · 주황 · 분홍은 상태색(완료 · 위험 · 주의)과 겹쳐 제외 ("색 = 상태" 원칙).
THEMES: tuple[tuple[str, str, str], ...] = (
    ("blue", "theme.blue", "#0969DA"),
    ("teal", "theme.teal", "#1B7C83"),
    ("purple", "theme.purple", "#8250DF"),
    ("ink", "theme.ink", "#24292F"),
)
THEME_VALUES: frozenset[str] = frozenset(v for v, _, _ in THEMES)

# 문구는 i18n._THEME_I18N (대시보드 · 콘솔 사전에 합쳐짐)
THEME_I18N = _THEME_I18N


def normalize_theme(value: Any) -> str:
    """허용 목록에 있는 테마만 돌려준다. 그 밖의 값(없음 · 오타 · 조작된 값)은 기본 테마."""
    if isinstance(value, str) and value in THEME_VALUES:
        return value
    return DEFAULT_THEME


def theme_from_request(request: Any) -> str:
    """요청의 ``mori_theme`` 쿠키 → 테마 이름 (요청이 없거나 쿠키를 못 읽으면 기본)."""
    cookies = getattr(request, "cookies", None)
    if not cookies:
        return DEFAULT_THEME
    try:
        return normalize_theme(cookies.get(THEME_COOKIE))
    except Exception:  # noqa: BLE001 — 테마 때문에 페이지가 깨지면 안 된다
        return DEFAULT_THEME


def theme_picker_html(current: str = DEFAULT_THEME) -> str:
    """상단 바 테마 고르기 (색 점 아이콘 버튼 + 팝오버 .ui-menu). 동작은 static/js/theme.js (MoriUI.menu).

    버튼 이름은 화면에 보이지 않는 글자(.ui-sr-only) + 툴팁 — 상단 바 단계(아이콘 버튼 · 계정만 이름 표시, LNB·GNB 점검).
    """
    current = normalize_theme(current)
    check = icon_svg("action_check", "check")
    opts = "".join(
        f'<button type="button" class="tp-opt ui-menu-item" role="menuitemradio" data-theme-value="{value}" '
        f'aria-checked="{"true" if value == current else "false"}">'
        f'<span class="tp-dot" style="background:{swatch}" aria-hidden="true"></span>'
        f'<span data-i18n="{key}">{THEME_I18N["ko"][key]}</span>{check}</button>'
        for value, key, swatch in THEMES
    )
    return (
        '<div class="theme-picker" id="theme_picker">'
        '<button type="button" id="theme_btn" aria-haspopup="true" aria-expanded="false" aria-controls="theme_pop" '
        'title="테마" data-i18n-title="theme.button">'
        '<span class="tp-dot" aria-hidden="true"></span><span class="ui-sr-only" data-i18n="theme.button">테마</span></button>'
        '<div class="tp-pop ui-menu" id="theme_pop" role="menu" aria-labelledby="theme_pop_title" hidden>'
        '<div class="tp-title ui-menu-title" id="theme_pop_title" data-i18n="theme.title">색상 테마</div>'
        f"{opts}</div></div>"
    )
