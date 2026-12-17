"""B7·B8 회귀 — 심사 준비 진행도 판정은 서버(/onboarding/readiness), 담당자는 수집된 전체 자산 기준."""
from __future__ import annotations

import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from mori_soc.api.payloads import hosts_without_owner
from mori_soc.models import Host
from mori_soc.services.query_service import InMemoryQueryStore

try:
    import fastapi  # noqa: F401
    _FASTAPI = True
except ImportError:  # pragma: no cover
    _FASTAPI = False

NOW = datetime.now(tz=timezone.utc)
HOSTS = [Host(host_id="h1", hostname="rohee", status="online", last_seen_at=NOW),
         Host(host_id="h2", hostname="zbx", status="offline", last_seen_at=NOW),
         Host(host_id="h3", hostname="php:8.3-apache", status="unknown", last_seen_at=NOW)]   # 스캔 대상 이미지


class HelperTests(unittest.TestCase):
    def test_counts_collected_assets_not_registered_ones(self) -> None:
        store = InMemoryQueryStore(hosts=HOSTS)
        self.assertEqual(hosts_without_owner(store, {}), ["rohee", "zbx"])               # 이미지 제외
        self.assertEqual(hosts_without_owner(store, {"rohee": {"owner": "kim"}}), ["zbx"])
        self.assertEqual(hosts_without_owner(store, {"rohee": {"owner": " "}}), ["rohee", "zbx"])


@unittest.skipUnless(_FASTAPI, "requires fastapi")
class RouteTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import QueryService
        _LOGIN_FAILURES.clear()
        env = patch.dict(os.environ, {
            "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
            "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100",
            "MORI_INGEST_TOKEN": "", "MORI_DATABASE_URL": ""}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        self.c = TestClient(create_app(QueryService(InMemoryQueryStore(hosts=HOSTS))))
        self.assertEqual(self.c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)

    def test_readiness_owner_step_uses_real_owners(self) -> None:
        d = self.c.get("/onboarding/readiness").json()
        self.assertEqual([s["id"] for s in d["steps"]], ["sources", "owners", "controls", "gaps", "report"])
        owners = next(s for s in d["steps"] if s["id"] == "owners")
        self.assertFalse(owners["done"])
        self.assertEqual(owners["count"], 2)                 # 예전 판정(소스 미매핑 0)이면 '완료'였다
        self.assertEqual(d["total"], 5)
        r = self.c.post("/assets/owners", json={"hostname": "rohee", "owner": "kim"})
        self.assertIn(r.status_code, (200, 201), r.text)
        owners = next(s for s in self.c.get("/onboarding/readiness").json()["steps"] if s["id"] == "owners")
        self.assertEqual(owners["count"], 1)

    def test_scope_coverage_counts_all_assets_without_owner(self) -> None:
        self.assertEqual(self.c.get("/assets/scope-coverage").json()["assets_without_owner"], 2)


if __name__ == "__main__":
    unittest.main()
