"""재스캔 중복 취약점 행 판정 — 지우지 않고 표시만 한다(resolved_reason = duplicate_superseded, schema/037).

b02fa31(2026-12-03) 이전의 Trivy vuln_id 는 스캔 시각·리포트 내 위치까지 해시해, 재스캔마다 같은 취약점이 새 행이 됐다.
그 행들은 뒤에 "재스캔에서 사라짐"으로 닫혔지만 조치된 것이 아니다 — "해결" 통계에서 빼야 한다.

같은 취약점(식별 키) = 지금의 Trivy id(collectors/trivy.py ``_external_id``)와 같은 필드:
    호스트명 · artifact_name · target · 패키지 · 설치 버전 · CVE · PkgPath

규칙 — 닫힌 행 R 은, 같은 키의 다른 행 S 가 아래를 모두 만족하면 재스캔 중복이다:
  1. S 는 R 이 닫히기 전에(또는 같은 시각에) 이미 탐지됐다           (S.detected_at <= R.resolved_at)
     → 닫힌 뒤에 다시 나타난 행(실제 조치 후 재발)은 중복으로 보지 않는다.
  2. S 가 R 보다 오래 살아 있다: 아직 열려 있거나, R 보다 늦게 닫혔거나,
     같은 시각에 닫혔으면 (탐지 시각, vuln_id) 가 더 뒤다
     → 같은 정리에서 한꺼번에 닫힌 묶음은 가장 최근 1행만 "해결"로 남는다(실제 해결 1건).
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

DUPLICATE_SUPERSEDED = "duplicate_superseded"
SOURCE = "trivy"


def identity_row(v: Any, hostname: str) -> dict[str, Any]:
    """Vulnerability(raw_payload 포함) → 판정용 행. Postgres 는 같은 모양을 SQL 로 만든다(vulnerability_identity_rows)."""
    rp = v.raw_payload or {}
    key = (str(hostname or v.host_id).lower(), rp.get("artifact_name"), rp.get("target"), v.package_name,
           v.installed_version, v.cve, rp.get("PkgPath"))
    return {"vuln_id": v.vuln_id, "key": tuple(str(x) if x else "" for x in key), "detected_at": v.detected_at,
            "resolved_at": v.resolved_at, "resolved_reason": v.resolved_reason, "hostname": hostname or v.host_id}


def superseded_duplicates(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """아직 표시되지 않은 재스캔 중복 행(모듈 설명의 규칙). 입력 순서와 무관하게 같은 결과."""
    groups: dict[tuple, list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[r["key"]].append(r)
    out: list[dict[str, Any]] = []
    for group in groups.values():
        for r in group:
            closed = r["resolved_at"]
            if closed is None or r.get("resolved_reason"):
                continue
            if any(s is not r and s["detected_at"] <= closed and (
                    s["resolved_at"] is None or s["resolved_at"] > closed or (
                        s["resolved_at"] == closed
                        and (s["detected_at"], s["vuln_id"]) > (r["detected_at"], r["vuln_id"])))
                   for s in group):
                out.append(dict(r))
    return sorted(out, key=lambda r: r["vuln_id"])


__all__ = ["DUPLICATE_SUPERSEDED", "SOURCE", "identity_row", "superseded_duplicates"]
