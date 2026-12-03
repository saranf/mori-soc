"""세부점검 조회 라우트 (v0.6 PR6).

`routes/compliance.py` 는 이미 90KB 라 여기에 더 붓지 않는다. 신규 엔드포인트는
새 파일로만 낸다(compliance.py 분해 자체는 v0.7).

이 모듈이 내는 것은 **읽기 전용 한 개**다.

    GET /controls/detail/{control_id}/checks

한 통제의 세부점검 목록 + 주기 판정 + rollup + 심사원 안내(playbook)를 한 번에 준다.
화면이 여러 번 호출하지 않게 하되, 판정 편집은 제공하지 않는다 — v0.6 은 판정 UI 까지
가지 않는다(계획서 §1).
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.routes.context import RouteContext
from mori_soc.services import checks as checks_service
from mori_soc.services.check_evidence import link_summary
from mori_soc.services.check_rollup import rollup_control
from mori_soc.services.control_governance import _slug

logger = logging.getLogger("mori_soc.api.checks")


def _governance(repo: Any, kind: str) -> list[dict[str, Any]]:
    """governance 조회 실패로 화면 전체가 죽지 않게 한다 — 빈 목록으로 폴백."""
    loader = getattr(repo, "load_governance", None)
    if loader is None:
        return []
    try:
        return list(loader(kind) or [])
    except Exception:
        logger.warning("[checks] governance 조회 실패: kind=%s", kind, exc_info=True)
        return []


def register_checks(ctx: RouteContext) -> None:
    app = ctx.app

    @app.get("/controls/detail/{control_id}/checks", tags=["Compliance"])
    def control_checks(control_id: str, request: Request,
                       cycle_id: str | None = None) -> dict[str, Any]:
        """한 통제의 세부점검 · 판정 · rollup · 심사원 안내. admin·security 전용.

        세부점검이 저작되지 않은 통제는 **빈 목록이 아니라** `checks_defined=false` 로
        답한다. 화면이 "세부점검 미정의"를 명시할 수 있어야 하기 때문이다 —
        저작하지 않은 것을 평가 완료처럼 보이게 하지 않는다.
        """
        ctx.require_admin_or_security(request,
                                      detail="admin 또는 security 권한이 필요합니다.")
        repo = ctx.state_repo

        # control_definition_id 의 통제 부분은 _slug 로 소문자화돼 저장된다(ISO 'A.5.1' → 'a.5.1').
        suffixes = (f":{control_id}", f":{_slug(control_id)}")
        definitions = [d for d in _governance(repo, "check_definition")
                       if str(d.get("control_definition_id", "")).endswith(suffixes)]
        definitions.sort(key=lambda d: (int(d.get("sequence") or 0), str(d.get("display_code"))))

        assessments = {str(a.get("check_definition_id")): a
                       for a in _governance(repo, "check_assessment")
                       if not cycle_id or str(a.get("cycle_id")) == cycle_id}
        links_by_assessment: dict[str, list[dict[str, Any]]] = {}
        for link in _governance(repo, "check_evidence_link"):
            links_by_assessment.setdefault(str(link.get("check_assessment_id")), []).append(link)

        rows: list[dict[str, Any]] = []
        assessment_rows: list[dict[str, Any]] = []
        for d in definitions:
            check_id = str(d.get("check_id") or d.get("id") or "")
            assessment = assessments.get(check_id) or {}
            links = links_by_assessment.get(str(assessment.get("check_assessment_id") or ""), [])
            playbook = checks_service.playbook_for_check(str(d.get("check_uid") or "")) or {}
            rows.append({
                "check_id": check_id,
                "display_code": d.get("display_code"),
                "title": d.get("title"),
                "question_text": d.get("question_text"),
                "sequence": d.get("sequence"),
                "automation_candidates": d.get("automation_candidates") or [],
                # 판정이 아직 없으면 '모름'이지 '통과'가 아니다.
                "assessment_status": assessment.get("assessment_status") or "not_assessed",
                "evidence_status": assessment.get("evidence_status") or "missing",
                "applicability": assessment.get("applicability") or "pending_assessment",
                "reviewer": assessment.get("reviewer") or "",
                "reviewed_at": assessment.get("reviewed_at") or "",
                "assessment_note": assessment.get("assessment_note") or "",
                "evidence": link_summary(links),
                "playbook": {
                    "auditor_focus": playbook.get("auditor_focus") or {},
                    "good_evidence": playbook.get("good_evidence") or [],
                    "common_defects": playbook.get("common_defects") or [],
                    "auditor_questions": playbook.get("auditor_questions") or [],
                    # 이 증적으로는 증명할 수 없는 것 — 비워 두면 안 되는 자리다.
                    "caveats": playbook.get("caveats") or [],
                },
            })
            assessment_rows.append({
                "check_definition_id": check_id,
                "assessment_status": rows[-1]["assessment_status"],
                "evidence_status": rows[-1]["evidence_status"],
                "applicability": rows[-1]["applicability"],
                "assessment_note": rows[-1]["assessment_note"],
            })

        checks_defined = bool(definitions)
        rollup = rollup_control(control_id, assessment_rows, checks_defined=checks_defined)
        return {
            "control_id": control_id,
            "cycle_id": cycle_id or "",
            "checks_defined": checks_defined,
            "checks": rows,
            "rollup": rollup,
            "authoring": checks_service.authoring_summary(),
        }

    @app.get("/checks/{check_uid}/playbook", tags=["Compliance"])
    def check_playbook(check_uid: str, request: Request) -> dict[str, Any]:
        """세부점검 하나의 심사원 안내. 저작되지 않았으면 404."""
        ctx.require_admin_or_security(request,
                                      detail="admin 또는 security 권한이 필요합니다.")
        playbook = checks_service.playbook_for_check(check_uid)
        if playbook is None:
            raise HTTPException(status_code=404,
                                detail=f"{check_uid} 의 심사원 안내가 아직 저작되지 않았습니다.")
        return playbook
