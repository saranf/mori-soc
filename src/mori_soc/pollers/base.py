"""Abstract base for source-specific poller services.

Each poller owns:
* env-var parsing → collector construction
* single-source ingestion cycle with SourceSync bookkeeping + retry
* standalone ``run_forever`` entry point so it can run as a separate process

기준값은 docs/collection-standards.md 를 참고하세요.
각 서브클래스는 poll_interval_seconds / stale_threshold_seconds /
max_retries / retry_backoff_seconds 프로퍼티를 오버라이드해 기준값을 적용합니다.
"""

from __future__ import annotations

import logging
import os
import time
import zlib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone

from mori_soc.collectors.base import BaseCollector
from mori_soc.models import SourceSync
from mori_soc.repositories import BaseRepository, InMemoryRepository, PostgresRepository
from mori_soc.services import (
    CollectorIngestionService,
    EnvelopeEntityMapper,
    IngestionReport,
)

logger = logging.getLogger("mori.poller")


@dataclass(slots=True)
class PollerCycleResult:
    """Outcome of a single poller cycle."""
    source: str
    status: str
    report: IngestionReport | None = None
    message: str | None = None


class BasePollerService(ABC):
    """Lifecycle wrapper around a single :class:`BaseCollector`.

    Subclasses must implement :meth:`build_collector` (reads env-vars and
    returns a ready-to-use collector) and :attr:`source_name`.

    각 소스의 기준값은 docs/collection-standards.md 에 정의되어 있습니다.
    서브클래스는 아래 프로퍼티를 오버라이드해 소스별 기준을 적용합니다.
    """

    # ── abstract contract ──────────────────────────────────────────

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Unique source identifier (e.g. ``zabbix``, ``trivy``, ``ldap``)."""

    @abstractmethod
    def build_collector(self) -> BaseCollector | None:
        """Parse env-vars and return a collector, or *None* if disabled/misconfigured."""

    # ── 수집 기준값 (docs/collection-standards.md 기준) ───────────
    # 서브클래스는 아래 DEFAULT_* 클래스 상수만 바꾸면 된다(프로퍼티 재정의 불필요, 공통화 C10).
    # 프로퍼티는 MORI_{SOURCE}_* 환경변수를 우선하고, 없으면 이 기본값을 쓴다.
    DEFAULT_POLL_INTERVAL: int = 60
    DEFAULT_STALE_THRESHOLD: int = 600
    DEFAULT_MAX_RETRIES: int = 3
    DEFAULT_RETRY_BACKOFF: int = 10

    @property
    def poll_interval_seconds(self) -> int:
        """폴링 주기(초). 환경변수 MORI_{SOURCE}_INTERVAL_SECONDS 우선."""
        env_key = f"MORI_{self.source_name.upper()}_INTERVAL_SECONDS"
        return max(1, int(os.getenv(env_key, str(self.DEFAULT_POLL_INTERVAL))))

    @property
    def stale_threshold_seconds(self) -> int:
        """last_success_at 이 이 시간(초) 이상 경과하면 stale 처리."""
        env_key = f"MORI_{self.source_name.upper()}_STALE_SECONDS"
        return max(1, int(os.getenv(env_key, str(self.DEFAULT_STALE_THRESHOLD))))

    @property
    def max_retries(self) -> int:
        """한 사이클 내 최대 재시도 횟수."""
        env_key = f"MORI_{self.source_name.upper()}_MAX_RETRIES"
        return max(0, int(os.getenv(env_key, str(self.DEFAULT_MAX_RETRIES))))

    @property
    def retry_backoff_seconds(self) -> int:
        """재시도 사이 대기 시간(초)."""
        env_key = f"MORI_{self.source_name.upper()}_RETRY_BACKOFF_SECONDS"
        return max(0, int(os.getenv(env_key, str(self.DEFAULT_RETRY_BACKOFF))))

    def is_stale(self, sync: SourceSync | None) -> bool:
        """마지막 성공 sync 가 stale_threshold_seconds 이상 경과했는지 확인."""
        if sync is None or sync.last_success_at is None:
            return True
        elapsed = (datetime.now(tz=timezone.utc) - sync.last_success_at).total_seconds()
        return elapsed > self.stale_threshold_seconds

    # ── public API ─────────────────────────────────────────────────

    def post_ingest(self, collector: BaseCollector) -> None:
        """수집 성공 후 부가 저장 훅(선택). 기본은 아무것도 하지 않는다.

        정규화 엔티티(host/alert/vulnerability…) 가 아니라서 매퍼·BaseRepository 를
        타지 않는 데이터를 저장할 때 쓴다 — 예: Fleet 이 가져온 로컬 계정을
        StateRepository 의 ``host_accounts`` 에 저장.
        """
        return None

    def run_cycle(
        self,
        repository: BaseRepository,
        mapper: EnvelopeEntityMapper,
        *,
        started_at: datetime | None = None,
    ) -> PollerCycleResult:
        """Execute one collect → normalize → save cycle (with retry)."""
        collector = self.build_collector()
        if collector is None:
            return PollerCycleResult(source=self.source_name, status="skipped", message="collector disabled or misconfigured")

        service = CollectorIngestionService(mapper, repository)
        cycle_started_at = started_at or datetime.now(tz=timezone.utc)
        existing_syncs = {s.source: s for s in repository.source_syncs()}
        previous_sync = existing_syncs.get(self.source_name)

        last_exc: Exception | None = None
        attempts = self.max_retries + 1  # 1 첫 시도 + max_retries 재시도
        for attempt in range(1, attempts + 1):
            try:
                report = service.ingest_collector(collector)
                sync = SourceSync(
                    source=self.source_name,  # type: ignore[arg-type]
                    status="success",
                    last_sync_at=cycle_started_at,
                    last_success_at=cycle_started_at,
                    last_error_at=previous_sync.last_error_at if previous_sync else None,
                    message=f"ok: {report.records_collected} records"
                    + (f" — {note}" if (note := getattr(collector, "sync_note", None)) else ""),
                    records_collected=report.records_collected,
                    envelopes_normalized=report.envelopes_normalized,
                    entities_saved=report.entities_saved,
                )
                repository.save(sync)
                # 정규화 엔티티가 아닌 부가 데이터(예: Fleet 로컬 계정 → host_accounts)를
                # 저장할 기회. 실패해도 수집 사이클은 성공으로 둔다(부가 저장은 비차단).
                try:
                    self.post_ingest(collector)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("[%s] post_ingest 실패(비차단) — %s", self.source_name, exc)
                if attempt > 1:
                    logger.info("[%s] cycle OK (attempt %d/%d) — %d records, %d entities",
                                self.source_name, attempt, attempts, report.records_collected, report.entities_saved)
                else:
                    logger.info("[%s] cycle OK — %d records, %d entities",
                                self.source_name, report.records_collected, report.entities_saved)
                return PollerCycleResult(source=self.source_name, status="success", report=report, message=sync.message)
            except Exception as exc:
                last_exc = exc
                logger.warning("[%s] attempt %d/%d failed — %s", self.source_name, attempt, attempts, exc)
                if attempt < attempts:
                    time.sleep(self.retry_backoff_seconds)

        # 모든 재시도 실패
        message = _truncate(f"{type(last_exc).__name__}: {last_exc}")
        sync = SourceSync(
            source=self.source_name,  # type: ignore[arg-type]
            status="error",
            last_sync_at=cycle_started_at,
            last_success_at=previous_sync.last_success_at if previous_sync else None,
            last_error_at=cycle_started_at,
            message=f"failed after {attempts} attempt(s): {message}",
            last_error_message=f"failed after {attempts} attempt(s): {message}",
            records_collected=previous_sync.records_collected if previous_sync else 0,
            envelopes_normalized=previous_sync.envelopes_normalized if previous_sync else 0,
            entities_saved=previous_sync.entities_saved if previous_sync else 0,
        )
        repository.save(sync)
        logger.error("[%s] cycle FAILED after %d attempt(s) — %s", self.source_name, attempts, message)
        return PollerCycleResult(source=self.source_name, status="error", message=sync.message)

    def run_forever(self, *, repository: BaseRepository | None = None) -> None:
        """Standalone blocking loop — suitable for ``python -m mori_soc.pollers.zabbix``.

        DB 가 있으면 소스별 advisory lock 을 쥔 동안만 폴링한다 — 같은 소스의 단독 폴러를 여럿 띄우거나
        통합 worker 와 함께 띄워도 이중 폴링(중복 적재·경합)이 없다.
        """
        repo = repository or _repository_from_env()
        mapper = EnvelopeEntityMapper.from_repository(repo)
        run_once = _env_flag("MORI_WORKER_RUN_ONCE", default=False)
        interval = self.poll_interval_seconds
        dsn = os.getenv("MORI_DATABASE_URL", "").strip() if repository is None else ""
        lock_conn = None

        logger.info("[%s] poller starting (interval=%ds, stale=%ds, max_retries=%d, run_once=%s)",
                    self.source_name, interval, self.stale_threshold_seconds, self.max_retries, run_once)
        while True:
            if dsn:
                if lock_conn is not None and not lock_alive(lock_conn):
                    lock_conn = None
                if lock_conn is None:
                    lock_conn = _acquire_source_lock(dsn, self.source_name)
                if lock_conn is None:
                    logger.info("[%s] 다른 프로세스가 이 소스를 폴링 중 — 대기", self.source_name)
                    if run_once:
                        return
                    time.sleep(min(interval, 30))
                    continue
            try:
                self.run_cycle(repo, mapper)
            except Exception:
                logger.exception("[%s] poll cycle failed — 다음 주기에 재시도", self.source_name)
            if run_once:
                return
            time.sleep(interval)


# ── shared helpers ─────────────────────────────────────────────────

def source_lock_key(source: str) -> int:
    """소스별 advisory lock 키 — 단독 폴러와 통합 worker 가 같은 키로 소스 소유권을 나눈다."""
    return 0x4D4F_0000_0000 + (zlib.crc32(source.encode("utf-8")) & 0xFFFF_FFFF)


def try_source_lock(conn, source: str) -> bool:
    """conn(autocommit) 세션에 소스 락을 건다. 이미 쥔 세션이면 재진입(참)."""
    with conn.cursor() as cur:
        cur.execute("SELECT pg_try_advisory_lock(%s)", (source_lock_key(source),))
        return bool(cur.fetchone()[0])


def lock_alive(conn) -> bool:
    """락을 쥔 연결이 살아 있는가(끊기면 락도 풀렸다). 죽었으면 닫는다."""
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        return True
    except Exception:
        try:
            conn.close()
        except Exception:
            pass
        return False


def _acquire_source_lock(dsn: str, source: str):
    try:
        import psycopg
        conn = psycopg.connect(dsn, autocommit=True)
    except Exception:
        logger.warning("[%s] 소스 락 연결 실패 — 재시도", source, exc_info=True)
        return None
    if try_source_lock(conn, source):
        return conn
    conn.close()
    return None


def _repository_from_env() -> BaseRepository:
    database_url = os.getenv("MORI_DATABASE_URL", "").strip()
    if database_url:
        return PostgresRepository(database_url)
    return InMemoryRepository()


# 공용 헬퍼 재-export(하위호환: 서브클래스가 `from .base import _env_flag` 로 가져감). 공통화 C10.
from mori_soc._env import env_flag as _env_flag  # noqa: E402


def _truncate(message: str, limit: int = 500) -> str:
    return message if len(message) <= limit else message[: limit - 3] + "..."

