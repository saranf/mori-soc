"""B15·B21 회귀 — 문서 포털 미설정이면 링크 숨김(운영), Zabbix 가이드는 버전 변수·7.x 메뉴."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from mori_soc.api.templates._common import docs_portal_default


class DocsPortalTests(unittest.TestCase):
    def test_default_empty_in_production_localhost_in_demo(self) -> None:
        with mock.patch.dict(os.environ, {"MORI_DOCS_PORTAL_URL": "", "MORI_DEMO_MODE": "false", "MORI_PROFILE": ""}):
            self.assertEqual(docs_portal_default(), "")
        with mock.patch.dict(os.environ, {"MORI_DOCS_PORTAL_URL": "", "MORI_DEMO_MODE": "", "MORI_PROFILE": ""}):
            self.assertEqual(docs_portal_default(), "http://localhost:37854/")
        with mock.patch.dict(os.environ, {"MORI_DOCS_PORTAL_URL": "https://docs.example.com", "MORI_DEMO_MODE": "false"}):
            self.assertEqual(docs_portal_default(), "https://docs.example.com")

    def test_empty_docs_url_hides_links(self) -> None:
        from mori_soc.api.templates import (
            render_query_console_html,
            render_user_dashboard_html,
        )
        dash = render_user_dashboard_html(docs_url="")
        self.assertNotIn("menu-docs-link", dash)
        self.assertNotIn("portal-link", dash)
        self.assertIn("menu-docs-link", render_user_dashboard_html(docs_url="https://docs.example.com"))
        con = render_query_console_html(docs_url="")
        self.assertNotIn('data-i18n="admin.links.docs"', con)
        self.assertNotIn("__ADMIN_DOCS_ITEM__", con)
        self.assertIn('data-i18n="admin.links.docs"', render_query_console_html(docs_url="https://docs.example.com"))


class ZabbixGuideTests(unittest.TestCase):
    def test_guide_uses_versioned_repo_and_7x_menu(self) -> None:
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "mori_soc", "api", "server.py"), encoding="utf-8").read()
        self.assertNotIn("zabbix-release_6.4-1+ubuntu22.04", src)
        self.assertIn("/release/ubuntu/pool/main/z/zabbix-release/zabbix-release_latest_${ZBX_VER}", src)
        self.assertIn("Data collection → Hosts", src)


if __name__ == "__main__":
    unittest.main()
