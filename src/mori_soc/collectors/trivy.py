from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Iterable

from .base import BaseCollector, CollectorRecord, NormalizedEnvelope

# 스캔할 때마다 달라지는 경로 조각 — 컨테이너 레이어 · 실행 중 컨테이너 · 프로세스 루트. 호스트 전체(/)를 스캔하면
# 이 밑의 패키지가 잡히는데, 레이어 id 는 이미지를 다시 받거나 컨테이너를 다시 만들 때마다 바뀐다. 그대로 id 에 넣으면
# 같은 취약점이 스캔마다 새 행이 된다. 식별에는 조각을 뺀 경로를 쓴다(원래 경로는 raw_payload 에 그대로 남는다).
_VOLATILE_PATH = re.compile(
    r"(?:(?<=/)|^)(?:"
    r"var/lib/docker/overlay2/[0-9a-f]{12,}(?:-init)?/(?:diff|merged)"
    r"|var/lib/docker/containers/[0-9a-f]{12,}"
    r"|var/lib/containerd/io\.containerd\.snapshotter\.v1\.[a-z0-9]+/snapshots/\d+/fs"
    r"|var/lib/kubelet/pods/[0-9a-f-]{36}"
    r"|proc/\d+/root"
    r")(?=/|$)"
)


def stable_path(path: str | None) -> str | None:
    """식별용 경로 — 스캔마다 바뀌는 컨테이너 레이어 · 프로세스 조각을 ``<container>`` 로 바꾼다."""
    return _VOLATILE_PATH.sub("<container>", path) if path else path


class TrivyCollector(BaseCollector):
    """Collector for Trivy JSON vulnerability reports."""

    def __init__(
        self,
        report_paths: Iterable[str] = (),
        reports: Iterable[dict[str, Any]] = (),
        *,
        host_aliases: Iterable[str] = (),
        hostname: str | None = None,
    ) -> None:
        self._report_paths = tuple(report_paths)
        self._reports = tuple(report for report in reports)
        self._host_aliases = tuple(alias for alias in host_aliases if alias)
        self._hostname = hostname.strip() if hostname and hostname.strip() else None
        # 스캔 범위(raw_payload 키=값 쌍) → 이번 스캔에서 본 vuln_id. 스캔에 없는 기존 행을 '해결'로 닫는 근거.
        self.scanned_scopes: dict[tuple[tuple[str, str | None], ...], set[str]] = {}

    @property
    def source_name(self) -> str:
        return "trivy"

    def collect(self) -> Iterable[CollectorRecord]:
        for index, report in enumerate(self._reports):
            yield from self.collect_report(report, raw_ref_prefix=f"trivy:inline:{index}")
        for path, report in self._latest_file_reports():
            yield from self.collect_report(report, raw_ref_prefix=f"trivy:file:{path}")

    def _latest_file_reports(self) -> list[tuple[str, dict[str, Any]]]:
        """(ArtifactName, hostname) 마다 CreatedAt 이 가장 최신인 리포트만 — 옛 리포트가 고쳐진 취약점을 다시 열지 않게."""
        latest: dict[object, tuple[datetime, str, dict[str, Any]]] = {}
        for path in self._report_paths:
            with open(path, "r", encoding="utf-8") as handle:
                report = json.load(handle)
            if not isinstance(report, dict):
                raise ValueError("Trivy report must be a JSON object")
            created = self._extract_timestamp(report)
            key = (self._string_value(report.get("ArtifactName")), self._hostname)
            if key not in latest or created > latest[key][0]:
                latest[key] = (created, path, report)
        return [(path, report) for _, path, report in latest.values()]

    def collect_report(self, report: dict[str, Any], *, raw_ref_prefix: str = "trivy") -> list[CollectorRecord]:
        if not isinstance(report, dict):
            raise ValueError("Trivy report must be a JSON object")

        observed_at = self._extract_timestamp(report)
        report_aliases = self._extract_host_aliases(report)
        artifact_name = self._string_value(report.get("ArtifactName"))
        artifact_type = self._string_value(report.get("ArtifactType"))
        platform = self._os_label(report)
        results = report.get("Results")
        if not isinstance(results, list):
            return []

        records: list[CollectorRecord] = []
        for result_index, result in enumerate(results):
            if not isinstance(result, dict):
                continue
            vulnerabilities = result.get("Vulnerabilities")
            if not isinstance(vulnerabilities, list):
                continue
            for vuln_index, vulnerability in enumerate(vulnerabilities):
                if not isinstance(vulnerability, dict):
                    continue
                payload = dict(vulnerability)
                payload["artifact_name"] = artifact_name
                payload["artifact_type"] = artifact_type
                payload["target"] = self._string_value(result.get("Target"))
                payload["target_class"] = self._string_value(result.get("Class"))
                payload["target_type"] = self._string_value(result.get("Type"))
                payload["platform"] = platform
                payload["hostname"] = self._hostname
                payload["raw_ref"] = f"{raw_ref_prefix}:{result_index}:{vuln_index}"
                records.append(
                    CollectorRecord(
                        source=self.source_name,
                        record_type="vulnerability",
                        observed_at=observed_at,
                        external_id=self._external_id(payload),
                        host_aliases=list(report_aliases),
                        payload=payload,
                    )
                )
        # 호스트가 지정되지 않은 스캔은 hostname=NULL 범위가 다른 호스트 행까지 덮는다 — 마감 근거로 쓰지 않는다.
        if self._hostname or self._host_aliases:
            self.scanned_scopes.setdefault((("artifact_name", artifact_name), ("hostname", self._hostname)), set()).update(
                self._make_id(r) for r in records)
        return records

    def normalize(self, record: CollectorRecord) -> Iterable[NormalizedEnvelope]:
        if record.record_type != "vulnerability":
            raise ValueError(f"Unsupported Trivy record_type: {record.record_type}")
        payload = record.payload
        host_alias = record.host_aliases[0] if record.host_aliases else self._string_value(payload.get("artifact_name"))
        source_aliases = list(record.host_aliases) or ([host_alias] if host_alias else [])
        normalized = {
            "host_id": host_alias,
            "source_aliases": source_aliases,
            "hostname": self._string_value(payload.get("hostname")) or host_alias,
            # 스캔한 대상의 OS(리포트 Metadata.OS) — 호스트의 플랫폼 칸을 채운다. Zabbix 만 붙은 서버는 플랫폼이 비어 있었다
            "platform": self._string_value(payload.get("platform")),
            "cve": self._string_value(payload.get("VulnerabilityID")),
            "severity": self._normalize_severity(payload.get("Severity")),
            "package_name": self._string_value(payload.get("PkgName")),
            "installed_version": self._string_value(payload.get("InstalledVersion")),
            "fixed_version": self._string_value(payload.get("FixedVersion")),
            "artifact_name": self._string_value(payload.get("artifact_name")),
            "artifact_type": self._string_value(payload.get("artifact_type")),
            "target": self._string_value(payload.get("target")),
        }
        yield NormalizedEnvelope(
            entity_type="vulnerability",
            entity_id=self._make_id(record),
            observed_at=record.observed_at,
            source=self.source_name,
            raw_ref=self._string_value(payload.get("raw_ref")),
            normalized=normalized,
            raw_payload=payload,
        )

    def _os_label(self, report: dict[str, Any]) -> str | None:
        """리포트 ``Metadata.OS`` → ``ubuntu 24.04`` 같은 한 줄. 없으면 None(이미지가 아닌 디렉터리 스캔 등)."""
        metadata = report.get("Metadata")
        os_info = metadata.get("OS") if isinstance(metadata, dict) else None
        if not isinstance(os_info, dict):
            return None
        label = " ".join(p for p in (self._string_value(os_info.get("Family")), self._string_value(os_info.get("Name"))) if p)
        return label[:80] or None

    def _extract_host_aliases(self, report: dict[str, Any]) -> list[str]:
        aliases: list[str] = []
        for candidate in (*self._host_aliases, self._hostname, report.get("ArtifactName")):
            self._append_alias(aliases, candidate)
        metadata = report.get("Metadata")
        if isinstance(metadata, dict):
            repo_tags = metadata.get("RepoTags")
            if isinstance(repo_tags, list):
                for value in repo_tags:
                    self._append_alias(aliases, value)
        return aliases

    def _append_alias(self, aliases: list[str], candidate: object) -> None:
        text = self._string_value(candidate)
        if text and text not in aliases:
            aliases.append(text)

    def _extract_timestamp(self, report: dict[str, Any]) -> datetime:
        created_at = self._string_value(report.get("CreatedAt"))
        if created_at:
            parsed = self._parse_datetime(created_at)
            if parsed is not None:
                return parsed
        return datetime.now(tz=timezone.utc)

    def _parse_datetime(self, value: str) -> datetime | None:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    def _normalize_severity(self, value: object) -> str:
        if not isinstance(value, str):
            return "info"
        normalized = value.strip().lower()
        return normalized if normalized in {"critical", "high", "medium", "low", "info"} else "info"

    def _external_id(self, payload: dict[str, Any]) -> str:
        # 스캔 시각·리포트 내 위치는 넣지 않는다 — 같은 취약점은 매 스캔 같은 id(중복 행 방지).
        # hostname 이 없으면 첫 alias 로 호스트를 구분하고, PkgPath 로 같은 CVE 의 다른 설치 경로를 구분한다.
        # 경로(target · PkgPath)는 스캔마다 바뀌는 컨테이너 레이어 조각을 뺀 값(stable_path) — 그런 조각이 없는 경로는 그대로다.
        parts = (
            self._string_value(payload.get("hostname")) or (self._host_aliases[0] if self._host_aliases else None),
            self._string_value(payload.get("artifact_name")),
            stable_path(self._string_value(payload.get("target"))),
            self._string_value(payload.get("PkgName")),
            self._string_value(payload.get("InstalledVersion")),
            self._string_value(payload.get("VulnerabilityID")),
        )
        key = "|".join(part or "" for part in parts)
        pkg_path = stable_path(self._string_value(payload.get("PkgPath")))
        return f"{key}|{pkg_path}" if pkg_path else key  # PkgPath 없는 기존 id 는 그대로 유지

    def _make_id(self, record: CollectorRecord) -> str:
        digest = hashlib.sha1(f"trivy|{record.external_id}".encode("utf-8")).hexdigest()
        return f"trivy-vuln-{digest[:16]}"

    def _string_value(self, value: object) -> str | None:
        if isinstance(value, str) and value:
            return value
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return str(value)
        return None