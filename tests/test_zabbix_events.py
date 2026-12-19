import json
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from unittest.mock import patch

from mori_soc.collectors import ZabbixEventCollector


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class ZabbixEventCollectorApiTests(unittest.TestCase):
    def test_collect_problem_lines_prefers_nested_host_aliases_over_problem_name(self) -> None:
        collector = ZabbixEventCollector(
            problem_lines=[
                '{"eventid":"12345","clock":"1710160500","hosts":[{"hostid":"10001","name":"mbp-01"}],'
                '"name":"Agent timeout","severity":"4","triggerid":"99001"}'
            ]
        )

        record = collector.collect_problem_lines(collector._problem_lines)[0]
        normalized = list(collector.normalize(record))[0]

        self.assertEqual(record.host_aliases[0], "mbp-01")
        self.assertNotIn("Agent timeout", record.host_aliases)
        self.assertEqual(normalized.normalized["host_id"], "mbp-01")

    def test_severity_mapping_zabbix_to_normalized(self) -> None:
        # Zabbix priority 0~5 → MORI severity 매핑 (0/1=info, 2=low, 3=medium, 4=high, 5=critical)
        expected = {"0": "info", "1": "info", "2": "low", "3": "medium", "4": "high", "5": "critical"}
        for zsev, want in expected.items():
            collector = ZabbixEventCollector(
                problem_lines=['{"eventid":"1","clock":"1710160500","name":"P","severity":"%s","triggerid":"9"}' % zsev]
            )
            record = collector.collect_problem_lines(collector._problem_lines)[0]
            normalized = list(collector.normalize(record))[0]
            self.assertEqual(normalized.normalized["severity"], want, f"zabbix severity {zsev}")

    def test_active_problem_has_no_resolved_at(self) -> None:
        collector = ZabbixEventCollector(
            problem_lines=['{"eventid":"1","clock":"1710160500","name":"CPU high","severity":"4",'
                           '"triggerid":"9","r_eventid":"0"}']
        )
        record = collector.collect_problem_lines(collector._problem_lines)[0]
        normalized = list(collector.normalize(record))[0]
        self.assertIsNone(normalized.normalized["resolved_at"])

    def test_resolved_problem_sets_resolved_at_from_r_clock(self) -> None:
        from datetime import datetime, timezone
        collector = ZabbixEventCollector(
            problem_lines=['{"eventid":"1","clock":"1710160500","name":"CPU high","severity":"4",'
                           '"triggerid":"9","r_eventid":"555","r_clock":"1710164100"}']
        )
        record = collector.collect_problem_lines(collector._problem_lines)[0]
        normalized = list(collector.normalize(record))[0]
        resolved = normalized.normalized["resolved_at"]
        self.assertEqual(resolved, datetime.fromtimestamp(1710164100, tz=timezone.utc))
        # 매퍼를 통과하면 Alert.resolved_at 로 전달된다
        from mori_soc.services.normalization import EnvelopeEntityMapper
        entities = EnvelopeEntityMapper().map_envelope(normalized)
        alert = [e for e in entities if e.__class__.__name__ == "Alert"][0]
        self.assertEqual(alert.resolved_at, resolved)

    def test_collect_api_fetches_problem_hosts_via_trigger_get(self) -> None:
        collector = ZabbixEventCollector(api_url="http://zabbix.example/api_jsonrpc.php", token="api-token")
        calls: list[tuple[str, dict[str, object]]] = []

        def fake_api_call(method: str, params: dict[str, object], *, auth: str | None = None):
            self.assertEqual(auth, "api-token")
            calls.append((method, params))
            if method == "host.get":
                return [{"hostid": "20084", "host": "srv-01", "name": "srv-01", "status": "0", "interfaces": []}]
            if method == "problem.get":
                return [{"eventid": "30001", "clock": "1710160500", "name": "CPU load high", "severity": "4", "objectid": "99001"}]
            if method == "trigger.get":
                return [{"triggerid": "99001", "hosts": [{"hostid": "20084", "host": "srv-01", "name": "srv-01"}]}]
            raise AssertionError(f"unexpected method: {method}")

        with patch.object(collector, "_api_call", side_effect=fake_api_call):
            records = collector._collect_api()

        self.assertEqual([method for method, _ in calls], ["host.get", "host.get", "problem.get", "problem.get", "trigger.get"])
        # type 으로 에이전트 인터페이스를 가리고, error · errors_from 으로 "언제부터 · 왜 불가"를 적는다
        self.assertEqual(calls[1][1]["selectInterfaces"], ["ip", "available", "type", "error", "errors_from"])
        self.assertEqual(calls[1][1]["selectInventory"], ["os", "os_short"])             # 플랫폼 칸 — 인벤토리의 OS
        self.assertNotIn("recent", calls[2][1])   # 열린 문제 먼저 — 최근 해결분이 limit 을 채워도 잘리지 않게
        self.assertIs(calls[3][1]["recent"], True)
        self.assertEqual(calls[1][1]["hostids"], ["20084"])   # id 목록 → 묶음 상세 조회(한도에 잘리지 않음)
        self.assertNotIn("selectHosts", calls[2][1])
        self.assertEqual(calls[4][1]["triggerids"], ["99001"])
        self.assertEqual(calls[4][1]["selectHosts"], ["hostid", "host", "name"])
        self.assertEqual(len(records), 2)   # 두 problem.get 이 같은 문제를 줘도 한 번만
        self.assertEqual(records[1].record_type, "problem")
        self.assertEqual(records[1].host_aliases[0], "srv-01")
        self.assertIn("srv-01", records[1].host_aliases)
        self.assertIn("20084", records[1].host_aliases)
        self.assertNotIn("CPU load high", records[1].host_aliases)
        self.assertEqual(records[1].payload["triggerid"], "99001")

    def test_api_call_uses_bearer_header_for_token_auth(self) -> None:
        collector = ZabbixEventCollector(api_url="http://zabbix.example/api_jsonrpc.php", token="api-token")
        captured_requests = []

        def fake_urlopen(req, timeout=0):
            del timeout
            captured_requests.append(req)
            return _FakeResponse({"jsonrpc": "2.0", "result": [{"hostid": "20084"}], "id": 1})

        with patch("mori_soc.collectors.zabbix_events.request.urlopen", side_effect=fake_urlopen):
            result = collector._api_call("host.get", {"output": ["hostid"]}, auth="api-token")

        self.assertEqual(result, [{"hostid": "20084"}])
        payload = json.loads(captured_requests[0].data.decode("utf-8"))
        headers = {key.lower(): value for key, value in captured_requests[0].header_items()}
        self.assertNotIn("auth", payload)
        self.assertEqual(headers["authorization"], "Bearer api-token")

    def test_api_call_retries_with_header_when_body_auth_is_rejected(self) -> None:
        collector = ZabbixEventCollector(
            api_url="http://zabbix.example/api_jsonrpc.php",
            username="Admin",
            password="secret",
        )
        captured_requests = []

        def fake_urlopen(req, timeout=0):
            del timeout
            captured_requests.append(req)
            if len(captured_requests) == 1:
                return _FakeResponse(
                    {
                        "jsonrpc": "2.0",
                        "error": {
                            "code": -32600,
                            "message": "Invalid request.",
                            "data": 'Invalid parameter "/": unexpected parameter "auth".',
                        },
                        "id": 1,
                    }
                )
            return _FakeResponse({"jsonrpc": "2.0", "result": [{"eventid": "12345"}], "id": 1})

        with patch("mori_soc.collectors.zabbix_events.request.urlopen", side_effect=fake_urlopen):
            result = collector._api_call("problem.get", {"output": ["eventid"]}, auth="session-token")

        self.assertEqual(result, [{"eventid": "12345"}])
        self.assertEqual(len(captured_requests), 2)

        first_payload = json.loads(captured_requests[0].data.decode("utf-8"))
        first_headers = {key.lower(): value for key, value in captured_requests[0].header_items()}
        self.assertEqual(first_payload["auth"], "session-token")
        self.assertNotIn("authorization", first_headers)

        second_payload = json.loads(captured_requests[1].data.decode("utf-8"))
        second_headers = {key.lower(): value for key, value in captured_requests[1].header_items()}
        self.assertNotIn("auth", second_payload)
        self.assertEqual(second_headers["authorization"], "Bearer session-token")


class ZabbixUnavailableSinceTests(unittest.TestCase):
    """불가인 인터페이스가 언제부터 · 왜 — 며칠째 죽은 에이전트가 방금 끊긴 것과 똑같이 보였다(QA 2026-12-19)."""

    def test_oldest_failure_time_and_the_error_text(self) -> None:
        c = ZabbixEventCollector(problem_lines=[])
        payload = {"interfaces": [
            {"type": "1", "available": "2", "errors_from": "1765065600", "error": "Get value from agent failed: cannot connect"},
            {"type": "2", "available": "2", "errors_from": "1764979200", "error": "snmp timeout"},
            {"type": "1", "available": "1", "errors_from": "0", "error": ""}]}
        since, why = c._unavailable_since(payload)
        self.assertEqual(since, datetime.fromtimestamp(1764979200, tz=timezone.utc).isoformat())   # 가장 오래된 것
        self.assertIn("cannot connect", why)

    def test_nothing_when_all_interfaces_are_fine_or_missing(self) -> None:
        c = ZabbixEventCollector(problem_lines=[])
        self.assertEqual(c._unavailable_since({"interfaces": [{"type": "1", "available": "1"}]}), (None, ""))
        self.assertEqual(c._unavailable_since({}), (None, ""))
        self.assertEqual(c._unavailable_since({"interfaces": [{"available": "2", "errors_from": "x"}]}), (None, ""))

    def test_assets_payload_only_reports_it_for_offline_hosts(self) -> None:
        from types import SimpleNamespace

        from mori_soc.api.payloads import _unavailable_fields
        obs = SimpleNamespace(raw_payload={"unavailable_since": "2026-12-07T00:00:00+00:00", "unavailable_error": "refused"})
        self.assertEqual(_unavailable_fields(obs, "offline")["unavailable_error"], "refused")
        self.assertTrue(_unavailable_fields(obs, "offline")["unavailable_since"].startswith("2026-12-07"))
        self.assertEqual(_unavailable_fields(obs, "online"), {"unavailable_since": None, "unavailable_error": ""})
        self.assertEqual(_unavailable_fields(None, "offline"), {"unavailable_since": None, "unavailable_error": ""})

    def test_report_cell_says_how_long(self) -> None:
        from datetime import timedelta

        from mori_soc.services.reports import cell_text
        since = (datetime.now(tz=timezone.utc) - timedelta(days=12, hours=1)).isoformat()
        basis = {"metric": "zabbix_agent_status", "value": "unavailable", "since": since, "error": "refused"}
        col = next(c for c in __import__("mori_soc.services.reports", fromlist=["_ASSET_COLS"])._ASSET_COLS
                   if c.field == "status_basis")
        text = cell_text({"status_basis": basis}, col, "ko")
        self.assertIn("12일째", text)
        self.assertIn("refused", text)
        self.assertIn("for 12 days", cell_text({"status_basis": basis}, col, "en"))


if __name__ == "__main__":
    unittest.main()

class ZabbixSharedIpIdentityTests(unittest.TestCase):
    """공유 IP(컨테이너·NAT)가 서로 다른 호스트를 한 host_id 로 병합시키던 회귀 방지."""

    def _collector(self):
        return ZabbixEventCollector(api_url="http://zabbix.example/api_jsonrpc.php", token="t")

    def test_shared_interface_ip_is_not_used_as_identity_alias(self) -> None:
        collector = self._collector()
        # sim-app-01/02/03 이 전부 172.19.0.1 을 공유 (도커 게이트웨이)
        hosts = [
            {"hostid": "101", "host": "sim-app-01", "name": "sim-app-01",
             "interfaces": [{"ip": "172.19.0.1"}]},
            {"hostid": "102", "host": "sim-app-02", "name": "sim-app-02",
             "interfaces": [{"ip": "172.19.0.1"}]},
            {"hostid": "103", "host": "sim-app-03", "name": "sim-app-03",
             "interfaces": [{"ip": "172.19.0.1"}]},
        ]

        def fake_api_call(method, params, *, auth=None):
            if method == "host.get":
                return hosts
            if method == "problem.get":
                return []
            raise AssertionError(method)

        with patch.object(collector, "_api_call", side_effect=fake_api_call):
            records = collector._collect_api()

        host_records = [r for r in records if r.record_type == "host"]
        self.assertEqual(len(host_records), 3)
        for record in host_records:
            self.assertNotIn("172.19.0.1", record.host_aliases,
                             "공유 IP 는 신원 별칭에서 제외돼야 한다(병합 방지)")
        # 별칭이 서로 겹치지 않아야 세 호스트가 각각 별개로 남는다
        alias_sets = [set(r.host_aliases) for r in host_records]
        self.assertFalse(alias_sets[0] & alias_sets[1])
        self.assertFalse(alias_sets[1] & alias_sets[2])

    def test_unique_interface_ip_is_still_an_identity_alias(self) -> None:
        collector = self._collector()
        hosts = [
            {"hostid": "201", "host": "srv-a", "name": "srv-a", "interfaces": [{"ip": "10.0.0.1"}]},
            {"hostid": "202", "host": "srv-b", "name": "srv-b", "interfaces": [{"ip": "10.0.0.2"}]},
        ]

        def fake_api_call(method, params, *, auth=None):
            if method == "host.get":
                return hosts
            if method == "problem.get":
                return []
            raise AssertionError(method)

        with patch.object(collector, "_api_call", side_effect=fake_api_call):
            records = collector._collect_api()

        host_records = [r for r in records if r.record_type == "host"]
        self.assertIn("10.0.0.1", host_records[0].host_aliases)
        self.assertIn("10.0.0.2", host_records[1].host_aliases)


class ZabbixWebScenarioHostStatusTests(unittest.TestCase):
    """웹 시나리오 전용 호스트(인터페이스·active 에이전트 없음)의 상태 판정."""

    WEB_HOST = {"hostid": "10871", "host": "rohee-rohigraphy", "name": "rohee · rohigraphy.co.kr",
                "status": "0", "active_available": "0", "interfaces": [], "httpTests": "1"}
    FRESH = "1797520000"
    OLD = "1790000000"  # 약 87일 전
    NOW = datetime.fromtimestamp(1797520060, tz=timezone.utc)  # 수집 시각 — FRESH 의 60초 뒤

    def _run(self, hosts, items=None, item_error=None):
        collector = ZabbixEventCollector(api_url="http://zabbix.example/api_jsonrpc.php", token="api-token")
        calls: list[str] = []

        def fake_api_call(method, params, *, auth=None):
            calls.append(method)
            if method == "host.get":
                if params.get("hostids"):
                    self.assertEqual(params.get("selectHttpTests"), "count")
                return [dict(h) for h in hosts]
            if method == "item.get":
                if item_error:
                    raise RuntimeError(item_error)
                self.assertEqual(params["search"], {"key_": "web.test.fail["})
                self.assertTrue(params.get("webitems"), "webitems 없이는 Zabbix 가 웹 시나리오 아이템을 돌려주지 않는다")
                return items or []
            if method == "problem.get":
                return []
            raise AssertionError(method)

        with patch.object(collector, "_api_call", side_effect=fake_api_call):
            records = collector._collect_api()
        # 수집 시각(레코드 observed_at)을 고정해 신선도 판정을 결정적으로 만든다
        statuses = {r.payload["hostid"]: collector._normalize_host(replace(r, observed_at=self.NOW)).normalized["status"]
                    for r in records if r.record_type == "host"}
        return statuses, calls

    def _status(self, *scenarios):
        statuses, _ = self._run([self.WEB_HOST], items=[
            {"hostid": "10871", "key_": f"web.test.fail[s{i}]", "lastvalue": value, "lastclock": clock}
            for i, (value, clock) in enumerate(scenarios)])
        return statuses["10871"]

    def test_old_success_is_stale_not_online(self) -> None:
        self.assertEqual(self._status(("0", self.OLD)), "stale")

    def test_old_failure_is_stale_not_offline(self) -> None:
        self.assertEqual(self._status(("2", self.OLD)), "stale")

    def test_empty_failed_step_is_unknown(self) -> None:
        self.assertEqual(self._status(("", self.FRESH)), "unknown")

    def test_garbage_failed_step_is_unknown(self) -> None:
        self.assertEqual(self._status(("abc", self.FRESH)), "unknown")

    def test_combination_is_conservative(self) -> None:
        self.assertEqual(self._status(("0", self.FRESH), ("3", self.FRESH)), "offline")
        self.assertEqual(self._status(("abc", self.FRESH), ("3", self.FRESH)), "offline")
        self.assertEqual(self._status(("0", self.FRESH), ("abc", self.FRESH)), "unknown")
        self.assertEqual(self._status(("0", self.FRESH), ("0", self.OLD)), "unknown")
        self.assertEqual(self._status(("0", self.FRESH), ("0", self.FRESH)), "online")

    def test_future_clock_is_unknown_not_online_or_offline(self) -> None:
        future = str(int(self.NOW.timestamp()) + 86400)          # 24시간 미래 — 시계 어긋남
        self.assertEqual(self._status(("0", future)), "unknown")
        self.assertEqual(self._status(("2", future)), "unknown")
        near = str(int(self.NOW.timestamp()) + 120)              # 허용 오차(300초) 안
        self.assertEqual(self._status(("0", near)), "online")

    def test_numeric_zero_failed_step_is_success(self) -> None:
        collector = ZabbixEventCollector()
        for value, want in ((0, "online"), ("0", "online"), (2, "offline"), ("", "unknown"), (None, "unknown")):
            payload = {"web_scenarios": [{"failed_step": value, "lastclock": int(self.FRESH)}]}
            self.assertEqual(collector._web_scenario_status(payload, now=self.NOW), want, repr(value))

    def test_freshness_limit_is_configurable(self) -> None:
        collector = ZabbixEventCollector(web_scenario_stale_seconds=30)
        payload = {"web_scenarios": [{"failed_step": "0", "lastclock": self.FRESH}]}
        self.assertEqual(collector._web_scenario_status(payload, now=self.NOW), "stale")

    def test_poller_passes_source_stale_threshold(self) -> None:
        from mori_soc.pollers.zabbix import ZabbixPoller
        env = {"MORI_ZABBIX_API_URL": "http://z/api", "MORI_ZABBIX_API_TOKEN": "t", "MORI_ZABBIX_STALE_SECONDS": "900"}
        with patch.dict("os.environ", env):
            collector = ZabbixPoller().build_collector()
        self.assertEqual(collector._web_scenario_stale_seconds, 900)

    def test_stale_host_is_not_counted_online_in_payloads(self) -> None:
        from mori_soc.api.payloads import build_assets_payload, build_dashboard_payload
        from mori_soc.models import Host, HostAlias
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        store = InMemoryQueryStore(
            hosts=[Host(host_id="h1", hostname="web", status="stale", last_seen_at=self.NOW)],
            host_aliases=[HostAlias(alias_id="a1", host_id="h1", source="zabbix", alias_type="hostname", alias_value="web")],
        )
        overview = build_dashboard_payload(QueryService(store))["overview"]
        self.assertEqual((overview["online_hosts"], overview["offline_hosts"], overview["unknown_hosts"]), (0, 0, 1))
        zabbix = build_assets_payload(QueryService(store))["zabbix"]
        self.assertEqual((zabbix["total"], zabbix["online"], zabbix["offline"]), (1, 0, 0))
        self.assertEqual(zabbix["hosts"][0]["status"], "stale")

    def test_passing_web_scenario_marks_host_online(self) -> None:
        statuses, calls = self._run([self.WEB_HOST], items=[
            {"hostid": "10871", "key_": "web.test.fail[rohigraphy.co.kr]", "lastvalue": "0", "lastclock": self.FRESH}])
        self.assertEqual(statuses["10871"], "online")
        self.assertIn("item.get", calls)

    def test_failing_web_scenario_marks_host_offline(self) -> None:
        statuses, _ = self._run([self.WEB_HOST], items=[
            {"hostid": "10871", "key_": "web.test.fail[rohigraphy.co.kr]", "lastvalue": "2", "lastclock": "1797520000"}])
        self.assertEqual(statuses["10871"], "offline")

    def test_web_scenario_without_data_stays_unknown(self) -> None:
        statuses, _ = self._run([self.WEB_HOST], items=[
            {"hostid": "10871", "key_": "web.test.fail[rohigraphy.co.kr]", "lastvalue": "", "lastclock": "0"}])
        self.assertEqual(statuses["10871"], "unknown")

    def test_item_get_permission_error_keeps_unknown_and_continues(self) -> None:
        statuses, calls = self._run([self.WEB_HOST], item_error="No permissions to call \"item.get\".")
        self.assertEqual(statuses["10871"], "unknown")
        self.assertEqual(calls[-1], "problem.get")  # 수집은 계속된다

    def test_agent_host_does_not_query_web_scenarios(self) -> None:
        agent_host = {"hostid": "20001", "host": "srv", "name": "srv", "status": "0",
                      "active_available": "1", "interfaces": [], "httpTests": "1"}
        statuses, calls = self._run([agent_host])
        self.assertEqual(statuses["20001"], "online")
        self.assertNotIn("item.get", calls)
