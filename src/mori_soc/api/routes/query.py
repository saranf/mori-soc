"""Query routes (Task J-4b9).

Registers the dashboard-summary / query / interpret endpoints on ``ctx.app``.
Handler bodies are verbatim from the original ``create_app`` closures; only the
unpacking preamble (binding shared stores + the ``get_query_service`` helper from
:class:`RouteContext`) is new.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse

from mori_soc.api.http_helpers import require_format
from mori_soc.api.payloads import (
    _query_csv_filename,
    build_dashboard_payload,
    build_query_request,
    interpret_query_text,
)
from mori_soc.api.routes.context import RouteContext
from mori_soc.services.query_service import query_response_to_csv

# 경보 원문(메시지·호스트별 경보)을 돌려주는 의도 — GET /alerts 와 같은 분류 탭 권한.
_ALERT_INTENTS = frozenset({"alert_summary", "host_timeline", "host_wazuh_alerts", "login_failure_spike"})


def register_query(ctx: RouteContext) -> None:
    app = ctx.app
    get_query_service = ctx.get_query_service
    asset_owners = ctx.asset_owners
    vuln_actions = ctx.vuln_actions

    @app.get("/dashboard/summary")
    def dashboard_summary(request: Request) -> dict[str, Any]:
        try:
            service = get_query_service()
            snap = ctx.metric_snapshot(service)
            return build_dashboard_payload(service, asset_owners=asset_owners, vuln_actions=vuln_actions,
                                           host_risk=ctx.host_risk(request, metrics=snap), metrics=snap)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"dashboard summary unavailable: {exc}") from exc

    @app.post("/query")
    def query(payload: dict[str, Any], http_request: Request, format: str = "json") -> Any:
        format = require_format(format, "json", "csv")   # 질의를 실행하기 전에 거른다
        try:
            request = build_query_request(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if request.intent in _ALERT_INTENTS:
            ctx.require_tab(http_request, "triage", detail="경보 질의는 분류 탭 권한이 있는 사용자만 할 수 있습니다.")
        try:
            response = get_query_service().execute(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"query execution failed: {exc}") from exc
        if format == "csv":
            csv_payload = query_response_to_csv(response)
            filename = _query_csv_filename(request.intent)
            return StreamingResponse(
                iter([csv_payload]),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        return response.to_dict()

    @app.post("/interpret")
    def interpret(payload: dict[str, Any]) -> dict[str, Any]:
        text = payload.get("text")
        if not isinstance(text, str) or not text.strip():
            raise HTTPException(status_code=400, detail="payload must include non-empty string text")
        try:
            store = get_query_service().store
        except Exception:   # 저장소를 못 읽어도 해석은 한다(예시 · 호스트 확인만 빠진다)
            store = None
        try:
            return interpret_query_text(text, store)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


__all__ = ["register_query"]
