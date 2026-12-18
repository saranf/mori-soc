"""Trivy-specific poller service.

기준값 (docs/collection-standards.md):
  poll_interval   : 86400 s (24h) — batch 방식
  stale_threshold : 604800 s (7일)
  max_retries     : 2
  retry_backoff   : 30 s
"""

from __future__ import annotations

import glob
import os

from mori_soc.collectors import TrivyCollector
from mori_soc.collectors.base import BaseCollector

from .base import BasePollerService, PollerCycleResult, _env_flag


def _split_csv_env(name: str) -> list[str]:
    value = os.getenv(name, "")
    return [item.strip() for item in value.split(",") if item.strip()]


class TrivyPoller(BasePollerService):
    """Reads ``MORI_TRIVY_*`` env-vars and creates a :class:`TrivyCollector`.

    기준값은 docs/collection-standards.md 참고.
    """

    # ── 수집 기준값 (collection-standards.md 기준) ─────────────────
    DEFAULT_POLL_INTERVAL: int = 86400   # 24h (batch)
    DEFAULT_STALE_THRESHOLD: int = 604800  # 7일
    DEFAULT_MAX_RETRIES: int = 2
    DEFAULT_RETRY_BACKOFF: int = 30

    @property
    def source_name(self) -> str:
        return "trivy"





    def _report_paths(self) -> list[str]:
        report_glob = os.getenv("MORI_TRIVY_REPORT_GLOB", "reports/trivy/*.json").strip() or "reports/trivy/*.json"
        return sorted(glob.glob(report_glob))

    def build_collector(self) -> BaseCollector | None:
        if not _env_flag("MORI_ENABLE_TRIVY", default=False):
            return None
        return TrivyCollector(
            report_paths=self._report_paths(),
            host_aliases=_split_csv_env("MORI_TRIVY_HOST_ALIASES"),
            hostname=os.getenv("MORI_TRIVY_HOSTNAME", "").strip() or None,
        )

    def run_cycle(self, repository, mapper, *, started_at=None) -> PollerCycleResult:  # type: ignore[no-untyped-def]
        """읽을 리포트 파일이 없으면 아무것도 저장하지 않고 건너뛴다.

        수집 기록(source_syncs)은 소스당 한 행이다. 파일이 없는데 "성공 0건"을 저장하면 원격 push(/ingest/trivy)가
        남긴 기록을 덮어쓰고, 마지막 성공 시각이 주기마다 갱신돼 Trivy 가 아무리 오래돼도 '오래됨'이 되지 않는다
        (QA: trivy ``success`` 인데 최근 수집 ``0 records``). 폴러 자체는 살려 둔다 — 파일이 생기면 다음 주기에 읽는다.
        """
        if _env_flag("MORI_ENABLE_TRIVY", default=False) and not self._report_paths():
            return PollerCycleResult(source=self.source_name, status="skipped",
                                     message="no report files match MORI_TRIVY_REPORT_GLOB")
        return super().run_cycle(repository, mapper, started_at=started_at)


if __name__ == "__main__":
    TrivyPoller().run_forever()

