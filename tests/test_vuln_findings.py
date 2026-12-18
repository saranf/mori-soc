"""취약점 "한 건"의 단위와 구간(services/vuln_findings) — 재스캔으로 행이 바뀌어도 숫자와 조치 기록이 흔들리지 않는다.

QA(2026-12-19): 열린 651건인데 30일 신규 8033 · 해결 7382(= 8033 − 651). 스캔할 때마다 같은 취약점이 새 행으로 들어오고
옛 행이 닫혀서, 행을 세던 통계가 재스캔 횟수만큼 부풀었다. 행 id 에 묶인 조치 계획·예외도 새 행으로 따라가지 못했다.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import patch

from mori_soc.models import Host, Vulnerability
from mori_soc.services.metrics import build_metric_snapshot
from mori_soc.services.query_service import InMemoryQueryStore, QueryService
from mori_soc.services.vuln_findings import (
    GRACE,
    build_episodes,
    build_finding_index,
    finding_key,
)

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
NOW = datetime(2026, 12, 19, 3, 0, tzinfo=timezone.utc)
NAMES = {"server-rohee": "rohee", "server-rohee-old": "rohee", "server-db": "db01"}


def _days(n: float) -> datetime:
    return NOW - timedelta(days=n)


def _v(vid: str, detected: float, resolved: float | None = None, *, cve: str = "CVE-2026-1", pkg: str = "stdlib",
       host: str = "server-rohee", sev: str = "high", version: str = "1.21.0", path: str = "usr/bin/app",
       fixed: str | None = None, source: str = "trivy") -> Vulnerability:
    return Vulnerability(vid, host, _days(detected), source=source, cve=cve, severity=sev, package_name=pkg,
                         installed_version=version, fixed_version=fixed,
                         resolved_at=None if resolved is None else _days(resolved),
                         raw_payload={"target": path})


def _store(vulns: list[Vulnerability]) -> InMemoryQueryStore:
    hosts = [Host("server-rohee", "rohee", status="online", last_seen_at=NOW),
             Host("server-db", "db01", status="online", last_seen_at=NOW)]
    return InMemoryQueryStore(hosts=hosts, vulnerabilities=vulns)


class FindingKeyTests(unittest.TestCase):
    def test_key_ignores_path_version_and_case(self) -> None:
        a = _v("a", 5, path="var/lib/docker/overlay2/aaa/diff/app", version="1.21.0")
        b = _v("b", 1, path="var/lib/docker/overlay2/bbb/diff/app", version="1.21.5", cve="cve-2026-1", pkg="StdLib")
        self.assertEqual(finding_key(a, "Rohee"), finding_key(b, "rohee"))

    def test_different_package_host_cve_or_source_is_a_different_finding(self) -> None:
        base = finding_key(_v("a", 5), "rohee")
        self.assertNotEqual(base, finding_key(_v("b", 5, pkg="openssl"), "rohee"))
        self.assertNotEqual(base, finding_key(_v("b", 5), "db01"))
        self.assertNotEqual(base, finding_key(_v("b", 5, cve="CVE-2026-2"), "rohee"))
        self.assertNotEqual(base, finding_key(_v("b", 5, source="fleet"), "rohee"))

    def test_rows_without_a_cve_are_never_merged(self) -> None:
        a, b = _v("a", 5, cve=""), _v("b", 5, cve="")
        self.assertNotEqual(finding_key(a, "rohee"), finding_key(b, "rohee"))


class EpisodeTests(unittest.TestCase):
    def _eps(self, *rows: Vulnerability):
        return build_episodes(list(rows), NAMES)

    def test_rescan_that_reopens_under_a_new_row_is_one_continuous_episode(self) -> None:
        # 스캔 1(20일 전) 행은 스캔 2 적재 때(10일 전) 닫혔고, 스캔 2 의 행은 그 직전(10.01일 전)에 탐지됐다
        eps = self._eps(_v("old", 20, 10), _v("new", 10.01))
        self.assertEqual(len(eps), 1)
        self.assertTrue(eps[0].is_open)
        self.assertEqual(eps[0].start, _days(20))                    # 최초 탐지는 첫 행의 시각
        self.assertEqual(eps[0].as_row().vuln_id, "new")              # 대표는 열린 행

    def test_a_gap_makes_a_new_episode(self) -> None:
        eps = sorted(self._eps(_v("fixed", 40, 30), _v("back", 5)), key=lambda e: e.start)
        self.assertEqual([(e.is_open, e.start) for e in eps], [(False, _days(40)), (True, _days(5))])
        self.assertEqual(eps[0].end, _days(30))

    def test_clock_skew_within_grace_still_continues(self) -> None:
        closed_at = NOW - timedelta(days=10)
        late = Vulnerability("new", "server-rohee", closed_at + GRACE - timedelta(minutes=1), source="trivy",
                             cve="CVE-2026-1", severity="high", package_name="stdlib")
        beyond = Vulnerability("new", "server-rohee", closed_at + GRACE + timedelta(minutes=1), source="trivy",
                               cve="CVE-2026-1", severity="high", package_name="stdlib")
        self.assertEqual(len(self._eps(_v("old", 20, 10), late)), 1)
        self.assertEqual(len(self._eps(_v("old", 20, 10), beyond)), 2)

    def test_many_rows_closed_together_end_one_episode(self) -> None:
        eps = self._eps(_v("a", 20, 10), _v("b", 15, 10), _v("c", 12, 10))
        self.assertEqual(len(eps), 1)
        self.assertEqual((eps[0].is_open, eps[0].end), (False, _days(10)))

    def test_result_does_not_depend_on_input_order(self) -> None:
        rows = [_v("a", 20, 10), _v("b", 10.01, 5), _v("c", 5.01), _v("x", 40, 30, pkg="openssl")]
        one = [(e.key, e.start, e.end, tuple(r.vuln_id for r in e.rows)) for e in build_episodes(rows, NAMES)]
        two = [(e.key, e.start, e.end, tuple(r.vuln_id for r in e.rows)) for e in build_episodes(rows[::-1], NAMES)]
        self.assertEqual(one, two)


class FindingIndexTests(unittest.TestCase):
    def test_same_package_in_many_paths_is_one_finding_with_locations(self) -> None:
        rows = [_v(f"r{i}", 3, path=f"opt/bin/tool{i}", version="1.21.0") for i in range(18)]
        fi = build_finding_index(rows, NAMES)
        self.assertEqual((len(fi.open), fi.rows_open), (1, 18))
        rep = fi.open[0]
        self.assertEqual(len(fi.locations[rep.vuln_id]), 18)
        self.assertEqual(fi.locations[rep.vuln_id][0]["path"], "opt/bin/tool0")
        self.assertTrue(all(fi.representative(r.vuln_id) == rep.vuln_id for r in rows))

    def test_representative_takes_the_highest_severity_and_first_detection(self) -> None:
        fi = build_finding_index([_v("a", 9, sev="medium"), _v("b", 2, sev="critical")], NAMES)
        self.assertEqual((fi.open[0].vuln_id, fi.open[0].severity, fi.open[0].detected_at), ("a", "critical", _days(9)))

    def test_same_hostname_under_two_host_ids_is_one_finding(self) -> None:
        fi = build_finding_index([_v("a", 9), _v("b", 2, host="server-rohee-old")], NAMES)
        self.assertEqual(len(fi.open), 1)

    def test_stored_record_follows_the_finding_and_latest_wins(self) -> None:
        fi = build_finding_index([_v("old", 20, 10), _v("new", 10.01)], NAMES)
        table = {"old": {"plan_text": "패치 예정", "updated_at": "2026-12-01T00:00:00Z"}}
        self.assertEqual(fi.stored("new", table)["plan_text"], "패치 예정")       # 닫힌 옛 행의 계획을 이어받는다
        table["new"] = {"plan_text": "", "updated_at": "2026-12-10T00:00:00Z"}
        self.assertEqual(fi.stored("new", table)["plan_text"], "")               # 최근 기록(비운 것)이 답
        self.assertEqual(fi.stored("old", table)["plan_text"], "")               # 어느 행 id 로 물어도 같다
        self.assertIsNone(fi.stored("new", {}))
        self.assertEqual(fi.stored("unknown-id", {"unknown-id": {"x": 1}}), {"x": 1})


class MetricsUseFindingsTests(unittest.TestCase):
    def _qa_churn(self, scans: int = 12, findings: int = 5) -> list[Vulnerability]:
        """QA 상황 재현 — 스캔마다 경로가 바뀌어 같은 취약점이 새 행으로 들어오고 직전 행은 닫힌다."""
        rows: list[Vulnerability] = []
        for s in range(scans):
            detected = scans - s                    # 스캔 s 는 (scans − s)일 전
            last = s == scans - 1
            for f in range(findings):
                rows.append(_v(f"s{s}-f{f}", detected + 0.01, None if last else detected - 1,
                               cve=f"CVE-2026-{f}", path=f"var/lib/docker/overlay2/layer{s}/diff/bin/app{f}"))
        return rows

    def test_rescan_churn_does_not_inflate_new_or_resolved(self) -> None:
        rows = self._qa_churn()
        m = build_metric_snapshot(_store(rows), now=NOW)
        self.assertEqual(len(rows), 60)
        self.assertEqual(len(m.vulns.open), 5)                        # 열린 건
        self.assertEqual(m.vulns.severity("all")["total"], 5)
        period = m.vuln_period
        self.assertEqual((len(period["new"]), len(period["resolved"])), (5, 0))   # 예전 계산이면 (60, 55)
        self.assertEqual(period["duplicates_excluded"], 55)           # 닫혔지만 해결이 아닌 행
        self.assertEqual(m.vulns.by_host["rohee"]["total"], 5)

    def test_real_fix_and_real_new_are_still_counted(self) -> None:
        rows = [*self._qa_churn(scans=3, findings=2),
                _v("fixed", 50, 3, cve="CVE-2026-90", pkg="openssl"),      # 실제 해결(기간 내)
                _v("old-fix", 90, 45, cve="CVE-2026-91", pkg="openssl"),   # 기간 밖 해결
                _v("ancient", 80, cve="CVE-2026-92", pkg="openssl")]       # 오래전부터 열림 → 신규 아님
        period = build_metric_snapshot(_store(rows), now=NOW).vuln_period
        self.assertEqual(sorted(v.cve for v in period["resolved"]), ["CVE-2026-90"])
        self.assertEqual(sorted(v.cve for v in period["new"]), ["CVE-2026-0", "CVE-2026-1"])

    def test_plan_on_a_superseded_row_still_applies_after_the_rescan(self) -> None:
        rows = [_v("old", 20, 10, sev="critical"), _v("new", 10.01, sev="critical")]
        actions = {"old": {"plan_text": "12월 패치", "plan_target_date": "2099-01-01", "updated_at": "2026-12-01T00:00:00Z"}}
        vm = build_metric_snapshot(_store(rows), now=NOW, vuln_actions=actions).vulns
        self.assertEqual(vm.state_of["new"], "planned")               # 예전엔 새 행이라 no_plan 으로 돌아갔다
        self.assertEqual(vm.stored_of["new"]["plan_text"], "12월 패치")
        self.assertEqual(vm.remediation_counts["planned"], 1)

    def test_stored_risk_assessment_follows_the_finding(self) -> None:
        rows = [_v("old", 20, 10), _v("new", 10.01)]
        register = {"old": {"impact": 1, "likelihood": 1, "score": 1, "level": "낮음", "treatment": "accept",
                            "updated_at": "2026-12-01T00:00:00Z"}}
        m = build_metric_snapshot(_store(rows), now=NOW, risk_register=register)
        item = m.risk.items[0]
        self.assertEqual((item["vuln_id"], item["assessed"], item["score"], item["treatment"]), ("new", True, 1, "accept"))
        self.assertEqual((item["package_name"], item["locations"]), ("stdlib", 1))

    def test_risk_register_lists_one_row_per_finding(self) -> None:
        rows = [_v(f"r{i}", 3, path=f"opt/bin/tool{i}") for i in range(18)]
        m = build_metric_snapshot(_store(rows), now=NOW)
        self.assertEqual(len(m.risk.items), 1)                        # 같은 CVE 가 18줄 반복되던 것
        self.assertEqual(m.risk.items[0]["locations"], 18)
        self.assertEqual(m.risk.summary("trivy")["total"], 1)


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class FindingActionRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        rows = [_v("old", 20, 10, sev="critical"), _v("new", 10.01, sev="critical"),
                _v("other", 5, cve="CVE-2026-7", pkg="openssl")]
        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": ""},
                        clear=False):
            self.c = TestClient(create_app(QueryService(_store(rows)), state_repo=InMemoryStateRepository()))

    def _action(self, vid: str) -> dict[str, Any]:
        return self.c.get(f"/vulnerabilities/{vid}/action").json()

    def test_plan_saved_on_one_row_is_read_from_any_row_of_the_finding(self) -> None:
        r = self.c.put("/vulnerabilities/old/plan", json={"plan_text": "교체", "plan_target_date": "2099-01-01"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self._action("new")["plan_text"], "교체")
        self.assertEqual(self._action("new")["vuln_id"], "new")
        self.assertEqual(self._action("other")["plan_text"], "")       # 다른 건은 영향 없음

    def test_exception_keeps_the_inherited_plan_and_clear_removes_the_inherited_exception(self) -> None:
        self.c.put("/vulnerabilities/old/plan", json={"plan_text": "교체", "plan_target_date": "2099-01-01"})
        self.c.put("/vulnerabilities/old/exception", json={"exception_until": "2099-06-30", "exception_reason": "벤더 대기"})
        got = self._action("new")
        self.assertEqual((got["plan_text"], got["exception_until"]), ("교체", "2099-06-30"))
        # 새 행에서 예외를 해제하면, 옛 행에 적혀 있던 예외가 되살아나지 않는다
        self.assertEqual(self.c.delete("/vulnerabilities/new/exception").status_code, 200)
        self.assertEqual(self._action("new")["exception_until"], "")
        self.assertEqual(self._action("old")["exception_until"], "")
        self.assertEqual(self._action("new")["plan_text"], "교체")      # 계획은 남는다

    def test_risk_assessment_saved_on_one_row_is_read_from_the_other(self) -> None:
        r = self.c.put("/vulnerabilities/old/risk", json={"impact": 1, "likelihood": 1, "treatment": "accept"})
        self.assertEqual(r.status_code, 200, r.text)
        got = self.c.get("/vulnerabilities/new/risk").json()
        self.assertEqual((got["suggested"], got["score"], got["treatment"], got["vuln_id"]), (False, 1, "accept", "new"))

    def test_assets_and_risk_screens_show_one_row_per_finding(self) -> None:
        trivy = self.c.get("/assets").json()["trivy"]["rows"]
        self.assertEqual(trivy[0]["total"], 2)                         # 행은 3개, 건은 2개
        summary = self.c.get("/vulnerabilities/risk-summary", params={"source": "trivy"}).json()
        self.assertEqual(summary["total"], 2)



class IdentityChurnSignalTests(unittest.TestCase):
    """식별 흔들림 신호(I16) — 같은 취약점이 스캔마다 새 행으로 들어오면 진단 표와 정합성 점검이 알린다."""

    def _rows(self, scans: int, findings: int = 5) -> list[Vulnerability]:
        rows: list[Vulnerability] = []
        for s in range(scans):
            detected, last = scans - s, s == scans - 1
            rows += [_v(f"s{s}-f{f}", detected + 0.01, None if last else detected - 1, cve=f"CVE-2026-{f}",
                        path=f"layer{s}/app{f}") for f in range(findings)]
        return rows

    def test_churn_is_flagged_and_stable_data_is_not(self) -> None:
        churn = build_metric_snapshot(_store(self._rows(12)), now=NOW).vuln_identity_churn
        self.assertEqual((churn["suspected"], churn["superseded_rows"], churn["open_findings"]), (True, 55, 5))
        calm = build_metric_snapshot(_store(self._rows(1) + [_v("fixed", 20, 3, cve="CVE-2026-90")]), now=NOW)
        self.assertEqual(calm.vuln_identity_churn, {"superseded_rows": 0, "open_findings": 5, "suspected": False})

    def test_real_fixes_are_not_churn(self) -> None:
        rows = [_v(f"f{i}", 40, 3, cve=f"CVE-2026-{i}") for i in range(60)]   # 60건을 실제로 고쳤다
        self.assertFalse(build_metric_snapshot(_store(rows), now=NOW).vuln_identity_churn["suspected"])

    @unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
    def test_invariant_i16_reports_it(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services import metric_invariants

        def violations(rows: list[Vulnerability]) -> list[str]:
            store = _store(rows)
            # NOW 가 고정이라 실제 시계와 30일 창이 어긋나지 않게 탐지 · 닫힘 시각을 지금 기준으로 옮긴다
            shift = datetime.now(tz=timezone.utc) - NOW
            store.vulnerabilities[:] = [
                Vulnerability(v.vuln_id, v.host_id, v.detected_at + shift, source=v.source, cve=v.cve,
                              severity=v.severity, package_name=v.package_name, installed_version=v.installed_version,
                              resolved_at=None if v.resolved_at is None else v.resolved_at + shift,
                              raw_payload=v.raw_payload) for v in store.vulnerabilities]
            with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": ""},
                            clear=False):
                c = TestClient(create_app(QueryService(store), state_repo=InMemoryStateRepository()))
            return [v.message for v in metric_invariants.check_all(lambda p: c.get(p).json(), only=("I16",))]

        self.assertEqual(violations(self._rows(1)), [])
        got = violations(self._rows(12))
        self.assertEqual(len(got), 1)
        self.assertIn("55 rows", got[0])

if __name__ == "__main__":
    unittest.main()
