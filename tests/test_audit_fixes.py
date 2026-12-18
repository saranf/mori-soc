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
        svc.ingest_collector(TrivyCollector(reports=[_trivy_report("2026-01-01T00:00:00Z", ["CVE-1", "CVE-2"])],
                                            hostname="web01"))
        svc.ingest_collector(TrivyCollector(reports=[_trivy_report("2026-01-02T00:00:00Z", ["CVE-1"])],
                                            hostname="web01"))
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
                return {"user.login": "sess", "host.get": [{"hostid": "9", "host": "h9"}], "problem.get": open_problems,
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


class _RouteBase(unittest.TestCase):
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


@unittest.skipUnless(_FASTAPI, "requires fastapi")
class RouteFixes(_RouteBase):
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


class SecondAuditFixes(unittest.TestCase):
    """2차 점검(보안·성능) 수정 회귀 테스트."""

    def test_ldap_cannot_take_over_local_password_account(self) -> None:
        cfg = AuthConfig("ldap://x", "", "", "", "uid", True, "admin", "S3cure!", True)
        users = {"admin": {"password": "S3cure!", "role": "admin"}, "kim": {"password": "", "role": "security"}}
        with patch("mori_soc.api.auth.ldap_verify", return_value=True):
            self.assertFalse(verify_credentials("admin", "attacker-pw", cfg, users))  # 디렉터리의 uid=admin 무시
            self.assertTrue(verify_credentials("admin", "S3cure!", cfg, users))
            self.assertTrue(verify_credentials("kim", "dir-pw", cfg, users))           # LDAP 계정(역할만 로컬)

    def test_weak_ldap_bind_password_flagged_only_when_ldap_on(self) -> None:
        import os

        from mori_soc.api.server import _warn_insecure_defaults
        with patch.dict(os.environ, {"MORI_LDAP_BIND_PW": "admin", "MORI_LDAP_ENABLED": "false"}):
            self.assertNotIn("MORI_LDAP_BIND_PW", _warn_insecure_defaults())
        with patch.dict(os.environ, {"MORI_LDAP_BIND_PW": "admin", "MORI_LDAP_ENABLED": "true"}):
            self.assertIn("MORI_LDAP_BIND_PW", _warn_insecure_defaults())

    def test_docs_url_rejects_script_and_protocol_relative_links(self) -> None:
        from mori_soc.api.payloads import (
            _default_dashboard_preferences,
            _merge_dashboard_preferences,
        )
        cur = _default_dashboard_preferences()
        for bad in ("javascript:alert(1)", "data:text/html,x", "//evil.example"):
            with self.assertRaises(ValueError, msg=bad):
                _merge_dashboard_preferences(cur, {"docs_url": bad})
        self.assertEqual(_merge_dashboard_preferences(cur, {"docs_url": "/guides"})["docs_url"], "/guides")

    def test_recent_activity_keeps_newest_first(self) -> None:
        from mori_soc.api.payloads import _recent_activity
        from mori_soc.models import Alert
        from mori_soc.services.query_service import InMemoryQueryStore
        t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
        store = InMemoryQueryStore(alerts=[Alert(alert_id=f"a{i}", source="wazuh", observed_at=t0 + timedelta(minutes=i),
                                                 message=str(i), severity="low") for i in range(30)])
        self.assertEqual([r["record_id"] for r in _recent_activity(store, 3)], ["a29", "a28", "a27"])

    def test_rate_limit_exact_path_does_not_cover_admin_routes(self) -> None:
        from mori_soc.api.ratelimit import _limit_for
        self.assertIsNotNone(_limit_for("/auth/signup-request"))
        self.assertIsNone(_limit_for("/auth/signup-requests/abc"))
        self.assertIsNotNone(_limit_for("/ingest/trivy"))


@unittest.skipUnless(_FASTAPI, "requires fastapi")
class SecondAuditRouteFixes(_RouteBase):
    """역할 검사가 화면이 아니라 서버에 있는지(2차 점검)."""

    def test_asset_owner_writes_are_admin_security_only(self) -> None:
        body = {"hostname": "db-01", "importance": "하", "exception_until": "2099-12-31"}
        self.assertEqual(self.c["helpdesk"].post("/assets/owners", json=body).status_code, 403)
        self.assertEqual(self.c["helpdesk"].delete("/assets/owners/db-01").status_code, 403)
        self.assertEqual(self.c["security"].post("/assets/owners", json=body).status_code, 200)

    def test_triage_needs_tab_and_records_session_actor(self) -> None:
        self.assertEqual(self.c["helpdesk"].patch("/alerts/x/triage", json={"status": "resolved"}).status_code, 403)
        r = self.c["monitor"].patch("/alerts/x/triage", json={"status": "reviewing", "actor": "ciso"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["triage"]["changed_by"], "monitor")

    def test_incident_and_plan_writes_gated_and_attributed(self) -> None:
        self.assertEqual(self.c["helpdesk"].post("/incidents", json={"title": "t"}).status_code, 403)
        r = self.c["helpdesk"].put("/assets/plans/h1", json={"text": "패치", "updated_by": "ciso"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["updated_by"], "helpdesk")

    def test_risk_reads_are_admin_security_only(self) -> None:
        hd = self.c["helpdesk"]
        self.assertEqual(hd.get("/vulnerabilities/risk-summary").status_code, 403)
        self.assertEqual(hd.get("/vulnerabilities/v-1/risk").status_code, 403)
        self.assertEqual(hd.get("/compliance/reports/risk_register").status_code, 403)
        self.assertEqual(hd.get("/compliance/reports/account_privilege").status_code, 403)
        ids = {r["id"] for r in hd.get("/compliance/reports").json()["report_types"]}
        self.assertNotIn("risk_register", ids)
        self.assertEqual(self.c["security"].get("/vulnerabilities/risk-summary").status_code, 200)
        # N3 — 호스트 위험점수(위험 매트릭스 점수)도 같은 선: 요약 · 자산 응답에 admin·security 에게만 싣는다
        for path, pick in (("/dashboard/summary", lambda d: d["risk_summary"] + d["latest_status"]),
                           ("/assets", lambda d: d["zabbix"]["hosts"] + d["fleet"]["hosts"])):
            self.assertTrue(all(r["risk_score"] is None for r in pick(hd.get(path).json())), path)
        sec = self.c["security"].get("/dashboard/summary").json()["risk_summary"]
        self.assertTrue(sec and all(isinstance(r["risk_score"], int) and r["risk_score"] > 0 for r in sec))

    def test_privileged_accounts_need_account_role_or_assigned_owner(self) -> None:
        self.assertEqual(self.c["helpdesk"].get("/accounts/host/db-01/privileged").status_code, 403)
        self.c["admin"].post("/assets/owners", json={"hostname": "db-01", "owner": "helpdesk"})
        self.assertEqual(self.c["helpdesk"].get("/accounts/host/db-01/privileged").status_code, 200)

    def test_anonymous_health_hides_recon_details(self) -> None:
        from fastapi.testclient import TestClient
        body = TestClient(self.app).get("/health").json()
        self.assertEqual(set(body), {"status", "database"})
        self.assertIn("insecure_defaults", self.c["admin"].get("/health").json())

    def test_chunked_body_without_length_is_refused(self) -> None:
        r = self.c["admin"].post("/ingest/trivy", content=iter([b'{"Results": []}']),
                                 headers={"Content-Type": "application/json"})
        self.assertEqual(r.status_code, 411)

    def test_signup_fields_are_capped(self) -> None:
        from fastapi.testclient import TestClient
        TestClient(self.app).post("/auth/signup-request", json={"name": "n" * 5000, "email": "e@x.com", "reason": "r" * 9000})
        req = self.c["admin"].get("/auth/signup-requests").json()["requests"][-1]
        self.assertEqual((len(req["name"]), len(req["reason"])), (100, 1000))
