"""정직한 지표 — 심사 준비 화면이 인용하는 서버 계산식 고정 (docs/redesign-georu-step9-spec.md §0-5 · §10 T6).

9단계 개편은 **표시만** 바꾼다. 화면을 고치다 서버 계산이 함께 바뀌면 이 테스트가 먼저 깨진다.
① build_pdca_payload — pass_rate 분모(해당 없음 · 미점검 제외) · PDCA do 합 · 카테고리 total 합 = 카탈로그 통제 수
② build_tree — 검토 완료 + 초안 = 전체, 패키지 카탈로그에서 full 소스가 걸린 초안 통제 0개 (B7 — 규칙이 코드에 없음을 박아 둠)
③ soa_summary.evidence_wired — 증적 소스가 하나라도 있는 행 수(초안 포함, B8)
"""
from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from mori_soc.api.payloads import build_pdca_payload
from mori_soc.models import Alert, ControlCheckResult, Host, Vulnerability
from mori_soc.services import control_catalog
from mori_soc.services.control_catalog import build_tree, load_catalog
from mori_soc.services.query_service import InMemoryQueryStore, QueryService
from mori_soc.services.soa import build_soa_rows, soa_summary


def _check(cid: str, control: str, status: str, **kw) -> ControlCheckResult:
    return ControlCheckResult(check_id=cid, control_id=control, entity_type="host", entity_id="host-1", status=status,
                              checked_at=kw.get("checked_at") or datetime.now(tz=timezone.utc),
                              remediation_due_at=kw.get("due"), resolved_at=None)


class PdcaPayloadMetricsTest(unittest.TestCase):
    def setUp(self) -> None:
        now = datetime.now(tz=timezone.utc)
        checks = [
            _check("c1", "A.8.1", "pass"), _check("c2", "A.8.2", "pass"), _check("c3", "2.5.1", "pass"),
            _check("c4", "A.8.3", "fail", due=now - timedelta(days=2)), _check("c5", "2.6.1", "fail"),
            _check("c6", "A.9.1", "warning"), _check("c7", "A.5.1", "not_applicable"), _check("c8", "A.5.2", "not_checked"),
        ]
        vulns = [
            Vulnerability(vuln_id="v1", host_id="host-1", detected_at=now, source="trivy", cve="CVE-1", severity="critical"),
            Vulnerability(vuln_id="v2", host_id="host-1", detected_at=now, source="trivy", cve="CVE-2", severity="high"),
            Vulnerability(vuln_id="v3", host_id="host-1", detected_at=now, source="trivy", cve="CVE-3", severity="low"),  # 미조치 아님
        ]
        alerts = [
            Alert(alert_id="a1", source="wazuh", observed_at=now, message="x", host_id="host-1", severity="high"),
            Alert(alert_id="a2", source="code_review", observed_at=now, message="y", host_id="host-1", severity="critical"),
            Alert(alert_id="a3", source="wazuh", observed_at=now - timedelta(days=30), message="old", severity="high"),  # 7일 밖
        ]
        store = InMemoryQueryStore(hosts=[Host(host_id="host-1", hostname="srv-01", status="online", last_seen_at=now)],
                                   control_checks=checks, vulnerabilities=vulns, alerts=alerts)
        self.p = build_pdca_payload(QueryService(store))

    def test_pass_rate_excludes_na_and_not_checked(self) -> None:
        # C2 — 서버 pass_rate. 화면 준비율(C1 = pass / total_checks)과 분모가 다르다는 사실을 고정한다
        sc = self.p["status_counts"]
        total = self.p["total_checks"]
        checked = total - sc["not_checked"] - sc["not_applicable"]
        self.assertEqual(total, 8)
        self.assertEqual(self.p["pass_rate"], round(sc["pass"] / checked * 100, 1))
        self.assertEqual(self.p["pass_rate"], 50.0)                 # 3 / 6
        self.assertEqual(round(sc["pass"] / total * 100), 38)       # C1 (화면) — 3 / 8 → 38%

    def test_pdca_do_mixes_sources(self) -> None:
        # C6 — do = 경고 + 실패 + Trivy(critical/high) + Alert(7일, critical/high) + code_review. 분모가 섞임을 고정
        sc, src = self.p["status_counts"], self.p["pending_sources"]
        self.assertEqual(src, {"control_check": 3, "trivy": 2, "alert": 1, "code_review": 1})
        self.assertEqual(self.p["pdca"]["do"], sc["warning"] + sc["fail"] + src["trivy"] + src["alert"] + src["code_review"])
        self.assertEqual(self.p["pdca"]["plan"], sc["not_checked"])
        self.assertEqual(self.p["pdca"]["act"], sc["pass"])
        self.assertEqual(self.p["pdca"]["check"], self.p["total_checks"] - sc["not_checked"] - sc["not_applicable"])
        # C4 — 미조치 합계 = 출처 4종 합, 기한 초과는 overdue 행 수
        self.assertEqual(self.p["pending_count"], sum(src.values()))
        self.assertEqual(self.p["overdue_count"], sum(1 for r in self.p["pending_remediations"] if r["overdue"]))
        self.assertEqual(self.p["overdue_count"], 1)

    def test_categories_total_is_catalog_size(self) -> None:
        # C7 — 카테고리 표는 통제 1개 = 1건. total 합 = 카탈로그 통제 수, 가로 합 = total
        cats = self.p["categories"]
        self.assertEqual(sum(c["total"] for c in cats), len(load_catalog().get("controls", [])))
        for c in cats:
            self.assertEqual(c["total"], c["pass"] + c["fail"] + c["warning"] + c["not_applicable"] + c["not_checked"], c["category"])


class TreeCoverageMetricsTest(unittest.TestCase):
    def test_review_counts_add_up(self) -> None:
        cov = build_tree()["coverage"]
        self.assertEqual(cov["review"]["reviewed"] + cov["review"]["draft"], cov["review"]["total"])
        for k in ("lite", "full"):
            c = cov[k]
            self.assertEqual(c["pct"], round(c["covered"] / c["total"] * 100, 1) if c["total"] else 0.0, k)

    def test_no_draft_control_carries_full_source(self) -> None:
        # B7 — 커버리지(_coverage)는 소스 교집합만 본다. 화면 설명은 "검토 완료만" 이라고 말하는데,
        # 지금은 full 소스가 걸린 통제가 모두 reviewed 라 우연히 맞는다. 초안 통제에 full 소스가 붙으면
        # 이 테스트가 깨진다 → 그때 서버 규칙(검토 완료만 셀지)을 정한다.
        full = control_catalog._FULL_SOURCES
        bad = [c.get("id") for c in load_catalog().get("controls", [])
               if str(c.get("status", "draft")) != "reviewed" and set(c.get("evidence_sources") or []) & full]
        self.assertEqual(bad, [])


class SoaSummaryMetricsTest(unittest.TestCase):
    def test_evidence_wired_counts_rows_with_sources(self) -> None:
        # C10 · B8 — evidence_wired 는 소스가 있는 ISO 행 수(초안 포함). 화면은 "그중 검토 완료 n" 을 덧붙인다
        rows = build_soa_rows(load_catalog(), {})
        s = soa_summary(rows)
        self.assertEqual(s["total"], len(rows))
        self.assertEqual(s["evidence_wired"], sum(1 for r in rows if r["evidence_sources"]))
        self.assertEqual(s["applicable"] + s["excluded"], s["total"])
        reviewed_wired = sum(1 for r in rows if r["reviewed"] and r["evidence_sources"])
        self.assertLessEqual(reviewed_wired, s["evidence_wired"])


if __name__ == "__main__":
    unittest.main()
