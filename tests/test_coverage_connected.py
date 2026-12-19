"""커버리지는 하나 — 지금 보고 중인 소스 기준(connected). 검토율은 다른 숫자(진행률)다.

QA(2026-12-19): 24.2%(lite) · 29.9%(full) · 29.9%(검토율)가 따로 떴다. full 은 연결하지 않은 소스까지 쳐서 검토율과 같았다.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from mori_soc.services import control_catalog
from mori_soc.services.control_catalog import build_tree

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
NOW = datetime.now(tz=timezone.utc)


class ConnectedCoverageTests(unittest.TestCase):
    def test_connected_is_only_present_when_sources_are_given(self) -> None:
        self.assertNotIn("connected", build_tree()["coverage"])
        cov = build_tree(connected_sources={"mori", "zabbix"})["coverage"]
        self.assertEqual(cov["connected"]["sources"], ["mori", "zabbix"])
        self.assertEqual(set(cov["connected"]), {"total", "covered", "pct", "sources"})

    def test_connected_never_exceeds_full_or_the_review_rate(self) -> None:
        cov = build_tree(connected_sources={"mori", "zabbix", "trivy"})["coverage"]
        self.assertLessEqual(cov["connected"]["covered"], cov["full"]["covered"])
        self.assertLessEqual(cov["connected"]["covered"], cov["review"]["reviewed"])   # 검토 완료 통제만 센다
        self.assertEqual(cov["connected"], {**cov["lite"]})                             # lite = 같은 세 소스

    def test_unconnected_sources_do_not_count(self) -> None:
        nothing = build_tree(connected_sources=set())["coverage"]["connected"]
        self.assertEqual((nothing["covered"], nothing["pct"]), (0, 0.0))
        everything = build_tree(connected_sources=set(control_catalog._FULL_SOURCES))["coverage"]
        self.assertEqual(everything["connected"]["covered"], everything["full"]["covered"])


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class TreeRouteCoverageTests(unittest.TestCase):
    def _tree(self, **env: str) -> dict:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.models import Host, HostAlias
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        store = InMemoryQueryStore(
            hosts=[Host("server-a", "a", status="online", last_seen_at=NOW)],
            host_aliases=[HostAlias("al", "server-a", "zabbix", "host", "a")])
        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": "",
                                     "MORI_LOKI_URL": "", **env}, clear=False):
            c = TestClient(create_app(QueryService(store), state_repo=InMemoryStateRepository()))
            return c.get("/controls/tree").json()

    def test_route_counts_by_the_sources_that_report_here(self) -> None:
        cov = self._tree()["coverage"]
        self.assertEqual(cov["connected"]["sources"], ["mori", "zabbix"])    # wazuh · fleet · trivy 는 이 환경에 없다
        self.assertLessEqual(cov["connected"]["pct"], cov["lite"]["pct"])

    def test_loki_counts_once_configured(self) -> None:
        cov = self._tree(MORI_LOKI_URL="http://loki:3100")["coverage"]
        self.assertIn("loki", cov["connected"]["sources"])


class CoverageDefinitionTests(unittest.TestCase):
    def test_both_numbers_have_their_own_definition(self) -> None:
        from mori_soc.services.metrics import DEFINITIONS
        self.assertIn("보고 중인 수집 소스", DEFINITIONS["coverage"]["ko"])
        self.assertIn("커버리지와 다른 숫자", DEFINITIONS["catalog_review"]["ko"])


if __name__ == "__main__":
    unittest.main()
