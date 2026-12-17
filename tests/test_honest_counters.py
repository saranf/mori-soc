"""숫자·라벨 정직성 회귀 (B5·B13·B14·B19)."""
from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from mori_soc.api.payloads import _source_coverage, build_dashboard_payload
from mori_soc.models import Host, HostAlias, SourceSync
from mori_soc.services.query_service import InMemoryQueryStore, QueryService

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

    def test_event_source_has_no_sla(self) -> None:
        # B14 — code_review 는 148일 전 스캔이어도 "오래됨" 아님, SLA 없음
        self.assertFalse(self.rows["code_review"]["is_stale"])
        self.assertIsNone(self.rows["code_review"]["stale_threshold_seconds"])
        self.assertFalse(self.rows["zabbix"]["is_stale"])


class SummaryTests(unittest.TestCase):
    def test_sources_reporting_list_is_real(self) -> None:
        # B5 — 카드 부제는 실제로 보고 중인 소스만
        ov = build_dashboard_payload(QueryService(_store()))["overview"]
        self.assertEqual(ov["sources_reporting_list"], ["zabbix"])
        self.assertEqual(ov["sources_reporting"], 1)


class CoverageSourcesTests(unittest.TestCase):
    def test_lite_full_declare_sources(self) -> None:
        # B19 — lite/full 이 어떤 소스 집합으로 센 숫자인지 응답에 싣는다
        from mori_soc.services.control_catalog import _coverage
        cov = _coverage([{"evidence_sources": ["zabbix"]}, {"evidence_sources": ["fleet"]}], {"zabbix", "trivy"})
        self.assertEqual((cov["covered"], cov["total"], cov["sources"]), (1, 2, ["trivy", "zabbix"]))


if __name__ == "__main__":
    unittest.main()
