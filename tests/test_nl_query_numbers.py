"""자연어 질의 — 화면과 같은 수를 답하고, 질의어를 호스트명으로 잡지 않고, 예시는 이 환경에 있는 대상만 가리킨다.

QA(2026-12-19): "취약점 많은 호스트 top 5" → hostname "top", "취약점 많은 호스트" → rohee 8033(닫힌 행까지),
"최근 7일 trivy high" → 1229(열린 high 이상은 109), 예시 버튼은 host-1 · mbp-01 · wazuh(이 환경에 없음).
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from mori_soc.api.contracts import QueryRequest, QueryScope
from mori_soc.models import Alert, Host, HostAlias, SourceSync, Vulnerability
from mori_soc.services.intent_parser import (
    EXAMPLE_TEMPLATES,
    NaturalLanguageQueryParser,
    guide_example_items,
)
from mori_soc.services.metrics import build_metric_snapshot
from mori_soc.services.query_service import InMemoryQueryStore, QueryService

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
NOW = datetime.now(tz=timezone.utc)


def _days(n: float) -> datetime:
    return NOW - timedelta(days=n)


def _v(vid: str, detected: float, resolved: float | None = None, *, cve: str, sev: str = "high", host: str = "server-rohee",
       pkg: str = "stdlib", source: str = "trivy") -> Vulnerability:
    return Vulnerability(vid, host, _days(detected), source=source, cve=cve, severity=sev, package_name=pkg,
                         resolved_at=None if resolved is None else _days(resolved))


def _store(vulns: list[Vulnerability] | None = None, **kw) -> InMemoryQueryStore:
    hosts = [Host("server-rohee", "rohee · rohigraphy.co.kr", status="online", last_seen_at=NOW),
             Host("server-zbx", "zabbix-server", status="offline", last_seen_at=NOW)]
    aliases = [HostAlias("a1", "server-rohee", "zabbix", "host", "rohee"),
               HostAlias("a2", "server-zbx", "zabbix", "host", "zabbix-server")]
    return InMemoryQueryStore(hosts=hosts, host_aliases=aliases, vulnerabilities=vulns or [], **kw)


def _churned(scans: int = 6, per_scan: int = 4) -> list[Vulnerability]:
    """스캔마다 같은 취약점이 새 행으로 들어오고 직전 행은 닫힌 상태(열린 것은 마지막 스캔의 per_scan 건)."""
    rows = []
    for s in range(scans):
        detected, last = scans - s, s == scans - 1
        rows += [_v(f"s{s}-{i}", detected + 0.01, None if last else detected - 1, cve=f"CVE-2026-{i}") for i in range(per_scan)]
    return rows


class HostnameExtractionTests(unittest.TestCase):
    def _host(self, text: str) -> str | None:
        return NaturalLanguageQueryParser().interpret(text).request.scope.hostname

    def test_query_words_are_not_hostnames(self) -> None:
        for text in ("취약점 많은 호스트 top 5", "Top 5 most vulnerable hosts", "호스트 high 취약점", "trivy 호스트 보여줘",
                     "7d 호스트 이력", "오프라인 호스트 보여줘", "최근 7일 trivy high 취약점 보여줘", "host top10"):
            self.assertIsNone(self._host(text), text)

    def test_real_hostnames_are_still_found(self) -> None:
        self.assertEqual(self._host("mbp-01 호스트 최근 활동 보여줘"), "mbp-01")
        self.assertEqual(self._host("rohee 타임라인 보여줘"), "rohee")
        self.assertEqual(self._host("show high host web01"), "web01")          # 첫 후보(high)는 예약어 → 다음 후보
        self.assertEqual(self._host("'rohee · rohigraphy.co.kr' 타임라인 보여줘"), "rohee · rohigraphy.co.kr")
        self.assertEqual(self._host("hostname=top 타임라인"), "top")            # 명시한 이름은 그대로 믿는다

    def test_top_n_still_sets_the_limit(self) -> None:
        r = NaturalLanguageQueryParser().interpret("취약점 많은 호스트 top 5")
        self.assertEqual((r.request.intent, r.request.filters.get("limit")), ("top_vulnerable_hosts", 5))


class VulnerabilityAnswerTests(unittest.TestCase):
    def _run(self, store: InMemoryQueryStore, intent: str, **scope):
        return QueryService(store).execute(QueryRequest(intent=intent, scope=QueryScope(**{"time_range": "7d", **scope})))

    def test_top_hosts_counts_open_findings_like_the_assets_screen(self) -> None:
        store = _store(_churned() + [_v("z1", 3, cve="CVE-2026-50", host="server-zbx", sev="critical")])
        res = self._run(store, "top_vulnerable_hosts")
        self.assertIn("rohee · rohigraphy.co.kr(4)", res.summary)             # 행은 24개, 열린 건은 4
        self.assertIn("zabbix-server(1)", res.summary)
        by_host = build_metric_snapshot(store).vulns.by_host
        self.assertEqual(res.meta["open_total"], sum(h["total"] for h in by_host.values()))   # 화면과 같은 합
        self.assertEqual(res.meta["scope"], "open")

    def test_top_hosts_honours_source_and_severity(self) -> None:
        store = _store([_v("a", 3, cve="CVE-1", sev="critical"), _v("b", 3, cve="CVE-2", sev="low"),
                        _v("c", 3, cve="CVE-3", sev="critical", source="fleet", host="server-zbx")])
        self.assertEqual(self._run(store, "top_vulnerable_hosts", source="trivy").meta["open_total"], 2)
        self.assertEqual(self._run(store, "top_vulnerable_hosts", severity="critical").meta["open_total"], 2)
        self.assertEqual(self._run(store, "top_vulnerable_hosts", source="trivy", severity="critical").meta["open_total"], 1)

    def test_new_high_says_new_and_still_open_and_open_total(self) -> None:
        rows = [*_churned(scans=6, per_scan=4),                            # 6일 전 처음 탐지 → 신규 4, 재스캔 행은 세지 않는다
                _v("old", 60, cve="CVE-2026-70"),                          # 오래전부터 열림 → 신규 아님, 열림 전체에는 포함
                _v("gone", 3, 1, cve="CVE-2026-71"),                       # 이번 주에 생겼다가 해결 → 신규지만 열림 아님
                _v("low", 2, cve="CVE-2026-72", sev="low")]                # 심각도 밖
        res = self._run(_store(rows), "new_high_vulns", source="trivy")
        self.assertEqual((res.meta["new"], res.meta["new_open"], res.meta["open_total"]), (5, 4, 5))
        self.assertIn("5건이고, 그중 4건이 아직 열려", res.summary)
        self.assertIn("전체: 5건", res.summary)


class GuideExampleTests(unittest.TestCase):
    def _ids(self, store) -> list[str]:
        return [e["id"] for e in guide_example_items(store)]

    def test_without_data_only_name_free_examples(self) -> None:
        self.assertEqual(self._ids(None), ["offline", "top_vuln", "risky", "collection"])
        self.assertEqual(self._ids(InMemoryQueryStore()), ["offline", "top_vuln", "risky", "collection"])

    def test_examples_use_this_environments_hosts_and_sources(self) -> None:
        store = _store(_churned(scans=1), alerts=[
            Alert("al-1", "zabbix", NOW, "agent down", host_id="server-zbx", severity="high")],
            source_syncs=[SourceSync(source="zabbix", status="success", last_sync_at=NOW, last_success_at=NOW)])
        items = {e["id"]: e for e in guide_example_items(store)}
        self.assertEqual(items["alerts"]["params"], {"source": "zabbix"})      # wazuh 는 이 환경에 없다
        self.assertEqual(items["new_vulns"]["params"], {"source": "trivy"})
        self.assertEqual(items["timeline"]["params"], {"host": "zabbix-server"})   # 경보가 있는 실제 호스트
        self.assertNotIn("fleet_checkin", items)
        self.assertNotIn("fleet_query", items)
        text = " ".join(e["text"] for e in items.values())
        for ghost in ("host-1", "mbp-01", "wazuh"):
            self.assertNotIn(ghost, text)

    def test_every_example_is_understood_by_the_parser_with_its_host(self) -> None:
        store = _store(_churned(scans=1))
        for e in guide_example_items(store):
            r = NaturalLanguageQueryParser().interpret(e["text"])
            self.assertTrue(r.recognized, e["text"])
            if "host" in e["params"]:                                         # 공백 · 특수문자 이름은 따옴표로 감싸 그대로 읽힌다
                self.assertEqual(r.request.scope.hostname, "rohee · rohigraphy.co.kr", e["text"])
            else:
                self.assertIsNone(r.request.scope.hostname, e["text"])

    def test_template_ids_have_translations_for_both_pages_and_languages(self) -> None:
        from mori_soc.api import i18n
        src = open(i18n.__file__, encoding="utf-8").read()
        for ns in ("dash", "admin"):
            for key in EXAMPLE_TEMPLATES:
                self.assertEqual(src.count(f'"{ns}.dyn.nlq_ex.{key}"'), 2, f"{ns}.{key}")   # ko + en
        self.assertNotIn('nlq_ex.0"', src)


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class InterpretRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": ""},
                        clear=False):
            self.c = TestClient(create_app(QueryService(_store(_churned(scans=1))), state_repo=InMemoryStateRepository()))

    def test_interpret_returns_examples_for_this_environment(self) -> None:
        data = self.c.post("/interpret", json={"text": "취약점 많은 호스트 top 5"}).json()
        self.assertIsNone(data["scope"]["hostname"])
        ids = [e["id"] for e in data["guide_example_items"]]
        self.assertEqual(ids[:3], ["offline", "alerts", "timeline"])              # zabbix 가 보고 중 → 경보 예시도 zabbix 로
        self.assertNotIn("fleet_query", ids)
        self.assertEqual(data["guide_examples"], [e["text"] for e in data["guide_example_items"]])

    def test_unknown_hostname_is_flagged(self) -> None:
        data = self.c.post("/interpret", json={"text": "web99 타임라인 보여줘"}).json()
        self.assertEqual(data["scope"]["hostname"], "web99")
        self.assertTrue(any("수집된 호스트 이름이 아닙니다" in w for w in data["warnings"]))
        ok = self.c.post("/interpret", json={"text": "rohee 타임라인 보여줘"}).json()     # 별칭으로 아는 이름
        self.assertFalse(any("수집된 호스트" in w for w in ok["warnings"]))

    def test_pages_embed_real_examples(self) -> None:
        html = self.c.get("/ui").text
        self.assertIn('"id": "timeline"', html)
        self.assertNotIn("mbp-01", html)
        self.assertNotIn("host-1 ", html)


if __name__ == "__main__":
    unittest.main()
