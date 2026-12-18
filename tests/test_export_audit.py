"""파일 내려받기 감사 기록 — 첨부 응답은 어느 경로든 원장에 EXPORT 로 남는다.

예전에는 증적 번들 zip 만 남았다. 새 내려받기 경로를 추가해도 빠지지 않게, 경로 목록을 손으로 적지 않고
앱의 GET 라우트를 돌며 "첨부를 돌려준 요청은 원장에 정확히 1건" 을 확인한다.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "", "MORI_RATELIMIT_ENABLED": "false",
}

# 원장에 남아야 하는 대표 내려받기 — 리포트(CSV·PDF) · SoA · 통제별 증적 · 계정 · 인시던트 · 자산 · 개인정보.
_EXPORTS = [
    "/compliance/reports/asset_inspection?format=csv",
    "/compliance/reports/vulnerability_assessment?format=pdf",
    "/compliance/soa.csv",
    "/compliance/soa.pdf",
    "/accounts/overview.csv",
    "/incidents?format=csv",
    "/assets?source=zabbix&format=csv",
    "/compliance/pdca/pending.csv",
    "/privacy/isms-3x-package.zip",
    "/privacy/data-flow.csv",
    "/privacy/data-flow.pdf",
]


class ExportHelperTests(unittest.TestCase):
    def test_attachment_filename(self) -> None:
        from mori_soc.api.export_audit import attachment_filename
        self.assertEqual(attachment_filename('attachment; filename="a-b.csv"'), "a-b.csv")
        self.assertEqual(attachment_filename("attachment; filename*=UTF-8''%EB%A6%AC%ED%8F%AC%ED%8A%B8.pdf"), "리포트.pdf")
        self.assertEqual(attachment_filename("attachment"), "")
        self.assertIsNone(attachment_filename("inline; filename=x.pdf"))
        self.assertIsNone(attachment_filename(""))

    def test_detail_marks_previews(self) -> None:
        from mori_soc.api.export_audit import export_detail
        self.assertEqual(export_detail("GET", "/a", "format=csv", "a.csv", False), "GET /a?format=csv → a.csv")
        self.assertEqual(export_detail("GET", "/a", "", "a.csv", True), "GET /a → a.csv [preview]")


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class ExportAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        p = patch.dict(os.environ, _ENV, clear=False)
        p.start()
        self.addCleanup(p.stop)
        self.app = create_app(QueryService(InMemoryQueryStore()), state_repo=InMemoryStateRepository())
        self.TestClient = TestClient

    def _login(self, user: str = "admin"):
        c = self.TestClient(self.app)
        self.assertEqual(c.post("/auth/login", json={"username": user, "password": "1234"}).status_code, 200)
        return c

    def _exports(self, c) -> list[dict]:
        return [e for e in c.get("/admin/action-audit-log", params={"limit": 500}).json()["logs"]
                if e["action"] == "EXPORT"]

    def test_each_download_writes_exactly_one_row_under_the_real_user(self) -> None:
        c = self._login("admin")
        for url in _EXPORTS:
            before = len(self._exports(c))
            r = c.get(url)
            self.assertEqual(r.status_code, 200, f"{url}: {r.status_code} {r.text[:200]}")
            self.assertIn("attachment", r.headers.get("content-disposition", ""), url)
            rows = self._exports(c)
            self.assertEqual(len(rows) - before, 1, url)
            self.assertEqual(rows[0]["username"], "admin", url)
            path, _, query = url.partition("?")
            self.assertIn(f"GET {path}" + (f"?{query}" if query else ""), rows[0]["detail"], url)
            self.assertIn("→ ", rows[0]["detail"], url)

    def test_preview_requests_are_marked(self) -> None:
        c = self._login("admin")
        c.get("/compliance/soa.csv", headers={"X-MORI-Preview": "1"})
        c.get("/compliance/soa.csv")
        details = [e["detail"] for e in self._exports(c)]
        self.assertEqual(sum(d.endswith("[preview]") for d in details), 1)
        self.assertEqual(len(details), 2)

    def test_json_responses_and_errors_write_nothing(self) -> None:
        c = self._login("admin")
        self.assertEqual(c.get("/compliance/reports/vulnerability_assessment").status_code, 200)   # JSON — 첨부 아님
        self.assertEqual(c.get("/compliance/reports/no-such-report?format=csv").status_code // 100, 4)
        self.assertEqual(self._exports(c), [])

    def test_evidence_bundle_is_not_logged_twice(self) -> None:
        c = self._login("admin")
        r = c.get("/controls/evidence-bundle.zip")
        self.assertEqual(r.status_code, 200, r.text[:200])
        logs = c.get("/admin/action-audit-log", params={"limit": 500}).json()["logs"]
        self.assertEqual(len([e for e in logs if e["action"] == "EVIDENCE_BUNDLE_ZIP"]), 1)
        self.assertEqual([e for e in logs if e["action"] == "EXPORT"], [])

    def test_unauthenticated_request_writes_nothing(self) -> None:
        anon = self.TestClient(self.app)
        self.assertEqual(anon.get("/compliance/soa.csv").status_code, 401)
        self.assertEqual(self._exports(self._login("admin")), [])

    def test_every_get_route_that_returns_an_attachment_is_recorded(self) -> None:
        """경로 목록을 손으로 관리하지 않는다 — 매개변수 없는 GET 라우트를 전부 불러, 첨부를 준 것은 모두 기록됐는지 본다."""
        c = self._login("admin")
        paths = sorted({r.path for r in self.app.routes
                        if "GET" in getattr(r, "methods", ()) and "{" not in r.path
                        and not r.path.startswith(("/auth/", "/login", "/static", "/docs", "/redoc", "/openapi"))})
        attachments = 0
        for path in paths:
            for suffix in ("", "?format=csv"):
                before = len(self._exports(c))
                try:
                    r = c.get(path + suffix)
                except Exception:   # noqa: BLE001 - 외부 연동이 필요한 경로는 건너뛴다
                    continue
                if r.status_code == 200 and "attachment" in r.headers.get("content-disposition", ""):
                    from mori_soc.api.export_audit import SELF_AUDITED
                    if path in SELF_AUDITED:
                        continue
                    attachments += 1
                    self.assertEqual(len(self._exports(c)) - before, 1, path + suffix)
        self.assertGreaterEqual(attachments, 8)   # 대표 경로들이 실제로 걸렸는지(0건으로 통과하는 것 방지)


if __name__ == "__main__":
    unittest.main()
