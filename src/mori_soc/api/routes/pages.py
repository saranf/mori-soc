"""Page / health / catalog routes (Task J-4b13).

Registers the HTML entry pages (``/``, ``/ui``, ``/admin``), the ``/health``
diagnostics endpoint, and the ``/catalog`` query listing on ``ctx.app``. Handler
bodies are verbatim from the original ``create_app`` closures; only the unpacking
preamble (binding the ``get_query_service`` helper + ``insecure_defaults`` from
:class:`RouteContext`) is new. ``admin_dashboard_preferences`` is read through
``ctx`` so the dashboard-prefs handlers' rebind stays visible here.
"""
from __future__ import annotations

import logging
import os
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from mori_soc.api.auth import parse_account_view_roles
from mori_soc.api.payloads import _source_coverage
from mori_soc.api.routes.context import RouteContext
from mori_soc.api.templates import (
    FLEET_UI_URL,
    GRAFANA_UI_URL,
    WAZUH_UI_URL,
    ZABBIX_UI_URL,
    render_query_console_html,
    render_user_dashboard_html,
)
from mori_soc.api.templates._theme import theme_from_request
from mori_soc.services.metrics import healthy_sources, reporting_sources
from mori_soc.services.query_catalog import PHASE1_QUERY_CATALOG

logger = logging.getLogger("mori_soc.api.pages")


def register_pages(ctx: RouteContext) -> None:
    app = ctx.app
    get_query_service = ctx.get_query_service
    insecure_defaults = ctx.insecure_defaults

    def _can_view_accounts(request: Request) -> bool:
        """왼쪽 메뉴 '계정' 탭을 처음부터 보일지 — 계정 열람 역할(accounts_gov 와 같은 기준)."""
        role = ctx.session_role(request)
        return bool(role) and role in parse_account_view_roles(ctx.settings)

    def _nlq_examples() -> list | None:
        """질의 예시를 이 환경의 실제 호스트 · 소스로 — 저장소를 못 읽으면 None(템플릿이 기본 예시를 쓴다)."""
        try:
            from mori_soc.services.intent_parser import guide_example_items
            return guide_example_items(ctx.get_query_service().store)
        except Exception:
            return None

    @app.get("/", include_in_schema=False)
    def index() -> Any:
        return RedirectResponse(url="/ui", status_code=307)

    # 대시보드/콘솔 HTML 은 자주 바뀌므로 브라우저 캐시로 인한 stale 렌더를 막는다.
    _NO_STORE = {"Cache-Control": "no-store, max-age=0"}

    @app.get("/ui", include_in_schema=False, response_class=HTMLResponse)
    def ui(request: Request) -> Any:
        html = render_user_dashboard_html(
            docs_url=ctx.admin_dashboard_preferences["docs_url"],
            fleet_ui_url=FLEET_UI_URL,
            zabbix_ui_url=ZABBIX_UI_URL,
            wazuh_ui_url=WAZUH_UI_URL,
            grafana_ui_url=GRAFANA_UI_URL,
            theme=theme_from_request(request),
            show_admin=(ctx.session_role(request) == "admin"),   # 왼쪽 메뉴 '관리 콘솔' 묶음 — 처음부터
            show_accounts=_can_view_accounts(request),
            nlq_examples=_nlq_examples(),
        )
        return HTMLResponse(content=html, headers=_NO_STORE)

    @app.get("/admin", include_in_schema=False, response_class=HTMLResponse)
    def admin(request: Request) -> Any:
        return HTMLResponse(
            content=render_query_console_html(
                ctx.admin_dashboard_preferences["docs_url"], theme=theme_from_request(request),
                show_accounts=_can_view_accounts(request), nlq_examples=_nlq_examples()),
            headers=_NO_STORE,
        )

    @app.get("/design/components", include_in_schema=False, response_class=HTMLResponse)
    def design_components(request: Request) -> Any:
        """공용 UI 부품 미리보기 (데모 모드 전용 — 운영에서는 404)."""
        from mori_soc._env import production_mode
        if production_mode():
            raise HTTPException(status_code=404, detail="Not Found")
        from mori_soc.api.templates.design_preview import render_design_preview_html

        # ?ctx=ui|admin — 실제 쪽 CSS 를 함께 읽어 legacy 누수를 보인다(R10). 허용 목록 밖 값은 무시
        return HTMLResponse(content=render_design_preview_html(theme=theme_from_request(request),
                                                               ctx=str(request.query_params.get("ctx", ""))), headers=_NO_STORE)

    @app.get("/health")
    def health(request: Request) -> dict[str, Any]:
        # 무인증 공개 경로 — 헬스체크(15초마다)에는 생존·DB 도달만. 약한 기본값 목록·DB 오류 원문·수집 현황은
        # 정찰 정보이자 DB 전체 로드라 admin·security(또는 인증 off)에게만.
        detailed = not ctx.auth_enabled or ctx.session_role(request) in ("admin", "security")

        # ── PostgreSQL ping (only if MORI_DATABASE_URL is configured) ────
        database_url = os.getenv("MORI_DATABASE_URL", "").strip()
        db_status: dict[str, Any]
        if database_url:
            try:
                import psycopg  # type: ignore

                with psycopg.connect(database_url, connect_timeout=2) as conn, conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
                db_status = {"configured": True, "reachable": True}
            except Exception as exc:
                logger.warning("health: database unreachable: %s", exc)
                db_status = {"configured": True, "reachable": False}
                if detailed:
                    db_status["error"] = str(exc)[:200]
        else:
            db_status = {"configured": False, "reachable": None}
        if not detailed:
            return {"status": "ok", "database": db_status}
        try:
            query_service = get_query_service()
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"query service unavailable: {exc}") from exc

        # ── Source freshness summary (counts only — full detail at /dashboard/summary) ──
        # healthy = "정상 수집기"(services.metrics.healthy_sources) — 콘솔 카드와 같은 정의. 나머지 행은 error → stale → unknown.
        coverage_summary: dict[str, int] = {"total": 0, "reporting": 0, "healthy": 0, "stale": 0, "error": 0, "unknown": 0}
        try:
            coverage = _source_coverage(query_service.store)
            healthy = {r["source"] for r in healthy_sources(coverage)}
            coverage_summary["total"] = len(coverage)
            coverage_summary["reporting"] = len(reporting_sources(coverage))
            for row in coverage:
                if row["source"] in healthy:
                    coverage_summary["healthy"] += 1
                elif (row.get("status") or "unknown") == "error":
                    coverage_summary["error"] += 1
                elif row.get("is_stale"):
                    coverage_summary["stale"] += 1
                else:
                    coverage_summary["unknown"] += 1
        except Exception:
            pass

        from mori_soc.version import __version__
        return {
            "status": "ok",
            # 어떤 빌드가 떠 있는가 — 버전 + 커밋(이미지를 만들 때 MORI_BUILD_COMMIT 으로 넣는다, 없으면 unknown).
            # QA 때 "고친 빌드가 배포됐는가"를 화면만으로 알 수 없었다. 로그인한 admin·security 에게만 보인다.
            "version": __version__,
            "build": os.getenv("MORI_BUILD_COMMIT", "").strip()[:40] or "unknown",
            "engine": type(query_service.store).__name__,
            "query_count": len(PHASE1_QUERY_CATALOG),
            "database": db_status,
            "source_coverage": coverage_summary,
            "insecure_defaults": insecure_defaults,
            "security_posture": ctx.security_posture,
        }

    @app.get("/health/live", tags=["Health"])
    def health_live() -> dict[str, Any]:
        """Liveness — 프로세스가 살아 요청을 받는가(의존성 무관, 항상 ok)."""
        return {"status": "ok"}

    @app.get("/health/ready", tags=["Health"])
    def health_ready() -> Any:
        """Readiness — 의존성(DB)이 준비됐는가. 미준비면 503(로드밸런서 트래픽 제외용)."""
        database_url = os.getenv("MORI_DATABASE_URL", "").strip()
        if not database_url:
            return {"status": "ready", "database": {"configured": False}}
        try:
            import psycopg  # type: ignore
            with psycopg.connect(database_url, connect_timeout=2) as conn, conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        except Exception as exc:
            logger.warning("health/ready: database not ready: %s", exc)
            raise HTTPException(status_code=503,
                                detail={"detail": "database not ready",
                                        "code": "source_unavailable", "retryable": True}) from exc
        return {"status": "ready", "database": {"configured": True, "reachable": True}}

    @app.get("/metrics", tags=["Health"])
    def metrics() -> Any:
        """Prometheus 텍스트 메트릭(#40) — request/latency/error/ingest 카운터."""
        from fastapi.responses import PlainTextResponse
        body = ctx.metrics.render() if ctx.metrics is not None else ""
        return PlainTextResponse(content=body, media_type="text/plain; version=0.0.4")

    @app.get("/catalog")
    def catalog() -> dict[str, Any]:
        return {
            "queries": [
                {
                    "query_id": query.query_id,
                    "intent": query.intent,
                    "name": query.name,
                    "default_window": query.default_window,
                    "required_filters": list(query.required_filters),
                    "evidence_sources": list(query.evidence_sources),
                }
                for query in PHASE1_QUERY_CATALOG
            ]
        }


__all__ = ["register_pages"]
