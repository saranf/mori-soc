#!/usr/bin/env python3
"""헤드리스 렌더 가드 (P2 선결) — dashboard JS가 브라우저에서 예외 없이 로드/초기화되는지.

렌더된 대시보드 HTML을 chromium(headless)으로 로드해 **uncaught JS 예외(pageerror)**가
0인지 확인한다. 백엔드가 없으므로 fetch/네트워크 오류는 예상된 것이라 필터하고, JS
구문·초기화 붕괴(P2 JS 외부화의 핵심 리스크)만 잡는다. 탭 전환도 한 번 실행해 본다.

실행(플레이라이트 이미지 — 브라우저 포함, python 바인딩만 설치):
  docker run --rm -v "$PWD":/app -w /app -e PYTHONPATH=src \
    mcr.microsoft.com/playwright/python:v1.47.0-jammy \
    bash -c 'pip install -q playwright==1.47.0; python scripts/dashboard_headless_check.py'
종료코드 0 = 통과(예외 0), 1 = uncaught JS 예외 발견. (baseline: 0 확인됨)
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile

from _headless_common import inline_static_js, is_net_error

sys.path.insert(0, "src")
from mori_soc.api.templates.dashboard import render_user_dashboard_html  # noqa: E402

html = inline_static_js(render_user_dashboard_html())  # file:// 로드용 — /static/js/* 를 인라인 (ui-kit · 페이지 JS · shell …)
tmp = pathlib.Path(tempfile.gettempdir()) / "mori_dashboard.html"
tmp.write_text(html, encoding="utf-8")

from playwright.sync_api import sync_playwright  # noqa: E402

page_errors: list[str] = []
console_errors: list[str] = []
home_failures: list[str] = []

# 대시보드 홈 역할별 점검 (6단계 H1) — 역할 → 히어로 KPI 개수
# Phase B 홈 위계: 위험 역할 = KPI 한 줄(백엔드 없음 → 증적 공백 '–' · 위험 · 경보 · Critical = 4, 심사 준비는 응답이 없어 빠짐),
# 그 밖 = 담당 서버가 없을 때 안내 + 24h 경보 1칸, auditor 도 심사 준비 응답이 없으면 24h 경보 1칸
_HOME_ROLES = {"admin": 4, "security": 4, "monitor": 1, "auditor": 1, "helpdesk": 1, "user": 1}
_HOME_CARD_KEYS = ("total_hosts", "offline_hosts", "alerts_24h", "critical_vulns", "sources_reporting",
                   "sources_healthy", "ingested_records", "no_such_card")
_XSS = "<img src=x onerror=window.__xss=1>"
_HOME_SOURCES = json.dumps([
    {"source": "fleet", "host_count": 3, "status": "running", "is_stale": False, "last_success_at": "2026-11-28T01:00:00Z",
     "last_error_at": None, "records_collected": 12, "last_sync_at": "2026-11-28T01:00:00Z"},
    {"source": "zabbix" + _XSS, "host_count": 7, "status": "error", "is_stale": True, "last_success_at": None,
     "last_error_at": "2026-11-28T00:30:00Z", "records_collected": 0, "last_sync_at": None},
    {"source": "host_log", "host_count": 0, "status": "weird", "is_stale": True},
])
_HOME_HOSTS = json.dumps([
    {"host_id": f"h-{i}", "hostname": f"srv-{i:02d}" + (_XSS if i == 0 else ""), "status": ("online", "offline", "unknown", None)[i % 4],
     "risk_score": i * 7 % 100, "last_seen_at": "2026-11-28T01:00:00Z", "source_url": "https://zabbix.example/h" if i % 2 else None}
    for i in range(12)
])
_HOME_RISK = json.dumps([
    {"host_id": f"h-{i}", "hostname": f"srv-{i:02d}", "risk_score": i * 9, "alert_count_24h": i, "critical_alert_count_24h": i // 2,
     "high_alert_count_24h": i // 3, "vuln_count": i * 2, "critical_vuln_count": i, "high_vuln_count": i}
    for i in range(3)
] + [{"host_id": "h-x"}])
_HOME_ACTIVITY = json.dumps([
    {"entity_type": "observation", "record_id": "r1", "host_id": "h-1", "source": "zabbix", "summary": "cpu 95%" + _XSS,
     "severity": None, "observed_at": "2026-11-28T01:00:00Z", "grafana_url": "https://grafana.example/d/1"},
    {"entity_type": "alert", "record_id": "r2", "host_id": None, "source": "wazuh", "summary": "ssh brute force",
     "severity": "high", "observed_at": "2026-11-28T00:00:00Z", "grafana_url": None},
    {"entity_type": "new_kind", "record_id": "r3", "source": None, "summary": "?", "observed_at": None},
])
_HOME_DETAILS = json.dumps({
    "total_hosts": json.loads(_HOME_HOSTS), "offline_hosts": [],
    "alerts_24h": [{"alert_id": "a1", "host_id": "h-1", "hostname": "srv-01", "owner": None, "source": "wazuh", "severity": "critical",
                    "message": "m" * 300 + _XSS, "observed_at": "2026-11-28T01:00:00Z"}],
    "critical_vulns": [
        {"vuln_id": "v1", "host_id": "h-1", "hostname": "srv-01", "owner": "kim", "source": "trivy", "cve": "CVE-2026-0001",
         "package_name": "openssl", "detected_at": "2026-11-27T01:00:00Z", "plan_text": "p" * 80 + _XSS, "plan_target_date": "2026-12-01",
         "plan_updated_by": "kim", "exception_until": "2026-12-31", "exception_reason": "r" * 80 + _XSS},
        {"vuln_id": "v2", "host_id": "h-2", "source": "fleet"},
    ],
    "sources_reporting": json.loads(_HOME_SOURCES), "sources_healthy": [],
    "ingested_records": [{"entity_type": "alerts", "count": 4}, {"entity_type": "new_kind", "count": 1}],
})
_HOME_PROBE = r"""() => { const q = (s) => document.querySelectorAll(s).length;
  const txt = [...document.querySelectorAll('#tab_dashboard .ui-kpi, #tab_dashboard td, #tab_dashboard .ui-timeline li, #tab_dashboard .ui-stepper')]
    .map((e) => e.textContent).filter((t) => /\b(undefined|NaN)\b/.test(t)).map((t) => t.trim().slice(0, 60));
  return { kpis: q('#security_hero_body .ui-kpi'), risk: q('#tab_dashboard [data-status^="risk:"]'),
    strip_hidden: document.getElementById('mori_state_strip').classList.contains('hidden'),
    rail_hidden: document.getElementById('mori_setup_rail').classList.contains('hidden'),
    inline_hex: q('#tab_dashboard [style*="#"]'), inline_on: q('#tab_dashboard [onclick], #tab_dashboard [onchange], #tab_dashboard [onkeydown]'),
    raw: [...new Set(txt)], modal_open: document.getElementById('overview_modal').classList.contains('is-open'), xss: !!window.__xss }; }"""

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.on("pageerror", lambda e: page_errors.append(str(e)))
    page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    page.goto(tmp.as_uri(), wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
    # 탭 전환 JS 실행(정의·구문 붕괴 시 여기서 예외) — ko/en 양쪽 경로 실행
    for lang in ("ko", "en"):
        try:
            page.evaluate(f"window.lang = '{lang}'")
        except Exception as exc:  # noqa: BLE001
            page_errors.append(f"setLang({lang}): {exc}")
        for tab in ("compliance", "accounts", "triage", "assets", "incidents", "guides", "dashboard"):
            try:
                page.evaluate(f"typeof switchTab==='function' && switchTab('{tab}')")
            except Exception as exc:  # noqa: BLE001
                page_errors.append(f"switchTab({tab},{lang}): {exc}")
    # 신규 상호작용도 실행(R1) — 빈 상태 CTA·해시 딥링크. 정의·구문 붕괴 시 여기서 예외.
    for expr in (
        "typeof openControlCatalog==='function' && openControlCatalog()",
        "location.hash='#compliance'",
        "typeof renderMoriHeader==='function'",
    ):
        try:
            page.evaluate(expr)
        except Exception as exc:  # noqa: BLE001
            page_errors.append(f"{expr}: {exc}")
    page.wait_for_timeout(300)
    # ── 대시보드 홈 역할 6종 (#redesign-georu 6단계 H1) ──────────────────────────
    # dashboard.js 는 일반 스크립트라 최상위 let(_currentUserRole)을 evaluate 로 바꿀 수 있다. 백엔드가 없으므로
    # fetch 실패 경로를 탄다(예외 0 이 목표). 위험 역할은 히어로 KPI 4개, 그 밖은 3개 — 위험 등급 배지는 위험 역할에만.
    try:
        page.evaluate("window.lang='ko'; switchTab('dashboard')")
    except Exception as exc:  # noqa: BLE001
        page_errors.append(f"home setup: {exc}")
    for role, want_kpis in _HOME_ROLES.items():
        for expr in (
            f"_currentUserRole = '{role}'",
            "renderSecurityHero()",
            "renderMoriHeader()",
            "renderInfraStatus()",
            "togglePanelEdit()",
            "togglePanelEdit()",
            "setInfraWindow('12h')",
            "setInfraWindow('24h')",
            "loadEvidenceGaps()",
            f"renderSourceCoverage({_HOME_SOURCES})",
            f"renderLatestStatus({_HOME_HOSTS})",
            f"renderRiskSummary({_HOME_RISK})",
            f"renderRecentActivity({_HOME_ACTIVITY})",
            "renderSourceCoverage([]); renderLatestStatus([]); renderRiskSummary([]); renderRecentActivity([])",
            f"dashboardDetails = {_HOME_DETAILS}",
            *[f"showOverviewDetail('{k}'); MoriUI.panel.close()" for k in _HOME_CARD_KEYS],   # Phase B — /ui 카드 상세는 슬라이드 패널
        ):
            try:
                page.evaluate(expr)
            except Exception as exc:  # noqa: BLE001
                page_errors.append(f"[{role}] {expr[:60]}: {str(exc).splitlines()[0]}")
        try:
            got = page.evaluate(_HOME_PROBE)
        except Exception as exc:  # noqa: BLE001
            page_errors.append(f"[{role}] probe: {exc}")
            continue
        if got["kpis"] != want_kpis:
            home_failures.append(f"[{role}] #security_hero_body .ui-kpi = {got['kpis']} (기대 {want_kpis})")
        if role not in ("admin", "security") and got["risk"]:
            home_failures.append(f"[{role}] 위험 등급 배지가 보임: {got['risk']}개 (admin · security 전용)")
        if role not in ("admin", "security") and (not got["strip_hidden"] or not got["rail_hidden"]):
            home_failures.append(f"[{role}] 상태 띠 · 셋업 레일이 숨겨지지 않음")
        if got["inline_hex"] or got["inline_on"]:
            home_failures.append(f"[{role}] #tab_dashboard 인라인 hex {got['inline_hex']} · on* {got['inline_on']}")
        if got["raw"]:
            home_failures.append(f"[{role}] 'undefined' · 'NaN' 글자: {got['raw']}")
        if got["modal_open"]:
            home_failures.append(f"[{role}] overview_modal 이 닫히지 않음")
    # ── 심사 준비 역할 2종 (#redesign-georu 9단계 H1) ───────────────────────────
    # 백엔드가 없으므로 모두 실패 경로를 탄다 — 예외 0 이 목표. (ui-kit.js 는 페이지 스크립트보다 먼저 동기로 실리므로
    # window.MoriUI 가 없는 경우는 따로 돌리지 않는다.)
    _CMP_EXPRS = (
        "loadCompliance()", "loadSoaSummary()", "loadControlTree()", "loadEvidenceFreshness()",
        "openPrivacyFlow()", "openCodeReviewScan()", "openControlCatalog()",
    )
    for role in ("admin", "auditor"):
        tag = f"[cmp {role}]"
        try:
            page.evaluate(f"_currentUserRole = '{role}'; window.lang='ko'; switchTab('compliance')")
        except Exception as exc:  # noqa: BLE001
            page_errors.append(f"{tag} setup: {str(exc).splitlines()[0]}")
        for expr in _CMP_EXPRS:
            fn = expr.split("(")[0]
            try:
                page.evaluate(f"(async () => {{ if (typeof {fn} === 'function') await {expr}; }})()")
            except Exception as exc:  # noqa: BLE001
                page_errors.append(f"{tag} {expr}: {str(exc).splitlines()[0]}")
    page.wait_for_timeout(200)
    try:
        page.evaluate("_currentUserRole = 'admin'; switchTab('dashboard')")
    except Exception as exc:  # noqa: BLE001
        page_errors.append(f"cmp teardown: {exc}")
    # i18n 가드(개선①): EN 적용 후 [data-i18n] 요소에 한글이 남으면 = 사전 en 누락/키 없는 라벨.
    page.evaluate("window.lang='en'; window.applyI18n && window.applyI18n(document);")
    page.wait_for_timeout(150)
    i18n_leftover = page.evaluate(
        r"""() => { const H=/[가-힣]/; const out=[];
        document.querySelectorAll('[data-i18n],[data-i18n-html],[data-i18n-doctitle]').forEach(el=>{
          const t=(el.textContent||'').trim();
          if(t && H.test(t)) out.push((el.getAttribute('data-i18n')||el.getAttribute('data-i18n-html')||'?')+' :: '+t.slice(0,50)); });
        return [...new Set(out)]; }"""
    )
    try:
        if page.evaluate("!!window.__xss"):
            home_failures.append("XSS: 가짜 데이터의 onerror 가 실행됨 (window.__xss)")
    except Exception as exc:  # noqa: BLE001
        page_errors.append(f"xss probe: {exc}")
    browser.close()

non_net_console = [c for c in console_errors if not is_net_error(c)]

print(f"[headless] uncaught JS 예외(pageerror): {len(page_errors)}")
for e in page_errors[:15]:
    print("  JS-ERROR:", e)
print(f"[headless] 비-네트워크 console.error: {len(non_net_console)} (참고)")
for c in non_net_console[:15]:
    print("  CONSOLE:", c)
print(f"[headless] EN 렌더 [data-i18n] 한글 잔존: {len(i18n_leftover)}")
for k in i18n_leftover[:20]:
    print("  I18N-LEFTOVER:", k)

print(f"[headless] 대시보드 홈 역할 점검 실패: {len(home_failures)}")
for f in home_failures[:20]:
    print("  HOME:", f)

sys.exit(1 if (page_errors or i18n_leftover or home_failures) else 0)
