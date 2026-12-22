"""증적 신뢰성(P0, 2026-12-22 수정 의뢰) — 근거 데이터가 없으면 증적을 만들지 않는다.

① 미연결 소스의 "0건"은 수치가 아니라 "수집 안 됨" ② 통제와 무관한 공통 운영 기록 요약은 증적이 아니다
③ 로그 보관기간은 Loki 조회값으로만 ④ 잘못 만들어진 기록은 원본·해시를 둔 채 "무효"로 표시해 집계에서 뺀다.
"""
from __future__ import annotations

import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from mori_soc.models.entities import Alert, SourceSync
from mori_soc.services.evidence import content_hash, stamp_evidence

try:
    from fastapi.testclient import TestClient
    FASTAPI_AVAILABLE = True
except ImportError:  # pragma: no cover
    FASTAPI_AVAILABLE = False

NOW = datetime.now(tz=timezone.utc)
AUTO = "/controls/detail/{}/evidence-records/auto"
VOID = "/controls/evidence/void-invalid"
OLD_BODY = ("■ 실증적 (수집 시점):\n  [Wazuh 탐지] 최근 7일 탐지 0건\n"
            "  [MORI 운영 기록] 인시던트 1 · 위험평가 0 · 감사이벤트 1010\n    - 테스트: open")


def _old(rid: str, cid: str, body: str = OLD_BODY, **extra) -> dict:
    return stamp_evidence({"id": rid, "control_id": cid, "title": "실증적 자동 스냅샷 (2026-12-01)", "body": body,
                           "collected_by": "system", "collected_at": "2026-12-01", "reference": "auto:auto",
                           "source": "auto", "created_at": "2026-12-01T00:00:00+00:00", "created_by": "system", **extra})


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class EvidenceSourceTrustTests(unittest.TestCase):
    def setUp(self) -> None:
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        _LOGIN_FAILURES.clear()
        env = patch.dict(os.environ, {
            "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
            "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100",
            "MORI_INGEST_TOKEN": "", "MORI_DATABASE_URL": "", "MORI_LOKI_URL": ""}, clear=False)
        env.start()
        self.addCleanup(env.stop)

    def _client(self, syncs=(), alerts=(), repo=None):
        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        store = InMemoryQueryStore(source_syncs=list(syncs), alerts=list(alerts))
        c = TestClient(create_app(QueryService(store), state_repo=repo))
        self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
        return c

    def _live(self, c, cid: str) -> dict:
        return {e["source"]: e for e in c.get(f"/controls/detail/{cid}").json()["evidence_live"]}

    def _with_evidence(self, c) -> int:
        return c.get("/compliance/pdca").json()["controls_with_evidence"]

    def test_unconfigured_source_creates_no_evidence(self) -> None:
        c = self._client()
        live = self._live(c, "2.10.9")["wazuh"]
        self.assertEqual((live["state"], live["count"]), ("not_collected", None))
        self.assertIn("수집 안 됨", live["summary_ko"])
        self.assertNotIn("0건", live["summary_ko"])
        r = c.post(AUTO.format("2.10.9"))
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(self._with_evidence(c), 0)
        c.post("/controls/evidence-snapshot/run", json={})      # 일괄 스냅샷도 만들지 않는다
        self.assertEqual(self._with_evidence(c), 0)

    def test_connected_source_with_zero_results_is_evidence(self) -> None:
        c = self._client(syncs=[SourceSync("wazuh", "success", NOW, last_success_at=NOW)])
        live = self._live(c, "2.10.9")["wazuh"]
        self.assertEqual((live["state"], live["count"]), ("connected", 0))
        rec = c.post(AUTO.format("2.10.9")).json()
        self.assertIn("[Wazuh 탐지] 최근 7일 탐지 0건", rec["body"])
        self.assertEqual(self._with_evidence(c), 1)

    def test_partial_connection_records_only_connected_and_lists_missing(self) -> None:
        c = self._client(syncs=[SourceSync("zabbix", "success", NOW, last_success_at=NOW)])
        body = c.post(AUTO.format("2.11.3")).json()["body"]      # wazuh + zabbix
        used, _, excluded = body.partition("■ 근거에서 제외한 소스:")
        self.assertIn("[Zabbix", used)
        self.assertNotIn("[Wazuh 탐지]", used)
        self.assertIn("(Wazuh 탐지) 수집 안 됨", excluded)

    def test_error_or_stale_source_is_not_a_clean_zero(self) -> None:
        old = NOW - timedelta(days=30)
        for sync in (SourceSync("wazuh", "error", NOW, last_error_at=NOW),
                     SourceSync("wazuh", "success", old, last_success_at=old)):
            c = self._client(syncs=[sync])
            live = self._live(c, "2.10.9")["wazuh"]
            self.assertEqual((live["state"], live["count"]), ("error", None), sync)
            self.assertEqual(c.post(AUTO.format("2.10.9")).status_code, 409)

    def test_generic_operational_summary_is_not_evidence(self) -> None:
        c = self._client()
        self.assertEqual(c.post("/incidents", json={"title": "DB 접속 장애", "severity": "high"}).status_code, 200)
        # 2.12.2(재해 복구 시험)는 인시던트와 무관 — 인시던트가 있어도 증적 없음
        live = self._live(c, "2.12.2")["mori"]
        self.assertEqual(live["state"], "no_records")
        self.assertEqual(c.post(AUTO.format("2.12.2")).status_code, 409)
        # 2.11.5(사고 대응 및 복구)는 인시던트가 근거
        body = c.post(AUTO.format("2.11.5")).json()["body"]
        self.assertIn("[MORI 운영 기록] 인시던트 1건", body)
        self.assertNotIn("감사이벤트", body)

    def test_log_retention_needs_loki_not_event_span(self) -> None:
        old = NOW - timedelta(days=237)
        c = self._client(syncs=[SourceSync("zabbix", "success", NOW, last_success_at=NOW)],
                         alerts=[Alert(alert_id="a1", host_id="h1", source="zabbix", severity="high",
                                       message="agent not available", observed_at=old)])
        ret = c.get("/compliance/log-review").json()["retention"]
        self.assertEqual((ret["loki_state"], ret["span_days"], ret["ok"], ret["observed"]),
                         ("not_configured", None, False, False))
        self.assertEqual(ret["event_span_days"], 237)             # 참고 값 — 보관기간이 아니다
        live = self._live(c, "2.9.4")["loki"]
        self.assertEqual(live["state"], "not_collected")
        self.assertIn("측정 불가", live["summary_ko"])
        self.assertNotIn("237", live["summary_ko"])
        self.assertEqual(c.post(AUTO.format("2.9.4")).status_code, 409)   # loki·wazuh 모두 미연결

    def test_void_keeps_original_and_hash_and_can_be_undone(self) -> None:
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        repo = InMemoryStateRepository()
        repo.save_control_evidence("o1", _old("o1", "2.10.9"))
        repo.save_control_evidence("o2", _old("o2", "2.11.3", "■ 실증적 (수집 시점):\n  [Zabbix 경보] 최근 7일 경보 2건"))
        repo.save_control_evidence("cr", stamp_evidence({
            "id": "cr", "control_id": "2.8.1", "title": "코드 리뷰", "source": "code_review",
            "repo": "acme/shopping_mall_test", "collected_at": "2026-12-01"}))
        c = self._client(syncs=[SourceSync("zabbix", "success", NOW, last_success_at=NOW)], repo=repo)
        before = repo.load_control_evidence()
        self.assertEqual(self._with_evidence(c), 3)

        self.assertEqual(c.post(VOID, json={"apply": "true"}).status_code, 422)
        dry = c.post(VOID, json={"repos": ["shopping_mall_test"]}).json()
        self.assertEqual((dry["apply"], dry["count"], dry["controls"]), (False, 2, ["2.10.9", "2.8.1"]))
        self.assertEqual(dry["evidence_controls_before"], ["2.10.9", "2.11.3", "2.8.1"])
        self.assertEqual(dry["evidence_controls_after"], ["2.11.3"])
        self.assertEqual(repo.load_control_evidence(), before)   # dry-run 은 아무것도 바꾸지 않는다

        done = c.post(VOID, json={"apply": True, "repos": ["shopping_mall_test"]}).json()
        self.assertEqual(done["count"], 2)
        after = repo.load_control_evidence()
        for rid, old in before.items():
            for k in ("source", "body", "title", "content_hash", "version"):
                self.assertEqual(after[rid].get(k), old.get(k), (rid, k))
            self.assertEqual(after[rid]["content_hash"], content_hash(after[rid]))
        self.assertEqual(after["o1"]["classification"], "void")
        (h,) = after["o1"]["classification_history"]
        self.assertEqual((h["by"], h["from"], h["to"]), ("admin", "evidence", "void"))
        self.assertIn("미연결 소스(wazuh)", h["reason"])
        self.assertIn("공통 운영 기록", h["reason"])
        self.assertNotIn("classification", after["o2"])
        # 집계·통제별 목록·무효 목록
        self.assertEqual(self._with_evidence(c), 1)
        self.assertEqual(c.get("/controls/detail/2.10.9/evidence-records").json()["total"], 0)
        self.assertEqual({r["id"] for r in c.get("/controls/evidence/voided").json()["records"]}, {"o1", "cr"})
        self.assertTrue(c.get("/admin/audit-log/verify").json().get("ok", True))
        self.assertEqual(c.post(VOID, json={"apply": True, "repos": ["shopping_mall_test"]}).json()["count"], 0)  # 멱등
        # 되돌리기 — 이력은 남는다
        self.assertEqual(c.post(VOID, json={"apply": True, "undo": True}).json()["count"], 2)
        self.assertEqual(self._with_evidence(c), 3)
        self.assertEqual(len(repo.load_control_evidence()["o1"]["classification_history"]), 2)

    def test_void_then_resnapshot_uses_only_connected_sources(self) -> None:
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        repo = InMemoryStateRepository()
        repo.save_control_evidence("o3", _old("o3", "2.11.3", "■ 실증적 (수집 시점):\n  [Wazuh 탐지] 최근 7일 탐지 0건\n"
                                                              "  [Zabbix 경보] 최근 7일 경보 2건"))
        c = self._client(syncs=[SourceSync("zabbix", "success", NOW, last_success_at=NOW)], repo=repo)
        done = c.post(VOID, json={"apply": True, "resnapshot": True}).json()
        self.assertEqual((done["count"], done["resnapshot_controls"], done["controls_losing_evidence"]), (1, ["2.11.3"], []))
        (rec,) = c.get("/controls/detail/2.11.3/evidence-records").json()["records"]
        self.assertNotEqual(rec["id"], "o3")
        self.assertNotIn("[Wazuh 탐지]", rec["body"])


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class EvidenceDataLinkTests(unittest.TestCase):
    """2차(P1) — 계정 데이터 → 2.5.x 증적, 휴면 판정 불가, 테스트 인시던트 제외, 자산 집계 합."""

    def setUp(self) -> None:
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        _LOGIN_FAILURES.clear()
        env = patch.dict(os.environ, {
            "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
            "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100",
            "MORI_INGEST_TOKEN": "", "MORI_DATABASE_URL": "", "MORI_LOKI_URL": ""}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        repo = InMemoryStateRepository()
        login = (NOW - timedelta(days=3)).isoformat()
        repo.save_host_accounts("ubuntu", [
            {"username": "root", "uid": 0, "is_privileged": True, "is_sudo": False, "host_type": "server"},
            {"username": "deploy", "uid": 1001, "is_privileged": True, "is_sudo": True, "host_type": "server", "last_login": login},
            {"username": "alice", "uid": 1002, "host_type": "server"},
        ])
        self.c = TestClient(create_app(QueryService(InMemoryQueryStore()), state_repo=repo))
        self.assertEqual(self.c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)

    def test_account_data_reaches_2_5_x_evidence_with_the_screen_numbers(self) -> None:
        ov = self.c.get("/accounts/overview").json()
        s, cnt = ov["summary"], ov["counts"]
        for cid, needle in (("2.5.1", f"수집 계정 {s['accounts']}개"), ("2.5.5", f"특권 계정 {s['privileged']}개"),
                            ("2.5.6", f"이상 {s['flagged']}개")):
            r = self.c.post(AUTO.format(cid))
            self.assertEqual(r.status_code, 200, (cid, r.text))
            self.assertIn(needle, r.json()["body"], cid)
        self.assertIn(f"미승인 sudo {cnt['unapproved_sudo']}건", self.c.get("/controls/detail/2.5.5").json()["evidence_live"][0]["summary_ko"])
        # 2.5.2(식별) · 2.5.3(인증)은 맞는 데이터가 없어 증적을 만들지 않는다
        for cid in ("2.5.2", "2.5.3"):
            self.assertEqual(self.c.post(AUTO.format(cid)).status_code, 409, cid)

    def test_accounts_without_login_record_are_undetermined_not_clean(self) -> None:
        ov = self.c.get("/accounts/overview").json()
        self.assertEqual(ov["counts"]["dormant"], 0)
        # root · alice 는 로그인 기록이 없다 → 휴면 0 이 아니라 판정 불가 2, 판정 가능 1(deploy)
        self.assertEqual((ov["summary"]["dormant_assessable"], ov["summary"]["dormant_undetermined"]), (1, 2))
        self.assertIn("휴면 판정 불가 2", self.c.post(AUTO.format("2.5.6")).json()["body"])

    def test_test_incident_is_excluded_only_when_marked(self) -> None:
        iid = self.c.post("/incidents", json={"title": "테스트"}).json()["incident_id"]
        # 제목이 "테스트"여도 자동으로 빼지 않는다
        self.assertEqual(self.c.get("/controls/detail/2.11.5").json()["evidence_live"][0]["state"], "connected")
        self.assertEqual(self.c.patch(f"/incidents/{iid}", json={"is_test": "yes"}).status_code, 400)
        inc = self.c.patch(f"/incidents/{iid}", json={"is_test": True}).json()
        self.assertTrue(inc["is_test"])
        self.assertEqual(inc["history"][-1]["event"], "test_changed")
        lst = self.c.get("/incidents").json()
        self.assertEqual((len(lst["incidents"]), lst["total"], lst["test_total"]), (1, 0, 1))   # 목록엔 남고 집계에서 빠진다
        self.assertEqual(self.c.get("/controls/detail/2.11.5").json()["evidence_live"][0]["state"], "no_records")
        self.assertEqual(self.c.post(AUTO.format("2.11.5")).status_code, 409)

    def test_coverage_total_is_collected_plus_uncollected(self) -> None:
        chk = next(c for c in self.c.get("/compliance/crosscheck").json()["checks"] if c["id"] == "source_coverage")
        self.assertEqual(chk["uncovered_hosts"], 1)            # 자산과 연결 안 된 계정 수집 호스트 ubuntu
        self.assertEqual(chk["total_hosts"], chk["covered_hosts"] + chk["uncovered_hosts"])
