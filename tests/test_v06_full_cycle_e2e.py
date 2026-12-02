"""v0.6 전 주기 E2E — MORI 철학을 코드로 증명하는 시나리오 하나.

목표 문장을 그대로 재생한다.

    한 조직이 ISMS-P 세부점검을 실제 기술증적과 연결하고,
    사람의 판단과 조치까지 남겨 특정 감사시점의 상태를 재현할 수 있다.

    ISMS-P 2023 import → 통제 194 → 세부점검 저작분
    → 2026 인증주기 → 증적 ingest → 사람 review
    → 한 점검 Fail → Gap 생성 → 조치 → 새 증적 → 재검증 → Gap close
    → 통제 effective → 감사시점 as-of 재현 → 재적재 후 동일 재현

DB 없이 순수 서비스로 돈다 — 어디서든 실행되어야 회귀를 늘 잡는다.
"""
from __future__ import annotations

import json
import unittest

from mori_soc.services import checks
from mori_soc.services.check_evidence import build_evidence_link, derive_evidence_status
from mori_soc.services.check_rollup import rollup_control
from mori_soc.services.control_catalog import load_catalog
from mori_soc.services.control_governance import (
    build_assurance_cycle,
    build_cycle_control,
    plan_catalog_import,
)
from mori_soc.services.gap_workflow import apply_transition, build_gap

T_IMPORT = "2026-01-01T00:00:00Z"
T_REVIEW = "2026-03-01T00:00:00Z"   # 감사 시점 A — 이때는 실패였다
T_FIXED = "2026-05-01T00:00:00Z"    # 감사 시점 B — 조치 후
CONTROL = "2.5.1"


class V06FullCycleE2E(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        # ── 1. ISMS-P import → governance 가 통제 정본 ────────────────────────
        catalog = load_catalog()
        plan = plan_catalog_import(catalog["controls"], now=T_IMPORT, created_by="e2e")
        self.control_defs = plan["control_definitions"]
        self.control = next(c for c in self.control_defs if c["display_code"] == CONTROL)

        # ── 2. 세부점검 적재 ─────────────────────────────────────────────────
        imported = checks.plan_check_import(
            checks.load_check_documents(), self.control_defs, now=T_IMPORT, created_by="e2e")
        self.assertEqual(imported["errors"], [])
        self.check_defs = [c for c in imported["check_definitions"]
                           if c["control_definition_id"] == self.control["control_id"]]
        self.assertGreaterEqual(len(self.check_defs), 4)

        # ── 3. 2026 인증주기 + 통제 인스턴스 ──────────────────────────────────
        self.cycle = build_assurance_cycle(
            cycle_id="cycle-2026", framework_version_id=self.control["framework_version_id"],
            name="2026 인증주기", period_start="2026-01-01", period_end="2026-12-31",
            now=T_IMPORT, created_by="e2e")
        self.cycle_control = build_cycle_control(
            cycle_id=self.cycle["id"], control_ref=self.control["control_id"],
            applicability="applicable", now=T_IMPORT, created_by="e2e")
        self.assessments = {
            d["check_id"]: checks.build_check_assessment(
                cycle_id=self.cycle["id"], cycle_control_id=self.cycle_control["id"],
                check_definition_id=d["check_id"], applicability="applicable",
                now=T_IMPORT, created_by="e2e")
            for d in self.check_defs
        }
        self.c01 = self.check_defs[0]["check_id"]
        self.c02 = self.check_defs[1]["check_id"]

    # ── 헬퍼 ────────────────────────────────────────────────────────────────
    def _rows(self, at: str | None = None) -> list[dict]:
        """rollup 입력. at 을 주면 그 시점으로 재생한 상태를 쓴다."""
        out = []
        for check_id, ca in self.assessments.items():
            state = checks.check_assessment_as_of(ca, at) if at else ca
            out.append({"check_definition_id": check_id,
                        "assessment_status": state["assessment_status"],
                        "evidence_status": state["evidence_status"],
                        "applicability": state.get("applicability", "applicable")})
        return out

    def _ingest(self, check_id: str, ref: str, observed_at: str, now: str) -> str:
        """기술 소스가 증적을 붙인다 → 증적 상태만 움직인다(판정은 사람 몫)."""
        ca = self.assessments[check_id]
        links = [build_evidence_link(
            check_assessment_id=ca["id"], evidence_kind="live_observation",
            evidence_ref=ref, role="primary", observed_at=observed_at,
            created_by="collector", now=now)]
        status = derive_evidence_status(links, now=now, max_age_days=35)
        before = ca["assessment_status"]
        checks.apply_check_assessment_update(ca, actor="collector", now=now,
                                             evidence_status=status)
        # 자동 수집은 사람의 판단을 대체하지 않는다.
        self.assertEqual(ca["assessment_status"], before)
        return status

    # ── 시나리오 ────────────────────────────────────────────────────────────
    def test_full_cycle(self) -> None:
        # ── 4. 증적 ingest — 전 점검에 자동 증적 ─────────────────────────────
        for check_id in self.assessments:
            self.assertEqual(
                self._ingest(check_id, f"ldap:export:{check_id}", T_REVIEW, T_REVIEW),
                "available")
        self.assertEqual(rollup_control(CONTROL, self._rows())["assessment_status"],
                         "not_assessed",
                         "증적이 붙었다고 통제가 평가된 것이 되면 안 된다.")

        # ── 5. 사람 review — C02 만 실패 ─────────────────────────────────────
        for check_id, ca in self.assessments.items():
            if check_id == self.c02:
                continue
            checks.apply_check_assessment_update(
                ca, actor="reviewer", now=T_REVIEW, evidence_status="approved",
                assessment_status="effective", rationale="표본 전수 확인")
        checks.apply_check_assessment_update(
            self.assessments[self.c02], actor="reviewer", now=T_REVIEW,
            evidence_status="approved", assessment_status="ineffective",
            rationale="퇴직자 계정 3건 잔존")

        failed = rollup_control(CONTROL, self._rows())
        self.assertEqual(failed["assessment_status"], "ineffective",
                         "하나가 실패하면 통제는 실패다.")
        self.assertEqual(failed["evidence_status"], "approved",
                         "증적이 완비된 것과 통제가 작동하는 것은 다른 사실이다.")
        self.assertTrue(any(self.c02 in r for r in failed["reason"]),
                        "왜 실패인지 말하지 못하는 판정은 쓸모없다.")

        # ── 6. Gap 생성 → 조치 → 재검증 → close ──────────────────────────────
        gap = build_gap(source="check_assessment", control_id=CONTROL, key="leavers",
                        title="퇴직자 계정 잔존", detail="3건", now=T_REVIEW,
                        created_by="reviewer", check_id=self.c02)
        self.assertEqual(gap["check_id"], self.c02,
                         "조치가 어느 세부점검에서 나왔는지 남아야 한다.")
        apply_transition(gap, "confirmed", actor="reviewer", now=T_REVIEW,
                         assignee="infra", due_date="2026-04-30")
        apply_transition(gap, "remediation", actor="infra", now="2026-04-01T00:00:00Z")

        # 조치 후 새 증적 → 재검증
        self._ingest(self.c02, "ldap:export:after-remediation", T_FIXED, T_FIXED)
        checks.apply_check_assessment_update(
            self.assessments[self.c02], actor="reviewer", now=T_FIXED,
            evidence_status="approved", assessment_status="effective",
            rationale="재확인 결과 잔존 계정 0건")
        apply_transition(gap, "resolved", actor="reviewer", now=T_FIXED,
                         resolution_type="manually_verified",
                         note="퇴직자 계정 전량 회수 확인")
        self.assertEqual(gap["status"], "resolved")

        # ── 7. 통제가 유효해진다 ─────────────────────────────────────────────
        fixed = rollup_control(CONTROL, self._rows())
        self.assertEqual(fixed["assessment_status"], "effective")
        self.assertEqual(fixed["reason"], [])

        # ── 8. 감사시점 재현 — 지금 유효해도 그때는 실패였다 ──────────────────
        self.assertEqual(
            rollup_control(CONTROL, self._rows(T_IMPORT))["assessment_status"],
            "not_assessed")
        self.assertEqual(
            rollup_control(CONTROL, self._rows(T_REVIEW))["assessment_status"],
            "ineffective",
            "나중의 성공이 과거의 실패를 덮으면 감사 증적이 아니다.")
        self.assertEqual(
            rollup_control(CONTROL, self._rows(T_FIXED))["assessment_status"],
            "effective")

        # ── 9. 판단 근거가 시점별로 보존된다 ─────────────────────────────────
        snapshots = self.assessments[self.c02]["assessments"]
        self.assertEqual([s["status"] for s in snapshots], ["ineffective", "effective"])
        self.assertEqual(snapshots[0]["rationale"], "퇴직자 계정 3건 잔존")

        # ── 10. 직렬화 왕복(재시작) 후에도 똑같이 재현된다 ────────────────────
        revived = {k: json.loads(json.dumps(v)) for k, v in self.assessments.items()}
        self.assessments = revived
        self.assertEqual(
            rollup_control(CONTROL, self._rows(T_REVIEW))["assessment_status"],
            "ineffective")
        self.assertEqual(
            rollup_control(CONTROL, self._rows(T_FIXED))["assessment_status"],
            "effective")

    def test_no_threshold_shortcut_anywhere_in_the_cycle(self) -> None:
        """주기 어디에서도 '대부분 통과'가 준수로 바뀌지 않는다."""
        ids = list(self.assessments)
        for check_id in ids[:-1]:
            checks.apply_check_assessment_update(
                self.assessments[check_id], actor="r", now=T_REVIEW,
                evidence_status="approved", assessment_status="effective", rationale="ok")
        checks.apply_check_assessment_update(
            self.assessments[ids[-1]], actor="r", now=T_REVIEW,
            evidence_status="approved", assessment_status="ineffective", rationale="fail")
        r = rollup_control(CONTROL, self._rows())
        self.assertEqual(r["assessment_status"], "ineffective")

    def test_unauthored_control_stays_honest(self) -> None:
        """세부점검이 없는 통제는 평가 완료처럼 보이지 않는다."""
        control = next(c for c in self.control_defs if c["display_code"] == "1.1.1")
        default = checks.default_check_for_control(control, now=T_IMPORT)
        self.assertTrue(default["metadata"]["is_default"])
        r = rollup_control("1.1.1", [{"check_definition_id": default["check_id"],
                                      "assessment_status": "not_assessed",
                                      "evidence_status": "missing",
                                      "applicability": "applicable"}],
                           checks_defined=False)
        self.assertFalse(r["checks_defined"])
        self.assertEqual(r["assessment_status"], "not_assessed")


if __name__ == "__main__":
    unittest.main()
