"""B12 회귀 — 관리자 대시보드 기본값·개인 설정이 재시작(앱 재생성) 후에도 유지된다."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

try:
    import fastapi  # noqa: F401
    _FASTAPI = True
except ImportError:  # pragma: no cover
    _FASTAPI = False


@unittest.skipUnless(_FASTAPI, "requires fastapi")
class PersistPrefsTests(unittest.TestCase):
    def setUp(self) -> None:
        env = patch.dict(os.environ, {
            "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
            "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100",
            "MORI_INGEST_TOKEN": "", "MORI_DATABASE_URL": ""}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        self.repo = InMemoryStateRepository()   # 재시작 사이에 남는 저장소(= DB 흉내)

    def _app(self):
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        _LOGIN_FAILURES.clear()
        app = create_app(QueryService(InMemoryQueryStore()), state_repo=self.repo)
        c = TestClient(app)
        self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
        return c

    def test_admin_and_user_prefs_survive_restart(self) -> None:
        c = self._app()
        r = c.post("/admin/dashboard/preferences", json={"user_dashboard": {"cards": {"total_hosts": True}}})
        self.assertEqual(r.status_code, 200, r.text)
        r = c.post("/dashboard/preferences", json={"user_dashboard": {"sections": {"risk_summary": True}}})
        self.assertEqual(r.status_code, 200, r.text)
        c2 = self._app()                         # 재시작
        admin = c2.get("/admin/dashboard/preferences").json()["user_dashboard"]
        self.assertTrue(admin["cards"]["total_hosts"])   # 기본값 False
        mine = c2.get("/dashboard/preferences").json()["user_dashboard"]
        self.assertTrue(mine["sections"]["risk_summary"])   # 기본값 False


if __name__ == "__main__":
    unittest.main()
