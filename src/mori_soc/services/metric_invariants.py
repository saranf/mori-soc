"""화면 간 숫자 불변식 검사 — 받아 온 JSON 응답만 보는 순수 함수(docs/METRICS_MAP.md §3).

``check_all(fetch)`` 에 ``fetch(path) -> 파싱된 JSON`` 을 주면 위반 목록을 돌려준다(빈 목록 = 통과).
테스트는 TestClient 로, 운영 점검 스크립트는 실제 인스턴스의 HTTP 로 같은 검사를 돌린다.
검사를 늘릴 때: ``check_<이름>(get)`` 함수를 쓰고 ``CHECKS`` 에 등록한다(``get(path)`` 는 요청당 한 번만 받는다).

운영 인스턴스 점검(읽기 전용 · 표준 라이브러리만)::

    python -m mori_soc.services.metric_invariants --base-url http://localhost:8000 --user admin
    (비밀번호는 환경변수 MORI_CHECK_PASSWORD — scripts/mori-consistency-check.sh 가 .env 에서 채운다)

종료 코드: 0 = 일치, 1 = 위반 있음, 2 = 접속·로그인 실패.
"""
from __future__ import annotations

import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

SUMMARY = "/dashboard/summary"
GAPS = "/dashboard/evidence-gaps"
PDCA = "/compliance/pdca"
READINESS = "/onboarding/readiness"
FRESHNESS = "/controls/evidence-freshness"
ASSETS = "/assets"
ALERTS = "/alerts"
RISK = "/vulnerabilities/risk-summary"            # 모든 소스
RISK_TRIVY = "/vulnerabilities/risk-summary?source=trivy"
SCOPE = "/assets/scope-coverage"
SCANS = "/evidence?delta=code_review_scan&limit=1000"
AUDIT_VERIFY = "/admin/audit-log/verify"
UNIFIED_LOGS = "/admin/logs?limit=1"
ACTION_LOG = "/admin/action-audit-log?limit=1"
GAP_DEADLINES = "/gaps/deadlines"
ACCOUNTS = "/accounts/overview"
REPORT_ASSETS = "/compliance/reports/asset_inspection"
REPORT_ACCOUNTS = "/compliance/reports/account_privilege"
REPORT_LOGS = "/compliance/reports/log_collection_status"
REPORT_VULNS = "/compliance/reports/vulnerability_assessment"
REPORT_MONTHLY = "/compliance/reports/monthly_operations"
# I12 가 시각 형식을 확인하는 응답 — 지표를 싣는 화면 응답 전부. 저장된 기록을 그대로 돌려주는 SCANS(/evidence)는
# 기록 당시 문자열을 지키므로(해시·대조 대상) 넣지 않는다.
TIME_CHECKED = (SUMMARY, GAPS, PDCA, READINESS, FRESHNESS, ASSETS, ALERTS, RISK, SCOPE, AUDIT_VERIFY,
                GAP_DEADLINES, ACCOUNTS, REPORT_ASSETS, REPORT_ACCOUNTS, REPORT_LOGS, REPORT_VULNS, REPORT_MONTHLY)
TIME_KEY = re.compile(r"(_at|_until|_time|_date)$|^(generated_at|last_run)$")
TIME_VALUE = re.compile(r"^\d{4}-\d\d-\d\d(T\d\d:\d\d:\d\d(\.\d+)?Z)?$")   # 날짜만 또는 UTC …Z

GAP_TILES_OUTSIDE_TOTAL = ("exceptions_expiring", "overdue")
PENDING_LIST_CAP = 500

Fetch = Callable[[str], Any]


@dataclass(frozen=True)
class Violation:
    invariant: str
    message: str

    def __str__(self) -> str:
        return f"{self.invariant}: {self.message}"


def _eq(out: list[str], what: str, a: Any, b: Any) -> None:
    if a != b:
        out.append(f"{what}: {a!r} != {b!r}")


def check_i1(get: Fetch) -> list[str]:
    """증적 공백 합계 = 합계에 들어가는 작업 큐 타일 6개의 합. 기한 초과·예외 만료 임박은 합계 밖으로 표시."""
    d, out = get(GAPS), []
    tiles = {t["key"]: t for t in d["tiles"]}
    _eq(out, "tiles keys vs gaps keys", sorted(tiles), sorted(d["gaps"]))
    for key, tile in tiles.items():
        _eq(out, f"tile {key} count vs gaps.{key}", tile["count"], d["gaps"].get(key))
    _eq(out, "total vs sum of in_total tiles", d["total"], sum(t["count"] for t in tiles.values() if t["in_total"]))
    _eq(out, "tiles outside total", sorted(k for k, t in tiles.items() if not t["in_total"]),
        sorted(GAP_TILES_OUTSIDE_TOTAL))
    return out


def check_i2(get: Fetch) -> list[str]:
    """미조치 합계 = 통제 + Trivy + 경보 + 코드 리뷰, 증적 공백 − 미조치 합계 = 미매핑 자산 + 접속기록 미수집 서버."""
    g, p, out = get(GAPS), get(PDCA), []
    src = p["pending_sources"]
    _eq(out, "pdca.pending_count vs sum(pending_sources)", p["pending_count"], sum(src.values()))
    _eq(out, "pdca.pdca.do vs pending_count", p["pdca"]["do"], p["pending_count"])
    _eq(out, "gaps.pending_total vs pdca.pending_count", g["pending_total"], p["pending_count"])
    _eq(out, "gaps.total - pending_count vs unmapped + access", g["total"] - p["pending_count"],
        g["gaps"]["unmapped_assets"] + g["gaps"]["access_uncovered"])
    for gap_key, src_key in (("vuln_pending", "trivy"), ("untriaged_alerts", "alert"),
                             ("code_review_pending", "code_review"), ("control_pending", "control_check")):
        _eq(out, f"gaps.{gap_key} vs pending_sources.{src_key}", g["gaps"][gap_key], src[src_key])
    _eq(out, "gaps.overdue vs pdca.overdue_count", g["gaps"]["overdue"], p["overdue_count"])
    return out


def check_i5(get: Fetch) -> list[str]:
    """정상 수집기 ≤ 보고 중인 소스, 보고 중 목록 = 진단 수집기 표에서 미설정이 아닌 행 = 심사 준비 진행도의 소스 수."""
    s, out = get(SUMMARY), []
    ov, det, rows = s["overview"], s["overview_details"], s["source_coverage"]
    listed = ov["sources_reporting_list"]
    if ov["sources_healthy"] > ov["sources_reporting"]:
        out.append(f"sources_healthy {ov['sources_healthy']} > sources_reporting {ov['sources_reporting']}")
    _eq(out, "sources_reporting vs len(list)", ov["sources_reporting"], len(listed))
    _eq(out, "list vs collector table rows flagged reporting", listed, [r["source"] for r in rows if r["reporting"]])
    _eq(out, "list vs collector table rows not 'inactive'", listed,
        [r["source"] for r in rows if r["status"] != "inactive"])
    _eq(out, "list vs details.sources_reporting", listed, [r["source"] for r in det["sources_reporting"]])
    healthy = [r["source"] for r in det["sources_healthy"]]
    _eq(out, "sources_healthy vs len(details.sources_healthy)", ov["sources_healthy"], len(healthy))
    if not set(healthy) <= set(listed):
        out.append(f"healthy sources not all reporting: {sorted(set(healthy) - set(listed))}")
    _eq(out, "sources_unhealthy vs rows needing attention", ov["sources_unhealthy"],
        sum(1 for r in rows if r["needs_attention"]))
    step = next(x for x in get(READINESS)["steps"] if x["id"] == "sources")
    _eq(out, "readiness sources count vs sources_reporting", step["count"], ov["sources_reporting"])
    return out


def check_i8(get: Fetch) -> list[str]:
    """증적 기록이 있는 통제 수 = 증적 신선도 표의 행 수. 참고 기록은 어디에도 세지 않는다."""
    p, f, out = get(PDCA), get(FRESHNESS), []
    _eq(out, "pdca.controls_with_evidence vs len(freshness.controls)", p["controls_with_evidence"], len(f["controls"]))
    _eq(out, "freshness.integrity.controls_with_records vs rows", f["integrity"]["controls_with_records"],
        len(f["controls"]))
    _eq(out, "sum(freshness.controls[].count) vs integrity.records_with_control",
        sum(c["count"] for c in f["controls"]), f["integrity"]["records_with_control"])
    return out


def check_i11(get: Fetch) -> list[str]:
    """진단 "미조치" = 심사 준비 "미조치 합계" = Do 모달 건수 — 모두 pending_count(목록은 잘려도 건수는 전체)."""
    p, out = get(PDCA), []
    shown = len(p["pending_remediations"])
    if p["pending_truncated"]:
        _eq(out, "truncated list length", shown, PENDING_LIST_CAP)
        if p["pending_count"] <= shown:
            out.append(f"pending_truncated but pending_count {p['pending_count']} <= list {shown}")
    else:
        _eq(out, "pending_count vs list length", p["pending_count"], shown)
        _eq(out, "overdue_count vs overdue rows", p["overdue_count"],
            sum(1 for r in p["pending_remediations"] if r["overdue"]))
    if p["overdue_count"] > p["pending_count"]:
        out.append(f"overdue_count {p['overdue_count']} > pending_count {p['pending_count']}")
    return out


def check_i13(get: Fetch) -> list[str]:
    """모든 증적 기록: 저장된 content_hash == 내용에서 다시 계산한 content_hash."""
    bad = get(FRESHNESS)["integrity"]["hash_mismatches"]
    return [f"content_hash mismatch for evidence records: {bad}"] if bad else []


def check_i14(get: Fetch) -> list[str]:
    """가용성 소스(없으면 보고 소스 전체)가 모두 오래된(stale) 호스트는 온라인으로 세지 않는다. 호스트 수는 대시보드 = 자산 화면."""
    s, a, out = get(SUMMARY), get(ASSETS), []
    ov, rows = s["overview"], s["source_coverage"]
    tracked = {r["source"] for r in rows if r["last_sync_at"]}
    stale = {r["source"] for r in rows if r["is_stale"]}
    listed = s["overview_details"]["total_hosts"]
    for h in [*listed, *a["fleet"]["hosts"], *a["zabbix"]["hosts"]]:
        mine = set(h["sources"]) & tracked
        mine = (mine & {"zabbix", "fleet"}) or mine   # 가용성 소스가 있으면 그것만 본다(metrics.AVAILABILITY_SOURCES)
        if h["status"] == "online" and mine and mine <= stale:
            out.append(f"host {h['hostname']} is online but every availability source is stale: {sorted(mine)}")
    _eq(out, "overview.total_hosts vs host list", ov["total_hosts"], len(listed))
    for field, status in (("online_hosts", "online"), ("offline_hosts", "offline"), ("stale_hosts", "stale")):
        _eq(out, f"overview.{field} vs host list", ov[field], sum(1 for h in listed if h["status"] == status))
    _eq(out, "online + offline + unknown vs total", ov["online_hosts"] + ov["offline_hosts"] + ov["unknown_hosts"],
        ov["total_hosts"])
    hosts = a["hosts"]
    for field, key in (("total_hosts", "total"), ("online_hosts", "online"), ("offline_hosts", "offline"),
                       ("unknown_hosts", "unknown"), ("stale_hosts", "stale")):
        _eq(out, f"overview.{field} vs assets.hosts.{key}", ov[field], hosts[key])
    for key in ("total", "online", "offline", "unknown", "stale"):
        _eq(out, f"assets.hosts.{key} vs pc + server + other", hosts[key],
            sum(hosts["by_kind"][k][key] for k in ("pc", "server", "other")))
    for name, kind in (("fleet", "pc"), ("zabbix", "server")):
        _eq(out, f"assets.{name}.total vs list", a[name]["total"], len(a[name]["hosts"]))
        _eq(out, f"assets.{name} vs hosts.by_kind.{kind}",
            {k: a[name][k] for k in ("total", "online", "offline", "unknown", "stale")}, hosts["by_kind"][kind])
        for status in ("online", "offline"):
            _eq(out, f"assets.{name}.{status} vs list", a[name][status],
                sum(1 for h in a[name]["hosts"] if h["status"] == status))
    return out


def check_rates(get: Fetch) -> list[str]:
    """준비율·취약률은 서버 필드 하나(D-05): 준비율 = 통과 ÷ 전체 점검, 취약률 = (실패 + 경고) ÷ 전체 점검."""
    p, out = get(PDCA), []
    total, sc = p["total_checks"], p["status_counts"]
    _eq(out, "total_checks vs sum(status_counts)", total, sum(sc.values()))
    half_up = (lambda n: int(n / total * 100 + 0.5)) if total else (lambda n: None)
    _eq(out, "readiness_pct", p["readiness_pct"], half_up(sc["pass"]))
    _eq(out, "weakness_pct", p["weakness_pct"], half_up(sc["fail"] + sc["warning"]))
    r = get(READINESS)
    _eq(out, "readiness.done vs steps", r["done"], sum(1 for x in r["steps"] if x["done"]))
    _eq(out, "readiness.total vs steps", r["total"], len(r["steps"]))
    step = {x["id"]: x for x in r["steps"]}
    _eq(out, "readiness gaps count vs evidence-gaps total", step["gaps"]["count"], get(GAPS)["total"])
    _eq(out, "readiness controls count vs total_checks", step["controls"]["count"], total)
    return out


def check_i3(get: Fetch) -> list[str]:
    """Critical/High 취약점 수: 대시보드·콘솔(모든 소스) = 자산 응답의 all = 위험 요약 = 취약점 리포트 = 월간 리포트
    (모두 열린 취약점), Trivy 탭 = 조치 화면 KPI = 그 일부."""
    ov, a, out = get(SUMMARY)["overview"], get(ASSETS), []
    t, rc = a["trivy"], a["trivy"]["remediation_counts"]
    open_all, open_trivy = a["vulns_open"]["all"], a["vulns_open"].get("trivy", {})
    vulns = [v for r in t["rows"] for v in r["vulns"]]
    for sev, field in (("critical", "critical_vulns"), ("high", "high_vulns")):
        _eq(out, f"overview.{field} vs assets.vulns_open.all.{sev}", ov[field], open_all[sev])
        _eq(out, f"assets.trivy.{sev} vs vulns_open.trivy.{sev}", t[sev], open_trivy.get(sev, 0))
        _eq(out, f"assets.trivy.{sev} vs sum(rows[].{sev})", t[sev], sum(r[sev] for r in t["rows"]))
        _eq(out, f"assets.trivy.{sev} vs listed vulns", t[sev], sum(1 for v in vulns if v["severity"] == sev))
        _eq(out, f"remediation_counts.{sev} vs assets.trivy.{sev}", rc[sev], t[sev])
        if t[sev] > ov[field]:
            out.append(f"trivy {sev} {t[sev]} > all-source {sev} {ov[field]}")
    _eq(out, "assets.trivy.total_vulns vs listed vulns", t["total_vulns"], len(vulns))
    _eq(out, "assets.trivy.affected_hosts vs rows", t["affected_hosts"], len(t["rows"]))
    states = ("no_plan", "planned", "overdue", "exception", "exception_expired")
    _eq(out, "remediation_counts.total vs critical + high", rc["total"], rc["critical"] + rc["high"])
    _eq(out, "remediation_counts.total vs sum(states)", rc["total"], sum(rc[s] for s in states))
    high_plus = [v for v in vulns if v["severity"] in ("critical", "high")]
    for s in states:
        _eq(out, f"remediation_counts.{s} vs vulns[].remediation_state", rc[s],
            sum(1 for v in high_plus if v["remediation_state"] == s))
    g, p = get(GAPS), get(PDCA)
    _eq(out, "gaps.vuln_pending vs remediation total - exception", g["gaps"]["vuln_pending"], rc["total"] - rc["exception"])
    if not p["pending_truncated"]:
        _eq(out, "overdue trivy rows vs remediation overdue + exception_expired",
            sum(1 for r in p["pending_remediations"] if r["source"] == "trivy" and r["overdue"]),
            rc["overdue"] + rc["exception_expired"])
    # 리포트 = 화면(N4): 취약점 리포트·월간 리포트의 수는 열린 취약점 — 닫힌 건은 "해결(기간 내)"로만 나온다
    risk, rep, mon = get(RISK), get(REPORT_VULNS), get(REPORT_MONTHLY)["vulnerabilities"]
    summary, hosts = rep["summary"], rep["by_host"]
    for sev in ("critical", "high"):
        _eq(out, f"risk-summary {sev} items vs vulns_open.all.{sev}",
            sum(1 for it in risk["items"] if it["severity"] == sev), open_all[sev])
        _eq(out, f"vulnerability report {sev} vs vulns_open.all.{sev}",
            summary["severity_distribution"].get(sev, 0), open_all[sev])
        _eq(out, f"vulnerability report sum(by_host.{sev}) vs vulns_open.all.{sev}", sum(r[sev] for r in hosts),
            open_all[sev])
        _eq(out, f"monthly report open.{sev} vs vulns_open.all.{sev}", mon["open"][sev], open_all[sev])
    _eq(out, "vulnerability report total vs risk-summary total", summary["total_vulnerabilities"], risk["total"])
    _eq(out, "vulnerability report total vs sum(by_host.total)", summary["total_vulnerabilities"],
        sum(r["total"] for r in hosts))
    _eq(out, "monthly report open.total vs vulnerability report total", mon["open"]["total"],
        summary["total_vulnerabilities"])
    _eq(out, "vulnerability report resolved_in_period vs sum(by_host)", summary["resolved_in_period"],
        sum(r["resolved_in_period"] for r in hosts))
    _eq(out, "monthly report resolved_30d vs vulnerability report resolved_in_period", mon["resolved_30d"],
        summary["resolved_in_period"])
    _eq(out, "monthly report new_30d vs vulnerability report new_in_period", mon["new_30d"], summary["new_in_period"])
    return out


def check_i4(get: Fetch) -> list[str]:
    """미확인 경보 타일(높음 이상) ≤ 전체 미확인 = 분류 화면 "미확인". 분류 화면 건수는 서버 counts."""
    g, al, s, out = get(GAPS), get(ALERTS), get(SUMMARY), []
    rows, counts = al["alerts"], al["counts"]
    if g["gaps"]["untriaged_alerts"] > g["untriaged_alerts_all"]:
        out.append(f"untriaged_alerts {g['gaps']['untriaged_alerts']} > untriaged_alerts_all {g['untriaged_alerts_all']}")
    _eq(out, "alerts.counts.pending vs gaps.untriaged_alerts_all", counts["pending"], g["untriaged_alerts_all"])
    _eq(out, "alerts.total vs rows", al["total"], len(rows))
    _eq(out, "alerts.counts.total vs rows", counts["total"], len(rows))
    for b in ("pending", "reviewing", "resolved"):
        _eq(out, f"alerts.counts.{b} vs rows[].triage_bucket", counts[b], sum(1 for r in rows if r["triage_bucket"] == b))
    _eq(out, "gaps.untriaged_alerts vs pending high+ rows", g["gaps"]["untriaged_alerts"],
        sum(1 for r in rows if r["triage_bucket"] == "pending" and r["severity"] in ("critical", "high")))
    _eq(out, "gaps.reviewing_alerts vs reviewing high+ rows", g["reviewing_alerts"],
        sum(1 for r in rows if r["triage_bucket"] == "reviewing" and r["severity"] in ("critical", "high")))
    listed = s["overview_details"]["alerts_24h"]
    _eq(out, "overview.alerts_24h vs listed", s["overview"]["alerts_24h"], len(listed))
    bad = [r["alert_id"] for r in listed if r["source"] == "code_review" or r["severity"] not in ("critical", "high")]
    if bad:
        out.append(f"alerts_24h lists code review or below-high alerts: {bad[:5]}")
    if s["overview"]["alerts_12h"] > s["overview"]["alerts_24h"]:
        out.append(f"alerts_12h {s['overview']['alerts_12h']} > alerts_24h {s['overview']['alerts_24h']}")
    return out


def check_i6(get: Fetch) -> list[str]:
    """호스트 위험점수 = 그 호스트의 열린 취약점(모든 소스) 위험점수 최댓값 — 모든 표에서 같은 값. admin·security 로 점검."""
    s, a, risk, out = get(SUMMARY), get(ASSETS), get(RISK), []
    best: dict[str, tuple[int, str]] = {}
    n_open: dict[str, int] = {}
    for it in risk["items"]:
        n_open[it["hostname"].lower()] = n_open.get(it["hostname"].lower(), 0) + 1
        if it["hostname"] not in best or it["score"] > best[it["hostname"]][0]:
            best[it["hostname"]] = (it["score"], it["level"])
    tables = (("summary.overview_details.total_hosts", s["overview_details"]["total_hosts"]),
              ("summary.latest_status", s["latest_status"]), ("summary.risk_summary", s["risk_summary"]),
              ("assets.fleet.hosts", a["fleet"]["hosts"]), ("assets.zabbix.hosts", a["zabbix"]["hosts"]),
              ("assets.trivy.rows", a["trivy"]["rows"]))
    for where, rows in tables:
        for r in rows:
            want = best.get(r["hostname"], (0, ""))
            _eq(out, f"{where}[{r['hostname']}] risk vs max(risk-summary items)",
                (r["risk_score"], r["risk_level"]), want)
    for r in s["risk_summary"]:   # 위험점수와 취약점 수가 같은 범위(같은 호스트명 전체)
        _eq(out, f"risk_summary[{r['hostname']}].vuln_count vs open items", r["vuln_count"],
            n_open.get(r["hostname"].lower(), 0))
    for name, d in (("all", risk), ("trivy", get(RISK_TRIVY))):
        cells = [c for row in d["cells"] for c in row]
        _eq(out, f"risk[{name}].total vs items", d["total"], len(d["items"]))
        _eq(out, f"risk[{name}].total vs sum(cells.count)", d["total"], sum(c["count"] for c in cells))
        _eq(out, f"risk[{name}].matrix vs cells", d["matrix"], [[c["count"] for c in row] for row in d["cells"]])
        _eq(out, f"risk[{name}].accepted vs sum(cells.accepted)", d["accepted"], sum(c["accepted"] for c in cells))
        _eq(out, f"risk[{name}].total vs sum(by_level)", d["total"], sum(d["by_level"].values()))
        for c in cells:
            _eq(out, f"risk[{name}] cell {c['impact']}x{c['likelihood']} level", c["level"],
                d["level_by_score"][str(c["score"])])
            if c["accepted"] and not c["within_doa"]:
                out.append(f"risk[{name}] cell {c['impact']}x{c['likelihood']} has accepted items above DoA")
    _eq(out, "risk[trivy].total vs assets.trivy.total_vulns", get(RISK_TRIVY)["total"], a["trivy"]["total_vulns"])
    _eq(out, "risk[all].total vs assets.vulns_open.all.total", risk["total"], a["vulns_open"]["all"]["total"])
    return out


def check_i7(get: Fetch) -> list[str]:
    """"담당자 없음": 심사 준비 진행도 = 그 호스트 목록 = 관리 콘솔 자산·담당자 카드."""
    r, out = get(READINESS), []
    step = next(x for x in r["steps"] if x["id"] == "owners")
    _eq(out, "readiness owners count vs len(hosts_without_owner)", step["count"], len(r["hosts_without_owner"]))
    _eq(out, "readiness owners count vs scope-coverage.assets_without_owner", step["count"],
        get(SCOPE)["assets_without_owner"])
    return out


def _ts(raw: Any) -> datetime | None:
    try:
        dt = datetime.fromisoformat(str(raw or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def check_i9(get: Fetch) -> list[str]:
    """코드 리뷰 미조치는 레포별 최신 스캔의 결함만 — 스캔 기록(최신이 0건이면 0건)을 따른다."""
    g, p, out = get(GAPS), get(PDCA), []
    rows = [r for r in p["pending_remediations"] if r["source"] == "code_review"]
    if not p["pending_truncated"]:
        _eq(out, "gaps.code_review_pending vs pending code_review rows", g["gaps"]["code_review_pending"], len(rows))
    latest: dict[str, tuple[datetime, dict[str, Any]]] = {}
    for e in get(SCANS)["events"]:
        env = e.get("envelope") or {}
        repo, ts = str(env.get("repo") or ""), _ts(env.get("scan_time") or e.get("received_at"))
        if repo and ts is not None and (repo not in latest or ts >= latest[repo][0]):
            latest[repo] = (ts, e)
    for r in rows:
        hit, row_ts = latest.get(r.get("repo") or ""), _ts(r.get("scan_time"))
        if hit is None or row_ts is None or row_ts > hit[0]:
            continue   # 스캔 기록이 없는(옛) 레포 · 기록보다 새 행 — 행의 scan_time 으로 판정한 것(문서화된 한계)
        ids = hit[1].get("finding_ids")
        if (r["check_id"] not in ids) if isinstance(ids, list) else row_ts != hit[0]:
            out.append(f"code review finding {r['check_id']} ({r['repo']}) is pending but not in the repo's latest scan")
    return out


def check_i10(get: Fetch) -> list[str]:
    """감사 로그의 두 건수는 다른 모집단 — 체인 검증(행동 로그)과 통합 이력(출처별 창)이 서로 다른 scope 로 표시된다."""
    v, u, m, out = get(AUDIT_VERIFY), get(UNIFIED_LOGS), get(ACTION_LOG), []
    _eq(out, "verify.scope", v["scope"], "action_audit")
    _eq(out, "unified logs scope", u["scope"], "unified_window")
    _eq(out, "action-audit-log scope", m["scope"], "memory_window")
    if not isinstance(v["count"], int) or v["count"] < 0:
        out.append(f"verify.count is not a row count: {v['count']!r}")
    if v["source"] not in ("db", "memory"):
        out.append(f"verify.source {v['source']!r}")
    if v["full"] and v["source"] != "db":
        out.append("verify.full is true but the chain was not loaded from the db")
    if not v["ok"]:
        out.append(f"audit hash chain broken at {v.get('broken_at')!r}")
    if v["unpersisted"]:
        out.append(f"{v['unpersisted']} audit entries are not persisted yet")
    return out


def check_i15(get: Fetch) -> list[str]:
    """계정 수: 계정 탭 요약 = 계정/권한 리포트의 로컬 계정 구획 = 월간 리포트. 디렉터리 특권 계정 수도 두 리포트가 같다."""
    ov, rep, mon, out = get(ACCOUNTS), get(REPORT_ACCOUNTS), get(REPORT_MONTHLY)["identity"], []
    tab, counts, summary = ov["summary"], ov["counts"], rep["summary"]
    for field, key in (("local_accounts", "accounts"), ("local_privileged", "privileged")):
        _eq(out, f"account report {field} vs accounts tab {key}", summary[field], tab[key])
        _eq(out, f"monthly report {field} vs accounts tab {key}", mon[field], tab[key])
    _eq(out, "account report local rows vs accounts tab accounts", len(rep["local_accounts"]), tab["accounts"])
    _eq(out, "account report local_findings vs accounts tab counts", summary["local_findings"], counts)
    for kind, n in counts.items():
        _eq(out, f"monthly report local_{kind} vs accounts tab counts.{kind}", mon[f"local_{kind}"], n)
        _eq(out, f"account report rows flagged {kind} vs accounts tab counts.{kind}",
            sum(1 for a in rep["local_accounts"] if kind in a["findings"]), n)
    _eq(out, "account report directory rows vs directory_accounts", len(rep["accounts"]), summary["directory_accounts"])
    _eq(out, "account report directory_privileged_accounts vs rows", summary["directory_privileged_accounts"],
        sum(1 for a in rep["accounts"] if a["is_privileged"]))
    for field in ("directory_accounts", "directory_privileged_accounts"):
        _eq(out, f"monthly report {field} vs account report", mon[field], summary[field])
    return out


def check_i16(get: Fetch) -> list[str]:
    """취약점 식별 안정 — 같은 취약점이 스캔마다 새 행으로 들어오고 있지 않다(Trivy).

    숫자(열린 수 · 신규 · 해결)는 건 단위(호스트 · CVE · 패키지)라 흔들려도 맞지만, 흔들리면 행이 스캔마다 쌓이고
    설치 위치 목록이 매번 바뀐다. 원인은 대개 스캔 범위(컨테이너 저장소 · /proc 포함)나 스캔마다 다른 호스트명이다.
    """
    row = next((r for r in get(SUMMARY)["source_coverage"] if r.get("source") == "trivy"), None)
    churn = (row or {}).get("identity_churn") or {}
    if churn.get("suspected"):
        return [f"trivy: {churn.get('superseded_rows')} rows closed in the period were not fixes but the same finding "
                f"re-ingested under a new row (open findings: {churn.get('open_findings')}) — check the scan scope "
                "(--skip-dirs for container storage) and that every scan sends the same hostname"]
    return []


def _walk_times(node: Any, path: str, out: list[str]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str) and v and TIME_KEY.search(k) and not TIME_VALUE.match(v):
                out.append(f"{path}.{k} = {v!r} is not UTC ISO8601 'Z' (or a plain date)")
            else:
                _walk_times(v, f"{path}.{k}", out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk_times(v, f"{path}[{i}]", out)


def check_i12(get: Fetch) -> list[str]:
    """지표 응답의 모든 시각 필드(*_at · *_until · *_time · *_date · generated_at)는 UTC ISO8601 Z(날짜만인 값은 날짜 그대로)."""
    out: list[str] = []
    for path in TIME_CHECKED:
        found: list[str] = []
        _walk_times(get(path), path, found)
        out += found[:5]   # 같은 응답의 같은 문제를 수백 줄 쏟지 않는다
    return out


# (불변식 id, 검사 함수)
CHECKS: tuple[tuple[str, Callable[[Fetch], list[str]]], ...] = (
    ("I1", check_i1), ("I2", check_i2), ("I3", check_i3), ("I4", check_i4), ("I5", check_i5), ("I6", check_i6),
    ("I7", check_i7), ("I8", check_i8), ("I9", check_i9), ("I10", check_i10), ("I11", check_i11),
    ("I12", check_i12), ("I13", check_i13), ("I14", check_i14), ("I15", check_i15), ("I16", check_i16),
    ("D-05", check_rates),
)


def check_all(fetch: Fetch, only: tuple[str, ...] | None = None) -> list[Violation]:
    """등록된 불변식을 모두(또는 ``only`` 의 id 만) 검사한다. 응답에 필드가 없으면 그것도 위반으로 보고한다."""
    cache: dict[str, Any] = {}

    def get(path: str) -> Any:
        if path not in cache:
            cache[path] = fetch(path)
        return cache[path]

    violations: list[Violation] = []
    for name, check in CHECKS:
        if only is not None and name not in only:
            continue
        try:
            violations += [Violation(name, m) for m in check(get)]
        except (KeyError, TypeError, StopIteration) as exc:
            violations.append(Violation(name, f"response is missing an expected field: {exc!r}"))
    return violations


# ── 운영 인스턴스 점검(읽기 전용) — 로그인 POST 한 번, 나머지는 GET ──────────────────────────────
class CheckerError(Exception):
    """접속·로그인·응답 읽기 실패(종료 코드 2)."""


def http_fetcher(base_url: str, username: str = "", password: str = "", timeout: float = 30.0) -> Fetch:
    """표준 라이브러리만으로 만든 fetch — username 이 있으면 /auth/login 으로 세션 쿠키를 받는다."""
    import json
    import urllib.error
    import urllib.request
    from http.cookiejar import CookieJar

    base = base_url.rstrip("/")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def _open(req: urllib.request.Request) -> Any:
        try:
            with opener.open(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise CheckerError(f"{req.get_method()} {req.full_url}: HTTP {exc.code}") from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise CheckerError(f"{req.get_method()} {req.full_url}: {exc}") from exc

    if username:
        _open(urllib.request.Request(   # noqa: S310 — 운영자가 준 base URL
            f"{base}/auth/login", data=json.dumps({"username": username, "password": password}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": base}, method="POST"))

    def fetch(path: str) -> Any:
        return _open(urllib.request.Request(f"{base}{path}", method="GET"))   # noqa: S310

    return fetch


def run(fetch: Fetch, only: tuple[str, ...] | None = None, out: Any = None) -> int:
    """불변식을 돌려 한 줄씩 출력한다 — 위반마다 "VIOLATION <id>: <무엇이 다른가: 값 != 값>", 없으면 OK 한 줄."""
    out = out or sys.stdout
    try:
        violations = check_all(fetch, only)
    except CheckerError as exc:
        print(f"ERROR could not read the instance: {exc}", file=out)
        return 2
    for v in violations:
        print(f"VIOLATION {v}", file=out)
    if violations:
        return 1
    names = [name for name, _ in CHECKS if only is None or name in only]
    print(f"OK {len(names)} invariants consistent ({' '.join(names)})", file=out)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    import argparse
    import os

    ap = argparse.ArgumentParser(prog="mori-consistency-check",
                                 description="MORI SOC 화면 간 숫자 불변식을 실행 중인 인스턴스에서 점검한다(읽기 전용).")
    ap.add_argument("--base-url", default=os.getenv("MORI_BASE_URL", "http://localhost:8000"))
    ap.add_argument("--user", default=os.getenv("MORI_CHECK_USER", ""),
                    help="admin 또는 security 계정(위험 · 증적 응답을 읽는다). 인증을 끈 인스턴스면 비워 둔다")
    ap.add_argument("--only", default="", help="쉼표로 구분한 불변식 id (예: I1,I3)")
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args(argv)
    only = tuple(x.strip() for x in args.only.split(",") if x.strip()) or None
    try:
        fetch = http_fetcher(args.base_url, args.user, os.getenv("MORI_CHECK_PASSWORD", ""), args.timeout)
    except CheckerError as exc:
        print(f"ERROR could not reach or log in to {args.base_url}: {exc}")
        return 2
    return run(fetch, only)


__all__ = ["CHECKS", "CheckerError", "Violation", "check_all", "http_fetcher", "main", "run"]


if __name__ == "__main__":
    sys.exit(main())
