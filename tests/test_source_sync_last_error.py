"""B22 회귀 — 수집기 마지막 에러 메시지는 다음 성공 주기에도 남는다(진단 창에 시각만 남던 문제)."""
from __future__ import annotations

import importlib.util
import os
import unittest
from datetime import datetime, timedelta, timezone

from mori_soc.models import SourceSync

DATABASE_URL = os.getenv("MORI_DATABASE_URL", "").strip()
POSTGRES = os.getenv("MORI_QUERY_BACKEND", "").strip().lower() == "postgres" and bool(DATABASE_URL)
PSYCOPG = importlib.util.find_spec("psycopg") is not None
T0 = datetime(2026, 12, 17, 16, 1, 1, tzinfo=timezone.utc)


@unittest.skipUnless(POSTGRES and PSYCOPG, "requires MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL")
class LastErrorMessageTests(unittest.TestCase):
    _DB = "mori_last_err"

    @classmethod
    def setUpClass(cls) -> None:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict, make_conninfo

        from mori_soc.repositories.state_postgres import PostgresStateRepository
        base = conninfo_to_dict(DATABASE_URL)
        # 앞 테스트의 연결이 남아 있으면 DROP/CREATE 가 간헐 실패 — 연결 정리 + 짧은 재시도
        import time
        for attempt in range(5):
            try:
                with psycopg.connect(**base, autocommit=True) as conn, conn.cursor() as cur:
                    cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                                "WHERE datname IN (%s, 'template1') AND pid <> pg_backend_pid()", (cls._DB,))
                    cur.execute(f"DROP DATABASE IF EXISTS {cls._DB}")
                    cur.execute(f"CREATE DATABASE {cls._DB}")
                break
            except psycopg.errors.ObjectInUse:
                if attempt == 4:
                    raise
                time.sleep(1)
        cls.url = make_conninfo(**{**base, "dbname": cls._DB})
        PostgresStateRepository(cls.url).apply_schema()   # 031 포함

    @classmethod
    def tearDownClass(cls) -> None:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        with psycopg.connect(**conninfo_to_dict(DATABASE_URL), autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()", (cls._DB,))
            cur.execute(f"DROP DATABASE IF EXISTS {cls._DB}")

    def test_error_message_survives_success(self) -> None:
        from mori_soc.repositories import PostgresRepository
        repo = PostgresRepository(self.url)
        repo.save(SourceSync(source="zabbix", status="error", last_sync_at=T0, last_error_at=T0,
                             message="failed after 4 attempt(s): URLError", last_error_message="failed after 4 attempt(s): URLError"))
        repo.save(SourceSync(source="zabbix", status="success", last_sync_at=T0 + timedelta(minutes=1),
                             last_success_at=T0 + timedelta(minutes=1), last_error_at=T0, message="ok: 3 records"))
        s = next(x for x in repo.source_syncs() if x.source == "zabbix")
        self.assertEqual(s.message, "ok: 3 records")
        self.assertEqual(s.last_error_message, "failed after 4 attempt(s): URLError")
        from mori_soc.api.payloads import _source_coverage
        from mori_soc.services.query_service import InMemoryQueryStore
        row = next(r for r in _source_coverage(InMemoryQueryStore(source_syncs=[s])) if r["source"] == "zabbix")
        self.assertEqual(row["last_error_message"], "failed after 4 attempt(s): URLError")


if __name__ == "__main__":
    unittest.main()
