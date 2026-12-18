"""QA N12 · N13 재현 — Zabbix 7 API 응답(가짜 전송)을 실제 수집 경로(run_ingestion_cycle)로 넣고 HTTP 로 확인한다.

N12  에이전트 인터페이스가 없는 서버가 `zabbix_agent_status: available` · 온라인으로 보였다.
     (a) 웹 시나리오로 온라인인 호스트를 "agent available" 이라 적었고,
     (b) Zabbix 가 나중에 unknown 이라 해도 저장된 online 이 남았다.
N13  8개월 전에 시작해 아직 열려 있는 Zabbix 문제가 경보 목록 · 미확인 수에 없었다.

같은 시나리오를 인메모리와 Postgres(MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL)에서 돌린다.
"""
from __future__ import annotations

import importlib.util
import json
import os
import time
import unittest
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from mori_soc.api.server import create_app
from mori_soc.collectors.zabbix_events import ZabbixEventCollector
from mori_soc.models import Host
from mori_soc.repositories import InMemoryRepository
from mori_soc.services import metric_invariants
from mori_soc.services.query_service import QueryService
from mori_soc.worker import run_ingestion_cycle

DATABASE_URL = os.getenv("MORI_DATABASE_URL", "").strip()
POSTGRES = os.getenv("MORI_QUERY_BACKEND", "").strip().lower() == "postgres" and bool(DATABASE_URL)
PSYCOPG = importlib.util.find_spec("psycopg") is not None

AGENT_PROBLEM = "Linux: Zabbix agent is not available (for 3m)"
OLD_HIGH_PROBLEM = "Zabbix server: Utilization of poller processes over 75%"
RESOLVED_PROBLEM = "Linux: High CPU utilization (over 90% for 5m)"


class FakeZabbix:
    """Zabbix 7 JSON-RPC 서버 흉내 — request.urlopen 자리에 들어간다(수집기의 실제 _api_call 을 그대로 탄다).

    problem.get 은 실제처럼 recent 가 없으면 미해결만, recent=true 면 최근 해결분도 주고, sortorder · limit 을 지킨다.
    """

    def __init__(self) -> None:
        now = int(time.time())
        self.web_item: dict[str, str] | None = {"hostid": "10871", "key_": "web.test.fail[rohigraphy.co.kr]",
                                                "lastvalue": "0", "lastclock": str(now - 30)}
        self.hosts = [
            # 에이전트 인터페이스가 없는 서버 — 웹 시나리오 1개만 걸려 있다
            {"hostid": "10871", "host": "rohee", "name": "rohee", "status": "0", "active_available": "0",
             "interfaces": [], "httpTests": "1"},
            {"hostid": "10084", "host": "Zabbix server", "name": "Zabbix server", "status": "0", "active_available": "1",
             "interfaces": [{"ip": "127.0.0.1", "available": "1", "type": "1"}], "httpTests": "0"},
        ]
        self.problems = [
            {"eventid": "4821", "clock": str(now - 234 * 86400), "name": AGENT_PROBLEM, "severity": "3",
             "objectid": "23512", "r_eventid": "0", "r_clock": "0"},           # 약 8개월째 열림(Average)
            {"eventid": "4907", "clock": str(now - 200 * 86400), "name": OLD_HIGH_PROBLEM, "severity": "4",
             "objectid": "13470", "r_eventid": "0", "r_clock": "0"},           # 오래 열린 High
            {"eventid": "99120", "clock": str(now - 7200), "name": RESOLVED_PROBLEM, "severity": "2",
             "objectid": "23600", "r_eventid": "99131", "r_clock": str(now - 3600)},   # 최근 해결
        ]
        self.trigger_hosts = {"23512": "10871", "13470": "10084", "23600": "10084"}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def urlopen(self, req: Any, timeout: int = 0) -> Any:
        body = json.loads(req.data.decode("utf-8"))
        method, params = body["method"], body["params"]
        self.calls.append((method, params))
        result = getattr(self, method.replace(".", "_"))(params)
        return _Response({"jsonrpc": "2.0", "result": result, "id": body["id"]})

    def host_get(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        if "hostids" not in params:
            return [{"hostid": h["hostid"]} for h in self.hosts]
        return [dict(h) for h in self.hosts if h["hostid"] in params["hostids"]]

    def item_get(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        return [dict(self.web_item)] if self.web_item and self.web_item["hostid"] in params["hostids"] else []

    def problem_get(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        rows = [p for p in self.problems if params.get("recent") or p["r_eventid"] == "0"]
        rows.sort(key=lambda p: int(p["eventid"]), reverse=params.get("sortorder") == "DESC")
        return [dict(p) for p in rows[: int(params.get("limit") or len(rows))]]

    def trigger_get(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        by_id = {h["hostid"]: h for h in self.hosts}
        return [{"triggerid": tid, "hosts": [{k: by_id[self.trigger_hosts[tid]][k] for k in ("hostid", "host", "name")}]}
                for tid in params["triggerids"] if tid in self.trigger_hosts]


class _Response:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


class ZabbixAgentStatusAndOldOpenProblem(unittest.TestCase):
    """인메모리 저장소. Postgres 는 아래 하위 클래스가 같은 테스트를 다시 돈다."""

    def make_repo(self) -> Any:
        return InMemoryRepository()

    def query_store(self, repo: Any) -> Any:
        return repo.to_query_store()

    def setUp(self) -> None:
        self.repo = self.make_repo()
        self.zabbix = FakeZabbix()

    def poll(self, **collector_args: Any) -> ZabbixEventCollector:
        collector = ZabbixEventCollector(api_url="http://zabbix.example/api_jsonrpc.php", token="t", **collector_args)
        with patch("mori_soc.collectors.zabbix_events.request.urlopen", side_effect=self.zabbix.urlopen):
            results = run_ingestion_cycle(self.repo, [collector])
        self.assertEqual([(r.status, r.message) for r in results if r.status != "success"], [])
        return collector

    def fetch(self):
        """새 앱(= 캐시 없는 새 스냅샷)에 대한 GET."""
        env = {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": ""}
        with patch.dict(os.environ, env, clear=False):
            client = TestClient(create_app(QueryService(self.query_store(self.repo))))

        def get(path: str) -> Any:
            r = client.get(path)
            self.assertEqual(r.status_code, 200, f"{path}: {r.text[:200]}")
            return r.json()
        return get

    def server(self, get: Any, hostname: str) -> dict[str, Any]:
        return next(h for h in get("/assets")["zabbix"]["hosts"] if h["hostname"] == hostname)

    # ── N12 ─────────────────────────────────────────────────────────────────────────────────────
    def test_web_scenario_host_does_not_claim_agent_available(self) -> None:
        self.poll()
        get = self.fetch()
        rohee = self.server(get, "rohee")
        self.assertEqual(rohee["status"], "online")   # 웹 시나리오가 정상 — 살아 있다는 근거는 있다
        self.assertEqual((rohee["latest_metric"], rohee["latest_value"]), ("zabbix_web_scenario_status", "ok"))
        agent = self.server(get, "Zabbix server")
        self.assertEqual((agent["status"], agent["latest_metric"], agent["latest_value"]),
                         ("online", "zabbix_agent_status", "available"))

    def test_zabbix_unknown_replaces_stored_online(self) -> None:
        self.poll()
        self.assertEqual(self.server(self.fetch(), "rohee")["status"], "online")
        self.zabbix.web_item = None            # 시나리오 결과가 사라짐 → Zabbix 가 이 호스트에 대해 아는 게 없다
        self.poll()
        get = self.fetch()
        rohee = self.server(get, "rohee")
        self.assertEqual(rohee["status"], "unknown")
        self.assertEqual((rohee["latest_metric"], rohee["latest_value"]), ("zabbix_agent_status", "no_interface"))
        self.assertEqual(rohee["observation_count"], 1)    # 근거가 바뀌어도 관측 행은 호스트당 1개
        overview = get("/dashboard/summary")["overview"]
        self.assertEqual((overview["online_hosts"], overview["unknown_hosts"]), (1, 1))

    def test_unknown_from_non_status_record_keeps_zabbix_status(self) -> None:
        self.poll()
        host_id = self.server(self.fetch(), "Zabbix server")["host_id"]
        self.repo.save(Host(host_id=host_id, hostname="Zabbix server", status="unknown"))   # Trivy · Fleet · 경보가 쓰는 모양
        self.assertEqual(self.server(self.fetch(), "Zabbix server")["status"], "online")
        # 같은 주기 안에서도: 호스트 레코드(unknown) 뒤에 오는 문제 레코드의 unknown 이 되살리지도, 지우지도 않는다
        self.zabbix.web_item = None
        self.poll()
        get = self.fetch()
        self.assertEqual(self.server(get, "rohee")["status"], "unknown")
        self.assertEqual(self.server(get, "Zabbix server")["status"], "online")

    def test_agent_unavailable_host_is_not_healthy(self) -> None:
        # Zabbix 가 에이전트 불가라고 하면(액티브 점검 끊김) 웹 시나리오가 정상이어도 온라인이 아니다
        self.zabbix.hosts[0]["active_available"] = "2"
        self.poll()
        rohee = self.server(self.fetch(), "rohee")
        self.assertEqual((rohee["status"], rohee["latest_metric"], rohee["latest_value"]),
                         ("offline", "zabbix_agent_status", "unavailable"))
        self.assertNotIn("item.get", [m for m, _ in self.zabbix.calls])

    # ── N13 ─────────────────────────────────────────────────────────────────────────────────────
    def test_old_open_problem_is_listed_and_counted(self) -> None:
        self.zabbix.web_item = None
        self.poll()
        self.poll()                               # 다음 주기에도 그대로(닫히지 않는다)
        get = self.fetch()
        alerts = get("/alerts")
        by_message = {a["message"]: a for a in alerts["alerts"]}
        self.assertEqual(set(by_message), {AGENT_PROBLEM, OLD_HIGH_PROBLEM, RESOLVED_PROBLEM})
        old = by_message[AGENT_PROBLEM]
        self.assertEqual((old["hostname"], old["triage_bucket"], old["resolved_at"]), ("rohee", "pending", None))
        self.assertIsNotNone(by_message[RESOLVED_PROBLEM]["resolved_at"])
        self.assertEqual(alerts["counts"], {"total": 3, "pending": 3, "reviewing": 0, "resolved": 0})
        gaps = get("/dashboard/evidence-gaps")
        self.assertEqual(gaps["untriaged_alerts_all"], 3)
        self.assertEqual(gaps["gaps"]["untriaged_alerts"], 1)        # 높음 이상 = 오래 열린 High 1건
        self.assertEqual(get("/compliance/pdca")["pending_sources"]["alert"], 1)
        # 문제가 열려 있는 호스트는 온라인이 아니고, 에이전트가 available 이라고도 하지 않는다
        rohee = self.server(get, "rohee")
        self.assertNotEqual(rohee["status"], "online")
        self.assertNotEqual(rohee["latest_value"], "available")
        self.assertEqual([str(v) for v in metric_invariants.check_all(get, ("I4", "I14"))], [])

    def test_problem_closed_in_zabbix_leaves_the_list_after_the_window(self) -> None:
        self.poll()
        self.zabbix.problems = [p for p in self.zabbix.problems if p["eventid"] != "4821"]   # Zabbix 에서 사라짐
        self.poll()
        messages = {a["message"]: a for a in self.fetch()("/alerts")["alerts"]}
        # 방금 닫힌 것은 창(7일)이 아니라 시작 시각 기준이라 목록에서 빠진다 — 열린 것만 나이와 무관하게 남는다
        self.assertEqual(set(messages), {OLD_HIGH_PROBLEM, RESOLVED_PROBLEM})

    def test_recently_resolved_problems_do_not_push_old_open_ones_past_the_limit(self) -> None:
        now = int(time.time())
        self.zabbix.problems += [
            {"eventid": str(99200 + i), "clock": str(now - 600), "name": f"flap {i}", "severity": "1",
             "objectid": "23600", "r_eventid": str(99300 + i), "r_clock": str(now - 300)} for i in range(5)]
        collector = self.poll(problem_limit=3)
        self.assertEqual(collector.open_event_ids, {"4821", "4907"})
        self.assertIn(AGENT_PROBLEM, {a["message"] for a in self.fetch()("/alerts")["alerts"]})


@unittest.skipUnless(POSTGRES and PSYCOPG, "requires MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL")
class ZabbixAgentStatusAndOldOpenProblemPostgres(ZabbixAgentStatusAndOldOpenProblem):
    _DB = "mori_zbx_agent_status"

    @classmethod
    def setUpClass(cls) -> None:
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

    def make_repo(self) -> Any:
        import psycopg

        from mori_soc.repositories import PostgresRepository
        with psycopg.connect(self.url, autocommit=True) as conn, conn.cursor() as cur:   # 테스트마다 빈 상태에서
            cur.execute("TRUNCATE hosts, host_aliases, alerts, host_observations CASCADE")
        return PostgresRepository(self.url)

    def query_store(self, repo: Any) -> Any:
        from mori_soc.repositories import snapshot_to_query_store
        return snapshot_to_query_store(repo.snapshot())


class ZabbixAvailabilityTableTests(unittest.TestCase):
    """Zabbix 7 host.get 모양별 판정 — (호스트 상태, 관측 이름, 관측 값)."""

    def check(self, expected: tuple[str, str, str], **host: Any) -> None:
        payload = {"hostid": "1", "host": "h", "status": "0", "active_available": "0", "interfaces": [], **host}
        self.assertEqual(ZabbixEventCollector()._availability(payload), expected, host)

    def test_table(self) -> None:
        agent, snmp = "zabbix_agent_status", "zabbix_interface_status"

        def iface(kind: str, available: str) -> dict[str, str]:
            return {"ip": "10.0.0.1", "type": kind, "available": available}
        self.check(("unknown", agent, "no_interface"))
        self.check(("online", agent, "available"), active_available="1")
        self.check(("offline", agent, "unavailable"), active_available="2")
        self.check(("unknown", agent, "unknown"), interfaces=[iface("1", "0")])
        self.check(("online", agent, "available"), interfaces=[iface("1", "1")])
        self.check(("offline", agent, "unavailable"), interfaces=[iface("1", "2")])
        # 에이전트 불가 + SNMP 가능 — 목록 순서와 무관하게 에이전트가 정한다(전에는 앞쪽 인터페이스가 이겼다)
        self.check(("offline", agent, "unavailable"), interfaces=[iface("2", "1"), iface("1", "2")])
        self.check(("offline", agent, "unavailable"), interfaces=[iface("1", "1")], active_available="2")
        self.check(("offline", agent, "unavailable"), interfaces=[iface("1", "1"), iface("1", "2")])
        # 에이전트 정보가 없을 때만 다른 인터페이스
        self.check(("online", snmp, "available"), interfaces=[iface("2", "1")])
        self.check(("offline", snmp, "unavailable"), interfaces=[iface("2", "1"), iface("4", "2")])
        self.check(("unknown", agent, "unknown"), interfaces=[iface("1", "0"), iface("2", "0")])
        # 감시를 끈 호스트 — 인터페이스 값이 남아 있어도 에이전트가 available 이라 하지 않는다
        self.check(("offline", agent, "not_monitored"), status="1", interfaces=[iface("1", "1")], active_available="1")
        # type 이 없는 입력(파일 · 옛 응답)은 에이전트 인터페이스로 본다
        self.check(("online", agent, "available"), interfaces=[{"ip": "10.0.0.1", "available": "1"}])


if __name__ == "__main__":
    unittest.main()
