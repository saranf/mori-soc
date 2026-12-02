#!/usr/bin/env python3
"""헤드리스 렌더 가드 (P7-2 선결) — admin console JS가 브라우저에서 예외 없이 로드/초기화되는지.

dashboard_headless_check.py와 동형: 렌더된 admin 콘솔 HTML을 chromium(headless)으로 로드해
**uncaught JS 예외(pageerror)**가 0인지 확인한다. 백엔드가 없으므로 fetch/네트워크 오류는
예상된 것이라 필터하고, JS 구문·초기화 붕괴(P7-2 JS 외부화의 핵심 리스크)만 잡는다.
탭 전환(switchAdminTab)도 ko/en 양쪽으로 실행해 본다.

실행(플레이라이트 이미지 — 브라우저 포함, python 바인딩만 설치):
  docker run --rm -v "$PWD":/app -w /app -e PYTHONPATH=src \
    mcr.microsoft.com/playwright/python:v1.47.0-jammy \
    bash -c 'pip install -q playwright==1.47.0; python scripts/console_headless_check.py'
종료코드 0 = 통과(예외 0), 1 = uncaught JS 예외 발견.
"""
from __future__ import annotations

import pathlib
import sys
import tempfile

from _headless_common import inline_static_js, is_net_error

sys.path.insert(0, "src")
from mori_soc.api.templates.console import render_query_console_html  # noqa: E402

html = inline_static_js(render_query_console_html())  # file:// 로드용 — /static/js/* 를 인라인 (ui-kit · 페이지 JS · shell …)
tmp = pathlib.Path(tempfile.gettempdir()) / "mori_console.html"
tmp.write_text(html, encoding="utf-8")

from playwright.sync_api import sync_playwright  # noqa: E402

page_errors: list[str] = []
console_errors: list[str] = []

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
        for tab in ("overview", "logs", "access", "assets", "remediation", "settings"):
            try:
                page.evaluate(f"typeof switchAdminTab==='function' && switchAdminTab('{tab}')")
            except Exception as exc:  # noqa: BLE001
                page_errors.append(f"switchAdminTab({tab},{lang}): {exc}")
    # 신규 상호작용도 실행(R1). #redesign-georu 7단계 H1 — 온보딩 로더 · 설정 하위 탭 · 현황 두 번 전환(_tabLoaded) · 언어 전환
    for expr in (
        "typeof loadOnboarding==='function'",
        "switchAdminTab('settings'); document.querySelector('[data-set-tab=dev]') && document.querySelector('[data-set-tab=dev]').click()",
        "document.querySelector('[data-set-tab=prefs]') && document.querySelector('[data-set-tab=prefs]').click()",
        "switchAdminTab('overview'); switchAdminTab('overview')",
        "typeof window.onLangChange==='function' && window.onLangChange('en')",
        # Phase B — 슬라이드 패널 · 도움말 서랍 · 온보딩 접기 (열고 닫아도 예외 없음)
        "MoriUI.panel.open('diag')", "MoriUI.panel.close()",
        "switchAdminTab('settings'); document.querySelector('[data-set-tab=guides]').click(); MoriUI.panel.open('preview')", "MoriUI.panel.close()",
        "document.querySelector('[data-set-tab=dev]').click(); MoriUI.panel.open('request')", "MoriUI.panel.close()",
        "switchAdminTab('overview'); MoriUI.help.open('overview')", "MoriUI.help.close()",
        "document.getElementById('onb_toggle').click(); document.getElementById('onb_toggle').click()",
    ):
        try:
            page.evaluate(expr)
        except Exception as exc:  # noqa: BLE001
            page_errors.append(f"{expr}: {exc}")
    page.wait_for_timeout(300)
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

sys.exit(1 if (page_errors or i18n_leftover) else 0)
