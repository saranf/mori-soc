"""모든 응답에 붙는 보안 헤더 (순수 ASGI — 스트리밍 응답도 본문을 건드리지 않는다).

CSP 는 단계적으로 간다. 1단계(지금)는 화면을 깨지 않는 지시어로 클릭재킹(frame-ancestors) ·
플러그인(object-src) · <base> 바꿔치기 · 외부로 폼 전송 · 외부 리소스 로드를 막는다.
shortcut: script-src 에 'unsafe-inline' 이 남아 있다(인라인 <script> · onclick) — 인라인을 static/js 로 옮기면
'unsafe-inline' 을 빼서 2단계(XSS 최후 방어선)로 올린다.
"""
from __future__ import annotations

import os
from typing import Any

# /docs(Swagger UI)는 cdn.jsdelivr.net 의 swagger-ui-dist 와 fastapi 파비콘을,
# /redoc 은 blob: 워커(없으면 화면이 "Something went wrong")와 Google Fonts 를 쓴다.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net",
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com",
    "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.redoc.ly",
    "font-src 'self' data: https://fonts.gstatic.com",
    "worker-src 'self' blob:",
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
])

_STATIC = [
    (b"content-security-policy", CSP.encode()),
    (b"x-frame-options", b"DENY"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
]
_HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")


def _is_https(scope: dict[str, Any]) -> bool:
    if scope.get("scheme") == "https" or os.getenv("MORI_PUBLIC_URL", "").strip().lower().startswith("https://"):
        return True
    # 리버스 프록시(Caddy) 뒤 — 헤더를 위조해도 자기 브라우저에 HSTS 가 붙을 뿐이다
    return dict(scope.get("headers") or []).get(b"x-forwarded-proto", b"").lower() == b"https"


class SecurityHeadersMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        extra = _STATIC + ([_HSTS] if _is_https(scope) else [])

        async def _send(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                have = {k.lower() for k, _ in headers}
                headers += [(k, v) for k, v in extra if k not in have]   # 라우트가 이미 정한 값은 존중
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, _send)


__all__ = ["CSP", "SecurityHeadersMiddleware"]
