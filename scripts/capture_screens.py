#!/usr/bin/env python3
"""주요 화면 캡처 → docs/screens/*.png (#redesign-georu).

떠 있는 데모(기본 http://localhost:18000)에 로그인해 기본 테마(Georu 파랑)로 주요 화면을,
그리고 청록 테마 · 테마 고르기 · 모바일 로그인을 찍는다. 디자인 개편 전후 비교 · README 용.

실행 (플레이라이트 이미지 — 브라우저 포함, python 바인딩만 설치):
  docker run --rm --add-host=host.docker.internal:host-gateway -v "$PWD":/app -w /app \\
    -e MORI_BASE_URL=http://host.docker.internal:18000 -e MORI_USER=admin -e MORI_PASSWORD=1234 \\
    mcr.microsoft.com/playwright/python:v1.47.0-jammy \\
    bash -c 'pip install -q playwright==1.47.0; python scripts/capture_screens.py'

계정은 데모 계정만 쓴다 (운영 계정 · 비밀번호를 넣지 말 것).
"""
from __future__ import annotations

import pathlib
import sys

from _headless_common import BASE, PASSWORD, USER
from playwright.sync_api import sync_playwright

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "screens"
DESKTOP = {"width": 1440, "height": 900}
MOBILE = {"width": 390, "height": 844}

# (파일 이름, 사용자 대시보드 탭) — 탭은 switchTab(id) 로 전환
DASH_TABS = [
    ("10-dashboard", "dashboard"),
    ("11-triage", "triage"),
    ("12-incidents", "incidents"),
    ("13-assets", "assets"),
    ("14-compliance", "compliance"),
    ("15-guides", "guides"),
]
ADMIN_TABS = [
    ("20-admin-overview", "overview"),
    ("21-admin-remediation", "remediation"),
    ("22-admin-assets", "assets"),
    ("23-admin-access", "access"),
    ("24-admin-logs", "logs"),
    ("25-admin-settings", "settings"),
]


def shot(page, name: str, full: bool = False) -> None:
    path = OUT / f"{name}.png"
    page.screenshot(path=str(path), full_page=full)
    print("saved", path.relative_to(OUT.parent.parent))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    host = BASE.split("://", 1)[1].split("/", 1)[0].split(":")[0]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport=DESKTOP, device_scale_factor=1, locale="ko-KR")
        ctx.add_cookies([{"name": "mori_lang", "value": "ko", "domain": host, "path": "/"}])
        page = ctx.new_page()

        # ── 로그인 (기본 · 청록) ──
        page.goto(f"{BASE}/login", wait_until="networkidle")
        shot(page, "01-login")
        page.goto(f"{BASE}/signup-request", wait_until="networkidle")
        shot(page, "02-signup-request")
        ctx.add_cookies([{"name": "mori_theme", "value": "teal", "domain": host, "path": "/"}])
        page.goto(f"{BASE}/login", wait_until="networkidle")
        shot(page, "03-login-teal")
        ctx.clear_cookies(name="mori_theme")

        r = page.request.post(f"{BASE}/auth/login", data={"username": USER, "password": PASSWORD})
        if not r.ok:
            print("login failed:", r.status, file=sys.stderr)
            return 1

        # ── 사용자 대시보드 탭 (기본 테마) ──
        page.goto(f"{BASE}/ui", wait_until="networkidle")
        for name, tab in DASH_TABS:
            page.evaluate(f"switchTab({tab!r}); window.scrollTo(0, 0)")
            page.wait_for_timeout(1200)
            shot(page, name, full=True)

        # ── 테마: 고르기 팝오버 · 청록 대시보드 ──
        page.evaluate("switchTab('dashboard'); window.scrollTo(0, 0)")
        page.wait_for_timeout(600)
        page.click("#theme_btn")
        page.wait_for_timeout(300)
        shot(page, "30-theme-picker")
        page.click('[data-theme-value="teal"]')
        page.wait_for_timeout(300)
        shot(page, "31-dashboard-teal")
        page.evaluate("setTheme('blue')")

        # ── 관리자 콘솔 탭 ──
        page.goto(f"{BASE}/admin", wait_until="networkidle")
        for name, tab in ADMIN_TABS:
            page.evaluate(f"switchAdminTab({tab!r}); window.scrollTo(0, 0)")
            page.wait_for_timeout(1200)
            shot(page, name, full=True)

        # ── 모바일 로그인 (900px 이하: 폼만) ──
        m = browser.new_context(viewport=MOBILE, device_scale_factor=2, locale="ko-KR", is_mobile=True)
        m.add_cookies([{"name": "mori_lang", "value": "ko", "domain": host, "path": "/"}])
        mp = m.new_page()
        mp.goto(f"{BASE}/login", wait_until="networkidle")
        shot(mp, "04-login-mobile")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
