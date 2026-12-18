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
from datetime import datetime, timedelta, timezone
from typing import Any

from mori_soc.services.csv_export import safe_dict_writer, safe_writer
from mori_soc.services.metrics import MetricSnapshot, build_metric_snapshot, iso_z, to_z
from mori_soc.services.pdf import get_pdf_font as _get_pdf_font
from mori_soc.services.pdf import pdf_table  # re-export (하위호환)
from mori_soc.services.query_service import QueryService

REPORT_TYPES = [
    "asset_inspection",
    "account_privilege",
    "log_collection_status",
    "vulnerability_assessment",
    "risk_register",
    "monthly_operations",
]

# 위험처리 결정 한글 라벨 (증적 가독성)
_TREATMENT_KR = {
    "": "미정", "mitigate": "조치(경감)", "accept": "수용",
    "transfer": "이관", "avoid": "회피",
}


def _treatment_kr(value: Any) -> str:
    return _TREATMENT_KR.get(str(value or ""), str(value or ""))


def _isoformat(dt: datetime | None) -> str | None:
    return iso_z(dt)   # UTC ``…Z`` — 화면 응답과 같은 형식(I12)


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


# 새로 붙는 표시 문구는 "한국어 / English" 한 줄로 쓴다 — 리포트는 언어 선택 없이 한 파일이 나가기 때문이다.
UTC_NOTE = "모든 시각 UTC / All times UTC"
NOT_CONFIGURED = "미설정 / Not configured"
RESOLVED_IN_PERIOD = "해결(기간 내) / Resolved (in period)"
SECTION_DIRECTORY = "디렉터리 계정(LDAP/AD) / Directory accounts (LDAP/AD)"
SECTION_LOCAL = "서버·PC 로컬 계정 / Server & PC local accounts"


# ---------------------------------------------------------------------------
# 1. 자산 점검 리포트
# ---------------------------------------------------------------------------

def build_asset_inspection_report(service: QueryService, metrics: MetricSnapshot | None = None) -> dict[str, Any]:
    """자산 현황, 상태 분포, source 매핑을 종합한 자산 점검 리포트.

    호스트 1대 = 같은 호스트명 1대(대시보드 "전체 호스트"와 같은 수), 상태는 소스가 오래되면 stale(I14).
    unknown 은 stale 을 포함한다(online + offline + unknown = total_hosts) — 화면과 같은 정의.
    """
    m = metrics or build_metric_snapshot(service.store)
    hm, rec = m.hosts, m.reconciliation
    sources_per_host: dict[str, set[str]] = defaultdict(set)
    for src, ids in rec.by_source.items():
        for hid in ids:
            sources_per_host[hid].add(src)

    hosts_data = []
    for h in hm.canonical:
        hosts_data.append({
            "host_id": h.host_id,
            "hostname": h.hostname,
            "platform": h.platform,
            "primary_ip": h.primary_ip,
            "status": hm.status_of[h.host_id],
            # 위험점수는 싣지 않는다 — 위험 평가는 admin·security 전용(위험성 평가 대장)이고, 예전 값은 갱신된 적 없는 0 이었다(N3)
            "last_seen_at": _isoformat(h.last_seen_at),
            "mapped_sources": sorted(sources_per_host.get(h.host_id, set())),
            "source_count": len(sources_per_host.get(h.host_id, set())),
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
        },
        "hosts": sorted(hosts_data, key=lambda x: x["hostname"]),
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
    local_rows = [{**a, "last_login": to_z(a.get("last_login")), "pwd_last_change": to_z(a.get("pwd_last_change"))}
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
            "status_label": row["status"] if configured else NOT_CONFIGURED,
            "configured": configured,
            "is_stale": bool(row["is_stale"]),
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
        })

    for v in m.vulns.open:
        bucket = _bucket(v)
        bucket[v.severity] = bucket.get(v.severity, 0) + 1
        bucket["total"] += 1
        if v.cve:
            bucket["cves"].append(v.cve)
    for v in period["resolved"]:   # 열린 건이 없는 호스트도 행으로 남긴다(합계 0 · 해결 n) — 열의 합 = 요약 값
        _bucket(v)["resolved_in_period"] += 1

    unresolved = len(m.vulns.open)
    open_all = m.vulns.severity("all")

    vuln_rows = sorted(by_host.values(), key=lambda x: (-x["critical"], -x["high"], -x["total"]))
    for row in vuln_rows:
        row["cves"] = sorted(set(row["cves"]))[:10]  # top 10 unique CVEs (열린 것만)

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
            "status": "평가완료" if it["assessed"] else "자동제안(미평가)",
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
        "period": {"from": _isoformat(since_30d), "to": _isoformat(now)},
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
            "directory_accounts": len(store.directory_accounts),
            "directory_privileged_accounts": sum(1 for d in m.directory if d["is_privileged"]),
        },
    }


# ---------------------------------------------------------------------------
# Registry & CSV helpers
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


def report_to_csv(report: dict[str, Any]) -> str:
    """리포트 JSON을 CSV 문자열로 변환한다."""
    rtype = report.get("report_type", "")
    buf = io.StringIO()

    if rtype == "asset_inspection":
        _write_asset_csv(buf, report)
    elif rtype == "account_privilege":
        _write_account_csv(buf, report)
    elif rtype == "log_collection_status":
        _write_log_collection_csv(buf, report)
    elif rtype == "vulnerability_assessment":
        _write_vulnerability_csv(buf, report)
    elif rtype == "risk_register":
        _write_risk_register_csv(buf, report)
    elif rtype == "monthly_operations":
        _write_monthly_csv(buf, report)
    else:
        # Fallback: write summary as key-value
        writer = safe_writer(buf)
        writer.writerow(["key", "value"])
        for k, v in report.get("summary", {}).items():
            writer.writerow([k, str(v)])

    return buf.getvalue()


def _write_asset_csv(buf: io.StringIO, report: dict) -> None:
    fieldnames = ["host_id", "hostname", "platform", "primary_ip", "status",
                  "last_seen_at", "mapped_sources", "source_count"]
    header_map = {"host_id": "호스트ID", "hostname": "호스트명", "platform": "플랫폼",
                  "primary_ip": "IP주소", "status": "상태",
                  "last_seen_at": "최종확인일시(UTC)", "mapped_sources": "매핑소스", "source_count": "소스수"}
    writer = safe_dict_writer(buf, fieldnames, extrasaction="ignore")
    writer.writerow(header_map)
    for h in report.get("hosts", []):
        row = {**h, "mapped_sources": ",".join(h.get("mapped_sources", []))}
        writer.writerow(row)


_ACCOUNT_FIELDS = ["section", "host_key", "account_id", "username", "display_name", "email", "department",
                   "status", "is_privileged", "is_sudo", "mori_role", "last_login_at", "password_last_set",
                   "privilege_count", "groups", "findings"]
_ACCOUNT_HEADERS = {"section": "구분 / Section", "host_key": "호스트 / Host", "account_id": "계정ID",
                    "username": "사용자명", "display_name": "표시명", "email": "이메일", "department": "부서",
                    "status": "상태", "is_privileged": "특권여부", "is_sudo": "sudo", "mori_role": "MORI 역할 / MORI role",
                    "last_login_at": "최종로그인(UTC)", "password_last_set": "비밀번호설정일(UTC)",
                    "privilege_count": "권한수", "groups": "그룹", "findings": "이상 판정 / Findings"}


def _account_rows(report: dict) -> tuple[list[dict], list[dict]]:
    """(디렉터리 계정 행, 로컬 계정 행) — CSV · PDF 공용. 로컬 행의 이상 판정은 계정 탭과 같은 값(findings)."""
    directory = [{**a, "section": SECTION_DIRECTORY, "groups": ",".join(a.get("groups", []))}
                 for a in report.get("accounts", [])]
    local = [{
        "section": SECTION_LOCAL, "host_key": a.get("host_key"), "username": a.get("username"),
        "status": "disabled" if a.get("disabled") else "active",
        "is_privileged": bool(a.get("is_privileged")), "is_sudo": bool(a.get("is_sudo")),
        "last_login_at": a.get("last_login"), "password_last_set": a.get("pwd_last_change"),
        "groups": ",".join(str(g) for g in a.get("groups") or []), "findings": "|".join(a.get("findings") or []),
    } for a in report.get("local_accounts", [])]
    return directory, local


def _write_account_csv(buf: io.StringIO, report: dict) -> None:
    """두 구획을 한 표로 — 첫 열(구분)이 디렉터리 계정 / 로컬 계정을 가른다(표 하나라 미리보기·스프레드시트가 그대로 읽는다)."""
    writer = safe_dict_writer(buf, _ACCOUNT_FIELDS, extrasaction="ignore")
    writer.writerow(_ACCOUNT_HEADERS)
    directory, local = _account_rows(report)
    writer.writerows(directory)
    writer.writerows(local)


def _write_log_collection_csv(buf: io.StringIO, report: dict) -> None:
    fieldnames = ["source", "status_label", "last_sync_at", "last_success_at",
                  "records_collected", "entities_saved", "host_count", "message"]
    header_map = {"source": "소스", "status_label": "상태", "last_sync_at": "최종동기화(UTC)",
                  "last_success_at": "최종성공(UTC)", "records_collected": "수집레코드수",
                  "entities_saved": "저장엔티티수", "host_count": "호스트수", "message": "메시지"}
    writer = safe_dict_writer(buf, fieldnames, extrasaction="ignore")
    writer.writerow(header_map)
    writer.writerows(report.get("sources", []))


def _write_vulnerability_csv(buf: io.StringIO, report: dict) -> None:
    fieldnames = ["host_id", "hostname", "critical", "high", "medium", "low", "info", "total",
                  "resolved_in_period", "cves"]
    header_map = {"host_id": "호스트ID", "hostname": "호스트명", "critical": "심각",
                  "high": "높음", "medium": "중간", "low": "낮음", "info": "정보",
                  "total": "합계(열린 취약점) / Open total", "resolved_in_period": RESOLVED_IN_PERIOD,
                  "cves": "CVE목록"}
    writer = safe_dict_writer(buf, fieldnames, extrasaction="ignore")
    writer.writerow(header_map)
    for row in report.get("by_host", []):
        r = {**row, "cves": ",".join(row.get("cves", []))}
        writer.writerow(r)


_MONTHLY_SECTION_KR = {
    "assets": "자산", "alerts": "경보", "vulnerabilities": "취약점",
    "collection": "수집", "compliance": "컴플라이언스", "identity": "계정/권한",
}
_MONTHLY_METRIC_KR = {
    "total_hosts": "전체호스트", "online": "온라인", "offline": "오프라인",
    "unknown": "알수없음(오래된데이터포함)", "stale": "오래된데이터", "reporting": "보고중소스",
    "directory_privileged_accounts": "디렉터리특권계정수",
    "total_30d": "30일경보수", "by_severity": "심각도별", "by_source": "소스별",
    "open": "열린취약점 / Open",
    "new_30d": "30일신규(최초 탐지 기준) / New in 30d (first seen)", "resolved_30d": RESOLVED_IN_PERIOD,
    "duplicates_excluded": "재스캔중복제외 / Rescan duplicates excluded",
    "sources": "소스수", "healthy": "정상소스",
    "total_checks": "전체점검수", "pass_rate": "통과율", "status_counts": "상태별",
    "local_accounts": "로컬계정수 / Local accounts", "local_privileged": "로컬특권계정수 / Local privileged",
    "local_leaver": "퇴사자계정 / Leaver accounts", "local_orphan_priv": "미등록특권 / Unregistered privileged",
    "local_unapproved_sudo": "미승인sudo / Unapproved sudo", "local_dormant": "휴면계정 / Dormant accounts",
    "directory_accounts": "디렉터리계정수 / Directory accounts",
}


def _write_risk_register_csv(buf: io.StringIO, report: dict) -> None:
    fieldnames = ["cve", "hostname", "importance", "severity", "impact", "likelihood",
                  "score", "level", "treatment", "accept_approver", "residual_level",
                  "review_due", "assessed_by", "assessed_at", "status"]
    header_map = ["CVE", "자산(호스트)", "자산중요도", "심각도", "영향도", "발생가능성",
                  "위험점수", "위험등급", "위험처리", "승인자", "잔여위험",
                  "재평가예정일", "평가자", "평가일시(UTC)", "상태"]
    writer = safe_writer(buf)
    writer.writerow(header_map)
    for r in report.get("rows", []):
        writer.writerow([
            _treatment_kr(r.get(f, "")) if f == "treatment" else to_z(r.get(f, ""))
            for f in fieldnames
        ])


def _write_monthly_csv(buf: io.StringIO, report: dict) -> None:
    """월간 운영 리포트를 섹션별 key-value CSV로 출력."""
    writer = safe_writer(buf)
    writer.writerow(["섹션", "지표", "값"])
    for section_key in ("assets", "alerts", "vulnerabilities", "collection", "compliance", "identity"):
        section = report.get(section_key, {})
        sec_label = _MONTHLY_SECTION_KR.get(section_key, section_key)
        for k, v in section.items():
            metric_label = _MONTHLY_METRIC_KR.get(k, k)
            if isinstance(v, dict):
                for sub_k, sub_v in v.items():
                    writer.writerow([sec_label, f"{metric_label}.{sub_k}", str(sub_v)])
            else:
                writer.writerow([sec_label, metric_label, str(v)])


# ---------------------------------------------------------------------------
# PDF 출력 (ReportLab) — CSV와 동일 데이터를 표 형식으로 렌더
# ---------------------------------------------------------------------------

_REPORT_LABELS = {
    "asset_inspection": "자산 점검 리포트",
    "account_privilege": "계정/권한 점검 리포트",
    "log_collection_status": "로그 수집 상태 리포트",
    "vulnerability_assessment": "취약점 점검 리포트",
    "risk_register": "위험성 평가 대장",
    "monthly_operations": "월간 운영 리포트",
}

# PDF 한 페이지에 너무 많은 행을 넣지 않도록 상한 (CSV는 전체 제공)
_PDF_ROW_LIMIT = 200

# PDF 폰트·테이블 프리미티브는 services/pdf.py 로 공통화(C5) — 상단에서 import(하위호환 별칭).


def report_to_pdf(report: dict[str, Any]) -> bytes:
    """리포트 JSON을 PDF 바이트로 변환한다.

    ReportLab Platypus(SimpleDocTemplate + Table flowable)를 사용한다.
    한글 폰트는 시스템 fonts-nanum(NanumGothic)을 우선 사용하고, 없으면 Helvetica로 fallback.
    한 표당 _PDF_ROW_LIMIT(200) 행 상한 — 전체 데이터는 CSV에서 받도록 안내.
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Table,
            TableStyle,
        )
    except ImportError as exc:  # pragma: no cover - runtime guard
        raise RuntimeError("reportlab not installed; PDF output unavailable") from exc

    font = _get_pdf_font()
    bold_font = font  # NanumGothic은 별도 bold 미등록 — 동일 폰트로 처리

    rtype = report.get("report_type", "")
    title = _REPORT_LABELS.get(rtype, rtype or "MORI 증적 리포트")
    generated_at = report.get("generated_at", _isoformat(_now()))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4),
        leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=14 * mm, bottomMargin=12 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MoriTitle", parent=styles["Title"],
        fontName=bold_font, fontSize=18, leading=22, spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "MoriMeta", parent=styles["Normal"],
        fontName=font, fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "MoriH2", parent=styles["Heading2"],
        fontName=bold_font, fontSize=13, leading=16,
        textColor=colors.HexColor("#0f172a"), spaceBefore=10, spaceAfter=6,
    )
    note_style = ParagraphStyle(
        "MoriNote", parent=styles["Normal"],
        fontName=font, fontSize=8, textColor=colors.HexColor("#94a3b8"),
    )

    story: list[Any] = []
    story.append(Paragraph(title, title_style))
    story.append(Paragraph(
        f"report_type: {rtype} &nbsp;&nbsp;|&nbsp;&nbsp; generated_at: {generated_at}"
        f" &nbsp;&nbsp;|&nbsp;&nbsp; {UTC_NOTE}",
        meta_style,
    ))

    # 표 스타일 (헤더 짙은 회색 + 줄무늬)
    def _table_style() -> TableStyle:
        return TableStyle([
            ("FONT", (0, 0), (-1, -1), font, 8),
            ("FONT", (0, 0), (-1, 0), bold_font, 8.5),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])

    def _add_section(headline: str, headers: list[str], rows: list[list[Any]]) -> None:
        story.append(Paragraph(headline, h2_style))
        if not rows:
            story.append(Paragraph("데이터 없음", note_style))
            return
        truncated = False
        if len(rows) > _PDF_ROW_LIMIT:
            rows = rows[:_PDF_ROW_LIMIT]
            truncated = True
        data = [headers] + [[("" if v is None else str(v)) for v in r] for r in rows]
        tbl = Table(data, repeatRows=1, hAlign="LEFT")
        tbl.setStyle(_table_style())
        story.append(tbl)
        if truncated:
            story.append(Paragraph(
                f"… {_PDF_ROW_LIMIT}행까지 표시 (전체 데이터는 CSV 다운로드를 이용하세요)",
                note_style,
            ))

    _render_report_pdf_sections(report, _add_section)

    doc.build(story)
    return buf.getvalue()


def _render_report_pdf_sections(report: dict, add_section) -> None:
    """리포트 타입별로 add_section(headline, headers, rows)을 호출한다."""
    rtype = report.get("report_type", "")
    if rtype == "asset_inspection":
        headers = ["호스트ID", "호스트명", "플랫폼", "IP주소", "상태", "최종확인일시(UTC)", "매핑소스", "소스수"]
        rows = [[h.get("host_id"), h.get("hostname"), h.get("platform"), h.get("primary_ip"),
                 h.get("status"), h.get("last_seen_at"),
                 ",".join(h.get("mapped_sources", [])), h.get("source_count")]
                for h in report.get("hosts", [])]
        add_section("자산 목록", headers, rows)
    elif rtype == "account_privilege":
        directory, local = _account_rows(report)
        dir_fields = ["account_id", "username", "display_name", "email", "department", "status", "is_privileged",
                      "mori_role", "last_login_at", "password_last_set", "privilege_count", "groups"]
        local_fields = ["host_key", "username", "status", "is_privileged", "is_sudo", "last_login_at",
                        "password_last_set", "groups", "findings"]
        add_section(SECTION_DIRECTORY, [_ACCOUNT_HEADERS[f] for f in dir_fields],
                    [[a.get(f) for f in dir_fields] for a in directory])
        add_section(SECTION_LOCAL, [_ACCOUNT_HEADERS[f] for f in local_fields],
                    [[a.get(f) for f in local_fields] for a in local])
    elif rtype == "log_collection_status":
        headers = ["소스", "상태", "최종동기화(UTC)", "최종성공(UTC)", "수집레코드수", "저장엔티티수", "호스트수", "메시지"]
        rows = [[s.get("source"), s.get("status_label", s.get("status")), s.get("last_sync_at"), s.get("last_success_at"),
                 s.get("records_collected"), s.get("entities_saved"), s.get("host_count"), s.get("message")]
                for s in report.get("sources", [])]
        add_section("로그 수집 상태", headers, rows)
    elif rtype == "vulnerability_assessment":
        headers = ["호스트ID", "호스트명", "심각", "높음", "중간", "낮음", "정보", "합계(열린 취약점) / Open total",
                   RESOLVED_IN_PERIOD, "CVE목록"]
        rows = [[r.get("host_id"), r.get("hostname"), r.get("critical"), r.get("high"),
                 r.get("medium"), r.get("low"), r.get("info"), r.get("total"), r.get("resolved_in_period", 0),
                 ",".join(r.get("cves", []))]
                for r in report.get("by_host", [])]
        add_section("취약점 호스트별 집계 (열린 취약점) / Vulnerabilities by host (open)", headers, rows)
    elif rtype == "risk_register":
        headers = ["CVE", "자산", "중요도", "심각도", "영향도", "발생가능성", "점수",
                   "등급", "위험처리", "승인자", "재평가일", "상태"]
        rows = [[r.get("cve"), r.get("hostname"), r.get("importance"), r.get("severity"),
                 r.get("impact"), r.get("likelihood"), r.get("score"), r.get("level"),
                 _treatment_kr(r.get("treatment", "")), r.get("accept_approver"),
                 r.get("review_due"), r.get("status")]
                for r in report.get("rows", [])]
        add_section("위험성 평가 대장", headers, rows)
    elif rtype == "monthly_operations":
        rows: list[list[Any]] = []
        for section_key in ("assets", "alerts", "vulnerabilities", "collection", "compliance", "identity"):
            section = report.get(section_key, {})
            sec_label = _MONTHLY_SECTION_KR.get(section_key, section_key)
            for k, v in section.items():
                metric_label = _MONTHLY_METRIC_KR.get(k, k)
                if isinstance(v, dict):
                    for sub_k, sub_v in v.items():
                        rows.append([sec_label, f"{metric_label}.{sub_k}", str(sub_v)])
                else:
                    rows.append([sec_label, metric_label, str(v)])
        add_section("월간 운영 지표", ["섹션", "지표", "값"], rows)
    else:
        rows = [[str(k), str(v)] for k, v in report.get("summary", {}).items()]
        add_section("요약", ["키", "값"], rows)

