"""기록자(누가 바꿨는지)는 로그인한 계정이다 — 화면 입력으로 남의 이름을 적을 수 없다.

경보 처리 · 인시던트 변경 · 조사 노트에서 (1) 본문의 actor/analyst 가 기록자를 바꾸지 못하고
(2) 변경이 해시체인 원장에도 남고 (3) 화면의 기록자 칸이 읽기 전용인지 본다.
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import types
import unittest
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
_SRC = pathlib.Path(__file__).resolve().parents[1] / "src" / "mori_soc" / "api"

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "",
}


class ActorRuleTests(unittest.TestCase):
    def _actor(self, *, auth_enabled: bool, session_user: str, claimed: str) -> str:
        from mori_soc.api.routes.context import RouteContext
        fake = types.SimpleNamespace(auth_enabled=auth_enabled, session_username=lambda _req: session_user)
        return RouteContext.actor(fake, None, claimed)

    def test_session_user_wins(self) -> None:
        self.assertEqual(self._actor(auth_enabled=True, session_user="alice", claimed="mallory"), "alice")

    def test_body_value_is_never_used_while_auth_is_on(self) -> None:
        self.assertEqual(self._actor(auth_enabled=True, session_user="", claimed="mallory"), "unknown")

    def test_body_value_only_when_auth_is_off(self) -> None:
        self.assertEqual(self._actor(auth_enabled=False, session_user="", claimed="mallory"), "mallory")
        self.assertEqual(self._actor(auth_enabled=False, session_user="", claimed=""), "unknown")


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class RecorderIdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        p = patch.dict(os.environ, _ENV, clear=False)
        p.start()
        self.addCleanup(p.stop)
        self.app = create_app(QueryService(InMemoryQueryStore()), state_repo=InMemoryStateRepository())
        self.TestClient = TestClient

    def _login(self, user: str):
        c = self.TestClient(self.app)
        self.assertEqual(c.post("/auth/login", json={"username": user, "password": "1234"}).status_code, 200, user)
        return c

    def _ledger(self) -> list[dict]:
        return self._login("admin").get("/admin/action-audit-log", params={"limit": 500}).json()["logs"]

    def test_triage_records_the_session_user_not_the_claimed_actor(self) -> None:
        mon = self._login("monitor")
        r = mon.patch("/alerts/al-1/triage", json={"status": "reviewing", "analyst": "alice", "actor": "mallory"})
        self.assertEqual(r.status_code, 200, r.text)
        triage = r.json()["triage"]
        self.assertEqual(triage["changed_by"], "monitor")
        self.assertEqual(triage["history"][-1]["changed_by"], "monitor")
        self.assertEqual(triage["analyst"], "alice")                 # 담당자(배정)는 입력값 그대로
        rows = [e for e in self._ledger() if e["action"] == "TRIAGE_UPDATE"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["username"], "monitor")
        self.assertIn("al-1: pending→reviewing", rows[0]["detail"])
        self.assertNotIn("mallory", rows[0]["detail"])

    def test_incident_history_and_notes_record_the_session_user(self) -> None:
        sec = self._login("security")
        inc = sec.post("/incidents", json={"title": "침해 의심", "analyst": "mallory"}).json()
        self.assertEqual(inc["history"][0]["analyst"], "security")   # 만든 사람 = 로그인 계정
        iid = inc["incident_id"]
        upd = sec.patch(f"/incidents/{iid}", json={"status": "investigating", "actor": "mallory"}).json()
        self.assertEqual(upd["history"][-1]["analyst"], "security")
        note = sec.post(f"/incidents/{iid}/notes", json={"text": "로그 확인함", "analyst": "mallory"}).json()
        self.assertEqual(note["analyst"], "security")

        by_action = {}
        for e in self._ledger():
            by_action.setdefault(e["action"], []).append(e)
        for action in ("INCIDENT_CREATE", "INCIDENT_UPDATE", "INCIDENT_NOTE"):
            self.assertEqual([e["username"] for e in by_action.get(action, [])], ["security"], action)
        self.assertIn("status: open→investigating", by_action["INCIDENT_UPDATE"][0]["detail"])
        self.assertNotIn("로그 확인함", by_action["INCIDENT_NOTE"][0]["detail"])   # 노트 본문은 원장에 넣지 않는다
        self.assertFalse(any("mallory" in e["detail"] or e["username"] == "mallory" for e in self._ledger()))

    def test_incident_update_without_a_change_writes_no_ledger_row(self) -> None:
        sec = self._login("security")
        iid = sec.post("/incidents", json={"title": "t"}).json()["incident_id"]
        sec.patch(f"/incidents/{iid}", json={"status": "open"})      # 같은 상태 — 이력에 더해지는 것이 없다
        self.assertEqual([e for e in self._ledger() if e["action"] == "INCIDENT_UPDATE"], [])

    def test_unified_log_shows_each_change_once(self) -> None:
        mon = self._login("monitor")
        mon.patch("/alerts/al-9/triage", json={"status": "resolved", "analyst": "", "note": "needle-dup"})
        logs = self._login("admin").get("/admin/logs", params={"limit": 500}).json()["logs"]
        about = [e for e in logs if e["target"] == "al-9" or "al-9" in e["detail"]]
        self.assertEqual([e["category"] for e in about], ["triage"])   # 원장 사본(TRIAGE_UPDATE)은 통합 로그에 다시 나오지 않는다


class RecorderFieldsAreReadOnlyTests(unittest.TestCase):
    def test_recorder_inputs_are_readonly_in_the_template(self) -> None:
        html = (_SRC / "templates" / "dashboard.py").read_text(encoding="utf-8")
        for field in ("triage_modal_actor", "incident_modal_status_analyst", "incident_modal_analyst"):
            self.assertIn(f'<input id="{field}" readonly />', html, field)

    def test_dashboard_js_no_longer_sends_recorder_fields(self) -> None:
        js = (_SRC / "static" / "js" / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn("note: triageModalNoteEl.value };", js)        # 경보 처리 본문에 actor 없음
        self.assertNotIn("body.actor = actor", js)                   # 인시던트 변경 본문에 actor 없음
        self.assertIn("JSON.stringify({ text })", js)                # 노트 본문에 analyst 없음


if __name__ == "__main__":
    unittest.main()
