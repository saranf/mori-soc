"""N2 회귀 — 작업 큐 '미조치 코드 보안 리뷰'는 레포별 최신 스캔만 센다.

재스캔마다 finding id 가 달라져 옛 스캔이 누적(15건 스캔인데 21)됐다. 새 스캔이 들어오면 같은
레포의 이전 스캔에만 있던 미조치 건은 triage `superseded`(새 스캔으로 대체됨)가 된다 — 삭제·자동 해결 없음.
"""
from __future__ import annotations

import os
import unittest
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from mori_soc.api.server import create_app
from mori_soc.collectors import CodeReviewCollector
from mori_soc.models import Alert
from mori_soc.repositories.state_memory import InMemoryStateRepository
from mori_soc.services.query_service import InMemoryQueryStore, QueryService

REPO = "org/app"
TOKEN = {"X-MORI-Token": "s3cret"}
OLD = (datetime.now(tz=timezone.utc) - timedelta(days=148)).isoformat()


def _f(name: str, sev: str = "high", **extra) -> dict:
    return {"id": name, "rule_id": f"py/{name}", "severity": sev, "title": name,
            "file": f"src/{name}.py", "line": 1, "message": name, **extra}


def _aid(name: str, repo: str = REPO) -> str:
    c = CodeReviewCollector(findings=[_f(name)], repo=repo)
    return next(c.normalize(next(iter(c.collect())))).entity_id


class _FakePg:
    """PostgresRepository 대역 — alert 를 인메모리 스토어에 upsert(같은 id 는 덮어쓴다, 실제와 동일)."""

    store: InMemoryQueryStore

    def __init__(self, _url: str) -> None:
        pass

    def transaction(self):
        return nullcontext()

    def host_alias_rows(self):
        return []

    def save(self, entity) -> None:
        if isinstance(entity, Alert):
            self.store.alerts[:] = [a for a in self.store.alerts if a.alert_id != entity.alert_id] + [entity]


class CodeReviewSupersedeTests(unittest.TestCase):
    def setUp(self) -> None:
        from mori_soc.api.routes.sources import _INGEST_REPLAY_SEEN
        _INGEST_REPLAY_SEEN.clear()
        self.store = InMemoryQueryStore()
        _FakePg.store = self.store
        self.state = InMemoryStateRepository()
        env = patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_INGEST_TOKEN": "s3cret",
                                      "MORI_INGEST_REQUIRE_OIDC": "", "MORI_DATABASE_URL": "postgresql://fake",
                                      "MORI_OIDC_ALLOWED_OWNER": "org"}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        pg = patch("mori_soc.repositories.PostgresRepository", _FakePg)
        pg.start()
        self.addCleanup(pg.stop)
        self.client = TestClient(create_app(QueryService(self.store), state_repo=self.state))

    def _scan(self, names, repo: str = REPO, commit: str = "c0ffee00", findings=None):
        r = self.client.post("/ingest/code-review", params={"repo": repo, "commit": commit}, headers=TOKEN,
                             json={"findings": findings if findings is not None else [_f(n) for n in names]})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def _gap(self) -> int:
        return self.client.get("/dashboard/evidence-gaps").json()["gaps"]["code_review_pending"]

    def _status(self, name: str, repo: str = REPO) -> str:
        return self.state.load_triage().get(_aid(name, repo), {}).get("status", "pending")

    def _audit(self) -> list[dict]:
        logs = self.client.get("/admin/action-audit-log").json()["logs"]
        return [e for e in logs if e["action"] == "CODE_REVIEW_SUPERSEDE"]

    def test_rescan_counts_latest_scan_only_and_supersedes_vanished(self) -> None:
        self._scan(["a", "b", "c"])
        self._scan(["x"], repo="org/other")
        self.assertEqual(self._gap(), 4)
        self.assertEqual(self._audit(), [])                 # 첫 스캔은 대체할 게 없다

        res = self._scan(["a", "d"], commit="c0ffee00")     # 같은 커밋 재스캔(LLM 비결정) — b·c 사라짐
        self.assertEqual(res["superseded"], 2)
        self.assertEqual(self._gap(), 3)                    # org/app 2 + org/other 1
        self.assertEqual(self._status("b"), "superseded")
        self.assertEqual(self._status("c"), "superseded")
        self.assertEqual(self._status("a"), "pending")      # 다시 나온 건은 그대로 활성
        self.assertEqual(self._status("x", "org/other"), "pending")   # 다른 레포는 무관
        self.assertEqual(len(self.store.alerts), 5)         # 삭제하지 않는다
        audit = self._audit()
        self.assertEqual(len(audit), 1)
        self.assertIn("repo=org/app", audit[0]["detail"])
        self.assertIn("commit=c0ffee00", audit[0]["detail"])
        self.assertIn("superseded=2", audit[0]["detail"])

        self._scan(["b"])                                    # b 재등장 → 되살아난다, a·d 는 대체
        self.assertEqual(self._status("b"), "pending")
        self.assertEqual(self._status("a"), "superseded")
        self.assertEqual(self._gap(), 2)

    def test_human_triaged_finding_keeps_its_status(self) -> None:
        self._scan(["a", "b"])
        r = self.client.patch(f"/alerts/{_aid('b')}/triage", json={"status": "resolved", "analyst": "kim"})
        self.assertEqual(r.status_code, 200)
        self._scan(["a"])
        self.assertEqual(self._status("b"), "resolved")

    def test_humans_cannot_pick_superseded(self) -> None:
        self._scan(["a"])
        r = self.client.patch(f"/alerts/{_aid('a')}/triage", json={"status": "superseded"})
        self.assertEqual(r.status_code, 400)

    def test_replay_and_resend_supersede_nothing(self) -> None:
        claims = {"repository": REPO, "sha": "c0ffee00", "run_id": "1", "jti": "tok-1"}
        hdr = {"X-MORI-OIDC": "jwt"}
        with patch("mori_soc.services.oidc_verify.fetch_github_jwks", return_value={"keys": [1]}), \
             patch("mori_soc.services.oidc_verify.verify_github_oidc", side_effect=lambda *a, **k: dict(claims)):
            body1 = {"findings": [_f(n) for n in ("a", "b", "c")]}
            self.assertEqual(self.client.post("/ingest/code-review", json=body1, headers=hdr).status_code, 200)
            claims["jti"] = "tok-2"
            self.client.post("/ingest/code-review", json={"findings": [_f("a")]}, headers=hdr)
            self.assertEqual(self._status("b"), "superseded")
            before = (self.state.load_triage(), len(self._audit()))
            # 같은 토큰으로 옛 본문을 다시 — replay: 아무것도 바꾸지 않는다
            claims["jti"] = "tok-1"
            r = self.client.post("/ingest/code-review", json=body1, headers=hdr)
            self.assertTrue(r.json().get("replayed"))
            # 최신 스캔과 같은 본문을 새 토큰으로 재전송 — 멱등: 새로 대체되는 게 없다
            claims["jti"] = "tok-3"
            r = self.client.post("/ingest/code-review", json={"findings": [_f("a")]}, headers=hdr)
            self.assertEqual(r.json()["superseded"], 0)
        self.assertEqual((self.state.load_triage(), len(self._audit())), before)
        self.assertEqual(self._gap(), 1)

    def test_old_finding_still_in_latest_scan_is_counted(self) -> None:
        # B6: 148일 전 탐지된 결함이라도 최신 스캔에 여전히 있으면 계속 미조치로 남는다.
        self._scan([], findings=[_f("a", detected_at=OLD), _f("b")])
        self._scan([], findings=[_f("a", detected_at=OLD)])
        self.assertEqual(self._gap(), 1)
        self.assertEqual(self._status("a"), "pending")

    def test_scan_diff_uses_per_scan_findings_even_on_same_commit(self) -> None:
        self._scan(["a", "b", "c"], commit="c0ffee00")
        # ev_id 는 repo|commit|run_id 시드라 run_id 로 스캔을 구분한다(실제 CI 와 동일)
        r = self.client.post("/ingest/code-review", params={"repo": REPO, "commit": "c0ffee00", "run_id": "2"}, headers=TOKEN,
                             json={"findings": [_f("a"), _f("d")]})
        self.assertEqual(r.status_code, 200)
        d = self.client.get("/controls/code-review/scan-diff", params={"repo": REPO}).json()
        self.assertTrue(d["ok"])
        self.assertTrue(d["exact"])
        self.assertEqual((d["diff"]["new_count"], d["diff"]["removed_count"], d["diff"]["unchanged_count"]), (1, 2, 1))
        self.assertEqual(d["count_delta"], -1)


if __name__ == "__main__":
    unittest.main()
