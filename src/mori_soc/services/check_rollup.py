"""세부점검 → 통제 roll-up (v0.6 PR4).

**Control assessment = weakest unresolved applicable check** (ADR-0003).

왜 점수화하지 않는가 — `score >= 80 → compliant` 로 합산하면 남은 20% 안의 실패가 화면에서
사라진다. 감사에서 그 20% 가 지적되면 제품이 거짓을 말한 것이 된다. MORI 의 가치는 기능 수가
아니라 숫자를 믿을 수 있다는 것이므로, 합산은 **항상 보수적인 방향으로만** 한다.

이 모듈이 지키는 규칙:

  1. 적용 대상(applicable)인 점검만 계산한다. not_applicable 은 빼되 **제외 사유를 남긴다**.
  2. 미해결 점검이 하나라도 있으면 통제는 그중 **가장 약한 상태**를 따른다.
  3. 결과에는 항상 `reason` 이 붙는다 — 왜 그렇게 판정됐는지 말할 수 없으면 그 판정은 쓸모없다.
  4. 사람이 뒤집으려면 **rationale 이 필수**다. 근거 없는 override 는 받지 않는다.
  5. 세부점검이 저작되지 않은 통제는 빈 결과가 아니라 `checks_defined=False` 로 **명시**한다.
"""
from __future__ import annotations

from typing import Any

__all__ = [
    "ASSESSMENT_ORDER",
    "EVIDENCE_ORDER",
    "rollup_control",
    "apply_rollup_override",
    "OverrideRationaleRequired",
]


class OverrideRationaleRequired(ValueError):
    """rationale 없이 rollup 결과를 뒤집으려 할 때. 근거 없는 override 는 받지 않는다."""


# 판정 상태를 **약한 것부터** 나열한다. 앞에 있을수록 통제 전체를 끌어내린다.
#
# not_assessed(모름)를 알려진 실패보다 뒤에 두는 이유: '모름'은 나쁜 소식이지만
# '확인된 실패'보다 더 강한 부정 신호는 아니다. 다만 모름이 가려지지 않도록 미해결 점검은
# 전부 `reason` 에 나열한다 — 더 나쁜 상태가 대표값을 가져가도 목록에는 남는다.
ASSESSMENT_ORDER = (
    "design_deficient",       # 설계 자체가 미비
    "ineffective",            # 운영이 실패
    "remediation_required",   # 조치가 필요
    "not_assessed",           # 아직 평가하지 않음
    "implemented",            # 구현은 됨(운영 미확인)
    "operating",              # 운영 중
    "exception_approved",     # 예외 승인
    "effective",              # 유효
)

# 증적 상태를 **약한 것부터**. superseded 는 '대체되어 현재 증적이 아님'이므로 missing 다음이다.
EVIDENCE_ORDER = (
    "missing",
    "superseded",
    "stale",
    "partial",
    "available",
    "reviewed",
    "approved",
)

# 아직 해소되지 않은 판정 — 하나라도 있으면 통제는 이 중 가장 약한 것을 따른다.
_UNRESOLVED = frozenset({"not_assessed", "design_deficient", "implemented",
                         "ineffective", "remediation_required"})

# 계산에서 제외하는 적용성. 제외했다는 사실 자체는 결과에 남긴다.
_EXCLUDED_APPLICABILITY = frozenset({"not_applicable", "inherited", "shared_responsibility"})


def _rank(value: str, order: tuple[str, ...]) -> int:
    """어휘 밖의 값은 **가장 약한 것으로 취급**한다 — 모르는 상태를 좋게 봐주지 않는다."""
    try:
        return order.index(value)
    except ValueError:
        return -1


def _weakest(values: list[str], order: tuple[str, ...], fallback: str) -> str:
    if not values:
        return fallback
    return min(values, key=lambda v: _rank(v, order))


def rollup_control(
    control_ref: str,
    assessments: list[dict[str, Any]],
    *,
    checks_defined: bool = True,
) -> dict[str, Any]:
    """세부점검 판정 목록 → 통제 단위 상태.

    `assessments` 는 `checks.build_check_assessment()` 가 만든 레코드들이다.
    `checks_defined=False` 면 세부점검이 저작되지 않아 default check 로 폴백한 경우다 —
    결과에 그대로 표시해 UI 가 "세부점검 미정의"를 **명시**할 수 있게 한다.
    """
    counts: dict[str, int] = {}
    excluded: list[dict[str, str]] = []
    applicable: list[dict[str, Any]] = []

    for a in assessments:
        status = str(a.get("assessment_status") or "not_assessed")
        counts[status] = counts.get(status, 0) + 1
        applicability = str(a.get("applicability") or "pending_assessment")
        if applicability in _EXCLUDED_APPLICABILITY:
            excluded.append({
                "check": str(a.get("check_definition_id") or ""),
                "applicability": applicability,
                # 제외 사유가 비어 있으면 "왜 안 봤는지" 설명할 수 없다.
                "reason": str(a.get("assessment_note") or ""),
            })
            continue
        applicable.append(a)

    reason: list[str] = []
    if not assessments:
        assessment_status, evidence_status = "not_assessed", "missing"
        reason.append("세부점검 판정이 하나도 없습니다.")
    elif not applicable:
        # 전부 제외 — 통제 자체가 적용 대상이 아니라는 뜻이다. 임의로 effective 로 만들지 않는다.
        assessment_status, evidence_status = "not_assessed", "missing"
        reason.append("적용 대상 세부점검이 없습니다(전부 제외).")
    else:
        unresolved = [a for a in applicable
                      if str(a.get("assessment_status") or "not_assessed") in _UNRESOLVED]
        pool = unresolved or applicable
        assessment_status = _weakest(
            [str(a.get("assessment_status") or "not_assessed") for a in pool],
            ASSESSMENT_ORDER, "not_assessed")
        evidence_status = _weakest(
            [str(a.get("evidence_status") or "missing") for a in applicable],
            EVIDENCE_ORDER, "missing")
        # 미해결은 대표값이 무엇이든 **전부** 나열한다 — '모름'이 더 나쁜 상태에 가려지지 않게.
        for a in unresolved:
            code = str(a.get("check_definition_id") or "")
            reason.append(f"{code} {a.get('assessment_status') or 'not_assessed'}")
        for a in applicable:
            ev = str(a.get("evidence_status") or "missing")
            if ev in ("missing", "superseded", "stale", "partial"):
                reason.append(f"{a.get('check_definition_id')} evidence {ev}")

    return {
        "control": control_ref,
        "checks_defined": checks_defined,
        "evidence_status": evidence_status,
        "assessment_status": assessment_status,
        "checks": counts,
        "applicable": len(applicable),
        "excluded": excluded,
        "reason": reason,
        "override": None,
    }


def apply_rollup_override(
    rollup: dict[str, Any],
    *,
    assessment_status: str,
    rationale: str,
    actor: str,
    now: str,
) -> dict[str, Any]:
    """사람이 rollup 결과를 뒤집는다. **rationale 필수**.

    자동 판정을 사람이 이길 수 있어야 현실을 반영하지만, 근거 없이 이기면 그 순간
    숫자를 믿을 수 없게 된다. 계산값(`computed`)은 지우지 않고 함께 남긴다 —
    무엇을 무엇으로 뒤집었는지 나중에 확인할 수 있어야 한다.
    """
    if not rationale.strip():
        raise OverrideRationaleRequired(
            "rollup 결과를 override 하려면 rationale 이 필요합니다(ADR-0003).")
    result = dict(rollup)
    result["override"] = {
        "assessment_status": assessment_status,
        "computed": rollup.get("assessment_status"),
        "rationale": rationale,
        "actor": actor,
        "at": now,
    }
    result["assessment_status"] = assessment_status
    return result
