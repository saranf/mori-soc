"""계정 수집 호스트 ↔ 자산 연결 — 이름이 달라 저절로 이어지지 않을 때 관리자가 직접 잇는다.

QA(2026-12-19): 계정 데이터의 호스트는 ``ubuntu``, 자산은 ``rohee · rohigraphy.co.kr``. 이름이 달라 호스트 상세의
로컬 계정이 비고, 그 호스트가 "미매핑 자산"으로 세였다. 수집 쪽을 바로 고칠 수 없을 때 화면에서 연결한다.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from mori_soc.models import Host, HostAlias
from mori_soc.services.metrics import (
    HOST_LINK_PREFIX,
    asset_hostname,
    asset_name_keys,
    build_metric_snapshot,
    host_links,
)
from mori_soc.services.query_service import InMemoryQueryStore, QueryService

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
NOW = datetime.now(tz=timezone.utc)
ASSET = "rohee · rohigraphy.co.kr"

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "",
}


def _store() -> InMemoryQueryStore:
    return InMemoryQueryStore(
        hosts=[Host("server-rohee", ASSET, status="online", last_seen_at=NOW),
               Host("server-zbx", "zabbix-server", status="offline", last_seen_at=NOW)],
        host_aliases=[HostAlias("a1", "server-rohee", "zabbix", "host", "rohee"),
                      HostAlias("a2", "server-zbx", "zabbix", "host", "zabbix-server")])


class HostLinkRuleTests(unittest.TestCase):
    def test_links_are_read_from_settings(self) -> None:
        settings = {HOST_LINK_PREFIX + "Ubuntu": ASSET, HOST_LINK_PREFIX + "gone": "", "other": "x"}
        self.assertEqual(host_links(settings), {"ubuntu": ASSET})        # 빈 값 = 연결 없음, 키는 소문자
        self.assertEqual(host_links(None), {})

    def test_linked_key_counts_as_an_asset_name_only_while_the_asset_exists(self) -> None:
        store = _store()
        self.assertNotIn("ubuntu", asset_name_keys(store))
        self.assertIn("ubuntu", asset_name_keys(store, {HOST_LINK_PREFIX + "ubuntu": ASSET}))
        self.assertNotIn("ubuntu", asset_name_keys(store, {HOST_LINK_PREFIX + "ubuntu": "decommissioned-host"}))

    def test_asset_hostname_resolves_any_name(self) -> None:
        store = _store()
        for name in (ASSET, "SERVER-ROHEE", "Rohee"):                    # 호스트명 · host_id · 별칭(대소문자 무시)
            self.assertEqual(asset_hostname(store, name), ASSET, name)
        self.assertIsNone(asset_hostname(store, "ubuntu"))
        self.assertIsNone(asset_hostname(store, ""))

    def test_linked_host_is_no_longer_an_unmapped_asset(self) -> None:
        store = _store()
        before = build_metric_snapshot(store, host_accounts={"ubuntu": []})
        after = build_metric_snapshot(store, host_accounts={"ubuntu": []}, settings={HOST_LINK_PREFIX + "ubuntu": ASSET})
        self.assertEqual(before.reconciliation.account_unmapped, ["ubuntu"])
        self.assertEqual(after.reconciliation.account_unmapped, [])
        self.assertEqual(before.gaps.gaps["unmapped_assets"] - after.gaps.gaps["unmapped_assets"], 1)


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class HostLinkRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository

        _LOGIN_FAILURES.clear()
        p = patch.dict(os.environ, _ENV, clear=False)
        p.start()
        self.addCleanup(p.stop)
        self.repo = InMemoryStateRepository()
        self.app = create_app(QueryService(_store()), state_repo=self.repo)
        self.TestClient = TestClient
        self.admin = self._login("admin")
        r = self.admin.post("/ingest/accounts", json={"hostname": "ubuntu", "accounts": [
            {"username": "root", "uid": "0"}, {"username": "deploy", "uid": "1001", "groups": ["sudo"]}]})
        self.assertEqual(r.status_code, 200, r.text)

    def _login(self, user: str):
        c = self.TestClient(self.app)
        self.assertEqual(c.post("/auth/login", json={"username": user, "password": "1234"}).status_code, 200, user)
        return c

    def _host(self, name: str = "rohee") -> dict:
        r = self.admin.get(f"/accounts/host/{name}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_before_linking_the_asset_shows_no_accounts_and_names_the_unlinked_host(self) -> None:
        got = self._host()
        self.assertEqual((got["count"], got["unlinked_hosts"], got["linked_hosts"], got["can_link"]), (0, ["ubuntu"], [], True))
        row = next(a for a in self.admin.get("/accounts/overview").json()["accounts"] if a["host_key"] == "ubuntu")
        self.assertEqual((row["asset_linked"], row["linked_asset"]), (False, ""))

    def test_link_then_the_asset_shows_those_accounts(self) -> None:
        r = self.admin.put("/accounts/host-links/ubuntu", json={"asset": "rohee"})   # 별칭으로 지정해도 호스트명으로 저장
        self.assertEqual((r.status_code, r.json()["asset"]), (200, ASSET), r.text)
        for name in ("rohee", "server-rohee"):
            got = self._host(name)
            self.assertEqual((got["count"], got["linked_hosts"], got["unlinked_total"]), (2, ["ubuntu"], 0), name)
        self.assertEqual(self._host("zabbix-server")["count"], 0)                   # 다른 자산에는 붙지 않는다
        row = next(a for a in self.admin.get("/accounts/overview").json()["accounts"] if a["host_key"] == "ubuntu")
        self.assertEqual((row["asset_linked"], row["linked_asset"]), (True, ASSET))
        self.assertEqual(self.repo.load_settings().get(HOST_LINK_PREFIX + "ubuntu"), ASSET)   # 재시작 뒤에도 남는다
        priv = self.admin.get("/accounts/host/rohee/privileged").json()
        self.assertEqual(sorted(p["username"] for p in priv["privileged"]), ["deploy", "root"])
        logs = self.admin.get("/admin/action-audit-log", params={"limit": 50}).json()["logs"]
        link = next(e for e in logs if e["action"] == "ACCOUNT_HOST_LINK")
        self.assertEqual((link["username"], link["detail"]), ("admin", f"ubuntu → {ASSET}"))
        self.assertEqual(self.admin.get("/accounts/host-links").json()["links"], [{"host_key": "ubuntu", "asset": ASSET}])

    def test_unlink_restores_the_previous_state(self) -> None:
        self.admin.put("/accounts/host-links/ubuntu", json={"asset": ASSET})
        self.assertEqual(self.admin.delete("/accounts/host-links/ubuntu").status_code, 200)
        got = self._host()
        self.assertEqual((got["count"], got["unlinked_hosts"], got["linked_hosts"]), (0, ["ubuntu"], []))
        self.assertEqual(self.admin.delete("/accounts/host-links/ubuntu").status_code, 404)   # 이미 없다
        actions = [e["action"] for e in self.admin.get("/admin/action-audit-log", params={"limit": 50}).json()["logs"]]
        self.assertEqual(actions.count("ACCOUNT_HOST_UNLINK"), 1)

    def test_validation_and_permissions(self) -> None:
        self.assertEqual(self.admin.put("/accounts/host-links/ubuntu", json={"asset": "no-such-asset"}).status_code, 404)
        self.assertEqual(self.admin.put("/accounts/host-links/never-collected", json={"asset": "rohee"}).status_code, 404)
        self.admin.post("/ingest/accounts", json={"hostname": "zabbix-server", "accounts": [{"username": "root", "uid": "0"}]})
        self.assertEqual(self.admin.put("/accounts/host-links/zabbix-server", json={"asset": "rohee"}).status_code, 400)
        monitor = self._login("monitor")                                             # 쓰기는 admin · security 만
        self.assertEqual(monitor.put("/accounts/host-links/ubuntu", json={"asset": "rohee"}).status_code, 403)
        self.assertEqual(monitor.delete("/accounts/host-links/ubuntu").status_code, 403)
        self.assertEqual(self._login("security").put("/accounts/host-links/ubuntu", json={"asset": "rohee"}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
