from __future__ import annotations

from dataclasses import dataclass

from mori_soc.collectors.base import BaseCollector
from mori_soc.repositories.base import BaseRepository

from .normalization import EnvelopeEntityMapper


@dataclass(slots=True)
class IngestionReport:
    records_collected: int = 0
    envelopes_normalized: int = 0
    entities_saved: int = 0


class CollectorIngestionService:
    def __init__(self, mapper: EnvelopeEntityMapper, repository: BaseRepository) -> None:
        self.mapper = mapper
        self.repository = repository

    def ingest_collector(self, collector: BaseCollector) -> IngestionReport:
        report = IngestionReport()
        with self.repository.transaction():  # 사이클 전체를 한 트랜잭션으로(부분 저장 금지)
            for record in collector.collect():
                report.records_collected += 1
                for envelope in collector.normalize(record):
                    report.envelopes_normalized += 1
                    for entity in self.mapper.map_envelope(envelope):
                        self.repository.save(entity)
                        report.entities_saved += 1
            open_ids = getattr(collector, "open_event_ids", None)
            if open_ids is not None:  # 원천의 열린 문제 전체 — 여기 없는 미해결 알림은 그사이 해결된 것
                self.repository.resolve_missing_alerts(collector.source_name, open_ids)
            scopes = getattr(collector, "scanned_scopes", None)
            if scopes:  # 전체 스캔 결과 — 이번에 안 보인 기존 취약점은 조치된 것
                self.repository.resolve_missing_vulnerabilities(collector.source_name, scopes)
            seen_directory = getattr(collector, "synced_directory", None)
            if seen_directory:  # 완전한 LDAP 동기화 — 사라진 멤버십·권한·계정 정리
                self.repository.resolve_missing_directory(seen_directory)
        return report