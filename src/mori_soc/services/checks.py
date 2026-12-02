"""CheckDefinition — 인증기준 세부점검(v0.6 PR3).

통제(Control)가 "지켜야 할 관리 기준"이라면 세부점검(Check)은 **실제 평가 단위**다.
통제 하나에는 서로 독립적인 확인 사항이 여러 개 들어 있어서, 통제 단위로만 판정하면
"부분적으로 되고 있다"를 표현할 수 없다. 배경은 ``docs/CHECK_MODEL.md``.

`control_governance.py` 가 이미 크므로(40KB+) 세부점검 축은 여기로 분리한다.
이 모듈은 **순수 도메인 함수**만 둔다 — DB·HTTP 를 모른다.

    build_check_definition()      레코드 1건 생성(content_hash 포함)
    validate_check_definition()   구조 검증 → 오류 메시지 목록
    plan_check_import()           콘텐츠 문서 → CheckDefinition 목록
    default_check_for_control()   세부점검이 없는 통제의 암묵 1:1 폴백

CheckDefinition 은 ControlDefinition 과 마찬가지로 **FrameworkVersion 안에서 불변**이다.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

from mori_soc.services.control_governance import (
    INTERPRETATION_TYPES,
    _slug,
    content_hash,
)

__all__ = [
    "CHECK_APPLICABILITY_SCOPES",
    "DEFAULT_CHECK_SUFFIX",
    "build_check_definition",
    "validate_check_definition",
    "plan_check_import",
    "default_check_for_control",
    "check_display_code",
    "load_check_catalog",
    "load_check_documents",
    "load_playbook",
    "playbook_for_check",
    "authoring_summary",
    "CHECK_JUDGMENTS",
    "UNRESOLVED_ASSESSMENTS",
    "build_check_assessment",
    "apply_check_assessment_update",
    "check_assessment_as_of",
]

# 적용 판단의 기준이 되는 범위 어휘. 콘텐츠가 이 밖의 값을 쓰면 검증에서 잡는다.
CHECK_APPLICABILITY_SCOPES = ("always", "conditional", "scoped_assets", "scoped_services")

# 세부점검이 저작되지 않은 통제의 암묵 1:1 폴백 표시번호 접미사.
DEFAULT_CHECK_SUFFIX = "C00"


def check_display_code(control_display_code: str, sequence: int) -> str:
    """통제 표시번호 + 순번 → 점검 표시번호. 예) ("2.5.1", 1) → "2.5.1-C01"."""
    return f"{control_display_code}-C{sequence:02d}"


def build_check_definition(
    *,
    framework_version_id: str,
    control_definition_id: str,
    display_code: str,
    title: str,
    check_uid: str = "",
    sequence: int = 0,
    question_text: str = "",
    interpretations: dict[str, str] | None = None,
    applicability_rule: dict[str, Any] | None = None,
    evidence_requirements: dict[str, Any] | None = None,
    automation_candidates: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    now: str = "",
    created_by: str = "",
) -> dict[str, Any]:
    """세부점검 정의 1건.

    ``check_uid`` 는 표시번호가 바뀌어도 이어지는 계보 식별자다(control_uid 와 같은 역할).
    비우면 표시번호에서 유도한다.

    ``evidence_requirements`` 는 **기준상 무엇을 봐야 하는가**이고, 조직이 실제로 무엇을
    어떤 주기로 증적화할지는 `EvidenceContract` 가 따로 정한다 — 둘은 역할이 다르므로
    합치지 않는다(docs/CONTROL_MODEL.md §4).

    ``automation_candidates`` 는 이름 그대로 **후보**다. 어떤 소스가 이 점검을 실제로
    입증하는지는 사람이 판단한다 — 여기 적혀 있다는 이유로 자동 충족 처리하지 않는다.
    """
    uid = _slug(check_uid or display_code)
    cid = f"{control_definition_id}:{_slug(display_code)}"
    interp = {k: "" for k in INTERPRETATION_TYPES}
    for k, v in (interpretations or {}).items():
        if k in interp:
            interp[k] = str(v)
    rec: dict[str, Any] = {
        "id": cid,
        "check_id": cid,
        "framework_version_id": framework_version_id,
        "control_definition_id": control_definition_id,
        "check_uid": uid,
        "display_code": str(display_code),
        "sequence": int(sequence),
        "title": title,
        "question_text": question_text,
        "interpretations": interp,
        "applicability_rule": dict(applicability_rule or {"scope": "always"}),
        "evidence_requirements": dict(evidence_requirements or {}),
        "automation_candidates": list(automation_candidates or []),
        "created_at": now,
        "created_by": created_by,
    }
    if metadata:
        rec["metadata"] = dict(metadata)
    rec["content_hash"] = content_hash(rec)
    return rec


def validate_check_definition(record: dict[str, Any]) -> list[str]:
    """구조 검증. 오류 메시지 목록을 돌려준다(빈 목록 = 통과).

    예외를 던지지 않는 이유: 콘텐츠 일괄 적재에서 **한 파일이 깨져도 나머지를 계속 세고**,
    무엇이 몇 건 잘못됐는지 한 번에 보여 주기 위해서다.
    """
    errors: list[str] = []
    where = str(record.get("display_code") or record.get("check_id") or "<unknown>")

    for field in ("framework_version_id", "control_definition_id", "display_code", "title"):
        if not str(record.get(field) or "").strip():
            errors.append(f"{where}: 필수 필드 '{field}' 가 비었습니다.")

    seq = record.get("sequence")
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 0:
        errors.append(f"{where}: sequence 는 0 이상 정수여야 합니다(현재 {seq!r}).")

    interp = record.get("interpretations")
    if not isinstance(interp, dict):
        errors.append(f"{where}: interpretations 는 객체여야 합니다.")
    else:
        unknown = set(interp) - set(INTERPRETATION_TYPES)
        if unknown:
            errors.append(f"{where}: 알 수 없는 해석 층 {sorted(unknown)}.")

    rule = record.get("applicability_rule")
    if not isinstance(rule, dict):
        errors.append(f"{where}: applicability_rule 은 객체여야 합니다.")
    else:
        scope = str(rule.get("scope") or "always")
        if scope not in CHECK_APPLICABILITY_SCOPES:
            errors.append(f"{where}: 알 수 없는 적용 범위 '{scope}' "
                          f"(허용: {', '.join(CHECK_APPLICABILITY_SCOPES)}).")

    if not isinstance(record.get("evidence_requirements"), dict):
        errors.append(f"{where}: evidence_requirements 는 객체여야 합니다.")

    cands = record.get("automation_candidates")
    if not isinstance(cands, list) or any(not isinstance(c, str) for c in cands):
        errors.append(f"{where}: automation_candidates 는 문자열 목록이어야 합니다.")

    return errors


def default_check_for_control(
    control_definition: dict[str, Any], *, now: str = "", created_by: str = "",
) -> dict[str, Any]:
    """세부점검이 저작되지 않은 통제의 **암묵 1:1 폴백**.

    저작은 통제마다 순차적으로 이뤄지므로 대부분의 통제는 한동안 check 가 0개다. 그때
    화면이 비면 안 되므로 통제 자체를 단일 점검으로 취급한다(docs/CHECK_MODEL.md §5).

    metadata 에 ``is_default: True`` 를 남긴다 — UI 와 통계가 이걸 보고
    "세부점검 미정의"로 **명시**한다. 저작되지 않은 것을 저작된 것처럼 세지 않기 위해서다.
    """
    display = str(control_definition.get("display_code") or "")
    return build_check_definition(
        framework_version_id=str(control_definition.get("framework_version_id") or ""),
        control_definition_id=str(control_definition.get("control_id")
                                  or control_definition.get("id") or ""),
        display_code=f"{display}-{DEFAULT_CHECK_SUFFIX}",
        title=str(control_definition.get("title") or display),
        sequence=0,
        question_text="",
        interpretations={"mori_summary":
                         (control_definition.get("interpretations") or {}).get("mori_summary", "")},
        metadata={"is_default": True},
        now=now,
        created_by=created_by,
    )


def plan_check_import(
    documents: list[dict[str, Any]],
    control_definitions: list[dict[str, Any]],
    *,
    now: str = "",
    created_by: str = "",
) -> dict[str, Any]:
    """세부점검 콘텐츠 문서 → CheckDefinition 목록 + 오류·미매칭 보고.

    ``documents`` 는 ``standards/<fw>/<ver>/checks/<control>.yaml`` 한 파일이 만든 dict 다.

        {"control": "2.5.1", "checks": [{"check_uid": "...", "title": ..., ...}, ...]}

    통제를 못 찾으면 **버리지 않고 `unmatched` 로 보고**한다. 조용히 사라지면 저작한
    콘텐츠가 왜 안 보이는지 알 수 없기 때문이다.

    중복 식별자도 마찬가지로 조용히 넘기지 않는다. DB 에는 제약이 걸려 있지만
    (`UNIQUE(framework_version_id, check_uid)` · `UNIQUE(control_definition_id, display_code)`),
    거기까지 가면 psycopg 예외가 나거나 **PK 인 check_id 가 겹쳐 upsert 로 앞 레코드를
    덮어쓴다**. 저작 중 점검 블록을 복사하고 번호를 안 고치면 바로 생기는 상황이라,
    적재 전에 잡아 **첫 건만 남기고 중복은 오류로 보고**한다.
    """
    by_display = {str(c.get("display_code")): c for c in control_definitions}
    checks: list[dict[str, Any]] = []
    errors: list[str] = []
    unmatched: list[str] = []
    # 중복 감시 — display_code 는 통제 안에서, check_uid 는 버전 안에서 유일해야 한다.
    seen_display: set[tuple[str, str]] = set()
    seen_uid: set[tuple[str, str]] = set()

    for doc in documents:
        control_code = str(doc.get("control") or "").strip()
        control = by_display.get(control_code)
        if control is None:
            unmatched.append(control_code or "<control 미지정>")
            continue
        items = doc.get("checks")
        if not isinstance(items, list) or not items:
            errors.append(f"{control_code}: checks 목록이 비었습니다.")
            continue
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                errors.append(f"{control_code}: {idx}번째 점검이 객체가 아닙니다.")
                continue
            sequence = item.get("sequence")
            sequence = idx if not isinstance(sequence, int) or isinstance(sequence, bool) else sequence
            display = str(item.get("display_code") or "").strip() \
                or check_display_code(control_code, sequence)
            rec = build_check_definition(
                framework_version_id=str(control.get("framework_version_id") or ""),
                control_definition_id=str(control.get("control_id") or control.get("id") or ""),
                display_code=display,
                title=str(item.get("title_ko") or item.get("title") or display),
                check_uid=str(item.get("check_uid") or ""),
                sequence=sequence,
                question_text=str(item.get("question_ko") or item.get("question_text") or ""),
                interpretations={
                    "mori_summary": str(item.get("intent_ko") or item.get("intent") or ""),
                    "operation_guide": str(item.get("auditor_focus_ko")
                                           or item.get("auditor_focus") or ""),
                },
                applicability_rule=item.get("applicability_rule")
                if isinstance(item.get("applicability_rule"), dict) else None,
                evidence_requirements=item.get("evidence_requirements")
                if isinstance(item.get("evidence_requirements"), dict) else None,
                automation_candidates=[str(s) for s in (item.get("automated_sources") or [])],
                metadata={k: item[k] for k in ("title_en", "question_en", "severity")
                          if item.get(k) not in (None, "")} or None,
                now=now,
                created_by=created_by,
            )
            errors.extend(validate_check_definition(rec))

            display_key = (rec["control_definition_id"], rec["display_code"])
            uid_key = (rec["framework_version_id"], rec["check_uid"])
            if display_key in seen_display:
                errors.append(
                    f"{control_code}: 표시번호 '{rec['display_code']}' 가 중복입니다 "
                    f"(같은 sequence 를 두 번 썼거나 display_code 를 복사했는지 확인하세요). "
                    f"이 점검은 적재하지 않습니다.")
                continue
            if uid_key in seen_uid:
                errors.append(
                    f"{control_code}: check_uid '{rec['check_uid']}' 가 이 버전에서 중복입니다. "
                    f"이 점검은 적재하지 않습니다.")
                continue
            seen_display.add(display_key)
            seen_uid.add(uid_key)
            checks.append(rec)

    return {"check_definitions": checks, "errors": errors, "unmatched": unmatched}


# ── 콘텐츠 로더 ────────────────────────────────────────────────────────────────
# 런타임 이미지에 PyYAML 이 없어도 동작해야 하므로, 저작은 standards/ 의 YAML 로 하고
# 런타임은 `scripts/build_checks_catalog.py` 가 구운 JSON 아티팩트를 stdlib 로 읽는다
# (`services/control_catalog.py` 와 같은 이유·같은 패턴).
_CHECKS_DATA_PATH = (pathlib.Path(__file__).resolve().parent.parent
                     / "data" / "checks_catalog.json")
_checks_cache: dict[str, Any] | None = None


def load_check_catalog() -> dict[str, Any]:
    """세부점검 콘텐츠 아티팩트를 읽는다(캐시). 없으면 빈 카탈로그.

    파일이 없다고 예외를 던지지 않는다 — 세부점검은 통제마다 순차 저작되므로
    "아직 하나도 없음"이 정상 상태다. 그 경우 호출자는 default check 로 폴백한다.
    """
    global _checks_cache
    if _checks_cache is None:
        try:
            _checks_cache = json.loads(_CHECKS_DATA_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _checks_cache = {"meta": {"manifests": [], "controls_with_checks": 0,
                                      "checks": 0, "playbook_controls": 0},
                             "documents": [], "playbooks": []}
    return _checks_cache


def load_check_documents(framework: str | None = None) -> list[dict[str, Any]]:
    """`plan_check_import()` 에 넣을 콘텐츠 문서 목록."""
    docs = load_check_catalog().get("documents") or []
    if framework:
        docs = [d for d in docs if d.get("framework") == framework]
    return list(docs)


def load_playbook(control_display_code: str) -> dict[str, Any] | None:
    """통제 하나의 Evidence Playbook. 없으면 None(= 아직 저작되지 않음)."""
    wanted = str(control_display_code)
    for doc in load_check_catalog().get("playbooks") or []:
        if str(doc.get("control")) == wanted:
            return doc
    return None


def playbook_for_check(check_uid: str) -> dict[str, Any] | None:
    """세부점검 하나의 심사원 관점 안내(auditor_focus·good_evidence·caveats…).

    저장된 레코드의 ``check_uid`` 는 slug(소문자) 형태이고 콘텐츠 파일은 표시 형태
    (``2.5.1-C01``)를 쓴다. 조회에서 둘이 어긋나면 playbook 이 조용히 안 붙으므로
    **양쪽을 같은 규칙으로 정규화해서** 비교한다.
    """
    wanted = _slug(str(check_uid))
    for doc in load_check_catalog().get("playbooks") or []:
        for item in doc.get("checks") or []:
            if _slug(str(item.get("check_uid") or "")) == wanted:
                return item
    return None


def authoring_summary() -> dict[str, Any]:
    """저작 진척 — **저작된 것만 센다**.

    미저작 통제를 '보유'로 세지 않기 위해 별도 함수로 둔다. UI 는 이 값을 근거로
    "세부점검 미정의"를 명시한다(docs/CHECK_MODEL.md §5).
    """
    meta = load_check_catalog().get("meta") or {}
    return {
        "controls_with_checks": int(meta.get("controls_with_checks") or 0),
        "checks_authored": int(meta.get("checks") or 0),
        "playbook_controls": int(meta.get("playbook_controls") or 0),
        "manifests": list(meta.get("manifests") or []),
    }


# ── CheckAssessment — 인증주기별 세부점검 판정 ──────────────────────────────────
# gov_cycle_controls 와 같은 철학을 세부점검 층에 그대로 적용한다.
#   - evidence_status(사실)와 assessment_status(사람 판단)를 끝까지 분리
#   - 제자리 갱신 + append-only history → 특정 감사시점 재현(as-of)
#   - 판단에 이르면 그 근거를 불변 스냅샷으로 고정 → 이후 증적이 바뀌어도 과거 판단이 남는다

# 판단(사람의 결론)에 이른 상태. 단순 진행 상태와 구분해 근거를 고정한다.
CHECK_JUDGMENTS = ("design_deficient", "implemented", "operating", "ineffective",
                   "effective", "exception_approved", "remediation_required")

# 아직 해소되지 않은 판정 — rollup 이 '가장 약한 미해결 점검'을 고를 때의 대상.
UNRESOLVED_ASSESSMENTS = ("not_assessed", "design_deficient", "implemented",
                          "ineffective", "remediation_required")


def build_check_assessment(
    *,
    cycle_id: str,
    cycle_control_id: str,
    check_definition_id: str,
    assignee: str = "",
    reviewer: str = "",
    due_date: str = "",
    applicability: str = "pending_assessment",
    now: str = "",
    created_by: str = "",
) -> dict[str, Any]:
    """주기별 세부점검 판정 인스턴스.

    초기값을 첫 history 항목에 `changed` 로 박아 둔다 — as-of 재생이 생성 시점 상태를
    정확히 복원하려면 시작점이 이력에 있어야 한다(`build_cycle_control` 과 동일).
    """
    ca_id = f"{_slug(cycle_id)}:{_slug(check_definition_id)}"
    initial = {
        "applicability": applicability,
        "evidence_status": "missing",
        "assessment_status": "not_assessed",
        "assignee": assignee,
        "reviewer": reviewer,
    }
    return {
        "id": ca_id,
        "check_assessment_id": ca_id,
        "cycle_id": cycle_id,
        "cycle_control_id": cycle_control_id,
        "check_definition_id": check_definition_id,
        **initial,
        "due_date": due_date,
        "assessment_note": "",
        "reviewed_at": "",
        "reviewed_by": "",
        "revision": 0,
        "created_at": now,
        "created_by": created_by,
        "updated_at": now,
        "history": [{"ts": now, "actor": created_by, "action": "created",
                     "changed": dict(initial)}],
    }


def apply_check_assessment_update(
    ca: dict[str, Any],
    *,
    actor: str,
    now: str,
    evidence_status: str = "",
    assessment_status: str = "",
    applicability: str = "",
    assignee: str = "",
    reviewer: str = "",
    note: str = "",
    rationale: str = "",
    evidence_set_hash: str = "",
) -> dict[str, Any]:
    """판정 갱신(제자리 + append-only history).

    실제로 값이 바뀐 필드만 `changed` 로 남긴다 — 변화 없는 갱신은 이력을 더럽히고
    as-of 재생을 느리게만 한다.

    `assessment_status` 가 **판단**에 이르면 그 판단이 근거한 증적 집합 해시·평가자·
    시각·근거를 불변 스냅샷으로 append 한다. 이후 증적이 추가·폐기돼도 "그때 무엇을 보고
    그렇게 판단했는가"가 남아야 감사시점 재현이 성립한다.
    """
    changed: dict[str, Any] = {}
    for field, val in (("evidence_status", evidence_status),
                       ("assessment_status", assessment_status),
                       ("applicability", applicability),
                       ("assignee", assignee),
                       ("reviewer", reviewer)):
        if val and ca.get(field) != val:
            changed[field] = val
            ca[field] = val
    if note and ca.get("assessment_note") != note:
        changed["assessment_note"] = note
        ca["assessment_note"] = note

    if not changed:
        return ca

    if assessment_status in CHECK_JUDGMENTS and "assessment_status" in changed:
        prior = ca.get("assessments") or []
        ca.setdefault("assessments", []).append({
            "assessment_version": len(prior) + 1,
            "status": assessment_status,
            "evidence_set_hash": evidence_set_hash,
            "assessed_by": actor,
            "assessed_at": now,
            "rationale": rationale,
        })
        ca["reviewed_at"] = now
        ca["reviewed_by"] = actor

    ca["revision"] = int(ca.get("revision") or 0) + 1
    ca["updated_at"] = now
    ca.setdefault("history", []).append(
        {"ts": now, "actor": actor, "action": "updated", "changed": changed})
    return ca


def check_assessment_as_of(ca: dict[str, Any], as_of_ts: str) -> dict[str, Any]:
    """history 를 재생해 특정 시점의 판정 상태를 재현한다(감사시점 조회).

    `cycle_control_as_of` 와 같은 규칙 — 이력 순서대로 재생하되 as_of 이후는 보지 않는다.
    """
    state = {"evidence_status": "missing", "assessment_status": "not_assessed",
             "applicability": "pending_assessment", "assignee": "", "reviewer": ""}
    for h in ca.get("history") or []:
        if str(h.get("ts") or "") > as_of_ts:
            break
        for k, v in (h.get("changed") or {}).items():
            state[k] = v
    state["as_of"] = as_of_ts
    return state
