from __future__ import annotations

import io
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from mori_soc.api.contracts import EvidenceRef, QueryRequest, QueryResponse
from mori_soc.models import (
    AccountObservation,
    Alert,
    ControlCheckResult,
    DirectoryAccount,
    GroupMembership,
    Host,
    HostAlias,
    HostObservation,
    PrivilegeBinding,
    QueryResult,
    SourceSync,
    Vulnerability,
)
from mori_soc.services.csv_export import safe_dict_writer

from .query_catalog import get_template_query


@dataclass(slots=True)
class InMemoryQueryStore:
    hosts: list[Host] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    vulnerabilities: list[Vulnerability] = field(default_factory=list)
    query_results: list[QueryResult] = field(default_factory=list)
    observations: list[HostObservation] = field(default_factory=list)
    host_aliases: list[HostAlias] = field(default_factory=list)
    source_syncs: list[SourceSync] = field(default_factory=list)
    # Phase 2
    control_checks: list[ControlCheckResult] = field(default_factory=list)
    directory_accounts: list[DirectoryAccount] = field(default_factory=list)
    privilege_bindings: list[PrivilegeBinding] = field(default_factory=list)
    group_memberships: list[GroupMembership] = field(default_factory=list)
    account_observations: list[AccountObservation] = field(default_factory=list)


class QueryService:
    """Query execution engine with intent → handler registry dispatch."""

    # ── Intent registry: maps intent name → handler method name ──────────
    _INTENT_HANDLERS: dict[str, str] = {
        "alert_summary": "_alert_summary",
        "offline_hosts": "_offline_hosts",
        "top_vulnerable_hosts": "_top_vulnerable_hosts",
        "host_timeline": "_host_timeline",
        "fleet_checkin_gap": "_fleet_checkin_gap",
        "host_wazuh_alerts": "_host_wazuh_alerts",
        "host_fleet_queries": "_host_fleet_queries",
        "new_high_vulns": "_new_high_vulns",
        "risky_hosts": "_risky_hosts",
        "unmapped_assets": "_unmapped_assets",
        "login_failure_spike": "_login_failure_spike",
        "collection_errors": "_collection_errors",
    }

    def __init__(self, store: InMemoryQueryStore) -> None:
        self.store = store

    def execute(self, request: QueryRequest) -> QueryResponse:
        template = get_template_query(request.intent)
        if template is None:
            return QueryResponse(
                summary=f"Unsupported query intent: {request.intent}",
                filters={**request.filters, "time_range": request.scope.time_range},
                evidence=[],
                meta={"intent": request.intent, "supported": False},
            )

        handler_name = self._INTENT_HANDLERS.get(template.intent)
        if handler_name is not None:
            handler = getattr(self, handler_name)
            return handler(request, template.query_id)

        return QueryResponse(
            summary=f"Intent recognized but not implemented: {template.intent}",
            filters={**request.filters, "time_range": request.scope.time_range},
            evidence=[],
            meta={"intent": template.intent, "supported": False},
        )

    def _alert_summary(self, request: QueryRequest, query_id: str) -> QueryResponse:
        since = self._since(request.scope.time_range)
        severities = self._severity_filter(request.scope.severity) or {"high", "critical"}
        alerts = [
            alert
            for alert in self.store.alerts
            if alert.observed_at >= since
            and alert.severity in severities
            and self._matches_source(alert.source, request.scope.source)
        ]
        source_counts = Counter(alert.source for alert in alerts)
        top_sources = ", ".join(f"{source}:{count}" for source, count in source_counts.most_common(3)) or "none"
        severity_label = request.scope.severity or "high/critical"
        source_label = f"{request.scope.source} " if request.scope.source else ""
        evidence = [
            EvidenceRef(
                source=alert.source,
                record_id=alert.alert_id,
                raw_ref=alert.raw_ref,
                summary=alert.message,
            )
            for alert in sorted(alerts, key=lambda item: item.observed_at, reverse=True)[:5]
        ]
        return QueryResponse(
            summary=f"최근 {request.scope.time_range} 동안 {len(alerts)}건의 {source_label}{severity_label} alert가 있었고 주요 소스는 {top_sources} 입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(alerts)},
        )

    def _dedup_hosts(self, hosts: list) -> list:
        """hostname 기준으로 중복 호스트를 제거한다.

        같은 hostname이 구형/신형 host_id 두 개로 저장된 경우,
        last_seen_at이 더 최신인 행을 우선 남긴다. 동점이면 server-/pc-/neutral- prefix가
        있는 신형 ID를 우선한다.
        """
        from datetime import datetime, timezone

        _epoch = datetime.min.replace(tzinfo=timezone.utc)
        best: dict[str, object] = {}
        for h in hosts:
            key = h.hostname.lower()
            existing = best.get(key)
            if existing is None:
                best[key] = h
            else:
                row_ts = h.last_seen_at or _epoch
                existing_ts = existing.last_seen_at or _epoch
                has_prefix = any(h.host_id.startswith(p) for p in ("server-", "pc-", "neutral-"))
                if row_ts > existing_ts or (row_ts == existing_ts and has_prefix):
                    best[key] = h
        return list(best.values())

    def _offline_hosts(self, request: QueryRequest, query_id: str) -> QueryResponse:
        all_offline = [host for host in self.store.hosts if host.status == "offline"]
        offline_hosts = self._dedup_hosts(all_offline)
        evidence = [
            EvidenceRef(source="hosts", record_id=host.host_id, summary=host.hostname) for host in offline_hosts[:10]
        ]
        names = ", ".join(host.hostname for host in offline_hosts[:5]) or "없음"
        return QueryResponse(
            summary=f"현재 offline 상태 호스트는 {len(offline_hosts)}대이며 대표 호스트는 {names} 입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(offline_hosts)},
        )

    def _finding_index(self):  # type: ignore[no-untyped-def]
        """취약점 건 · 구간 색인 — 화면(지표 스냅샷)과 같은 묶음 규칙(services/vuln_findings)."""
        from mori_soc.services.vuln_findings import build_finding_index
        return build_finding_index(self.store.vulnerabilities, {h.host_id: h.hostname for h in self.store.hosts})

    def _top_vulnerable_hosts(self, request: QueryRequest, query_id: str) -> QueryResponse:
        """**지금 열린** 취약점이 많은 호스트 — 자산 화면의 호스트별 수와 같은 수(건 단위 · 같은 호스트명은 합산).

        예전엔 닫힌 행까지, host_id 별로 셌다(재스캔마다 부풀어 "rohee 8033"). 기간은 적용하지 않는다 — 지금의 상태다.
        """
        limit = self._limit(request, default=5)
        severities = self._severity_filter(request.scope.severity)
        hostnames = {host.host_id: host.hostname for host in self.store.hosts}
        counts: dict[str, int] = defaultdict(int)
        display: dict[str, str] = {}
        rep_host_id: dict[str, str] = {}
        for vuln in self._finding_index().open:
            if not self._matches_source(vuln.source, request.scope.source):
                continue
            if severities and vuln.severity not in severities:
                continue
            name = str(hostnames.get(vuln.host_id, vuln.host_id))
            counts[name.lower()] += 1
            display.setdefault(name.lower(), name)
            rep_host_id.setdefault(name.lower(), vuln.host_id)
        ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        evidence = [
            EvidenceRef(source="vulnerabilities", record_id=rep_host_id[key], summary=f"{display[key]}:{count}")
            for key, count in ranked[:limit]
        ]
        summary = ", ".join(f"{display[key]}({count})" for key, count in ranked[:limit]) or "없음"
        source_label = f"{request.scope.source} " if request.scope.source else ""
        severity_label = f"{request.scope.severity} " if request.scope.severity else ""
        return QueryResponse(
            summary=f"지금 열린 {source_label}{severity_label}취약점이 많은 호스트는 {summary} 입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(ranked), "limit": limit, "scope": "open",
                  "open_total": sum(counts.values())},
        )

    def _host_timeline(self, request: QueryRequest, query_id: str) -> QueryResponse:
        host_id = self._resolve_host_id(request)
        since = self._since(request.scope.time_range)
        timeline: list[EvidenceRef] = []
        if host_id is None:
            return QueryResponse(
                summary="host_timeline 질의에는 host_id 또는 hostname이 필요합니다.",
                filters=self._filters(request),
                evidence=[],
                meta={"query_id": query_id, "count": 0},
            )
        for alert in self.store.alerts:
            if alert.host_id == host_id and alert.observed_at >= since:
                timeline.append(EvidenceRef(alert.source, alert.alert_id, alert.raw_ref, alert.message))
        for result in self.store.query_results:
            if result.host_id == host_id and result.observed_at >= since:
                timeline.append(EvidenceRef(result.source, result.query_result_id, result.raw_ref, result.query_name))
        for observation in self.store.observations:
            if observation.host_id == host_id and observation.observed_at >= since:
                timeline.append(
                    EvidenceRef(
                        observation.source,
                        observation.observation_id,
                        observation.raw_ref,
                        f"{observation.observation_type}:{observation.metric_name}",
                    )
                )
        return QueryResponse(
            summary=f"호스트 {host_id}의 최근 {request.scope.time_range} 타임라인 이벤트는 {len(timeline)}건입니다.",
            filters=self._filters(request),
            evidence=timeline[:20],
            meta={"query_id": query_id, "count": len(timeline), "host_id": host_id},
        )

    def _fleet_checkin_gap(self, request: QueryRequest, query_id: str) -> QueryResponse:
        since = self._since(request.scope.time_range)
        latest_checkins: dict[str, datetime] = {}
        for observation in self.store.observations:
            if observation.source == "fleet" and observation.metric_name == "fleet_status":
                latest = latest_checkins.get(observation.host_id)
                if latest is None or observation.observed_at > latest:
                    latest_checkins[observation.host_id] = observation.observed_at
        raw_stale = [
            host for host in self.store.hosts if host.host_id not in latest_checkins or latest_checkins[host.host_id] < since
        ]
        stale_hosts = self._dedup_hosts(raw_stale)
        evidence = [EvidenceRef(source="fleet", record_id=host.host_id, summary=host.hostname) for host in stale_hosts[:10]]
        return QueryResponse(
            summary=f"최근 {request.scope.time_range} 안에 Fleet 체크인이 없거나 오래된 호스트는 {len(stale_hosts)}대입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(stale_hosts)},
        )

    def _host_wazuh_alerts(self, request: QueryRequest, query_id: str) -> QueryResponse:
        host_id = self._resolve_host_id(request)
        since = self._since(request.scope.time_range)
        if host_id is None:
            return QueryResponse(
                summary="host_wazuh_alerts 질의에는 host_id 또는 hostname이 필요합니다.",
                filters=self._filters(request),
                evidence=[],
                meta={"query_id": query_id, "count": 0},
            )
        alerts = [
            a for a in self.store.alerts
            if a.host_id == host_id and a.source == "wazuh" and a.observed_at >= since
        ]
        alerts = sorted(alerts, key=lambda a: a.observed_at, reverse=True)
        evidence = [
            EvidenceRef(source=a.source, record_id=a.alert_id, raw_ref=a.raw_ref, summary=a.message)
            for a in alerts[:10]
        ]
        return QueryResponse(
            summary=f"호스트 {host_id}의 최근 {request.scope.time_range} Wazuh 경보는 {len(alerts)}건입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(alerts), "host_id": host_id},
        )

    def _host_fleet_queries(self, request: QueryRequest, query_id: str) -> QueryResponse:
        host_id = self._resolve_host_id(request)
        since = self._since(request.scope.time_range)
        if host_id is None:
            return QueryResponse(
                summary="host_fleet_queries 질의에는 host_id 또는 hostname이 필요합니다.",
                filters=self._filters(request),
                evidence=[],
                meta={"query_id": query_id, "count": 0},
            )
        results = [
            r for r in self.store.query_results
            if r.host_id == host_id and r.source == "fleet" and r.observed_at >= since
        ]
        results = sorted(results, key=lambda r: r.observed_at, reverse=True)
        evidence = [
            EvidenceRef(source=r.source, record_id=r.query_result_id, raw_ref=r.raw_ref, summary=r.query_name or "fleet_query")
            for r in results[:10]
        ]
        return QueryResponse(
            summary=f"호스트 {host_id}의 최근 {request.scope.time_range} Fleet query 결과는 {len(results)}건입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(results), "host_id": host_id},
        )

    def _new_high_vulns(self, request: QueryRequest, query_id: str) -> QueryResponse:
        """기간 안에 **처음** 탐지된 높음 이상 취약점 — "신규 N · 그중 열림 M" 을 함께 답한다(지금 열린 전체도).

        건(호스트 · CVE · 패키지)의 구간으로 센다 — 전부터 있던 취약점이 재스캔으로 다시 기록된 것은 신규가 아니다.
        예전엔 닫힌 행까지 행 수를 답해("최근 7일 trivy high 1229건") 화면의 열린 수(109)와 맞지 않았다.
        """
        since = self._since(request.scope.time_range)
        severities = self._severity_filter(request.scope.severity) or {"critical", "high"}
        fi = self._finding_index()

        def _mine(v: Vulnerability) -> bool:
            return v.severity in severities and self._matches_source(v.source, request.scope.source)

        new = sorted((e.as_row() for e in fi.episodes if e.start >= since), key=lambda v: v.detected_at, reverse=True)
        new = [v for v in new if _mine(v)]
        still_open = sum(1 for v in new if v.resolved_at is None)
        open_total = sum(1 for v in fi.open if _mine(v))
        hostnames = {h.host_id: h.hostname for h in self.store.hosts}
        evidence = [
            EvidenceRef(
                source=v.source,
                record_id=v.vuln_id,
                raw_ref=v.raw_ref,
                summary=f"{hostnames.get(v.host_id, v.host_id)} / {v.cve or 'no-cve'} ({v.severity})"
                        + ("" if v.resolved_at is None else " · 해결됨"),
            )
            for v in new[:10]
        ]
        source_label = f"{request.scope.source} " if request.scope.source else ""
        severity_label = request.scope.severity or "high 이상"
        return QueryResponse(
            summary=(f"최근 {request.scope.time_range} 새로 탐지된 {source_label}{severity_label} 취약점은 {len(new)}건이고, "
                     f"그중 {still_open}건이 아직 열려 있습니다. (지금 열린 {source_label}{severity_label} 취약점 전체: {open_total}건)"),
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(new), "new": len(new), "new_open": still_open,
                  "open_total": open_total},
        )

    def _risky_hosts(self, request: QueryRequest, query_id: str) -> QueryResponse:
        since = self._since(request.scope.time_range)
        alert_counts: dict[str, int] = defaultdict(int)
        for alert in self.store.alerts:
            if alert.observed_at >= since and alert.severity in {"critical", "high"} and alert.host_id:
                alert_counts[alert.host_id] += 1
        unstable_statuses = {"offline", "unknown", "stale"}
        raw_risky = [
            h for h in self.store.hosts
            if alert_counts[h.host_id] > 0 or h.status in unstable_statuses
        ]
        risky = self._dedup_hosts(raw_risky)
        risky = sorted(risky, key=lambda h: alert_counts[h.host_id], reverse=True)
        evidence = [
            EvidenceRef(
                source="hosts",
                record_id=h.host_id,
                raw_ref=None,
                summary=f"{h.hostname} (alerts:{alert_counts[h.host_id]}, status:{h.status})",
            )
            for h in risky[:10]
        ]
        return QueryResponse(
            summary=f"경보가 많거나 상태가 불안정한 호스트는 {len(risky)}대입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(risky)},
        )

    def _unmapped_assets(self, request: QueryRequest, query_id: str) -> QueryResponse:
        sources_per_host: dict[str, set[str]] = defaultdict(set)
        for alias in self.store.host_aliases:
            sources_per_host[alias.host_id].add(alias.source)
        target_sources = {"fleet", "wazuh", "zabbix"}
        raw_unmapped = [
            h for h in self.store.hosts
            if not target_sources.issubset(sources_per_host[h.host_id])
        ]
        unmapped = self._dedup_hosts(raw_unmapped)
        evidence = [
            EvidenceRef(
                source="hosts",
                record_id=h.host_id,
                raw_ref=None,
                summary=f"{h.hostname} (매핑된 소스: {', '.join(sorted(sources_per_host[h.host_id])) or '없음'})",
            )
            for h in unmapped[:10]
        ]
        return QueryResponse(
            summary=f"Fleet/Wazuh/Zabbix 중 하나라도 매핑되지 않은 자산은 {len(unmapped)}대입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(unmapped)},
        )

    def _login_failure_spike(self, request: QueryRequest, query_id: str) -> QueryResponse:
        since = self._since(request.scope.time_range)
        login_keywords = {"login", "authentication", "auth", "logon", "pam", "sshd", "failed"}
        failure_alerts = [
            a for a in self.store.alerts
            if a.observed_at >= since
            and any(kw in (a.rule_name or "").lower() or kw in a.message.lower() for kw in login_keywords)
        ]
        host_counts: dict[str, int] = defaultdict(int)
        for a in failure_alerts:
            if a.host_id:
                host_counts[a.host_id] += 1
        ranked = sorted(host_counts.items(), key=lambda x: x[1], reverse=True)
        hostnames = {h.host_id: h.hostname for h in self.store.hosts}
        evidence = [
            EvidenceRef(source="alerts", record_id=host_id, raw_ref=None,
                        summary=f"{hostnames.get(host_id, host_id)}: {count}건")
            for host_id, count in ranked[:10]
        ]
        top = ", ".join(f"{hostnames.get(hid, hid)}({cnt})" for hid, cnt in ranked[:3]) or "없음"
        return QueryResponse(
            summary=f"최근 {request.scope.time_range} 로그인 실패가 많은 호스트는 {top} 입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(ranked)},
        )

    def _collection_errors(self, request: QueryRequest, query_id: str) -> QueryResponse:
        since = self._since(request.scope.time_range)
        error_keywords = {"error", "fail", "timeout", "unreachable", "unavailable"}
        error_obs = [
            o for o in self.store.observations
            if o.observed_at >= since
            and any(kw in (o.observation_type or "").lower() or kw in (o.metric_name or "").lower() for kw in error_keywords)
        ]
        error_alerts = [
            a for a in self.store.alerts
            if a.observed_at >= since
            and any(kw in (a.rule_name or "").lower() for kw in error_keywords)
        ]
        host_counts: dict[str, int] = defaultdict(int)
        for o in error_obs:
            host_counts[o.host_id] += 1
        for a in error_alerts:
            if a.host_id:
                host_counts[a.host_id] += 1
        ranked = sorted(host_counts.items(), key=lambda x: x[1], reverse=True)
        hostnames = {h.host_id: h.hostname for h in self.store.hosts}
        evidence = [
            EvidenceRef(source="observations", record_id=host_id, raw_ref=None,
                        summary=f"{hostnames.get(host_id, host_id)}: {count}건")
            for host_id, count in ranked[:10]
        ]
        top = ", ".join(f"{hostnames.get(hid, hid)}({cnt})" for hid, cnt in ranked[:3]) or "없음"
        return QueryResponse(
            summary=f"최근 {request.scope.time_range} 수집 오류가 반복된 호스트는 {top} 입니다.",
            filters=self._filters(request),
            evidence=evidence,
            meta={"query_id": query_id, "count": len(ranked)},
        )

    def _since(self, time_range: str) -> datetime:
        amount = int(time_range[:-1])
        unit = time_range[-1]
        mapping = {"m": timedelta(minutes=amount), "h": timedelta(hours=amount), "d": timedelta(days=amount)}
        delta = mapping.get(unit, timedelta(hours=24))
        return datetime.now(tz=timezone.utc) - delta

    def _severity_filter(self, severity: str | None) -> set[str] | None:
        if not severity:
            return None
        return {part.strip() for part in severity.split(",") if part.strip()}

    def _resolve_host_id(self, request: QueryRequest) -> str | None:
        if request.scope.host_id:
            return request.scope.host_id
        if request.scope.hostname:
            matching_hosts = [host for host in self.store.hosts if host.hostname == request.scope.hostname]
            if len(matching_hosts) == 1:
                return matching_hosts[0].host_id
            if request.scope.source:
                source_host_ids = {
                    alias.host_id for alias in self.store.host_aliases if alias.source == request.scope.source
                }
                scoped_matches = [host for host in matching_hosts if host.host_id in source_host_ids]
                if len(scoped_matches) == 1:
                    return scoped_matches[0].host_id
            if matching_hosts:
                return matching_hosts[0].host_id
        return None

    def _filters(self, request: QueryRequest) -> dict[str, str]:
        filters = {"time_range": request.scope.time_range}
        if request.scope.host_id:
            filters["host_id"] = request.scope.host_id
        if request.scope.hostname:
            filters["hostname"] = request.scope.hostname
        if request.scope.severity:
            filters["severity"] = request.scope.severity
        if request.scope.source:
            filters["source"] = request.scope.source
        for key, value in request.filters.items():
            filters[key] = str(value)
        return filters

    def _matches_source(self, candidate: str, requested: str | None) -> bool:
        return requested is None or candidate == requested

    def _limit(self, request: QueryRequest, default: int = 10, maximum: int = 100) -> int:
        value = request.filters.get("limit")
        if value is None:
            return default
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return default
        return max(1, min(parsed, maximum))


def query_response_to_csv(response: QueryResponse) -> str:
    payload = response.to_dict()
    filters = payload.get("filters") if isinstance(payload.get("filters"), dict) else {}
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    evidence = payload.get("evidence") if isinstance(payload.get("evidence"), list) else []
    # 필터/메타 키를 한글로 매핑
    _filter_kr = lambda k: f"필터_{k}"
    _meta_kr = lambda k: f"메타_{k}"
    base_row = {
        "질의요약": _csv_value(payload.get("summary")),
        "증거수": str(len(evidence)),
        **{_filter_kr(key): _csv_value(value) for key, value in sorted(filters.items())},
        **{_meta_kr(key): _csv_value(value) for key, value in sorted(meta.items())},
    }
    rows = [
        {
            **base_row,
            "증거출처": _csv_value(item.get("source")),
            "증거레코드ID": _csv_value(item.get("record_id")),
            "증거원본참조": _csv_value(item.get("raw_ref")),
            "증거요약": _csv_value(item.get("summary")),
        }
        for item in evidence
        if isinstance(item, dict)
    ]
    if not rows:
        rows = [
            {
                **base_row,
                "증거출처": "",
                "증거레코드ID": "",
                "증거원본참조": "",
                "증거요약": "",
            }
        ]

    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)

    buffer = io.StringIO()
    writer = safe_dict_writer(buffer, fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _csv_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple, set)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)