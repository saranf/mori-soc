"""요청 본문 모델 — 쓰기 API 가 받는 필드를 한 곳에 적는다(QA 2026-12-19 · 공개 준비).

예전 핸들러는 본문을 ``dict[str, Any]`` 로 받아, 모르는 필드는 조용히 버리고 틀린 타입(문자열 자리에 목록 등)은
``str()`` 로 뭉개 저장했다. OpenAPI 문서에도 "object" 로만 나와 무엇을 보내야 하는지 알 수 없었다.

여기 모델은 ``extra="forbid"`` — **모르는 필드 · 틀린 타입은 422** 다. 값의 뜻(허용 상태 · 날짜 형식 · 범위)은
지금처럼 핸들러가 확인하고 400 으로 답한다. 핸들러는 ``body.model_dump(exclude_unset=True)`` 로 예전과 같은 dict 를 쓴다.

새 쓰기 핸들러는 dict 로 받지 않는다 — tests/test_request_body_models.py 가 dict 본문 핸들러 수가 늘지 않게 막는다.
보안에 닿는 쓰기 경로(로그인 · 위험 결정 · 조치 계획/예외 · 경보 분류 · 계정 호스트 연결)부터 옮겼다.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, StrictBool


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def as_payload(self) -> dict[str, Any]:
        """보낸 필드만 담은 dict — 핸들러의 ``payload.get(...)`` 가 예전과 같이 동작한다."""
        return self.model_dump(exclude_unset=True)


class EvidenceVoidBody(_Body):
    """근거 없는 증적 무효 처리 — 기본은 dry-run. 문자열 "true" 같은 값은 422(실수로 적용되지 않게)."""
    apply: StrictBool = False
    undo: StrictBool = False
    resnapshot: StrictBool = False
    repos: list[str] = []


class LoginBody(_Body):
    username: str = ""
    password: str = ""


class VulnPlanBody(_Body):
    plan_text: str = ""
    plan_target_date: str = ""
    # 기록자는 로그인 계정이다 — 인증이 켜져 있으면 이 값은 쓰지 않는다(RouteContext.actor). 예전 클라이언트 호환용.
    plan_updated_by: str | None = None


class VulnExceptionBody(_Body):
    exception_until: str = ""
    exception_reason: str = ""
    exception_updated_by: str | None = None   # 위와 같음 — 인증이 켜져 있으면 무시


class VulnRiskBody(_Body):
    impact: int | None = None          # 1..3 — 둘 다 주면 수동 산정, 아니면 자동 제안값
    likelihood: int | None = None
    treatment: str = ""
    accept_reason: str = ""
    accept_approver: str = ""
    residual_level: str = ""
    review_due: str = ""
    assessed_by: str | None = None     # 인증이 켜져 있으면 무시


class TriageBody(_Body):
    status: str = ""
    analyst: str = ""
    note: str | None = None
    actor: str | None = None           # 인증이 켜져 있으면 무시
    zabbix_ack: bool | None = None     # Zabbix 에 확인(ack)을 함께 남길지 — 없으면 상태에 따른다


class HostLinkBody(_Body):
    asset: str = ""                    # 자산 호스트명 · host_id · 별칭


__all__ = ["HostLinkBody", "LoginBody", "TriageBody", "VulnExceptionBody", "VulnPlanBody", "VulnRiskBody"]
