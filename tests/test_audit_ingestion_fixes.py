"""2026-12-04 감사 — 수집·마감(close-out) 회귀 테스트(Trivy·Zabbix·LDAP·Fleet·Loki)."""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from mori_soc.collectors import TrivyCollector, ZabbixEventCollector
from mori_soc.collectors.fleet_api import FleetApiCollector
from mori_soc.collectors.ldap_directory import LdapDirectoryCollector, ldaps_error_text
from mori_soc.models import Alert, DirectoryAccount, GroupMembership, PrivilegeBinding
from mori_soc.repositories import InMemoryRepository
from mori_soc.services import CollectorIngestionService, EnvelopeEntityMapper
from mori_soc.services import loki_client as lc

DATABASE_URL = os.getenv("MORI_DATABASE_URL", "").strip()
POSTGRES = os.getenv("MORI_QUERY_BACKEND", "").strip().lower() == "postgres" and bool(DATABASE_URL)
PSYCOPG = importlib.util.find_spec("psycopg") is not None


def _report(created: str, vulns: list[tuple[str, str | None]], artifact: str = "web01") -> dict:
    return {"ArtifactName": artifact, "CreatedAt": created, "Results": [{"Target": "app", "Vulnerabilities": [
        {"VulnerabilityID": cve, "PkgName": "lib", "InstalledVersion": "1.0", "Severity": "HIGH",
         **({"PkgPath": path} if path else {})} for cve, path in vulns]}]}


def _ingest(repo, collector):
    return CollectorIngestionService(EnvelopeEntityMapper(), repo).ingest_collector(collector)


class TrivyFixes(unittest.TestCase):
    def test_scan_without_host_does_not_close_other_hosts(self) -> None:
        repo = InMemoryRepository()
        _ingest(repo, TrivyCollector(reports=[_report("2026-01-01T00:00:00Z", [("CVE-1", None)])],
                                     host_aliases=["host-a"]))
        col = TrivyCollector(reports=[_report("2026-01-02T00:00:00Z", [("CVE-2", None)])])
        _ingest(repo, col)
        self.assertEqual(col.scanned_scopes, {})
        self.assertTrue(all(v.resolved_at is None for v in repo.snapshot().vulnerabilities))

    def test_alias_distinguishes_ids_when_no_hostname(self) -> None:
        rep = _report("2026-01-01T00:00:00Z", [("CVE-1", None)])
        a = TrivyCollector(reports=[rep], host_aliases=["host-a"]).collect_report(rep)[0]
        b = TrivyCollector(reports=[rep], host_aliases=["host-b"]).collect_report(rep)[0]
        self.assertNotEqual(a.external_id, b.external_id)

    def test_same_cve_at_two_paths_kept_separate(self) -> None:
        repo = InMemoryRepository()
        _ingest(repo, TrivyCollector(reports=[_report("2026-01-01T00:00:00Z",
                                                      [("CVE-1", "/a/lib.jar"), ("CVE-1", "/b/lib.jar")])],
                                     hostname="web01"))
        self.assertEqual(len(repo.snapshot().vulnerabilities), 2)

    def test_only_newest_report_per_artifact_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            old, new = Path(d, "z-old.json"), Path(d, "a-new.json")
            old.write_text(json.dumps(_report("2026-01-01T00:00:00Z", [("CVE-1", None), ("CVE-2", None)])))
            new.write_text(json.dumps(_report("2026-01-05T00:00:00Z", [("CVE-1", None)])))
            repo = InMemoryRepository()
            _ingest(repo, TrivyCollector(report_paths=[str(old)], hostname="web01"))
            _ingest(repo, TrivyCollector(report_paths=sorted([str(old), str(new)]), hostname="web01"))
        vulns = {v.cve: v for v in repo.snapshot().vulnerabilities}
        self.assertIsNone(vulns["CVE-1"].resolved_at)
        self.assertIsNotNone(vulns["CVE-2"].resolved_at)


class ZabbixEmptyHostsFix(unittest.TestCase):
    def _run(self, repo, hosts, problems):
        col = ZabbixEventCollector(api_url="http://z/api_jsonrpc.php", token="t")
        fake = {"host.get": hosts, "problem.get": problems, "trigger.get": []}
        with patch.object(col, "_api_call", side_effect=lambda m, p, *, auth=None: fake[m]):
            _ingest(repo, col)
        return col

    def test_zero_hosts_skips_close_out(self) -> None:
        repo = InMemoryRepository()
        host = [{"hostid": "9", "host": "h9"}]
        self._run(repo, host, [{"eventid": "1", "clock": "1710160500", "name": "CPU", "severity": "4",
                                "objectid": "9", "r_eventid": "0"}])
        col = self._run(repo, [], [])
        self.assertIsNone(col.open_event_ids)
        self.assertIn("호스트 0대", col.sync_note or "")
        self.assertIsNone(repo.snapshot().alerts[0].resolved_at)


class _FakeAttr:
    def __init__(self, value):
        self.value = value


class _FakeEntry:
    def __init__(self, dn: str, attrs: dict):
        self.entry_dn = dn
        self.entry_attributes = list(attrs)
        self._attrs = attrs

    def __getitem__(self, k):
        return _FakeAttr(self._attrs[k])


class LdapFixes(unittest.TestCase):
    def _sync(self, repo, users: dict[str, list[str]], *, result_code: int = 0):
        col = LdapDirectoryCollector("ldap://x", "cn=b", "pw", "dc=x")
        entries = [_FakeEntry(f"CN={u},DC=x", {"sAMAccountName": u, "memberOf": [f"CN={g},DC=x" for g in gs]})
                   for u, gs in users.items()]

        class _Conn:
            def __init__(self, *a, **k):
                self.entries = []
                self.result = {"result": result_code}
                self._n = 0

            def search(self, *a, **k):
                self.entries = entries if self._n == 0 else []
                self._n += 1

            def unbind(self):
                pass

        with patch("mori_soc.collectors.ldap_directory.LDAP3_AVAILABLE", True), \
                patch("mori_soc.collectors.ldap_directory.LdapServer", lambda *a, **k: None), \
                patch("mori_soc.collectors.ldap_directory.LdapConnection", _Conn):
            _ingest(repo, col)
        return col

    def test_full_sync_removes_stale_memberships_and_disables_accounts(self) -> None:
        repo = InMemoryRepository()
        self._sync(repo, {"alice": ["Domain Admins", "dev"], "bob": ["dev"]})
        snap = repo.snapshot()
        self.assertEqual(len(snap.group_memberships), 3)
        self.assertEqual(len(snap.privilege_bindings), 1)
        self._sync(repo, {"alice": ["dev"]})  # alice 관리자 해제, bob 삭제
        snap = repo.snapshot()
        self.assertEqual({m.group_name for m in snap.group_memberships}, {"dev"})
        self.assertEqual(len(snap.group_memberships), 1)
        self.assertEqual(snap.privilege_bindings, [])
        status = {a.username: a.status for a in snap.directory_accounts}
        self.assertEqual(status, {"alice": "active", "bob": "disabled"})

    def test_zero_accounts_never_closes_out(self) -> None:
        repo = InMemoryRepository()
        self._sync(repo, {"alice": ["Domain Admins"]})
        col = self._sync(repo, {})
        self.assertIsNone(col.synced_directory)
        snap = repo.snapshot()
        self.assertEqual(len(snap.privilege_bindings), 1)
        self.assertEqual(snap.directory_accounts[0].status, "active")

    def test_partial_user_list_never_closes_out(self) -> None:
        repo = InMemoryRepository()
        self._sync(repo, {"alice": ["Domain Admins"], "bob": ["dev"]})
        col = self._sync(repo, {"alice": ["Domain Admins"]}, result_code=4)  # sizeLimitExceeded
        self.assertIsNone(col.synced_directory)
        self.assertIn("일부만", col.sync_note or "")
        self.assertEqual({a.status for a in repo.snapshot().directory_accounts}, {"active"})

    def test_openldap_uid_accounts_are_not_disabled_by_close_out(self) -> None:
        # seen id 는 정규화와 같은 규칙(uid 우선) — cn 으로 계산하면 방금 본 계정을 disabled 로 덮는다.
        repo = InMemoryRepository()
        col = LdapDirectoryCollector("ldap://x", "cn=b", "pw", "dc=x")
        from mori_soc.collectors.base import CollectorRecord
        rec = CollectorRecord(source="ldap", record_type="directory_account", observed_at=datetime.now(tz=timezone.utc),
                              external_id="jdoe", host_aliases=[], payload={"uid": "jdoe", "cn": "John Doe"})
        seen = col._seen_directory_ids([rec])
        acct = next(iter(col.normalize(rec)))
        self.assertEqual(seen["accounts"], {acct.entity_id})
        repo.save(DirectoryAccount(account_id=acct.entity_id, username="jdoe"))
        repo.resolve_missing_directory(seen)
        self.assertEqual(repo.snapshot().directory_accounts[0].status, "active")

    def test_ldaps_certificate_failure_message_names_ca_env(self) -> None:
        exc = RuntimeError("socket ssl wrapping error: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")
        self.assertIn("MORI_LDAP_CA_FILE", ldaps_error_text("ldaps://dc:636", exc))
        self.assertNotIn("MORI_LDAP_CA_FILE", ldaps_error_text("ldap://dc", exc))
        self.assertNotIn("MORI_LDAP_CA_FILE", ldaps_error_text("ldaps://dc:636", RuntimeError("invalidCredentials")))

    def test_ad_timestamp_accepts_ldap3_datetime(self) -> None:
        ts = LdapDirectoryCollector._ad_timestamp
        self.assertEqual(ts(datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)), "2026-01-02T03:04:05+00:00")
        self.assertEqual(ts(datetime(2026, 1, 2)), "2026-01-02T00:00:00+00:00")
        self.assertIsNone(ts(datetime(1601, 1, 1, tzinfo=timezone.utc)))
        self.assertIsNotNone(ts(133_000_000_000_000_000))  # 원시 FILETIME 정수도 계속 지원

    def test_ldaps_verifies_certificates(self) -> None:
        import ssl

        from mori_soc.collectors.ldap_directory import LdapTls, ldaps_tls
        if LdapTls is None:
            self.skipTest("ldap3 not installed")
        self.assertIsNone(ldaps_tls("ldap://dc"))
        with tempfile.NamedTemporaryFile(suffix=".pem") as ca, \
                patch.dict(os.environ, {"MORI_LDAP_CA_FILE": ca.name}):
            tls = ldaps_tls("LDAPS://dc:636")
            self.assertEqual(tls.validate, ssl.CERT_REQUIRED)
            self.assertEqual(tls.ca_certs_file, ca.name)


class FleetDetailErrorFix(unittest.TestCase):
    def test_one_failing_host_is_skipped(self) -> None:
        class _C(FleetApiCollector):
            def _get(self, path, params=None):
                if path == "/api/v1/fleet/hosts":
                    return {"hosts": [{"id": 1, "hostname": "ok"}, {"id": 2, "hostname": "bad"}]}
                if path.endswith("/2"):
                    raise RuntimeError("Fleet API request failed")
                return {"host": {"id": 1, "software": []}}

        col = _C(api_url="http://f", token="t")
        records = list(col.collect())
        self.assertEqual(sum(r.record_type == "host" for r in records), 2)
        self.assertIn("1대", col.sync_note or "")
        self.assertNotIn((("host_id", "2"),), col.scanned_scopes)

    def test_all_hosts_failing_fails_the_cycle(self) -> None:
        class _C(FleetApiCollector):
            def _get(self, path, params=None):
                if path == "/api/v1/fleet/hosts":
                    return {"hosts": [{"id": 1, "hostname": "a"}]}
                raise RuntimeError("Fleet API request failed")

        with self.assertRaises(RuntimeError):
            list(_C(api_url="http://f", token="t").collect())


class SyncNoteInMessage(unittest.TestCase):
    def test_note_is_appended_to_success_message(self) -> None:
        from mori_soc.pollers.base import BasePollerService

        col = ZabbixEventCollector(api_url="http://z/api_jsonrpc.php", token="t")
        fake = {"host.get": [], "problem.get": [], "trigger.get": []}

        class _P(BasePollerService):
            source_name = "zabbix"

            def build_collector(self):
                return col

        with patch.object(col, "_api_call", side_effect=lambda m, p, *, auth=None: fake[m]):
            result = _P().run_cycle(InMemoryRepository(), EnvelopeEntityMapper())
        self.assertEqual(result.status, "success")
        self.assertIn("호스트 0대", result.message or "")


class LokiSinglePointFix(unittest.TestCase):
    def test_counts_query_single_point(self) -> None:
        empty = {"data": {"resultType": "matrix", "result": []}}
        with patch.object(lc, "_http_get_json", return_value=empty) as m:
            lc._CACHE.clear()
            lc.access_log_summary(365, now=datetime(2026, 7, 1, tzinfo=timezone.utc), base_url="http://l")
        for call in m.call_args_list[1:]:
            params = call.args[1]
            self.assertEqual(params["start"], params["end"])


@unittest.skipUnless(POSTGRES and PSYCOPG, "requires MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL")
class PostgresCloseOutAndWindow(unittest.TestCase):
    _DB = "mori_audit_ingestion"

    @classmethod
    def setUpClass(cls) -> None:
        import time

        import psycopg
        from psycopg.conninfo import conninfo_to_dict, make_conninfo

        from mori_soc.repositories.state_postgres import PostgresStateRepository
        base = conninfo_to_dict(DATABASE_URL)
        for attempt in range(5):  # 앞 테스트의 연결이 남아 있으면 간헐 ObjectInUse
            try:
                with psycopg.connect(**base, autocommit=True) as conn, conn.cursor() as cur:
                    cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                                "WHERE datname IN (%s, 'template1') AND pid <> pg_backend_pid()", (cls._DB,))
                    cur.execute(f"DROP DATABASE IF EXISTS {cls._DB}")
                    cur.execute(f"CREATE DATABASE {cls._DB}")
                break
            except psycopg.errors.ObjectInUse:
                if attempt == 4:
                    raise
                time.sleep(1)
        cls.url = make_conninfo(**{**base, "dbname": cls._DB})
        PostgresStateRepository(cls.url).apply_schema()

    @classmethod
    def tearDownClass(cls) -> None:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        with psycopg.connect(**conninfo_to_dict(DATABASE_URL), autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s "
                        "AND pid <> pg_backend_pid()", (cls._DB,))
            cur.execute(f"DROP DATABASE IF EXISTS {cls._DB}")

    def test_directory_close_out(self) -> None:
        from mori_soc.repositories import PostgresRepository
        repo = PostgresRepository(self.url)
        for e in (DirectoryAccount(account_id="ldap-acct-a", username="alice"),
                  DirectoryAccount(account_id="ldap-acct-b", username="bob"),
                  DirectoryAccount(account_id="local-c", username="carol"),
                  GroupMembership(membership_id="gm-keep", account_id="ldap-acct-a", group_name="dev"),
                  GroupMembership(membership_id="gm-gone", account_id="ldap-acct-a", group_name="ops"),
                  GroupMembership(membership_id="gm-local", account_id="local-c", group_name="ops", source="local"),
                  PrivilegeBinding(binding_id="pb-gone", account_id="ldap-acct-a", privilege_type="group_membership",
                                   granted_by="ldap_sync"),
                  PrivilegeBinding(binding_id="pb-manual", account_id="ldap-acct-a", privilege_type="sudo",
                                   granted_by="admin")):
            repo.save(e)
        changed = repo.resolve_missing_directory(
            {"accounts": {"ldap-acct-a"}, "memberships": {"gm-keep"}, "bindings": set()})
        self.assertEqual(changed, 3)
        snap = repo.snapshot()
        self.assertEqual({m.membership_id for m in snap.group_memberships}, {"gm-keep", "gm-local"})
        self.assertEqual({b.binding_id for b in snap.privilege_bindings}, {"pb-manual"})
        self.assertEqual({a.username: a.status for a in snap.directory_accounts},
                         {"alice": "active", "bob": "disabled", "carol": "active"})

    def test_alert_snapshot_window_keeps_open_and_code_review(self) -> None:
        from datetime import timedelta

        from mori_soc.repositories import PostgresRepository
        repo = PostgresRepository(self.url)
        now = datetime.now(tz=timezone.utc)
        old = now - timedelta(days=400)
        for aid, source, resolved in (("w-old-open", "zabbix", None), ("w-old-closed", "zabbix", old),
                                      ("w-old-closed-recently", "zabbix", now), ("w-cr-old-closed", "code_review", old)):
            repo.save(Alert(alert_id=aid, source=source, observed_at=old, message="m", resolved_at=resolved))
        ids = {a.alert_id for a in repo.snapshot().alerts if a.alert_id.startswith("w-")}
        self.assertEqual(ids, {"w-old-open", "w-old-closed-recently", "w-cr-old-closed"})
        with patch.dict(os.environ, {"MORI_ALERT_WINDOW_DAYS": "0"}):
            ids = {a.alert_id for a in repo.snapshot().alerts if a.alert_id.startswith("w-")}
        self.assertEqual(len(ids), 4)


if __name__ == "__main__":
    unittest.main()
