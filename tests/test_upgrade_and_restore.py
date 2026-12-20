"""업그레이드 · 복구 리허설 — 실제 PostgreSQL(QA 2026-12-19 · 공개 준비).

1) **업그레이드**: 이전 릴리스 태그의 schema/ 로 만든 DB(데이터 있음)에 지금 코드의 apply_schema 를 돌린다.
   모든 마이그레이션이 성공 기록되고, 예전 데이터가 남아 있고, 지금 코드가 그 DB 를 읽을 수 있어야 한다.
   (test_migration_e2e 는 "빈 DB → 현재"와 "현재 → 현재 재적용"만 본다 — 실제 사용자는 예전 버전에서 올라온다.)
2) **복구 리허설**: pg_dump(custom) → 새 DB 에 pg_restore(scripts/mori-backup.sh · mori-restore.sh 와 같은 옵션) 한 뒤
   행 수가 같고, 감사 원장의 해시 체인이 끝까지 검증돼야 한다. 백업 파일이 있다는 것과 복원이 된다는 것은 다르다.

건너뛰는 경우: Postgres 가 없을 때(로컬), 태그가 없는 얕은 체크아웃, pg_dump/pg_restore 가 PATH · MORI_PG_BIN 에 없을 때,
서버와 같은 메이저 버전의 도구가 없고 있는 도구가 서버보다 새로울 때(운영의 mori-backup.sh · mori-restore.sh 는 soc-postgres
컨테이너 안에서 서버와 같은 버전으로 돈다 — 새 클라이언트의 덤프는 옛 서버에 복원되지 않는다. 예: PG17 의
`SET transaction_timeout`). CI 는 서비스와 같은 postgres:16-alpine 이미지의 도구를 MORI_PG_BIN 으로 쓴다.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

DATABASE_URL = os.getenv("MORI_DATABASE_URL", "").strip()
POSTGRES = os.getenv("MORI_QUERY_BACKEND", "").strip().lower() == "postgres" and bool(DATABASE_URL)
PSYCOPG = importlib.util.find_spec("psycopg") is not None
_REPO = Path(__file__).resolve().parent.parent

# 업그레이드를 확인하는 출발 버전 — 새 릴리스 태그를 달면 여기에 더한다.
UPGRADE_FROM_TAGS = ("v0.5.0-alpha.2", "v0.6.0-alpha.1")


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(_REPO), *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def _pg_tool(name: str, server_major: int | None = None) -> str | None:
    """MORI_PG_BIN → 서버와 같은 메이저 버전(Debian/Ubuntu 의 /usr/lib/postgresql/<N>/bin) → PATH 순서."""
    bin_dir = os.getenv("MORI_PG_BIN", "").strip()
    if bin_dir and (Path(bin_dir) / name).exists():
        return str(Path(bin_dir) / name)
    if server_major is not None:
        same = Path(f"/usr/lib/postgresql/{server_major}/bin") / name
        if same.exists():
            return str(same)
    return shutil.which(name)


def _tool_major(path: str) -> int | None:
    """'pg_dump (PostgreSQL) 17.2 (Ubuntu …)' → 17."""
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"\)\s*(\d+)", out)
    return int(m.group(1)) if m else None


class _TempDb:
    """전용 임시 데이터베이스 — 끝나면 지운다(다른 테스트 DB 를 건드리지 않는다)."""

    def __init__(self, name: str) -> None:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict, make_conninfo
        self._psycopg = psycopg
        self._base = conninfo_to_dict(DATABASE_URL)
        self.name = name
        self.drop()
        with psycopg.connect(**self._base, autocommit=True) as conn:
            conn.execute(f"CREATE DATABASE {name}")
        self.url = make_conninfo(**{**self._base, "dbname": name})

    def drop(self) -> None:
        with self._psycopg.connect(**self._base, autocommit=True) as conn:
            conn.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                         "WHERE datname = %s AND pid <> pg_backend_pid()", (self.name,))
            conn.execute(f"DROP DATABASE IF EXISTS {self.name}")

    def run(self, sql: str, params: tuple = ()) -> list[tuple]:
        with self._psycopg.connect(self.url) as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall() if cur.description else []
            conn.commit()
        return rows


@unittest.skipUnless(POSTGRES and PSYCOPG, "requires MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL + psycopg")
class UpgradeFromTagTests(unittest.TestCase):
    def _upgrade(self, tag: str) -> None:
        listing = _git("ls-tree", "--name-only", tag, "schema/")
        if not listing:
            self.skipTest(f"git tag {tag} not available (shallow checkout?) — CI 는 fetch-depth: 0 으로 받는다")
        db = _TempDb("mori_upgrade_" + "".join(c if c.isalnum() else "_" for c in tag))
        self.addCleanup(db.drop)
        old_files = sorted(f for f in listing.split() if f.endswith(".sql"))
        for f in old_files:                                   # 예전 버전이 만든 DB
            db.run(_git("show", f"{tag}:{f}") or "")
        db.run("INSERT INTO hosts (host_id, hostname, status) VALUES ('server-old', 'old-db-01', 'online')")
        db.run("INSERT INTO alerts (alert_id, source, host_id, message, observed_at) "
               "VALUES ('al-old', 'zabbix', 'server-old', 'disk full', now())")
        had_owners = bool(db.run("SELECT to_regclass('public.ui_asset_owners')")[0][0])
        if had_owners:
            db.run("INSERT INTO ui_asset_owners (hostname, owner) VALUES ('old-db-01', '보안팀')")

        from unittest.mock import patch

        from mori_soc.repositories import (
            PostgresRepository,
            PostgresStateRepository,
            snapshot_to_query_store,
        )
        with patch.dict(os.environ, {"MORI_SCHEMA_FAIL_FAST": "true"}, clear=False):   # 한 파일이라도 실패하면 예외
            PostgresStateRepository(db.url).apply_schema()

        current = sorted(p.name for p in (_REPO / "schema").glob("*.sql"))
        applied = {r[0]: r[1] for r in db.run("SELECT version, success FROM schema_migrations")}
        self.assertEqual([v for v in current if not applied.get(v)], [], f"{tag}: 적용되지 않은 마이그레이션")
        # 예전 데이터가 그대로
        self.assertEqual(db.run("SELECT hostname, status FROM hosts WHERE host_id = 'server-old'"), [("old-db-01", "online")])
        self.assertEqual(db.run("SELECT message FROM alerts WHERE alert_id = 'al-old'"), [("disk full",)])
        if had_owners:
            self.assertEqual(db.run("SELECT owner FROM ui_asset_owners WHERE hostname = 'old-db-01'"), [("보안팀",)])
        # 뒤에 생긴 테이블이 있고, 지금 코드가 이 DB 를 읽는다
        for table in ("ui_audit_log", "schema_migrations", "ui_sessions"):
            self.assertTrue(db.run("SELECT to_regclass(%s)", (f"public.{table}",))[0][0], table)
        store = snapshot_to_query_store(PostgresRepository(db.url).snapshot())
        self.assertIn("old-db-01", [h.hostname for h in store.hosts])
        # 한 번 더 돌려도(재기동) 그대로 — 부팅마다 도는 경로
        with patch.dict(os.environ, {"MORI_SCHEMA_FAIL_FAST": "true"}, clear=False):
            PostgresStateRepository(db.url).apply_schema()
        self.assertEqual(db.run("SELECT count(*) FROM hosts"), [(1,)])

    def test_upgrade_from_each_release_tag(self) -> None:
        for tag in UPGRADE_FROM_TAGS:
            with self.subTest(tag=tag):
                self._upgrade(tag)


@unittest.skipUnless(POSTGRES and PSYCOPG, "requires MORI_QUERY_BACKEND=postgres + MORI_DATABASE_URL + psycopg")
class RestoreDrillTests(unittest.TestCase):
    def test_dump_restore_keeps_rows_and_the_audit_chain(self) -> None:
        import psycopg

        with psycopg.connect(DATABASE_URL) as conn:
            server_major = conn.info.server_version // 10000
        pg_dump, pg_restore = _pg_tool("pg_dump", server_major), _pg_tool("pg_restore", server_major)
        if not pg_dump or not pg_restore:
            self.skipTest("pg_dump/pg_restore not found (PATH 또는 MORI_PG_BIN)")
        client_major = _tool_major(pg_restore)
        if client_major is not None and client_major > server_major:
            self.skipTest(f"pg_restore {client_major} 가 서버 {server_major} 보다 새롭다 — 같은 버전 도구 필요"
                          f"(MORI_PG_BIN 또는 postgresql-client-{server_major})")
        from datetime import datetime, timedelta, timezone

        from mori_soc.api.payloads import _isoformat
        from mori_soc.api.server import _audit_entry_hash, verify_audit_chain
        from mori_soc.repositories import PostgresStateRepository

        src = _TempDb("mori_restore_src")
        self.addCleanup(src.drop)
        repo = PostgresStateRepository(src.url)
        repo.apply_schema()
        src.run("INSERT INTO hosts (host_id, hostname, status) VALUES ('server-a', 'app-01', 'online')")

        def _builder(i: int):
            def _build(head):
                prev, seq = (head["hash"], int(head["seq"]) + 1) if head else ("GENESIS", 1)
                # 시각은 서버가 원장에 쓰는 형식 그대로(_isoformat) — 저장 · 다시 읽기에서 글자가 달라지면 해시가 깨진다
                ts = _isoformat(datetime(2026, 12, 19, tzinfo=timezone.utc) + timedelta(seconds=i))
                entry = {"seq": seq, "ts": ts, "username": "admin",
                         "action": "DRILL", "detail": f"row {i}", "prev_hash": prev}
                entry["hash"] = _audit_entry_hash(prev, entry)
                return entry
            return _build
        for i in range(5):
            repo.chained_append("audit", _builder(i))

        with tempfile.TemporaryDirectory() as tmp:
            dump = str(Path(tmp) / "drill.dump")
            done = subprocess.run([pg_dump, "--format=custom", "--no-owner", "--no-acl", "-f", dump, src.url],
                                  capture_output=True, text=True, timeout=120)
            if done.returncode != 0 and "version mismatch" in done.stderr:
                self.skipTest("pg_dump 가 서버보다 낮은 버전 — 같은 버전 이상의 클라이언트가 필요")
            self.assertEqual(done.returncode, 0, done.stderr[-400:])
            dst = _TempDb("mori_restore_dst")
            self.addCleanup(dst.drop)
            done = subprocess.run([pg_restore, "--no-owner", "--no-acl", "--single-transaction", "--exit-on-error",
                                   "-d", dst.url, dump], capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr[-400:])

        for table in ("hosts", "ui_audit_log", "schema_migrations"):
            self.assertEqual(dst.run(f"SELECT count(*) FROM {table}"), src.run(f"SELECT count(*) FROM {table}"), table)
        # 복원한 원장이 처음부터 끝까지 이어진다
        restored = PostgresStateRepository(dst.url)
        entries = restored.load_audit_events(limit=100)
        result = verify_audit_chain(entries, full=True)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["count"], 5)
        # 복원한 DB 에 원장을 이어 쓸 수 있다(append-only 트리거 · 시퀀스가 살아 있다)
        restored.chained_append("audit", _builder(9))
        self.assertEqual(dst.run("SELECT count(*) FROM ui_audit_log"), [(6,)])
        # … 그리고 고칠 수는 없다
        with self.assertRaises(Exception):
            dst.run("UPDATE ui_audit_log SET detail = 'x' WHERE seq = 1")


if __name__ == "__main__":
    unittest.main()
