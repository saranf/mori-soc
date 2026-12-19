"""보안 보완 회귀 — 보안 헤더 · 로컬 계정 해시/영속 · 운영 모드 API 문서/지표 · CSRF null · 웹훅 사설 주소."""
from __future__ import annotations

import importlib.util
import os
import unittest
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100", "MORI_PUBLIC_URL": "", "MORI_METRICS_TOKEN": "",
    "MORI_WEBHOOK_ALLOWED_HOSTS": "",
}


class PasswordHashTests(unittest.TestCase):
    def test_scrypt_roundtrip_and_salted(self) -> None:
        from mori_soc.api.auth import check_password, hash_password
        a, b = hash_password("s3cret"), hash_password("s3cret")
        self.assertTrue(a.startswith("scrypt$"))
        self.assertNotEqual(a, b)                      # 소금이 달라 같은 비밀번호도 다른 해시
        self.assertTrue(check_password(a, "s3cret"))
        self.assertFalse(check_password(a, "wrong"))
        self.assertFalse(check_password("scrypt$zz$zz", "x"))   # 깨진 값은 예외 없이 거부
        self.assertTrue(check_password("plain", "plain"))      # env 로 받은 admin · 데모 계정


class WebhookUrlTests(unittest.TestCase):
    def test_private_and_special_addresses_blocked(self) -> None:
        from mori_soc.api.payloads import _send_slack_message, webhook_url_problem
        for url in ("https://127.0.0.1/x", "https://10.0.0.5/x", "https://192.168.1.1/x",
                    "https://169.254.169.254/latest", "https://[::1]/x", "https://[::ffff:127.0.0.1]/x",
                    "https://localhost/x", "http://hooks.slack.com/x", "https:///x"):
            self.assertTrue(webhook_url_problem(url), url)
        ok, err = _send_slack_message("https://127.0.0.1/hook", "t")   # 보낼 때도 막힌다(연결 시도 없음)
        self.assertFalse(ok)
        self.assertIn("non-public", err)

    def test_public_address_and_explicit_internal_host_allowed(self) -> None:
        from mori_soc.api.payloads import webhook_url_problem
        self.assertEqual(webhook_url_problem("https://8.8.8.8/hook"), "")
        with patch.dict(os.environ, {"MORI_WEBHOOK_ALLOWED_HOSTS": "mattermost.corp.local, 10.0.0.5"}):
            self.assertEqual(webhook_url_problem("https://10.0.0.5/hooks/x"), "")
            self.assertEqual(webhook_url_problem("https://Mattermost.corp.local/hooks/x"), "")


class OriginTests(unittest.TestCase):
    def test_null_or_unparsable_origin_is_cross_origin(self) -> None:
        from mori_soc.api.auth import _origin_allowed
        self.assertFalse(_origin_allowed("null", "mori.local"))
        self.assertFalse(_origin_allowed("garbage", "mori.local"))
        self.assertTrue(_origin_allowed("https://mori.local", "mori.local"))


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class AppSecurityTests(unittest.TestCase):
    def _app(self, **env):
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        p = patch.dict(os.environ, {**_ENV, **env}, clear=False)
        p.start()
        self.addCleanup(p.stop)
        self.repo = getattr(self, "repo", None) or InMemoryStateRepository()
        app = create_app(QueryService(InMemoryQueryStore()), state_repo=self.repo)
        return app, TestClient

    def _login(self, app, TestClient, user="admin", pw="1234"):
        c = TestClient(app)
        self.assertEqual(c.post("/auth/login", json={"username": user, "password": pw}).status_code, 200)
        return c

    def test_security_headers_on_pages_and_auth_errors(self) -> None:
        app, TC = self._app()
        anon = TC(app)
        for r in (anon.get("/login"), anon.get("/alerts")):   # 200 화면 · 미들웨어 401 모두
            self.assertIn("frame-ancestors 'none'", r.headers.get("content-security-policy", ""))
            self.assertEqual(r.headers.get("x-frame-options"), "DENY")
            self.assertEqual(r.headers.get("x-content-type-options"), "nosniff")
            self.assertEqual(r.headers.get("referrer-policy"), "strict-origin-when-cross-origin")
            self.assertNotIn("strict-transport-security", r.headers)   # http 데모엔 HSTS 없음
        self.assertIn("max-age=", anon.get("/login", headers={"x-forwarded-proto": "https"})
                      .headers.get("strict-transport-security", ""))

    def test_csrf_null_origin_blocked(self) -> None:
        app, TC = self._app()
        c = self._login(app, TC)
        r = c.post("/webhooks", json={"url": "https://8.8.8.8/x"}, headers={"origin": "null"})
        self.assertEqual(r.status_code, 403)
        self.assertIn("CSRF", r.text)

    def test_webhook_registration_rejects_internal_address(self) -> None:
        app, TC = self._app()
        c = self._login(app, TC)
        r = c.post("/webhooks", json={"url": "https://169.254.169.254/latest/meta-data"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("non-public", r.json()["detail"])

    def test_docs_and_metrics_public_in_demo_private_in_production(self) -> None:
        app, TC = self._app()
        anon = TC(app)
        self.assertEqual(anon.get("/openapi.json").status_code, 200)
        self.assertEqual(anon.get("/metrics").status_code, 200)

        app, TC = self._app(MORI_DEMO_MODE="false", MORI_ADMIN_PASSWORD="a-strong-admin-pw-for-tests",
                            MORI_METRICS_TOKEN="m-token", MORI_BIND_ADDR="127.0.0.1")
        anon = TC(app)
        for path in ("/openapi.json", "/docs", "/redoc", "/metrics"):
            self.assertIn(anon.get(path).status_code, (401, 302), path)
        self.assertEqual(anon.get("/metrics", headers={"authorization": "Bearer m-token"}).status_code, 200)
        self.assertEqual(anon.get("/metrics", headers={"authorization": "Bearer nope"}).status_code, 401)
        self.assertEqual(anon.get("/health/live").status_code, 200)      # 프로브는 그대로 공개
        admin = self._login(app, TC, pw="a-strong-admin-pw-for-tests")
        self.assertEqual(admin.get("/openapi.json").status_code, 200)

    def test_signup_local_account_hashed_and_survives_restart(self) -> None:
        app, TC = self._app()
        admin = self._login(app, TC)
        TC(app).post("/auth/signup-request", json={"username": "kim", "name": "Kim", "email": "k@x.com"})
        rid = next(x["id"] for x in admin.get("/auth/signup-requests").json()["requests"] if x["username"] == "kim")
        pw = admin.patch(f"/auth/signup-requests/{rid}", json={"status": "approved", "role": "monitor"}).json()["initial_password"]
        stored = self.repo.load_settings().get("localacct:kim", "")
        self.assertIn("scrypt$", stored)
        self.assertNotIn(pw, stored)                     # 평문은 어디에도 저장되지 않는다

        app2, TC2 = self._app()                          # 같은 저장소로 재시작
        kim = self._login(app2, TC2, "kim", pw)
        self.assertEqual(kim.get("/auth/me").json()["role"], "monitor")
        self.assertEqual(TC2(app2).post("/auth/login", json={"username": "kim", "password": "x"}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
