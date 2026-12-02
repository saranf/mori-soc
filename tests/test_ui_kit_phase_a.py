"""공용 부품 2차 (Phase A — docs/redesign-georu-plan.md "공용 부품 API — 2차") 정적 점검.

① ui-kit.js 가 panel · dock · help · menu · range 를 내보내고, empty 아이콘 4종 · 표 카드 옵션이 있다
② components.css / tokens.css 에 새 부품이 있고 새 블록에 hex 가 없다(토큰만), ink 테마는 초점 · 활성 면을 따로 둔다
③ /ui · /admin 의 계정 단추 · 메뉴 · 하단 탭 · 건너뛰기 링크가 같은 한 벌이다 (LNB · GNB 점검)
④ 로그인 · 가입 · 오류 쪽이 앱과 같은 .ui-alert · .ui-logo-mark 를 쓴다 (R8)
⑤ /design/components 는 다국어 · 인라인 style 없음 · ?ctx=ui|admin 으로 실제 쪽 CSS 를 싣는다 (R10)
"""
from __future__ import annotations

import pathlib
import re
import unittest

from mori_soc.api import i18n
from mori_soc.api._shell_data import ADMIN_TABS, UI_TABS
from mori_soc.api._ui_kit import ICONS, UI_TEXT
from mori_soc.api.templates import render_query_console_html, render_user_dashboard_html
from mori_soc.api.templates.auth_pages import (
    render_login_html,
    render_signup_request_html,
)
from mori_soc.api.templates.design_preview import (
    DESIGN_I18N,
    render_design_preview_html,
)
from mori_soc.api.templates.error_pages import render_error_html

_STATIC = pathlib.Path(i18n.__file__).parent / "static"
_KOREAN = re.compile(r"[가-힣]")


def _read(rel: str) -> str:
    return (_STATIC / rel).read_text(encoding="utf-8")


class UiKitJsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.js = _read("js/ui-kit.js")

    def test_exports(self) -> None:
        for s in ("range: range", "menu: menu", "panel: panel", "dock: dock", "help: help"):
            self.assertIn(s, self.js)
        # 패널 API 이름 (페이지 에이전트가 쓰는 표면)
        for name in ("open: panelOpen", "close: panelClose", "toggle: panelToggle", "isOpen:", "current:", "title:", "setNav: setNav",
                     "guard:", "on:", "mark:", "unmark:", "define: define", "setup:", "beforeLeave: beforeLeave", "body:"):
            self.assertIn(name, self.js, name)
        for name in ("render: dockRender", "setSlot:", "removeSlot:", "currentTab: currentTab"):
            self.assertIn(name, self.js, name)

    def test_panel_behaviour_hooks(self) -> None:
        # 모달 위에서는 열지 않음 · 모달이 열려 있으면 키 양보 · 폭 기억 키 · 이벤트 · inert · aria
        self.assertIn("document.querySelector('dialog[open]')", self.js)
        self.assertIn("'mori.panel.' + appKey()", self.js)
        self.assertIn("new CustomEvent('open'", self.js)
        self.assertIn("new CustomEvent('close'", self.js)
        self.assertIn("el.inert = true", self.js)
        self.assertIn("setAttribute('aria-modal', 'true')", self.js)
        self.assertIn("role', 'separator'", self.js)
        # localStorage 는 try/catch 로만
        for m in re.finditer(r"localStorage\.(getItem|setItem|removeItem)", self.js):
            line = self.js[self.js.rfind("\n", 0, m.start()):self.js.find("\n", m.end())]
            self.assertIn("try", line, line.strip())

    def test_empty_icons_and_table_cards(self) -> None:
        self.assertIn("inbox: 'data_inbox', plug: 'infra_plug', check: 'status_success', search: 'action_search'", self.js)
        for name in ("data_inbox", "infra_plug", "nav_help", "nav_chevron-up", "nav_chevron-down", "action_logout", "people_user"):
            self.assertIn(name, ICONS)
        self.assertIn("opts.mobile === 'cards'", self.js)
        for cls in ("c-primary", "c-secondary", "c-action", "c-meta", "c-hide"):
            self.assertIn(cls, self.js)

    def test_new_text_keys_both_pages(self) -> None:
        keys = [k for k in UI_TEXT if k.startswith(("ui.panel.", "ui.dock.", "ui.help", "ui.range.", "ui.nlq", "ui.table."))]
        self.assertGreaterEqual(len(keys), 10)
        for d in (i18n._DASHBOARD_I18N, i18n._ADMIN_I18N):
            for k in keys:
                self.assertIn(k, d["ko"]); self.assertIn(k, d["en"])
                self.assertNotRegex(d["en"][k], _KOREAN, k)
        for k in ("shell.skip", "shell.tabbar_aria", "shell.role.admin", "shell.role.helpdesk"):
            self.assertIn(k, i18n._DASHBOARD_I18N["en"]); self.assertIn(k, i18n._ADMIN_I18N["en"])

    def test_page_scripts_no_duplicate_account_menu(self) -> None:
        # 계정 메뉴 여닫기는 shell.js 한 곳 (dashboard.js ~5875 · console.js ~1260 중복 삭제)
        for name in ("js/dashboard.js", "js/console.js"):
            src = _read(name)
            self.assertNotIn("window.toggleAccountMenu = function", src, name)
            self.assertIn("MoriShell.setAccount(", src, name)
        shell = _read("js/shell.js")
        self.assertIn("window.MoriUI.menu(acctBtn, acctMenu", shell)
        self.assertIn("beforeLeave(", shell)
        self.assertIn("U.dock.render()", shell)


class CssTest(unittest.TestCase):
    def test_components_phase_a_block(self) -> None:
        comp = _read("css/components.css")
        for sel in (".ui-panel {", ".ui-panel-dim", ".ui-dock {", ".ui-dock-btn", ".ui-range", ".ui-logo-mark", ".ui-table.cards",
                    "details.ui-fold.block", ".ui-folds", ".ui-btn.icon", ".ui-btn.subtle", ".ui-empty.i-check"):
            self.assertIn(sel, comp, sel)
        block = comp[comp.index("공용 부품 2차 (Phase A"):]
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", block), [], "Phase A 블록에 hex")
        self.assertIn("left: var(--shell-w, 0px)", block)   # 딤은 LNB 오른쪽부터 (접힘을 따라감)
        self.assertIn("prefers-reduced-motion", block)
        # 접이 셰브런 16px 한 벌
        self.assertIn("width: 16px; height: 16px; background: currentColor", comp)

    def test_tokens_ink_focus_menu_lang(self) -> None:
        tok = _read("css/tokens.css")
        ink = tok[tok.index(':root[data-theme="ink"]'):]
        ink = ink[:ink.index("}")]
        self.assertIn("--gr-focus: var(--gr-info)", ink)
        self.assertIn("--nav-active-bg", ink)
        self.assertIn("--nav-hover-bg: var(--gr-surface)", ink)
        self.assertIn(".ui-menu {", tok)
        self.assertIn("min-width: 232px", tok)
        lang = tok[tok.index(".lang-toggle {"):]
        self.assertIn("border: 1px solid var(--gr-line)", lang[:lang.index("}")])
        self.assertIn(":focus-visible", tok)
        self.assertIn(".ui-skip", tok)

    def test_shell_css_grid(self) -> None:
        sh = _read("css/shell.css")
        self.assertIn("height: var(--ctl-h); margin: 0; padding: 0 12px", sh)     # 메뉴 항목 = --ctl-h (터치 44)
        self.assertIn("box-shadow: inset 3px 0 0 var(--gr-primary)", sh)         # 활성 막대는 면 안쪽
        self.assertIn("box-shadow: inset 0 -1px 0 var(--gr-line)", sh)           # 반픽셀 없는 상단 바 아래선
        self.assertIn("line-height: 28px", sh)                                   # 제목 높이 고정
        self.assertNotIn("::before { content: \"\"; position: absolute; left: -12px", sh)
        self.assertIn("--shell-top: 64px", sh)


class ShellMarkupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.ui = render_user_dashboard_html(show_admin=True, show_accounts=True)
        self.admin = render_query_console_html(show_accounts=True)

    def _acct(self, html: str) -> str:
        a = html.index('<div class="account-wrap">')
        return html[a:html.index("</div>\n        </div>", a)]

    def test_same_account_button(self) -> None:
        for name, html, name_id in (("ui", self.ui, "ui_user_badge"), ("admin", self.admin, "admin_user_badge")):
            acct = self._acct(html)
            for s in ('id="account_btn"', 'aria-expanded="false"', 'aria-controls="account_menu"', 'class="acct-avatar"',
                      f'class="acct-name" id="{name_id}"', "acct-caret", 'id="account_menu" class="acct-menu ui-menu" hidden',
                      'id="acct_menu_role"', 'class="logout-btn ui-menu-item"'):
                self.assertIn(s, acct, f"{name}: {s}")
            self.assertNotIn("style=", acct, name)
            self.assertNotIn("toggleAccountMenu", acct, name)
        self.assertNotIn('class="top-user"', self.admin)
        self.assertNotIn('id="ui_admin_console_link"', self.ui)   # 관리 콘솔은 왼쪽 메뉴가 맡는다

    def test_topbar_and_skip(self) -> None:
        for name, html in (("ui", self.ui), ("admin", self.admin)):
            self.assertIn('<a class="ui-skip" href="#main_content"', html, name)
            self.assertIn('<main id="main_content"', html, name)
            self.assertIn('id="shell_close"', html, name)
            # 새로고침은 제목 옆 아이콘(오른쪽 동작 묶음 밖)
            lead = html[html.index('id="shell_title"'):html.index('<div class="top-actions">')]
            self.assertIn('id="refresh_dashboard"', lead, name)
            self.assertIn('class="ui-btn icon ghost shell-refresh"', lead, name)
        self.assertIn('data-tab-scope="overview"', self.admin)
        self.assertIn('href="/admin"', self.admin[self.admin.index('class="shell-brand"') - 40:self.admin.index('class="shell-brand"') + 80])
        # 1280px 이하 · 쿠키 없음 → 접힌 메뉴로 시작
        self.assertIn("(min-width: 901px) and (max-width: 1280px)", self.ui)

    def test_bottom_nav_order_and_icons(self) -> None:
        for html, tabs, attr, nav in ((self.ui, UI_TABS, "data-tab", 'id="bottom_nav"'), (self.admin, ADMIN_TABS, "data-atab", 'id="admin_bottom_nav"')):
            a = html.index(nav)
            seg = html[a:html.index("</nav>", a)]
            order = re.findall(attr + r'="(\w+)"', seg)
            self.assertEqual(order, [t[0] for t in tabs if t[0] != "accounts"])
            self.assertEqual(seg.count('class="bn-ico"'), len(order))
            self.assertIn('aria-current="page"', seg)

    def test_theme_picker_menu(self) -> None:
        self.assertIn('class="tp-pop ui-menu" id="theme_pop" role="menu"', self.ui)
        self.assertIn('class="ui-sr-only" data-i18n="theme.button"', self.ui)
        self.assertEqual(i18n._DASHBOARD_I18N["ko"]["theme.blue"], "파랑 (기본)")


class AuthErrorPagesTest(unittest.TestCase):
    def test_login(self) -> None:
        html = render_login_html(error="잘못된 비밀번호")
        self.assertIn('class="ui-alert t-danger" id="login_error" role="alert"', html)
        self.assertIn('id="login_error_text">잘못된 비밀번호<', html)
        self.assertNotIn('class="alert err"', html)
        self.assertRegex(html, r"/static/css/components\.css")
        self.assertEqual(html.count('class="ui-logo-mark lg"'), 2)   # 왼쪽 패널 + 좁은 화면 폼 위
        self.assertIn('placeholder="예: hong.gildong"', html)
        self.assertNotIn('placeholder="admin"', html)
        self.assertIn(' hidden', render_login_html()[render_login_html().index('id="login_error"'):][:40])

    def test_signup(self) -> None:
        html = render_signup_request_html()
        self.assertEqual(html.count('data-i18n="signup.required"'), 2)
        self.assertEqual(html.count('aria-required="true"'), 2)
        self.assertIn("submitBtn.disabled = true", html)
        self.assertIn("bad[0].focus()", html)
        self.assertIn("setAttribute('aria-invalid'", html)

    def test_error_page(self) -> None:
        html = render_error_html(404, path="/x")
        self.assertIn('<a class="ef-brand" href="/ui"><span class="ui-logo-mark md"', html)
        self.assertRegex(html, r"/static/css/components\.css")
        self.assertIn("word-break: keep-all", _read("css/error.css"))


class DesignPreviewTest(unittest.TestCase):
    def test_i18n_parity_and_english(self) -> None:
        ko, en = DESIGN_I18N["ko"], DESIGN_I18N["en"]
        self.assertEqual(set(ko), set(en))
        self.assertEqual([k for k, v in en.items() if k.startswith("design.") and _KOREAN.search(v)], [])

    def test_no_inline_style_and_main(self) -> None:
        html = render_design_preview_html()
        body = html[html.index("<body"):]
        styles = re.findall(r'\sstyle="([^"]*)"', body)
        self.assertTrue(all(s.startswith("background:#") for s in styles), styles)   # 테마 견본 점만
        self.assertNotIn("left:-9999px", body)
        self.assertIn('<main id="main_content"', body)
        for s in ('data-panel="demo_detail"', 'data-panel="demo_edit"', "data-panel-foot", '<template data-help="*">', "U.dock.setSlot('nlq'",
                  "mobile: 'cards'", "U.range(", 'class="ui-fold block"', "{ icon: 'plug' }", 'class="ui-logo-mark lg"'):
            self.assertIn(s, body, s)

    def test_context_css(self) -> None:
        plain = render_design_preview_html()
        self.assertNotRegex(plain, r"/static/css/(dashboard|console)\.css")
        self.assertRegex(render_design_preview_html(ctx="ui"), r"/static/css/dashboard\.css")
        self.assertRegex(render_design_preview_html(ctx="admin"), r"/static/css/console\.css")
        self.assertIn('class="dp-body app-admin"', render_design_preview_html(ctx="admin"))
        evil = render_design_preview_html(ctx='"><script>alert(1)</script>')
        self.assertNotIn("<script>alert(1)", evil)
        self.assertNotRegex(evil, r"/static/css/(dashboard|console)\.css")


if __name__ == "__main__":
    unittest.main()
