"""색상 테마 쿠키 (mori_theme) — docs/redesign-georu-plan.md Phase 1B.

① 쿠키 없음 → 기본(blue) ② 허용 값 → 그 테마 ③ 조작된 값 → 기본 (HTML 에 그대로 들어가지 않음)
④ 로그인 · 가입 요청 · 대시보드 · 콘솔 모두 첫 HTML 의 <html data-theme> 에 반영.
"""
from __future__ import annotations

import os
import re
import unittest
from unittest.mock import patch

from mori_soc.api.templates import (
    render_login_html,
    render_query_console_html,
    render_signup_request_html,
    render_user_dashboard_html,
)
from mori_soc.api.templates._theme import (
    DEFAULT_THEME,
    THEME_COOKIE,
    THEME_VALUES,
    normalize_theme,
    theme_from_request,
    theme_picker_html,
)

try:
    from fastapi.testclient import TestClient  # noqa: F401

    _HAVE_FASTAPI = True
except Exception:  # pragma: no cover
    _HAVE_FASTAPI = False

_HTML_THEME = re.compile(r'<html[^>]*\sdata-theme="([^"]*)"')
_EVIL = '"><script>alert(1)</script>'


class _Req:
    def __init__(self, cookies):
        self.cookies = cookies


def _theme_of(html: str) -> str:
    m = _HTML_THEME.search(html)
    assert m, "no data-theme on <html>"
    return m.group(1)


class NormalizeThemeTest(unittest.TestCase):
    def test_default_is_blue(self) -> None:
        self.assertEqual(DEFAULT_THEME, "blue")
        self.assertEqual(THEME_COOKIE, "mori_theme")

    def test_allowed_values_pass(self) -> None:
        for v in THEME_VALUES:
            self.assertEqual(normalize_theme(v), v)

    def test_unknown_or_tampered_falls_back(self) -> None:
        for v in (None, "", "green", "TEAL", " teal", _EVIL, 123, ["teal"]):
            self.assertEqual(normalize_theme(v), DEFAULT_THEME, repr(v))

    def test_from_request(self) -> None:
        self.assertEqual(theme_from_request(None), DEFAULT_THEME)
        self.assertEqual(theme_from_request(_Req({})), DEFAULT_THEME)
        self.assertEqual(theme_from_request(_Req({"mori_theme": "purple"})), "purple")
        self.assertEqual(theme_from_request(_Req({"mori_theme": _EVIL})), DEFAULT_THEME)

    def test_picker_marks_current(self) -> None:
        html = theme_picker_html("ink")
        self.assertIn('data-theme-value="ink" aria-checked="true"', html)
        self.assertIn('data-theme-value="blue" aria-checked="false"', html)
        self.assertEqual(html.count('aria-checked="true"'), 1)


class RenderThemeTest(unittest.TestCase):
    def test_every_page_renders_theme(self) -> None:
        pages = {
            "login": lambda t: render_login_html(theme=t),
            "signup": lambda t: render_signup_request_html(theme=t),
            "dashboard": lambda t: render_user_dashboard_html(theme=t),
            "console": lambda t: render_query_console_html(theme=t),
        }
        for name, render in pages.items():
            self.assertEqual(_theme_of(render("teal")), "teal", name)
            evil = render(_EVIL)
            self.assertEqual(_theme_of(evil), DEFAULT_THEME, name)
            self.assertNotIn("<script>alert(1)", evil, name)
            self.assertIn("/static/css/tokens.css", evil, name)

    def test_picker_only_on_signed_in_pages(self) -> None:
        self.assertIn('id="theme_picker"', render_user_dashboard_html())
        self.assertIn('id="theme_picker"', render_query_console_html())
        self.assertIn("/static/js/theme.js", render_user_dashboard_html())
        self.assertNotIn('id="theme_picker"', render_login_html())

    def test_no_leftover_placeholders(self) -> None:
        for html in (render_user_dashboard_html(), render_query_console_html()):
            self.assertNotIn("__THEME", html)


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi 미설치 — 런타임 쿠키 테스트 스킵")
class ThemeCookieRuntimeTest(unittest.TestCase):
    def _client(self):
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": ""}, clear=False):
            return TestClient(create_app(QueryService(InMemoryQueryStore())))

    def test_cookie_drives_first_html(self) -> None:
        c = self._client()
        for path in ("/login", "/signup-request", "/ui", "/admin"):
            r = c.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertEqual(_theme_of(r.text), DEFAULT_THEME, path)
            c.cookies.set("mori_theme", "teal")
            self.assertEqual(_theme_of(c.get(path).text), "teal", path)
            c.cookies.set("mori_theme", _EVIL)
            r = c.get(path)
            self.assertEqual(_theme_of(r.text), DEFAULT_THEME, path)
            self.assertNotIn("<script>alert(1)", r.text, path)
            c.cookies.clear()


if __name__ == "__main__":
    unittest.main()
