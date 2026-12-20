from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Iterable
from urllib import error, request

from .base import BaseCollector, CollectorRecord, NormalizedEnvelope

_log = logging.getLogger("mori_soc.collectors.zabbix")
_CLOCK_SKEW_TOLERANCE_SECONDS = 300   # Zabbix 서버와 MORI 사이에 허용하는 시계 오차


class ZabbixEventCollector(BaseCollector):
    """Collector for Zabbix problem events and item metric data.

    problem_lines: Zabbix 트리거 문제 이벤트 JSON (-> alert)
      {"eventid": "12345", "clock": "1710160500", "hosts": [{"hostid": "10001", "name": "zbx-host"}],
       "name": "CPU > 80%", "severity": "3", "triggerid": "99001"}

    item_lines: Zabbix 아이템 수집값 JSON (-> host_observation)
      {"itemid": "22001", "clock": "1710160500", "value": "85.4",
       "hosts": [{"hostid": "10001", "name": "zbx-host"}], "item_name": "CPU utilization", "units": "%"}
    """

    def __init__(
        self,
        problem_lines: Iterable[str] = (),
        item_lines: Iterable[str] = (),
        *,
        api_url: str | None = None,
        username: str | None = None,
        password: str | None = None,
        token: str | None = None,
        request_timeout: int = 10,
        host_limit: int = 500,
        problem_limit: int = 500,
        host_cap: int | None = None,
        web_scenario_stale_seconds: int = 300,
    ) -> None:
        self._problem_lines = tuple(problem_lines)
        self._item_lines = tuple(item_lines)
        self._api_url = api_url
        self._username = username
        self._password = password
        self._token = token
        self._request_timeout = request_timeout
        self._host_limit = host_limit
        self._problem_limit = problem_limit
        # 웹 시나리오 마지막 실행이 이보다 오래되면 stale. ZabbixPoller 가 소스 신선도 기준
        # (stale_threshold_seconds = MORI_ZABBIX_STALE_SECONDS, 기본 300초)을 넘긴다. 기본값 300 은 그 기준과 같은 값.
        # shortcut: 시나리오 실행 주기가 이 기준보다 길면 늘 stale 로 보인다 — 그런 환경이 나오면 httptest delay 를 읽어 반영.
        self._web_scenario_stale_seconds = web_scenario_stale_seconds
        self._host_cap = host_cap  # 연결 테스트처럼 일부만 볼 때만 — 수집은 전체
        # 지금 Zabbix 에서 열린 문제 eventid 전체(목록이 limit 에 안 걸려 완전할 때만). 여기 없는
        # 기존 미해결 알림은 worker 공백 동안 해결된 것 — 수집 후 resolved 로 닫는다.
        self.open_event_ids: set[str] | None = None
        self.sync_note: str | None = None  # 수집 상태 메시지에 덧붙일 사유(예: 마감 건너뜀)

    @property
    def source_name(self) -> str:
        return "zabbix"

    def collect(self) -> Iterable[CollectorRecord]:
        if self._api_url:
            yield from self._collect_api()
            return
        yield from self.collect_problem_lines(self._problem_lines)
        yield from self.collect_item_lines(self._item_lines)

    def _collect_api(self) -> list[CollectorRecord]:
        auth = self._token or self._login()
        try:
            return self._collect_api_with(auth)
        finally:
            if not self._token:  # 매 주기 user.login — 로그아웃 안 하면 Zabbix sessions 가 하루 수천 개씩 쌓인다
                try:
                    self._api_call("user.logout", [], auth=auth)  # type: ignore[arg-type]
                except Exception:
                    _log.debug("zabbix user.logout failed", exc_info=True)

    def _collect_api_with(self, auth: str) -> list[CollectorRecord]:
        collected_at = datetime.now(tz=timezone.utc)
        # host.get 은 offset 이 없다 — id 만 전부(가벼움) 받은 뒤 상세를 host_limit 묶음으로 나눠 받는다.
        # (예전엔 limit 한 번이라 host_limit 을 넘는 호스트가 경고 없이 빠졌다.)
        host_ids = [str(h.get("hostid")) for h in self._api_call(
            "host.get", {"output": ["hostid"], "sortfield": "hostid"}, auth=auth) if h.get("hostid") is not None][: self._host_cap]
        hosts: list[dict[str, object]] = []
        chunk = max(1, self._host_limit)
        for i in range(0, len(host_ids), chunk):
            hosts.extend(self._api_call(
                "host.get",
                {
                    "output": ["hostid", "host", "name", "status", "active_available"],
                    # type 1=에이전트 2=SNMP 3=IPMI 4=JMX. error · errors_from = 불가인 이유와 언제부터(초) — "N일째 불가"
                    "selectInterfaces": ["ip", "available", "type", "error", "errors_from"],
                    "selectInventory": ["os", "os_short"],  # 호스트 인벤토리의 OS → 플랫폼 칸(인벤토리가 꺼져 있으면 빈 값)
                    "selectHttpTests": "count",  # 웹 시나리오 전용 호스트 판별용 (host.get 권한만으로 됨)
                    "hostids": host_ids[i:i + chunk],
                    "sortfield": "host",
                },
                auth=auth,
            ))
        self._attach_web_scenarios(hosts, auth=auth)
        problem_params: dict[str, object] = {
            "output": ["eventid", "clock", "name", "severity", "objectid", "r_eventid", "r_clock"],
            "sortfield": "eventid",
            "sortorder": "DESC",
            "limit": self._problem_limit,
        }
        # 열린 문제(recent 생략 = 미해결만)를 먼저 따로 받는다. recent=True 한 번으로 받으면 최근 해결된
        # 문제가 limit 을 채울 때 오래된 열린 문제(eventid 가 가장 작다)부터 잘려 나간다(N13).
        open_problems = self._api_call("problem.get", problem_params, auth=auth)
        seen_events = {str(p.get("eventid")) for p in open_problems}
        problems = open_problems + [
            p for p in self._api_call("problem.get", {**problem_params, "recent": True}, auth=auth)
            if str(p.get("eventid")) not in seen_events]  # 최근 해결된 문제 — resolved_at 을 r_clock 으로 닫기 위해
        self.open_event_ids = None
        self.sync_note = None
        # 호스트가 0대면 권한·필터 문제일 수 있다 — 빈 문제 목록을 '전부 해결'로 믿지 않는다.
        if hosts and len(open_problems) < self._problem_limit:
            self.open_event_ids = {str(p.get("eventid")) for p in problems
                                   if str(p.get("r_eventid") or "0") in ("", "0") and p.get("eventid") is not None}
        elif not hosts:
            self.sync_note = "호스트 0대 — 열린 알림 정리(resolved 마감) 건너뜀"
            _log.warning("zabbix host.get 0건 — 열린 알림 정리(resolved 마감)를 이번 주기엔 건너뜀")
        else:
            self.sync_note = f"problem.get limit={self._problem_limit} 도달 — 열린 알림 정리 건너뜀"
            _log.warning("zabbix problem.get hit limit=%d — 열린 알림 정리(resolved 마감)를 이번 주기엔 건너뜀",
                         self._problem_limit)
        trigger_hosts = self._fetch_trigger_hosts(problems, auth=auth)

        # 여러 호스트가 같은 인터페이스 IP 를 쓰면(컨테이너·NAT·에이전트 집합) 그 IP 는
        # 신원 키로 쓸 수 없다 — alias 가 하나라도 겹치면 서로 다른 호스트가 한 host_id 로
        # 병합돼 버린다(예: 50대가 172.19.0.1 공유 → 1대로 붕괴). 공유 IP 는 신원 후보에서
        # 빼고, 값 자체는 primary_ip 로 계속 보존한다.
        shared_ips = self._shared_interface_ips(hosts)

        records: list[CollectorRecord] = []
        for payload in hosts:
            records.append(
                CollectorRecord(
                    source=self.source_name,
                    record_type="host",
                    observed_at=collected_at,
                    external_id=str(payload.get("hostid") or payload.get("host") or payload.get("name") or "zbx-host"),
                    host_aliases=self._extract_host_aliases(payload, shared_ips=shared_ips),
                    payload=payload,
                )
            )
        for payload in problems:
            enriched_payload = self._enrich_problem_payload(payload, trigger_hosts)
            records.append(
                CollectorRecord(
                    source=self.source_name,
                    record_type="problem",
                    observed_at=self._extract_timestamp(enriched_payload),
                    external_id=str(enriched_payload.get("eventid") or enriched_payload.get("objectid") or "zbx-problem"),
                    host_aliases=self._extract_problem_host_aliases(enriched_payload),
                    payload=enriched_payload,
                )
            )
        return records

    def _attach_web_scenarios(self, hosts: list[dict[str, object]], *, auth: str) -> None:
        """에이전트로 가용성을 알 수 없는 호스트(웹 시나리오 전용 등)에 웹 시나리오 결과를 붙인다.

        Zabbix 웹 시나리오는 ``web.test.fail[<시나리오>]`` 아이템에 실패한 단계 번호(0=성공)를 남긴다.
        대상 호스트가 있을 때만 item.get 을 한 번 부른다. 권한이 없으면(read-only role 에 item.get 미허용)
        경고만 남기고 기존처럼 unknown 으로 둔다.
        """
        targets: dict[str, dict[str, object]] = {}
        for host in hosts:
            hostid = host.get("hostid")
            if hostid is None or self._availability(host)[0] != "unknown":
                continue
            try:
                count = int(str(host.get("httpTests") or "0"))
            except ValueError:
                count = 0
            if count > 0:
                targets[str(hostid)] = host
        if not targets:
            return
        try:
            items = self._api_call(
                "item.get",
                {
                    "output": ["hostid", "key_", "lastvalue", "lastclock"],
                    "hostids": list(targets),
                    "search": {"key_": "web.test.fail["},
                    "startSearch": True,
                    "monitored": True,
                    "webitems": True,  # 웹 시나리오 아이템(web.test.*)은 이 옵션 없이는 item.get 결과에서 빠진다
                },
                auth=auth,
            )
        except Exception as exc:  # noqa: BLE001 - 권한/일시 오류 모두 수집을 막지 않는다
            if not getattr(self, "_web_scenario_warned", False):
                _log.warning("zabbix item.get(web.test.fail) 실패 — 웹 시나리오 호스트 상태는 unknown 유지: %s", exc)
                self._web_scenario_warned = True
            return
        for item in items or []:
            if not isinstance(item, dict):
                continue
            host = targets.get(str(item.get("hostid")))
            if host is None:
                continue
            key = self._str(item.get("key_")) or ""
            name = key[len("web.test.fail["):-1] if key.endswith("]") else key
            scenarios = host.setdefault("web_scenarios", [])
            if isinstance(scenarios, list):
                scenarios.append({
                    "name": name,
                    "failed_step": self._str(item.get("lastvalue")),
                    "lastclock": self._str(item.get("lastclock")),
                })

    def _fetch_trigger_hosts(
        self,
        problems: list[dict[str, object]],
        *,
        auth: str | None,
    ) -> dict[str, list[dict[str, object]]]:
        trigger_ids: list[str] = []
        for payload in problems:
            trigger_id = payload.get("objectid") or payload.get("triggerid")
            if trigger_id is None:
                continue
            trigger_id_text = str(trigger_id)
            if trigger_id_text not in trigger_ids:
                trigger_ids.append(trigger_id_text)
        if not trigger_ids:
            return {}
        triggers = self._api_call(
            "trigger.get",
            {
                "output": ["triggerid"],
                "triggerids": trigger_ids,
                "selectHosts": ["hostid", "host", "name"],
            },
            auth=auth,
        )
        trigger_hosts: dict[str, list[dict[str, object]]] = {}
        for trigger in triggers:
            trigger_id = trigger.get("triggerid")
            hosts = trigger.get("hosts")
            if trigger_id is None or not isinstance(hosts, list):
                continue
            trigger_hosts[str(trigger_id)] = [host for host in hosts if isinstance(host, dict)]
        return trigger_hosts

    def _enrich_problem_payload(
        self,
        payload: dict[str, object],
        trigger_hosts: dict[str, list[dict[str, object]]],
    ) -> dict[str, object]:
        enriched = dict(payload)
        trigger_id = enriched.get("objectid") or enriched.get("triggerid")
        if trigger_id is None:
            return enriched
        trigger_id_text = str(trigger_id)
        enriched.setdefault("triggerid", trigger_id_text)
        hosts = trigger_hosts.get(trigger_id_text)
        if hosts:
            enriched["hosts"] = hosts
        return enriched

    def collect_problem_lines(self, lines: Iterable[str]) -> list[CollectorRecord]:
        records: list[CollectorRecord] = []
        for index, line in enumerate(lines):
            payload = json.loads(line)
            external_id = str(payload.get("eventid") or f"zbx-event-{index}")
            records.append(
                CollectorRecord(
                    source=self.source_name,
                    record_type="problem",
                    observed_at=self._extract_timestamp(payload),
                    external_id=external_id,
                    host_aliases=self._extract_problem_host_aliases(payload),
                    payload=payload,
                )
            )
        return records

    def collect_item_lines(self, lines: Iterable[str]) -> list[CollectorRecord]:
        records: list[CollectorRecord] = []
        for index, line in enumerate(lines):
            payload = json.loads(line)
            external_id = str(payload.get("itemid") or f"zbx-item-{index}")
            records.append(
                CollectorRecord(
                    source=self.source_name,
                    record_type="item_data",
                    observed_at=self._extract_timestamp(payload),
                    external_id=external_id,
                    host_aliases=self._extract_host_aliases(payload),
                    payload=payload,
                )
            )
        return records

    def normalize(self, record: CollectorRecord) -> Iterable[NormalizedEnvelope]:
        if record.record_type == "host":
            yield self._normalize_host(record)
            return
        if record.record_type == "problem":
            yield self._normalize_problem(record)
            return
        if record.record_type == "item_data":
            yield self._normalize_item(record)
            return
        raise ValueError(f"Unsupported Zabbix record_type: {record.record_type}")

    def _normalize_problem(self, record: CollectorRecord) -> NormalizedEnvelope:
        payload = record.payload
        host_alias = record.host_aliases[0] if record.host_aliases else None
        severity_raw = payload.get("severity")
        severity = self._normalize_severity(severity_raw)
        trigger_id_raw = payload.get("triggerid")
        rule_id = str(trigger_id_raw) if trigger_id_raw is not None else None
        name = self._str(payload.get("name")) or "zabbix problem"

        # 해소(resolve) 감지: recent=True 는 최근 해소된 problem 도 반환하며,
        # 해소된 경우 r_eventid(복구 이벤트) != "0" + r_clock(복구 시각)이 채워진다.
        resolved_at = None
        r_eventid = str(payload.get("r_eventid") or "0")
        if r_eventid not in ("", "0"):
            r_clock = payload.get("r_clock")
            try:
                resolved_at = datetime.fromtimestamp(int(r_clock), tz=timezone.utc)  # type: ignore[arg-type]
            except (TypeError, ValueError, OSError):
                resolved_at = datetime.now(tz=timezone.utc)

        normalized = {
            "host_id": host_alias,
            "source_aliases": record.host_aliases,
            "hostname": host_alias,
            "source_event_id": record.external_id,
            "severity": severity,
            "original_severity": str(severity_raw) if severity_raw is not None else None,
            "rule_name": name,
            "rule_id": rule_id,
            "resolved_at": resolved_at,
            "message": name,
        }
        return NormalizedEnvelope(
            entity_type="alert",
            entity_id=self._make_id("problem", record),
            observed_at=record.observed_at,
            source=self.source_name,
            raw_ref=f"zabbix:event:{record.external_id}",
            normalized=normalized,
            raw_payload=payload,
        )

    def _normalize_item(self, record: CollectorRecord) -> NormalizedEnvelope:
        payload = record.payload
        host_alias = record.host_aliases[0] if record.host_aliases else None
        value = payload.get("value")

        normalized = {
            "host_id": host_alias,
            "source_aliases": record.host_aliases,
            "hostname": host_alias,
            "observation_type": "metric",
            "metric_name": self._str(payload.get("item_name")) or self._str(payload.get("key_")) or "unknown_metric",
            "metric_value": str(value) if value is not None else None,
            "unit": self._str(payload.get("units")) or self._str(payload.get("unit")),
        }
        return NormalizedEnvelope(
            entity_type="host_observation",
            entity_id=self._make_id("item", record, stable=True),
            observed_at=record.observed_at,
            source=self.source_name,
            raw_ref=f"zabbix:item:{record.external_id}",
            normalized=normalized,
            raw_payload=payload,
        )

    def _normalize_host(self, record: CollectorRecord) -> NormalizedEnvelope:
        payload = record.payload
        primary_ip = self._extract_primary_ip(payload)
        status, metric_name, metric_value = self._host_status_and_metric(payload, now=record.observed_at)
        # 불가인 인터페이스가 있으면 언제부터 · 왜인지 싣는다 — 며칠째 죽어 있는 에이전트가 방금 끊긴 것과 똑같이
        # "오프라인"으로만 보였다(QA 2026-12-19). 읽기 경로(저장소 스냅샷)는 이 두 값만 꺼내 쓴다.
        since, why = self._unavailable_since(payload)
        if since or why:
            payload = {**payload, "unavailable_since": since, "unavailable_error": why}
        normalized = {
            "host_id": record.host_aliases[0] if record.host_aliases else None,
            "source_aliases": record.host_aliases,
            "hostname": self._str(payload.get("name")) or self._str(payload.get("host")) or primary_ip,
            "primary_ip": primary_ip,
            "platform": self._inventory_os(payload),
            "status": status,
            # Zabbix 가 이 호스트 상태의 출처다 — unknown 도 저장된 값을 덮어쓴다(N12). 다른 레코드의 unknown 은 못 덮는다.
            "status_authoritative": True,
            "observation_type": "availability",
            "metric_name": metric_name,
            "metric_value": metric_value,
        }
        return NormalizedEnvelope(
            entity_type="host_observation",
            entity_id=self._make_id("host", record, stable=True),
            observed_at=record.observed_at,
            source=self.source_name,
            raw_ref=f"zabbix:host:{record.external_id}",
            normalized=normalized,
            raw_payload=payload,
        )

    def _shared_interface_ips(self, hosts: object) -> frozenset[str]:
        """2대 이상의 호스트가 공유하는 인터페이스 IP 집합.

        이 IP 들은 host_id 신원(별칭) 후보에서 제외한다 — 공유 IP 를 별칭으로 쓰면
        서로 다른 호스트가 같은 host_id 로 병합된다(컨테이너/NAT 환경에서 흔함).
        """
        if not isinstance(hosts, list):
            return frozenset()
        counts: dict[str, int] = {}
        for payload in hosts:
            if not isinstance(payload, dict):
                continue
            seen: set[str] = set()
            interfaces = payload.get("interfaces")
            if isinstance(interfaces, list):
                for interface in interfaces:
                    if isinstance(interface, dict):
                        ip = self._str(interface.get("ip"))
                        if ip:
                            seen.add(ip)
            for ip in seen:
                counts[ip] = counts.get(ip, 0) + 1
        return frozenset(ip for ip, count in counts.items() if count > 1)

    def _extract_host_aliases(self, payload: dict, *, shared_ips: frozenset[str] = frozenset()) -> list[str]:
        aliases: list[str] = []
        for key in ("name", "host", "hostid"):
            value = self._str(payload.get(key))
            if value and value not in aliases:
                aliases.append(value)
        hosts = payload.get("hosts")
        if isinstance(hosts, list):
            for h in hosts:
                if isinstance(h, dict):
                    for key in ("name", "host", "hostid"):
                        val = self._str(h.get(key))
                        if val and val not in aliases:
                            aliases.append(val)
        interfaces = payload.get("interfaces")
        if isinstance(interfaces, list):
            for interface in interfaces:
                if isinstance(interface, dict):
                    ip = self._str(interface.get("ip"))
                    # 공유 IP 는 신원 키로 쓰면 서로 다른 호스트를 병합시킨다 → 제외
                    # (primary_ip 로는 그대로 저장되므로 화면·증적에서는 계속 보인다)
                    if ip and ip not in shared_ips and ip not in aliases:
                        aliases.append(ip)
        return aliases

    def _extract_problem_host_aliases(self, payload: dict) -> list[str]:
        aliases: list[str] = []
        hosts = payload.get("hosts")
        if isinstance(hosts, list):
            for host in hosts:
                if not isinstance(host, dict):
                    continue
                for key in ("name", "host", "hostid"):
                    value = self._str(host.get(key))
                    if value and value not in aliases:
                        aliases.append(value)
        for key in ("host", "hostid"):
            value = self._str(payload.get(key))
            if value and value not in aliases:
                aliases.append(value)
        return aliases

    def _extract_timestamp(self, payload: dict) -> datetime:
        clock = payload.get("clock")
        try:
            return datetime.fromtimestamp(int(clock), tz=timezone.utc)  # type: ignore[arg-type]
        except (TypeError, ValueError, OSError):
            return datetime.now(tz=timezone.utc)

    def _normalize_severity(self, severity: object) -> str:
        mapping: dict[object, str] = {
            0: "info", "0": "info",
            1: "info", "1": "info",
            2: "low", "2": "low",
            3: "medium", "3": "medium",
            4: "high", "4": "high",
            5: "critical", "5": "critical",
        }
        return mapping.get(severity, "info")

    def _inventory_os(self, payload: dict) -> str | None:
        """Zabbix 호스트 인벤토리의 OS(짧은 이름 우선) 한 줄. 인벤토리가 꺼진 호스트는 ``[]`` 가 온다 → None."""
        inventory = payload.get("inventory")
        if not isinstance(inventory, dict):
            return None
        value = self._str(inventory.get("os_short")) or self._str(inventory.get("os"))
        return value.splitlines()[0].strip()[:80] or None if value else None

    def _extract_primary_ip(self, payload: dict) -> str | None:
        interfaces = payload.get("interfaces")
        if isinstance(interfaces, list):
            for interface in interfaces:
                if isinstance(interface, dict):
                    ip = self._str(interface.get("ip"))
                    if ip:
                        return ip
        return None

    def _extract_host_status(self, payload: dict, *, now: datetime) -> str:
        return self._host_status_and_metric(payload, now=now)[0]

    def _host_status_and_metric(self, payload: dict, *, now: datetime) -> tuple[str, str, str]:
        """(호스트 상태, 관측 이름, 관측 값) — 관측 이름은 **그 상태를 정한 근거**다.

        zabbix_agent_status        에이전트가 정함(available · unavailable), 또는 근거가 없어 unknown 인 호스트의
                                   에이전트 상태(unknown · no_interface · not_monitored)
        zabbix_interface_status    에이전트 정보가 없어 SNMP · IPMI · JMX 인터페이스가 정함(available · unavailable)
        zabbix_web_scenario_status 그것도 없어 웹 시나리오가 정함(ok · failed · stale)
        에이전트 관측은 에이전트에 대해 Zabbix 가 말한 것만 적는다 — 웹 시나리오로 온라인인 호스트를
        "agent available" 이라고 하지 않는다(N12).
        """
        status, metric_name, metric_value = self._availability(payload)
        if status != "unknown":
            return status, metric_name, metric_value
        web = self._web_scenario_status(payload, now=now)
        if web != "unknown":
            return web, "zabbix_web_scenario_status", {"online": "ok", "offline": "failed"}.get(web, web)
        return status, metric_name, metric_value

    def _web_scenario_status(self, payload: dict, *, now: datetime) -> str:
        """웹 시나리오 결과로 호스트 상태를 정한다. now = 수집 시각(UTC, 레코드의 observed_at).

        시나리오 하나의 판정 (한 번도 실행 안 된 lastclock 0/빈 값은 건너뜀):
          stale   — lastclock 이 now 보다 기준(_web_scenario_stale_seconds) 넘게 오래됨. 성공·실패 무관.
          unknown — lastclock 이 now 보다 _CLOCK_SKEW_TOLERANCE_SECONDS 넘게 미래(시계 어긋남). 성공·실패 무관, 경고 로그.
          fail    — 최신이고 failed_step > 0
          ok      — 최신이고 failed_step == 0
          unknown — 최신인데 failed_step 이 비었거나 숫자가 아님(또는 lastclock 을 못 읽음)
        합치는 규칙(보수적으로):
          최신 실패가 하나라도 → offline
          아니면 최신 성공이 있고 unknown·stale 이 없음 → online
          아니면 데이터가 전부 stale → stale
          그 밖(데이터 없음 · unknown 섞임 · 성공+stale 섞임) → unknown
        """
        scenarios = payload.get("web_scenarios")
        if not isinstance(scenarios, list):
            return "unknown"
        kinds: set[str] = set()
        for scenario in scenarios:
            if not isinstance(scenario, dict):
                continue
            clock = str(scenario.get("lastclock") or "0")
            if clock in ("", "0"):
                continue
            try:
                age = now.timestamp() - float(clock)
            except ValueError:
                kinds.add("unknown")
                continue
            if age < -_CLOCK_SKEW_TOLERANCE_SECONDS:
                # 수집 시각보다 미래 — 시계가 어긋났거나 값이 잘못됐다. 성공·실패 어느 쪽으로도 믿지 않는다.
                _log.warning("zabbix web scenario lastclock is %.0fs in the future (host=%s) — status unknown",
                             -age, payload.get("host") or payload.get("hostid"))
                kinds.add("unknown")
                continue
            if not age <= self._web_scenario_stale_seconds:  # nan 도 stale 쪽으로
                kinds.add("stale")
                continue
            try:
                raw_step = scenario.get("failed_step")   # 숫자 0 과 문자열 "0" 은 같은 성공이다(빈 값·없음만 unknown)
                step = float(str("" if raw_step is None else raw_step))
            except ValueError:
                kinds.add("unknown")
                continue
            kinds.add("fail" if step > 0 else "ok" if step == 0 else "unknown")
        if "fail" in kinds:
            return "offline"
        if kinds == {"ok"}:
            return "online"
        if kinds == {"stale"}:
            return "stale"
        return "unknown"

    def _agent_availability(self, payload: dict) -> str:
        """Zabbix 가 에이전트에 대해 말한 것만: available · unavailable · unknown · no_interface · not_monitored.

        에이전트 인터페이스(type 1)의 available 과 액티브 점검(active_available)을 함께 본다(0 모름 · 1 가능 · 2 불가).
        하나라도 불가면 unavailable(Zabbix 화면의 빨강·노랑) — 불가가 섞였는데 available 이라 하지 않는다.
        no_interface = 에이전트 인터페이스가 없고 액티브 점검 상태도 모름. type 이 없는 입력(파일)은 에이전트로 본다.
        """
        if str(payload.get("status")) == "1":
            return "not_monitored"  # Zabbix 에서 감시를 끈 호스트
        interfaces = payload.get("interfaces")
        agents = [i for i in interfaces if isinstance(i, dict) and str(i.get("type") or "1") == "1"] \
            if isinstance(interfaces, list) else []
        states = [str(i.get("available")) for i in agents] + [str(payload.get("active_available"))]
        if "2" in states:
            return "unavailable"
        if "1" in states:
            return "available"
        return "unknown" if agents else "no_interface"

    def _unavailable_since(self, payload: dict) -> tuple[str | None, str]:
        """불가(available=2)인 인터페이스가 처음 실패한 시각(ISO, UTC)과 Zabbix 가 적은 오류 문구. 없으면 (None, "").

        여러 인터페이스가 불가면 가장 오래된 시각을 쓴다. 오류 문구는 200자까지(주소 · 포트가 들어 있을 수 있다 —
        자산 화면을 보는 역할은 이미 호스트 IP 를 본다)."""
        interfaces = payload.get("interfaces")
        if not isinstance(interfaces, list):
            return None, ""
        since: float | None = None
        why = ""
        for i in interfaces:
            if not isinstance(i, dict) or str(i.get("available")) != "2":
                continue
            try:
                clock = float(str(i.get("errors_from") or "0"))
            except ValueError:
                clock = 0.0
            if clock > 0 and (since is None or clock < since):
                since = clock
            why = why or str(i.get("error") or "").strip()[:200]
        iso = datetime.fromtimestamp(since, tz=timezone.utc).isoformat() if since else None
        return iso, why

    def _availability(self, payload: dict) -> tuple[str, str, str]:
        """웹 시나리오를 뺀 Zabbix 가용성 → (호스트 상태, 관측 이름, 관측 값). 에이전트가 먼저다:
        에이전트가 불가면 SNMP 가 살아 있어도 offline(전에는 목록 앞쪽 인터페이스가 이겼다)."""
        agent = self._agent_availability(payload)
        if agent in ("unavailable", "not_monitored"):
            return "offline", "zabbix_agent_status", agent
        if agent == "available":
            return "online", "zabbix_agent_status", agent
        interfaces = payload.get("interfaces")
        others = {str(i.get("available")) for i in interfaces
                  if isinstance(i, dict) and str(i.get("type") or "1") != "1"} if isinstance(interfaces, list) else set()
        if "2" in others:
            return "offline", "zabbix_interface_status", "unavailable"
        if "1" in others:
            return "online", "zabbix_interface_status", "available"
        return "unknown", "zabbix_agent_status", agent

    def _login(self) -> str:
        if not self._username or not self._password:
            raise RuntimeError("Zabbix API credentials are missing")
        try:
            return str(self._api_call("user.login", {"username": self._username, "password": self._password}))
        except RuntimeError as exc:
            if "Invalid params" not in str(exc):
                raise
        return str(self._api_call("user.login", {"user": self._username, "password": self._password}))

    def _api_call(self, method: str, params: dict[str, object], *, auth: str | None = None):
        prefer_auth_header = bool(auth and self._token)
        try:
            return self._perform_api_call(method, params, auth=auth, use_auth_header=prefer_auth_header)
        except RuntimeError as exc:
            if auth and not prefer_auth_header and 'unexpected parameter "auth"' in str(exc):
                return self._perform_api_call(method, params, auth=auth, use_auth_header=True)
            raise

    def _perform_api_call(
        self,
        method: str,
        params: dict[str, object],
        *,
        auth: str | None = None,
        use_auth_header: bool = False,
    ):
        if not self._api_url:
            raise RuntimeError("Zabbix API URL is not configured")
        payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
        if auth and not use_auth_header:
            payload["auth"] = auth
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json-rpc"}
        if auth and use_auth_header:
            headers["Authorization"] = f"Bearer {auth}"
        req = request.Request(
            self._api_url,
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self._request_timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except error.URLError as exc:
            raise RuntimeError(f"Zabbix API request failed: {exc}") from exc
        if "error" in data:
            err = data["error"]
            raise RuntimeError(f"Zabbix API error {err.get('code')}: {err.get('message')} {err.get('data', '')}".strip())
        return data.get("result", [])

    def _make_id(self, prefix: str, record: CollectorRecord, *, stable: bool = False) -> str:
        """Generate a deterministic ID for a collector record.

        Parameters
        ----------
        prefix:
            Record category (``host``, ``item``, ``problem``).
        record:
            The source record.
        stable:
            When *True*, the ID is derived from source+prefix+external_id only,
            without the collection timestamp.  Use this for "current-state"
            observations (host availability, metric snapshots) so that repeated
            polling cycles overwrite the previous record instead of accumulating
            duplicates in the store.
        """
        if stable:
            key = f"zabbix|{prefix}|{record.external_id}"
        else:
            key = f"zabbix|{prefix}|{record.external_id}|{record.observed_at.isoformat()}"
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
        return f"zabbix-{prefix}-{digest[:16]}"

    def _str(self, value: object) -> str | None:
        return value if isinstance(value, str) and value else None

