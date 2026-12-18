"""B6 회귀 — 정적 코드 결함(code_review)은 7일이 지나도 미조치면 공백으로 남는다(트리아지 비노출이라)."""
from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from mori_soc.api.payloads import build_pdca_payload
from mori_soc.models import Alert
from mori_soc.services.query_service import InMemoryQueryStore, QueryService

OLD = datetime.now(tz=timezone.utc) - timedelta(days=148)


def _alert(aid: str, source: str, sev: str = "high", resolved_at: datetime | None = None) -> Alert:
    return Alert(alert_id=aid, source=source, severity=sev, message="m", observed_at=OLD, resolved_at=resolved_at)


class CodeReviewGapTests(unittest.TestCase):
    def test_old_code_review_finding_still_pending_but_old_ops_alert_not(self) -> None:
        store = InMemoryQueryStore(alerts=[_alert("cr1", "code_review"), _alert("cr2", "code_review", "low"),
                                           _alert("z1", "zabbix", resolved_at=OLD), _alert("w1", "wazuh")])
        src = build_pdca_payload(QueryService(store), alert_triage={}).get("pending_sources", {})
        self.assertEqual(src.get("code_review", 0), 1)     # 148일 전이어도 미조치(높음 이상)
        self.assertEqual(src.get("alert", 0), 0)           # 운영 경보는 7일 창 유지(원천에서 닫힌 문제 · 사건 기록)

    def test_old_problem_still_open_at_source_is_pending(self) -> None:
        store = InMemoryQueryStore(alerts=[_alert("z-open", "zabbix")])   # 148일 전에 시작해 Zabbix 에서 아직 열림(N13)
        src = build_pdca_payload(QueryService(store), alert_triage={}).get("pending_sources", {})
        self.assertEqual(src.get("alert", 0), 1)

    def test_resolved_triage_excluded(self) -> None:
        store = InMemoryQueryStore(alerts=[_alert("cr1", "code_review")])
        src = build_pdca_payload(QueryService(store), alert_triage={"cr1": {"status": "resolved"}}).get("pending_sources", {})
        self.assertEqual(src.get("code_review", 0), 0)


if __name__ == "__main__":
    unittest.main()
