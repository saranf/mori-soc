"""요청 본문 모델 — 쓰기 API 는 본문을 dict 로 받지 않는다(QA 2026-12-19 · 공개 준비).

dict 로 받는 핸들러는 모르는 필드를 조용히 버리고 틀린 타입을 str() 로 뭉개 저장한다. 한 번에 다 옮기지는 못했다 —
여기서는 (1) 남은 수가 **늘지 않게** 막고, (2) 옮긴 경로가 모르는 필드 · 틀린 타입을 422 로 거절하는지 본다.
핸들러를 api/schemas.py 모델로 옮기면 아래 상한을 그만큼 내린다(올리지 않는다).
"""
from __future__ import annotations

import importlib.util
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None
_ROUTES = Path(__file__).resolve().parent.parent / "src" / "mori_soc" / "api" / "routes"
_DICT_BODY = re.compile(r"\b(?:payload|body): dict\b")

# dict 본문 핸들러 수의 상한 — 내리기만 한다. 새 쓰기 핸들러는 api/schemas.py 의 모델로 받는다.
DICT_BODY_CEILING = 71

_ENV = {
    "MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1",
    "MORI_ADMIN_USER": "admin", "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "",
    "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "", "MORI_RATELIMIT_ENABLED": "false",
}


class DictBodyRatchetTests(unittest.TestCase):
    def test_dict_body_handlers_do_not_grow(self) -> None:
        count = sum(len(_DICT_BODY.findall(f.read_text(encoding="utf-8"))) for f in sorted(_ROUTES.glob("*.py")))
        self.assertLessEqual(count, DICT_BODY_CEILING,
                             "새 쓰기 핸들러는 dict 가 아니라 api/schemas.py 의 모델로 본문을 받으세요")
        self.assertEqual(count, DICT_BODY_CEILING, "핸들러를 모델로 옮겼다면 DICT_BODY_CEILING 을 그만큼 내리세요")


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class TypedBodyTests(unittest.TestCase):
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
        self.c = TestClient(self.app)

    def _ledger(self) -> list[dict]:
        self.assertEqual(self.c.post("/auth/login", json={"username": "admin", "password": "1234"}).status_code, 200)
        return self.c.get("/admin/action-audit-log", params={"limit": 500}).json()["logs"]

    def test_login_rejects_unknown_fields_and_wrong_types_without_a_ledger_row(self) -> None:
        for body in ({"username": "admin", "password": "1234", "role": "admin"},      # 모르는 필드
                     {"username": ["admin"], "password": "1234"},                      # 틀린 타입
                     {"username": {"$ne": ""}, "password": "1234"}):
            self.assertEqual(self.c.post("/auth/login", json=body).status_code, 422, body)
        self.assertEqual([e for e in self._ledger() if e["action"] == "LOGIN_FAIL"], [])   # 형식 오류는 원장에 닿지 않는다

    def test_typed_write_paths_reject_unknown_fields(self) -> None:
        self._ledger()   # 로그인
        h = {"origin": "http://testserver"}
        for method, url, body in (
            ("put", "/vulnerabilities/v-x/risk", {"treatment": "accept", "approved": True}),
            ("put", "/vulnerabilities/v-x/plan", {"plan_text": "x", "status": "done"}),
            ("put", "/vulnerabilities/v-x/exception", {"exception_until": "2027-01-01", "forever": True}),
            ("patch", "/alerts/al-x/triage", {"status": "resolved", "severity": "low"}),
            ("put", "/accounts/host-links/h1", {"asset": "a", "force": True}),
            ("put", "/vulnerabilities/v-x/risk", {"treatment": "accept", "impact": "high"}),   # 틀린 타입
        ):
            r = getattr(self.c, method)(url, json=body, headers=h)
            self.assertEqual(r.status_code, 422, (url, body, r.text[:120]))

    def test_openapi_documents_the_fields(self) -> None:
        schema = self.app.openapi()["components"]["schemas"]
        self.assertEqual(set(schema["LoginBody"]["properties"]), {"username", "password"})
        self.assertFalse(schema["VulnRiskBody"].get("additionalProperties", True))


if __name__ == "__main__":
    unittest.main()
