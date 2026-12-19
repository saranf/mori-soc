"""B16·B17·B23 회귀 — 계정 호스트↔자산 대사, cron 토큰 평문 금지, 로그인 불가 시스템 계정 특권 오탐."""
from __future__ import annotations

import unittest
from datetime import datetime, timezone
from pathlib import Path

from mori_soc.api.payloads import build_crosscheck_payload
from mori_soc.models import Host, HostAlias
from mori_soc.services.account_recon import (
    is_system_account,
    normalize_account,
    reconcile,
)
from mori_soc.services.query_service import InMemoryQueryStore, QueryService

NOW = datetime.now(tz=timezone.utc)


class AccountHostMappingTests(unittest.TestCase):
    def _cov(self, account_hosts):
        store = InMemoryQueryStore(
            hosts=[Host(host_id="server-rohee", hostname="rohee · rohigraphy.co.kr", status="online", last_seen_at=NOW)],
            host_aliases=[HostAlias(alias_id="a", host_id="server-rohee", source="zabbix", alias_type="host", alias_value="rohee-rohigraphy")])
        chk = next(c for c in build_crosscheck_payload(QueryService(store), account_hosts=account_hosts)["checks"]
                   if c["id"] == "source_coverage")
        return chk

    def test_unmatched_account_host_counts_as_unmapped(self) -> None:
        chk = self._cov(["ubuntu"])                       # 예전엔 미매핑 0
        self.assertEqual(chk["account_unmapped"], ["ubuntu"])
        self.assertEqual(chk["uncovered_hosts"], 1)

    def test_alias_match_is_linked(self) -> None:
        chk = self._cov(["Rohee-Rohigraphy"])             # Zabbix technical name(별칭)과 대소문자 무관 일치
        self.assertEqual(chk["account_unmapped_count"], 0)
        self.assertEqual(chk["uncovered_hosts"], 0)


class SystemAccountTests(unittest.TestCase):
    def test_nologin_adm_member_is_not_orphan_priv(self) -> None:
        syslog = normalize_account({"username": "syslog", "uid": "104", "shell": "/usr/sbin/nologin", "groups": ["adm"]}, "server")
        human = normalize_account({"username": "ops", "uid": "1001", "shell": "/bin/bash", "groups": ["adm"]}, "server")
        root = normalize_account({"username": "root", "uid": "0", "shell": "/usr/sbin/nologin"}, "server")
        self.assertTrue(is_system_account(syslog))
        self.assertFalse(is_system_account(root))            # uid 0 은 항상 특권으로 본다
        res = reconcile({"ubuntu": [syslog, human, root]}, [], [], now=NOW, dormant_days=90)
        tags = {r["username"]: r["findings"] for r in res["accounts"]}
        self.assertNotIn("orphan_priv", tags["syslog"])       # 예전엔 미등록 특권으로 잡혔다
        self.assertIn("orphan_priv", tags["ops"])
        # root(uid 0)는 숨기지 않되 '미등록 특권'과 구분한다 — 기본 관리자 계정 · 등록 필요
        self.assertEqual(tags["root"], ["builtin_admin"])
        self.assertTrue(next(r for r in res["accounts"] if r["username"] == "syslog")["system_account"])


class CronTokenTests(unittest.TestCase):
    def test_token_not_written_to_crontab(self) -> None:
        src = (Path(__file__).resolve().parent.parent / "scripts" / "mori-collect-accounts.sh").read_text(encoding="utf-8")
        cron_line = next(ln for ln in src.splitlines() if ln.strip().startswith("CRON_LINE="))
        self.assertNotIn("INGEST_TOKEN", cron_line)
        self.assertIn("ENV_FILE", cron_line)
        self.assertIn("umask 077", src)


if __name__ == "__main__":
    unittest.main()
