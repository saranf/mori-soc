"""증적 승인 라이프사이클·버전·불변성(#4) — MORI 가 만든 기술 증적을 감사 가능한 기록으로 고정.

새 스캔이 나와도 과거 **승인본을 덮어쓰지 않는다**. 승인은 그 시점의 스냅샷(증적 집합 해시·
증적 레코드 canonical JSON·검토자·승인자)으로 고정되고, 새 내용이 승인되면 이전 승인본은 superseded 된다.

상태: draft → reviewed → approved → superseded / (어디서든) revoked → draft(재검토).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from mori_soc.services.evidence import content_hash as _record_hash
from mori_soc.services.evidence import is_reference_record
from mori_soc.services.hashing import short_id

STATUSES = ("draft", "reviewed", "approved", "superseded", "revoked")

# 허용 전이(요청 상태로 갈 수 있는 현재 상태들).
_VALID: dict[str, set[str]] = {
    "reviewed": {"draft"},
    "approved": {"reviewed"},
    "draft": {"reviewed", "revoked"},   # 반려(재검토 요청) · 철회본 재검토(막다른 상태 방지)
    "superseded": {"approved"},         # 새 승인본이 이전 것을 대체(보통 시스템이 처리)
    "revoked": {"draft", "reviewed", "approved", "superseded"},
}

# 각 전이에 필요한 역할(최소). approve 는 admin, review 는 admin·security.
ROLE_FOR: dict[str, tuple[str, ...]] = {
    "reviewed": ("admin", "security"),
    "approved": ("admin",),
    "draft": ("admin", "security"),
    "revoked": ("admin",),
    "superseded": ("admin",),
}


def can_transition(current: str, target: str) -> bool:
    """current → target 전이가 상태기계상 허용되는가."""
    return target in _VALID and str(current or "draft") in _VALID[target]


def evidence_set(records: Any, control_ids: Any) -> list[dict[str, Any]]:
    """통제(들)의 증적 '집합' — 참고 기록(classification=reference)은 증적이 아니므로 뺀다.

    승인 해시·승인 스냅샷·삭제 잠금·주기 통제 판단 근거가 모두 이 한 집합을 본다.
    """
    ids = {control_ids} if isinstance(control_ids, str) else set(control_ids)
    return [r for r in records if str(r.get("control_id")) in ids and not is_reference_record(r)]


def evidence_set_hash(recs: list[dict[str, Any]]) -> str:
    """증적 집합(``evidence_set`` 결과)의 aggregate 해시. 증적이 하나라도 바뀌면 달라진다(없으면 "")."""
    if not recs:
        return ""
    parts = sorted(str(r.get("content_hash") or r.get("id") or "") for r in recs)
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()


def canonical_evidence_json(recs: list[dict[str, Any]]) -> str:
    """승인 당시 증적 레코드 원문(canonical JSON) — 승인본 재검증용으로 승인 행에 함께 저장한다."""
    rows = sorted(recs, key=lambda r: str(r.get("id") or ""))
    return json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def verify_approval_snapshot(approval: dict[str, Any]) -> bool | None:
    """승인 행의 evidence_snapshot 으로 content_hash 를 재계산해 일치하는가. 스냅샷 없으면 None."""
    snap = approval.get("evidence_snapshot")
    if not snap:
        return None
    try:
        recs = json.loads(snap)
        # 레코드별 content_hash 도 원문에서 다시 계산(저장된 해시만 믿으면 본문 변조를 못 잡는다).
        if any(r.get("content_hash") and r["content_hash"] != _record_hash(r) for r in recs):
            return False
        return evidence_set_hash(recs) == str(approval.get("content_hash") or "")
    except (TypeError, ValueError, AttributeError):
        return False


def current_approval_status(approvals: list[dict[str, Any]],
                            current_hash: str = "") -> tuple[str, dict[str, Any] | None]:
    """현재 상태·현재 레코드(approvals 는 created_at DESC). 증적 내용이 최신 승인본과 다르면 draft."""
    if not approvals:
        return "draft", None
    latest = approvals[0]
    # 증적 내용이 바뀌었으면 승인본은 그대로 두고 새 버전 검토 사이클을 시작한다. 증적이 전부
    # 빠진 경우(current_hash == "" — 삭제·참고 기록 재분류)도 승인 상태를 유지하지 않는다.
    if str(latest.get("content_hash") or "") != current_hash:
        return "draft", latest
    st = str(latest.get("status") or "draft")
    if st == "superseded":
        return "draft", latest
    return st, latest


def pdf_sha256(pdf_bytes: bytes) -> str:
    """승인 대상 PDF 의 SHA-256(무결성 고정용)."""
    return hashlib.sha256(pdf_bytes or b"").hexdigest()


def build_approval(*, control_id: str, evidence_id: str, content_hash: str, version: str,
                   status: str, actor: str, reason: str = "", pdf_hash: str = "",
                   prev_approval_id: str = "", generated_at: str = "", evidence_snapshot: str = "",
                   now: str) -> dict[str, Any]:
    """승인 스냅샷 레코드를 만든다(불변 기록). approval_id 는 (evidence_id·content_hash·status·now) 결정적."""
    approval_id = short_id(evidence_id, content_hash, status, now, prefix="appr")
    record: dict[str, Any] = {
        "approval_id": approval_id,
        "control_id": control_id,
        "evidence_id": evidence_id,
        "content_hash": content_hash,
        "version": version or (content_hash[:12] if content_hash else ""),
        "status": status,
        "reviewer": actor if status == "reviewed" else "",
        "approver": actor if status == "approved" else "",
        "reviewed_at": now if status == "reviewed" else "",
        "approved_at": now if status == "approved" else "",
        "pdf_sha256": pdf_hash,
        "evidence_snapshot": evidence_snapshot or None,
        "prev_approval_id": prev_approval_id,
        "supersede_reason": reason if status in ("superseded", "revoked", "draft") else "",
        "actor": actor,
        "created_at": now,
    }
    return record
