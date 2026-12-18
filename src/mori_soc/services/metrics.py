"""지표 단일 출처 — 화면에 나오는 모든 건수는 여기서 한 번만 계산한다(docs/METRICS_MAP.md §4).

``build_metric_snapshot(store, ...)`` 가 요청 하나에 대한 ``MetricSnapshot`` 을 만든다. 스냅샷은 입력
(store · 운영 상태 dict)을 들고 있고, 도메인(``sources`` · ``hosts`` · ``evidence`` · ``pdca`` · ``gaps`` …)은
처음 읽을 때 한 번 계산해 둔다 — 라우트마다 필요한 도메인만 값을 치른다. 페이로드 빌더·라우트는 이
객체의 필드만 읽고, JS 는 그 필드를 표시만 한다. 화면 간 등식은 tests/test_metric_invariants.py 가 잠근다.

도메인을 늘릴 때: 입력이 더 필요하면 ``MetricSnapshot`` 에 기본값 있는 필드와 ``build_metric_snapshot`` 의
키워드 인자를 추가하고, ``cached_property`` 도메인 하나를 붙인다(호출자는 바뀌지 않는다). 정의 문장은
``DEFINITIONS`` 에 — ``ui.metric.<이름>`` 키로 두 페이지 i18n 사전에 실려 툴팁이 된다(api/_ui_kit.py).
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import cached_property
from typing import Any

from mori_soc.services.evidence import content_hash, is_reference_record
from mori_soc.services.scan_diff import SUPERSEDED, latest_scan_findings

# ── 정의(툴팁) — 지표 이름 → 한 줄 정의. 숫자를 읽는 법까지 적는다 ─────────────────────────────────
DEFINITIONS: dict[str, dict[str, str]] = {
    "sources_reporting": {
        "ko": "수집 기록(동기화 이력)이 있거나 호스트를 1대 이상 보고한 소스 수. 오류·오래됨 소스도 포함하고, 한 번도 돌지 않은 미설정 소스만 뺍니다. 진단 창 수집기 표에서 '미설정'이 아닌 행과 같습니다.",
        "en": "Sources that have a sync record or report at least one host. Includes failing and stale sources; only never-run (not configured) sources are left out. Same rows as the diagnostics collector table minus 'Not configured'.",
    },
    "sources_healthy": {
        "ko": "보고 중인 소스 가운데 최근 동기화가 성공(또는 수집 중)이고 소스별 기준 시간(SLA) 안에 성공한 수집기 수. 보고 중인 소스 수를 넘지 않습니다.",
        "en": "Reporting sources whose latest sync succeeded (or is running) and whose last success is within the per-source SLA. Never more than the reporting count.",
    },
    "sources_unhealthy": {
        "ko": "오류이거나 기준 시간(SLA)보다 오래된 수집기 수. 1 이상이면 진단 단추에 점이 찍힙니다.",
        "en": "Collectors that are failing or older than their SLA. One or more puts a dot on the diagnostics button.",
    },
    "ingested_records": {
        "ko": "지금 불러와 화면 계산에 쓰는 레코드 수(경보 + 취약점 + 질의 결과 + 관측). 누적 수집량이 아닙니다 — 경보는 미해결이거나 조회 창(MORI_ALERT_WINDOW_DAYS, 기본 90일) 안의 것만 불러오므로 오래된 경보가 해결되면 줄어듭니다.",
        "en": "Records currently loaded for on-screen calculations (alerts + vulnerabilities + query results + observations). Not a cumulative total: only unresolved alerts or alerts inside the load window (MORI_ALERT_WINDOW_DAYS, default 90 days) are loaded, so the number drops as old alerts are resolved.",
    },
    "hosts_total": {
        "ko": "수집된 호스트 수. 같은 호스트명은 1대로 셉니다(가장 최근에 확인된 기록 기준). PC + 서버 + 기타(이미지 스캔 대상 등)의 합입니다.",
        "en": "Collected hosts. Hosts sharing a hostname count once (most recently seen record). Equals PCs + servers + others (e.g. image scan targets).",
    },
    "hosts_online": {
        "ko": "상태가 온라인인 호스트 수. 그 호스트를 보고하는 수집 소스가 모두 기준 시간(SLA)보다 오래됐으면 온라인으로 세지 않고 '오래된 데이터'로 셉니다.",
        "en": "Hosts whose status is online. A host whose every reporting source is older than its SLA is counted as 'Stale data', not online.",
    },
    "hosts_offline": {
        "ko": "수집기가 오프라인으로 보고한 호스트 수.",
        "en": "Hosts the collector reports as offline.",
    },
    "hosts_unknown": {
        "ko": "현재 상태를 모르는 호스트 수(알 수 없음 + 오래된 데이터). 온라인 + 오프라인 + 이 값 = 전체 호스트.",
        "en": "Hosts whose current state is not known (unknown + stale data). Online + offline + this = total hosts.",
    },
    "hosts_stale": {
        "ko": "'알 수 없음' 가운데 데이터가 오래된 호스트 수 — 수집 소스가 기준 시간보다 오래됐거나 마지막 점검 결과가 오래된 경우.",
        "en": "The part of 'unknown' whose data is stale: the reporting source is past its SLA or the last check result is old.",
    },
    "gaps_total": {
        "ko": "작업 큐 6종의 합: 조치 안 된 Critical/High + 미트리아지 경보 + 미조치 코드 리뷰 + 미조치 통제 + 미매핑 자산 + 접속기록 미수집 서버. '조치 기한 초과'(미조치의 일부)와 '예외 만료 임박'(아직 공백 아님)은 합계에 넣지 않습니다. 심사 준비의 '미조치 합계'에 미매핑 자산·접속기록 미수집 서버를 더한 값입니다.",
        "en": "Sum of six work-queue tiles: unremediated Critical/High + untriaged alerts + pending code review + pending controls + unmapped assets + servers without an access-record source. 'Remediation overdue' (a subset of pending) and 'Exceptions expiring' (not a gap yet) are not in the total. Equals the readiness 'Total pending' plus unmapped assets and servers without an access-record source.",
    },
    "gaps_overdue": {
        "ko": "미조치 항목 가운데 조치 기한이 지난 건수. 미조치의 일부라 증적 공백 합계에 다시 더하지 않습니다.",
        "en": "Pending items whose remediation due date has passed. A subset of pending, so it is not added to the evidence-gap total again.",
    },
    "exceptions_expiring_7d": {
        "ko": "아직 열려 있는 취약점 가운데 7일 안에 조치 예외가 끝나는 건수. 아직 공백이 아니라 예고이므로 합계에 넣지 않습니다.",
        "en": "Open vulnerabilities whose remediation exception ends within 7 days. A heads-up, not a gap yet, so it is not in the total.",
    },
    "pending_total": {
        "ko": "미조치 합계 = 통제 점검(실패·경고) + Trivy Critical/High(유효한 예외 제외) + 높음 이상 경보(최근 7일) + 코드 리뷰(높음 이상·최신 스캔). 목록은 500건까지만 보이지만 이 숫자는 전체입니다.",
        "en": "Total pending = control checks (fail/warning) + Trivy Critical/High (active exceptions excluded) + high+ alerts (last 7 days) + code review (high+, latest scan). The list shows up to 500 rows; this number is the full count.",
    },
    "readiness_pct": {
        "ko": "준비율 = 통과 점검 ÷ 전체 점검(해당 없음·미점검 포함), 정수 반올림. 점검한 항목만 본 비율은 아래 '점검한 항목만 보면'에 따로 나옵니다.",
        "en": "Readiness = passed checks ÷ all checks (including N/A and not checked), rounded. The rate over checked items only is shown separately as 'of checked items'.",
    },
    "pass_rate_checked": {
        "ko": "점검한 항목만 본 통과율 = 통과 ÷ (전체 − 미점검 − 해당 없음), 소수 1자리.",
        "en": "Pass rate over checked items only = passed ÷ (all − not checked − N/A), one decimal.",
    },
    "weakness_pct": {
        "ko": "취약률 = (실패 + 경고) ÷ 전체 점검, 정수 반올림. 30% 이상이면 위험 색입니다.",
        "en": "Weakness rate = (failed + warning) ÷ all checks, rounded. 30% or more is shown in the danger tone.",
    },
    "controls_with_evidence_records": {
        "ko": "증적 기록이 1건 이상 있는 통제 수. 참고 기록(증적 소스가 없는 통제의 자동 스냅샷 등)은 세지 않습니다. 증적 신선도 표의 행 수와 같습니다.",
        "en": "Controls with at least one evidence record. Reference records (e.g. auto snapshots on controls without an evidence source) are not counted. Same as the number of rows in the evidence freshness table.",
    },
    "evidence_records_total": {
        "ko": "증적 기록 수(참고 기록 제외).",
        "en": "Evidence records (reference records excluded).",
    },
    "evidence_reference_total": {
        "ko": "참고 기록 수 — 보관은 하지만 증적으로 세지 않는 기록.",
        "en": "Reference records: kept on file but not counted as evidence.",
    },
    "evidence_new_in_month": {
        "ko": "그 달에 생성된 증적 기록 수(참고 기록 제외).",
        "en": "Evidence records created in that month (reference records excluded).",
    },
    "coverage": {
        "ko": "커버리지 = 검토 완료 통제 가운데 표시된 소스 집합으로 증적 소스가 지정된 통제 ÷ 전체 통제. 초안 통제는 소스가 적혀 있어도 세지 않습니다. 증적 기록이 실제로 있는지는 증적 신선도 표에서 봅니다.",
        "en": "Coverage = reviewed controls with an evidence source from the listed set ÷ all controls. Draft controls are not counted even if a source is written. Whether evidence records actually exist is shown in the evidence freshness table.",
    },
    "readiness_steps": {
        "ko": "심사 준비 5단계: 보고 중인 소스 1개 이상 · 담당자 없는 서버·PC 0대 · 통제 점검 결과 1건 이상 · 증적 공백 0 · 공백 0이면서 점검 실패·경고 0.",
        "en": "Five readiness steps: at least one reporting source · no server/PC without an owner · at least one control check result · zero evidence gaps · zero gaps and no failed/warning checks.",
    },
}

# 작업 큐 타일 순서와 합계 포함 여부 — 합계(gaps_total)는 in_total 타일만 더한다.
GAP_TILES: tuple[tuple[str, bool], ...] = (
    ("vuln_pending", True), ("exceptions_expiring", False), ("untriaged_alerts", True),
    ("code_review_pending", True), ("overdue", False), ("unmapped_assets", True),
    ("access_uncovered", True), ("control_pending", True),
)

# ── 소스별 stale 판단 기준 (docs/collection-standards.md) ────────────────────────────────────────
SOURCE_STALE_THRESHOLDS: dict[str, int | None] = {
    "zabbix": 300,       # 5분 (서버: 30초 주기)
    "fleet": 864000,     # 10일 (PC: 하루 1회 수집)
    "wazuh": 600,        # 10분
    "trivy": 604800,     # 7일
    "ldap": 28800,       # 8시간
    "host_log": 600,     # 10분 (기본)
    "code_review": None,  # 푸시형·이벤트 기반(스캔할 때만 보낸다) — SLA 없음(B14)
}
DEFAULT_STALE_THRESHOLD = 600  # 기준표에 없는 소스는 10분
_DEFAULT_SOURCES = ("fleet", "wazuh", "zabbix", "trivy", "host_log")
_CHECK_STATUSES = ("pass", "fail", "warning", "not_applicable", "not_checked")


def iso_z(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def pct_int(part: int, whole: int) -> int | None:
    """정수 % (0.5 는 올림 — 화면이 예전에 쓰던 Math.round 와 같은 값). 분모 0 이면 None."""
    return int(part / whole * 100 + 0.5) if whole > 0 else None


def counts_as_evidence(rec: Mapping[str, Any]) -> bool:
    """증적 개수·신선도·월별 변경·번들·온보딩에 세는 기록인가 — 참고 기록(재분류)은 제외."""
    return not is_reference_record(rec)  # type: ignore[arg-type]


def is_scan_artifact(hostname: str) -> bool:
    """호스트명이 '실제 호스트'가 아니라 **스캔 대상 아티팩트**(예: Trivy 이미지 alpine:3.19)인가.

    휴리스틱: 'name:tag' 형태(콜론 뒤가 포트 숫자가 아님). 'host:8080' 같은 host:port 는 아티팩트 아님.
    """
    name = str(hostname or "").strip()
    if ":" not in name:
        return False
    return not name.rsplit(":", 1)[1].isdigit()


# ── 수집 소스 ────────────────────────────────────────────────────────────────────────────────────
def hosts_by_source(store: Any) -> dict[str, set[str]]:
    """소스 → 그 소스 alias 가 있는 등록 호스트의 host_id 집합(고아 alias 제외). 소스·대사 공용."""
    known = {h.host_id for h in store.hosts}
    out: dict[str, set[str]] = {}
    for alias in store.host_aliases:
        if alias.host_id in known:
            out.setdefault(alias.source, set()).add(alias.host_id)
    return out


def source_rows(store: Any, now: datetime | None = None) -> list[dict[str, Any]]:
    """소스별 수집 상태 행 — 기본 5소스 ∪ alias 소스 ∪ 동기화 이력이 있는 소스.

    status: 동기화 이력이 있으면 그 상태, 없는데 호스트가 있으면 "unknown", 둘 다 없으면 "inactive"(미설정).
    reporting(보고 중) = status 가 inactive 가 아님 — 카드 숫자·목록·진단 표가 이 한 필드를 본다.
    host_count 는 같은 호스트명을 1대로 센다(같은 호스트가 host_id 를 둘 가질 수 있다).
    """
    now = now or datetime.now(tz=timezone.utc)
    names = {h.host_id: h.hostname.lower() for h in store.hosts}
    by_source = hosts_by_source(store)
    sync_map = {item.source: item for item in store.source_syncs}
    ordered = list(dict.fromkeys([*_DEFAULT_SOURCES, *by_source, *sync_map]))
    rows: list[dict[str, Any]] = []
    for source in ordered:
        hostnames = {names[h] for h in by_source.get(source, ())}
        sync = sync_map.get(source)
        threshold = SOURCE_STALE_THRESHOLDS.get(source, DEFAULT_STALE_THRESHOLD)
        lag = int((now - sync.last_success_at).total_seconds()) if sync and sync.last_success_at else None
        if sync is None or threshold is None:
            is_stale = False   # 미설정(B13) · SLA 없는 이벤트형 소스(B14)
        elif lag is not None:
            is_stale = lag > threshold
        else:
            is_stale = True    # 기록은 있는데 성공이 한 번도 없음
        status = sync.status if sync else ("unknown" if hostnames else "inactive")
        rows.append({
            "source": source,
            "host_count": len(hostnames),
            "scan_artifacts": sum(1 for h in hostnames if is_scan_artifact(h)),
            "status": status,
            "reporting": status != "inactive",
            "is_stale": is_stale,
            "needs_attention": is_stale or any(w in str(status).lower() for w in ("error", "fail")),
            "stale_threshold_seconds": threshold,
            "lag_seconds": lag,
            "last_sync_at": iso_z(sync.last_sync_at) if sync else None,
            "last_success_at": iso_z(sync.last_success_at) if sync else None,
            "last_error_at": iso_z(sync.last_error_at) if sync else None,
            "last_error_message": getattr(sync, "last_error_message", None) if sync else None,   # B22
            "message": sync.message if sync else None,
            "records_collected": sync.records_collected if sync else 0,
            "envelopes_normalized": sync.envelopes_normalized if sync else 0,
            "entities_saved": sync.entities_saved if sync else 0,
        })
    return rows


def reporting_sources(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """"보고 중인 소스" — DEFINITIONS["sources_reporting"]."""
    return [r for r in rows if r["status"] != "inactive" or r["host_count"] > 0]


def healthy_sources(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """"정상 수집기" — DEFINITIONS["sources_healthy"]. 보고 중인 소스의 부분집합."""
    return [r for r in reporting_sources(rows) if r["status"] in ("success", "running") and not r.get("is_stale")]


@dataclass(frozen=True)
class SourceMetrics:
    rows: list[dict[str, Any]]
    reporting: list[dict[str, Any]]
    healthy: list[dict[str, Any]]
    unhealthy: int
    ingested: dict[str, Any]   # {alerts, vulnerabilities, query_results, observations, total, alert_window_days}


# ── 호스트 ───────────────────────────────────────────────────────────────────────────────────────
_CANONICAL_PREFIXES = ("server-", "pc-", "neutral-")
HOST_KINDS = ("pc", "server", "other")


def effective_host_status(store: Any, rows: list[dict[str, Any]] | None = None,
                          now: datetime | None = None) -> dict[str, str]:
    """host_id → 화면에 쓰는 상태. 수집기가 준 status 그대로이되, 온라인인데 그 호스트를 보고하는
    소스(동기화 이력이 있는 것)가 **모두** 오래됐으면 "stale" — 지금도 온라인인지 모른다(I14)."""
    rows = rows if rows is not None else source_rows(store, now)
    tracked = {r["source"] for r in rows if r["last_sync_at"] is not None}
    stale = {r["source"] for r in rows if r["is_stale"]}
    sources: dict[str, set[str]] = {}
    for src, ids in hosts_by_source(store).items():
        if src in tracked:
            for hid in ids:
                sources.setdefault(hid, set()).add(src)
    out: dict[str, str] = {}
    for h in store.hosts:
        mine = sources.get(h.host_id)
        out[h.host_id] = "stale" if (h.status == "online" and mine and mine <= stale) else h.status
    return out


def canonical_hosts(store: Any) -> list[Any]:
    """같은 호스트명(대소문자 무시)은 1대로 — last_seen_at 이 가장 최근인 행, 같으면 접두(server-/pc-) host_id."""
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    best: dict[str, Any] = {}
    for h in store.hosts:
        key = h.hostname.lower()
        cur = best.get(key)
        if cur is None:
            best[key] = h
            continue
        ts, cur_ts = h.last_seen_at or epoch, cur.last_seen_at or epoch
        if ts > cur_ts or (ts == cur_ts and h.host_id.startswith(_CANONICAL_PREFIXES)):
            best[key] = h
    return list(best.values())


def host_kind(host_id: str, by_source: Mapping[str, set[str]]) -> str:
    """호스트 1대는 한 종류에만: Zabbix 가 보고하면 서버, 아니면 Fleet 이 보고하면 PC, 둘 다 아니면 host_id 접두."""
    if host_id in by_source.get("zabbix", ()):
        return "server"
    if host_id in by_source.get("fleet", ()):
        return "pc"
    if host_id.startswith("server-"):
        return "server"
    return "pc" if host_id.startswith("pc-") else "other"


def hosts_without_owner(store: Any, owners: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """담당자가 없는 수집 자산(스캔 대상 이미지 제외) 호스트명 — 등록 자산이 아니라 수집된 전체 기준(B8)."""
    out = set()
    for h in store.hosts:
        name = str(h.hostname or h.host_id or "")
        if not name or is_scan_artifact(name):
            continue
        if not str((owners.get(name) or {}).get("owner") or "").strip():
            out.add(name)
    return sorted(out)


def _status_counts(statuses: Iterable[str]) -> dict[str, int]:
    c = {"total": 0, "online": 0, "offline": 0, "unknown": 0, "stale": 0}
    for s in statuses:
        c["total"] += 1
        if s in ("online", "offline"):
            c[s] += 1
        else:
            c["unknown"] += 1          # 알 수 없음 ⊇ 오래된 데이터 — online + offline + unknown = total
            c["stale"] += s == "stale"
    return c


@dataclass(frozen=True)
class HostMetrics:
    canonical: list[Any]                 # 호스트명 dedup 된 Host 목록 — 모든 호스트 수의 모집단
    status_of: dict[str, str]            # host_id → effective_host_status (dedup 안 된 전체)
    kind_of: dict[str, str]              # canonical host_id → pc | server | other
    sources_of: dict[str, list[str]]     # host_id → 그 호스트를 보고하는 소스(정렬)
    counts: dict[str, int]               # {total, online, offline, unknown, stale}
    by_kind: dict[str, dict[str, int]]   # kind → 같은 모양
    without_owner: list[str]
    assets_total: int                    # 스캔 대상 이미지를 뺀 수집 자산 수

    def of_kind(self, kind: str) -> list[Any]:
        return [h for h in self.canonical if self.kind_of[h.host_id] == kind]


# ── 자산 대사 ────────────────────────────────────────────────────────────────────────────────────
def asset_name_keys(store: Any) -> set[str]:
    """자산을 가리키는 이름들(호스트명·host_id·소스 별칭, 소문자) — 계정 수집 호스트↔자산 대사용(B16)."""
    keys = {str(h.hostname).strip().lower() for h in store.hosts if h.hostname}
    keys |= {str(h.host_id).strip().lower() for h in store.hosts}
    all_ids = {h.host_id for h in store.hosts}
    keys |= {str(a.alias_value).strip().lower() for a in store.host_aliases if a.host_id in all_ids and a.alias_value}
    return keys


def access_record_coverage_sets(server_ids: set[str], log_source_ids: set[str]) -> tuple[set[str], set[str]]:
    """(접속기록 소스가 붙은 서버, 안 붙은 서버) — 접속기록 커버리지 대사의 순수 로직.

    raw 로그를 들지 않고 자산 인벤토리 × 로그 소스만으로 '어느 서버가 접속기록을 안 남기나'를
    가려낸다(안전조치 제8조 / ISMS-P 2.9.4).
    """
    s = set(server_ids)
    ls = set(log_source_ids)
    return s & ls, s - ls


@dataclass(frozen=True)
class ReconciliationMetrics:
    by_source: dict[str, set[str]]
    all_host_ids: set[str]
    covered: set[str]              # 소스가 하나라도 붙은 host_id
    no_source: set[str]            # 어떤 소스에도 매핑 안 된 host_id
    account_unmapped: list[str]    # 자산과 이름이 안 맞는 계정 수집 호스트 키
    server_ids: set[str]
    access_covered: set[str]
    access_uncovered: set[str]     # 접속기록 소스(Wazuh·Loki·호스트 로그)가 없는 서버

    @property
    def unmapped_assets(self) -> int:
        return len(self.no_source) + len(self.account_unmapped)


# ── 증적 ─────────────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class EvidenceMetrics:
    records: list[dict[str, Any]]                    # 참고 기록을 뺀 증적 기록
    reference_total: int
    by_control: dict[str, list[dict[str, Any]]]      # 통제 id 가 있는 증적 기록
    hash_mismatches: list[str]                       # 저장된 content_hash ≠ 다시 계산한 값인 기록 id(참고 기록 포함)

    @property
    def controls_with_records(self) -> int:
        return len(self.by_control)

    def integrity(self) -> dict[str, Any]:
        return {"records": len(self.records), "reference_records": self.reference_total,
                "records_with_control": sum(len(v) for v in self.by_control.values()),
                "controls_with_records": self.controls_with_records, "hash_mismatches": self.hash_mismatches}


# ── PDCA ─────────────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class PdcaMetrics:
    total_checks: int
    status_counts: dict[str, int]
    pass_rate: float                 # DEFINITIONS["pass_rate_checked"]
    readiness_pct: int | None        # 점검이 없으면 None(0% 가 아니다)
    weakness_pct: int | None
    status_pct: dict[str, float]
    pending: list[dict[str, Any]]    # 전체(잘리지 않은) 미조치 행 — 기한 초과 우선
    pending_sources: dict[str, int]
    phases: dict[str, int]           # plan / do / check / act

    @property
    def pending_count(self) -> int:
        return len(self.pending)

    @property
    def overdue_count(self) -> int:
        return sum(1 for p in self.pending if p["overdue"])


@dataclass(frozen=True)
class GapMetrics:
    gaps: dict[str, int]             # GAP_TILES 8종
    total: int                       # in_total 6종의 합
    untriaged_alerts_all: int        # 최근 7일 운영 경보 중 미확인(pending) 전체 — 타일 부제
    pending_total: int               # 심사 준비 "미조치 합계"

    @property
    def tiles(self) -> list[dict[str, Any]]:
        return [{"key": k, "count": self.gaps[k], "in_total": in_total} for k, in_total in GAP_TILES]


def _parse_dt(raw: Any) -> datetime | None:
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def category_rows(catalog: Mapping[str, Any], checks: Iterable[Any]) -> list[dict[str, Any]]:
    """카탈로그 통제를 유니버스로 섹션별 통제 수 — 통제 1개 = 대표 상태 1건(실패 > 경고 > 통과 > 미적용 > 미점검)."""
    statuses: dict[str, list[str]] = {}
    for c in checks:
        statuses.setdefault(c.control_id, []).append(c.status)

    def _agg(sts: list[str]) -> str:
        return next((s for s in ("fail", "warning", "pass", "not_applicable") if s in sts), "not_checked")

    by_cat: dict[str, dict[str, int]] = {}
    fw: dict[str, str] = {}
    dom: dict[str, str] = {}
    for cc in catalog.get("controls", []):
        cid = str(cc.get("id", ""))
        sec = cc.get("section") or cc.get("domain") or (cid.rsplit(".", 1)[0] if "." in cid else cid)
        fw.setdefault(sec, cc.get("framework", ""))
        dom.setdefault(sec, cc.get("domain") or sec)
        bucket = by_cat.setdefault(sec, {**dict.fromkeys(_CHECK_STATUSES, 0), "total": 0})
        bucket[_agg(statuses.get(cid, []))] += 1
        bucket["total"] += 1

    def _key(cat: str) -> tuple[int, list[tuple[int, Any]]]:
        # 프레임워크(ISMS-P 먼저) → 섹션 번호 자연 정렬 ("2.5"가 "2.10"보다 앞)
        head = cat.split(" ", 1)[0]
        return (0 if fw.get(cat, "") == "isms-p" else 1,
                [(0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"[.\-]", head)])

    return [{"category": cat, "framework": fw.get(cat, ""), "domain": dom.get(cat, cat), **by_cat[cat]}
            for cat in sorted(by_cat, key=_key)]


# ── 스냅샷 ───────────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class MetricSnapshot:
    """요청 하나의 지표 스냅샷. 입력은 필드, 지표는 도메인 속성(처음 읽을 때 한 번 계산)."""

    store: Any
    now: datetime
    vuln_actions: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    alert_triage: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    asset_owners: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    control_evidence: Mapping[str, dict[str, Any]] = field(default_factory=dict)
    account_hosts: tuple[str, ...] = ()
    catalog: Mapping[str, Any] | Callable[[], Mapping[str, Any]] | None = None
    settings: Mapping[str, Any] = field(default_factory=dict)
    alert_window_days: int | None = None   # 경보를 DB 에서 창으로 잘라 불러왔으면 그 일수

    @cached_property
    def sources(self) -> SourceMetrics:
        rows = source_rows(self.store, self.now)
        s = self.store
        ingested = {"alerts": len(s.alerts), "vulnerabilities": len(s.vulnerabilities),
                    "query_results": len(s.query_results), "observations": len(s.observations)}
        ingested["total"] = sum(ingested.values())
        ingested["alert_window_days"] = self.alert_window_days
        return SourceMetrics(rows=rows, reporting=reporting_sources(rows), healthy=healthy_sources(rows),
                             unhealthy=sum(1 for r in rows if r["needs_attention"]), ingested=ingested)

    @cached_property
    def hosts(self) -> HostMetrics:
        status_of = effective_host_status(self.store, self.sources.rows)
        canonical = canonical_hosts(self.store)
        by_source = hosts_by_source(self.store)
        kind_of = {h.host_id: host_kind(h.host_id, by_source) for h in canonical}
        sources_of: dict[str, list[str]] = {}
        for src in sorted(by_source):
            for hid in by_source[src]:
                sources_of.setdefault(hid, []).append(src)
        return HostMetrics(
            canonical=canonical, status_of=status_of, kind_of=kind_of, sources_of=sources_of,
            counts=_status_counts(status_of[h.host_id] for h in canonical),
            by_kind={k: _status_counts(status_of[h.host_id] for h in canonical if kind_of[h.host_id] == k)
                     for k in HOST_KINDS},
            without_owner=hosts_without_owner(self.store, self.asset_owners),
            assets_total=sum(1 for h in canonical if not is_scan_artifact(str(h.hostname or ""))),
        )

    @cached_property
    def is_empty(self) -> bool:
        """첫 방문(아무것도 수집 안 됨) — 보고 중인 소스 0 · 호스트 0 · 불러온 레코드 0."""
        return not self.sources.reporting and not self.store.hosts and not self.sources.ingested["total"]

    @cached_property
    def reconciliation(self) -> ReconciliationMetrics:
        store = self.store
        by_source = hosts_by_source(store)
        all_ids = {h.host_id for h in store.hosts}
        covered = set().union(*by_source.values()) if by_source else set()
        known = asset_name_keys(store)
        # 접속기록 소스 커버리지 — in-scope 서버 중 접속기록 로그 소스가 안 붙은 서버(안전조치 제8조 / ISMS-P 2.9.4)
        servers = by_source.get("zabbix", set()) | {h for h in all_ids if h.startswith("server-")}
        logged = by_source.get("wazuh", set()) | by_source.get("loki", set()) | by_source.get("host_log", set())
        access_covered, access_uncovered = access_record_coverage_sets(servers, logged)
        return ReconciliationMetrics(
            by_source=by_source, all_host_ids=all_ids, covered=covered, no_source=all_ids - covered,
            account_unmapped=sorted({str(h) for h in self.account_hosts if str(h).strip().lower() not in known}),
            server_ids=servers, access_covered=access_covered, access_uncovered=access_uncovered,
        )

    @cached_property
    def evidence(self) -> EvidenceMetrics:
        records: list[dict[str, Any]] = []
        by_control: dict[str, list[dict[str, Any]]] = {}
        reference = 0
        mismatches: list[str] = []
        for rid, rec in (self.control_evidence or {}).items():
            if rec.get("content_hash") != content_hash(rec):
                mismatches.append(str(rec.get("id") or rid))
            if not counts_as_evidence(rec):
                reference += 1
                continue
            records.append(rec)
            cid = str(rec.get("control_id") or "")
            if cid:
                by_control.setdefault(cid, []).append(rec)
        return EvidenceMetrics(records=records, reference_total=reference, by_control=by_control,
                               hash_mismatches=sorted(mismatches))

    @cached_property
    def pdca(self) -> PdcaMetrics:
        store, now = self.store, self.now
        checks = store.control_checks
        counts = dict.fromkeys(_CHECK_STATUSES, 0)
        for c in checks:
            counts[c.status] = counts.get(c.status, 0) + 1
        total = len(checks)
        checked = total - counts["not_checked"] - counts["not_applicable"]

        pending: list[dict[str, Any]] = []
        for c in checks:
            if c.status in {"fail", "warning"}:
                pending.append({
                    "check_id": c.check_id, "control_id": c.control_id, "entity_type": c.entity_type,
                    "entity_id": c.entity_id, "status": c.status, "checked_at": iso_z(c.checked_at),
                    "owner": c.owner or "", "note": c.note or "",
                    "remediation_due_at": iso_z(c.remediation_due_at) if c.remediation_due_at else None,
                    "overdue": c.remediation_due_at is not None and c.remediation_due_at < now and c.resolved_at is None,
                    "source": "control_check",
                })

        # Trivy critical/high 취약점 — 유효한 예외는 수용된 것으로 보고 뺀다
        hostnames = {h.host_id: h.hostname for h in store.hosts}
        for v in store.vulnerabilities:
            if v.source != "trivy" or v.severity not in {"critical", "high"} or v.resolved_at is not None:
                continue
            action = self.vuln_actions.get(v.vuln_id, {})
            ex = _parse_dt(action.get("exception_until"))
            if ex is not None and ex > now:
                continue
            due = _parse_dt(action.get("plan_target_date"))
            pending.append({
                "check_id": v.vuln_id, "control_id": "A.8.8", "entity_type": "host",
                "entity_id": hostnames.get(v.host_id, v.host_id),
                "status": "fail" if v.severity == "critical" else "warning",
                "checked_at": iso_z(v.detected_at) if v.detected_at else None,
                "owner": str(action.get("plan_updated_by", "") or ""),
                "note": f"{v.cve or v.vuln_id} ({v.severity})" + (f" · {v.package_name}" if v.package_name else ""),
                "remediation_due_at": iso_z(due) if due else None,
                "overdue": due is not None and due < now,
                "source": "trivy",
            })

        # 높음 이상 경보 — 운영 경보는 최근 7일만, 코드 리뷰(정적 결함)는 레포별 최신 스캔에 있는 건을 시간 창 없이(B6 · N2)
        window_start = now - timedelta(days=7)
        latest_cr = {a.alert_id for a in latest_scan_findings(store.alerts)}
        for a in store.alerts:
            if a.severity not in {"critical", "high"}:
                continue
            is_cr = a.source == "code_review"
            if (is_cr and a.alert_id not in latest_cr) or (not is_cr and a.observed_at < window_start):
                continue
            triage = self.alert_triage.get(a.alert_id, {})
            if str(triage.get("status", "")).strip() in ("resolved", SUPERSEDED):
                continue
            pending.append({
                "check_id": a.alert_id, "control_id": "2.8.1" if is_cr else "A.5.24",
                "entity_type": "application" if is_cr else "host",
                "entity_id": hostnames.get(a.host_id or "", a.host_id or "-"),
                "status": "fail" if a.severity == "critical" else "warning",
                "checked_at": iso_z(a.observed_at), "owner": str(triage.get("analyst", "") or ""),
                "note": f"[{a.source}] {a.message}", "remediation_due_at": None, "overdue": False,
                "source": "code_review" if is_cr else "alert",
            })

        pending.sort(key=lambda x: (0 if x["overdue"] else 1, x.get("remediation_due_at") or "9999"))
        sources = {k: sum(1 for p in pending if p["source"] == k)
                   for k in ("control_check", "trivy", "alert", "code_review")}
        return PdcaMetrics(
            total_checks=total, status_counts=counts,
            pass_rate=round(counts["pass"] / checked * 100, 1) if checked > 0 else 0.0,
            readiness_pct=pct_int(counts["pass"], total),
            weakness_pct=pct_int(counts["fail"] + counts["warning"], total),
            status_pct={s: (round(counts[s] / total * 100, 1) if total else 0.0) for s in _CHECK_STATUSES},
            pending=pending, pending_sources=sources,
            phases={"plan": counts["not_checked"], "do": len(pending), "check": checked, "act": counts["pass"]},
        )

    @cached_property
    def categories(self) -> list[dict[str, Any]]:
        """심사 준비 카테고리 표 — 통제 트리와 같은(병합) 카탈로그를 유니버스로."""
        cat = self.catalog() if callable(self.catalog) else self.catalog
        if cat is None:
            from mori_soc.services.control_catalog import load_catalog
            cat = load_catalog()
        return category_rows(cat, self.store.control_checks)

    @cached_property
    def gaps(self) -> GapMetrics:
        pdca, rec, now = self.pdca, self.reconciliation, self.now
        open_ids = {v.vuln_id for v in self.store.vulnerabilities if v.resolved_at is None}
        soon = now + timedelta(days=7)
        expiring = sum(1 for vid, action in self.vuln_actions.items()
                       if vid in open_ids and (dt := _parse_dt(action.get("exception_until"))) is not None
                       and now <= dt <= soon)
        gaps = {
            "vuln_pending": pdca.pending_sources["trivy"],
            "exceptions_expiring": expiring,
            "untriaged_alerts": pdca.pending_sources["alert"],
            "code_review_pending": pdca.pending_sources["code_review"],
            "overdue": pdca.overdue_count,
            "control_pending": pdca.pending_sources["control_check"],
            "unmapped_assets": rec.unmapped_assets,
            "access_uncovered": len(rec.access_uncovered),
        }
        # 트리아지 화면과 같은 기준의 "전체 미확인"(최근 7일 운영 경보, 심각도 무관, pending) — B9
        week_ago = now - timedelta(days=7)
        untriaged_all = 0
        for a in self.store.alerts:
            if getattr(a, "source", "") == "code_review":
                continue
            ts = a.observed_at if a.observed_at.tzinfo else a.observed_at.replace(tzinfo=timezone.utc)
            if ts >= week_ago and str((self.alert_triage.get(a.alert_id) or {}).get("status", "pending")) == "pending":
                untriaged_all += 1
        return GapMetrics(gaps=gaps, total=sum(gaps[k] for k, in_total in GAP_TILES if in_total),
                          untriaged_alerts_all=untriaged_all, pending_total=pdca.pending_count)

    @cached_property
    def readiness_steps(self) -> list[dict[str, Any]]:
        """심사 준비 5단계 — DEFINITIONS["readiness_steps"]."""
        pdca, gap_total = self.pdca, self.gaps.total
        weak = pdca.status_counts["fail"] + pdca.status_counts["warning"]
        reporting, no_owner = len(self.sources.reporting), self.hosts.without_owner
        return [
            {"id": "sources", "done": reporting > 0, "count": reporting},
            {"id": "owners", "done": self.hosts.assets_total > 0 and not no_owner, "count": len(no_owner)},
            {"id": "controls", "done": pdca.total_checks > 0, "count": pdca.total_checks},
            {"id": "gaps", "done": gap_total == 0, "count": gap_total},
            {"id": "report", "done": gap_total == 0 and weak == 0, "count": weak},
        ]


def build_metric_snapshot(
    store: Any,
    *,
    now: datetime | None = None,
    vuln_actions: Mapping[str, Mapping[str, Any]] | None = None,
    alert_triage: Mapping[str, Mapping[str, Any]] | None = None,
    asset_owners: Mapping[str, Mapping[str, Any]] | None = None,
    control_evidence: Mapping[str, dict[str, Any]] | None = None,
    account_hosts: Iterable[Any] | None = None,
    catalog: Mapping[str, Any] | Callable[[], Mapping[str, Any]] | None = None,
    settings: Mapping[str, Any] | None = None,
    alert_window_days: int | None = None,
) -> MetricSnapshot:
    """store 스냅샷 1개 + 운영 상태에서 지표 스냅샷을 만든다(계산은 도메인을 읽을 때)."""
    return MetricSnapshot(
        store=store, now=now or datetime.now(tz=timezone.utc),
        vuln_actions=vuln_actions or {}, alert_triage=alert_triage or {}, asset_owners=asset_owners or {},
        control_evidence=control_evidence or {}, account_hosts=tuple(str(h) for h in (account_hosts or ())),
        catalog=catalog, settings=settings or {}, alert_window_days=alert_window_days,
    )


__all__ = [
    "DEFINITIONS", "GAP_TILES", "MetricSnapshot", "build_metric_snapshot", "canonical_hosts",
    "counts_as_evidence", "effective_host_status", "healthy_sources", "hosts_by_source",
    "hosts_without_owner", "is_scan_artifact", "iso_z", "reporting_sources", "source_rows",
]
