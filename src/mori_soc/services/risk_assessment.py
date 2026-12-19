"""취약점 위험성 평가(Risk Assessment) 산정 엔진 — R-1.

ISMS-P(2.10 시스템 및 서비스 보안 / 위험관리) · ISO/IEC 27001:2022(6.1.2, 8.8)
요구사항인 **위험도 = 영향도(Impact) × 발생가능성(Likelihood)** 를 산정한다.

설계 원칙:
- 순수 함수. 모델/DB에 의존하지 않고 문자열·정수만 다룬다(단위 테스트 용이).
  (아래쪽 ``vuln_risk`` · ``host_risk_scores`` 만 취약점 객체와 운영 상태 dict 를 받는다 — 역시 저장소는 안 건드린다.)
- 영향도 축은 이미 존재하는 **자산 중요도 상/중/하**(``asset_classifier`` 산출값 +
  ``asset_owners`` override, ``payloads.py``에서 해석)를 그대로 재사용한다.
- 발생가능성 축은 현재 데이터에 CVSS 숫자 점수가 없으므로(스키마·모델 부재)
  **severity(critical~info)** 를 기본값으로 하고, 조치 맥락(패치 가용·예외 만료)으로
  보정한다. 추후 폴러가 CVSS를 적재하면 5×5로 승격하기 쉽도록 축을 분리해 둔다.

3×3 매트릭스(영향도 × 발생가능성 = 점수 1~9)를 4개 위험등급으로 매핑한다::

    발생가능성→   하(1)   중(2)   상(3)
    영향도 상(3)   중간3   높음6   매우높음9
    영향도 중(2)   낮음2   중간4   높음6
    영향도 하(1)   낮음1   낮음2   중간3
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from mori_soc.services.asset_classifier import classify_server_as_dict

# ── 축 정의 ────────────────────────────────────────────────────────────────
# 영향도(Impact): 자산 중요도 상/중/하 → 3/2/1
IMPACT_SCORE: dict[str, int] = {"상": 3, "중": 2, "하": 1}

# 발생가능성(Likelihood) 기본값: severity → 3/2/1
SEVERITY_LIKELIHOOD: dict[str, int] = {
    "critical": 3,
    "high": 3,
    "medium": 2,
    "low": 1,
    "info": 1,
}

# 위험등급 라벨 (score 1~9 → 4단계)
RISK_LEVELS: list[tuple[int, str, str]] = [
    # (이 점수 이하이면, 국문 등급, 영문 등급)
    (2, "낮음", "Low"),
    (4, "중간", "Medium"),
    (6, "높음", "High"),
    (9, "매우높음", "Critical"),
]

_DEFAULT_IMPACT = 2  # 중요도 미상 → '중'
_DEFAULT_LIKELIHOOD = 1  # severity 미상 → '하'
_LABEL_BY_SCORE = {3: "상", 2: "중", 1: "하"}


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    """단일 (자산, 취약점) 조합의 산정 결과."""

    impact: int              # 영향도 1~3 (보정 후 — Critical 이면 자산 중요도보다 한 단계 높다)
    likelihood: int          # 발생가능성 1~3 (보정 후, clamp)
    score: int               # impact * likelihood (1~9)
    level: str               # 낮음 / 중간 / 높음 / 매우높음
    level_en: str            # Low / Medium / High / Critical
    impact_label: str        # 상 / 중 / 하
    likelihood_label: str    # 상 / 중 / 하
    likelihood_base: int     # 보정 전 severity 기반 발생가능성(감사 추적용)
    impact_base: int = 0     # 보정 전 자산 중요도 기반 영향도(감사 추적용). 0 = 수동 산정이라 해당 없음

    def to_dict(self) -> dict[str, object]:
        """API/CSV 직렬화용 평탄 dict."""
        return {
            "impact": self.impact,
            "impact_base": self.impact_base or self.impact,
            "likelihood": self.likelihood,
            "likelihood_base": self.likelihood_base,
            "score": self.score,
            "level": self.level,
            "level_en": self.level_en,
            "impact_label": self.impact_label,
            "likelihood_label": self.likelihood_label,
        }


def _clamp(value: int, low: int = 1, high: int = 3) -> int:
    return max(low, min(high, value))


def _level_for(score: int) -> tuple[str, str]:
    for threshold, ko, en in RISK_LEVELS:
        if score <= threshold:
            return ko, en
    return RISK_LEVELS[-1][1], RISK_LEVELS[-1][2]


def assess_risk(
    importance: str | None,
    severity: str | None,
    *,
    fixed_available: bool = False,
    exception_expired: bool = False,
) -> RiskAssessment:
    """영향도(자산 중요도) × 발생가능성(severity + 보정) → 위험등급.

    Args:
        importance: 자산 중요도 ``"상"/"중"/"하"`` (미상/None → '중' 처리).
        severity: 취약점 ``"critical"/"high"/"medium"/"low"/"info"``
            (미상/None → '하' 처리).
        fixed_available: 수정 버전(``fixed_version``)이 존재하면 True.
            공개 패치가 있다는 것은 취약점이 공개·알려져 있어 악용 가능성이
            높다는 신호이므로 발생가능성을 +1 보정한다.
        exception_expired: 등록된 예외(exception)의 유효기간이 만료됐는데도
            방치된 경우 True. 통제 공백으로 보고 발생가능성을 +1 보정한다.

    Returns:
        RiskAssessment. 발생가능성 보정(패치 공개 · 예외 만료)과 영향도 보정(Critical)은 각각 1~3으로 clamp된다.

    영향도 보정: 심각도가 Critical 이면 영향도를 한 단계 올린다. Critical(원격 코드 실행 · 권한 탈취급)은 그 자산에서
    끝나지 않고 옆 자산으로 번지는 발판이 되므로, 자산 중요도가 '하'라는 이유만으로 "중간"에 머물게 두지 않는다 —
    예전엔 중요도 '하' 자산의 Critical 이 3점(중간)이었다(QA 2026-12-19). 매트릭스는 3×3(1~9) 그대로다.
    """
    impact_base = IMPACT_SCORE.get((importance or "").strip(), _DEFAULT_IMPACT)
    impact = _clamp(impact_base + 1) if (severity or "").strip().lower() == "critical" else impact_base

    likelihood_base = SEVERITY_LIKELIHOOD.get((severity or "").strip().lower(), _DEFAULT_LIKELIHOOD)
    likelihood = likelihood_base
    if fixed_available:
        likelihood += 1
    if exception_expired:
        likelihood += 1
    likelihood = _clamp(likelihood)

    score = impact * likelihood
    level, level_en = _level_for(score)

    return RiskAssessment(
        impact=impact,
        likelihood=likelihood,
        score=score,
        level=level,
        level_en=level_en,
        impact_label=_LABEL_BY_SCORE[impact],
        likelihood_label=_LABEL_BY_SCORE[likelihood],
        likelihood_base=likelihood_base,
        impact_base=impact_base,
    )


def grade_from_axes(impact: int, likelihood: int) -> RiskAssessment:
    """영향도·발생가능성 축(1~3)을 직접 받아 등급을 산정한다.

    평가자가 자동 제안(``assess_risk``)을 수용하지 않고 두 축을 **수동 조정**할 때
    사용한다. severity 기반이 아니므로 ``likelihood_base = likelihood``.
    범위를 벗어난 값은 1~3으로 clamp된다.
    """
    impact = _clamp(int(impact))
    likelihood = _clamp(int(likelihood))
    score = impact * likelihood
    level, level_en = _level_for(score)
    return RiskAssessment(
        impact=impact,
        likelihood=likelihood,
        score=score,
        level=level,
        level_en=level_en,
        impact_label=_LABEL_BY_SCORE[impact],
        likelihood_label=_LABEL_BY_SCORE[likelihood],
        likelihood_base=likelihood,
    )


# ── 취약점 1건 · 호스트 1대의 위험 (화면 공용 — 취약점 탭 · 위험 매트릭스 · 콘솔 호스트 위험 요약이 같은 식) ──────
def effective_importance(hostname: str, asset_owners: Mapping[str, Mapping[str, Any]]) -> tuple[str, str]:
    """자산 중요도와 출처 — ("상"/"중"/"하", "owner"(담당자 수동지정) | "auto"(호스트명 자동분류))."""
    owner_importance = ((asset_owners.get(hostname) or {}).get("importance") or "").strip()
    if owner_importance:
        return owner_importance, "owner"
    return classify_server_as_dict(hostname).get("importance", "중"), "auto"


def level_for_score(score: int) -> str:
    """위험점수(1~9) → 국문 위험등급 — 화면·지표가 쓰는 유일한 경계표(RISK_LEVELS)."""
    return _level_for(int(score))[0]


def exception_expired(vuln_id: str, vuln_actions: Mapping[str, Mapping[str, Any]]) -> bool:
    """등록된 예외(exception_until)가 만료(통제 공백)인가 — 조치 상태와 같은 규칙(metrics.remediation_state)."""
    # metrics 가 이 모듈을 불러오므로 여기서 늦게 불러온다
    from mori_soc.services.metrics import day_of

    due = day_of((vuln_actions.get(vuln_id) or {}).get("exception_until"))
    return due is not None and due < datetime.now(tz=timezone.utc).date()


def vuln_risk(
    vuln: Any,
    hostname: str,
    *,
    asset_owners: Mapping[str, Mapping[str, Any]],
    vuln_actions: Mapping[str, Mapping[str, Any]],
    risk_register: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """취약점 1건의 위험 — 저장된 평가가 있으면 그 값, 없으면 자동 제안(assess_risk). assessed 로 구분."""
    stored = risk_register.get(vuln.vuln_id)
    if stored and stored.get("score"):
        return {"impact": stored["impact"], "likelihood": stored["likelihood"], "score": stored["score"],
                "level": stored["level"], "treatment": stored.get("treatment", ""), "assessed": True}
    importance, _source = effective_importance(hostname, asset_owners)
    a = assess_risk(
        importance, getattr(vuln, "severity", "info"),
        fixed_available=bool(getattr(vuln, "fixed_version", None)),
        exception_expired=exception_expired(vuln.vuln_id, vuln_actions),
    )
    return {"impact": a.impact, "likelihood": a.likelihood, "score": a.score, "level": a.level,
            "treatment": "", "assessed": False}


def host_risk_scores(
    vulnerabilities: Iterable[Any],
    hostnames: Mapping[str, str],
    *,
    asset_owners: Mapping[str, Mapping[str, Any]],
    vuln_actions: Mapping[str, Mapping[str, Any]],
    risk_register: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """호스트 위험점수 = 그 호스트의 **열린** 취약점 위험(vuln_risk, 1~9) 중 최댓값과 그 등급.

    hostname → {"score", "level"}. 열린 취약점이 없는 호스트는 키가 없다(읽는 쪽이 0 으로 본다).
    저장하지 않고 읽을 때마다 계산한다 — 취약점이 닫히거나 평가·중요도가 바뀌면 바로 내려간다/바뀐다.
    hostname 으로 묶는 것은 취약점 탭(risk-summary 의 hostname)과 같은 기준.
    """
    best: dict[str, dict[str, Any]] = {}
    for v in vulnerabilities:
        if v.resolved_at is not None:
            continue
        hostname = hostnames.get(v.host_id, v.host_id)
        r = vuln_risk(v, hostname, asset_owners=asset_owners, vuln_actions=vuln_actions, risk_register=risk_register)
        if hostname not in best or r["score"] > best[hostname]["score"]:
            best[hostname] = {"score": r["score"], "level": r["level"]}
    return best


__all__ = [
    "RiskAssessment",
    "assess_risk",
    "grade_from_axes",
    "effective_importance",
    "exception_expired",
    "level_for_score",
    "vuln_risk",
    "host_risk_scores",
    "IMPACT_SCORE",
    "SEVERITY_LIKELIHOOD",
    "RISK_LEVELS",
]
