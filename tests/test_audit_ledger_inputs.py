"""감사 원장에 인증 전 입력이 들어가는 경로 — 행위자 위장·길이·횟수 제한.

원장은 지울 수 없다(append-only). 로그인 실패·로그아웃처럼 세션 없이 부를 수 있는 경로가
(1) 입력한 아이디를 행위자 칸에 쓰지 않고 (2) 길이 상한을 지키고 (3) 세션 없는 호출을 기록하지 않는지 본다.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
_ENV = {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_PASSWORD": "1234"}


class AuditTextTests(unittest.TestCase):
    def test_control_chars_and_cap(self) -> None:
        from mori_soc.util import audit_text
        self.assertEqual(audit_text("a\nb\tc\x00d", 64), "a b c d")       # 줄바꿈·탭·NUL → 공백
        self.assertEqual(audit_text("  admin  ", 64), "admin")
        long = audit_text("x" * 500, 64)
        self.assertEqual(len(long), 64)
        self.assertTrue(long.endswith("…"))
        self.assertEqual(audit_text(None, 64), "")
        self.assertEqual(audit_text("한글 아이디", 64), "한글 아이디")


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class LedgerInputTests(unittest.TestCase):
    def setUp(self) -> None:
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        _LOGIN_FAILURES.clear()
        self._env = patch.dict(os.environ, _ENV, clear=False)
        self._env.start()
        self.addCleanup(self._env.stop)
        self.addCleanup(_LOGIN_FAILURES.clear)

    def _client(self):
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        return TestClient(create_app(QueryService(InMemoryQueryStore())))

    def _ledger(self, c) -> list[dict]:
        """admin 으로 로그인해 원장을 읽는다(로그인 자체가 남기는 LOGIN 행 포함)."""
        self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
        return c.get("/admin/action-audit-log", params={"limit": 500}).json()["logs"]

    def test_failed_login_is_anonymous_and_names_claimed_user_in_detail(self) -> None:
        c = self._client()
        self.assertEqual(c.post("/auth/login", json={"username": "ceo", "password": "nope"}).status_code, 401)
        fails = [e for e in self._ledger(c) if e["action"] == "LOGIN_FAIL"]
        self.assertEqual(len(fails), 1)
        self.assertEqual(fails[0]["username"], "anonymous")          # 입력한 아이디는 행위자가 아니다
        self.assertIn("user=ceo", fails[0]["detail"])

    def test_lockout_row_is_anonymous(self) -> None:
        with patch.dict(os.environ, {"MORI_LOGIN_MAX_FAILURES": "2"}, clear=False):
            c = self._client()
            for _ in range(2):
                c.post("/auth/login", json={"username": "victim", "password": "x"})
            self.assertEqual(c.post("/auth/login", json={"username": "victim", "password": "x"}).status_code, 429)
            rows = [e for e in self._ledger(c) if e["action"] == "LOGIN_LOCKED"]
            self.assertEqual([e["username"] for e in rows], ["anonymous"])
            self.assertIn("user=victim", rows[0]["detail"])

    def test_overlong_username_is_rejected_without_a_row(self) -> None:
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        c = self._client()
        r = c.post("/auth/login", json={"username": "a" * 10000, "password": "x"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(_LOGIN_FAILURES, {})                        # 실패 카운터에도 남지 않는다
        self.assertEqual([e for e in self._ledger(c) if e["action"] == "LOGIN_FAIL"], [])

    def test_claimed_name_is_truncated_and_cannot_break_lines(self) -> None:
        c = self._client()
        name = "x" * 100 + "\nadmin LOGIN"
        c.post("/auth/login", json={"username": name, "password": "nope"})
        row = next(e for e in self._ledger(c) if e["action"] == "LOGIN_FAIL")
        self.assertNotIn("\n", row["detail"])
        self.assertIn("user=" + "x" * 63 + "…", row["detail"])       # 64자로 잘림
        self.assertLessEqual(len(row["detail"]), 1000)

    def test_logout_without_session_writes_nothing(self) -> None:
        c = self._client()
        c.get("/auth/logout", follow_redirects=False)                 # 세션 없음
        c.cookies.set("mori_session", "not-a-real-token")
        c.get("/auth/logout", follow_redirects=False)                 # 가짜 토큰
        c.cookies.clear()
        self.assertEqual([e for e in self._ledger(c) if e["action"] == "LOGOUT"], [])

    def test_logout_with_session_is_recorded_under_the_user(self) -> None:
        c = self._client()
        self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
        c.get("/auth/logout", follow_redirects=False)
        rows = [e for e in self._ledger(c) if e["action"] == "LOGOUT"]
        self.assertEqual([e["username"] for e in rows], ["admin"])

    def test_client_audit_endpoint_is_rate_limited(self) -> None:
        with patch.dict(os.environ, {"MORI_RATELIMIT_AUDIT_MAX": "3"}, clear=False):
            c = self._client()
            self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
            codes = [c.post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": str(i)}).status_code
                     for i in range(5)]
            self.assertEqual(codes[:3], [200, 200, 200])
            self.assertEqual(codes[3:], [429, 429])

    def test_unauthenticated_client_audit_post_is_refused(self) -> None:
        c = self._client()
        r = c.post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": "outsider"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual([e for e in self._ledger(c) if e["detail"] == "outsider"], [])

    def test_ledger_caps_long_values_from_any_caller(self) -> None:
        c = self._client()
        self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
        c.app.state.log_action("u" * 500, "CUSTOM", "d" * 5000)
        row = next(e for e in c.get("/admin/action-audit-log", params={"limit": 5}).json()["logs"]
                   if e["action"] == "CUSTOM")
        self.assertEqual(len(row["username"]), 64)
        self.assertEqual(len(row["detail"]), 1000)
        verify = c.get("/admin/audit-log/verify").json()
        self.assertTrue(verify["ok"], verify)                         # 잘린 값으로 해시가 계산돼 체인은 그대로 맞다


class LoginFailureCounterTests(unittest.TestCase):
    def setUp(self) -> None:
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        _LOGIN_FAILURES.clear()
        self.addCleanup(_LOGIN_FAILURES.clear)

    def test_checking_a_clean_user_leaves_no_key(self) -> None:
        from mori_soc.api.routes import auth
        self.assertEqual(auth._login_locked_seconds("nobody", "1.2.3.4"), 0)
        self.assertEqual(auth._LOGIN_FAILURES, {})

    def test_key_count_is_bounded(self) -> None:
        from mori_soc.api.routes import auth
        with patch.object(auth, "_LOGIN_FAILURE_KEYS_MAX", 50):
            for i in range(200):                                      # 아이디를 바꿔 가며 실패
                auth._record_login_failure(f"user{i}", "1.2.3.4")
            self.assertLessEqual(len(auth._LOGIN_FAILURES), 50)
            self.assertIn(auth._login_key("user199", "1.2.3.4"), auth._LOGIN_FAILURES)   # 최근 것은 남는다


if __name__ == "__main__":
    unittest.main()
