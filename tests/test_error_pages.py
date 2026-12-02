"""오류 쪽(HTML) · 로그인 리다이렉트 · next 검증.

① 브라우저 화면 이동(GET + Accept: text/html)만 HTML 오류 쪽 — 403 · 404 · 500 · 그 밖
② fetch/XHR · 기본 Accept(*/*) · GET 이 아닌 요청은 기존 JSON 본문 · 상태코드 그대로
③ 미인증 화면 이동 → /login?next=<경로+쿼리>, XHR 은 기존 401 JSON
④ next 는 같은 사이트 경로만 (오픈 리다이렉트 · 스크립트 삽입 차단)
"""
from __future__ import annotations

import os
import re
import unittest
from unittest.mock import patch

from mori_soc.api.errors import safe_next_path, wants_html
from mori_soc.api.templates.auth_pages import render_login_html
from mori_soc.api.templates.error_pages import ERROR_I18N, render_error_html

try:
    from fastapi.testclient import TestClient  # noqa: F401

    _HAVE_FASTAPI = True
except Exception:  # pragma: no cover
    _HAVE_FASTAPI = False

_HANGUL = re.compile(r"[\u3131-\u318E\uAC00-\uD7A3]")
_HTML = {"accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
_SECRET = "boom-secret-7f3a"
_JSON_404 = {"detail": "Not Found", "code": "not_found", "retryable": False}
_JSON_403 = {"detail": "관리자만 볼 수 있습니다", "code": "forbidden", "retryable": False}
_JSON_401 = {"detail": "Unauthorized. Please login at /login", "code": "auth_required", "retryable": False}


class _Req:
    def __init__(self, method="GET", headers=None):
        self.method = method
        self.headers = headers or {}


class ErrorI18nTest(unittest.TestCase):
    def test_ko_en_same_keys(self) -> None:
        self.assertEqual(set(ERROR_I18N["ko"]), set(ERROR_I18N["en"]))

    def test_en_has_no_hangul(self) -> None:
        for key, value in ERROR_I18N["en"].items():
            self.assertIsNone(_HANGUL.search(value), f"{key}: en 값에 한글")


class RenderErrorHtmlTest(unittest.TestCase):
    def test_kinds(self) -> None:
        ko = ERROR_I18N["ko"]
        for status, key in ((401, "401"), (403, "403"), (404, "404"), (500, "500"), (418, "4xx"), (503, "5xx")):
            page = render_error_html(status, theme="teal", path="/ui/x")
            self.assertIn('data-theme="teal"', page)
            self.assertIn(f'data-status="{status}"', page)
            self.assertIn(ko[f"err.{key}.title"], page)
            self.assertIn(f'data-i18n="err.{key}.title"', page)
            self.assertIn("/static/css/error.css?v=", page)
            self.assertIn('role="alert"' if status >= 500 else 'role="status"', page)

    def test_tampered_theme_falls_back(self) -> None:
        page = render_error_html(404, theme='"><script>alert(1)</script>')
        self.assertIn('data-theme="blue"', page)
        self.assertNotIn("<script>alert(1)", page)

    def test_path_and_detail_escaped(self) -> None:
        page = render_error_html(403, theme="blue", detail="<img src=x onerror=1>", path='/a"><script>alert(1)</script>')
        self.assertNotIn("<script>alert(1)", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;alert(1)", page)
        self.assertIn("&lt;img src=x", page)

    def test_5xx_hides_detail_and_path(self) -> None:
        page = render_error_html(500, theme="blue", detail=_SECRET, path="/ui/secret-path")
        self.assertNotIn(_SECRET, page)
        self.assertNotIn("/ui/secret-path", page)

    def test_default_phrase_not_shown_as_reason(self) -> None:
        self.assertNotIn("err.row.reason\">", render_error_html(404, detail="Not Found", path="/x"))
        self.assertIn("err.row.reason\">", render_error_html(404, detail="자산이 없습니다", path="/x"))

    def test_401_login_link_keeps_safe_next_only(self) -> None:
        self.assertIn('href="/login?next=%2Fui%2Fx"', render_error_html(401, path="/ui/x"))
        self.assertIn('href="/login?next=%2Fui"', render_error_html(401, path="//evil.com"))

    def test_no_inline_colour_in_card(self) -> None:
        page = render_error_html(404, path="/x")
        card = page.split('<div class="err-full">', 1)[1].split("<script>", 1)[0]
        self.assertNotIn("style=", card)


class WantsHtmlTest(unittest.TestCase):
    def test_matrix(self) -> None:
        self.assertTrue(wants_html(_Req("GET", _HTML)))
        self.assertTrue(wants_html(_Req("HEAD", _HTML)))
        self.assertTrue(wants_html(_Req("GET", {**_HTML, "sec-fetch-mode": "navigate"})))
        self.assertFalse(wants_html(_Req("POST", _HTML)))
        self.assertFalse(wants_html(_Req("GET", {"accept": "*/*"})))
        self.assertFalse(wants_html(_Req("GET", {"accept": "application/json"})))
        self.assertFalse(wants_html(_Req("GET", {})))
        self.assertFalse(wants_html(_Req("GET", {**_HTML, "x-requested-with": "XMLHttpRequest"})))
        self.assertFalse(wants_html(_Req("GET", {**_HTML, "sec-fetch-mode": "cors"})))
        self.assertFalse(wants_html(object()))


class SafeNextTest(unittest.TestCase):
    def test_allowed(self) -> None:
        for v in ("/ui", "/admin", "/ui?tab=assets&q=1", "/ui#x", "/"):
            self.assertEqual(safe_next_path(v), v)

    def test_rejected(self) -> None:
        for v in ("//evil.com", "/\\evil.com", "\\\\evil.com", "https://evil.com", "http:evil.com",
                  "javascript:alert(1)", "evil.com", "", None, 123, "/a\\b", "/\t/evil.com", "/\n/evil.com",
                  " /ui", "/" + "a" * 3000):
            self.assertEqual(safe_next_path(v), "/ui", repr(v))

    def test_login_script_cannot_be_broken_out_of(self) -> None:
        page = render_login_html(next_url="/</script><script>alert(1)</script>")
        self.assertNotIn("</script><script>alert(1)", page)
        self.assertIn("\\u003c/script>", page)


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi 미설치 — 런타임 오류 쪽 테스트 스킵")
class ErrorResponsesTest(unittest.TestCase):
    """인증 끔 — 핸들러가 내는 404 · 403 · 422 · 500."""

    def setUp(self) -> None:
        from fastapi import HTTPException
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": ""}, clear=False):
            app = create_app(QueryService(InMemoryQueryStore()))

        @app.get("/_t/forbidden")
        def _forbidden() -> None:
            raise HTTPException(status_code=403, detail=_JSON_403["detail"])

        @app.post("/_t/forbidden")
        def _forbidden_post() -> None:
            raise HTTPException(status_code=403, detail=_JSON_403["detail"])

        @app.get("/_t/boom")
        def _boom() -> None:
            raise RuntimeError(_SECRET)

        @app.get("/_t/http500")
        def _http500() -> None:
            raise HTTPException(status_code=500, detail=_SECRET)

        @app.get("/_t/num")
        def _num(n: int) -> dict:
            return {"n": n}

        self.client = TestClient(app, raise_server_exceptions=False)

    # ── 404 ──
    def test_404_html_for_navigation(self) -> None:
        self.client.cookies.set("mori_theme", "purple")
        r = self.client.get("/no/such/page", headers=_HTML)
        self.assertEqual(r.status_code, 404)
        self.assertTrue(r.headers["content-type"].startswith("text/html"))
        self.assertIn(ERROR_I18N["ko"]["err.404.title"], r.text)
        self.assertIn('data-theme="purple"', r.text)
        self.assertIn("/no/such/page", r.text)
        self.assertIn('href="/ui"', r.text)

    def test_404_path_is_escaped(self) -> None:
        r = self.client.get("/nope/<script>alert(1)</script>", headers=_HTML)
        self.assertEqual(r.status_code, 404)
        self.assertNotIn("<script>alert(1)", r.text)
        self.assertIn("&lt;script&gt;alert(1)", r.text)

    def test_404_json_unchanged(self) -> None:
        for headers in ({}, {"accept": "application/json"}, {**_HTML, "x-requested-with": "XMLHttpRequest"},
                        {**_HTML, "sec-fetch-mode": "cors"}):
            r = self.client.get("/no/such/page", headers=headers)
            self.assertEqual(r.status_code, 404)
            self.assertEqual(r.json(), _JSON_404)

    def test_non_get_keeps_json(self) -> None:
        r = self.client.post("/no/such/page", headers=_HTML)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json(), _JSON_404)
        r = self.client.post("/_t/forbidden", headers=_HTML)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json(), _JSON_403)

    # ── 403 ──
    def test_403_html_vs_json(self) -> None:
        r = self.client.get("/_t/forbidden", headers=_HTML)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(r.headers["content-type"].startswith("text/html"))
        self.assertIn(ERROR_I18N["ko"]["err.403.title"], r.text)
        self.assertIn(_JSON_403["detail"], r.text)  # 핸들러가 적은 사유는 보인다
        r = self.client.get("/_t/forbidden")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json(), _JSON_403)

    # ── 500 ──
    def test_500_html_hides_exception(self) -> None:
        for path in ("/_t/boom", "/_t/http500"):
            r = self.client.get(path, headers=_HTML)
            self.assertEqual(r.status_code, 500)
            self.assertTrue(r.headers["content-type"].startswith("text/html"))
            self.assertIn(ERROR_I18N["ko"]["err.500.title"], r.text)
            self.assertNotIn(_SECRET, r.text)
            self.assertNotIn("RuntimeError", r.text)
            self.assertNotIn("Traceback", r.text)

    def test_500_non_html_unchanged(self) -> None:
        r = self.client.get("/_t/boom")
        self.assertEqual(r.status_code, 500)
        self.assertEqual(r.text, "Internal Server Error")
        r = self.client.get("/_t/http500")
        self.assertEqual(r.status_code, 500)
        self.assertEqual(r.json(), {"detail": _SECRET, "code": "internal_error", "retryable": True})

    # ── 그 밖 (422) ──
    def test_422_generic_html_vs_default_json(self) -> None:
        r = self.client.get("/_t/num?n=abc", headers=_HTML)
        self.assertEqual(r.status_code, 422)
        self.assertIn(ERROR_I18N["ko"]["err.4xx.title"], r.text)
        r = self.client.get("/_t/num?n=abc")
        self.assertEqual(r.status_code, 422)
        self.assertIsInstance(r.json()["detail"], list)  # FastAPI 기본 본문 그대로

    # ── 로그인 쪽 next ──
    def test_login_next_open_redirect_rejected(self) -> None:
        for bad in ("//evil.com", "/\\evil.com", "https://evil.com", "javascript:alert(1)"):
            r = self.client.get("/login", params={"next": bad})
            self.assertEqual(r.status_code, 200)
            self.assertIn('const rawNext = "/ui";', r.text, bad)
            self.assertNotIn("evil.com", r.text)
        r = self.client.get("/login", params={"next": "/admin?tab=users"})
        self.assertIn('const rawNext = "/admin?tab=users";', r.text)


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi 미설치 — 런타임 오류 쪽 테스트 스킵")
class UnauthenticatedRedirectTest(unittest.TestCase):
    """인증 켬 — 세션 없는 요청."""

    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "1"}, clear=False):
            app = create_app(QueryService(InMemoryQueryStore()))
        self.client = TestClient(app, follow_redirects=False)

    def test_html_navigation_redirects_to_login(self) -> None:
        r = self.client.get("/ui", headers=_HTML)
        self.assertIn(r.status_code, (302, 307))
        self.assertEqual(r.headers["location"], "/login?next=%2Fui")
        r = self.client.get("/admin?tab=users&q=a b", headers=_HTML)
        self.assertEqual(r.headers["location"], "/login?next=%2Fadmin%3Ftab%3Dusers%26q%3Da%2520b")

    def test_unsafe_path_never_becomes_next(self) -> None:
        r = self.client.get("http://testserver//evil.com", headers=_HTML)
        self.assertIn(r.status_code, (302, 307))
        self.assertEqual(r.headers["location"], "/login?next=%2Fui")

    def test_xhr_and_non_get_keep_json_401(self) -> None:
        cases = (
            ("GET", {}), ("GET", {"accept": "application/json"}),
            ("GET", {**_HTML, "x-requested-with": "XMLHttpRequest"}),
            ("GET", {**_HTML, "sec-fetch-mode": "cors"}),
            ("POST", _HTML), ("DELETE", _HTML),
        )
        for method, headers in cases:
            r = self.client.request(method, "/ui", headers=headers)
            self.assertEqual(r.status_code, 401, (method, headers))
            self.assertEqual(r.json(), _JSON_401)
            self.assertEqual(r.headers["content-type"], "application/json")

    def test_login_page_stays_public(self) -> None:
        r = self.client.get("/login?next=%2Fui", headers=_HTML)
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
