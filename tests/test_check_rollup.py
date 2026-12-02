"""세부점검 → 통제 roll-up (v0.6 PR4). ADR-0003 의 실행 검증.

이 파일이 지키는 건 알고리즘이 아니라 **제품의 정직성**이다.
가장 중요한 테스트는 "임계 점수로 준수 판정하지 않는다"와
"미해결 점검이 하나라도 있으면 통제는 초록이 될 수 없다" 두 가지다.
"""
from __future__ import annotations

import unittest

from mori_soc.services.check_rollup import (
    ASSESSMENT_ORDER,
    EVIDENCE_ORDER,
    OverrideRationaleRequired,
    apply_rollup_override,
    rollup_control,
)


def _a(check: str, assessment: str, evidence: str = "approved",
       applicability: str = "applicable", note: str = "") -> dict:
    return {"check_definition_id": check, "assessment_status": assessment,
            "evidence_status": evidence, "applicability": applicability,
            "assessment_note": note}


class WeakestLinkTest(unittest.TestCase):
    def test_all_effective_rolls_up_effective(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "effective"), _a("C02", "effective")])
        self.assertEqual(r["assessment_status"], "effective")
        self.assertEqual(r["reason"], [])

    def test_single_failure_drags_the_control_down(self) -> None:
        """19개가 통과해도 1개가 실패면 통제는 실패다. 이게 이 제품의 핵심 약속이다."""
        rows = [_a(f"C{i:02d}", "effective") for i in range(1, 20)]
        rows.append(_a("C20", "ineffective"))
        r = rollup_control("2.5.1", rows)
        self.assertEqual(r["assessment_status"], "ineffective")
        self.assertIn("C20 ineffective", r["reason"])

    def test_no_threshold_scoring(self) -> None:
        """95% 통과여도 자동 준수 판정이 나오면 안 된다(ADR-0003)."""
        rows = [_a(f"C{i:02d}", "effective") for i in range(1, 20)]
        rows.append(_a("C20", "remediation_required"))
        r = rollup_control("2.5.1", rows)
        self.assertNotIn(r["assessment_status"], ("effective", "operating"))

    def test_weakest_among_unresolved_wins(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "remediation_required"),
                                     _a("C02", "ineffective"),
                                     _a("C03", "design_deficient")])
        self.assertEqual(r["assessment_status"], "design_deficient")

    def test_unassessed_check_blocks_effective(self) -> None:
        """평가하지 않은 점검이 있는데 통제가 유효라고 말하면 거짓말이다."""
        r = rollup_control("2.5.1", [_a("C01", "effective"), _a("C02", "not_assessed")])
        self.assertEqual(r["assessment_status"], "not_assessed")

    def test_unknown_status_is_treated_as_weakest(self) -> None:
        """어휘 밖의 값을 좋게 봐주지 않는다."""
        r = rollup_control("2.5.1", [_a("C01", "effective"), _a("C02", "made_up_status")])
        self.assertEqual(r["assessment_status"], "made_up_status")


class ReasonTest(unittest.TestCase):
    def test_every_unresolved_check_is_listed(self) -> None:
        """더 나쁜 상태가 대표값을 가져가도 '모름'이 목록에서 사라지면 안 된다."""
        r = rollup_control("2.5.1", [_a("C01", "ineffective"), _a("C02", "not_assessed")])
        self.assertEqual(r["assessment_status"], "ineffective")
        self.assertIn("C02 not_assessed", r["reason"])

    def test_incomplete_evidence_is_reported(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "effective", evidence="partial")])
        self.assertIn("C01 evidence partial", r["reason"])

    def test_effective_control_needs_no_excuse(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "effective", evidence="approved")])
        self.assertEqual(r["reason"], [])


class ApplicabilityTest(unittest.TestCase):
    def test_not_applicable_is_excluded_from_calculation(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "effective"),
                                     _a("C02", "not_assessed", applicability="not_applicable")])
        self.assertEqual(r["assessment_status"], "effective")
        self.assertEqual(r["applicable"], 1)

    def test_exclusion_records_its_reason(self) -> None:
        """왜 안 봤는지 말할 수 없는 제외는 제외가 아니라 누락이다."""
        r = rollup_control("2.5.1", [_a("C01", "effective"),
                                     _a("C02", "not_assessed", applicability="not_applicable",
                                        note="클라우드 미사용")])
        self.assertEqual(r["excluded"][0]["check"], "C02")
        self.assertEqual(r["excluded"][0]["reason"], "클라우드 미사용")

    def test_all_excluded_does_not_become_effective(self) -> None:
        """전부 제외됐다고 통제가 유효해지지 않는다."""
        r = rollup_control("2.5.1", [_a("C01", "not_assessed", applicability="not_applicable")])
        self.assertEqual(r["assessment_status"], "not_assessed")
        self.assertIn("적용 대상 세부점검이 없습니다(전부 제외).", r["reason"])

    def test_counts_include_excluded_checks(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "effective"),
                                     _a("C02", "effective", applicability="not_applicable")])
        self.assertEqual(r["checks"]["effective"], 2)
        self.assertEqual(r["applicable"], 1)


class EmptyAndUndefinedTest(unittest.TestCase):
    def test_no_assessments_is_not_effective(self) -> None:
        r = rollup_control("2.5.1", [])
        self.assertEqual(r["assessment_status"], "not_assessed")
        self.assertIn("세부점검 판정이 하나도 없습니다.", r["reason"])

    def test_undefined_checks_are_flagged_for_ui(self) -> None:
        """세부점검 미저작 통제를 '평가 완료'처럼 보이게 하지 않는다."""
        r = rollup_control("1.1.1", [_a("1.1.1-C00", "not_assessed")], checks_defined=False)
        self.assertFalse(r["checks_defined"])


class EvidenceRollupTest(unittest.TestCase):
    def test_weakest_evidence_wins(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "effective", evidence="approved"),
                                     _a("C02", "effective", evidence="stale")])
        self.assertEqual(r["evidence_status"], "stale")

    def test_superseded_counts_as_near_missing(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "effective", evidence="superseded"),
                                     _a("C02", "effective", evidence="partial")])
        self.assertEqual(r["evidence_status"], "superseded")

    def test_evidence_status_independent_of_assessment(self) -> None:
        r = rollup_control("2.5.1", [_a("C01", "ineffective", evidence="approved")])
        self.assertEqual(r["evidence_status"], "approved")
        self.assertEqual(r["assessment_status"], "ineffective")


class OverrideTest(unittest.TestCase):
    def _base(self):
        return rollup_control("2.5.1", [_a("C01", "ineffective")])

    def test_override_requires_rationale(self) -> None:
        with self.assertRaises(OverrideRationaleRequired):
            apply_rollup_override(self._base(), assessment_status="effective",
                                  rationale="   ", actor="admin", now="2026-01-01")

    def test_override_keeps_the_computed_value(self) -> None:
        """무엇을 무엇으로 뒤집었는지 남지 않으면 override 가 은폐가 된다."""
        r = apply_rollup_override(self._base(), assessment_status="exception_approved",
                                  rationale="보완통제로 위험 수용", actor="admin", now="2026-01-01")
        self.assertEqual(r["assessment_status"], "exception_approved")
        self.assertEqual(r["override"]["computed"], "ineffective")
        self.assertEqual(r["override"]["actor"], "admin")

    def test_override_does_not_erase_reason(self) -> None:
        r = apply_rollup_override(self._base(), assessment_status="effective",
                                  rationale="근거 있음", actor="admin", now="2026-01-01")
        self.assertIn("C01 ineffective", r["reason"])


class OrderingContractTest(unittest.TestCase):
    def test_order_vocabularies_are_stable(self) -> None:
        """순서가 바뀌면 과거 판정의 의미가 달라진다 — 어휘를 고정한다."""
        self.assertEqual(ASSESSMENT_ORDER[0], "design_deficient")
        self.assertEqual(ASSESSMENT_ORDER[-1], "effective")
        self.assertEqual(EVIDENCE_ORDER[0], "missing")
        self.assertEqual(EVIDENCE_ORDER[-1], "approved")

    def test_no_duplicates_in_order(self) -> None:
        self.assertEqual(len(set(ASSESSMENT_ORDER)), len(ASSESSMENT_ORDER))
        self.assertEqual(len(set(EVIDENCE_ORDER)), len(EVIDENCE_ORDER))


if __name__ == "__main__":
    unittest.main()
