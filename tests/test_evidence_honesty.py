"""B3 회귀 — 증적 소스 없는·draft 통제는 일괄 스냅샷에서 건너뛰고, 기존 기록은 참고 기록으로 재분류."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from mori_soc.api.routes.compliance import (
    bulk_snapshot_targets,
    counts_as_evidence,
    snapshot_eligible,
    unmapped_snapshot_records,
)

try:
    import fastapi  # noqa: F401
    _FASTAPI = True
except ImportError:  # pragma: no cover
    _FASTAPI = False

CATALOG = {"controls": [
    {"id": "2.9.1", "evidence_sources": ["zabbix"], "status": "active"},
    {"id": "1.1.1", "evidence_sources": [], "status": "draft"},
    {"id": "2.1.1", "evidence_sources": ["fleet"], "status": "draft"},
]}


class HelperTests(unittest.TestCase):
    def test_only_sourced_non_draft_controls_are_targets(self) -> None:
        self.assertEqual(bulk_snapshot_targets(CATALOG), ["2.9.1"])
        self.assertFalse(snapshot_eligible({"id": "x", "evidence_sources": []}))

    def test_unmapped_auto_records_selected_manual_kept(self) -> None:
        ev = {
            "a": {"id": "a", "control_id": "1.1.1", "source": "auto"},
            "b": {"id": "b", "control_id": "2.9.1", "source": "auto"},
            "c": {"id": "c", "control_id": "1.1.1", "source": "manual"},
            "d": {"id": "d", "control_id": "2.1.1", "source": "auto"},
        }
        self.assertEqual([r["id"] for r in unmapped_snapshot_records(ev, CATALOG)], ["a", "d"])

    def test_reference_does_not_count(self) -> None:
        self.assertFalse(counts_as_evidence({"source": "reference"}))
        self.assertTrue(counts_as_evidence({"source": "auto"}))


@unittest.skipUnless(_FASTAPI, "requires fastapi")
class RouteTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        _LOGIN_FAILURES.clear()
        env = patch.dict(os.environ, {
            "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
            "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100",
            "MORI_INGEST_TOKEN": "", "MORI_DATABASE_URL": ""}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        self.app = create_app(QueryService(InMemoryQueryStore()))
        self.c = TestClient(self.app)
        self.assertEqual(self.c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)

    def test_bulk_all_skips_unmapped_and_reclassify(self) -> None:
        r = self.c.post("/controls/evidence-snapshot/config", json={"schedule": "off", "scope": "all"})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.c.post("/controls/evidence-snapshot/run", json={})
        self.assertEqual(r.status_code, 200, r.text)
        # 1.1.1(소스 없음·draft)은 일괄 스냅샷 대상이 아니다 → 재분류 대상도 0
        dry = self.c.post("/controls/evidence/reclassify-unmapped", json={}).json()
        self.assertNotIn("1.1.1", dry["controls"])
        before = dry["count"]
        # 사람이 1.1.1 에 자동 스냅샷을 찍었다면 → 재분류 대상
        self.assertEqual(self.c.post("/controls/detail/1.1.1/evidence-records/auto").status_code, 200)
        dry = self.c.post("/controls/evidence/reclassify-unmapped", json={}).json()
        self.assertIn("1.1.1", dry["controls"])
        self.assertEqual(dry["count"], before + 1)
        done = self.c.post("/controls/evidence/reclassify-unmapped", json={"apply": True}).json()
        self.assertTrue(done["apply"])
        again = self.c.post("/controls/evidence/reclassify-unmapped", json={}).json()
        self.assertEqual(again["count"], 0)   # 이미 reference — 다시 잡히지 않는다

    def test_audit_verify_declares_scope(self) -> None:
        # B4 — 검증 범위가 행동 감사로그임을 응답에 싣는다(프론트가 "DB 전체"로 과장하지 않게)
        d = self.c.get("/admin/audit-log/verify").json()
        self.assertEqual(d.get("scope"), "action_audit")
        from mori_soc.api.i18n import _ADMIN_I18N
        self.assertIn("행동 감사로그", _ADMIN_I18N["ko"]["admin.log.chain_ok"])
        self.assertIn("admin.log.chain_scope_note", _ADMIN_I18N["en"])

    def test_pdca_reports_controls_with_evidence(self) -> None:
        # B18 — 점검 결과가 없어도 증적이 연결된 통제 수를 따로 싣는다
        self.assertEqual(self.c.get("/compliance/pdca").json().get("controls_with_evidence"), 0)
        self.assertEqual(self.c.post("/controls/detail/2.9.1/evidence-records/auto").status_code, 200)
        self.assertEqual(self.c.get("/compliance/pdca").json().get("controls_with_evidence"), 1)

    def test_reclassify_admin_only(self) -> None:
        from fastapi.testclient import TestClient
        sec = TestClient(self.app)
        self.assertEqual(sec.post("/auth/login", json={"username": "security", "password": "1234"}).status_code, 200)
        self.assertEqual(sec.post("/controls/evidence/reclassify-unmapped", json={}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
