"""파일 내려받기 감사 기록 — 첨부 응답(Content-Disposition: attachment)을 한 곳에서 원장에 남긴다.

예전에는 증적 번들 zip 하나만 원장에 남았고, 리포트 · 통제별 증적 PDF/CSV · SoA · 개인정보 패키지 · 계정/자산/인시던트 CSV
는 받아 가도 기록이 없었다(계정·증적 데이터의 반출을 추적할 수 없음). 내려받기 경로마다 호출을 넣는 대신,
응답 머리말을 보는 미들웨어 하나로 모든 경로(앞으로 추가될 것 포함)를 덮는다.

기록: ``EXPORT`` — 행위자 = 로그인한 계정, 상세 = ``GET /경로?쿼리 → 파일명`` (미리보기 창이 받아 간 것은 끝에 ``[preview]``).
기록하지 않는 것:
  - 2xx 가 아닌 응답, 첨부가 아닌 응답
  - 스스로 더 자세한 기록을 남기는 경로(``SELF_AUDITED`` — 증적 번들 zip)
  - 인증이 켜져 있는데 세션이 없는 요청(공개 경로) — 밖에서 원장을 채우는 길이 되지 않게
"""
from __future__ import annotations

import re
from typing import Any, Callable
from urllib.parse import unquote

# 핸들러가 직접 원장에 남기는 내려받기(건수·범위·해시까지 적는다) — 미들웨어가 한 번 더 적지 않는다.
SELF_AUDITED = frozenset({"/controls/evidence-bundle.zip"})
PREVIEW_HEADER = "x-mori-preview"

_FILENAME_STAR = re.compile(r"filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)")
_FILENAME = re.compile(r'filename\s*=\s*"?([^";]+)"?')


def attachment_filename(disposition: str) -> str | None:
    """Content-Disposition 값 → 첨부 파일명. 첨부가 아니면 None."""
    value = (disposition or "").strip()
    if not value.lower().startswith("attachment"):
        return None
    star = _FILENAME_STAR.search(value)
    if star:
        return unquote(star.group(1)).strip()
    plain = _FILENAME.search(value)
    return plain.group(1).strip() if plain else ""


def export_detail(method: str, path: str, query: str, filename: str, preview: bool) -> str:
    target = f"{path}?{query}" if query else path
    return f"{method} {target} → {filename or '(이름 없음)'}" + (" [preview]" if preview else "")


def build_export_audit_middleware(
    log_action: Callable[[str, str, str], None],
    session_username: Callable[[Any], str],
    auth_enabled: bool,
):
    """첨부 응답을 ``EXPORT`` 로 원장에 남기는 미들웨어. 기록 실패는 내려받기를 막지 않는다(경고 로그)."""
    import logging

    from starlette.concurrency import run_in_threadpool
    from starlette.middleware.base import BaseHTTPMiddleware

    logger = logging.getLogger("mori_soc.api")

    class _ExportAuditMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            response = await call_next(request)
            if not 200 <= response.status_code < 300:
                return response
            filename = attachment_filename(response.headers.get("content-disposition", ""))
            path = request.url.path
            if filename is None or path in SELF_AUDITED:
                return response
            user = session_username(request)
            if not user:
                if auth_enabled:
                    return response
                user = "anonymous"
            detail = export_detail(request.method, path, request.url.query, filename,
                                   request.headers.get(PREVIEW_HEADER, "") == "1")
            # 증적 번들(zip)은 해시 · 서명 여부도 적는다 — 나중에 들고 온 zip 이 그때 그 번들인지 원장으로 맞춰 본다
            bundle_hash = response.headers.get("x-mori-bundle-hash", "")
            if bundle_hash:
                signed = response.headers.get("x-mori-bundle-signed", "") == "true"
                key = response.headers.get("x-mori-bundle-key-id", "")
                detail += f" sha256={bundle_hash} " + (f"signed=yes key={key}" if signed else "signed=no")
            try:
                # 원장 기록은 DB 를 쓰는 동기 함수 — 이벤트 루프를 막지 않게 스레드풀에서.
                await run_in_threadpool(log_action, user, "EXPORT", detail)
            except Exception:  # noqa: BLE001 - 기록 실패가 응답을 깨지 않게
                logger.warning("[audit] export record failed for %s", path, exc_info=True)
            return response

    return _ExportAuditMiddleware


__all__ = ["PREVIEW_HEADER", "SELF_AUDITED", "attachment_filename", "build_export_audit_middleware", "export_detail"]
