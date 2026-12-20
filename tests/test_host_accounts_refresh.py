"""워커(Fleet 수집기)가 DB 에 쓴 로컬 계정을 API 가 다시 읽는다 — 예전엔 부팅 때 한 번만 읽어 재시작 전까지 안 보였다."""
from __future__ import annotations

import importlib.util
import os
import unittest
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class HostAccountsRefreshTests(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        self.repo = InMemoryStateRepository()
        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": ""},
                        clear=False):
            self.c = TestClient(create_app(QueryService(InMemoryQueryStore()), state_repo=self.repo))

    def _hosts(self) -> set[str]:
        return {a["host_key"] for a in self.c.get("/accounts/overview").json()["accounts"]}

    def test_accounts_written_by_another_process_show_up_after_the_refresh_window(self) -> None:
        clock = [1000.0]
        with patch("time.monotonic", lambda: clock[0]):
            self.assertEqual(self._hosts(), set())
            # 다른 프로세스(워커)가 저장소에 직접 쓴다 — API 의 메모리 사본은 모른다
            self.repo.save_host_accounts("pc-01", [{"username": "alice", "uid": "501", "host_type": "pc"}])
            self.assertEqual(self._hosts(), set())           # 창(60초) 안에서는 다시 읽지 않는다
            clock[0] += 61
            self.assertEqual(self._hosts(), {"pc-01"})       # 창이 지나면 반영 — 재시작이 필요 없다

    def test_api_ingest_is_still_visible_immediately_and_survives_refresh(self) -> None:
        clock = [5000.0]
        with patch("time.monotonic", lambda: clock[0]), patch.dict(os.environ, {"MORI_INGEST_TOKEN": "t0ken"}, clear=False):
            r = self.c.post("/ingest/accounts", headers={"X-MORI-Token": "t0ken"},
                            json={"hostname": "srv-01", "accounts": [{"username": "root", "uid": "0"}]})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(self._hosts(), {"srv-01"})
            clock[0] += 120
            self.assertEqual(self._hosts(), {"srv-01"})      # 다시 읽어도 그대로(API 가 받은 것은 저장소에도 있다)

    def test_empty_or_failing_store_keeps_what_is_in_memory(self) -> None:
        from mori_soc.api.routes.context import RouteContext
        ctx = RouteContext(app=None, state_repo=self.repo, host_accounts={"seeded": [{"username": "x"}]})
        ctx.refresh_host_accounts(max_age=0)
        self.assertEqual(set(ctx.host_accounts), {"seeded"})  # 저장소가 비어 있으면 지우지 않는다

        class _Broken:
            def load_host_accounts(self):
                raise RuntimeError("db down")
        ctx2 = RouteContext(app=None, state_repo=_Broken(), host_accounts={"kept": []})
        ctx2.refresh_host_accounts(max_age=0)
        self.assertEqual(set(ctx2.host_accounts), {"kept"})


if __name__ == "__main__":
    unittest.main()
