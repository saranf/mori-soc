"""세부점검 ↔ 증적 연결 (v0.6 PR5).

v0.6 의 목표 문장 중 "**실제 기술증적과 연결**"을 담당한다.

왜 통합 evidence_records 를 만들지 않는가 — 증적은 이미 여러 저장소에 나뉘어 산다
(control_evidence · ui_evidence_events · ui_evidence_approvals · 라이브 관측). 통합 테이블을
지금 추가하면 정본이 셋이 된다. 연결만으로 목표가 충족되므로 링크만 둔다(통합은 v0.7).

**파일이 반드시 있어야 하는 제품이 아니다.** NAS 경로, Zabbix 이벤트 id, 커밋 해시도 증적이다.
MORI 는 "문서를 올려주세요"가 아니라 "이 주장을 무엇으로 증명했는가"를 묻는다.

핵심 규칙 하나: **연결은 사실을 만들지 않는다.** 증적을 붙였다고 판정이 바뀌지 않는다.
증적 상태(evidence_status)만 움직이고, 통제가 작동하는지는 사람이 따로 판단한다.
"""
from __future__ import annotations

from typing import Any

from mori_soc.services.hashing import short_id

__all__ = [
    "EVIDENCE_KINDS",
    "EVIDENCE_ROLES",
    "build_evidence_link",
    "derive_evidence_status",
    "link_summary",
    "checks_supported_by_source",
]

# 증적이 사는 곳. 파일 기반이 아닌 것도 1급 증적이다.
EVIDENCE_KINDS = (
    "control_evidence",    # 수기 증적 레코드(control_evidence 테이블)
    "evidence_event",      # 수집 이벤트(ui_evidence_events)
    "evidence_approval",   # 승인 스냅샷(ui_evidence_approvals)
    "live_observation",    # 지금 관측된 사실(Zabbix 이벤트·Fleet 인벤토리 등)
    "scan_result",         # 스캔 결과(Trivy·코드리뷰)
    "file_reference",      # 파일 위치만 가리킴(NAS 경로 등) — 사본을 보관하지 않는다
    "manual_statement",    # 담당자 진술
)

# 같은 증적도 점검에 따라 역할이 다르다 — "재사용 가능 != 충분함".
EVIDENCE_ROLES = ("primary", "supporting", "contextual")


def build_evidence_link(
    *,
    check_assessment_id: str,
    evidence_kind: str,
    evidence_ref: str,
    role: str = "supporting",
    observed_at: str = "",
    content_hash: str = "",
    note: str = "",
    metadata: dict[str, Any] | None = None,
    created_by: str = "",
    now: str = "",
) -> dict[str, Any]:
    """점검 판정 ↔ 증적 링크 1건.

    ``observed_at`` 은 **증적이 관측된 시점**이지 링크를 만든 시점이 아니다. 어제 만든
    링크가 3년 전 관측을 가리킬 수 있고, 신선도는 관측 시점으로 판단해야 한다.
    """
    if evidence_kind not in EVIDENCE_KINDS:
        raise ValueError(f"알 수 없는 증적 종류: {evidence_kind}")
    if role not in EVIDENCE_ROLES:
        raise ValueError(f"알 수 없는 증적 역할: {role}")
    link_id = short_id(check_assessment_id, evidence_kind, evidence_ref, prefix="cel")
    return {
        "id": link_id,
        "link_id": link_id,
        "check_assessment_id": check_assessment_id,
        "evidence_kind": evidence_kind,
        "evidence_ref": evidence_ref,
        "role": role,
        "observed_at": observed_at,
        "content_hash": content_hash,
        "note": note,
        "metadata": dict(metadata or {}),
        "created_by": created_by,
        "created_at": now,
    }


def derive_evidence_status(
    links: list[dict[str, Any]],
    *,
    now: str,
    max_age_days: int = 0,
    required_count: int = 1,
) -> str:
    """연결된 증적으로부터 **증적 상태만** 도출한다.

    판정(assessment_status)은 건드리지 않는다 — 증적이 갖춰진 것과 통제가 작동하는 것은
    다른 사실이고, 후자는 사람이 판단한다(docs/CHECK_MODEL.md §3).

    반환 어휘는 `check_rollup.EVIDENCE_ORDER` 와 같다.
      missing   연결된 증적 없음
      partial   있으나 primary 가 없거나 요구 수에 못 미침
      stale     primary 가 있으나 관측 시점이 허용 기간을 넘음
      available 최신 primary 증적 있음
    `approved`·`reviewed` 는 사람의 검토·승인 결과이므로 여기서 만들지 않는다.
    """
    if not links:
        return "missing"

    primary = [x for x in links if x.get("role") == "primary"]
    if not primary or len(primary) < required_count:
        return "partial"

    if max_age_days and max_age_days > 0:
        from mori_soc.services.text_utils import parse_iso
        now_dt = parse_iso(now)
        ages: list[int] = []
        for link in primary:
            observed = parse_iso(str(link.get("observed_at") or ""))
            if observed is None or now_dt is None:
                # 관측 시점을 모르는 증적을 '최신'으로 봐주지 않는다.
                return "partial"
            if observed.tzinfo is None and now_dt.tzinfo is not None:
                observed = observed.replace(tzinfo=now_dt.tzinfo)
            ages.append((now_dt - observed).days)
        if ages and max(ages) > max_age_days:
            return "stale"

    return "available"


def link_summary(links: list[dict[str, Any]]) -> dict[str, Any]:
    """화면·리포트용 요약. 종류별·역할별로 몇 건인지."""
    by_role: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    for link in links:
        role = str(link.get("role") or "supporting")
        kind = str(link.get("evidence_kind") or "")
        by_role[role] = by_role.get(role, 0) + 1
        by_kind[kind] = by_kind.get(kind, 0) + 1
    return {
        "total": len(links),
        "by_role": by_role,
        "by_kind": by_kind,
        # 자동 수집으로 붙은 증적과 사람이 올린 증적을 구분해 보여준다.
        "automated": sum(1 for x in links
                         if x.get("evidence_kind") in ("live_observation", "scan_result",
                                                       "evidence_event")),
        "manual": sum(1 for x in links
                      if x.get("evidence_kind") in ("control_evidence", "manual_statement",
                                                    "file_reference")),
    }


def checks_supported_by_source(
    source: str, check_definitions: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """어떤 기술 소스가 **어느 세부점검을** 뒷받침할 수 있는지.

    v0.6 의 큰 구조 변화가 여기 있다. 이전에는 자동증적이 통제에 통째로 붙어
    "Zabbix 가 있으니 자산식별 통제 충족" 같은 비약이 생겼다. 점검 단위로 붙으면
    무엇이 덮이고 무엇이 안 덮이는지 드러난다(docs/CHECK_MODEL.md §6).

    답은 콘텐츠의 `automation_candidates` 에서 나온다 — 코드에 소스별 분기를 심지 않는다.
    **후보이지 확정이 아니다.** 여기 나온다고 자동으로 충족 처리하지 않는다.
    """
    wanted = str(source).strip().lower()
    out: list[dict[str, str]] = []
    for d in check_definitions:
        candidates = [str(c).strip().lower() for c in (d.get("automation_candidates") or [])]
        if wanted in candidates:
            out.append({
                "check_id": str(d.get("check_id") or d.get("id") or ""),
                "display_code": str(d.get("display_code") or ""),
                "control_definition_id": str(d.get("control_definition_id") or ""),
                "title": str(d.get("title") or ""),
            })
    return out
