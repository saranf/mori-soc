"""감사(2026-12-04) RBAC·세션·폴링·OIDC 보완 회귀."""
from __future__ import annotations

import importlib.util
import os
import unittest
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "",
}


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class AuditRbacFixTests(unittest.TestCase):
    def _app(self, repo=None, **env):
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        p = patch.dict(os.environ, {**_ENV, **env}, clear=False)
        p.start()
        self.addCleanup(p.stop)
        self.repo = repo or InMemoryStateRepository()
        self.TestClient = TestClient
        return create_app(QueryService(InMemoryQueryStore()), state_repo=self.repo)

    def _login(self, app, user, pw="1234"):
        c = self.TestClient(app)
        self.assertEqual(c.post("/auth/login", json={"username": user, "password": pw}).status_code, 200, user)
        return c

    # 1
    def test_vuln_plan_requires_assets_tab(self) -> None:
        app = self._app()
        r = self._login(app, "auditor").put("/vulnerabilities/x/plan", json={"plan_target_date": "2099-01-01"})
        self.assertEqual(r.status_code, 403)
        # 자산 탭이 있으면 게이트는 통과(없는 취약점이라 404)
        self.assertEqual(self._login(app, "helpdesk").put("/vulnerabilities/x/plan", json={}).status_code, 404)

    # 2
    def test_account_approval_writes_need_admin_or_security_even_for_viewers(self) -> None:
        app = self._app()
        admin = self._login(app, "admin")
        self.assertEqual(admin.post("/accounts/view-roles", json={"roles": ["auditor"]}).status_code, 200)
        aud = self._login(app, "auditor")
        self.assertEqual(aud.get("/accounts/approvals").status_code, 200)            # 열람은 동적 목록
        self.assertEqual(aud.post("/accounts/approvals", json={"username": "u"}).status_code, 403)
        self.assertEqual(aud.delete("/accounts/approvals/x").status_code, 403)
        self.assertEqual(aud.post("/accounts/approvals/x/approve", json={}).status_code, 403)
        self.assertEqual(aud.post("/accounts/approvals/x/reject", json={}).status_code, 403)

    # 3
    def test_role_and_user_tab_permissions_survive_restart(self) -> None:
        app = self._app()
        admin = self._login(app, "admin")
        self.assertEqual(admin.post("/admin/role-permissions", json={"auditor": ["dashboard", "guides"]}).status_code, 200)
        self.assertEqual(admin.post("/admin/user-tab-permissions/helpdesk", json={"tabs": ["dashboard"]}).status_code, 200)
        self.assertEqual(admin.post("/admin/user-tab-permissions/monitor", json={"tabs": ["dashboard"]}).status_code, 200)
        self.assertEqual(admin.delete("/admin/user-tab-permissions/monitor").status_code, 200)

        app2 = self._app(repo=self.repo)                                             # 같은 저장소로 재부팅
        admin2 = self._login(app2, "admin")
        self.assertEqual(admin2.get("/admin/role-permissions").json()["permissions"]["auditor"], ["dashboard", "guides"])
        users = {u["username"]: u for u in admin2.get("/admin/user-tab-permissions").json()["users"]}
        self.assertEqual(users["helpdesk"]["user_tabs"], ["dashboard"])
        self.assertFalse(users["monitor"]["has_override"])                          # 삭제도 영속

    # 4
    def test_expired_session_rejected_on_ingest(self) -> None:
        app = self._app()
        admin = self._login(app, "admin")
        body = {"hostname": "h1", "accounts": []}
        self.assertNotIn(admin.post("/ingest/accounts", json=body).status_code, (401, 403))
        with patch("mori_soc.api.auth._session_ttls", return_value=(-1, -1)):
            self.assertEqual(admin.post("/ingest/accounts", json=body).status_code, 401)
        # 만료 세션은 폐기되어 ttl 이 돌아와도 다시 쓰이지 않는다
        self.assertEqual(admin.post("/ingest/accounts", json=body).status_code, 401)

    # 5
    def test_alerts_incidents_and_alert_queries_need_tabs(self) -> None:
        app = self._app()
        aud, hd, sec = self._login(app, "auditor"), self._login(app, "helpdesk"), self._login(app, "security")
        self.assertEqual(aud.get("/alerts").status_code, 403)
        self.assertEqual(hd.get("/incidents").status_code, 403)
        self.assertEqual(hd.get("/incidents", params={"format": "csv"}).status_code, 403)
        self.assertEqual(aud.post("/query", json={"intent": "alert_summary"}).status_code, 403)
        self.assertNotEqual(aud.post("/query", json={"intent": "offline_hosts"}).status_code, 403)
        self.assertEqual(sec.get("/alerts").status_code, 200)
        self.assertEqual(sec.get("/incidents").status_code, 200)

    # 6
    def test_assets_refresh_gated_cooled_down_and_hides_errors(self) -> None:
        from mori_soc.api.routes import assets as assets_mod

        assets_mod._last_refresh.clear()
        self.addCleanup(assets_mod._last_refresh.clear)
        app = self._app()
        self.assertEqual(self._login(app, "auditor").post("/assets/refresh", json={"source": "zabbix"}).status_code, 403)
        hd = self._login(app, "helpdesk")
        with patch("mori_soc.pollers.zabbix.ZabbixPoller.run_cycle", side_effect=RuntimeError("secret://10.0.0.5 pw")):
            r = hd.post("/assets/refresh", json={"source": "zabbix"})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["status"], "error")
            self.assertNotIn("secret", r.text)
            self.assertEqual(hd.post("/assets/refresh", json={"source": "zabbix"}).status_code, 429)

    # 7
    def test_ldap_signup_approval_admin_only_and_random_password(self) -> None:
        app = self._app(MORI_LDAP_ENABLED="1", MORI_LDAP_URL="ldap://127.0.0.1:1")
        anon = self.TestClient(app)
        anon.post("/auth/signup-request", json={"username": "newbie", "name": "N", "email": "n@x.com"})
        admin, sec = self._login(app, "admin"), self._login(app, "security")
        rid = next(x["id"] for x in admin.get("/auth/signup-requests").json()["requests"] if x["username"] == "newbie")
        with patch("mori_soc.api.routes.auth.ldap_add_user", return_value=(True, "")) as add:
            r = sec.patch(f"/auth/signup-requests/{rid}", json={"status": "approved", "role": "user"})
            self.assertEqual(r.status_code, 403)
            add.assert_not_called()
            r = admin.patch(f"/auth/signup-requests/{rid}",
                            json={"status": "approved", "role": "user", "password": "chosen-pw"})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertNotEqual(add.call_args.kwargs["password"], "chosen-pw")
            self.assertEqual(r.json()["initial_password"], add.call_args.kwargs["password"])


class OidcJwksRefetchTests(unittest.TestCase):
    def setUp(self) -> None:
        from mori_soc.api.routes import sources

        self.s = sources
        sources._OIDC_JWKS_CACHE.clear()
        sources._OIDC_JWKS_LAST_FETCH.clear()
        self.addCleanup(sources._OIDC_JWKS_CACHE.clear)
        self.addCleanup(sources._OIDC_JWKS_LAST_FETCH.clear)

    # 8
    def test_refetch_at_most_once_per_window_and_keep_cache_on_failure(self) -> None:
        calls = []

        def fetch():
            calls.append(1)
            return {"keys": [{"kid": "k1"}]}

        self.assertTrue(self.s._oidc_refresh_jwks(fetch))
        self.assertFalse(self.s._oidc_refresh_jwks(fetch))                          # 60초 안 재조회 없음
        self.assertEqual(len(calls), 1)
        self.s._OIDC_JWKS_LAST_FETCH[:] = [-1e9]                                     # 창이 지났다고 치고

        def boom():
            raise OSError("down")

        with self.assertRaises(OSError):
            self.s._oidc_refresh_jwks(boom)
        self.assertEqual(self.s._OIDC_JWKS_CACHE, {"keys": [{"kid": "k1"}]})        # 실패해도 옛 키 유지


if __name__ == "__main__":
    unittest.main()
