"""admin 콘솔 렌더 안전그물망 (P7-0) — console.py 리팩터용 회귀 가드.

dashboard 스모크와 동형: 구조 불변식 + 결정성. CSS/JS 외부화(P7-1/2)로 마커가
이동하면 이 테스트를 함께 갱신한다(현재는 인라인 <style>/<script>).
"""
from __future__ import annotations

import pathlib
import unittest

from mori_soc.api.templates.console import render_query_console_html


class ConsoleRenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = render_query_console_html()

    def test_renders_nontrivial_string(self) -> None:
        self.assertIsInstance(self.html, str)
        self.assertGreater(len(self.html), 50_000)
        self.assertIn("<!doctype html>", self.html)

    def test_deterministic(self) -> None:
        self.assertEqual(self.html, render_query_console_html())

    def test_no_server_placeholder_leftover(self) -> None:
        import re
        leftover = re.findall(r"__[A-Z]+_[A-Z_]*(?:URL|JSON|EXAMPLES|SCRIPT|TOGGLE|LABELS)__", self.html)
        self.assertEqual(leftover, [], f"치환 안 된 placeholder: {set(leftover)}")

    def test_admin_structure(self) -> None:
        # HTML 셸: 탭 패널 + 부트스트랩. JS 함수 마커는 console.js(P7-2 외부화)에서 확인
        self.assertIn("atab_", self.html)               # admin 탭 패널
        self.assertIn("window.__MORI_ADMIN__", self.html)
        import pathlib
        js = (pathlib.Path(__file__).resolve().parent.parent / "src" / "mori_soc"
              / "api" / "static" / "js" / "console.js").read_text(encoding="utf-8")
        for fn in ("function switchAdminTab", "function applyAdminRoleTabs"):
            self.assertIn(fn, js, f"admin JS 함수 {fn} 누락(console.js)")
        # 죽은 로더(그릴 요소가 템플릿에 없음) 삭제 — #redesign-georu 1단계. 되살아나면 실패.
        for fn in ("function loadAdminCompliance", "function loadAdminTriage", "function loadAdminIncidents"):
            self.assertNotIn(fn, js, f"삭제한 죽은 로더 {fn} 가 다시 생김")

    def test_stylesheet_and_script(self) -> None:
        # P7-1 CSS + P7-2 JS 모두 외부화
        # + 캐시 무효화 ?v=<내용 해시> (#redesign-georu)
        self.assertRegex(self.html, r'href="/static/css/console\.css\?v=[0-9a-f]{8}"')
        self.assertRegex(self.html, r'src="/static/js/console\.js\?v=[0-9a-f]{8}"')

    def test_i18n_driven(self) -> None:
        self.assertGreaterEqual(self.html.count("data-i18n"), 100)

    def test_redesign_step4_tabs(self) -> None:
        # #redesign-georu 4단계 (C1) — 감사 로그 · 조치 · 자산·담당자: JS 가 찾는 id 유지 + 인라인 색 0
        import re

        from mori_soc.api.templates import console_tabs as ct

        for el_id in (
            "ulog_list", "ulog_status", "ulog_notice", "ulog_q", "ulog_category", "ulog_from", "ulog_to",
            "ulog_reload", "ulog_panel", "ulog_detail", "admin_vuln_actions", "admin_action_plans", "admin_reload_vulns",
            "admin_rem_kpis", "rem_search", "rem_count", "owners_list", "owner_edit_modal", "owner_form_title",
            "own_hostname", "own_owner", "own_email", "own_team", "own_category", "own_importance",
            "add_owner", "cancel_edit_owner", "reload_owners", "owner_status", "scope_cov_box", "own_search",
            "own_new_btn", "own_notice",
        ):
            self.assertIn(f'id="{el_id}"', self.html, f"콘솔 id {el_id} 누락")
        self.assertIn('<dialog id="owner_edit_modal" class="ui-modal"', self.html)
        for name in ("_ATAB_LOGS_HTML", "_ATAB_REMEDIATION_HTML", "_ATAB_ASSETS_HTML"):
            frag = getattr(ct, name)
            self.assertEqual(re.findall(r'style="[^"]*#[0-9a-fA-F]{3,6}', frag), [], f"{name}: 인라인 hex 색")
            self.assertNotIn("onclick=", frag, f"{name}: 인라인 onclick (B7 — data- 속성 + 위임으로)")
        js = (pathlib.Path(__file__).resolve().parent.parent / "src" / "mori_soc"
              / "api" / "static" / "js" / "console.js").read_text(encoding="utf-8")
        # B7 회귀 가드 — 호스트명을 인라인 onclick JS 문자열에 넣지 않는다
        self.assertNotRegex(js, r"onclick=\"(editOwner|deleteOwner|editScopeTags)\(")


_JS_DIR = pathlib.Path(__file__).resolve().parent.parent / "src" / "mori_soc" / "api" / "static" / "js"


def _console_js() -> str:
    return (_JS_DIR / "console.js").read_text(encoding="utf-8")


class ConsoleStep7Test(unittest.TestCase):
    """#redesign-georu 7단계 (docs/redesign-georu-step7-spec.md §7) — 현황 · 설정. 권한(묶음 ②)은 그 묶음이 더한다."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.html = render_query_console_html()
        cls.js = _console_js()

    def test_redesign_step7_tabs(self) -> None:
        # C1 ① 유지 id + 새 id (console.js 맨 위 getElementById 상수가 하나라도 빠지면 스크립트 전체가 멈춘다 — R3)
        import re

        from mori_soc.api.templates import console_tabs as ct

        overview_ids = (
            "atab_overview", "onboarding_card", "onboarding_connectors_h", "overview_cards", "latest_status",
            "risk_summary", "recent_activity", "phase2_health", "admin_source_freshness", "admin_reload_freshness",
            "dashboard_status", "overview_notice", "onb_progress", "onb_posture", "onb_steps", "onb_alerts",
            "onb_connectors", "onb_more", "onb_version", "ov_diag",
        )
        settings_ids = (
            "docs_portal_url", "user_dashboard_cards", "user_dashboard_sections", "user_dashboard_asset_columns",
            "user_dashboard_guides", "save_dashboard_preferences", "dashboard_preferences_status", "webhooks_list",
            "wh_name", "wh_url", "add_webhook", "reload_webhooks", "webhook_status", "guide_edit_select",
            "guide_edit_title", "guide_edit_content", "guide_edit_load", "guide_edit_save", "guide_edit_status",
            "quick_queries", "query_guide_link", "nlp_text", "guide_examples", "interpret", "run", "download_csv",
            "interpretation_hint", "query_status", "intent", "time_range", "host_id", "hostname", "severity", "source",
            "filters", "reset", "copy_payload", "payload", "result", "set_tabs",
        ) + tuple(f"set_{k}_{n}" for k in ("tab", "panel") for n in ("prefs", "notify", "guides", "dev"))
        for el_id in overview_ids + settings_ids + ("query_guide_modal", "query_guide_message", "query_guide_list",
                                                    "overview_modal", "overview_modal_title", "overview_modal_copy",
                                                    "overview_modal_body", "admin_user_badge"):
            self.assertIn(f'id="{el_id}"', self.html, f"콘솔 id {el_id} 누락")
        # 없어지는 id (D3 · D4)
        for gone in ("admin_state_strip", "admin_state_strip_body", 'id="source_coverage"'):
            self.assertNotIn(gone, self.html, f"지운 id {gone} 가 남음")
        # C1 ② 인라인 색 · 처리기 · style 0
        for name in ("_ATAB_OVERVIEW_HTML", "_ATAB_SETTINGS_HTML"):
            frag = getattr(ct, name)
            self.assertEqual(re.findall(r'style="[^"]*#[0-9a-fA-F]{3,6}', frag), [], f"{name}: 인라인 hex 색")
            self.assertNotRegex(frag, r"\son\w+=", f"{name}: 인라인 on* 처리기")
            self.assertNotIn("style=", frag, f"{name}: 인라인 style")
        # C1 ③ 공용 모달
        # Phase B — 카드 상세 · 진단 · 요청/응답 · 미리보기는 슬라이드 패널(<aside data-panel>), 질의 가이드는 모달 유지
        self.assertIn('<aside data-panel="overview" id="overview_modal"', self.html)
        self.assertIn('<aside data-panel="diag" id="ov_diag"', self.html)
        self.assertIn('<aside data-panel="request" id="dev_request_panel"', self.html)
        self.assertIn('<aside data-panel="preview" id="guide_preview_panel"', self.html)
        self.assertIn('<dialog id="query_guide_modal" class="ui-modal"', self.html)
        # 패널은 data-tab 을 쓰지 않는다 (switchAdminTab 이 [data-tab] 에 .active 를 붙임) — data-panel-tab 만
        import re as _re
        for m in _re.finditer(r"<aside data-panel=[^>]*>", self.html):
            self.assertNotRegex(m.group(0), r"\sdata-tab=", m.group(0))
        # 도움말 서랍 템플릿 (현황 · 자산 · 감사 로그) · 버전은 LNB 한 곳만
        for tab in ("overview", "assets", "logs"):
            self.assertIn(f'<template data-help="{tab}">', self.html)
        self.assertNotIn("MORI v${status.version}", self.js)
        # 계정 단추 한 벌(LNB·GNB 점검) — 이름 칸이 #admin_user_badge, 역할 칩은 메뉴 머리(#acct_menu_role)
        self.assertIn('<span class="acct-name" id="admin_user_badge"', self.html)
        self.assertIn('id="acct_menu_role"', self.html)
        # C1 ④ 가이드 선택은 JS 가 8종으로 채운다 (B8)
        m = re.search(r'<select id="guide_edit_select"[^>]*>(.*?)</select>', self.html, re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("<option", m.group(1))
        # 하위 탭 4개 — 첫 패널만 보이고 나머지는 hidden
        self.assertEqual(len(re.findall(r'role="tab"[^>]*data-set-tab=', ct._ATAB_SETTINGS_HTML)), 4)
        self.assertEqual(len(re.findall(r'id="set_panel_\w+" role="tabpanel"[^>]*hidden>', ct._ATAB_SETTINGS_HTML)), 3)

    def test_step7_js_guards(self) -> None:
        # C2 — 현황 · 설정 쪽 정규식 가드 (권한 쪽 confirm/prompt · onclick 은 묶음 ② 가 더한다)
        import re

        js = self.js
        self.assertFalse("fetch('/dashboard')" in js, "fetch('/dashboard')")                          # B1 — 없는 라우트
        self.assertFalse("window.alert(" in js, "window.alert(")                                # B11
        self.assertFalse("function _pgApply" in js, "function _pgApply")
        self.assertFalse("function showNoResultsAlert" in js, "function showNoResultsAlert")
        self.assertFalse("window.testWebhook" in js, "window.testWebhook")
        self.assertFalse("window.deleteWebhook" in js, "window.deleteWebhook")
        self.assertIsNone(re.search(r"onclick=\"(testWebhook|deleteWebhook)\(", js))   # S2d — data-wh-* + 위임
        self.assertIsNone(re.search(r'<option value="\$\{query\.intent\}"', js))         # S2d — escape
        self.assertTrue("?lang=ko" in js, "?lang=ko")                                         # B7 — 가이드 편집은 늘 한국어 원문
        # 하위 탭 · 상태 줄은 공용 MoriUI 도우미 (라운드 2 — 콘솔 사본을 지웠다)
        self.assertTrue("MoriUI.tabs('set_tabs'" in js and "MoriUI.tabs('acc_tabs'" in js, "MoriUI.tabs 하위 탭")
        self.assertTrue("const _noteLine = MoriUI.note" in js, "_noteLine = MoriUI.note")
        for gone in ("function _bindSubTabs", "function _applyAriaI18n", "function _respDetail", "function _tv(", "function _onbEnsureSkeleton"):
            self.assertFalse(gone in js, gone)
        self.assertFalse("_ownLine(" in js, "_ownLine(")
        self.assertFalse("me.username +" in js, "me.username +")                                 # S2
        # 설정 함수 본문에 브라우저 confirm/prompt 가 없다 (MoriUI.confirm 은 허용)
        a, b = js.index("function renderPreferenceGroup"), js.index("function compactScope")
        c, d = js.index("// ── Webhooks"), js.index("MoriUI.tabs('set_tabs'")
        for part in (js[a:b], js[c:d]):
            self.assertIsNone(re.search(r"(?<![.\w])(confirm|prompt|alert)\(", part))
        for fn in ("function switchAdminTab", "function applyAdminRoleTabs"):
            self.assertTrue(fn in js, fn)

    def test_overview_columns_shared_with_dashboard(self) -> None:
        # P1 (§1-7 D10) — 현황 상세 표 열은 overview.js 한 벌을 두 페이지가 같이 쓴다 (simplify 2차).
        # 콘솔만 다른 점은 호스트 표 끝의 last_alert_at (extraHostCols 옵션)
        from mori_soc.api.templates.dashboard import render_user_dashboard_html

        ov = (_JS_DIR / "overview.js").read_text(encoding="utf-8")
        dash = (_JS_DIR / "dashboard.js").read_text(encoding="utf-8")
        for fn in ("function hostCols", "function alertCols", "function vulnCols", "function sourceCols", "function ingestedCols"):
            self.assertIn(fn, ov)
        for page, js in ((self.html, self.js), (render_user_dashboard_html(), dash)):
            self.assertRegex(page, r'/static/js/ui-kit\.js[^"]*"></script>\s*<script src="/static/js/overview\.js')
            self.assertIn("MoriOverview.create(", js)
            self.assertNotRegex(js, r"function _ov\w*Cols\(|function _hostCell\(|function openOverviewModal\(")
        self.assertIn("extraHostCols: () => [{ key: 'last_alert_at'", self.js)


class ConsoleStep7AccessTest(unittest.TestCase):
    """#redesign-georu 7단계 묶음 ② — 권한 관리 (docs/redesign-georu-step7-spec.md §3 · §7 C1 · C2 · X1)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.html = render_query_console_html()
        cls.js = _console_js()

    def test_access_markup(self) -> None:
        import re

        from mori_soc.api.templates import console_tabs as ct

        keep = (
            "atab_access", "signup_requests_list", "signup_requests_status", "reload_signup_requests",
            "ldap_status_badge", "ldap_add_form", "ldap_new_uid", "ldap_new_cn", "ldap_new_mail", "ldap_new_pw",
            "ldap_new_role", "reload_ldap_users", "ldap_users_list", "ldap_users_status", "roleperm_list",
            "save_roleperm", "reload_roleperm", "roleperm_status", "acctrole_list", "save_acctrole", "reload_acctrole",
            "acctrole_status", "acctcol_enabled", "acctcol_source", "acctcol_hint", "acctcol_cmd", "save_acctcol",
            "reload_acctcol", "acctcol_status", "usertab_list", "reload_usertab", "usertab_status",
        )
        new = ("acc_tabs", "acc_signup_cnt", "ldap_search", "ldap_search_icon", "ldap_count", "ldap_new_btn",
               "ldap_add_modal", "ldap_add_title", "ldap_add_x", "ldap_add_cancel", "ldap_add_submit", "ldap_add_status",
               "roleperm_dirty", "acctcol_hint_text") + tuple(
            f"acc_{k}_{n}" for k in ("tab", "panel") for n in ("signup", "users", "tabs", "policy"))
        for el_id in keep + new:
            self.assertIn(f'id="{el_id}"', self.html, f"콘솔 id {el_id} 누락")
        frag = ct._ATAB_ACCESS_HTML
        self.assertEqual(re.findall(r'style="[^"]*#[0-9a-fA-F]{3,6}', frag), [], "인라인 hex 색")
        self.assertNotRegex(frag, r"\son\w+=", "인라인 on* 처리기")
        self.assertNotIn("style=", frag, "인라인 style")
        self.assertIn('<dialog id="ldap_add_modal" class="ui-modal"', self.html)
        self.assertIn('id="ldap_new_pw" type="password"', frag)                  # 어깨너머 노출 방지
        m = re.search(r'<select id="ldap_new_role"[^>]*>(.*?)</select>', frag, re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("<option", m.group(1))                                   # JS 가 /admin/ldap/status.roles 로 채운다
        self.assertEqual(len(re.findall(r'role="tab"[^>]*data-acc-tab=', frag)), 4)
        self.assertEqual(len(re.findall(r'id="acc_panel_\w+" role="tabpanel"[^>]*hidden>', frag)), 3)
        for gone in ("surole_", "supw_", "usertab_row_", "usertab_status_"):
            self.assertNotIn(gone, self.html + self.js, f"없어진 id {gone}")

    def test_access_js_guards(self) -> None:
        # C2 · X1 — S1(공개 가입 폼 → 저장형 XSS) · S2c(인라인 처리기) · 브라우저 대화상자
        import re

        js = self.js
        code = re.sub(r"//[^\n]*", "", js)                                            # 주석의 "prompt() 대신" 은 제외
        self.assertIsNone(re.search(r"(?<![.\w])(confirm|prompt|alert)\(", code), "브라우저 confirm/prompt/alert")
        self.assertNotIn('onclick="', js)
        self.assertNotIn('onchange="', js)
        for exposed in ("window.handleSignupRequest", "window.loadLdapUsers", "window.ldapAddUser", "window.ldapDeleteUser",
                        "window.ldapResetPw", "window.ldapSetRole", "window.loadAccountViewRoles",
                        "window.loadAccountCollection", "window._onUserTabChange", "window._resetUserTabs"):
            self.assertNotIn(exposed, js)
        # 맨 삽입 금지 — 사용자 값은 escapeHtml(...) 로만 템플릿 문자열에 들어간다
        self.assertIsNone(re.search(
            r"\$\{(r|data)\.(name|email|reason|department|username|initial_password|created_at|role|backend)\}", js))
        a, b = js.index("// ── 권한 › 가입 요청"), js.index("async function ldapSetRole")
        part = js[a:b]
        self.assertIsNone(re.search(r"\$\{(u|d)\.(uid|cn|mail|role)\}", part), "LDAP 값 맨 삽입")
        self.assertIsNone(re.search(r"\$\{r\}", part))
        # 승인 모달 · 결과 모달의 값은 textContent (innerHTML 에 사용자 값 없음)
        self.assertIn("pre.textContent = String(data.initial_password", part)
        self.assertNotRegex(part, r"innerHTML\s*=\s*[^;]*\b(r|data|u)\.(name|email|reason|username|initial_password|uid)")
        # D2 — security 는 admin 역할을 고를 수 없다
        self.assertIn("_adminCurrentRole === 'admin' ? _SIGNUP_ROLES : _SIGNUP_ROLES.filter((x) => x !== 'admin')", part)
        # 승인 결과는 바깥 클릭 · Esc 로 닫히지 않는다(비밀번호를 다시 볼 수 없음)
        self.assertIn("dismissible: false", part)
        # B15 — 없는 탭이 역할표에 남지 않는다
        m = re.search(r"const _ADMIN_TAB_BY_ROLE = \{(.*?)\};", js, re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("'compliance'", m.group(1))
        self.assertNotIn("'triage'", m.group(1))


if __name__ == "__main__":
    unittest.main()
