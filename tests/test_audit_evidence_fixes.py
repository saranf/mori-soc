"""2026-12-04 감사 지적 회귀 — 증적 승인 우회·승인본 삭제/덮어쓰기·체인 앞부분 삭제·감사 기록 실패."""
from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from mori_soc.api.server import _audit_entry_hash, create_app, verify_audit_chain
from mori_soc.repositories.state_memory import InMemoryStateRepository
from mori_soc.services.control_governance import (
    build_governance_event,
    verify_governance_chain,
)
from mori_soc.services.evidence_approval import (
    can_transition,
    evidence_set_hash,
    verify_approval_snapshot,
)
from mori_soc.services.query_service import InMemoryQueryStore, QueryService


class _Repo(InMemoryStateRepository):
    """감사로그를 실제로 보관하고, 체인 append 실패를 흉내 낼 수 있는 저장소."""

    def __init__(self) -> None:
        super().__init__()
        self.audit: list[dict[str, Any]] = []
        self.fail: set[str] = set()

    def chained_append(self, chain: str, build: Any) -> dict[str, Any]:
        if chain in self.fail:
            raise RuntimeError("db down")
        return super().chained_append(chain, build)

    def append_audit_event(self, entry: dict[str, Any]) -> None:
        self.audit.append(dict(entry))

    def load_audit_events(self, limit: int = 2000) -> list[dict[str, Any]]:
        return [dict(e) for e in self.audit[-limit:]]

    def latest_audit_event(self) -> dict[str, Any] | None:
        return dict(self.audit[-1]) if self.audit else None


def _client(repo: Any = None) -> TestClient:
    with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": ""}, clear=False):
        return TestClient(create_app(QueryService(InMemoryQueryStore()), state_repo=repo))


def _audit_chain(n: int) -> list[dict[str, Any]]:
    log: list[dict[str, Any]] = []
    for i in range(1, n + 1):
        prev = log[-1]["hash"] if log else "GENESIS"
        e = {"seq": i, "ts": f"2026-01-01T00:00:0{i}Z", "username": "u", "action": "LOGIN",
             "detail": f"d{i}", "prev_hash": prev}
        e["hash"] = _audit_entry_hash(prev, e)
        log.append(e)
    return log


class EvidenceApprovalTests(unittest.TestCase):
    def _approved(self, c: TestClient, cid: str = "1.1.1") -> str:
        rec = c.post(f"/controls/detail/{cid}/evidence-records", json={"title": "정책서"}).json()
        self.assertEqual(c.post(f"/controls/evidence/{cid}/transition", json={"target": "reviewed"}).status_code, 200)
        r = c.post(f"/controls/evidence/{cid}/transition", json={"target": "approved"})
        self.assertEqual(r.status_code, 200, r.text)   # #3: 인메모리에서도 reviewed 가 저장돼야 승인 가능
        return rec["id"]

    def test_approved_status_survives_restart_without_stored_content_hash(self) -> None:
        class _NoHashRepo(InMemoryStateRepository):   # Postgres control_evidence 에는 content_hash 컬럼이 없다
            def load_control_evidence(self) -> dict[str, dict[str, Any]]:
                keep = ("id", "control_id", "title", "body", "collected_by", "collected_at",
                        "reference", "created_at", "created_by", "source")
                return {k: {f: v.get(f) for f in keep} for k, v in super().load_control_evidence().items()}
        repo = _NoHashRepo()
        self._approved(_client(repo))
        self.assertEqual(_client(repo).get("/controls/evidence/1.1.1/approvals").json()["current_status"], "approved")

    def test_reference_record_stays_outside_approved_set_across_restart(self) -> None:
        # 참고 기록(classification=reference)은 증적 집합 밖: 해시·스냅샷·삭제 잠금 모두 대상이 아니다.
        repo = InMemoryStateRepository()
        hist = [{"at": "2026-01-01T00:00:00Z", "by": "admin", "reason": "r", "from": "evidence", "to": "reference"}]
        repo.save_control_evidence("ref1", {"id": "ref1", "control_id": "1.1.1", "title": "참고", "source": "auto",
                                            "classification": "reference", "classification_history": hist})
        c = _client(repo)
        ev_id = self._approved(c)
        latest = c.get("/controls/evidence/1.1.1/approvals").json()["approvals"][0]
        self.assertEqual(latest["content_hash"], evidence_set_hash([repo.load_control_evidence()[ev_id]]))
        self.assertNotIn("ref1", latest["evidence_snapshot"])
        self.assertIn(ev_id, latest["evidence_snapshot"])
        self.assertTrue(latest["snapshot_verified"])
        c2 = _client(repo)   # 재시작(재스탬프) 뒤에도 분류 유지 → 집합·승인 상태 그대로
        self.assertEqual(c2.get("/controls/evidence/1.1.1/approvals").json()["current_status"], "approved")
        self.assertEqual(c2.delete("/controls/detail/1.1.1/evidence-records/ref1").status_code, 200)
        self.assertEqual(c2.get("/controls/evidence/1.1.1/approvals").json()["current_status"], "approved")
        self.assertEqual(c2.delete(f"/controls/detail/1.1.1/evidence-records/{ev_id}").status_code, 409)

    def test_restamp_keeps_classification_fields(self) -> None:
        from mori_soc.services.evidence import is_reference_record, stamp_evidence
        rec = {"id": "x", "control_id": "1.1.1", "title": "t", "source": "auto", "classification": "reference",
               "classification_history": [{"to": "reference"}]}
        stamp_evidence(rec)
        self.assertTrue(is_reference_record(rec))
        self.assertEqual(rec["classification_history"], [{"to": "reference"}])

    def test_inmemory_approval_flow_and_snapshot(self) -> None:
        c = _client()
        self._approved(c)
        d = c.get("/controls/evidence/1.1.1/approvals").json()
        self.assertEqual(d["current_status"], "approved")
        latest = d["approvals"][0]
        self.assertTrue(latest["snapshot_verified"])          # 원문으로 해시 재계산 일치
        self.assertEqual(latest["pdf_sha256"], "")            # 거짓 PDF 해시 주장 없음
        bad = dict(latest, evidence_snapshot=latest["evidence_snapshot"].replace("정책서", "변조"))
        self.assertFalse(verify_approval_snapshot(bad))

    def test_inmemory_repo_rows_are_immutable_except_supersede(self) -> None:
        repo = InMemoryStateRepository()
        repo.save_evidence_approval("a1", {"control_id": "c", "status": "reviewed", "created_at": "1"})
        repo.save_evidence_approval("a1", {"control_id": "c", "status": "approved", "created_at": "1"})
        self.assertEqual(repo.load_evidence_approvals("c")[0]["status"], "reviewed")
        repo.save_evidence_approval("a2", {"control_id": "c", "status": "approved", "created_at": "2"})
        repo.save_evidence_approval("a2", {"control_id": "c", "status": "superseded", "created_at": "2"})
        self.assertEqual([a["status"] for a in repo.load_evidence_approvals("c")], ["superseded", "reviewed"])

    def test_delete_blocked_while_approved_then_revoke_rereview(self) -> None:
        c = _client()
        ev_id = self._approved(c)
        self.assertEqual(c.delete(f"/controls/detail/1.1.1/evidence-records/{ev_id}").status_code, 409)
        self.assertEqual(c.post("/controls/evidence/1.1.1/transition", json={"target": "revoked"}).status_code, 200)
        # #8: revoked 는 막다른 상태가 아니다 — draft(재검토)로
        self.assertTrue(can_transition("revoked", "draft"))
        self.assertEqual(c.post("/controls/evidence/1.1.1/transition", json={"target": "draft"}).status_code, 200)
        self.assertEqual(c.get("/controls/evidence/1.1.1/approvals").json()["current_status"], "draft")
        self.assertEqual(c.delete(f"/controls/detail/1.1.1/evidence-records/{ev_id}").status_code, 200)

    def test_privacy_repromotion_does_not_overwrite_approved_record(self) -> None:
        c = _client()
        flow = c.post("/privacy/data-flow", json={"item": "이메일", "storage_location": "DB-A"}).json()
        c.post("/privacy/data-flow/promote-evidence")
        cid = "3.1.1"
        self.assertEqual(c.post(f"/controls/evidence/{cid}/transition", json={"target": "reviewed"}).status_code, 200)
        self.assertEqual(c.post(f"/controls/evidence/{cid}/transition", json={"target": "approved"}).status_code, 200)
        approved_hash = c.get(f"/controls/evidence/{cid}/approvals").json()["approvals"][0]["content_hash"]
        c.put(f"/privacy/data-flow/{flow['id']}", json={"storage_location": "DB-B"})
        self.assertTrue(c.post("/privacy/data-flow/promote-evidence").json()["ok"])
        # 승인본 레코드는 그대로 남고(새 레코드가 추가됨) → 집합이 바뀌어 재검토(draft)
        d = c.get(f"/controls/evidence/{cid}/approvals").json()
        self.assertEqual(d["current_status"], "draft")
        old = [a for a in d["approvals"] if a["status"] == "approved"][0]
        self.assertEqual(old["content_hash"], approved_hash)
        self.assertTrue(verify_approval_snapshot(old))
        recs = c.get(f"/controls/detail/{cid}").json()["evidence_records"]
        self.assertEqual(len([r for r in recs if r.get("source") == "privacy_flow"]), 2)   # 승인본 + 새 내용


class GovernanceCycleControlTests(unittest.TestCase):
    def _setup(self, c: TestClient) -> str:
        c.post("/governance/frameworks", json={"framework_id": "ISMS-P", "name": "ISMS-P"})
        c.post("/governance/framework-versions", json={"framework_id": "ISMS-P", "version": "2023"})
        c.post("/governance/control-definitions",
               json={"framework_version_id": "isms-p:2023", "display_code": "2.9.4", "title": "로그"})
        c.post("/governance/assurance-cycles",
               json={"cycle_id": "cyc", "name": "c", "framework_version_id": "isms-p:2023"})
        return c.post("/governance/cycle-controls",
                      json={"cycle_id": "cyc", "control_ref": "isms-p:2023:2.9.4"}).json()["id"]

    def test_approval_statuses_rejected_and_hash_server_side(self) -> None:
        c = _client()
        cc_id = self._setup(c)
        for st in ("reviewed", "approved", "superseded"):
            self.assertEqual(c.post(f"/governance/cycle-controls/{cc_id}/update",
                                    json={"evidence_status": st}).status_code, 400)
        rec = c.post("/controls/detail/2.9.4/evidence-records", json={"title": "로그 검토"}).json()
        up = c.post(f"/governance/cycle-controls/{cc_id}/update",
                    json={"assessment_status": "effective", "evidence_set_hash": "sha256:forged"}).json()
        self.assertEqual(up["assessments"][0]["evidence_set_hash"], evidence_set_hash([rec]))

    def test_sod_blocks_judgment_by_evidence_preparer(self) -> None:
        with patch.dict(os.environ, {"MORI_GOVERNANCE_SOD": "1"}, clear=False):
            c = _client()
            cc_id = self._setup(c)
            c.post(f"/governance/cycle-controls/{cc_id}/update", json={"evidence_status": "available"})
            r = c.post(f"/governance/cycle-controls/{cc_id}/update", json={"assessment_status": "effective"})
            self.assertEqual(r.status_code, 409, r.text)   # 증적 올린 사람(system) == 평가자

    def test_event_append_failure_saves_nothing(self) -> None:
        repo = _Repo()
        c = _client(repo)
        repo.fail.add("governance")
        r = c.post("/governance/frameworks", json={"framework_id": "X", "name": "X"})
        self.assertEqual(r.status_code, 503)
        self.assertEqual(repo.load_governance("framework"), [])


class ChainTests(unittest.TestCase):
    def test_audit_head_or_gap_deletion_detected_when_full(self) -> None:
        log = _audit_chain(5)
        self.assertTrue(verify_audit_chain(log, full=True)["ok"])
        self.assertFalse(verify_audit_chain(log[1:], full=True)["ok"])   # 가장 오래된 행 삭제
        self.assertTrue(verify_audit_chain(log[1:])["ok"])               # 창(window) 검증은 허용
        self.assertFalse(verify_audit_chain(log[:2] + log[3:])["ok"])    # 중간 행 삭제(seq 건너뜀)

    def test_governance_head_deletion_detected_when_full(self) -> None:
        evs, prev = [], "GENESIS"
        for i in range(3):
            e = build_governance_event(prev, kind="k", entity_id=str(i), revision=1, event_type="create",
                                       actor="a", occurred_at="t", payload={})
            evs.append(e)
            prev = e["hash"]
        self.assertTrue(verify_governance_chain(evs, full=True)["ok"])
        self.assertFalse(verify_governance_chain(evs[1:], full=True)["ok"])

    def test_audit_persist_failure_does_not_fork_and_is_retried(self) -> None:
        repo = _Repo()
        c = _client(repo)
        c.post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": "a"})
        repo.fail.add("audit")
        c.post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": "b"})
        v = c.get("/admin/audit-log/verify").json()
        self.assertTrue(v["ok"])
        self.assertEqual(v["unpersisted"], 1)
        repo.fail.clear()
        c.post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": "c"})
        v = c.get("/admin/audit-log/verify").json()
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["unpersisted"], 0)
        self.assertEqual([e["detail"] for e in repo.audit][-3:], ["a", "b", "c"])
        self.assertEqual([e["seq"] for e in repo.audit], list(range(1, len(repo.audit) + 1)))

    def test_audit_log_reloaded_after_restart(self) -> None:
        repo = _Repo()
        _client(repo).post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": "before"})
        logs = _client(repo).get("/admin/action-audit-log").json()["logs"]
        self.assertIn("before", [e["detail"] for e in logs])
        # 재시작 후 이어 쓴 체인도 무결 + 가장 오래된 행 삭제는 감지
        c2 = _client(repo)
        c2.post("/admin/action-audit-log", json={"action": "TAB_SWITCH", "detail": "after"})
        self.assertTrue(c2.get("/admin/audit-log/verify").json()["ok"])
        del repo.audit[0]
        self.assertFalse(c2.get("/admin/audit-log/verify").json()["ok"])


if __name__ == "__main__":
    unittest.main()
