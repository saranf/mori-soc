"""감사 증적용 리포트 생성 모듈.

리포트의 건수는 화면과 같은 지표 스냅샷(services.metrics.MetricSnapshot)에서 읽는다 — 호스트 수·상태,
보고 중/정상 소스, 열린 취약점, 위험 점수, 통과율이 대시보드와 같은 값이다(docs/METRICS_MAP.md §6).

5가지 리포트 타입을 JSON / CSV 형식으로 생성한다.
- asset_inspection      : 자산 점검 리포트
- account_privilege      : 계정/권한 점검 리포트
- log_collection_status  : 로그 수집 상태 리포트
- vulnerability_assessment : 취약점 점검 리포트
- monthly_operations     : 월간 운영 리포트
"""

from __future__ import annotations

import io
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from mori_soc.services.csv_export import safe_writer
from mori_soc.services.labels import status_label
from mori_soc.services.metrics import (
    MetricSnapshot,
    asset_name_keys,
    build_metric_snapshot,
    host_links,
    iso_z,
    to_z,
)
from mori_soc.services.pdf import get_pdf_font as _get_pdf_font
from mori_soc.services.pdf import pdf_table  # re-export (하위호환)
from mori_soc.services.query_service import QueryService
from mori_soc.util import display_tz_label, fmt_local, to_local

REPORT_TYPES = [
    "asset_inspection",
    "account_privilege",
    "log_collection_status",
    "vulnerability_assessment",
    "risk_register",
    "monthly_operations",
]

def _isoformat(dt: datetime | None) -> str | None:
    return iso_z(dt)   # UTC ``…Z`` — 화면 응답과 같은 형식(I12)


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


# 계정/권한 리포트의 두 구획 이름(한국어, English) — 파일은 요청 언어 하나로 나간다(report_tables 의 lang).
SECTION_DIRECTORY = ("디렉터리 계정(LDAP/AD)", "Directory accounts (LDAP/AD)")
SECTION_LOCAL = ("서버·PC 로컬 계정", "Server & PC local accounts")
_SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


# ---------------------------------------------------------------------------
# 1. 자산 점검 리포트
# ---------------------------------------------------------------------------

def build_asset_inspection_report(service: QueryService, metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """자산 현황, 상태 분포, source 매핑을 종합한 자산 점검 리포트.

    호스트 1대 = 같은 호스트명 1대(대시보드 "전체 호스트"와 같은 수), 상태는 소스가 오래되면 stale(I14).
    unknown 은 stale 을 포함한다(online + offline + unknown = total_hosts) — 화면과 같은 정의.
    """
    store = service.store
    m = metrics or build_metric_snapshot(store)
    hm, rec = m.hosts, m.reconciliation
    sources_per_host: dict[str, set[str]] = defaultdict(set)
    for src, ids in rec.by_source.items():
        for hid in ids:
            sources_per_host[hid].add(src)

    # 같은 호스트명의 다른 행(옛 host_id · 다른 소스)이 가진 플랫폼 · IP 로 빈 칸을 채운다 — 대표 행만 보면 비어 있기 쉽다
    by_name: dict[str, list[Any]] = defaultdict(list)
    for h in store.hosts:
        by_name[str(h.hostname).lower()].append(h)

    def _first(name: str, attr: str) -> Any:
        return next((getattr(x, attr) for x in by_name.get(name, ()) if getattr(x, attr, None)), None)

    # 상태 근거 — 그 호스트의 가장 최근 가용성 관측(Zabbix 에이전트 · 웹 시나리오 · Fleet 체크인)
    basis: dict[str, Any] = {}
    for o in store.observations:
        if o.source in ("zabbix", "fleet") and (o.metric_name or "").endswith("_status"):
            key = rec.canonical_of.get(o.host_id, o.host_id)
            if key not in basis or o.observed_at > basis[key].observed_at:
                basis[key] = o
    pending: Counter[str] = Counter()     # 호스트명(소문자) → 미조치 Trivy 치명·높음(유효한 예외 제외)
    for row in m.pdca.pending:
        if row["source"] == "trivy":
            pending[str(row["entity_id"]).lower()] += 1
    untriaged: Counter[str] = Counter()   # 호스트명(소문자) → 미확인 경보(높음 이상)
    names = {h.host_id: h.hostname for h in store.hosts}
    for a in m.alerts.untriaged_high_7d:
        if a.host_id:
            untriaged[str(names.get(a.host_id, a.host_id)).lower()] += 1
    no_owner = {n.lower() for n in hm.without_owner}

    hosts_data = []
    for h in hm.canonical:
        name = str(h.hostname).lower()
        kind, status = hm.kind_of[h.host_id], hm.status_of[h.host_id]
        vulns = m.vulns.by_host.get(name, {})
        obs = basis.get(h.host_id)
        access = "na" if kind != "server" else ("covered" if h.host_id in rec.access_covered else "uncovered")
        srcs = sorted(sources_per_host.get(h.host_id, set()))
        # 점검 결과 — 아래 가운데 하나라도 있으면 "확인 필요". 이유는 값으로 남겨 무엇을 봐야 하는지 적는다
        reasons = [code for code, hit in (
            ("offline", status == "offline"), ("status_unknown", status == "unknown"), ("stale", status == "stale"),
            ("no_source", not srcs), ("pending_remediation", pending[name] > 0),
            ("untriaged_alerts", untriaged[name] > 0), ("no_owner", name in no_owner),
            ("no_access_log", access == "uncovered"),
        ) if hit]
        hosts_data.append({
            "host_id": h.host_id,
            "hostname": h.hostname,
            "kind": kind,
            "platform": h.platform or _first(name, "platform"),
            "primary_ip": h.primary_ip or _first(name, "primary_ip"),
            "status": status,
            "status_basis": ({"metric": obs.metric_name, "value": obs.metric_value,
                              # 불가가 언제부터 · 왜(Zabbix 가 적은 값) — 지금 오프라인일 때만
                              "since": (obs.raw_payload or {}).get("unavailable_since") if status == "offline" else None,
                              "error": str((obs.raw_payload or {}).get("unavailable_error") or "") if status == "offline" else ""}
                             if obs is not None else None),
            # 위험점수는 싣지 않는다 — 위험 평가는 admin·security 전용(위험성 평가 대장)이고, 예전 값은 갱신된 적 없는 0 이었다(N3)
            "last_seen_at": _isoformat(h.last_seen_at),
            "mapped_sources": srcs,
            "source_count": len(srcs),
            "owner": str((m.asset_owners.get(h.hostname) or {}).get("owner") or ""),
            "open_critical": vulns.get("critical", 0), "open_high": vulns.get("high", 0),
            "open_vulns": vulns.get("total", 0),
            "pending_remediation": pending[name], "untriaged_alerts": untriaged[name],
            "access_log": access,
            "verdict": "attention" if reasons else "ok",
            "reasons": reasons,
        })

    return {
        "report_type": "asset_inspection",
        "generated_at": _isoformat(m.now),
        "title": "자산 점검 리포트",
        "summary": {
            "total_hosts": hm.counts["total"],
            "online": hm.counts["online"],
            "offline": hm.counts["offline"],
            "unknown": hm.counts["unknown"],   # 알 수 없음 ⊇ 오래된 데이터(stale)
            "stale": hm.counts["stale"],       # 오래된 데이터 — online 에 넣지 않는다
            "source_coverage": {src: len(ids) for src, ids in sorted(rec.by_source.items())},
            # 어떤 소스에도 매핑 안 된 호스트. 작업 큐 "미매핑 자산"(unmapped_assets) = 이 값 + 자산과 이름이 안 맞는 계정 수집 호스트
            "unmapped_hosts": len(rec.no_source),
            "account_hosts_unlinked": len(rec.account_unmapped),
            "unmapped_assets": rec.unmapped_assets,
            # 점검 결과 — 호스트 행의 verdict 를 센 것(확인 필요 + 양호 = total_hosts)
            "needs_attention": sum(1 for x in hosts_data if x["verdict"] == "attention"),
            "ok": sum(1 for x in hosts_data if x["verdict"] == "ok"),
        },
        # 확인이 필요한 호스트가 위로
        "hosts": sorted(hosts_data, key=lambda x: (x["verdict"] != "attention", x["hostname"])),
    }


# ---------------------------------------------------------------------------
# 2. 계정/권한 점검 리포트
# ---------------------------------------------------------------------------

def build_account_privilege_report(service: QueryService, metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """계정/권한 점검 리포트 — ① 디렉터리 계정(LDAP/AD) ② 서버·PC 로컬 계정 두 구획.

    ② 는 계정 탭(/accounts/overview)과 같은 데이터·같은 이상 판정이다(지표 스냅샷 accounts — account_governance).
    ① 의 특권 여부는 지표 스냅샷 directory — 잘 알려진 특권 그룹 ∨ MORI 역할 admin ∨ ``-admins`` 로 끝나는 그룹.
    예전엔 ① 만 실려 로컬 계정이 빠졌고, 특권 여부는 수집기 값만 봤다(N5).
    """
    store = service.store
    m = metrics or build_metric_snapshot(store)

    # Privilege summary per account
    priv_by_account: dict[str, list[dict]] = defaultdict(list)
    for pb in store.privilege_bindings:
        priv_by_account[pb.account_id].append({
            "binding_id": pb.binding_id,
            "privilege_type": pb.privilege_type,
            "target": pb.target,
            "granted_at": _isoformat(pb.granted_at),
            "expires_at": _isoformat(pb.expires_at),
            "granted_by": pb.granted_by,
        })

    directory = {d["account_id"]: d for d in m.directory}
    accounts_data = []
    for acc in store.directory_accounts:
        d = directory[acc.account_id]
        accounts_data.append({
            "account_id": acc.account_id,
            "username": acc.username,
            "display_name": acc.display_name,
            "email": acc.email,
            "department": acc.department,
            "status": acc.status,
            "is_privileged": d["is_privileged"],
            "mori_role": d["mori_role"],
            "last_login_at": _isoformat(acc.last_login_at),
            "password_last_set": _isoformat(acc.password_last_set),
            "privilege_count": len(priv_by_account.get(acc.account_id, [])),
            "privileges": priv_by_account.get(acc.account_id, []),
            "groups": d["groups"],
        })

    status_dist = Counter(a.status for a in store.directory_accounts)
    privileged_count = sum(1 for d in m.directory if d["is_privileged"])

    # Account observations (login failures etc.)
    obs_by_type: dict[str, int] = Counter()
    for obs in store.account_observations:
        obs_by_type[obs.observation_type] += 1

    gov = m.accounts
    links, known = host_links(m.settings), asset_name_keys(store, m.settings)
    local_rows = [{**a, "last_login": to_z(a.get("last_login")), "pwd_last_change": to_z(a.get("pwd_last_change")),
                   # 관리자가 이 수집 호스트를 자산에 연결했으면 그 자산 이름(계정 탭과 같은 값)
                   "linked_asset": links.get(str(a.get("host_key", "")).strip().lower(), "")
                   if str(a.get("host_key", "")).strip().lower() in known else ""}
                  for a in gov["accounts"]]

    return {
        "report_type": "account_privilege",
        "generated_at": _isoformat(m.now),
        "title": "계정/권한 점검 리포트",
        "summary": {
            # ① 디렉터리(LDAP/AD) 계정
            "directory_accounts": len(store.directory_accounts),
            "active": status_dist.get("active", 0),
            "disabled": status_dist.get("disabled", 0),
            "locked": status_dist.get("locked", 0),
            "expired": status_dist.get("expired", 0),
            "directory_privileged_accounts": privileged_count,
            "total_privilege_bindings": len(store.privilege_bindings),
            "total_group_memberships": len(store.group_memberships),
            "observation_counts": dict(obs_by_type),
            # ② 서버·PC 로컬 계정 — 계정 탭 요약과 같은 값(불변식 I15)
            "local_accounts": gov["summary"]["accounts"],
            "local_privileged": gov["summary"]["privileged"],
            "local_hosts": gov["summary"]["hosts"],
            "local_flagged": gov["summary"]["flagged"],
            "local_findings": dict(gov["counts"]),   # leaver · orphan_priv · unapproved_sudo · dormant
            "local_dormant_undetermined": gov["summary"]["dormant_undetermined"],
        },
        "accounts": sorted(accounts_data, key=lambda x: (-x["privilege_count"], x["username"])),
        "local_accounts": local_rows,
    }


# ---------------------------------------------------------------------------
# 3. 로그 수집 상태 리포트
# ---------------------------------------------------------------------------

def build_log_collection_report(service: QueryService, metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """Source sync 현황, 수집 레코드 수, 에러율을 종합한 로그 수집 상태 리포트.

    행은 진단 창 수집기 표와 같은 목록(지표 스냅샷 sources.rows — 지원 소스 ∪ 호스트를 보고한 소스 ∪ 동기화 이력이
    있는 소스)이다. 한 번도 돌지 않은 소스도 "미설정" 행으로 나온다 — 예전엔 행이 없어 "접속기록 미수집"이 안 보였다(N6).
    호스트 수는 그 소스가 보고한 서로 다른 호스트 수(같은 호스트명 1대, alias 행 수가 아님).
    "정상 소스"(healthy_sources)·오래됨은 콘솔 "정상 수집기"와 같은 정의(보고 중 ∧ 성공/수집 중 ∧ SLA 안, D-03 ⑤).
    """
    store = service.store
    m = metrics or build_metric_snapshot(store)
    now = m.now

    syncs_data = []
    for row in m.sources.rows:
        configured = row["status"] != "inactive"
        syncs_data.append({
            "source": row["source"],
            "status": row["status"],                  # inactive = 미설정(동기화 이력도 호스트도 없음)
            "configured": configured,
            "is_stale": bool(row["is_stale"]),
            # 마지막 성공 뒤 지난 초와 '오래됨' 기준(초) — 수집기 표와 같은 값. 기준이 없는 소스는 None
            "lag_seconds": row["lag_seconds"],
            "stale_threshold_seconds": row["stale_threshold_seconds"],
            "last_sync_at": row["last_sync_at"],
            "last_success_at": row["last_success_at"],
            "last_error_at": row["last_error_at"],
            "message": row["message"],
            "records_collected": row["records_collected"],
            "envelopes_normalized": row["envelopes_normalized"],
            "entities_saved": row["entities_saved"],
            "host_count": row["host_count"],          # 서로 다른 호스트 수 — 수집기 표와 같은 수
        })

    # Collection error observations
    error_keywords = {"error", "fail", "timeout", "unreachable"}
    error_obs = [
        o for o in store.observations
        if any(kw in (o.observation_type or "").lower() or kw in (o.metric_name or "").lower() for kw in error_keywords)
    ]

    return {
        "report_type": "log_collection_status",
        "generated_at": _isoformat(now),
        "title": "로그 수집 상태 리포트",
        "summary": {
            "total_sources": len(syncs_data),           # 아래 sources 행 수(미설정 포함)
            "not_configured_sources": sum(1 for r in syncs_data if not r["configured"]),
            "reporting_sources": len(m.sources.reporting),
            "healthy_sources": len(m.sources.healthy),
            "error_sources": sum(1 for s in store.source_syncs if s.status == "error"),
            "total_records_collected": sum(s.records_collected for s in store.source_syncs),
            "total_entities_saved": sum(s.entities_saved for s in store.source_syncs),
            "collection_error_count": len(error_obs),
        },
        "sources": sorted(syncs_data, key=lambda x: x["source"]),
        "recent_errors": [
            {
                "host_id": o.host_id,
                "source": o.source,
                "type": o.observation_type,
                "metric": o.metric_name,
                "observed_at": _isoformat(o.observed_at),
            }
            for o in sorted(error_obs, key=lambda x: x.observed_at, reverse=True)[:20]
        ],
    }


# ---------------------------------------------------------------------------
# 4. 취약점 점검 리포트
# ---------------------------------------------------------------------------

def build_vulnerability_report(service: QueryService, metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """호스트별/심각도별 취약점 현황을 종합한 취약점 점검 리포트.

    합계 · 심각도 분포 · 호스트별 표 · 영향 호스트 수는 **열린** 취약점(모든 소스) — 대시보드 "Critical 취약점" ·
    위험 요약(/vulnerabilities/risk-summary)과 같은 모집단(불변식 I3). 닫힌 건은 합계에 넣지 않고
    "해결(기간 내)"(최근 30일, 재스캔 중복 행 제외 — 지표 스냅샷 vuln_period)로 따로 싣는다(N4). 같은 호스트명은 한 행.
    """
    store = service.store
    m = metrics or build_metric_snapshot(store)
    hostnames = {h.host_id: h.hostname for h in store.hosts}
    period = m.vuln_period

    by_host: dict[str, dict[str, Any]] = {}

    def _bucket(v: Any) -> dict[str, Any]:
        name = hostnames.get(v.host_id, v.host_id)
        return by_host.setdefault(str(name).lower(), {
            "host_id": v.host_id,
            "hostname": name,
            "critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0, "total": 0,
            "resolved_in_period": 0,
            "cves": [],
            "_cve_sev": {},
        })

    for v in m.vulns.open:
        bucket = _bucket(v)
        bucket[v.severity] = bucket.get(v.severity, 0) + 1
        bucket["total"] += 1
        if v.cve:   # CVE 마다 그 호스트에서 가장 높은 심각도를 기억한다(목록을 심각도순으로 내기 위해)
            rank = _SEV_ORDER.get(v.severity, 9)
            bucket["_cve_sev"][v.cve] = min(rank, bucket["_cve_sev"].get(v.cve, 9))
    for v in period["resolved"]:   # 열린 건이 없는 호스트도 행으로 남긴다(합계 0 · 해결 n) — 열의 합 = 요약 값
        _bucket(v)["resolved_in_period"] += 1

    unresolved = len(m.vulns.open)
    open_all = m.vulns.severity("all")

    vuln_rows = sorted(by_host.values(), key=lambda x: (-x["critical"], -x["high"], -x["total"]))
    for row in vuln_rows:
        ranked = sorted(row.pop("_cve_sev").items(), key=lambda kv: (kv[1], kv[0]))
        row["cve_count"] = len(ranked)                 # 서로 다른 CVE 수(열린 것만)
        row["cves"] = [cve for cve, _ in ranked[:10]]  # 심각도순 앞 10개 — 나머지는 cve_count 로 "외 N건"

    return {
        "report_type": "vulnerability_assessment",
        "generated_at": _isoformat(m.now),
        "title": "취약점 점검 리포트",
        "period": {"from": _isoformat(period["since"]), "to": _isoformat(m.now), "days": period["days"]},
        "summary": {
            "total_vulnerabilities": unresolved,   # 열린 취약점 — 화면과 같은 수(닫힌 건은 아래 resolved_in_period)
            "unresolved": unresolved,
            "scope": "open",   # 합계 · 분포 · 호스트 수 · by_host 의 심각도 열은 열린 취약점 기준
            "severity_distribution": {k: n for k, n in open_all.items() if k != "total" and n},
            "by_source": {src: c["total"] for src, c in sorted(m.vulns.by_source.items()) if src != "all"},
            "affected_hosts": sum(1 for r in vuln_rows if r["total"]),
            "resolved_in_period": len(period["resolved"]),          # 최근 30일에 닫힌 건(재스캔 중복 제외)
            "new_in_period": len(period["new"]),                    # 최근 30일에 처음 탐지된 건(재스캔 중복 제외)
            "duplicates_excluded": period["duplicates_excluded"],   # 재스캔 중복으로 표시돼 해결·신규에서 뺀 행
        },
        "by_host": vuln_rows,
    }


# ---------------------------------------------------------------------------
# 5. 위험성 평가 대장 (Risk Register) — R-5
# ---------------------------------------------------------------------------

def build_risk_register_report(
    service: QueryService,
    risk_register: Mapping[str, Mapping[str, Any]] | None = None,
    asset_owners: Mapping[str, Mapping[str, Any]] | None = None,
    metrics: MetricSnapshot | None = None,
) -> dict[str, Any]:
    """CVE별 위험성 평가 대장 — 저장된 평가는 그 값, 미평가는 자동 제안값으로 집계.

    ISMS-P 위험관리 / ISO 27001 6.1.2 위험평가 증적. 영향도(자산 중요도) ×
    발생가능성(심각도) → 위험등급 + 위험처리 결정.

    점수는 화면(위험 매트릭스 · risk-summary?source=trivy)과 같은 행(지표 스냅샷 risk.items)에서 읽는다 —
    예외가 만료된 취약점의 발생가능성 보정까지 같다(예전엔 대장만 보정을 빼먹었다, D-02). 범위는 Trivy 열린 취약점.
    """
    from mori_soc.services.risk_assessment import effective_importance

    _register = risk_register or {}
    _owners = asset_owners or {}
    m = metrics or build_metric_snapshot(service.store, risk_register=_register, asset_owners=_owners)

    rows: list[dict[str, Any]] = []
    level_counts: Counter = Counter()
    assessed = 0
    for it in m.risk.items:   # 점수 내림차순 · CVE 순
        if it["source"] != "trivy":
            continue
        stored = (m.risk_stored.get(it["vuln_id"]) or {}) if it["assessed"] else {}
        assessed += bool(it["assessed"])
        level_counts[it["level"]] += 1
        rows.append({
            "cve": it["cve"], "hostname": it["hostname"],
            "package_name": it["package_name"], "installed_version": it["installed_version"],
            "fixed_version": it["fixed_version"], "locations": it["locations"],
            "importance": effective_importance(it["hostname"], m.asset_owners)[0], "severity": it["severity"],
            "impact": it["impact"], "likelihood": it["likelihood"], "score": it["score"], "level": it["level"],
            "treatment": it["treatment"], "accept_approver": stored.get("accept_approver", ""),
            "residual_level": stored.get("residual_level", ""), "review_due": stored.get("review_due", ""),
            "assessed_by": stored.get("assessed_by", ""), "assessed_at": stored.get("assessed_at", "") or "",
            "status": "assessed" if it["assessed"] else "suggested",   # 표시 문구는 labels(risk_assess)
        })

    return {
        "report_type": "risk_register",
        "generated_at": _isoformat(m.now),
        "title": "위험성 평가 대장",
        "scope": "trivy",   # Trivy 열린 취약점 — 화면 위험 매트릭스와 같은 모집단
        "summary": {
            "total": len(rows),
            "assessed": assessed,
            "unassessed": len(rows) - assessed,
            "level_distribution": dict(level_counts),
        },
        "rows": rows,
    }


# ---------------------------------------------------------------------------
# 6. 월간 운영 리포트
# ---------------------------------------------------------------------------

def build_monthly_operations_report(service: QueryService, metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """자산/경보/취약점/수집/통제를 월간 기준으로 종합한 운영 리포트.

    자산 수·상태, 정상 소스, 통과율은 지표 스냅샷 — 대시보드와 같은 값(같은 호스트명 1대, 소스가 오래되면 stale)."""
    store = service.store
    m = metrics or build_metric_snapshot(store)
    now = m.now
    since_30d = now - timedelta(days=30)

    alerts_30d = [a for a in store.alerts if a.observed_at >= since_30d]
    period = m.vuln_period   # 신규 = 최초 탐지 기준, 해결 = 기간 내 닫힘 — 재스캔 중복 행 제외(N4)

    alert_sev = Counter(a.severity for a in alerts_30d)
    alert_src = Counter(a.source for a in alerts_30d)

    # Compliance summary
    checks = store.control_checks
    status_counts = Counter(c.status for c in checks)
    pass_rate = m.pdca.pass_rate   # 통과 ÷ (전체 − 미점검 − 해당 없음) — 심사 준비 "점검한 항목만 보면"과 같은 값

    # Account summary — 로컬 계정은 계정 탭과 같은 대사(accounts), 디렉터리 특권은 directory(N5)
    gov = m.accounts

    return {
        "report_type": "monthly_operations",
        "generated_at": _isoformat(now),
        "title": "월간 운영 리포트",
        "period": {"from": _isoformat(since_30d), "to": _isoformat(now), "days": 30},
        "assets": {
            "total_hosts": m.hosts.counts["total"],
            "online": m.hosts.counts["online"],
            "offline": m.hosts.counts["offline"],
            "unknown": m.hosts.counts["unknown"],   # 알 수 없음 ⊇ 오래된 데이터 — online + offline + unknown = total_hosts
            "stale": m.hosts.counts["stale"],
        },
        "alerts": {
            "total_30d": len(alerts_30d),
            "by_severity": dict(alert_sev),
            "by_source": dict(alert_src),
        },
        "vulnerabilities": {
            "open": dict(m.vulns.severity("all")),   # 열린 취약점(모든 소스) — 화면 · 취약점 리포트와 같은 수(I3)
            "new_30d": len(period["new"]),
            "resolved_30d": len(period["resolved"]),
            "duplicates_excluded": period["duplicates_excluded"],
        },
        "collection": {
            "sources": len(store.source_syncs),
            "reporting": len(m.sources.reporting),
            "healthy": len(m.sources.healthy),   # 콘솔 "정상 수집기"와 같은 정의(오래된 소스 제외)
        },
        "compliance": {
            "total_checks": len(checks),
            "pass_rate": pass_rate,
            "status_counts": dict(status_counts),
        },
        "identity": {
            # 로컬 계정 수치는 계정 탭 요약과 같은 값(I15). 계정 열람 역할이 아니면 라우트가 local_* 를 뺀다
            "local_accounts": gov["summary"]["accounts"],
            "local_privileged": gov["summary"]["privileged"],
            **{f"local_{k}": n for k, n in gov["counts"].items()},
            "local_dormant_undetermined": gov["summary"]["dormant_undetermined"],
            "directory_accounts": len(store.directory_accounts),
            "directory_privileged_accounts": sum(1 for d in m.directory if d["is_privileged"]),
        },
    }


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_REPORT_BUILDERS: dict[str, Any] = {
    "asset_inspection": build_asset_inspection_report,
    "account_privilege": build_account_privilege_report,
    "log_collection_status": build_log_collection_report,
    "vulnerability_assessment": build_vulnerability_report,
    "monthly_operations": build_monthly_operations_report,
}


def generate_report(report_type: str, service: QueryService, metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """리포트 타입에 따라 적절한 빌더를 호출한다. metrics: 요청의 지표 스냅샷(없으면 store 로 만든다)."""
    builder = _REPORT_BUILDERS.get(report_type)
    if builder is None:
        raise ValueError(f"Unknown report type: {report_type}. Valid types: {', '.join(REPORT_TYPES)}")
    return builder(service, metrics=metrics)


# ---------------------------------------------------------------------------
# 표 모델 — CSV 와 PDF 가 같은 열 정의를 쓴다
# ---------------------------------------------------------------------------
# 내려받는 파일은 사람이 읽는다. 그래서 (1) 머리글은 요청 언어 하나로(한국어 또는 영어 — 한영 병기 · snake_case 없음)
# (2) 상태 · 판정 값은 화면과 같은 문구로(services/labels) (3) 시각은 표시 시간대로(util.fmt_local, 머리글에 시간대 이름)
# 적는다. 리포트 JSON(API 응답)은 바뀌지 않는다 — 저장 값 · UTC 그대로다.

@dataclass(frozen=True)
class Col:
    """열 하나 — field: 행 dict 의 키, ko/en: 머리글, kind: 값 표시 방식, pdf: PDF 표에도 넣는가(CSV 는 늘 전부).

    kind: text · num · time · list · bool · findings(계정 이상 판정 코드 → 문구) · cves(CVE 목록 + "외 N건") ·
          basis(상태 근거) · reasons(점검 판정 이유) · ``status:<kind>``(labels.status_label 의 kind)
    """

    field: str
    ko: str
    en: str
    kind: str = "text"
    pdf: bool = True


@dataclass
class ReportTable:
    title: str
    cols: list[Col]
    rows: list[dict[str, Any]]
    note: str = ""


def _t(lang: str, ko: str, en: str) -> str:
    return en if lang == "en" else ko


def col_header(col: Col, lang: str = "ko") -> str:
    """열 머리글 — 시각 열은 뒤에 표시 시간대 이름을 붙인다(예: ``최종 확인 (KST)``)."""
    label = col.en if lang == "en" else col.ko
    return f"{label} ({display_tz_label()})" if col.kind == "time" else label


def cell_text(row: Mapping[str, Any], col: Col, lang: str = "ko") -> Any:
    """행의 한 칸 → 표시 값(숫자는 숫자 그대로, 나머지는 사람이 읽는 문구)."""
    v = row.get(col.field)
    kind = col.kind
    if kind == "num":
        return "" if v is None else v
    if kind == "time":
        return fmt_local(v) if v else ""
    if kind == "list":
        return ", ".join(str(x) for x in (v or []))
    if kind == "bool":
        return "" if v is None else status_label("bool", bool(v), lang)   # 그 구획에 없는 칸(디렉터리 계정의 sudo)은 비운다
    if kind == "findings":
        return ", ".join(status_label("account", f, lang) for f in (v or []))
    if kind == "reasons":
        return ", ".join(status_label("inspection_reason", r, lang) for r in (v or []))
    if kind == "basis":
        if not v:
            return ""
        text = f"{status_label('basis_metric', v.get('metric'), lang)}: {status_label('basis_value', v.get('value'), lang)}"
        since = to_local(v.get("since")) if v.get("since") else None
        if since is not None:   # "N일째" — 며칠째 죽어 있는 것과 방금 끊긴 것을 가린다
            days = max(0, (datetime.now(tz=timezone.utc) - since).days)
            text += _t(lang, f" · {days}일째 ({since:%Y-%m-%d}부터)", f" · for {days} days (since {since:%Y-%m-%d})")
        if v.get("error"):
            text += f" · {v['error']}"
        return text
    if kind == "cves":
        shown = list(v or [])
        more = int(row.get("cve_count") or len(shown)) - len(shown)
        text = ", ".join(shown)
        return text + (_t(lang, f" 외 {more}건", f" (+{more} more)") if more > 0 else "")
    if kind.startswith("status:"):
        return "" if v in (None, "") and kind != "status:treatment" else status_label(kind[7:], v, lang)
    return "" if v is None else v


# ── 리포트별 열 ──────────────────────────────────────────────────────────────────────────────────
_ASSET_COLS = [
    Col("hostname", "호스트", "Host"),
    Col("kind", "구분", "Type", "status:host_kind"),
    Col("platform", "플랫폼", "Platform"),
    Col("primary_ip", "IP", "IP"),
    Col("status", "상태", "Status", "status:host"),
    Col("status_basis", "상태 근거", "Status basis", "basis"),
    Col("last_seen_at", "최종 확인", "Last seen", "time"),
    Col("mapped_sources", "수집 소스", "Sources", "list"),
    Col("owner", "담당자", "Owner"),
    # 괄호 앞을 띄어 쓴다 — PDF 머리글이 그 자리에서 줄바꿈돼 열이 좁아도 낱말이 끊기지 않는다
    Col("open_critical", "열린 취약점 (치명)", "Open vulns (critical)", "num"),
    Col("open_high", "열린 취약점 (높음)", "Open vulns (high)", "num"),
    Col("open_vulns", "열린 취약점 (전체)", "Open vulns (all)", "num", pdf=False),
    Col("pending_remediation", "미조치 (치명·높음)", "Unremediated (critical/high)", "num"),
    Col("untriaged_alerts", "미확인 경보 (높음 이상)", "Untriaged alerts (high+)", "num"),
    Col("access_log", "접속기록 수집", "Access log source", "status:access_log"),
    Col("verdict", "점검 결과", "Result", "status:verdict"),
    Col("reasons", "확인할 것", "To check", "reasons"),
    Col("host_id", "호스트 ID", "Host ID", pdf=False),
]

_ACCOUNT_DIR_COLS = [
    Col("username", "사용자명", "Username"), Col("display_name", "표시 이름", "Display name"),
    Col("email", "이메일", "Email", pdf=False), Col("department", "부서", "Department"),
    Col("status", "상태", "Status", "status:account_status"),
    Col("is_privileged", "특권", "Privileged", "bool"), Col("mori_role", "MORI 역할", "MORI role"),
    Col("last_login_at", "최종 로그인", "Last sign-in", "time"),
    Col("password_last_set", "비밀번호 설정", "Password set", "time"),
    Col("privilege_count", "권한 수", "Privileges", "num"), Col("groups", "그룹", "Groups", "list"),
    Col("account_id", "계정 ID", "Account ID", pdf=False),
]
_ACCOUNT_LOCAL_COLS = [
    Col("host_key", "수집 호스트", "Collected host"), Col("linked_asset", "연결된 자산", "Linked asset"),
    Col("username", "계정", "Account"), Col("status", "상태", "Status", "status:account_status"),
    Col("is_privileged", "특권", "Privileged", "bool"), Col("is_sudo", "sudo", "sudo", "bool"),
    Col("last_login_at", "최종 로그인", "Last sign-in", "time"),
    Col("password_last_set", "비밀번호 설정", "Password set", "time"),
    Col("groups", "그룹", "Groups", "list"), Col("findings", "이상 판정", "Findings", "findings"),
]
# CSV 는 두 구획을 한 표로 — 첫 열(구분)이 디렉터리 계정 / 로컬 계정을 가른다(미리보기 · 스프레드시트가 그대로 읽는다)
_ACCOUNT_CSV_COLS = [
    Col("section", "구분", "Section"), Col("host_key", "수집 호스트", "Collected host"),
    Col("linked_asset", "연결된 자산", "Linked asset"), Col("username", "계정", "Account"),
    Col("display_name", "표시 이름", "Display name"), Col("email", "이메일", "Email"),
    Col("department", "부서", "Department"), Col("status", "상태", "Status", "status:account_status"),
    Col("is_privileged", "특권", "Privileged", "bool"), Col("is_sudo", "sudo", "sudo", "bool"),
    Col("mori_role", "MORI 역할", "MORI role"), Col("last_login_at", "최종 로그인", "Last sign-in", "time"),
    Col("password_last_set", "비밀번호 설정", "Password set", "time"),
    Col("privilege_count", "권한 수", "Privileges", "num"), Col("groups", "그룹", "Groups", "list"),
    Col("findings", "이상 판정", "Findings", "findings"), Col("account_id", "계정 ID", "Account ID"),
]

_LOG_COLS = [
    Col("source", "소스", "Source"),
    Col("status_text", "상태", "Status"),
    Col("last_success_at", "마지막 성공", "Last success", "time"),
    Col("lag_text", "마지막 성공 후 경과", "Since last success"),
    Col("threshold_text", "오래됨 기준", "Stale after"),
    Col("last_sync_at", "마지막 시도", "Last attempt", "time"),
    Col("records_collected", "최근 주기 레코드", "Records (last cycle)", "num"),
    Col("entities_saved", "저장 엔티티", "Entities saved", "num"),
    Col("host_count", "호스트 수", "Hosts", "num"),
    Col("message", "메시지", "Message"),
]

_VULN_COLS = [
    Col("hostname", "호스트", "Host"),
    Col("critical", "치명", "Critical", "num"), Col("high", "높음", "High", "num"),
    Col("medium", "중간", "Medium", "num"), Col("low", "낮음", "Low", "num"), Col("info", "정보", "Info", "num"),
    Col("total", "열린 취약점 합계", "Open total", "num"),
    Col("resolved_in_period", "해결(기간 내)", "Resolved (in period)", "num"),
    Col("cve_count", "CVE 수", "CVEs", "num"),
    Col("cves", "주요 CVE(심각도순)", "Top CVEs (by severity)", "cves"),
    Col("host_id", "호스트 ID", "Host ID", pdf=False),
]

_RISK_COLS = [
    Col("cve", "CVE", "CVE"), Col("hostname", "자산(호스트)", "Asset (host)"),
    Col("package_name", "패키지", "Package"),
    Col("installed_version", "설치 버전", "Installed", pdf=False),
    Col("fixed_version", "고쳐진 버전", "Fixed in", pdf=False),
    Col("locations", "설치 위치 수", "Install locations", "num"),
    Col("importance", "자산 중요도", "Asset importance", "status:importance"),
    Col("severity", "심각도", "Severity", "status:severity"),
    Col("impact", "영향도", "Impact", "num"), Col("likelihood", "발생가능성", "Likelihood", "num"),
    Col("score", "위험점수", "Risk score", "num"), Col("level", "위험등급", "Risk level", "status:risk"),
    Col("treatment", "위험 처리", "Treatment", "status:treatment"),
    Col("accept_approver", "승인자", "Approver"),
    Col("residual_level", "잔여 위험", "Residual risk", pdf=False),
    Col("review_due", "재평가 예정일", "Review due"),
    Col("assessed_by", "평가자", "Assessed by", pdf=False),
    Col("assessed_at", "평가 시각", "Assessed at", "time", pdf=False),
    Col("status", "평가 상태", "Assessment", "status:risk_assess"),
]

_MONTHLY_COLS = [Col("section", "구분", "Section"), Col("metric", "지표", "Metric"), Col("value", "값", "Value")]

_REPORT_TITLES = {
    "asset_inspection": ("자산 점검 리포트", "Asset inspection report"),
    "account_privilege": ("계정/권한 점검 리포트", "Account & privilege review report"),
    "log_collection_status": ("로그 수집 상태 리포트", "Log collection status report"),
    "vulnerability_assessment": ("취약점 점검 리포트", "Vulnerability assessment report"),
    "risk_register": ("위험성 평가 대장", "Risk register"),
    "monthly_operations": ("월간 운영 리포트", "Monthly operations report"),
}
# 하위호환 — 한국어 제목만 쓰던 곳
_REPORT_LABELS = {k: v[0] for k, v in _REPORT_TITLES.items()}


def report_title(report_type: str, lang: str = "ko") -> str:
    ko, en = _REPORT_TITLES.get(report_type, (report_type or "MORI 증적 리포트", report_type or "MORI evidence report"))
    return en if lang == "en" else ko


def humanize_seconds(seconds: Any, lang: str = "ko") -> str:
    """경과 · 기준 시간(초) → ``3일 4시간`` · ``5분``. 값이 없으면 빈 문자열."""
    if seconds is None:
        return ""
    s = max(0, int(seconds))
    units = (("일", "d", 86400), ("시간", "h", 3600), ("분", "min", 60))
    parts: list[str] = []
    for ko, en, size in units:
        if s >= size and len(parts) < 2:
            n, s = divmod(s, size)
            parts.append(f"{n}{' ' + en if lang == 'en' else ko}")
    return " ".join(parts) if parts else _t(lang, "1분 미만", "under 1 min")


# ── 리포트 → 표 목록 ─────────────────────────────────────────────────────────────────────────────
def _account_rows(report: dict, lang: str = "ko") -> tuple[list[dict], list[dict]]:
    """(디렉터리 계정 행, 로컬 계정 행) — CSV · PDF 공용. 로컬 행의 이상 판정은 계정 탭과 같은 값(findings)."""
    directory = [{**a, "section": _t(lang, *SECTION_DIRECTORY)} for a in report.get("accounts", [])]
    local = [{
        "section": _t(lang, *SECTION_LOCAL), "host_key": a.get("host_key"), "linked_asset": a.get("linked_asset", ""),
        "username": a.get("username"),
        "status": "disabled" if a.get("disabled") else "active",
        "is_privileged": bool(a.get("is_privileged")), "is_sudo": bool(a.get("is_sudo")),
        "last_login_at": a.get("last_login"), "password_last_set": a.get("pwd_last_change"),
        "groups": list(a.get("groups") or []), "findings": list(a.get("findings") or []),
    } for a in report.get("local_accounts", [])]
    return directory, local


def _log_rows(report: dict, lang: str) -> list[dict]:
    rows = []
    for s in report.get("sources", []):
        status = status_label("collector", s.get("status"), lang)
        if s.get("is_stale"):   # 화면처럼 상태 옆에 하나 더 — "정상 · 오래됨"
            status += " · " + status_label("collector", "stale", lang)
        threshold = s.get("stale_threshold_seconds")
        rows.append({**s, "status_text": status,
                     "lag_text": humanize_seconds(s.get("lag_seconds"), lang) if s.get("configured", True) else "",
                     "threshold_text": (humanize_seconds(threshold, lang) if threshold else _t(lang, "기준 없음", "No threshold"))
                     if s.get("configured", True) else ""})
    return rows


_MONTHLY_SECTIONS = {
    "assets": ("자산", "Assets"), "alerts": ("경보", "Alerts"), "vulnerabilities": ("취약점", "Vulnerabilities"),
    "collection": ("수집", "Collection"), "compliance": ("통제 점검", "Control checks"),
    "identity": ("계정/권한", "Accounts & privileges"),
}
_MONTHLY_METRICS = {
    "total_hosts": ("전체 호스트", "Hosts"), "online": ("온라인", "Online"), "offline": ("오프라인", "Offline"),
    "unknown": ("알 수 없음(오래된 데이터 포함)", "Unknown (incl. stale)"), "stale": ("오래된 데이터", "Stale data"),
    "total_30d": ("경보 수(기간 내)", "Alerts (in period)"), "by_severity": ("심각도별", "By severity"),
    "by_source": ("소스별", "By source"),
    "open": ("열린 취약점", "Open vulnerabilities"),
    "new_30d": ("신규(기간 내 처음 탐지)", "New (first seen in period)"),
    "resolved_30d": ("해결(기간 내)", "Resolved (in period)"),
    "duplicates_excluded": ("해결로 세지 않은 재기록 행", "Re-recorded rows not counted as fixes"),
    "sources": ("수집 기록이 있는 소스", "Sources with a sync record"), "reporting": ("보고 중인 소스", "Reporting sources"),
    "healthy": ("정상 수집기", "Healthy collectors"),
    "total_checks": ("전체 점검 수", "Checks"), "pass_rate": ("통과율(점검한 항목)", "Pass rate (of checked)"),
    "status_counts": ("점검 결과별", "By check result"),
    "local_accounts": ("로컬 계정 수", "Local accounts"), "local_privileged": ("로컬 특권 계정", "Local privileged"),
    "local_leaver": ("퇴사자 잔존", "Leaver accounts"), "local_orphan_priv": ("미등록 특권", "Unregistered privilege"),
    "local_builtin_admin": ("기본 관리자 계정(등록 필요)", "Built-in admin (register)"),
    "local_unapproved_sudo": ("미승인 sudo", "Unapproved sudo"), "local_dormant": ("휴면 계정", "Dormant accounts"),
    "local_dormant_undetermined": ("휴면 판정 불가(로그인 기록 없음)", "Dormancy undetermined (no login record)"),
    "directory_accounts": ("디렉터리 계정 수", "Directory accounts"),
    "directory_privileged_accounts": ("디렉터리 특권 계정", "Directory privileged"),
}
# 값이 사전인 지표의 하위 키를 무엇으로 읽는가(labels 의 kind). 없으면 키 그대로(소스 이름 등).
_MONTHLY_SUBKIND = {"by_severity": "severity", "open": "severity", "status_counts": "check"}


def _monthly_sub_label(metric: str, key: str, lang: str) -> str:
    if key == "total":
        return _t(lang, "합계", "Total")
    kind = _MONTHLY_SUBKIND.get(metric)
    return status_label(kind, key, lang) if kind else str(key)


def _monthly_value(metric: str, value: Any, lang: str) -> str:
    if metric == "pass_rate":
        return _t(lang, "N/A (점검한 항목 없음)", "N/A (nothing checked)") if value is None else f"{value}%"
    return "" if value is None else str(value)


def _monthly_rows(report: dict, lang: str, *, expand: bool) -> list[dict]:
    """월간 리포트 행(구분 · 지표 · 값). expand=True(CSV)면 사전 값의 하위 키마다 한 행, False(PDF)면 한 행에 모은다.

    CSV 에는 머리말이 없으므로 대상 기간 · 생성 시각을 맨 위 두 행으로 싣는다(PDF 는 머리말 줄에 있다)."""
    period = report.get("period") or {}
    days = period.get("days") or 30
    rows = [
        {"section": _t(lang, "기간", "Period"), "metric": _t(lang, "대상 기간", "Reporting period"),
         "value": f"{fmt_local(period.get('from'))[:10]} ~ {fmt_local(period.get('to'))[:10]} "
                  + _t(lang, f"(최근 {days}일)", f"(last {days} days)")},
        {"section": _t(lang, "기간", "Period"), "metric": _t(lang, "생성 시각", "Generated at"),
         "value": f"{fmt_local(report.get('generated_at'))} {display_tz_label()}"},
    ] if expand else []
    for section_key, (sec_ko, sec_en) in _MONTHLY_SECTIONS.items():
        sec_label = _t(lang, sec_ko, sec_en)
        for k, v in (report.get(section_key) or {}).items():
            names = _MONTHLY_METRICS.get(k)
            metric_label = _t(lang, *names) if names else k
            if isinstance(v, dict):
                pairs = [(_monthly_sub_label(k, sk, lang), sv) for sk, sv in v.items()]
                if expand:
                    rows += [{"section": sec_label, "metric": f"{metric_label} — {sl}", "value": str(sv)} for sl, sv in pairs]
                else:
                    rows.append({"section": sec_label, "metric": metric_label,
                                 "value": " · ".join(f"{sl} {sv}" for sl, sv in pairs) or "-"})
            else:
                rows.append({"section": sec_label, "metric": metric_label, "value": _monthly_value(k, v, lang)})
    return rows


def report_tables(report: dict[str, Any], lang: str = "ko", *, flat: bool = False) -> list[ReportTable]:
    """리포트 → 표 목록. flat=True(CSV)면 표 하나로 편다(계정 두 구획을 한 표로, 월간의 사전 값을 행으로)."""
    rtype = report.get("report_type", "")
    if rtype == "asset_inspection":
        return [ReportTable(_t(lang, "자산 목록 · 점검 결과", "Assets and inspection results"), _ASSET_COLS,
                            list(report.get("hosts", [])))]
    if rtype == "account_privilege":
        directory, local = _account_rows(report, lang)
        if flat:
            return [ReportTable(report_title(rtype, lang), _ACCOUNT_CSV_COLS, directory + local)]
        return [ReportTable(_t(lang, *SECTION_DIRECTORY), _ACCOUNT_DIR_COLS, directory),
                ReportTable(_t(lang, *SECTION_LOCAL), _ACCOUNT_LOCAL_COLS, local)]
    if rtype == "log_collection_status":
        return [ReportTable(_t(lang, "수집 소스별 상태", "Status by source"), _LOG_COLS, _log_rows(report, lang))]
    if rtype == "vulnerability_assessment":
        return [ReportTable(_t(lang, "호스트별 열린 취약점", "Open vulnerabilities by host"), _VULN_COLS,
                            list(report.get("by_host", [])))]
    if rtype == "risk_register":
        return [ReportTable(_t(lang, "위험성 평가 대장 (Trivy 열린 취약점)", "Risk register (open Trivy vulnerabilities)"),
                            _RISK_COLS, list(report.get("rows", [])))]
    if rtype == "monthly_operations":
        return [ReportTable(_t(lang, "운영 지표", "Operations metrics"), _MONTHLY_COLS,
                            _monthly_rows(report, lang, expand=flat))]
    summary_cols = [Col("key", "항목", "Key"), Col("value", "값", "Value")]
    return [ReportTable(_t(lang, "요약", "Summary"), summary_cols,
                        [{"key": k, "value": str(v)} for k, v in (report.get("summary") or {}).items()])]


def report_to_csv(report: dict[str, Any], lang: str = "ko") -> str:
    """리포트 JSON → CSV 문자열. 표 하나(머리글 한 줄 + 행) — 머리글 · 값은 ``lang`` 한 언어, 시각은 표시 시간대."""
    buf = io.StringIO()
    writer = safe_writer(buf)
    for table in report_tables(report, lang, flat=True):
        writer.writerow([col_header(c, lang) for c in table.cols])
        for row in table.rows:
            writer.writerow([cell_text(row, c, lang) for c in table.cols])
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF 출력 (ReportLab) — CSV 와 같은 표 모델을 쪽 너비에 맞춰 그린다
# ---------------------------------------------------------------------------

# PDF 표 하나의 행 상한 (CSV 는 전체 제공)
_PDF_ROW_LIMIT = 200
# 세로 쪽으로 그리는 리포트(열이 적고 행이 많은 표). 나머지는 가로 쪽.
PORTRAIT_REPORTS = frozenset({"monthly_operations"})


def _render_report_pdf_sections(report: dict, add_section, lang: str = "ko") -> None:
    """리포트의 표마다 add_section(제목, 머리글 목록, 행 목록)을 부른다 — PDF 에 들어가는 열만."""
    for table in report_tables(report, lang):
        cols = [c for c in table.cols if c.pdf]
        add_section(table.title, [col_header(c, lang) for c in cols],
                    [[cell_text(row, c, lang) for c in cols] for row in table.rows])


def report_to_pdf(report: dict[str, Any], lang: str = "ko") -> bytes:
    """리포트 JSON → PDF 바이트(A4 가로).

    머리말 한 줄(생성 시각 · 대상 기간 — 표시 시간대), 표는 쪽 너비를 꽉 채우고 긴 값은 칸 안에서 줄바꿈한다
    (services/pdf.fit_col_widths · pdf_table). 표 하나는 _PDF_ROW_LIMIT 행까지 — 넘으면 표 아래에 안내하고 전체는 CSV 로.
    끝에 작성 · 검토 · 승인 확인란을 둔다(출력한 뒤 사람이 적는 칸).
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import CondPageBreak, KeepTogether, Paragraph, Spacer
    except ImportError as exc:  # pragma: no cover - runtime guard
        raise RuntimeError("reportlab not installed; PDF output unavailable") from exc

    from mori_soc.services.pdf import (
        PALETTE,
        doc_meta_line,
        esc,
        fit_col_widths,
        new_doc,
        signoff_block,
    )

    font = _get_pdf_font()
    rtype = report.get("report_type", "")
    title = report_title(rtype, lang)
    period = report.get("period") or {}

    buf = io.BytesIO()
    # 월간 리포트는 지표 한 줄씩의 세로로 긴 표 — 세로 쪽이어야 한 쪽에 들어간다(가로면 끝의 몇 행이 다음 쪽으로 넘어갔다)
    doc = new_doc(buf, landscape_mode=rtype not in PORTRAIT_REPORTS, margin_mm=12.0, title=title)
    styles = getSampleStyleSheet()
    ink = colors.HexColor(PALETTE["black"])
    title_style = ParagraphStyle("MoriTitle", parent=styles["Title"], fontName=font, fontSize=17, leading=21,
                                 spaceAfter=4, textColor=ink, alignment=0)
    meta_style = ParagraphStyle("MoriMeta", parent=styles["Normal"], fontName=font, fontSize=8.5, textColor=ink,
                                spaceAfter=8)
    h2_style = ParagraphStyle("MoriH2", parent=styles["Heading2"], fontName=font, fontSize=11.5, leading=14,
                              textColor=ink, spaceBefore=6, spaceAfter=4)
    note_style = ParagraphStyle("MoriNote", parent=styles["Normal"], fontName=font, fontSize=8, textColor=ink)

    story: list[Any] = [
        Paragraph(esc(title), title_style),
        Paragraph(esc(doc_meta_line(report.get("generated_at") or _isoformat(_now()), lang=lang,
                                    period=(period.get("from"), period.get("to")) if period else None)), meta_style),
    ]

    def _add_section(headline: str, headers: list[str], rows: list[list[Any]]) -> None:
        # 제목만 쪽 끝에 남지 않게 — 제목 + 표 머리 + 몇 행이 들어갈 자리가 없으면 다음 쪽에서 시작한다.
        # (keepWithNext 는 쓰지 않는다: 여러 쪽짜리 표와 묶이면 표 전체를 다음 쪽으로 밀어 첫 쪽이 빈다)
        story.append(CondPageBreak(32 * mm))
        story.append(Paragraph(esc(headline), h2_style))
        if not rows:
            story.append(Paragraph(esc(_t(lang, "데이터 없음", "No data")), note_style))
            return
        total = len(rows)
        shown = rows[:_PDF_ROW_LIMIT]
        dense = len(headers) >= 12   # 열이 많은 표는 조금 작게 · 촘촘하게 — 낱말이 칸 안에서 끊기지 않게
        size, pad = (7.5, 3.5) if dense else (8, 6)
        widths = fit_col_widths(headers, shown, doc.width, font=font, size=size, padding=pad * 2)
        story.append(pdf_table(headers, shown, widths, font=font, font_size=size, h_padding=pad))
        if total > len(shown):
            story.append(Paragraph(esc(_t(
                lang, f"… {total}행 가운데 {len(shown)}행까지 표시했습니다. 전체는 CSV 로 받으세요.",
                f"… showing {len(shown)} of {total} rows. Download the CSV for the full list.")), note_style))

    _render_report_pdf_sections(report, _add_section, lang)

    # 확인란은 표 바로 뒤에 붙여 한 덩어리로 — 확인란만 다음 쪽으로 넘어가지 않게
    story.append(KeepTogether([Spacer(1, 6 * mm), signoff_block(lang, total_width=doc.width, font=font)]))
    doc.build(story)
    return buf.getvalue()
