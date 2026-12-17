"""B1 회귀 — 부모 계정이 없는 account_observation 은 저장소에서 건너뛴다.

LDAP 그룹의 자리표시 멤버(cn=admin 등)가 계정이 아닌데도 observation 으로 들어와
account_observations → directory_accounts FK 위반으로 수집 배치 전체가 실패했다.
메모리 저장소는 항상, Postgres 는 MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL 일 때 검증한다.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from datetime import datetime, timezone

from mori_soc.models import AccountObservation, DirectoryAccount
from mori_soc.repositories.memory import InMemoryRepository

DATABASE_URL = os.getenv("MORI_DATABASE_URL", "").strip()
POSTGRES = os.getenv("MORI_QUERY_BACKEND", "").strip().lower() == "postgres" and bool(DATABASE_URL)
PSYCOPG = importlib.util.find_spec("psycopg") is not None
NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


def _entities():
    return [
        DirectoryAccount(account_id="ldap-acct-user", username="admin_test"),
        AccountObservation(observation_id="ao-ok", account_id="ldap-acct-user", observation_type="group_sync", observed_at=NOW),
        AccountObservation(observation_id="ao-orphan", account_id="ldap-acct-admin", observation_type="group_sync", observed_at=NOW),
    ]


class MemoryGuardTests(unittest.TestCase):
    def test_orphan_observation_ignored(self) -> None:
        repo = InMemoryRepository()
        for e in _entities():
            repo.save(e)
        self.assertEqual([o.observation_id for o in repo.snapshot().account_observations], ["ao-ok"])


@unittest.skipUnless(POSTGRES and PSYCOPG, "requires MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL")
class PostgresGuardTests(unittest.TestCase):
    _DB = "mori_obs_guard"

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
        PostgresStateRepository(cls.url).apply_schema()

    @classmethod
    def tearDownClass(cls) -> None:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        with psycopg.connect(**conninfo_to_dict(DATABASE_URL), autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()", (cls._DB,))
            cur.execute(f"DROP DATABASE IF EXISTS {cls._DB}")

    def test_orphan_observation_skipped_without_error(self) -> None:
        from mori_soc.repositories import PostgresRepository
        repo = PostgresRepository(self.url)
        for e in _entities():
            repo.save(e)   # 예전엔 ao-orphan 에서 ForeignKeyViolation
        self.assertEqual(sorted(o.observation_id for o in repo.snapshot().account_observations), ["ao-ok"])


if __name__ == "__main__":
    unittest.main()
