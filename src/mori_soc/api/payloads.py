"""Pure payload builders and low-level rendering helpers (Task J-4a).

Extracted verbatim from ``server.py`` so route modules can share them without
importing the FastAPI app factory. Stateless: every function takes its inputs
explicitly. Dependency direction: ``i18n -> templates -> payloads -> server``.
"""
from __future__ import annotations

import heapq
import json
import os
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote as _url_quote

from mori_soc.api.contracts import QueryRequest, QueryScope
from mori_soc.api.templates import (
    DEFAULT_USER_DASHBOARD_PREFERENCES,
    USER_DASHBOARD_ASSET_COLUMN_LABELS,
    USER_DASHBOARD_CARD_LABELS,
    USER_DASHBOARD_GUIDE_LABELS,
    USER_DASHBOARD_SECTION_LABELS,
    docs_portal_default,
)
from mori_soc.services.intent_parser import NaturalLanguageQueryParser
from mori_soc.services.metrics import (
    MetricSnapshot,
    access_record_coverage_sets,
    asset_name_keys,
    build_metric_snapshot,
    hosts_without_owner,
    is_my_asset,
    is_scan_artifact,
    pct_int,
    reporting_sources,
    source_rows,
    to_z,
)
from mori_soc.services.metrics import iso_z as _isoformat
from mori_soc.services.query_service import InMemoryQueryStore, QueryService
from mori_soc.services.views import (
    _risk_of,
    host_risk_summary_view,
    latest_host_status_view,
)


def build_query_request(payload: Mapping[str, Any]) -> QueryRequest:
    intent = payload.get("intent")
    if not isinstance(intent, str) or not intent.strip():
        raise ValueError("query payload must include a non-empty string intent")

    scope_payload = payload.get("scope") or {}
    if not isinstance(scope_payload, Mapping):
        raise ValueError("query payload scope must be an object")

    filters_payload = payload.get("filters") or {}
    if not isinstance(filters_payload, Mapping):
        raise ValueError("query payload filters must be an object")

    scope = QueryScope(
        time_range=_optional_string(scope_payload.get("time_range")) or "24h",
        host_id=_optional_string(scope_payload.get("host_id")),
        hostname=_optional_string(scope_payload.get("hostname")),
        severity=_optional_string(scope_payload.get("severity")),
        source=_optional_string(scope_payload.get("source")),
    )
    return QueryRequest(intent=intent.strip(), scope=scope, filters=dict(filters_payload))


def interpret_query_text(text: str, store: Any = None) -> dict[str, Any]:
    """자연어 → 질의 해석. ``store`` 를 주면 (1) 예시를 이 환경의 실제 호스트 · 소스로 채우고
    (2) 문맥에서 뽑은 호스트명이 수집된 호스트가 아니면 경고를 싣는다(오탈자 · 오인식을 조용히 넘기지 않는다)."""
    from mori_soc.services.intent_parser import guide_example_items
    result = NaturalLanguageQueryParser().interpret(text).to_dict()
    items = guide_example_items(store)
    result["guide_example_items"] = items                      # [{id, params, text}] — 화면이 id 로 번역한다
    result["guide_examples"] = [item["text"] for item in items]
    hostname = (result.get("scope") or {}).get("hostname")
    if store is not None and hostname and getattr(store, "hosts", None):
        from mori_soc.services.metrics import asset_name_keys
        if str(hostname).strip().lower() not in asset_name_keys(store):
            result["warnings"] = [*result.get("warnings", []),
                                  f"'{hostname}' 은(는) 수집된 호스트 이름이 아닙니다. 이름에 공백 · 특수문자가 있으면 따옴표로 감싸 주세요."]
    return result


def build_dashboard_payload(
    service: QueryService,
    *,
    asset_owners: Mapping[str, dict[str, Any]] | None = None,
    vuln_actions: Mapping[str, Mapping[str, Any]] | None = None,
    host_risk: Mapping[str, Mapping[str, Any]] | None = None,
    metrics: MetricSnapshot | None = None,
) -> dict[str, Any]:
    """host_risk: ``risk_assessment.host_risk_scores`` 결과(hostname → 점수·등급). None 이면 위험 열람 권한이
    없는 요청 — risk_score 를 None 으로 싣는다(0 은 "열린 취약점 없음"이라는 뜻이라 쓰지 않는다).
    metrics: 요청의 지표 스냅샷(없으면 여기서 만든다) — 소스·호스트 수는 모두 여기서 읽는다."""
    store = service.store
    _owners: Mapping[str, dict[str, Any]] = asset_owners or {}
    _vuln_actions: Mapping[str, Mapping[str, Any]] = vuln_actions or {}
    m = metrics or build_metric_snapshot(store, asset_owners=_owners, vuln_actions=_vuln_actions)
    now = m.now
    status_rows = sorted(latest_host_status_view(store, host_risk, m.hosts), key=_latest_status_sort_key)
    risk_rows = host_risk_summary_view(store, host_risk=host_risk, metrics=m)
    source_coverage, reporting, healthy = m.sources.rows, m.sources.reporting, m.sources.healthy
    # Trivy 행에 식별 흔들림 신호를 싣는다 — 스캔마다 같은 취약점이 새 행으로 들어오는지(진단 표 · 불변식 I16)
    source_coverage = [{**r, "identity_churn": m.vuln_identity_churn} if r["source"] == "trivy" else r
                       for r in source_coverage]
    hostnames = {host.host_id: host.hostname for host in store.hosts}

    # 운영 경보(코드 리뷰 제외) 중 높음 이상 — 분류 화면과 같은 모집단(D-15)
    alerts_24h, alerts_12h = m.alerts.high_24h, m.alerts.high_12h
    open_all = m.vulns.severity("all")
    hc = m.hosts.counts
    overview = {
        "total_hosts": hc["total"],
        "online_hosts": hc["online"],
        "offline_hosts": hc["offline"],
        # 알 수 없음 ⊇ 오래된 데이터(stale_hosts) — 현재 상태를 모르는 것이라 online 으로 세지 않는다
        "unknown_hosts": hc["unknown"],
        "stale_hosts": hc["stale"],
        "alerts_24h": len(alerts_24h),
        "alerts_12h": len(alerts_12h),
        # 모든 소스의 열린 취약점 — /assets 의 vulns_open.all 과 같은 값(I3). Trivy 탭은 그 일부
        "critical_vulns": open_all["critical"],
        "high_vulns": open_all["high"],
        # N1: 정상 수집기는 보고 중인 소스의 부분집합 — 카드가 "정상 n / 보고 중 m개 가운데" 로 읽히므로 늘 n ≤ m.
        "sources_reporting": len(reporting),
        # 카드 부제용 실제 목록(B5) — 예전엔 JS 에 "fleet / wazuh / zabbix / trivy / host_log" 고정 문자열
        "sources_reporting_list": [str(item.get("source")) for item in reporting],
        "sources_healthy": len(healthy),
        "sources_unhealthy": m.sources.unhealthy,
        "ingested_records": m.sources.ingested["total"],
        "ingested_alert_window_days": m.sources.ingested["alert_window_days"],
        "is_empty": m.is_empty,
    }

    return {
        "generated_at": _isoformat(now),
        "overview": overview,
        "overview_details": {
            "total_hosts": _status_detail_rows(status_rows),
            "offline_hosts": _status_detail_rows([row for row in status_rows if row.status == "offline"]),
            "alerts_24h": _alert_detail_rows(alerts_24h, hostnames, _owners),
            "critical_vulns": _critical_vuln_detail_rows(m, hostnames, _owners),
            "sources_reporting": reporting,
            "sources_healthy": healthy,
            "ingested_records": [{"entity_type": k, "count": m.sources.ingested[k]}
                                 for k in ("alerts", "vulnerabilities", "query_results", "observations")],
        },
        "source_coverage": source_coverage,
        "latest_status": _status_detail_rows(status_rows[:8]),
        "risk_summary": [
            {
                "host_id": row.host_id,
                "hostname": row.hostname,
                "risk_score": row.risk_score,
                "risk_level": row.risk_level,
                "alert_count_24h": row.alert_count_24h,
                "critical_alert_count_24h": row.critical_alert_count_24h,
                "high_alert_count_24h": row.high_alert_count_24h,
                "vuln_count": row.vuln_count,
                "critical_vuln_count": row.critical_vuln_count,
                "high_vuln_count": row.high_vuln_count,
            }
            for row in risk_rows[:8]
        ],
        "recent_activity": _recent_activity(store),
        "recommended_queries": _recommended_queries(),
    }


def build_pdca_payload(
    service: QueryService,
    *,
    vuln_actions: Mapping[str, Mapping[str, Any]] | None = None,
    alert_triage: Mapping[str, Mapping[str, Any]] | None = None,
    catalog: Mapping[str, Any] | None = None,
    metrics: MetricSnapshot | None = None,
) -> dict[str, Any]:
    """Compliance PDCA 대시보드용 집계 — 숫자는 모두 지표 스냅샷(services.metrics)의 pdca · categories.

    pending_remediations 는 전체 목록(통제 점검 + Trivy critical/high + 높음 이상 경보 + 코드 리뷰, source 태그).
    catalog: 카테고리 표의 유니버스(통제 트리와 같은 병합 카탈로그). 없으면 패키지 카탈로그.
    """
    m = metrics or build_metric_snapshot(service.store, vuln_actions=vuln_actions, alert_triage=alert_triage,
                                         catalog=catalog)
    p = m.pdca
    return {
        "generated_at": _isoformat(m.now),
        "total_checks": p.total_checks,
        "status_counts": dict(p.status_counts),
        "status_pct": dict(p.status_pct),
        "pass_rate": p.pass_rate,
        "readiness_pct": p.readiness_pct,
        "weakness_pct": p.weakness_pct,
        "pdca": dict(p.phases),
        "categories": m.categories,
        "pending_remediations": list(p.pending),
        "pending_count": p.pending_count,
        "overdue_count": p.overdue_count,
        "pending_sources": dict(p.pending_sources),
    }


def build_crosscheck_payload(service: QueryService, account_hosts: Any = None,
                             metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """소스 간 교차 검증 데이터를 생성한다.

    account_hosts: 계정 수집(/ingest/accounts·Fleet)으로 들어온 호스트 키들. 어떤 자산과도 이름이 맞지
    않으면 '미매핑 자산'에 포함한다(B16 — 예전엔 계정이 자산과 연결되지 않아도 미매핑 0).
    미매핑·접속기록 집합은 지표 스냅샷(reconciliation) — 작업 큐 타일과 같은 값.
    """
    store = service.store
    m = metrics or build_metric_snapshot(store, account_hosts=account_hosts)
    now = m.now
    rec = m.reconciliation
    all_host_ids = rec.all_host_ids   # 같은 호스트명 1대 — 대표 host_id (대시보드 "전체 호스트"와 같은 수, D-18)
    canon = rec.canonical_of
    hostnames = {h.host_id: h.hostname for h in store.hosts}
    fleet_ids = rec.by_source.get("fleet", set())
    zabbix_ids = rec.by_source.get("zabbix", set())

    # 1) Zabbix vs Fleet
    zabbix_only = zabbix_ids - fleet_ids
    fleet_only = fleet_ids - zabbix_ids
    zabbix_fleet_both = zabbix_ids & fleet_ids

    # 2) Source coverage vs total hosts
    any_source, no_source, account_unmapped = rec.covered, rec.no_source, rec.account_unmapped

    # 3) Vuln hosts vs recent observation hosts (30d)
    since_30d = now - timedelta(days=30)
    vuln_host_ids = {canon.get(v.host_id, v.host_id) for v in store.vulnerabilities}
    # 실제 등록된 호스트에 대한 관측만 카운트 (고아 observation 제외)
    recent_obs_ids = {canon[o.host_id] for o in store.observations if o.observed_at >= since_30d and o.host_id in canon}
    vuln_no_obs = vuln_host_ids - recent_obs_ids

    # 5) 접속기록 소스 커버리지 — in-scope 서버 중 접속기록 로그 소스(Wazuh/Loki/host_log)가
    #    안 붙은 서버 = 접속기록 미수집 의심. MORI다움: raw 로그 없이 '어디가 비었나'를 증명.
    server_ids, access_covered, access_uncovered = rec.server_ids, rec.access_covered, rec.access_uncovered

    # Sources per host for detail
    sources_per_host: dict[str, list[str]] = {}
    for alias in store.host_aliases:
        hid = canon.get(alias.host_id, alias.host_id)
        sources_per_host.setdefault(hid, [])
        if alias.source not in sources_per_host[hid]:
            sources_per_host[hid].append(alias.source)

    def _host_row(hid: str) -> dict[str, Any]:
        return {"host_id": hid, "hostname": hostnames.get(hid, hid), "sources": sources_per_host.get(hid, [])}

    return {
        "generated_at": _isoformat(now),
        "checks": [
            {
                "id": "zabbix_vs_fleet",
                "title": "Zabbix 자산 vs Fleet 자산",
                "description": "Zabbix(서버)와 Fleet(PC)에서 수집된 자산을 교차 비교합니다.",
                "zabbix_count": len(zabbix_ids),
                "fleet_count": len(fleet_ids),
                "both_count": len(zabbix_fleet_both),
                "zabbix_only_count": len(zabbix_only),
                "fleet_only_count": len(fleet_only),
                "zabbix_only": sorted([_host_row(h) for h in zabbix_only], key=lambda x: x["hostname"])[:50],
                "fleet_only": sorted([_host_row(h) for h in fleet_only], key=lambda x: x["hostname"])[:50],
            },
            {
                "id": "source_coverage",
                "title": "소스 커버리지 vs 전체 자산",
                "description": "모든 수집 소스에서 한 번도 관측되지 않은 자산을 찾습니다.",
                # 전체 = 수집 + 미수집. 자산과 연결되지 않은 계정 수집 호스트도 미수집에 세므로 전체에도 넣는다
                "total_hosts": len(any_source) + rec.unmapped_assets,
                "covered_hosts": len(any_source),
                "uncovered_hosts": rec.unmapped_assets,
                # 계정 수집 호스트 중 자산과 연결 안 된 것(호스트명이 Zabbix/Fleet 자산명과 다름) — B16
                "account_unmapped_count": len(account_unmapped),
                "account_unmapped": account_unmapped[:50],
                "all_hosts": sorted([_host_row(h) for h in all_host_ids], key=lambda x: x["hostname"])[:200],
                "covered": sorted([_host_row(h) for h in any_source], key=lambda x: x["hostname"])[:200],
                "uncovered": (sorted([_host_row(h) for h in no_source], key=lambda x: x["hostname"])
                              + [{"host_id": h, "hostname": h, "sources": ["accounts"]} for h in account_unmapped])[:50],
            },
            {
                "id": "access_record_coverage",
                "title": "접속기록 소스 커버리지 (서버)",
                "description": "in-scope 서버 중 접속기록 로그 소스(Wazuh/Loki/호스트로그)가 붙지 않은 서버를 찾습니다. 안전조치 제8조·ISMS-P 2.9.4.",
                "servers_total": len(server_ids),
                "covered_hosts": len(access_covered),
                "uncovered_hosts": len(access_uncovered),
                "covered": sorted([_host_row(h) for h in access_covered], key=lambda x: x["hostname"])[:200],
                "uncovered": sorted([_host_row(h) for h in access_uncovered], key=lambda x: x["hostname"])[:50],
            },
            {
                "id": "vuln_vs_observation",
                "title": "취약점 자산 vs 최근 관측 자산",
                "description": "취약점이 존재하지만 최근 30일 내 관측(로그/메트릭)이 없는 자산을 찾습니다.",
                "vuln_hosts": len(vuln_host_ids),
                "recent_obs_hosts": len(recent_obs_ids),
                "vuln_no_observation_count": len(vuln_no_obs),
                "vuln_no_observation": sorted([_host_row(h) for h in vuln_no_obs], key=lambda x: x["hostname"])[:50],
            },
            {
                "id": "ldap_summary",
                "title": "LDAP/AD 계정 현황",
                "description": "디렉터리 계정 수와 권한 바인딩 현황을 요약합니다.",
                "total_accounts": len(store.directory_accounts),
                "privileged_accounts": (dir_priv := sum(1 for a in m.directory if a["is_privileged"])),
                # 같은 값의 분명한 이름 — 계정 탭의 "특권"(로컬 계정, local_privileged)과 다른 모집단(D-21)
                "directory_privileged_accounts": dir_priv,
                "total_privilege_bindings": len(store.privilege_bindings),
                "total_group_memberships": len(store.group_memberships),
            },
        ],
    }


def _unavailable_fields(obs: Any, status: str) -> dict[str, Any]:
    """최신 Zabbix 관측의 "불가 시작 시각 · 오류 문구". 호스트가 지금 오프라인이 아니면 빈 값(지난 장애를 끌고 오지 않는다)."""
    raw = getattr(obs, "raw_payload", None) or {}
    if status != "offline" or not (raw.get("unavailable_since") or raw.get("unavailable_error")):
        return {"unavailable_since": None, "unavailable_error": ""}
    return {"unavailable_since": to_z(str(raw.get("unavailable_since") or "")) or None,
            "unavailable_error": str(raw.get("unavailable_error") or "")}


def build_assets_payload(
    service: QueryService,
    owners: dict[str, dict[str, Any]] | None = None,
    plans: dict[str, dict[str, Any]] | None = None,
    vuln_actions: dict[str, dict[str, Any]] | None = None,
    host_risk: Mapping[str, Mapping[str, Any]] | None = None,
    metrics: MetricSnapshot | None = None,
    profile: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """host_risk: build_dashboard_payload 와 같은 뜻(None = 위험 열람 권한 없음 → risk_score None).
    profile: 요청한 사용자의 프로필(담당 서버 · 표시 이름) — 행마다 is_mine 과 "내 서버" 요약(mine)을 싣는다.
    취약점 건수 · 조치 상태(remediation_state · remediation_counts)는 지표 스냅샷의 vulns.

    PC·서버 목록과 그 합계는 지표 스냅샷(hosts)을 따른다 — 같은 호스트명은 1대, 호스트 1대는 한 종류에만
    (PC + 서버 + 기타 = 대시보드 "전체 호스트"). 상태도 스냅샷의 값(소스가 오래되면 stale)."""
    from mori_soc.services.asset_classifier import classify_server_as_dict

    owners = owners or {}
    plans = plans or {}
    vuln_actions = vuln_actions or {}
    store = service.store
    m = metrics or build_metric_snapshot(store, asset_owners=owners, vuln_actions=vuln_actions, host_plans=plans)
    now = m.now
    hm, vm = m.hosts, m.vulns

    hostnames = {h.host_id: h.hostname for h in store.hosts}
    # 호스트마다 전체 목록을 다시 훑지 않게 한 번에 묶는다(호스트 100 × 결과 5만 = 요청당 500만 회였다).
    qr_counts = Counter(qr.host_id for qr in store.query_results)
    zbx_obs: dict[str, list[Any]] = {}
    for o in store.observations:
        if o.source == "zabbix":
            zbx_obs.setdefault(o.host_id, []).append(o)

    # Fleet hosts (PC assets) — PC는 자산 분류 불필요, 담당자만 표시
    fleet_hosts = []
    for host in hm.of_kind("pc"):
        qr_count = qr_counts[host.host_id]
        owner_info = owners.get(host.hostname, {})
        plan = plans.get(host.host_id, {})
        fleet_hosts.append({
            "host_id": host.host_id,
            "hostname": host.hostname,
            "asset_type": "PC",
            "platform": host.platform or "-",
            "primary_ip": host.primary_ip or "-",
            "status": hm.status_of[host.host_id],
            "sources": hm.sources_of.get(host.host_id, []),
            "risk_score": _risk_of(host_risk, host.hostname)[0],
            "risk_level": _risk_of(host_risk, host.hostname)[1],
            "last_seen_at": _isoformat(host.last_seen_at) if host.last_seen_at else None,
            "query_result_count": qr_count,
            "owner": owner_info.get("owner", ""),
            "team": owner_info.get("team", ""),
            "is_mine": is_my_asset(host.hostname, owner_info.get("owner"), profile),
            "exception_until": to_z(owner_info.get("exception_until", "")),
            "exception_reason": owner_info.get("exception_reason", ""),
            **_host_plan_fields(plan, m),
        })
    fleet_hosts.sort(key=lambda h: (h["status"] != "offline", h["hostname"]))

    # Zabbix hosts (Server assets) — 호스트명 기반 자동 분류 + 담당자
    zabbix_hosts = []
    for host in hm.of_kind("server"):
        obs = sorted(zbx_obs.get(host.host_id, []), key=lambda o: o.observed_at, reverse=True)
        classification = classify_server_as_dict(host.hostname)
        owner_info = owners.get(host.hostname, {})
        plan = plans.get(host.host_id, {})
        # Admin-set importance/category override auto-classification
        effective_category = owner_info.get("category") or classification["category"]
        effective_importance = owner_info.get("importance") or classification["importance"]
        zabbix_hosts.append({
            "host_id": host.host_id,
            "hostname": host.hostname,
            "asset_type": "Server",
            "category": effective_category,
            "importance": effective_importance,
            "isms_control": classification["isms_control"],
            "iso27001_control": classification.get("iso27001_control", ""),
            "platform": host.platform or "-",
            "primary_ip": host.primary_ip or "-",
            "status": hm.status_of[host.host_id],
            "sources": hm.sources_of.get(host.host_id, []),
            "risk_score": _risk_of(host_risk, host.hostname)[0],
            "risk_level": _risk_of(host_risk, host.hostname)[1],
            "last_seen_at": _isoformat(host.last_seen_at) if host.last_seen_at else None,
            "latest_metric": obs[0].metric_name if obs else None,
            "latest_value": obs[0].metric_value if obs else None,
            # 불가가 언제부터 · 왜인지(Zabbix 가 적은 값) — 화면이 "N일째 불가"로 적는다. 지금 오프라인일 때만.
            **_unavailable_fields(obs[0] if obs else None, hm.status_of[host.host_id]),
            "observation_count": len(obs),
            "owner": owner_info.get("owner", ""),
            "team": owner_info.get("team", ""),
            "is_mine": is_my_asset(host.hostname, owner_info.get("owner"), profile),
            "exception_until": to_z(owner_info.get("exception_until", "")),
            "exception_reason": owner_info.get("exception_reason", ""),
            **_host_plan_fields(plan, m),
        })
    zabbix_hosts.sort(key=lambda h: (
        {"상": 0, "중": 1, "하": 2}.get(h["importance"], 1),
        h["status"] != "offline",
        h["hostname"],
    ))

    # Trivy vulnerabilities grouped by host — 조치계획 포함
    vuln_by_host: dict[str, dict] = {}
    vuln_lists: dict[str, list[dict[str, Any]]] = {}
    sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    for vuln in vm.open:   # 열린 취약점만 — 재스캔에서 사라진(조치된) 건 제외
        if vuln.source != "trivy":
            continue
        hid = vuln.host_id
        if hid not in vuln_by_host:
            plan = plans.get(hid, {})
            hostname_val = hostnames.get(hid, hid)
            owner_info = owners.get(hostname_val, {})
            vuln_by_host[hid] = {
                "host_id": hid,
                "hostname": hostname_val,
                "critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0,
                "total": 0,
                "latest_cve": None,
                "latest_detected_at": None,
                # 호스트 위험점수 — PC·서버 표와 같은 서버 값(모든 소스의 최댓값). 권한 밖이면 None
                "risk_score": _risk_of(host_risk, hostname_val)[0],
                "risk_level": _risk_of(host_risk, hostname_val)[1],
                "owner": owner_info.get("owner", ""),
                "is_mine": is_my_asset(hostname_val, owner_info.get("owner"), profile),
                **_host_plan_fields(plan, m),
                "action_updated_by": plan.get("updated_by", ""),
                "exception_until": to_z(owner_info.get("exception_until", "")),
            }
            vuln_lists[hid] = []
        entry = vuln_by_host[hid]
        sev = vuln.severity
        entry[sev] = entry.get(sev, 0) + 1
        entry["total"] += 1
        if entry["latest_detected_at"] is None or vuln.detected_at > entry["latest_detected_at"]:
            entry["latest_detected_at"] = vuln.detected_at
            entry["latest_cve"] = vuln.cve
        action = vm.stored_of.get(vuln.vuln_id, {})   # 그 건에 저장된 조치 기록(행 id 가 바뀌어도 이어받는다)
        vuln_lists[hid].append({
            # 조치 상태는 서버 값(metrics.remediation_state) — CVE 에 값이 없으면 호스트 단위 계획·예외(host_level)
            "remediation_state": vm.state_of[vuln.vuln_id],
            "remediation_host_level": vuln.vuln_id in vm.host_level,
            "vuln_id": vuln.vuln_id,
            "cve": vuln.cve or "",
            "severity": sev,
            "package_name": vuln.package_name or "",
            "installed_version": vuln.installed_version or "",
            "fixed_version": vuln.fixed_version or "",
            # 한 건 = 호스트 · CVE · 패키지. 같은 패키지가 여러 경로·버전으로 깔려 있으면 설치 위치가 여럿이다
            "locations": vm.locations(vuln.vuln_id),
            "location_list": vm.locations_of.get(vuln.vuln_id, [])[:20],
            "detected_at": _isoformat(vuln.detected_at) if vuln.detected_at else "",
            "plan_text": action.get("plan_text", ""),
            "plan_target_date": to_z(action.get("plan_target_date", "")),
            "plan_updated_by": action.get("plan_updated_by", ""),
            "exception_until": to_z(action.get("exception_until", "")),
            "exception_reason": action.get("exception_reason", ""),
            "exception_updated_by": action.get("exception_updated_by", ""),
            "action_updated_at": to_z(action.get("updated_at", "")),
        })

    trivy_rows = sorted(vuln_by_host.values(), key=lambda r: (-r["critical"], -r["high"], -r["total"]))
    for row in trivy_rows:
        if row["latest_detected_at"]:
            row["latest_detected_at"] = _isoformat(row["latest_detected_at"])
        vlist = vuln_lists.get(row["host_id"], [])
        # severity 오름차순 (critical 먼저), 동일 severity 내에서는 detected_at 내림차순
        vlist.sort(key=lambda v: (sev_order.get(v["severity"], 9), v["detected_at"]))
        vlist.reverse()
        vlist.sort(key=lambda v: sev_order.get(v["severity"], 9))
        row["vulns"] = vlist
        # CVE별 상세 계획/예외 존재 여부 — UI에서 host-level 편집을 안내 모달로 전환
        plans_count = sum(1 for v in vlist if v.get("plan_text"))
        exceptions_count = sum(1 for v in vlist if v.get("exception_until"))
        row["vuln_plans_count"] = plans_count
        row["vuln_exceptions_count"] = exceptions_count
        row["has_vuln_plans"] = plans_count > 0
        row["has_vuln_exceptions"] = exceptions_count > 0
        # 조치 계획이나 예외가 적힌(호스트 단위 포함) 취약점 수 — "내 서버 조치율"의 분자
        row["actioned"] = sum(1 for v in vlist if v["remediation_state"] != "no_plan")

    trivy_open = vm.severity("trivy")
    mine_rows = [r for r in trivy_rows if r["is_mine"] and r["total"] > 0]
    mine_total, mine_done = sum(r["total"] for r in mine_rows), sum(r["actioned"] for r in mine_rows)

    return {
        "generated_at": _isoformat(now),
        # 수집된 호스트 전체(같은 호스트명 1대) — 대시보드 "전체 호스트"와 같은 값. by_kind: pc + server + other = total
        "hosts": {**hm.counts, "by_kind": hm.by_kind},
        "fleet": {"hosts": fleet_hosts, **hm.by_kind["pc"]},
        "zabbix": {"hosts": zabbix_hosts, **hm.by_kind["server"]},
        "trivy": {
            "rows": trivy_rows,
            "total_vulns": trivy_open["total"],
            "critical": trivy_open["critical"],
            "high": trivy_open["high"],
            "affected_hosts": len(trivy_rows),
            # Trivy Critical/High 를 조치 상태별로 — 조치 화면 KPI 가 이 값을 그대로 표시한다(J-23)
            "remediation_counts": dict(vm.remediation_counts),
        },
        # 열린 취약점 수(소스별 · all = 모든 소스) — 대시보드 "Critical 취약점"은 all, Trivy 탭은 trivy (I3)
        "vulns_open": {src: dict(c) for src, c in vm.by_source.items()},
        # "내 서버" — 프로필의 담당 서버이거나 담당자가 나인 자산. 조치율은 대상이 없으면 None(화면은 '–')
        "mine": {
            "assets": sum(1 for h in fleet_hosts if h["is_mine"]) + sum(1 for h in zabbix_hosts if h["is_mine"]),
            "vulns_total": mine_total, "vulns_actioned": mine_done, "actioned_pct": pct_int(mine_done, mine_total),
            "hosts": [{"hostname": r["hostname"], "host_id": r["host_id"], "total": r["total"], "done": r["actioned"],
                       "pct": pct_int(r["actioned"], r["total"]), "critical": r["critical"], "high": r["high"]}
                      for r in sorted(mine_rows, key=lambda r: (-r["critical"], -r["total"]))],
        },
    }


def _host_plan_fields(plan: Mapping[str, Any], m: MetricSnapshot) -> dict[str, Any]:
    """호스트 단위 조치 계획 칸 — 기한 지남(action_overdue)은 서버가 정한다(metrics.day_of 규칙)."""
    from mori_soc.services.metrics import day_of
    due = day_of(plan.get("target_date"))
    return {"action_plan": plan.get("text", ""), "action_target_date": to_z(plan.get("target_date", "")),
            "action_overdue": due is not None and due < m.today}


def _assets_csv(payload: dict[str, Any], source: str) -> str:
    import csv
    import io

    from mori_soc.services.csv_export import safe_writer
    out = io.StringIO()
    writer = safe_writer(out, quoting=csv.QUOTE_MINIMAL)  # 수식 인젝션(=,+,-,@) 무력화 — owner/team 은 사용자 입력
    if source == "fleet":
        writer.writerow(["호스트ID", "호스트명", "자산유형", "플랫폼", "IP주소", "상태",
                         "위험점수", "최종확인일시", "쿼리결과수", "담당자", "팀"])
        for h in payload["fleet"]["hosts"]:
            writer.writerow([
                h["host_id"], h["hostname"], h["asset_type"], h["platform"], h["primary_ip"],
                h["status"], h["risk_score"], h["last_seen_at"] or "", h["query_result_count"],
                h.get("owner", ""), h.get("team", ""),
            ])
    elif source == "zabbix":
        writer.writerow(["호스트ID", "호스트명", "분류", "중요도", "플랫폼",
                         "IP주소", "상태", "위험점수", "최종확인일시",
                         "관측수", "최근메트릭", "최근값", "담당자", "팀"])
        for h in payload["zabbix"]["hosts"]:
            writer.writerow([
                h["host_id"], h["hostname"], h.get("category", ""), h.get("importance", ""),
                h["platform"], h["primary_ip"],
                h["status"], h["risk_score"], h["last_seen_at"] or "",
                h["observation_count"], h["latest_metric"] or "", h["latest_value"] or "",
                h.get("owner", ""), h.get("team", ""),
            ])
    elif source == "trivy":
        writer.writerow(["호스트ID", "호스트명", "심각", "높음", "중간", "낮음", "정보", "합계",
                         "최근CVE", "탐지일", "조치계획", "목표완료일", "작성자"])
        for r in payload["trivy"]["rows"]:
            writer.writerow([
                r["host_id"], r["hostname"], r["critical"], r["high"], r["medium"],
                r["low"], r["info"], r["total"], r["latest_cve"] or "", r["latest_detected_at"] or "",
                r.get("action_plan", ""), r.get("action_target_date", ""), r.get("action_updated_by", ""),
            ])
    return out.getvalue()


def _default_dashboard_preferences() -> dict[str, Any]:
    return {
        "docs_url": docs_portal_default(),
        "user_dashboard": {
            "cards": dict(DEFAULT_USER_DASHBOARD_PREFERENCES["cards"]),
            "sections": dict(DEFAULT_USER_DASHBOARD_PREFERENCES["sections"]),
            "asset_columns": dict(DEFAULT_USER_DASHBOARD_PREFERENCES["asset_columns"]),
        },
    }


def _dashboard_preferences_response(preferences: Mapping[str, Any]) -> dict[str, Any]:
    docs_url = preferences.get("docs_url") if isinstance(preferences.get("docs_url"), str) else docs_portal_default()
    user_dashboard = preferences.get("user_dashboard") if isinstance(preferences.get("user_dashboard"), Mapping) else {}
    cards = user_dashboard.get("cards") if isinstance(user_dashboard.get("cards"), Mapping) else {}
    sections = user_dashboard.get("sections") if isinstance(user_dashboard.get("sections"), Mapping) else {}
    asset_columns = user_dashboard.get("asset_columns") if isinstance(user_dashboard.get("asset_columns"), Mapping) else {}
    guides = user_dashboard.get("guides") if isinstance(user_dashboard.get("guides"), Mapping) else {}
    return {
        "docs_url": docs_url,
        "user_dashboard": {
            "cards": {
                key: bool(cards.get(key, DEFAULT_USER_DASHBOARD_PREFERENCES["cards"][key]))
                for key in USER_DASHBOARD_CARD_LABELS
            },
            "sections": {
                key: bool(sections.get(key, DEFAULT_USER_DASHBOARD_PREFERENCES["sections"][key]))
                for key in USER_DASHBOARD_SECTION_LABELS
            },
            "asset_columns": {
                key: bool(asset_columns.get(key, DEFAULT_USER_DASHBOARD_PREFERENCES["asset_columns"][key]))
                for key in USER_DASHBOARD_ASSET_COLUMN_LABELS
            },
            "guides": {
                key: bool(guides.get(key, DEFAULT_USER_DASHBOARD_PREFERENCES["guides"][key]))
                for key in USER_DASHBOARD_GUIDE_LABELS
            },
        },
        "card_labels": dict(USER_DASHBOARD_CARD_LABELS),
        "section_labels": dict(USER_DASHBOARD_SECTION_LABELS),
        "asset_column_labels": dict(USER_DASHBOARD_ASSET_COLUMN_LABELS),
        "guide_labels": dict(USER_DASHBOARD_GUIDE_LABELS),
    }


def _merge_dashboard_preferences(current: Mapping[str, Any], payload: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValueError("dashboard preferences payload must be an object")

    merged = _dashboard_preferences_response(current)
    if "docs_url" in payload:
        docs_url = payload.get("docs_url")
        if not isinstance(docs_url, str) or not docs_url.strip():
            raise ValueError("docs_url must be a non-empty string")
        # 링크로 그려지는 값 — javascript:/data: 스킴이면 누르는 순간 스크립트가 실행된다.
        _d = docs_url.strip().lower()
        if not (_d.startswith(("https://", "http://")) or (_d.startswith("/") and not _d.startswith("//"))):
            raise ValueError("docs_url must be an http(s) URL or a site path")
        merged["docs_url"] = docs_url.strip()

    user_dashboard = payload.get("user_dashboard")
    if user_dashboard is not None:
        if not isinstance(user_dashboard, Mapping):
            raise ValueError("user_dashboard must be an object")
        for group_name, labels in (
            ("cards", USER_DASHBOARD_CARD_LABELS),
            ("sections", USER_DASHBOARD_SECTION_LABELS),
            ("asset_columns", USER_DASHBOARD_ASSET_COLUMN_LABELS),
            ("guides", USER_DASHBOARD_GUIDE_LABELS),
        ):
            group_payload = user_dashboard.get(group_name)
            if group_payload is None:
                continue
            if not isinstance(group_payload, Mapping):
                raise ValueError(f"user_dashboard.{group_name} must be an object")
            for key, value in group_payload.items():
                if key not in labels:
                    raise ValueError(f"unknown user dashboard {group_name} key: {key}")
                if not isinstance(value, bool):
                    raise ValueError(f"user_dashboard.{group_name}.{key} must be a boolean")
                merged["user_dashboard"][group_name][key] = value

    return {
        "docs_url": merged["docs_url"],
        "user_dashboard": {
            "cards": dict(merged["user_dashboard"]["cards"]),
            "sections": dict(merged["user_dashboard"]["sections"]),
            "asset_columns": dict(merged["user_dashboard"]["asset_columns"]),
            "guides": dict(merged["user_dashboard"]["guides"]),
        },
    }


def _query_csv_prefix(intent: str) -> str:
    """질의 결과 CSV 파일명 앞부분 — ``mori-query-<intent>``(시각은 공용 CSV 응답이 붙인다)."""
    safe_intent = "".join(char if char.isalnum() or char in {"-", "_"} else "-" for char in intent).strip("-")
    return f"mori-query-{safe_intent or 'query'}"


def _query_csv_filename(intent: str) -> str:
    from mori_soc.util import file_stamp
    return f"{_query_csv_prefix(intent)}-{file_stamp()}.csv"


def _source_coverage(store: InMemoryQueryStore) -> list[dict[str, Any]]:
    """소스별 수집 상태 행 — services.metrics.source_rows 의 옛 이름(호출부 호환)."""
    return source_rows(store)


def _status_detail_rows(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "host_id": row.host_id,
            "hostname": row.hostname,
            "status": row.status,
            "risk_score": row.risk_score,
            "risk_level": row.risk_level,
            "last_seen_at": _isoformat(row.last_seen_at),
            "last_alert_at": _isoformat(row.last_alert_at),
            "last_observation_at": _isoformat(row.last_observation_at),
            "sources": list(row.sources),
            "source_url": _host_source_url(row.host_id, row.hostname),
        }
        for row in rows
    ]


def _owner_label_for(hostname: str, owners: Mapping[str, dict[str, Any]]) -> str:
    """hostname → '담당자 / 팀' 문자열.  owners 가 없으면 '-'."""
    entry = owners.get(hostname, {})
    parts = [entry.get("owner", ""), entry.get("team", "")]
    return " / ".join(p for p in parts if p) or "-"


def _alert_detail_rows(alerts: list[Any], hostnames: Mapping[str, str],
                        owners: Mapping[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    _owners = owners or {}
    rows = []
    for alert in sorted(alerts, key=lambda item: item.observed_at, reverse=True):
        hn = hostnames.get(alert.host_id or "", alert.host_id or "-")
        rows.append({
            "alert_id": alert.alert_id,
            "host_id": alert.host_id,
            "hostname": hn,
            "owner": _owner_label_for(hn, _owners),
            "source": alert.source,
            "severity": alert.severity,
            "message": alert.message,
            "observed_at": _isoformat(alert.observed_at),
            "resolved_at": _isoformat(alert.resolved_at) if getattr(alert, "resolved_at", None) else None,
            "source_event_id": getattr(alert, "source_event_id", None),  # Zabbix eventid 등
            "rule_id": getattr(alert, "rule_id", None),                  # Zabbix triggerid 등
        })
    return rows


def _critical_vuln_detail_rows(metrics: MetricSnapshot, hostnames: Mapping[str, str],
                                owners: Mapping[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """열린 Critical 취약점 상세 — 카드 숫자(vulns.severity)와 같은 모집단(건 단위), 조치 기록도 건 단위로 이어받는다."""
    _owners = owners or {}
    vm = metrics.vulns
    critical_vulns = [vuln for vuln in vm.open if vuln.severity == "critical"]
    rows = []
    for vuln in sorted(critical_vulns, key=lambda item: item.detected_at, reverse=True):
        hn = hostnames.get(vuln.host_id, vuln.host_id)
        action = vm.stored_of.get(vuln.vuln_id, {}) or {}
        rows.append({
            "vuln_id": vuln.vuln_id,
            "host_id": vuln.host_id,
            "hostname": hn,
            "owner": _owner_label_for(hn, _owners),
            "source": vuln.source,
            "cve": vuln.cve,
            "package_name": vuln.package_name,
            "locations": vm.locations(vuln.vuln_id),
            "detected_at": _isoformat(vuln.detected_at),
            "plan_text": str(action.get("plan_text", "") or ""),
            "plan_target_date": str(action.get("plan_target_date", "") or ""),
            "plan_updated_by": str(action.get("plan_updated_by", "") or ""),
            "exception_until": str(action.get("exception_until", "") or ""),
            "exception_reason": str(action.get("exception_reason", "") or ""),
            "exception_updated_by": str(action.get("exception_updated_by", "") or ""),
        })
    return rows


GRAFANA_BASE_URL = os.getenv("MORI_GRAFANA_URL", "http://localhost:13000")
# Grafana 데이터소스 UID — Grafana 관리 화면 > Configuration > Data sources > 해당 소스 상세에서 확인
# 기본값 "loki" 는 datasource 이름으로도 동작하지만, UID 를 넣으면 더 안정적
_LOKI_DATASOURCE_UID = os.getenv("MORI_LOKI_DATASOURCE_UID", "loki")
_LOKI_DATASOURCE_TYPE = os.getenv("MORI_LOKI_DATASOURCE_TYPE", "loki")

# 호스트 소스 딥링크용 외부 UI URL
# server- prefix → Zabbix 웹 UI (예: http://localhost:8080)
_ZABBIX_UI_URL = os.getenv("MORI_ZABBIX_UI_URL", "").rstrip("/")
# pc- prefix → Fleet 웹 UI (예: https://fleet.example.com)
_FLEET_UI_URL = os.getenv("MORI_FLEET_UI_URL", "").rstrip("/")


def _grafana_explore_url(host_id: str | None, raw_ref: str | None = None) -> str | None:
    """Grafana 10+ Explore 딥링크 URL 생성 (panes 포맷).

    Grafana 10 부터 left= 파라미터가 제거되고 panes= 포맷으로 변경됐다.
    host_id 또는 raw_ref 기준으로 Loki LogQL 쿼리를 생성한다.
    """
    if host_id:
        loki_query = '{host_id="' + host_id + '"}'
    elif raw_ref:
        loki_query = '{raw_ref="' + raw_ref + '"}'
    else:
        return None

    ds_uid = _LOKI_DATASOURCE_UID
    ds_type = _LOKI_DATASOURCE_TYPE

    pane = {
        "datasource": ds_uid,
        "queries": [
            {
                "refId": "A",
                "expr": loki_query,
                "queryType": "range",
                "datasource": {"type": ds_type, "uid": ds_uid},
            }
        ],
        "range": {"from": "now-6h", "to": "now"},
    }
    panes_json = _url_quote(json.dumps({"pane": pane}, separators=(",", ":")), safe="")
    return f"{GRAFANA_BASE_URL}/explore?schemaVersion=1&panes={panes_json}&orgId=1"


def grafana_explore_expr_url(expr: str, *, from_: str = "now-7d", to: str = "now") -> str:
    """임의 LogQL expr 로 Grafana Explore 딥링크(panes 포맷) 생성.

    접속 발자취 '전체 로그는 Loki에서 보기' 링크 등에 사용 — MORI는 미리보기만,
    전체 조회는 보는 층(Grafana/Loki)에 위임.
    """
    ds_uid = _LOKI_DATASOURCE_UID
    ds_type = _LOKI_DATASOURCE_TYPE
    pane = {
        "datasource": ds_uid,
        "queries": [{"refId": "A", "expr": expr, "queryType": "range",
                     "datasource": {"type": ds_type, "uid": ds_uid}}],
        "range": {"from": from_, "to": to},
    }
    panes_json = _url_quote(json.dumps({"pane": pane}, separators=(",", ":")), safe="")
    return f"{GRAFANA_BASE_URL}/explore?schemaVersion=1&panes={panes_json}&orgId=1"


def _host_source_url(host_id: str, hostname: str) -> str | None:
    """호스트 ID prefix 에 따라 Zabbix / Fleet 호스트 페이지 URL 을 반환한다.

    환경변수 ``MORI_ZABBIX_UI_URL`` / ``MORI_FLEET_UI_URL`` 이 설정되지 않으면 None.
    """
    if host_id.startswith("server-") and _ZABBIX_UI_URL:
        # Zabbix 호스트 목록에서 이름으로 필터링
        return f"{_ZABBIX_UI_URL}/zabbix.php?action=host.list&filter_set=1&filter_host={_url_quote(hostname)}"
    if host_id.startswith("pc-") and _FLEET_UI_URL:
        # Fleet 호스트 목록에서 hostname 검색
        return f"{_FLEET_UI_URL}/hosts?query={_url_quote(hostname)}"
    return None


def _recent_activity(store: InMemoryQueryStore, limit: int = 10) -> list[dict[str, Any]]:
    # 최신 limit 건을 먼저 고르고 그것만 dict·Grafana 링크로 만든다(전 기록 링크 생성 후 10건만 쓰던 낭비 제거).
    # nlargest 는 sorted(reverse=True)[:n] 와 같아 동률 순서(알림→질의→관측)도 그대로다.
    rows = [("alert", a) for a in store.alerts] + [("query_result", r) for r in store.query_results] \
        + [("observation", o) for o in store.observations]
    activity: list[dict[str, Any]] = []
    for kind, rec in heapq.nlargest(limit, rows, key=lambda kr: kr[1].observed_at):
        if kind == "alert":
            record_id, summary, severity = rec.alert_id, rec.message, rec.severity
        elif kind == "query_result":
            record_id, summary, severity = rec.query_result_id, rec.query_name or "fleet_query", None
        else:
            value, suffix = rec.metric_value or "-", rec.unit or ""
            record_id = rec.observation_id
            summary = f"{rec.observation_type}:{rec.metric_name}={value}{suffix}"
            severity = rec.severity
        activity.append({
            "entity_type": kind,
            "record_id": record_id,
            "host_id": rec.host_id,
            "source": rec.source,
            "summary": summary,
            "severity": severity,
            "observed_at": _isoformat(rec.observed_at),
            "grafana_url": _grafana_explore_url(rec.host_id, getattr(rec, "raw_ref", None)),
        })
    return activity


def _recommended_queries() -> list[dict[str, Any]]:
    return [
        {
            "label": "오프라인 호스트",
            "text": "오프라인 호스트 보여줘",
            "payload": {"intent": "offline_hosts", "scope": {"time_range": "24h"}, "filters": {}},
        },
        {
            "label": "Wazuh high alert",
            "text": "최근 24시간 wazuh high alert 요약",
            "payload": {
                "intent": "alert_summary",
                "scope": {"time_range": "24h", "source": "wazuh", "severity": "high"},
                "filters": {},
            },
        },
        {
            "label": "취약점 상위 호스트",
            "text": "취약점 많은 호스트 top 5",
            "payload": {"intent": "top_vulnerable_hosts", "scope": {"time_range": "7d"}, "filters": {"limit": 5}},
        },
        {
            "label": "리스크 호스트",
            "text": "위험한 호스트 보여줘",
            "payload": {"intent": "risky_hosts", "scope": {"time_range": "24h"}, "filters": {}},
        },
    ]


def _latest_status_sort_key(row: Any) -> tuple[int, int, float]:
    status_rank = {"offline": 0, "unknown": 1, "stale": 1, "online": 2}
    return (status_rank.get(row.status, 3), -(row.risk_score or 0), -_timestamp(row.last_seen_at))


def _timestamp(value: datetime | None) -> float:
    if value is None:
        return 0.0
    return value.timestamp()





def _optional_string(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("query scope values must be strings")
    value = value.strip()
    return value or None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """웹훅은 리다이렉트를 따라가지 않는다 — 등록 검사(https)를 3xx 로 우회해 내부 http 주소를 치게 하는 것 차단."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


_WEBHOOK_OPENER = urllib.request.build_opener(_NoRedirect)


def webhook_url_problem(url: str) -> str:
    """웹훅 주소가 쓸 수 없으면 이유, 괜찮으면 ''.

    https 만, 그리고 호스트가 가리키는 주소가 모두 공인(global)이어야 한다 — admin 계정이 털렸을 때
    사설망 · loopback · 클라우드 메타데이터(169.254.169.254) 를 두드리는 데 쓰이지 않게.
    사내 Mattermost 처럼 내부 웹훅이 의도라면 그 호스트를 MORI_WEBHOOK_ALLOWED_HOSTS 에 적는다.
    shortcut: 확인한 IP 와 실제 연결 IP 가 다를 수 있다(DNS rebinding 창) — 연결을 확인한 IP 로 고정하려면 소켓 단계 검사가 필요.
    """
    import ipaddress
    import socket
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port or 443
    except ValueError:
        return "url must be a valid https webhook URL"
    if parts.scheme.lower() != "https" or not host:
        return "url must be a valid https webhook URL"
    allowed = {h.strip().lower() for h in os.getenv("MORI_WEBHOOK_ALLOWED_HOSTS", "").split(",") if h.strip()}
    if host.lower() in allowed:
        return ""
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return f"cannot resolve webhook host {host}"
    for info in infos:
        ip = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        mapped = getattr(ip, "ipv4_mapped", None)
        if not (mapped or ip).is_global:
            return (f"webhook host {host} resolves to a non-public address ({ip}) — "
                    "list it in MORI_WEBHOOK_ALLOWED_HOSTS if this internal webhook is intended")
    return ""


def _send_slack_message(webhook_url: str, text: str) -> tuple[bool, str]:
    """Slack Incoming Webhook으로 메시지를 전송한다. (ok, error_message) 반환."""
    problem = webhook_url_problem(webhook_url)   # 보낼 때마다 다시 — 등록 뒤 DNS 가 내부로 바뀌어도 막는다
    if problem:
        return False, problem
    try:
        data = json.dumps({"text": text}).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with _WEBHOOK_OPENER.open(req, timeout=5) as resp:
            return resp.status == 200, ""
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}: {exc.reason}"
    except Exception as exc:
        return False, str(exc)


def _notify_all_webhooks(webhooks: list[dict], message: str) -> None:
    """설정된 모든 Slack webhook으로 메시지를 전송한다. 실패는 무시."""
    for wh in webhooks:
        try:
            _send_slack_message(wh["url"], message)
        except Exception:
            pass
