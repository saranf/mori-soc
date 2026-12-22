"""BUG-01/02 회귀 — 재분류는 원본 기록·content_hash 를 건드리지 않고 분류만 바꾼다. apply 는 boolean 만."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import unittest
import uuid
from unittest.mock import patch

from mori_soc.api.routes.compliance import counts_as_evidence, unmapped_snapshot_records
from mori_soc.services.evidence import (
    classify_as_reference,
    content_hash,
    is_reference_record,
)

_FASTAPI = importlib.util.find_spec("fastapi") is not None
DATABASE_URL = os.getenv("MORI_DATABASE_URL", "").strip()
POSTGRES_STATE = (os.getenv("MORI_QUERY_BACKEND", "postgres" if DATABASE_URL else "memory").strip().lower()
                  == "postgres" and bool(DATABASE_URL) and importlib.util.find_spec("psycopg") is not None)
URL = "/controls/evidence/reclassify-unmapped"


class HelperTests(unittest.TestCase):
    def test_classify_keeps_content_and_is_idempotent(self) -> None:
        rec = {"id": "a", "control_id": "1.1.1", "source": "auto", "reference": "auto:auto"}
        h = content_hash(rec)
        self.assertTrue(classify_as_reference(rec, by="admin", reason="why", at="2026-01-01T00:00:00Z"))
        self.assertEqual((rec["source"], rec["reference"], content_hash(rec)), ("auto", "auto:auto", h))
        self.assertEqual(rec["classification_history"], [
            {"at": "2026-01-01T00:00:00Z", "by": "admin", "reason": "why", "from": "evidence", "to": "reference"}])
        self.assertFalse(classify_as_reference(rec, by="x", reason="again", at="2027-01-01T00:00:00Z"))
        self.assertEqual(len(rec["classification_history"]), 1)

    def test_legacy_mutated_record_still_reference(self) -> None:
        legacy = {"id": "l", "control_id": "1.1.1", "source": "reference"}   # 예전 코드가 source 를 덮어쓴 기록
        self.assertTrue(is_reference_record(legacy))
        self.assertFalse(counts_as_evidence(legacy))
        self.assertFalse(classify_as_reference(legacy, by="a", reason="r", at="t"))
        self.assertNotIn("classification_history", legacy)
        self.assertEqual(unmapped_snapshot_records({"l": legacy}, {"controls": []}), [])


@unittest.skipUnless(_FASTAPI, "requires fastapi")
class RouteTests(unittest.TestCase):
    def setUp(self) -> None:
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        _LOGIN_FAILURES.clear()
        env = patch.dict(os.environ, {
            "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
            "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100",
            "MORI_INGEST_TOKEN": "", "MORI_DATABASE_URL": ""}, clear=False)
        env.start()
        self.addCleanup(env.stop)

        self.repo = InMemoryStateRepository()
        # 1.1.1 = 증적 소스 없음·draft 통제에 예전 코드가 남긴 자동 스냅샷 → 재분류 대상
        # (지금은 근거 소스 없는 통제에 스냅샷을 만들지 않으므로 저장소에 직접 넣는다). 2.9.1 = 정상(수기) 증적.
        from mori_soc.services.evidence import stamp_evidence
        self.repo.save_control_evidence("old-auto", stamp_evidence({
            "id": "old-auto", "control_id": "1.1.1", "title": "실증적 자동 스냅샷 (2026-12-01)", "body": "■ 통제",
            "collected_by": "admin", "collected_at": "2026-12-01", "reference": "auto:auto 라이브 증적 스냅샷",
            "source": "auto", "created_at": "2026-12-01T00:00:00+00:00", "created_by": "admin"}))
        self.c = self._client()
        self.assertEqual(self.c.post("/controls/detail/2.9.1/evidence-records", json={"title": "변경 승인 대장"}).status_code, 200)

    def _client(self):
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        c = TestClient(create_app(QueryService(InMemoryQueryStore()), state_repo=self.repo))
        self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
        return c

    def _stored(self) -> dict:
        return self.repo.load_control_evidence()

    def _assert_hashes_match(self) -> None:
        for rec in self._stored().values():
            self.assertEqual(rec["content_hash"], content_hash(rec), rec["id"])

    def test_apply_must_be_json_boolean(self) -> None:
        before = self._stored()
        for bad in ("false", "true", 1, 0, None, []):
            r = self.c.post(URL, json={"apply": bad})
            self.assertEqual(r.status_code, 400, (bad, r.text))
            self.assertIn("boolean", r.json()["detail"])
        self.assertEqual(self._stored(), before)
        for body in ({}, {"apply": False}):
            dry = self.c.post(URL, json=body).json()
            self.assertEqual((dry["apply"], dry["count"], dry["controls"]), (False, 1, ["1.1.1"]))
        self.assertEqual(self._stored(), before)
        done = self.c.post(URL, json={"apply": True}).json()
        self.assertEqual((done["apply"], done["count"], done["controls"]), (True, 1, ["1.1.1"]))
        self.assertNotEqual(self._stored(), before)

    def test_boot_cleanup_reclassifies_as_system_and_is_idempotent(self) -> None:
        self.assertEqual(self.c.get("/compliance/pdca").json()["controls_with_evidence"], 2)
        out = self.c.app.state.boot_data_cleanup()
        self.assertEqual(out["evidence_reclassified"], 1)
        self.assertEqual(self.c.get("/compliance/pdca").json()["controls_with_evidence"], 1)
        self._assert_hashes_match()
        (rec,) = [r for r in self._stored().values() if r["control_id"] == "1.1.1"]
        self.assertEqual((rec["classification"], rec["classification_history"][0]["by"]), ("reference", "system"))
        self.assertEqual(self.c.app.state.boot_data_cleanup()["evidence_reclassified"], 0)   # 멱등
        self.assertEqual(len(rec["classification_history"]), 1)

    def test_reclassify_preserves_record_and_hash(self) -> None:
        before = self._stored()
        self._assert_hashes_match()
        self.assertEqual(self.c.get("/compliance/pdca").json()["controls_with_evidence"], 2)
        self.c.post(URL, json={"apply": True})
        after = self._stored()
        self._assert_hashes_match()
        for rid, old in before.items():
            new = after[rid]
            for k in ("source", "reference", "content_hash", "version", "body", "title"):
                self.assertEqual(new[k], old[k], k)
            if old["control_id"] == "1.1.1":
                self.assertEqual(new["classification"], "reference")
                (h,) = new["classification_history"]
                self.assertEqual((h["by"], h["from"], h["to"]), ("admin", "evidence", "reference"))
                self.assertTrue(h["reason"])
                self.assertRegex(h["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
            else:
                self.assertNotIn("classification", new)
        # 집계에서 빠진다
        self.assertEqual(self.c.get("/compliance/pdca").json()["controls_with_evidence"], 1)
        fresh = {f["control_id"] for f in self.c.get("/controls/evidence-freshness").json()["controls"]}
        self.assertEqual(fresh, {"2.9.1"})
        # 멱등 — 다시 apply 해도 대상 0, 이력 추가 없음
        again = self.c.post(URL, json={"apply": True}).json()
        self.assertEqual(again["count"], 0)
        self.assertEqual(self._stored(), after)

    def test_survives_restart_and_legacy_record_excluded(self) -> None:
        self.c.post(URL, json={"apply": True})
        # 예전 코드가 source 를 덮어쓴 레거시 기록이 저장소에 남아 있는 상황
        self.repo.save_control_evidence("legacy", {"id": "legacy", "control_id": "2.1.1", "source": "reference",
                                                   "title": "old", "collected_at": "2026-01-01"})
        c2 = self._client()   # 같은 저장소로 새 app = 재시작
        self.assertEqual(c2.get("/compliance/pdca").json()["controls_with_evidence"], 1)
        self.assertEqual(c2.post(URL, json={"apply": True}).json()["count"], 0)
        self.repo.delete_control_evidence("legacy")   # 레거시 기록엔 저장 해시가 없다
        self._assert_hashes_match()

    def test_reclassifying_approved_record_falls_back_to_draft(self) -> None:
        # 참고 기록은 증적 집합이 아니다 → 승인된 집합에서 빠지면 상태는 정직하게 draft.
        from mori_soc.services.evidence_approval import build_approval
        (rec,) = [r for r in self._stored().values() if r["control_id"] == "1.1.1"]
        set_hash = hashlib.sha1(rec["content_hash"].encode()).hexdigest()
        ap = build_approval(
            control_id="1.1.1", evidence_id=rec["id"], content_hash=set_hash, version="", status="approved", actor="admin",
            now="2026-01-01T00:00:00+00:00")
        self.repo.save_evidence_approval(ap["approval_id"], ap)
        self.assertEqual(self.c.get("/controls/evidence/1.1.1/approvals").json()["current_status"], "approved")
        self.c.post(URL, json={"apply": True})
        r = self.c.get("/controls/evidence/1.1.1/approvals")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["current_status"], "draft")
        self.assertEqual(len(r.json()["approvals"]), 1)   # 승인본 자체는 보존


@unittest.skipUnless(POSTGRES_STATE, "requires Postgres operational-state backend + psycopg")
class PostgresRoundTripTests(unittest.TestCase):
    def test_classification_round_trip(self) -> None:
        from mori_soc.repositories.state_postgres import PostgresStateRepository
        repo = PostgresStateRepository(DATABASE_URL)
        repo.apply_schema()   # 032 포함
        rid = f"reclass-{uuid.uuid4()}"
        self.addCleanup(repo.delete_control_evidence, rid)
        rec = {"id": rid, "control_id": "1.1.1", "title": "t", "body": "b", "collected_by": "u",
               "collected_at": "2026-01-01", "reference": "auto:auto 라이브 증적 스냅샷", "source": "auto",
               "created_by": "u"}
        repo.save_control_evidence(rid, rec)
        self.assertNotIn("classification", repo.load_control_evidence()[rid])
        h = content_hash(rec)
        classify_as_reference(rec, by="admin", reason="why", at="2026-01-02T00:00:00Z")
        repo.save_control_evidence(rid, rec)
        got = PostgresStateRepository(DATABASE_URL).load_control_evidence()[rid]
        self.assertEqual((got["source"], got["reference"]), ("auto", rec["reference"]))
        self.assertEqual(content_hash(got), h)
        self.assertEqual(got["classification"], "reference")
        self.assertEqual(got["classification_history"], rec["classification_history"])
        self.assertTrue(is_reference_record(got))

    def test_non_column_fields_and_hash_survive_reload(self) -> None:
        # repo·commit·findings_count 등은 컬럼이 없다 — extra(036)로 보존돼야 재시작 뒤 content_hash 가 같다.
        from mori_soc.repositories.state_postgres import PostgresStateRepository
        from mori_soc.services.evidence import stamp_evidence
        repo = PostgresStateRepository(DATABASE_URL)
        repo.apply_schema()
        rid = f"cr-{uuid.uuid4()}"
        self.addCleanup(repo.delete_control_evidence, rid)
        rec = stamp_evidence({"id": rid, "control_id": "2.8.5", "title": "scan", "body": "b", "collected_by": "ci",
                              "collected_at": "2026-01-01", "reference": "", "source": "code_review",
                              "repo": "org/app", "commit": "abc123", "findings_count": 3, "verified": True,
                              "source_event_id": "run-1", "summary": "s"})
        repo.save_control_evidence(rid, rec)
        got = PostgresStateRepository(DATABASE_URL).load_control_evidence()[rid]
        self.assertEqual((got["repo"], got["commit"], got["findings_count"]), ("org/app", "abc123", 3))
        self.assertEqual(got["content_hash"], rec["content_hash"])
        self.assertEqual(content_hash(got), rec["content_hash"])   # 부팅 재스탬프와도 일치


if __name__ == "__main__":
    unittest.main()
