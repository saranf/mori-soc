"""정적 자산 주소 · 캐시 · 압축 (#redesign-georu simplify 1차).

① with_asset_versions 는 예전 정규식 치환과 결과가 같다 (빠른 구현으로 바꾼 뒤 회귀 방지)
② ?v= 가 붙은 /static 요청만 1년 immutable 캐시, ?v= 없으면 Cache-Control 없음
③ 1KB 넘는 응답은 gzip (Accept-Encoding 이 있을 때), HTML 쪽은 no-store 그대로
④ 캐시한 i18n · UI 키트 스크립트는 원래 함수 결과와 같다
"""
from __future__ import annotations

import importlib.util
import os
import re
import unittest
from unittest.mock import patch

from mori_soc.api.templates._common import (
    _asset_hash,
    _i18n_script,
    cached_i18n_script,
    cached_ui_kit_script_tag,
    with_asset_versions,
)

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None

# 예전 구현 (정규식 한 번으로 쪽 전체 치환) — 기준값
_OLD_RE = re.compile(r'(["\'])/static/([\w./-]+\.(?:css|js))\1')


def _old(html: str) -> str:
    return _OLD_RE.sub(lambda m: f"{m.group(1)}/static/{m.group(2)}?v={_asset_hash(m.group(2))}{m.group(1)}", html)


class WithAssetVersionsTest(unittest.TestCase):
    CASES = [
        "",
        "no static here",
        '<link href="/static/css/tokens.css" />',
        "<script src='/static/js/ui-kit.js'></script>",
        '<a href="/static/css/a.css\'>섞인 따옴표</a>',
        '"/static/js/a.js.map"',
        '"/static/img/logo.png"',
        '/static/css/bare.css 따옴표 없음',
        '"/static/css/x.css?v=1"',
        '"/static/css/a.css"/static/css/b.css"',     # 앞 매치의 닫는 따옴표는 다음 매치에 못 쓴다
        '"/static/css/a.css" "/static/css/b.css"',
        '"/static//static/js/x.js"',
        '"/static/"/static/js/y.js"',
        "/static/css/head.css' 맨 앞",
    ]

    def test_same_as_old_regex(self) -> None:
        for html in self.CASES:
            self.assertEqual(with_asset_versions(html), _old(html), html)

    def test_same_on_real_pages(self) -> None:
        from mori_soc.api.templates import render_login_html, render_query_console_html
        from mori_soc.api.templates.design_preview import render_design_preview_html
        from mori_soc.api.templates.error_pages import render_error_html

        # 렌더 결과는 이미 버전이 붙어 있다 — ?v= 를 지운 원문으로 두 구현을 대조
        for page in (render_login_html(), render_error_html(404, path="/x"),
                     render_design_preview_html(), render_query_console_html("/docs")):
            raw = re.sub(r"\?v=[0-9a-f]{8}|\?v=0", "", page)
            self.assertEqual(with_asset_versions(raw), _old(raw))
            self.assertEqual(with_asset_versions(raw), page)

    def test_idempotent(self) -> None:
        once = with_asset_versions('<link href="/static/css/tokens.css" />')
        self.assertEqual(with_asset_versions(once), once)


class CachedScriptsTest(unittest.TestCase):
    def test_i18n_same_as_uncached(self) -> None:
        from mori_soc.api.i18n import (
            _ADMIN_I18N,
            _DASHBOARD_I18N,
            _LOGIN_I18N,
            _SIGNUP_I18N,
        )

        for name, d in (("dashboard", _DASHBOARD_I18N), ("admin", _ADMIN_I18N),
                        ("login", _LOGIN_I18N), ("signup", _SIGNUP_I18N)):
            self.assertEqual(cached_i18n_script(name), _i18n_script(d), name)

    def test_ui_kit_same_as_uncached(self) -> None:
        from mori_soc.api._ui_kit import ui_kit_script_tag

        self.assertEqual(cached_ui_kit_script_tag(), ui_kit_script_tag())


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class StaticCacheAndGzipTest(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        env = patch.dict(os.environ, {"MORI_AUTH_ENABLED": "", "MORI_DEMO_SEED": "0"}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(create_app(QueryService(InMemoryQueryStore())))

    def test_versioned_static_is_immutable(self) -> None:
        r = self.client.get(f"/static/css/tokens.css?v={_asset_hash('css/tokens.css')}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("cache-control"), "public, max-age=31536000, immutable")

    def test_mismatched_version_is_not_immutable(self) -> None:
        # 롤링 배포 중 다른 인스턴스가 만든 해시(또는 v=0)로 옛 내용이 1년 묶이지 않게
        for v in ("abcd1234", "0"):
            r = self.client.get(f"/static/css/tokens.css?v={v}")
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("immutable", r.headers.get("cache-control", ""), v)

    def test_unversioned_static_has_no_long_cache(self) -> None:
        r = self.client.get("/static/css/tokens.css")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("immutable", r.headers.get("cache-control", ""))

    def test_static_404_unchanged(self) -> None:
        r = self.client.get("/static/css/nope.css?v=1")
        self.assertEqual(r.status_code, 404)
        self.assertNotIn("immutable", r.headers.get("cache-control", ""))

    def test_gzip_large_responses(self) -> None:
        for url in ("/ui", "/static/css/tokens.css?v=1", "/openapi.json"):
            r = self.client.get(url, headers={"accept-encoding": "gzip"})
            self.assertEqual(r.status_code, 200, url)
            self.assertEqual(r.headers.get("content-encoding"), "gzip", url)
            if url == "/ui":
                self.assertIn("<html", r.text)  # 클라이언트가 풀어서 읽는 본문은 그대로

    def test_no_gzip_without_accept_encoding_or_small(self) -> None:
        r = self.client.get("/ui", headers={"accept-encoding": "identity"})
        self.assertIsNone(r.headers.get("content-encoding"))
        small = self.client.get("/health", headers={"accept-encoding": "gzip"})
        self.assertIsNone(small.headers.get("content-encoding"))

    def test_html_pages_stay_no_store(self) -> None:
        for url in ("/ui", "/admin"):
            r = self.client.get(url, headers={"accept-encoding": "gzip"})
            self.assertIn("no-store", r.headers.get("cache-control", ""), url)
            self.assertIn('/static/css/tokens.css?v=', r.text, url)


if __name__ == "__main__":
    unittest.main()
