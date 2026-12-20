"""취약점 "한 건"의 단위와 구간 — 화면 · 리포트의 모든 취약점 수가 쓰는 묶음 규칙(지표 스냅샷이 한 번 계산한다).

**한 건(finding) = 소스 · 호스트명 · CVE · 패키지.** 설치 경로(target · PkgPath)와 버전은 그 건의 "설치 위치"다.

저장 행(``vulnerabilities``)은 설치 위치마다 하나이고, 스캔 도구가 주는 식별 필드가 바뀌면(스캔마다 달라지는 경로,
패키지 버전 올림, id 규칙 변경) 같은 취약점이 새 행으로 다시 들어오고 옛 행은 "재스캔에서 사라짐"으로 닫힌다.
행을 그대로 세면 (1) 재스캔마다 "신규"와 "해결"이 같이 부풀고 (2) 같은 CVE 가 설치 위치 수만큼 반복되고
(3) 행 id 에 저장한 조치 계획 · 예외 · 위험평가가 새 행으로 따라가지 못한다. 그래서 건 단위로 묶는다.

**구간(episode) = 한 건이 끊기지 않고 열려 있던 기간.** 같은 건의 행을 탐지 시각 순으로 놓고, 앞 행들이 다 닫히기
전에(또는 닫힌 뒤 ``GRACE`` 안에) 다음 행이 탐지됐으면 같은 구간이다 — 재스캔이 옛 행을 닫고 새 행을 연 것일 뿐
조치된 적이 없다. 틈이 있으면(조치돼 사라졌다가 다시 나타남) 새 구간이다.

    열림 = 끝나지 않은 구간 · 신규 = 구간의 시작이 기간 안 · 해결 = 구간의 끝이 기간 안

저장된 조치 기록 · 위험평가는 같은 건의 행들(닫힌 행 포함)에 적힌 것 가운데 가장 최근 것을 쓴다(``stored``).
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Any

# 스캔한 호스트의 시계(탐지 시각 = 리포트 생성 시각)와 MORI 서버의 시계(닫은 시각)가 어긋나도 이어진 것으로 본다.
GRACE = timedelta(hours=1)
# 식별 흔들림 의심 기준 — 최근 닫힌 "해결 아닌" 행이 이 수 이상이고 열린 건의 CHURN_RATIO 배를 넘을 때.
CHURN_MIN_ROWS = 20
CHURN_RATIO = 2
_SEV_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}

FindingKey = tuple[str, str, str, str]


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def finding_key(vuln: Any, hostname: str | None = None) -> FindingKey:
    """(소스, 호스트명 소문자, CVE 대문자, 패키지 소문자). CVE 가 없는 행은 묶지 않는다(행 id 로 구분)."""
    host = str(hostname or vuln.host_id or "").strip().lower()
    cve = str(getattr(vuln, "cve", None) or "").strip().upper()
    if not cve:
        return (str(vuln.source), host, "", f"#{vuln.vuln_id}")
    return (str(vuln.source), host, cve, str(getattr(vuln, "package_name", None) or "").strip().lower())


def location_of(vuln: Any) -> dict[str, str]:
    """설치 위치 1곳 — 건의 상세 목록에 보이는 값(경로는 raw_payload 의 target · PkgPath)."""
    rp = getattr(vuln, "raw_payload", None) or {}
    path = str(rp.get("PkgPath") or rp.get("target") or "")
    return {"vuln_id": vuln.vuln_id, "installed_version": vuln.installed_version or "",
            "fixed_version": vuln.fixed_version or "", "path": path}


@dataclass(frozen=True)
class Episode:
    key: FindingKey
    rows: tuple[Any, ...]          # 이 구간의 행(탐지 시각 순)
    start: datetime                # 가장 이른 탐지 시각
    end: datetime | None           # 가장 늦게 닫힌 시각. None = 아직 열림(열린 행이 하나라도 있다)

    @property
    def is_open(self) -> bool:
        return self.end is None

    @property
    def open_rows(self) -> tuple[Any, ...]:
        return tuple(r for r in self.rows if r.resolved_at is None)

    def as_row(self) -> Any:
        """구간을 대표하는 행 사본 — 탐지 시각 = 구간의 시작, 닫힌 시각 = 구간의 끝, 심각도 = 가장 높은 것.

        열린 구간은 열린 행 가운데 가장 먼저 탐지된 행(같으면 id 순)이 대표다 — 그 행이 열려 있는 동안 대표 id 가 안 바뀐다.
        """
        pool = self.open_rows or self.rows
        rep = min(pool, key=lambda r: (_aware(r.detected_at), r.vuln_id)) if self.is_open else \
            max(pool, key=lambda r: (_aware(r.resolved_at), r.vuln_id))
        severity = max((r.severity for r in pool), key=lambda s: _SEV_RANK.get(s, 0))
        return replace(rep, detected_at=self.start, resolved_at=self.end, severity=severity)


def _episodes_of(key: FindingKey, rows: list[Any]) -> list[Episode]:
    """한 건의 행들 → 구간 목록(탐지 시각 순으로 훑으며, 앞 구간이 닫힌 뒤 GRACE 를 넘겨 탐지된 행에서 끊는다)."""
    rows = sorted(rows, key=lambda r: (_aware(r.detected_at), r.vuln_id))
    out: list[Episode] = []
    cur: list[Any] = []
    cur_end: datetime | None = None
    cur_open = False
    for r in rows:
        if cur and not cur_open and cur_end is not None and _aware(r.detected_at) > cur_end + GRACE:
            out.append(Episode(key=key, rows=tuple(cur), start=_aware(cur[0].detected_at), end=cur_end))
            cur, cur_end, cur_open = [], None, False
        cur.append(r)
        if r.resolved_at is None:
            cur_open = True
        else:
            closed = _aware(r.resolved_at)
            cur_end = closed if cur_end is None or closed > cur_end else cur_end
    if cur:
        out.append(Episode(key=key, rows=tuple(cur), start=_aware(cur[0].detected_at),
                           end=None if cur_open else cur_end))
    return out


def build_episodes(vulnerabilities: Iterable[Any], hostnames: Mapping[str, str]) -> list[Episode]:
    """행 전체(열린 것 · 닫힌 것) → 구간 목록. 입력 순서와 무관하게 같은 결과."""
    groups: dict[FindingKey, list[Any]] = defaultdict(list)
    for v in vulnerabilities:
        groups[finding_key(v, hostnames.get(v.host_id, v.host_id))].append(v)
    out: list[Episode] = []
    for key in sorted(groups):
        out.extend(_episodes_of(key, groups[key]))
    return out


@dataclass(frozen=True)
class FindingIndex:
    """지표 스냅샷 하나의 건 · 구간 색인."""

    episodes: list[Episode]
    open: list[Any]                              # 열린 건의 대표 행(Episode.as_row) — 화면의 "열린 취약점 1건"
    locations: dict[str, list[dict[str, str]]]   # 대표 vuln_id → 설치 위치(열린 행) 목록
    key_of_id: dict[str, FindingKey]             # 모든 행 id → 건
    ids_of_key: dict[FindingKey, tuple[str, ...]]  # 건 → 그 건의 모든 행 id(닫힌 행 · 지난 구간 포함)
    rep_of_key: dict[FindingKey, str]            # 열린 건 → 대표 vuln_id
    rows_total: int
    rows_open: int

    def representative(self, vuln_id: str) -> str | None:
        """어느 행 id 든 → 그 건의 대표 vuln_id(열린 건일 때). 닫힌 건 · 모르는 id 는 None."""
        key = self.key_of_id.get(vuln_id)
        return self.rep_of_key.get(key) if key is not None else None

    def stored(self, vuln_id: str, table: Mapping[str, Mapping[str, Any]]) -> Mapping[str, Any] | None:
        """같은 건의 행들에 저장된 기록(조치 · 위험평가) 가운데 가장 최근 것 — 행 id 가 바뀌어도 이어진다.

        최근 = ``updated_at`` 이 가장 늦은 것(비워서 저장한 기록도 최근이면 그것이 답이다 — 예외를 해제한 것이 되살아나지 않게).
        """
        key = self.key_of_id.get(vuln_id)
        ids = self.ids_of_key.get(key, (vuln_id,)) if key is not None else (vuln_id,)
        best: Mapping[str, Any] | None = None
        for i in ids:
            rec = table.get(i)
            if rec is not None and (best is None or str(rec.get("updated_at") or "") > str(best.get("updated_at") or "")):
                best = rec
        return best

    def churn(self, source: str, since: datetime) -> dict[str, Any]:
        """식별 흔들림 신호 — ``since`` 이후 닫힌 ``source`` 행 가운데 해결이 아닌(같은 건이 이어진) 행 수.

        정상이면 0 에 가깝다(같은 취약점은 스캔마다 같은 행 id). 열린 건보다 훨씬 많으면 스캔 도구가 주는 식별 필드
        (경로 · 호스트명 등)가 스캔마다 달라지고 있다는 뜻이다 — 숫자는 건 단위라 틀리지 않지만 행이 계속 쌓인다.
        """
        superseded = 0
        for e in self.episodes:
            if e.key[0] != source:
                continue
            closed = sum(1 for r in e.rows if r.resolved_at is not None and _aware(r.resolved_at) >= since)
            if closed:
                superseded += closed - (1 if (e.end is not None and e.end >= since) else 0)
        open_findings = sum(1 for v in self.open if v.source == source)
        return {"superseded_rows": superseded, "open_findings": open_findings,
                "suspected": superseded >= CHURN_MIN_ROWS and superseded > CHURN_RATIO * max(open_findings, 1)}

    @property
    def superseded_rows(self) -> int:
        """닫혔지만 "해결"이 아닌 행 수 — 같은 건이 이어졌거나, 한 구간이 끝날 때 함께 닫힌 나머지 행."""
        closed = self.rows_total - self.rows_open
        return closed - sum(1 for e in self.episodes if not e.is_open)


def build_finding_index(vulnerabilities: Iterable[Any], hostnames: Mapping[str, str]) -> FindingIndex:
    rows = list(vulnerabilities)
    episodes = build_episodes(rows, hostnames)
    key_of_id: dict[str, FindingKey] = {}
    ids_of_key: dict[FindingKey, list[str]] = defaultdict(list)
    for ep in episodes:
        for r in ep.rows:
            key_of_id[r.vuln_id] = ep.key
            ids_of_key[ep.key].append(r.vuln_id)
    open_rows: list[Any] = []
    locations: dict[str, list[dict[str, str]]] = {}
    rep_of_key: dict[FindingKey, str] = {}
    for ep in episodes:
        if not ep.is_open:
            continue
        rep = ep.as_row()
        open_rows.append(rep)
        rep_of_key[ep.key] = rep.vuln_id
        locations[rep.vuln_id] = sorted((location_of(r) for r in ep.open_rows),
                                        key=lambda loc: (loc["path"], loc["installed_version"], loc["vuln_id"]))
    # 탐지 시각 내림차순(같으면 id) — 저장소가 주던 순서와 같아 목록의 앞쪽이 최근 것이다
    open_rows.sort(key=lambda r: r.vuln_id)
    open_rows.sort(key=lambda r: _aware(r.detected_at), reverse=True)
    return FindingIndex(
        episodes=episodes, open=open_rows, locations=locations, key_of_id=key_of_id,
        ids_of_key={k: tuple(v) for k, v in ids_of_key.items()}, rep_of_key=rep_of_key,
        rows_total=len(rows), rows_open=sum(1 for r in rows if r.resolved_at is None),
    )


__all__ = ["GRACE", "Episode", "FindingIndex", "FindingKey", "build_episodes", "build_finding_index",
           "finding_key", "location_of"]
