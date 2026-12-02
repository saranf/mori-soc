"""관리 API 서버 역할 확인(#redesign-georu 7단계 §5 — S3 · D2 · L1~L4 · B14).

auth 를 켠 앱 하나에 역할별 TestClient(쿠키 따로)를 붙여, 콘솔 화면이 허용하는 범위와
서버가 허용하는 범위가 같은지 고정한다. (auth 를 끈 데모 동작은 tests/test_api_server.py 가 본다.)
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100",
}


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class AdminRbacRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        self._env = patch.dict(os.environ, _ENV, clear=False)
        self._env.start()
        self.addCleanup(self._env.stop)
        self.app = create_app(QueryService(InMemoryQueryStore()))
        self._TestClient = TestClient
        self.c = {r: self._login(r, "1234") for r in ("admin", "security", "monitor", "auditor", "helpdesk")}
        # user 역할 계정: admin 이 가입 요청을 user 로 승인 → 받은 초기 비밀번호로 로그인
        anon = TestClient(self.app)
        anon.post("/auth/signup-request", json={"username": "plain", "name": "Plain", "email": "p@x.com"})
        rid = self._pending_id("plain")
        r = self.c["admin"].patch(f"/auth/signup-requests/{rid}", json={"status": "approved", "role": "user"})
        self.assertEqual(r.status_code, 200, r.text)
        self.c["user"] = self._login("plain", r.json()["initial_password"])

    def _login(self, username: str, password: str):
        client = self._TestClient(self.app)
        r = client.post("/auth/login", json={"username": username, "password": password})
        self.assertEqual(r.status_code, 200, f"{username}: {r.text}")
        return client

    def _pending_id(self, username: str) -> str:
        reqs = self.c["admin"].get("/auth/signup-requests").json()["requests"]
        return next(x["id"] for x in reqs if x["username"] == username and x["status"] == "pending")

    def _submit(self, username: str) -> str:
        self._TestClient(self.app).post("/auth/signup-request",
                                        json={"username": username, "name": username, "email": f"{username}@x.com"})
        return self._pending_id(username)

    # ── S3: 역할별 허용/거부 ────────────────────────────────────────────────
    def test_access_admin_apis_admin_security_only(self) -> None:
        paths = ["/admin/role-permissions", "/admin/user-tab-permissions", "/auth/signup-requests"]
        for role in ("admin", "security"):
            for p in paths:
                self.assertEqual(self.c[role].get(p).status_code, 200, f"{role} {p}")
        for role in ("user", "monitor", "auditor", "helpdesk"):
            for p in paths:
                self.assertEqual(self.c[role].get(p).status_code, 403, f"{role} {p}")

    def test_settings_apis_admin_only(self) -> None:
        paths = ["/webhooks", "/admin/dashboard/preferences", "/admin/dashboard/user-preferences"]
        for p in paths:
            self.assertEqual(self.c["admin"].get(p).status_code, 200, p)
        for role in ("security", "user", "monitor", "auditor", "helpdesk"):
            for p in paths:
                self.assertEqual(self.c[role].get(p).status_code, 403, f"{role} {p}")

    def test_write_endpoints_denied_for_non_privileged(self) -> None:
        u = self.c["user"]
        self.assertEqual(u.post("/admin/role-permissions", json={"user": ["dashboard"]}).status_code, 403)
        self.assertEqual(u.post("/admin/user-tab-permissions/plain", json={"tabs": ["dashboard"]}).status_code, 403)
        self.assertEqual(u.delete("/admin/user-tab-permissions/plain").status_code, 403)
        rid = self._submit("climber")
        r = u.patch(f"/auth/signup-requests/{rid}", json={"status": "approved", "role": "admin"})
        self.assertEqual(r.status_code, 403)           # 권한 상승 경로(S3)가 닫혔다
        self.assertEqual(self.c["monitor"].patch(f"/auth/signup-requests/{rid}", json={"status": "rejected"}).status_code, 403)
        sec = self.c["security"]
        self.assertEqual(sec.post("/webhooks", json={"url": "https://hooks.example.com/x"}).status_code, 403)
        self.assertEqual(sec.post("/admin/dashboard/preferences", json={}).status_code, 403)
        self.assertEqual(sec.delete("/admin/dashboard/user-preferences/plain").status_code, 403)

    def test_webhook_requires_https(self) -> None:
        a = self.c["admin"]
        self.assertEqual(a.post("/webhooks", json={"url": "http://10.0.0.1/hook"}).status_code, 400)
        self.assertEqual(a.post("/webhooks", json={"url": "httpx://x"}).status_code, 400)
        r = a.post("/webhooks", json={"url": "https://hooks.slack.com/services/T0/B0/x"})
        self.assertEqual(r.status_code, 200, r.text)
        wid = r.json()["id"]
        self.assertEqual(self.c["security"].delete(f"/webhooks/{wid}").status_code, 403)
        self.assertEqual(self.c["security"].post(f"/webhooks/{wid}/test").status_code, 403)
        self.assertEqual(a.delete(f"/webhooks/{wid}").status_code, 200)

    # ── D2: admin 역할 부여는 admin 만 ───────────────────────────────────────
    def test_security_cannot_grant_admin_but_can_grant_others(self) -> None:
        sec = self.c["security"]
        rid = self._submit("wannabe")
        r = sec.patch(f"/auth/signup-requests/{rid}", json={"status": "approved", "role": "admin"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self._pending_id("wannabe"), rid)   # 거부되면 요청은 그대로 대기
        r = sec.patch(f"/auth/signup-requests/{rid}", json={"status": "approved", "role": "monitor"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["role"], "monitor")
        rid2 = self._submit("boss")
        r = self.c["admin"].patch(f"/auth/signup-requests/{rid2}", json={"status": "approved", "role": "admin"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["role"], "admin")

    def test_approved_request_cannot_go_back_to_pending(self) -> None:
        rid = self._submit("oncer")
        a = self.c["admin"]
        self.assertEqual(a.patch(f"/auth/signup-requests/{rid}", json={"status": "approved"}).status_code, 200)
        self.assertEqual(a.patch(f"/auth/signup-requests/{rid}", json={"status": "pending"}).status_code, 400)

    # ── L1 · L2: 역할별 · 사용자별 탭 ─────────────────────────────────────────
    def test_role_permissions_lockout_rules(self) -> None:
        sec = self.c["security"]
        before = sec.get("/admin/role-permissions").json()["permissions"]
        self.assertEqual(sec.post("/admin/role-permissions", json={"admin": []}).status_code, 400)
        self.assertEqual(sec.post("/admin/role-permissions", json={"admin": ["dashboard"]}).status_code, 400)
        self.assertEqual(sec.post("/admin/role-permissions", json={"user": []}).status_code, 400)
        self.assertEqual(sec.post("/admin/role-permissions", json={"user": ["nope"]}).status_code, 400)
        self.assertEqual(sec.post("/admin/role-permissions", json={"ghost": ["dashboard"]}).status_code, 400)
        # 하나라도 틀리면 아무것도 바뀌지 않는다
        r = sec.post("/admin/role-permissions", json={"monitor": ["dashboard"], "user": []})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(sec.get("/admin/role-permissions").json()["permissions"], before)
        # 정상 저장(화면이 보내는 모양: admin 을 뺀 5개 역할)
        body = {k: v for k, v in before.items() if k != "admin"}
        body["user"] = ["dashboard", "guides"]
        r = sec.post("/admin/role-permissions", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["permissions"]["user"], ["dashboard", "guides"])
        self.assertEqual(r.json()["permissions"]["admin"], before["admin"])

    def test_user_tab_permissions_reject_empty(self) -> None:
        sec = self.c["security"]
        self.assertEqual(sec.post("/admin/user-tab-permissions/plain", json={"tabs": []}).status_code, 400)
        self.assertEqual(sec.post("/admin/user-tab-permissions/plain", json={"tabs": ["bogus"]}).status_code, 400)
        r = sec.post("/admin/user-tab-permissions/plain", json={"tabs": ["dashboard"]})
        self.assertEqual(r.status_code, 200, r.text)

    # ── B14: 감사 로그의 실제 행위자 ─────────────────────────────────────────
    def test_audit_log_records_actual_actor(self) -> None:
        sec = self.c["security"]
        self.assertEqual(sec.post("/admin/user-tab-permissions/plain", json={"tabs": ["dashboard"]}).status_code, 200)
        self.assertEqual(sec.delete("/admin/user-tab-permissions/plain").status_code, 200)
        perms = sec.get("/admin/role-permissions").json()["permissions"]
        self.assertEqual(sec.post("/admin/role-permissions", json={"user": perms["user"]}).status_code, 200)
        logs = self.c["admin"].get("/admin/action-audit-log", params={"limit": 50}).json()["logs"]
        by_action = {}
        for e in logs:
            by_action.setdefault(e["action"], e)
        for action in ("USER_TAB_PERM_SET", "USER_TAB_PERM_RESET", "ROLE_PERM_SET"):
            self.assertIn(action, by_action, action)
            self.assertEqual(by_action[action]["username"], "security", action)

    # ── L3 · L4: LDAP 본인 · 내장 계정 ───────────────────────────────────────
    def test_ldap_guards_self_and_builtin(self) -> None:
        a = self.c["admin"]
        # L3 본인(admin) — 내장 계정이기도 하지만 본인 검사가 먼저
        self.assertEqual(a.post("/admin/ldap/users/admin/role", json={"role": "user"}).status_code, 400)
        self.assertEqual(a.delete("/admin/ldap/users/admin").status_code, 400)
        # L4 내장 계정(비밀번호가 있는 로컬 계정)
        self.assertEqual(a.post("/admin/ldap/users/security/role", json={"role": "user"}).status_code, 409)
        self.assertEqual(a.delete("/admin/ldap/users/monitor").status_code, 409)
        self.assertEqual(a.post("/admin/ldap/users", json={"uid": "auditor", "password": "x"}).status_code, 409)
        # 그 밖은 LDAP 꺼짐(409 LDAP 비활성)까지 간다 — 가드가 다른 uid 를 막지 않는다
        r = a.post("/admin/ldap/users/someone/role", json={"role": "user"})
        self.assertEqual(r.status_code, 409)
        self.assertIn("LDAP", r.json().get("detail", ""))
        # security 는 LDAP 관리 자체가 403
        self.assertEqual(self.c["security"].get("/admin/ldap/status").status_code, 403)

    def test_account_view_roles_always_keep_admin(self) -> None:
        a = self.c["admin"]
        r = a.post("/accounts/view-roles", json={"roles": ["security"]})
        self.assertIn(r.status_code, (200, 201), r.text)
        self.assertIn("admin", a.get("/accounts/view-roles").json()["roles"])
        self.assertEqual(self.c["security"].get("/accounts/view-roles").status_code, 403)
        self.assertEqual(self.c["security"].get("/accounts/collection").status_code, 403)


    # 감사 로그 읽기 = admin·security·auditor, 쓰기(탭 전환 기록)는 로그인 사용자 — 행위자가 실제 사용자로 남는다

    def test_audit_log_read_roles(self) -> None:
        for path in ("/admin/action-audit-log", "/admin/audit-log"):
            for role in ("admin", "security", "auditor"):
                self.assertEqual(self.c[role].get(path).status_code, 200, f"{role} {path}")
            for role in ("monitor", "helpdesk", "user"):
                self.assertEqual(self.c[role].get(path).status_code, 403, f"{role} {path}")

    def test_action_record_keeps_real_actor(self) -> None:
        self.c["monitor"].post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": "actor-probe-xyz"})
        logs = self.c["admin"].get("/admin/action-audit-log", params={"limit": 50}).json()["logs"]
        hit = [e for e in logs if e.get("detail") == "actor-probe-xyz"]
        self.assertTrue(hit)
        self.assertNotEqual(hit[0]["username"], "anonymous")

    def test_security_cannot_override_admin_user_tabs(self) -> None:
        # security 가 admin 계정의 개별 탭을 줄여 admin 을 잠글 수 없다 (admin 대상은 admin 만)
        sec, adm = self.c["security"], self.c["admin"]
        self.assertEqual(sec.post("/admin/user-tab-permissions/admin", json={"tabs": ["guides"]}).status_code, 403)
        self.assertEqual(sec.delete("/admin/user-tab-permissions/admin").status_code, 403)
        self.assertEqual(sec.post("/admin/user-tab-permissions/monitor", json={"tabs": ["guides"]}).status_code, 200)
        self.assertEqual(adm.post("/admin/user-tab-permissions/admin", json={"tabs": ["dashboard", "guides"]}).status_code, 200)
        self.assertEqual(adm.delete("/admin/user-tab-permissions/admin").status_code, 200)


if __name__ == "__main__":
    unittest.main()
