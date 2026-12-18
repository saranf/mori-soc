"""API 응답 규칙 — 모르는 형식은 400, 없는 대상(리포트 종류 · 호스트 · 통제)은 404.

예전에는 ``?format=xlsx`` 가 조용히 JSON(200)으로 내려가고, 없는 호스트의 계정 조회가 200 이었고,
카탈로그에 없는 통제 ID 로도 증적 기록(과 원장 항목)이 만들어졌다.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
NOW = datetime.now(tz=timezone.utc)

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "",
}


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class ApiContractErrorTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.models import Host, HostAlias
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        p = patch.dict(os.environ, _ENV, clear=False)
        p.start()
        self.addCleanup(p.stop)
        store = InMemoryQueryStore(
            hosts=[Host(host_id="server-rohee", hostname="rohee", status="online", last_seen_at=NOW)],
            host_aliases=[HostAlias(alias_id="a", host_id="server-rohee", source="zabbix", alias_type="host",
                                    alias_value="rohee-tech")])
        self.app = create_app(QueryService(store), state_repo=InMemoryStateRepository())
        self.c = TestClient(self.app)
        self.assertEqual(self.c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)

    # ── format ────────────────────────────────────────────────────────────────
    def test_unsupported_format_is_400_everywhere(self) -> None:
        gets = ["/compliance/reports/asset_inspection", "/assets", "/incidents", "/trivy/vulnerabilities"]
        for path in gets:
            r = self.c.get(path, params={"format": "xlsx"})
            self.assertEqual(r.status_code, 400, f"{path}: {r.status_code}")
            self.assertIn("format must be one of", r.json()["detail"], path)
        r = self.c.post("/query", params={"format": "xlsx"}, json={"intent": "top_vulnerable_hosts"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("format must be one of", r.json()["detail"])

    def test_supported_formats_still_work(self) -> None:
        self.assertEqual(self.c.get("/compliance/reports/asset_inspection").status_code, 200)
        self.assertEqual(self.c.get("/compliance/reports/asset_inspection", params={"format": "CSV"}).status_code, 200)
        self.assertEqual(self.c.get("/incidents", params={"format": "json"}).status_code, 200)

    def test_unknown_report_type_is_404(self) -> None:
        r = self.c.get("/compliance/reports/no_such_report")
        self.assertEqual(r.status_code, 404)
        self.assertIn("asset_inspection", r.json()["detail"])       # 쓸 수 있는 종류를 알려 준다

    # ── 계정: 호스트 ───────────────────────────────────────────────────────────
    def test_accounts_for_unknown_host_is_404(self) -> None:
        self.assertEqual(self.c.get("/accounts/host/zzz").status_code, 404)
        self.assertEqual(self.c.get("/accounts/host/zzz/privileged").status_code, 404)

    def test_accounts_for_known_asset_without_accounts_is_200_with_reason(self) -> None:
        for key in ("rohee", "server-rohee", "ROHEE-TECH"):          # 호스트명 · host_id · 별칭(대소문자 무관)
            r = self.c.get(f"/accounts/host/{key}")
            self.assertEqual(r.status_code, 200, key)
            self.assertEqual(r.json()["count"], 0)
            self.assertIn("unlinked_hosts", r.json())                 # 0건인 이유를 화면이 말할 수 있게
        self.assertEqual(self.c.get("/accounts/host/rohee/privileged").status_code, 200)

    def test_accounts_for_collected_host_not_in_assets_is_200(self) -> None:
        ing = self.c.post("/ingest/accounts", json={"hostname": "ubuntu", "accounts": [{"username": "root", "uid": "0"}]})
        self.assertEqual(ing.status_code, 200, ing.text)
        r = self.c.get("/accounts/host/ubuntu")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)

    # ── 통제 ───────────────────────────────────────────────────────────────────
    def test_evidence_record_for_unknown_control_is_404_and_writes_nothing(self) -> None:
        before = len(self.c.get("/admin/action-audit-log", params={"limit": 500}).json()["logs"])
        r = self.c.post("/controls/detail/9.9.9-nope/evidence-records", json={"title": "고아 증적"})
        self.assertEqual(r.status_code, 404)
        logs = self.c.get("/admin/action-audit-log", params={"limit": 500}).json()["logs"]
        self.assertEqual(len(logs), before)                          # 원장 항목도 생기지 않는다
        self.assertEqual(self.c.get("/controls/detail/9.9.9-nope/evidence-records").json()["total"], 0)

    def test_evidence_record_for_a_real_control_still_works(self) -> None:
        from mori_soc.services.control_catalog import load_catalog
        cid = load_catalog()["controls"][0]["id"]
        r = self.c.post(f"/controls/detail/{cid}/evidence-records", json={"title": "수기 증적"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["control_id"], cid)


if __name__ == "__main__":
    unittest.main()
