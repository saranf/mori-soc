"""CheckAssessment — 주기별 세부점검 판정과 감사시점 재현(v0.6 PR4).

지키는 것:
  - evidence_status(사실)와 assessment_status(사람 판단)가 **끝까지 분리**된다.
  - 판단에 이르면 그 근거가 불변 스냅샷으로 고정된다 — 이후 증적이 바뀌어도 남는다.
  - history 재생으로 특정 시점 상태를 정확히 복원한다.
"""
from __future__ import annotations

import unittest

from mori_soc.services import checks

_T0 = "2026-01-01T00:00:00Z"
_T1 = "2026-02-01T00:00:00Z"
_T2 = "2026-03-01T00:00:00Z"


def _new(**kw):
    base = dict(cycle_id="cycle-2026", cycle_control_id="cycle-2026:2.5.1",
                check_definition_id="isms-p:2023:2.5.1:2.5.1-c01", now=_T0, created_by="setup")
    base.update(kw)
    return checks.build_check_assessment(**base)


class BuildTest(unittest.TestCase):
    def test_initial_state_is_conservative(self) -> None:
        ca = _new()
        self.assertEqual(ca["evidence_status"], "missing")
        self.assertEqual(ca["assessment_status"], "not_assessed")
        self.assertEqual(ca["applicability"], "pending_assessment")
        self.assertEqual(ca["revision"], 0)

    def test_initial_history_enables_as_of_replay(self) -> None:
        """생성 시점 상태가 이력에 없으면 as-of 재생의 시작점이 없다."""
        ca = _new()
        self.assertEqual(len(ca["history"]), 1)
        self.assertEqual(ca["history"][0]["changed"]["assessment_status"], "not_assessed")


class UpdateTest(unittest.TestCase):
    def test_no_change_leaves_no_history(self) -> None:
        ca = _new()
        checks.apply_check_assessment_update(ca, actor="u", now=_T1,
                                             assessment_status="not_assessed")
        self.assertEqual(len(ca["history"]), 1)
        self.assertEqual(ca["revision"], 0)

    def test_change_appends_history_and_bumps_revision(self) -> None:
        ca = _new()
        checks.apply_check_assessment_update(ca, actor="u", now=_T1, evidence_status="available")
        self.assertEqual(ca["evidence_status"], "available")
        self.assertEqual(ca["revision"], 1)
        self.assertEqual(ca["history"][-1]["changed"], {"evidence_status": "available"})

    def test_evidence_and_assessment_are_independent(self) -> None:
        """증적이 완비돼도 통제는 작동하지 않을 수 있다 — 이걸 표현 못하면 설계가 틀린 것이다."""
        ca = _new()
        checks.apply_check_assessment_update(ca, actor="rev", now=_T1,
                                             evidence_status="approved",
                                             assessment_status="ineffective",
                                             rationale="승인일보다 계정 생성일이 빠른 건 다수")
        self.assertEqual(ca["evidence_status"], "approved")
        self.assertEqual(ca["assessment_status"], "ineffective")

    def test_judgment_freezes_its_basis(self) -> None:
        """판단 근거가 고정되지 않으면 나중에 증적이 바뀔 때 과거 판단을 설명할 수 없다."""
        ca = _new()
        checks.apply_check_assessment_update(ca, actor="rev", now=_T1,
                                             assessment_status="effective",
                                             evidence_set_hash="sha256:abc",
                                             rationale="표본 20건 전수 확인")
        snap = ca["assessments"][-1]
        self.assertEqual(snap["assessment_version"], 1)
        self.assertEqual(snap["status"], "effective")
        self.assertEqual(snap["evidence_set_hash"], "sha256:abc")
        self.assertEqual(snap["assessed_by"], "rev")
        self.assertEqual(snap["rationale"], "표본 20건 전수 확인")

    def test_progress_only_change_does_not_freeze_a_judgment(self) -> None:
        ca = _new()
        checks.apply_check_assessment_update(ca, actor="u", now=_T1, evidence_status="available")
        self.assertNotIn("assessments", ca)

    def test_reviewer_recorded_on_judgment(self) -> None:
        ca = _new()
        checks.apply_check_assessment_update(ca, actor="rev", now=_T1,
                                             assessment_status="effective", rationale="ok")
        self.assertEqual(ca["reviewed_by"], "rev")
        self.assertEqual(ca["reviewed_at"], _T1)


class AsOfTest(unittest.TestCase):
    def _timeline(self):
        ca = _new()
        checks.apply_check_assessment_update(ca, actor="u", now=_T1,
                                             evidence_status="available",
                                             assessment_status="ineffective", rationale="r1")
        checks.apply_check_assessment_update(ca, actor="u", now=_T2,
                                             evidence_status="approved",
                                             assessment_status="effective", rationale="r2")
        return ca

    def test_as_of_before_any_change(self) -> None:
        state = checks.check_assessment_as_of(self._timeline(), _T0)
        self.assertEqual(state["assessment_status"], "not_assessed")
        self.assertEqual(state["evidence_status"], "missing")

    def test_as_of_middle_point(self) -> None:
        """감사시점 재현 — 그때는 실패였다는 사실이 나중 성공으로 덮이면 안 된다."""
        state = checks.check_assessment_as_of(self._timeline(), _T1)
        self.assertEqual(state["assessment_status"], "ineffective")
        self.assertEqual(state["evidence_status"], "available")

    def test_as_of_latest(self) -> None:
        state = checks.check_assessment_as_of(self._timeline(), _T2)
        self.assertEqual(state["assessment_status"], "effective")

    def test_as_of_future_matches_current(self) -> None:
        ca = self._timeline()
        state = checks.check_assessment_as_of(ca, "2099-01-01T00:00:00Z")
        self.assertEqual(state["assessment_status"], ca["assessment_status"])


if __name__ == "__main__":
    unittest.main()
