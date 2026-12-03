"""전체 점검(2026-12) 수정 회귀 테스트 — 보안·해시체인·수집 정합성."""
from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from mori_soc.api.auth import (
    AuthConfig,
    default_local_users,
    ldap_uid_ok,
    verify_credentials,
)
from mori_soc.api.ratelimit import _client_ip
from mori_soc.api.session_store import PersistentSessionDict
from mori_soc.collectors import TrivyCollector, ZabbixEventCollector
from mori_soc.repositories import InMemoryRepository
from mori_soc.repositories.state_postgres import _utc_z
from mori_soc.services import CollectorIngestionService, EnvelopeEntityMapper
from mori_soc.services.control_governance import replay_history
from mori_soc.services.evidence_bundle import (
    build_signed_manifest,
    verify_signed_manifest,
)


class AuthFixes(unittest.TestCase):
    def test_demo_role_accounts_only_in_demo_mode(self) -> None:
        self.assertEqual(set(default_local_users("admin", "S3cure!", include_demo=False)), {"admin"})
        self.assertIn("security", default_local_users("admin", "S3cure!"))

    def test_ldap_uid_rejects_filter_and_dn_metachars(self) -> None:
        for bad in ("ali*", "a)(uid=*", "x,ou=admins", "a=b", "", "a\\2a"):
            self.assertFalse(ldap_uid_ok(bad), bad)
        self.assertTrue(ldap_uid_ok("alice.kim-01"))

    def test_empty_password_entry_never_authenticates(self) -> None:
        cfg = AuthConfig("", "", "", "", "uid", False, "admin", "pw", True)
        users = {"ldapuser": {"password": "", "role": "admin"}}  # LDAP 역할 오버라이드 항목
        self.assertFalse(verify_credentials("ldapuser", "", cfg, users))

    def test_client_ip_ignores_spoofable_forwarded_for(self) -> None:
        req = SimpleNamespace(headers={"x-forwarded-for": "6.6.6.6"}, client=SimpleNamespace(host="10.0.0.5"))
        self.assertEqual(_client_ip(req), "10.0.0.5")


class _Repo:
    def __init__(self) -> None:
        self.store: dict = {}

    def load_sessions(self):
        return dict(self.store)

    def load_session(self, token):
        return self.store.get(token)

    def save_session(self, token, record):
        self.store[token] = dict(record)

    def delete_session(self, token):
        self.store.pop(token, None)

    def delete_user_sessions(self, username):
        for t in [t for t, r in self.store.items() if r.get("username") == username]:
            self.store.pop(t)


class SharedSessionFixes(unittest.TestCase):
    @patch("mori_soc.api.session_store._RECHECK_SECONDS", 0)
    def test_db_is_authoritative_across_instances(self) -> None:
        repo = _Repo()
        a, b = PersistentSessionDict(repo), PersistentSessionDict(repo)
        a["t1"] = {"username": "u", "role": "admin"}
        self.assertIn("t1", b)                       # 다른 인스턴스 로그인 인식
        a.pop("t1", None)
        self.assertNotIn("t1", b)                    # 다른 인스턴스 로그아웃 즉시 반영
        self.assertIsNone(b.get("t1"))

    def test_db_recheck_is_cached_within_a_request_burst(self) -> None:
        repo = _Repo()
        loads: list[str] = []
        orig = repo.load_session
        repo.load_session = lambda t: (loads.append(t), orig(t))[1]
        s = PersistentSessionDict(repo)
        s["t"] = {"username": "u"}
        for _ in range(3):
            self.assertIn("t", s)
        self.assertEqual(len(loads), 1)

    def test_revoke_user_removes_every_session(self) -> None:
        repo = _Repo()
        a, b = PersistentSessionDict(repo), PersistentSessionDict(repo)
        a["t1"] = {"username": "bob", "role": "admin"}
        b["t2"] = {"username": "bob", "role": "admin"}
        a["t3"] = {"username": "eve", "role": "user"}
        a.revoke_user("bob")
        self.assertNotIn("t1", a)
        self.assertNotIn("t2", b)
        self.assertIn("t3", b)


class ChainFixes(unittest.TestCase):
    def test_db_timestamp_matches_hash_time_format(self) -> None:
        kst = timezone(timedelta(hours=9))
        dt = datetime(2026, 6, 30, 19, 0, 0, 123456, tzinfo=kst)
        self.assertEqual(_utc_z(dt), "2026-06-30T10:00:00.123456Z")

    def test_as_of_date_includes_whole_day_and_respects_offsets(self) -> None:
        hist = [{"ts": "2026-06-30T10:00:00+00:00", "changed": {"evidence_status": "collected"}}]
        self.assertEqual(replay_history(hist, "2026-06-30", {})["evidence_status"], "collected")
        # 19:00 KST = 10:00 UTC — 그 직전 시각이면 아직 미반영
        self.assertNotIn("evidence_status", replay_history(hist, "2026-06-30T18:59:59+09:00", {}))

    def test_unsigned_manifest_fails_when_verifier_holds_key(self) -> None:
        files = {"a.pdf": b"tampered"}
        manifest = build_signed_manifest(files, generated_at="2026-01-01T00:00:00Z")  # 서명 제거본
        self.assertFalse(verify_signed_manifest(manifest, files, secret="k")["ok"])
        self.assertTrue(verify_signed_manifest(manifest, files)["ok"])


def _trivy_report(created: str, vulns: list[str]) -> dict:
    return {"ArtifactName": "web01", "CreatedAt": created, "Results": [{"Target": "os", "Vulnerabilities": [
        {"VulnerabilityID": cve, "PkgName": "openssl", "InstalledVersion": "1.0", "Severity": "HIGH"} for cve in vulns]}]}


class IngestFixes(unittest.TestCase):
    def test_trivy_rescan_dedups_and_closes_fixed_vulns(self) -> None:
        repo = InMemoryRepository()
        svc = CollectorIngestionService(EnvelopeEntityMapper(), repo)
        svc.ingest_collector(TrivyCollector(reports=[_trivy_report("2026-01-01T00:00:00Z", ["CVE-1", "CVE-2"])]))
        svc.ingest_collector(TrivyCollector(reports=[_trivy_report("2026-01-02T00:00:00Z", ["CVE-1"])]))
        vulns = {v.cve: v for v in repo.snapshot().vulnerabilities}
        self.assertEqual(len(repo.snapshot().vulnerabilities), 2)   # 재스캔이 중복 행을 만들지 않음
        self.assertIsNone(vulns["CVE-1"].resolved_at)
        self.assertIsNotNone(vulns["CVE-2"].resolved_at)            # 재스캔에서 사라짐 → 조치됨

    def test_zabbix_closes_alerts_no_longer_open_and_logs_out(self) -> None:
        repo = InMemoryRepository()
        calls: list[str] = []

        def run(open_problems):
            col = ZabbixEventCollector(api_url="http://z/api_jsonrpc.php", username="u", password="p")

            def fake(method, params, *, auth=None):
                calls.append(method)
                return {"user.login": "sess", "host.get": [], "problem.get": open_problems,
                        "trigger.get": [], "user.logout": True}[method]

            with patch.object(col, "_api_call", side_effect=fake):
                CollectorIngestionService(EnvelopeEntityMapper(), repo).ingest_collector(col)

        run([{"eventid": "1", "clock": "1710160500", "name": "CPU", "severity": "4", "objectid": "9", "r_eventid": "0"}])
        self.assertIsNone(repo.snapshot().alerts[0].resolved_at)
        run([])  # 워커 공백 동안 해결돼 recent 창에서도 빠짐
        self.assertIsNotNone(repo.snapshot().alerts[0].resolved_at)
        self.assertEqual(calls.count("user.logout"), 2)


if __name__ == "__main__":
    unittest.main()


try:
    import fastapi  # noqa: F401
    _FASTAPI = True
except ImportError:  # pragma: no cover
    _FASTAPI = False


@unittest.skipUnless(_FASTAPI, "requires fastapi")
class RouteFixes(unittest.TestCase):
    def setUp(self) -> None:
        import os

        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.models import Host, Vulnerability
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        env = patch.dict(os.environ, {
            "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1",
            "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
            "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "", "MORI_DATABASE_URL": "",
            "MORI_OIDC_ALLOWED_REPOS": "", "MORI_OIDC_ALLOWED_OWNER": "",
        }, clear=False)
        env.start()
        self.addCleanup(env.stop)
        now = datetime.now(tz=timezone.utc)
        store = InMemoryQueryStore(
            hosts=[Host(host_id="h1", hostname="db-01", status="online", last_seen_at=now)],
            vulnerabilities=[Vulnerability(vuln_id="v-1", host_id="h1", detected_at=now, source="trivy",
                                           cve="CVE-1", severity="critical")])
        self.app = create_app(QueryService(store))
        self.c = {}
        for role in ("admin", "security", "helpdesk", "monitor"):
            cl = TestClient(self.app)
            self.assertEqual(cl.post("/auth/login", json={"username": role, "password": "1234"}).status_code, 200)
            self.c[role] = cl

    def test_risk_acceptance_is_admin_security_only_and_actor_from_session(self) -> None:
        body = {"treatment": "accept", "assessed_by": "ciso"}
        self.assertEqual(self.c["helpdesk"].put("/vulnerabilities/v-1/risk", json=body).status_code, 403)
        self.assertEqual(self.c["helpdesk"].put("/vulnerabilities/v-1/exception", json={}).status_code, 403)
        r = self.c["security"].put("/vulnerabilities/v-1/risk", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["assessed_by"], "security")   # 본문 'ciso' 위조 무시

    def test_client_cannot_forge_server_audit_actions(self) -> None:
        r = self.c["monitor"].post("/admin/action-audit-log", json={"action": "LDAP_USER_ADD", "detail": "x"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.c["monitor"].post("/admin/action-audit-log",
                                                json={"action": "TAB_SWITCH", "detail": "x"}).status_code, 200)

    def test_oidc_rejected_without_allowlist(self) -> None:
        r = self.c["admin"].post("/ingest/code-review", json={"findings": []}, headers={"X-MORI-OIDC": "a.b.c"})
        self.assertEqual(r.status_code, 401)
        self.assertIn("allowlist", r.text)

    def test_session_ingest_requires_admin_or_security(self) -> None:
        self.assertEqual(self.c["monitor"].post("/ingest/trivy", json={"Results": []}).status_code, 403)


class DemoModeConsistency(unittest.TestCase):
    """데모 계정 생성 · 로그인 '데모 환경' 띠 · 미리보기 페이지가 같은 판정을 쓴다."""

    def test_banner_follows_the_same_rule_as_demo_accounts(self) -> None:
        import os

        from mori_soc._env import production_mode
        from mori_soc.api.templates.auth_pages import render_login_html

        cases = [({"MORI_DEMO_MODE": "", "MORI_PROFILE": ""}, True),        # 미설정 = 데모(1234 계정 있음)
                 ({"MORI_DEMO_MODE": "false", "MORI_PROFILE": ""}, False),
                 ({"MORI_DEMO_MODE": "true", "MORI_PROFILE": "production"}, False)]
        for env, demo in cases:
            with patch.dict(os.environ, env):
                self.assertEqual(not production_mode(), demo, env)
                self.assertEqual('class="env-band"' in render_login_html(), demo, env)
