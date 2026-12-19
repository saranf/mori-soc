"""숫자·라벨 정직성 회귀 (B5·B13·B14·B19)."""
from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from mori_soc.api.payloads import _source_coverage, build_dashboard_payload
from mori_soc.models import Host, HostAlias, SourceSync, Vulnerability
from mori_soc.services.query_service import InMemoryQueryStore, QueryService
from mori_soc.services.risk_assessment import host_risk_scores

NOW = datetime.now(tz=timezone.utc)


def _store() -> InMemoryQueryStore:
    return InMemoryQueryStore(
        hosts=[Host(host_id="h1", hostname="rohee", status="online", last_seen_at=NOW)],
        host_aliases=[HostAlias(alias_id="a1", host_id="h1", source="zabbix", alias_type="hostname", alias_value="rohee")],
        source_syncs=[
            SourceSync(source="zabbix", status="success", last_sync_at=NOW, last_success_at=NOW),
            SourceSync(source="code_review", status="success", last_sync_at=NOW - timedelta(days=148),
                       last_success_at=NOW - timedelta(days=148)),
        ],
    )


class SourceCoverageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rows = {r["source"]: r for r in _source_coverage(_store())}

    def test_unconfigured_source_is_inactive_not_stale(self) -> None:
        # B13 — 수집 기록이 없는 fleet/wazuh/host_log 는 "미설정"만, "오래됨" 아님
        for src in ("fleet", "wazuh", "host_log"):
            self.assertEqual(self.rows[src]["status"], "inactive", src)
            self.assertFalse(self.rows[src]["is_stale"], src)

    def test_event_source_goes_stale_after_90_days(self) -> None:
        # B14 는 "기준 없음"이었다 → 148일 전 스캔이 "성공"으로만 보였다(QA 2026-12-19). 90일 넘으면 오래됨.
        self.assertTrue(self.rows["code_review"]["is_stale"])
        self.assertTrue(self.rows["code_review"]["needs_attention"])
        self.assertEqual(self.rows["code_review"]["stale_threshold_seconds"], 90 * 86400)
        self.assertFalse(self.rows["zabbix"]["is_stale"])

    def test_event_source_within_90_days_is_not_stale(self) -> None:
        # 스캔할 때만 보내는 소스라 주기가 없다 — 두 달 전 스캔은 아직 오래된 것이 아니다
        store = _store()
        store.source_syncs[:] = [s if s.source != "code_review" else SourceSync(
            source="code_review", status="success", last_sync_at=NOW - timedelta(days=60),
            last_success_at=NOW - timedelta(days=60)) for s in store.source_syncs]
        rows = {r["source"]: r for r in _source_coverage(store)}
        self.assertFalse(rows["code_review"]["is_stale"])

    def test_threshold_follows_the_poller_env_variable(self) -> None:
        import os
        from unittest.mock import patch
        with patch.dict(os.environ, {"MORI_ZABBIX_STALE_SECONDS": "900", "MORI_CODE_REVIEW_STALE_SECONDS": "bogus"},
                        clear=False):
            rows = {r["source"]: r for r in _source_coverage(_store())}
        self.assertEqual(rows["zabbix"]["stale_threshold_seconds"], 900)                 # 폴러와 같은 변수
        self.assertEqual(rows["code_review"]["stale_threshold_seconds"], 90 * 86400)     # 잘못된 값은 기준표


class SummaryTests(unittest.TestCase):
    def test_sources_reporting_list_is_real(self) -> None:
        # B5 — 카드 부제는 실제로 보고 중인 소스만
        ov = build_dashboard_payload(QueryService(_store()))["overview"]
        # N1 — 호스트 없는 소스(code_review)도 수집 기록이 있으면 보고 중. 미설정(fleet 등)만 빠진다
        self.assertEqual(ov["sources_reporting_list"], ["zabbix", "code_review"])
        self.assertEqual(ov["sources_reporting"], 2)

    def test_healthy_collectors_never_exceed_reporting_sources(self) -> None:
        # N1 — "정상 수집기 4 / 보고 중 2개 가운데" 회귀: 두 숫자가 같은 모집단이어야 한다
        store = InMemoryQueryStore(
            hosts=[Host(host_id=f"h{i}", hostname=f"srv-{i}", status="online", last_seen_at=NOW) for i in (1, 2)],
            host_aliases=[HostAlias(alias_id=f"a{i}", host_id=f"h{i}", source="zabbix", alias_type="hostname",
                                    alias_value=f"srv-{i}") for i in (1, 2)],
            source_syncs=[
                SourceSync(source="zabbix", status="success", last_sync_at=NOW, last_success_at=NOW),
                SourceSync(source="ldap", status="success", last_sync_at=NOW, last_success_at=NOW),
                SourceSync(source="code_review", status="success", last_sync_at=NOW, last_success_at=NOW),
                SourceSync(source="trivy", status="success", last_sync_at=NOW - timedelta(days=90),
                           last_success_at=NOW - timedelta(days=90)),   # 오래됨 — 보고 중이지만 정상은 아님
            ],
        )
        payload = build_dashboard_payload(QueryService(store))
        ov, details = payload["overview"], payload["overview_details"]
        self.assertEqual(ov["sources_reporting_list"], ["zabbix", "trivy", "ldap", "code_review"])
        self.assertEqual((ov["sources_healthy"], ov["sources_reporting"]), (3, 4))
        self.assertLessEqual(ov["sources_healthy"], ov["sources_reporting"])
        # 카드 숫자 = 상세 목록 = 진단 창 수집기 표(source_coverage)에서 '미설정'이 아닌 행
        self.assertEqual([r["source"] for r in details["sources_reporting"]], ov["sources_reporting_list"])
        self.assertEqual([r["source"] for r in payload["source_coverage"] if r["status"] != "inactive"],
                         ov["sources_reporting_list"])
        healthy = [r["source"] for r in details["sources_healthy"]]
        self.assertEqual(healthy, ["zabbix", "ldap", "code_review"])
        self.assertLessEqual(set(healthy), set(ov["sources_reporting_list"]))


def _vuln(vuln_id: str, severity: str, *, host_id: str = "h1", resolved: bool = False) -> Vulnerability:
    return Vulnerability(vuln_id=vuln_id, host_id=host_id, detected_at=NOW, source="trivy", cve=vuln_id,
                         severity=severity, resolved_at=NOW if resolved else None)


class HostRiskScoreTests(unittest.TestCase):
    """N3 — 호스트 위험점수 = 열린 취약점 위험 매트릭스 점수(1~9)의 최댓값. 저장하지 않고 읽을 때 계산."""

    OWNERS = {"db-01": {"importance": "중"}}   # 영향도 2 → high(발생가능성 3) = 6점, medium(2) = 4점

    def _risk(self, vulns: list[Vulnerability]) -> dict:
        return host_risk_scores(vulns, {"h1": "db-01", "h2": "web-01"}, asset_owners=self.OWNERS,
                                vuln_actions={}, risk_register={})

    def test_max_of_open_vulns_and_score_goes_down(self) -> None:
        self.assertEqual(self._risk([_vuln("v6", "high"), _vuln("v4", "medium")])["db-01"],
                         {"score": 6, "level": "높음"})
        # 6점 취약점이 닫히면 4점으로 내려간다 (예전 GREATEST upsert 는 내려갈 수 없었다)
        self.assertEqual(self._risk([_vuln("v6", "high", resolved=True), _vuln("v4", "medium")])["db-01"],
                         {"score": 4, "level": "중간"})

    def test_host_without_open_vulns_is_zero(self) -> None:
        store = InMemoryQueryStore(
            hosts=[Host(host_id="h1", hostname="db-01", risk_score=85), Host(host_id="h2", hostname="web-01")],
            vulnerabilities=[_vuln("v6", "high"), _vuln("v4", "medium")],
        )
        risk = self._risk(store.vulnerabilities)
        rows = {r["hostname"]: r for r in build_dashboard_payload(QueryService(store), host_risk=risk)["risk_summary"]}
        self.assertEqual((rows["db-01"]["risk_score"], rows["db-01"]["risk_level"]), (6, "높음"))   # 저장된 85 는 무시
        self.assertEqual(rows["web-01"]["risk_score"], 0)
        # 위험 열람 권한이 없는 요청(host_risk=None)에는 점수를 싣지 않는다 — 0 으로 보이지 않게
        hidden = build_dashboard_payload(QueryService(store))["risk_summary"]
        self.assertTrue(all(r["risk_score"] is None for r in hidden))

    def test_admin_console_agrees_with_vulnerability_tab(self) -> None:
        try:
            from fastapi.testclient import TestClient
        except Exception:   # noqa: BLE001
            self.skipTest("requires fastapi")
        from mori_soc.api.server import create_app
        store = InMemoryQueryStore(
            hosts=[Host(host_id="h1", hostname="db-01"), Host(host_id="h2", hostname="web-01")],
            vulnerabilities=[_vuln("v6", "high"), _vuln("v4", "medium"), _vuln("w1", "low", host_id="h2")],
        )
        client = TestClient(create_app(service=QueryService(store)))
        # 평가를 저장해 자동 제안과 다르게 만든다 — 두 화면 모두 저장된 값을 따라야 한다
        r = client.put("/vulnerabilities/w1/risk", json={"impact": 3, "likelihood": 3, "treatment": "mitigate"})
        self.assertEqual(r.status_code, 200, r.text)
        tab: dict[str, int] = {}
        for it in client.get("/vulnerabilities/risk-summary").json()["items"]:
            tab[it["hostname"]] = max(tab.get(it["hostname"], 0), it["score"])
        summary = client.get("/dashboard/summary").json()
        console = {r["hostname"]: r["risk_score"] for r in summary["risk_summary"]}
        self.assertEqual(console, tab)
        self.assertEqual(console["web-01"], 9)
        self.assertEqual({r["hostname"]: r["risk_score"] for r in summary["latest_status"]}, tab)


class CoverageSourcesTests(unittest.TestCase):
    def test_lite_full_declare_sources(self) -> None:
        # B19 — lite/full 이 어떤 소스 집합으로 센 숫자인지 응답에 싣는다
        from mori_soc.services.control_catalog import _coverage
        controls = [{"evidence_sources": ["zabbix"], "status": "reviewed"}, {"evidence_sources": ["fleet"], "status": "reviewed"},
                    {"evidence_sources": ["trivy"], "status": "draft"}]   # 초안은 소스가 적혀 있어도 커버리지에 세지 않는다
        cov = _coverage(controls, {"zabbix", "trivy"})
        self.assertEqual((cov["covered"], cov["total"], cov["sources"]), (1, 3, ["trivy", "zabbix"]))


if __name__ == "__main__":
    unittest.main()
