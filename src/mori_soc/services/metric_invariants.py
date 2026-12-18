"""화면 간 숫자 불변식 검사 — 받아 온 JSON 응답만 보는 순수 함수(docs/METRICS_MAP.md §3).

``check_all(fetch)`` 에 ``fetch(path) -> 파싱된 JSON`` 을 주면 위반 목록을 돌려준다(빈 목록 = 통과).
테스트는 TestClient 로, 운영 점검 스크립트는 실제 인스턴스의 HTTP 로 같은 검사를 돌린다.
검사를 늘릴 때: ``check_<이름>(get)`` 함수를 쓰고 ``CHECKS`` 에 등록한다(``get(path)`` 는 요청당 한 번만 받는다).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

SUMMARY = "/dashboard/summary"
GAPS = "/dashboard/evidence-gaps"
PDCA = "/compliance/pdca"
READINESS = "/onboarding/readiness"
FRESHNESS = "/controls/evidence-freshness"
ASSETS = "/assets"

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
    """보고 소스가 모두 오래된(stale) 호스트는 온라인으로 세지 않는다. 호스트 수는 대시보드 = 자산 화면."""
    s, a, out = get(SUMMARY), get(ASSETS), []
    ov, rows = s["overview"], s["source_coverage"]
    tracked = {r["source"] for r in rows if r["last_sync_at"]}
    stale = {r["source"] for r in rows if r["is_stale"]}
    listed = s["overview_details"]["total_hosts"]
    for h in [*listed, *a["fleet"]["hosts"], *a["zabbix"]["hosts"]]:
        mine = set(h["sources"]) & tracked
        if h["status"] == "online" and mine and mine <= stale:
            out.append(f"host {h['hostname']} is online but every reporting source is stale: {sorted(mine)}")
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


# (불변식 id, 검사 함수) — part 2 가 I3·I4·I6·I7·I9·I10·I12 를 여기에 붙인다.
CHECKS: tuple[tuple[str, Callable[[Fetch], list[str]]], ...] = (
    ("I1", check_i1), ("I2", check_i2), ("I5", check_i5), ("I8", check_i8), ("I11", check_i11),
    ("I13", check_i13), ("I14", check_i14), ("D-05", check_rates),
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


__all__ = ["CHECKS", "Violation", "check_all"]
