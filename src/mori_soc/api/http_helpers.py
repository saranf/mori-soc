"""라우트 공용 HTTP 응답 헬퍼 (공통화 C6).

PDF 다운로드 응답(media_type + Content-Disposition + UTC 타임스탬프 파일명)이 여러 라우트에
복붙돼 있던 것을 한 곳으로 모은다. CSV 는 services/csv_export(csv_streaming_response·
csv_text_response), ZIP 은 services/evidence_bundle 에 대응 헬퍼가 있다.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from mori_soc.util import file_stamp

if TYPE_CHECKING:
    from fastapi.responses import Response


def require_format(value: str, *allowed: str) -> str:
    """``?format=`` 검증 — 허용 목록 밖이면 400.

    전에는 모르는 형식(xlsx 등)이 조용히 JSON 으로 내려갔다(200). 다른 열거형 쿼리(severity · source)와 같은
    400 + "… must be one of: …" 로 맞춘다.
    """
    fmt = (value or "").strip().lower()
    if fmt not in allowed:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=f"format must be one of: {', '.join(allowed)}")
    return fmt


def pdf_response(pdf_bytes: bytes, filename_prefix: str, *, timestamp: str | None = None) -> "Response":
    """PDF 바이트 → 다운로드 응답(`<prefix>-<표시 시간대 시각>.pdf`, application/pdf)."""
    from fastapi.responses import Response
    ts = timestamp or file_stamp()
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename_prefix}-{ts}.pdf"'})


def bundle_signing() -> tuple[str, str]:
    """증적 번들 서명 재료(secret, key_id). **운영 모드에서 서명 키가 없으면 503** — 미서명 번들을 내주지 않는다.

    서명이 없는 번들은 받은 뒤 고쳐도 알 수 없다(해시 매니페스트가 zip 안에 같이 있어 함께 고쳐 쓸 수 있다).
    데모 모드는 미서명으로 내주되 매니페스트에 ``signed: false`` 를 적는다.
    """
    from fastapi import HTTPException

    from mori_soc._env import production_mode
    from mori_soc.services.evidence_bundle import signing_config_from_env
    secret, key_id = signing_config_from_env()
    if not secret and production_mode():
        raise HTTPException(status_code=503, detail=(
            "증적 서명 키가 설정되지 않아 번들을 내보낼 수 없습니다. .env 에 MORI_EVIDENCE_SIGNING_PRIVATE_KEY(Ed25519, 권장) "
            "또는 MORI_EVIDENCE_SIGNING_KEY 를 넣고 다시 시작하세요 — docs/EVIDENCE_SIGNING.md"))
    return secret, key_id


def audit_chain_meta(request: Any) -> dict[str, Any]:
    """번들 매니페스트에 싣는 감사 원장의 현재 끝(head) — ``{"audit_chain_head": {"seq", "hash"}}``.

    서명된 번들 안에 그 시점의 원장 끝이 들어 있으면, 그 뒤에 원장의 최신 행을 잘라 내도 번들과 맞춰 보아 드러난다
    (체인만으로는 꼬리 삭제를 알 수 없다 — server.verify_audit_chain 의 주석). 원장이 비었으면 빈 dict.
    """
    head_fn = getattr(getattr(getattr(request, "app", None), "state", None), "audit_head", None)
    head = head_fn() if callable(head_fn) else None
    return {"audit_chain_head": {"seq": head["seq"], "hash": head["hash"]}} if head else {}
