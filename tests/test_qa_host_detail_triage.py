"""QA N8·N9·N11 회귀 — 호스트 상세의 미연결 계정 호스트 안내, 조치현황 항목의 패키지·버킷, 경보 처리 저장 1회 = 이력 1건."""
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from mori_soc.services.metrics import unlinked_account_hosts


class UnlinkedAccountHostsTests(unittest.TestCase):
    def test_caps_list_and_keeps_total(self) -> None:
        inv = {h: [] for h in ("ubuntu", "e", "d", "c", "SRV-01")}
        out = unlinked_account_hosts(inv, {"srv-01"})
        self.assertEqual(out, {"inventory_hosts": 5, "unlinked_hosts": ["c", "d", "e"], "unlinked_total": 4})

    def test_empty_inventory_and_unknown_assets(self) -> None:
        self.assertEqual(unlinked_account_hosts({}, set()), {"inventory_hosts": 0, "unlinked_hosts": [], "unlinked_total": 0})
        # 자산 조회 실패(None) — 미연결이라고 단정하지 않는다
        self.assertEqual(unlinked_account_hosts({"ubuntu": []}, None)["unlinked_hosts"], [])


class HostDetailRoutesTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.models.entities import Alert, Host, Vulnerability
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        now = datetime.now(tz=timezone.utc)
        vuln = lambda i, pkg, ver: Vulnerability(   # noqa: E731
            vuln_id=f"v{i}", host_id="host-1", detected_at=now, source="trivy", cve="CVE-2026-78410", severity="high",
            package_name=pkg, installed_version=ver, fixed_version="9.9")
        store = InMemoryQueryStore(
            hosts=[Host(host_id="host-1", hostname="srv-01", status="online", last_seen_at=now)],
            vulnerabilities=[vuln(1, "libssl3", "3.0.2"), vuln(2, "openssl", "3.0.2")],
            alerts=[Alert(alert_id="alert-1", source="zabbix", host_id="host-1", observed_at=now, message="CPU high", severity="high")],
        )
        env = {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_LDAP_ENABLED": ""}
        with patch.dict(os.environ, env, clear=False):
            self.client = TestClient(create_app(QueryService(store)))

    def test_remediation_items_carry_package_and_named_buckets(self) -> None:
        body = self.client.get("/dashboard/host-remediation/srv-01").json()
        self.assertEqual(set(body["buckets"]), {"exception_expired", "overdue", "no_plan", "planned", "alerts"})
        items = body["buckets"]["no_plan"]["items"]     # 계획도 예외도 없는 취약점 — 같은 CVE 두 줄이 패키지로 구분된다
        self.assertEqual({(i["label"], i["package_name"], i["installed_version"], i["fixed_version"]) for i in items},
                         {("CVE-2026-78410", "libssl3", "3.0.2", "9.9"), ("CVE-2026-78410", "openssl", "3.0.2", "9.9")})
        self.assertEqual([i["id"] for i in body["buckets"]["alerts"]["items"]], ["alert-1"])
        self.assertEqual(body["total"], 3)

    def test_host_accounts_explain_unlinked_collection_host(self) -> None:
        empty = self.client.get("/accounts/host/srv-01").json()
        self.assertEqual((empty["count"], empty["inventory_hosts"], empty["unlinked_hosts"]), (0, 0, []))   # 정말 수집 없음
        with patch.dict(os.environ, {"MORI_INGEST_TOKEN": "s3cret"}, clear=False):
            r = self.client.post("/ingest/accounts", headers={"Authorization": "Bearer s3cret"},
                                 json={"hostname": "ubuntu", "accounts": [{"username": "ops", "uid": "1001"}]})
        self.assertEqual(r.status_code, 200, r.text)
        body = self.client.get("/accounts/host/srv-01").json()
        self.assertEqual((body["count"], body["inventory_hosts"], body["unlinked_hosts"], body["unlinked_total"]), (0, 1, ["ubuntu"], 1))

    def test_triage_save_is_one_request_one_history_entry(self) -> None:
        # 화면은 상태 · 담당자 · 메모를 [저장] 한 번(PATCH 1회)에 보낸다 — 처리 이력도 감사 로그도 1건
        r = self.client.patch("/alerts/alert-1/triage", json={"status": "resolved", "analyst": "kim", "note": "조치함"})
        self.assertEqual(r.status_code, 200, r.text)
        hist = r.json()["triage"]["history"]
        self.assertEqual([(h["to_status"], h["analyst"], h["note"]) for h in hist], [("resolved", "kim", "조치함")])
        logs = [l for l in self.client.get("/admin/logs").json()["logs"] if l["category"] == "triage" and l["target"] == "alert-1"]
        self.assertEqual(len(logs), 1)


if __name__ == "__main__":
    unittest.main()
