"""리포트 QA 회귀(N4~N7) — 취약점·월간·계정/권한·로그 수집 리포트의 수와 표기.

N4 리포트 = 화면(열린 취약점), 닫힌 건은 "해결(기간 내)"로 따로, 재스캔 중복 행은 표시만 하고(삭제 없음) 해결 통계에서 뺀다
N5 계정/권한 리포트에 서버·PC 로컬 계정 구획(계정 탭과 같은 값), 디렉터리 특권 판정에 MORI 역할 admin · *-admins 그룹
N6 로그 수집 리포트: 호스트 수 = 서로 다른 호스트, 미설정 소스도 행으로
N7 CSV 의 모든 시각 열 머리에 (UTC), PDF 에 "모든 시각 UTC" 한 줄
"""
from __future__ import annotations

import csv
import importlib.util
import io
import os
import re
import unittest
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from mori_soc.api.server import create_app
from mori_soc.models import (
    DirectoryAccount,
    GroupMembership,
    Host,
    HostAlias,
    SourceSync,
    Vulnerability,
)
from mori_soc.repositories.state_memory import InMemoryStateRepository
from mori_soc.services import metric_invariants
from mori_soc.services import reports as R
from mori_soc.services.metrics import build_metric_snapshot
from mori_soc.services.query_service import InMemoryQueryStore, QueryService
from mori_soc.services.vuln_duplicates import (
    DUPLICATE_SUPERSEDED,
    superseded_duplicates,
)

NOW = datetime.now(tz=timezone.utc)
ISO_TIME = re.compile(r"^\d{4}-\d\d-\d\dT")
DATABASE_URL = os.getenv("MORI_DATABASE_URL", "").strip()
POSTGRES = os.getenv("MORI_QUERY_BACKEND", "").strip().lower() == "postgres" and bool(DATABASE_URL)
PSYCOPG = importlib.util.find_spec("psycopg") is not None
PAYLOAD = {"artifact_name": "web01", "target": "usr/lib", "hostname": "web01"}


def _days(n: float) -> datetime:
    return NOW - timedelta(days=n)


def _vuln(vid: str, detected: float, resolved: float | None = None, cve: str = "CVE-9", sev: str = "critical",
          **kw: Any) -> Vulnerability:
    return Vulnerability(vid, "server-web01", _days(detected), source="trivy", cve=cve, severity=sev,
                         package_name="openssl", installed_version="1.0", raw_payload=dict(PAYLOAD),
                         resolved_at=None if resolved is None else _days(resolved), **kw)


def duplicate_vulns() -> list[Vulnerability]:
    """같은 CVE 가 재스캔마다 새 행이 됐다가 한꺼번에 닫힌 2행 + 지금 id 로 열린 1행."""
    return [_vuln("v-old1", 20, 10), _vuln("v-old2", 15, 10), _vuln("v-open", 10.01)]


def _client(store: InMemoryQueryStore, repo: InMemoryStateRepository | None = None, **env: str) -> TestClient:
    with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": "", **env},
                    clear=False):
        return TestClient(create_app(QueryService(store), state_repo=repo or InMemoryStateRepository()))


def _store(**kw: Any) -> InMemoryQueryStore:
    return InMemoryQueryStore(hosts=[Host("server-web01", "web01", status="online", last_seen_at=NOW)], **kw)


def _row(vid: str, detected: float, resolved: float | None, key: str = "k", reason: str | None = None) -> dict:
    return {"vuln_id": vid, "key": (key,), "detected_at": _days(detected),
            "resolved_at": None if resolved is None else _days(resolved), "resolved_reason": reason, "hostname": "h"}


class DuplicateRuleTests(unittest.TestCase):
    def _ids(self, *rows: dict) -> list[str]:
        return [r["vuln_id"] for r in superseded_duplicates(rows)]

    def test_closed_rows_outlived_by_a_row_of_the_same_finding_are_duplicates(self) -> None:
        self.assertEqual(self._ids(_row("a", 20, 10), _row("b", 15, 10), _row("open", 10, None)), ["a", "b"])

    def test_real_remediation_and_recurrence_are_not_duplicates(self) -> None:
        self.assertEqual(self._ids(_row("only", 20, 5)), [])                               # 혼자 닫힌 행 = 실제 해결
        self.assertEqual(self._ids(_row("fixed", 20, 10), _row("again", 3, None)), [])     # 닫힌 뒤에 다시 나타남
        self.assertEqual(self._ids(_row("a", 20, 10), _row("other", 10, None, key="x")), [])   # 다른 취약점

    def test_group_closed_in_one_sweep_keeps_its_newest_row_as_the_one_resolution(self) -> None:
        self.assertEqual(self._ids(_row("a", 20, 10), _row("b", 15, 10), _row("c", 12, 10)), ["a", "b"])

    def test_marked_and_open_rows_are_left_alone(self) -> None:
        self.assertEqual(self._ids(_row("a", 20, 10, reason=DUPLICATE_SUPERSEDED), _row("open", 10, None)), [])


class VulnerabilityReportTests(unittest.TestCase):
    """N4 — 리포트의 수는 열린 취약점, 닫힌 건은 '해결(기간 내)', 재스캔 중복은 표시 후 해결에서 제외."""

    def setUp(self) -> None:
        self.store = _store(vulnerabilities=duplicate_vulns())
        self.client = _client(self.store)

    def _reports(self) -> tuple[dict, dict]:
        return (self.client.get("/compliance/reports/vulnerability_assessment").json(),
                self.client.get("/compliance/reports/monthly_operations").json())

    def test_closed_rows_are_not_in_the_totals(self) -> None:
        rep, mon = self._reports()
        s = rep["summary"]
        self.assertEqual((s["total_vulnerabilities"], s["severity_distribution"]), (1, {"critical": 1}))
        self.assertEqual((rep["by_host"][0]["total"], rep["by_host"][0]["critical"]), (1, 1))
        self.assertEqual(mon["vulnerabilities"]["open"]["critical"], 1)
        self.assertNotIn("resolved", s)   # 전체 기간 '해결'(= 전체 − 열림)은 없앴다 — 중복이 섞인 수였다
        risk = self.client.get("/vulnerabilities/risk-summary").json()
        self.assertEqual(risk["total"], s["total_vulnerabilities"])   # 화면과 같은 모집단

    def test_boot_cleanup_marks_duplicates_so_reports_are_right_without_a_manual_step(self) -> None:
        self.assertEqual(self.client.app.state.boot_data_cleanup()["vulnerability_duplicates_marked"], 2)
        self.assertEqual(self._reports()[0]["summary"]["resolved_in_period"], 0)
        self.assertEqual(len(self.store.vulnerabilities), 3)   # 지우지 않는다
        self.assertEqual(self.client.app.state.boot_data_cleanup()["vulnerability_duplicates_marked"], 0)   # 멱등

    def test_dry_run_changes_nothing_and_apply_marks_without_deleting(self) -> None:
        # 표시 전에도 해결이 아니다 — 같은 건(호스트·CVE·패키지)이 이어진 구간이라, 표시 여부와 무관하게 세지 않는다
        self.assertEqual(self._reports()[0]["summary"]["resolved_in_period"], 0)
        self.assertEqual(self._reports()[0]["summary"]["duplicates_excluded"], 2)
        dry = self.client.post("/vulnerabilities/mark-duplicates", json={"apply": False}).json()
        self.assertEqual((dry["apply"], dry["count"], dry["marked"], dry["ids"]), (False, 2, 0, ["v-old1", "v-old2"]))
        self.assertEqual(dry["by_host"], {"web01": 2})
        self.assertTrue(all(v.resolved_reason is None for v in self.store.vulnerabilities))
        self.assertEqual(self._reports()[0]["summary"]["resolved_in_period"], 0)

        done = self.client.post("/vulnerabilities/mark-duplicates", json={"apply": True}).json()
        self.assertEqual((done["count"], done["marked"]), (2, 2))
        self.assertEqual(len(self.store.vulnerabilities), 3)   # 지우지 않는다
        by_id = {v.vuln_id: v for v in self.store.vulnerabilities}
        self.assertEqual([by_id[i].resolved_reason for i in ("v-old1", "v-old2", "v-open")],
                         [DUPLICATE_SUPERSEDED, DUPLICATE_SUPERSEDED, None])
        self.assertIsNotNone(by_id["v-old1"].resolved_at)      # 닫힌 시각도 그대로

        rep, mon = self._reports()
        s = rep["summary"]
        self.assertEqual((s["total_vulnerabilities"], s["resolved_in_period"], s["duplicates_excluded"]), (1, 0, 2))
        self.assertEqual(rep["by_host"][0]["resolved_in_period"], 0)
        # 월간: 신규 = 최초 탐지 기준(중복 행 제외) → 열린 1건, 해결 0
        self.assertEqual({k: mon["vulnerabilities"][k] for k in ("new_30d", "resolved_30d", "duplicates_excluded")},
                         {"new_30d": 1, "resolved_30d": 0, "duplicates_excluded": 2})
        again = self.client.post("/vulnerabilities/mark-duplicates", json={"apply": True}).json()
        self.assertEqual((again["count"], again["already_marked"]), (0, 2))   # 다시 돌려도 같은 결과
        actions = [e["action"] for e in self.client.get("/admin/action-audit-log?limit=50").json()["logs"]]
        self.assertEqual(actions.count("VULN_DUPLICATE_MARK"), 1)             # 표시한 실행만 감사 로그에

    def test_apply_must_be_a_json_boolean(self) -> None:
        r = self.client.post("/vulnerabilities/mark-duplicates", json={"apply": "false"})
        self.assertEqual(r.status_code, 400)
        self.assertTrue(all(v.resolved_reason is None for v in self.store.vulnerabilities))

    def test_real_resolution_is_a_separate_column_and_new_counts_first_seen(self) -> None:
        store = _store(vulnerabilities=[
            _vuln("v-open", 40, cve="CVE-1"),                    # 40일 전 최초 탐지 → 신규 아님
            _vuln("v-fixed", 50, 3, cve="CVE-2", sev="high"),    # 실제 해결(기간 내)
            _vuln("v-old-fix", 90, 45, cve="CVE-3"),             # 기간 밖 해결
            _vuln("v-new", 2, cve="CVE-4", sev="high"),          # 신규
        ])
        svc = QueryService(store)
        rep, mon = R.build_vulnerability_report(svc), R.build_monthly_operations_report(svc)
        s = rep["summary"]
        self.assertEqual((s["total_vulnerabilities"], s["resolved_in_period"], s["new_in_period"]), (2, 1, 1))
        self.assertEqual(s["severity_distribution"], {"critical": 1, "high": 1})
        self.assertEqual((mon["vulnerabilities"]["new_30d"], mon["vulnerabilities"]["resolved_30d"]), (1, 1))
        rows = list(csv.reader(io.StringIO(R.report_to_csv(rep))))
        self.assertIn(R.RESOLVED_IN_PERIOD, rows[0])
        self.assertEqual(rows[1][rows[0].index(R.RESOLVED_IN_PERIOD)], "1")
        self.assertIn(R.RESOLVED_IN_PERIOD, R.report_to_csv(mon))

    def test_i3_reports_equal_the_screen_and_the_checker_catches_a_mismatch(self) -> None:
        def fetch(path: str) -> Any:
            return self.client.get(path).json()

        self.assertEqual([str(v) for v in metric_invariants.check_all(fetch, ("I3",))], [])

        def broken(path: str) -> Any:   # 닫힌 행까지 센 옛 리포트를 흉내
            d = fetch(path)
            if path == metric_invariants.REPORT_VULNS:
                d["summary"]["severity_distribution"]["critical"] = 3
            return d

        got = [str(v) for v in metric_invariants.check_all(broken, ("I3",))]
        self.assertTrue(any("vulnerability report critical vs vulns_open.all.critical: 3 != 1" in v for v in got), got)


def account_fixture() -> tuple[InMemoryQueryStore, InMemoryStateRepository]:
    store = _store(
        directory_accounts=[
            DirectoryAccount("acct-kim", "kim", status="active", last_login_at=NOW),        # MORI 역할 admin + *-admins
            DirectoryAccount("acct-lee", "lee", status="active"),                           # grafana-admins 만
            DirectoryAccount("acct-park", "park", status="active"),                         # MORI 역할 admin 만
            DirectoryAccount("acct-root", "ops", status="active", is_privileged=True),      # 수집기 판정(특권 그룹)
            DirectoryAccount("acct-choi", "choi", status="disabled"),                       # 일반 · 비활성(퇴사)
        ],
        group_memberships=[
            GroupMembership("gm1", "acct-kim", "grafana-admins"), GroupMembership("gm2", "acct-kim", "zabbix-admins"),
            GroupMembership("gm3", "acct-lee", "Grafana-Admins"), GroupMembership("gm4", "acct-choi", "developers"),
        ])
    repo = InMemoryStateRepository()
    repo.save_setting("ldaprole:kim", "admin")
    repo.save_setting("ldaprole:park", "admin")
    repo.save_setting("ldaprole:choi", "user")
    old = (NOW - timedelta(days=200)).isoformat()
    repo.save_host_accounts("web01", [
        {"username": "root", "uid": "0", "is_privileged": True, "is_sudo": False, "host_type": "server"},
        {"username": "deploy", "uid": "1001", "is_privileged": True, "is_sudo": True, "host_type": "server",
         "last_login": NOW.isoformat()},                                                    # 미승인 sudo + 미등록 특권
        {"username": "kim", "uid": "1002", "is_privileged": True, "is_sudo": True, "host_type": "server"},   # sudo 승인됨
        {"username": "choi", "uid": "1003", "host_type": "server", "last_login": old},      # 퇴사자 + 휴면
    ])
    repo.save_host_accounts("pc-01", [{"username": "guest", "uid": "501", "host_type": "pc"}])
    repo.save_account_approval("ap1", {"id": "ap1", "username": "kim", "kind": "sudo", "scope": "global",
                                       "status": "approved"})
    repo.save_account_approval("ap2", {"id": "ap2", "username": "deploy", "kind": "sudo", "scope": "global",
                                       "status": "pending"})                                # 대기 — 억제하지 않는다
    return store, repo


class AccountReportTests(unittest.TestCase):
    """N5 — 리포트 = 디렉터리 계정 + 서버·PC 로컬 계정(계정 탭과 같은 데이터·같은 판정)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.store, cls.repo = account_fixture()
        cls.client = _client(cls.store, cls.repo)
        cls.report = cls.client.get("/compliance/reports/account_privilege").json()
        cls.tab = cls.client.get("/accounts/overview").json()

    def test_directory_privileged_rule(self) -> None:
        priv = {a["username"]: a["is_privileged"] for a in self.report["accounts"]}
        self.assertEqual(priv, {"kim": True, "lee": True, "park": True, "ops": True, "choi": False})
        kim = next(a for a in self.report["accounts"] if a["username"] == "kim")
        self.assertEqual((kim["mori_role"], kim["groups"]), ("admin", ["grafana-admins", "zabbix-admins"]))
        self.assertEqual(self.report["summary"]["directory_privileged_accounts"], 4)
        ldap = next(c for c in self.client.get("/compliance/crosscheck").json()["checks"] if c["id"] == "ldap_summary")
        self.assertEqual(ldap["directory_privileged_accounts"], 4)   # 자산 대사도 같은 판정

    def test_local_section_equals_the_accounts_tab(self) -> None:
        s, tab = self.report["summary"], self.tab
        self.assertEqual((tab["summary"]["accounts"], tab["summary"]["privileged"]), (5, 3))
        self.assertEqual(tab["counts"], {"leaver": 1, "orphan_priv": 2, "unapproved_sudo": 1, "dormant": 1})
        self.assertEqual((s["local_accounts"], s["local_privileged"], s["local_hosts"]), (5, 3, 2))
        self.assertEqual(s["local_findings"], tab["counts"])
        self.assertEqual([(a["host_key"], a["username"], a["findings"]) for a in self.report["local_accounts"]],
                         [(a["host_key"], a["username"], a["findings"]) for a in tab["accounts"]])

    def test_monthly_report_account_figures_equal_the_accounts_tab(self) -> None:
        ident = self.client.get("/compliance/reports/monthly_operations").json()["identity"]
        self.assertEqual(ident, {"local_accounts": 5, "local_privileged": 3, "local_leaver": 1, "local_orphan_priv": 2,
                                 "local_unapproved_sudo": 1, "local_dormant": 1, "directory_accounts": 5,
                                 "directory_privileged_accounts": 4})
        self.assertEqual([str(v) for v in metric_invariants.check_all(lambda p: self.client.get(p).json(), ("I15",))], [])

    def test_i15_catches_a_report_that_misses_local_accounts(self) -> None:
        def broken(path: str) -> Any:
            d = self.client.get(path).json()
            if path == metric_invariants.REPORT_MONTHLY:
                d["identity"]["local_accounts"] = 1
            return d

        got = [str(v) for v in metric_invariants.check_all(broken, ("I15",))]
        self.assertEqual(got, ["I15: monthly report local_accounts vs accounts tab accounts: 1 != 5"])

    def test_csv_and_pdf_carry_both_sections(self) -> None:
        rows = list(csv.DictReader(io.StringIO(R.report_to_csv(self.report))))
        sections = [r["구분 / Section"] for r in rows]
        self.assertEqual((sections.count(R.SECTION_DIRECTORY), sections.count(R.SECTION_LOCAL)), (5, 5))
        kim = next(r for r in rows if r["구분 / Section"] == R.SECTION_DIRECTORY and r["사용자명"] == "kim")
        self.assertEqual((kim["특권여부"], kim["그룹"]), ("True", "grafana-admins,zabbix-admins"))
        deploy = next(r for r in rows if r["사용자명"] == "deploy")
        self.assertEqual((deploy["호스트 / Host"], deploy["sudo"], deploy["이상 판정 / Findings"]),
                         ("web01", "True", "orphan_priv|unapproved_sudo"))
        seen: list[tuple[str, int]] = []
        R._render_report_pdf_sections(self.report, lambda title, headers, body: seen.append((title, len(body))))
        self.assertEqual(seen, [(R.SECTION_DIRECTORY, 5), (R.SECTION_LOCAL, 5)])

    def test_local_account_figures_follow_the_account_view_role(self) -> None:
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        _LOGIN_FAILURES.clear()
        env = {"MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234",
               "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100"}
        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_DATABASE_URL": "", **env},
                        clear=False):
            store, repo = account_fixture()
            app = create_app(QueryService(store), state_repo=repo)
            got = {}
            for role in ("admin", "helpdesk"):
                c = TestClient(app)
                self.assertEqual(c.post("/auth/login", json={"username": role, "password": "1234"}).status_code, 200)
                got[role] = c.get("/compliance/reports/monthly_operations").json()["identity"]
                if role == "helpdesk":
                    self.assertEqual(c.post("/vulnerabilities/mark-duplicates", json={"apply": True}).status_code, 403)
        self.assertEqual(got["admin"]["local_accounts"], 5)
        self.assertEqual(got["helpdesk"], {"directory_accounts": 5, "directory_privileged_accounts": 4})


class LogCollectionReportTests(unittest.TestCase):
    """N6 — 호스트 수는 서로 다른 호스트, 미설정 소스도 행으로."""

    def setUp(self) -> None:
        aliases = [HostAlias(f"zbx-{i}", "server-web01", "zabbix", kind, value)
                   for i, (kind, value) in enumerate((("hostname", "web01"), ("ip", "10.0.0.1"), ("fqdn", "web01.lan")))]
        aliases.append(HostAlias("trv-1", "server-web01", "trivy", "hostname", "web01"))
        self.store = _store(host_aliases=aliases, source_syncs=[
            SourceSync("zabbix", "success", NOW, last_success_at=NOW),
            SourceSync("trivy", "success", NOW, last_success_at=NOW)])
        self.report = R.build_log_collection_report(QueryService(self.store))

    def test_host_count_is_distinct_hosts_not_alias_rows(self) -> None:
        by = {r["source"]: r for r in self.report["sources"]}
        self.assertEqual((by["zabbix"]["host_count"], by["trivy"]["host_count"]), (1, 1))   # alias 3행이어도 1대

    def test_unconfigured_sources_have_a_row_and_match_the_collector_table(self) -> None:
        by = {r["source"]: r for r in self.report["sources"]}
        table = build_metric_snapshot(self.store).sources.rows   # 진단 창 수집기 표와 같은 목록
        self.assertEqual(sorted(by), sorted(r["source"] for r in table))
        for src in ("fleet", "wazuh", "host_log"):
            self.assertEqual((by[src]["status_label"], by[src]["configured"]), (R.NOT_CONFIGURED, False), src)
        self.assertEqual(by["zabbix"]["status_label"], "success")
        s = self.report["summary"]
        self.assertEqual((s["total_sources"], s["not_configured_sources"], s["healthy_sources"]), (5, 3, 2))
        rows = list(csv.DictReader(io.StringIO(R.report_to_csv(self.report))))
        self.assertEqual({r["소스"]: r["상태"] for r in rows}["wazuh"], "미설정 / Not configured")


class ReportTimeLabelTests(unittest.TestCase):
    """N7 — 리포트의 시각은 UTC 이고 그렇게 적혀 있다."""

    @classmethod
    def setUpClass(cls) -> None:
        store, repo = account_fixture()
        store.vulnerabilities.extend(duplicate_vulns())
        store.source_syncs.append(SourceSync("zabbix", "success", NOW, last_success_at=NOW))
        store.host_aliases.append(HostAlias("z1", "server-web01", "zabbix", "hostname", "web01"))
        repo.save_risk_assessment("v-open", {"impact": 3, "likelihood": 3, "score": 9, "level": "매우높음",
                                             "treatment": "mitigate", "assessed_by": "kim",
                                             "assessed_at": "2026-12-18T07:21:25+00:00"})
        cls.client = _client(store, repo)
        cls.reports = {rt: cls.client.get(f"/compliance/reports/{rt}").json() for rt in R.REPORT_TYPES}

    def test_every_csv_time_column_says_utc_and_holds_z_values(self) -> None:
        checked = 0
        for rtype, report in self.reports.items():
            rows = list(csv.reader(io.StringIO(R.report_to_csv(report))))
            header, body = rows[0], rows[1:]
            self.assertTrue(body, rtype)
            for i, name in enumerate(header):
                values = [r[i] for r in body if ISO_TIME.match(r[i])]
                if not values:
                    continue
                checked += 1
                self.assertIn("(UTC)", name, f"{rtype}: {name}")
                self.assertTrue(all(v.endswith("Z") for v in values), f"{rtype}: {name} {values[:2]}")
            for name in header:   # 시각 열 이름인데 표기가 빠진 것(값이 비어 있어도)
                if re.search(r"일시|로그인|동기화|최종성공|설정일", name):
                    self.assertIn("(UTC)", name, f"{rtype}: {name}")
        self.assertGreaterEqual(checked, 5)   # 자산 · 계정(2) · 로그 수집(2) · 위험 대장

    def test_pdf_tables_use_the_same_utc_headers(self) -> None:
        for rtype, report in self.reports.items():
            seen: list[tuple[list[str], list[list[Any]]]] = []
            R._render_report_pdf_sections(report, lambda _t, headers, body, _s=seen: _s.append((headers, body)))
            for headers, body in seen:
                for i, name in enumerate(headers):
                    if any(isinstance(r[i], str) and ISO_TIME.match(r[i]) for r in body):
                        self.assertIn("(UTC)", name, f"{rtype}: {name}")

    @unittest.skipUnless(importlib.util.find_spec("reportlab"), "requires reportlab")
    def test_every_pdf_carries_the_utc_note(self) -> None:
        from reportlab.platypus import Paragraph, SimpleDocTemplate

        for rtype, report in self.reports.items():
            stories: list[list[Any]] = []
            with patch.object(SimpleDocTemplate, "build", lambda _doc, story, _s=stories: _s.append(story)):
                R.report_to_pdf(report)
            texts = [f.text for f in stories[0] if isinstance(f, Paragraph)]
            self.assertTrue(any(R.UTC_NOTE in t for t in texts), rtype)
            self.assertEqual(self.client.get(f"/compliance/reports/{rtype}?format=pdf").status_code, 200, rtype)

    def test_i12_covers_the_report_responses(self) -> None:
        for path in (metric_invariants.REPORT_ASSETS, metric_invariants.REPORT_ACCOUNTS, metric_invariants.REPORT_LOGS,
                     metric_invariants.REPORT_VULNS, metric_invariants.REPORT_MONTHLY):
            self.assertIn(path, metric_invariants.TIME_CHECKED)
        got = metric_invariants.check_all(lambda p: self.client.get(p).json(), ("I12",))
        self.assertEqual([str(v) for v in got if "/compliance/reports/" in str(v)], [])


@unittest.skipUnless(POSTGRES and PSYCOPG, "requires MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL")
class ResolvedReasonPostgresTests(unittest.TestCase):
    """037 — resolved_reason 저장·읽기, SQL 로 뽑은 식별 키로 같은 판정, 표시는 닫힌 행에만."""

    _DB = "mori_resolved_reason"

    @classmethod
    def setUpClass(cls) -> None:
        import time

        import psycopg
        from psycopg.conninfo import conninfo_to_dict, make_conninfo

        from mori_soc.repositories.state_postgres import PostgresStateRepository
        base = conninfo_to_dict(DATABASE_URL)
        for attempt in range(5):   # 앞 테스트의 연결이 남아 있으면 DROP/CREATE 가 간헐 실패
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
        state = PostgresStateRepository(cls.url)
        state.apply_schema()
        state.apply_schema()   # 두 번 적용해도 오류 없음(037 포함)

    @classmethod
    def tearDownClass(cls) -> None:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        with psycopg.connect(**conninfo_to_dict(DATABASE_URL), autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s "
                        "AND pid <> pg_backend_pid()", (cls._DB,))
            cur.execute(f"DROP DATABASE IF EXISTS {cls._DB}")

    def test_mark_roundtrip_and_report(self) -> None:
        import psycopg

        from mori_soc.repositories import PostgresRepository, snapshot_to_query_store
        repo = PostgresRepository(self.url)
        with psycopg.connect(self.url) as conn:
            migrations = conn.execute("SELECT success FROM schema_migrations WHERE version = "
                                      "'037_vulnerability_resolved_reason.sql'").fetchall()
        self.assertEqual(migrations, [(True,)])
        repo.save(Host("server-web01", "web01", status="online", last_seen_at=NOW))
        for v in duplicate_vulns():
            repo.save(v)
        rows = repo.vulnerability_identity_rows()
        self.assertEqual({r["key"] for r in rows}, {("web01", "web01", "usr/lib", "openssl", "1.0", "CVE-9", "")})
        ids = [r["vuln_id"] for r in superseded_duplicates(rows)]
        self.assertEqual(ids, ["v-old1", "v-old2"])

        # 스크립트가 부르는 API 경로 그대로 — DB 에서 읽고 DB 에 표시한다
        # 부팅 자동 정리는 끈다 — 여기서는 수동 경로(dry-run → apply)의 건수를 본다
        env = {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": self.url, "MORI_QUERY_CACHE_TTL": "0",
               "MORI_BOOT_DATA_CLEANUP": "false"}
        with patch.dict(os.environ, env, clear=False):
            client = TestClient(create_app(
                service_factory=lambda: QueryService(snapshot_to_query_store(repo.snapshot())),
                state_repo=InMemoryStateRepository()))
            dry = client.post("/vulnerabilities/mark-duplicates", json={"apply": False}).json()
            self.assertEqual((dry["count"], dry["marked"], dry["by_host"]), (2, 0, {"web01": 2}))
            self.assertTrue(all(v.resolved_reason is None for v in repo.snapshot().vulnerabilities))   # dry-run 은 그대로
            before = client.get("/compliance/reports/vulnerability_assessment").json()["summary"]
            self.assertEqual((before["total_vulnerabilities"], before["resolved_in_period"]), (1, 0))   # 표시 전에도 해결 아님
            done = client.post("/vulnerabilities/mark-duplicates", json={"apply": True}).json()
            self.assertEqual((done["count"], done["marked"]), (2, 2))
            after = client.get("/compliance/reports/vulnerability_assessment").json()["summary"]
            self.assertEqual((after["total_vulnerabilities"], after["resolved_in_period"]), (1, 0))
            self.assertEqual(client.post("/vulnerabilities/mark-duplicates", json={"apply": True}).json()["count"], 0)
        self.assertEqual(repo.mark_vulnerabilities_resolved_reason([*ids, "v-open"], DUPLICATE_SUPERSEDED), 0)   # 열린 행 · 표시된 행 제외
        self.assertEqual(len(repo.snapshot().vulnerabilities), 3)   # 지우지 않는다

        def load() -> dict[str, Vulnerability]:
            return {v.vuln_id: v for v in repo.snapshot().vulnerabilities}

        self.assertEqual({k: v.resolved_reason for k, v in load().items()},
                         {"v-old1": DUPLICATE_SUPERSEDED, "v-old2": DUPLICATE_SUPERSEDED, "v-open": None})
        svc = QueryService(snapshot_to_query_store(repo.snapshot()))
        s = R.build_vulnerability_report(svc)["summary"]
        self.assertEqual((s["total_vulnerabilities"], s["resolved_in_period"], s["duplicates_excluded"]), (1, 0, 2))
        self.assertEqual(R.build_monthly_operations_report(svc)["vulnerabilities"]["resolved_30d"], 0)

        repo.save(_vuln("v-old1", 20, 10))   # 닫힌 채 다시 저장(수집기는 이유를 모른다) → 표시 유지
        self.assertEqual(load()["v-old1"].resolved_reason, DUPLICATE_SUPERSEDED)
        repo.save(_vuln("v-old2", 20))       # 다시 열림 → 이유를 지운다
        self.assertEqual((load()["v-old2"].resolved_at, load()["v-old2"].resolved_reason), (None, None))


if __name__ == "__main__":
    unittest.main()
