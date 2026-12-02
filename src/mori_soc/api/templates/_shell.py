"""앱 셸 — 왼쪽 메뉴 + 상단 바 (docs/redesign-georu-plan.md 3.5단계, georu-design '앱 셸' 기준).

사용자 대시보드(/ui)와 관리자 콘솔(/admin)이 같은 왼쪽 메뉴를 쓴다.
  - 자기 화면의 탭은 기존 nav 요소(#main_tabs_nav · #admin_tabs_nav, .tabs-nav)를 그대로 옮겨 온 것이다
    → 역할별 숨김(.tabs-nav [data-tab]) · 해시 딥링크 · 드래그 정렬 · switchTab 동기화가 그대로 동작한다.
  - 다른 앱 화면은 링크 묶음(/admin#access · /ui#triage). /ui 의 '관리 콘솔' 묶음은 지금처럼 admin 에게만 보인다
    (dashboard.js 가 #ui_admin_console_link 와 함께 켬).
  - 좁은 화면(≤900px)에서는 왼쪽 메뉴가 서랍(☰)이 되고, 하단 탭 바(≤768px)는 메뉴와 같은 순서 · 아이콘. 동작은 static/js/shell.js.
  - 상단 바 한 벌(LNB · GNB 점검): 제목 옆 새로고침 아이콘 · 오른쪽은 [문서 링크(옅게)][테마 색 점][계정 ▾].
    계정 단추는 두 앱이 같은 마크업(account_html) — 아바타 · 이름 · ▾, 역할 칩은 메뉴 머리. 메뉴 동작은 shell.js(MoriUI.menu).
"""
from __future__ import annotations

from html import escape

from mori_soc.api._shell_data import (  # noqa: F401 — SHELL_I18N 재노출
    ADMIN_TABS,
    SHELL_I18N,
    UI_TABS,
)
from mori_soc.api._ui_kit import icon_svg
from mori_soc.version import __version__


def _own_buttons(app: str, show_accounts: bool = False) -> str:
    tabs = UI_TABS if app == "ui" else ADMIN_TABS
    attr, fn = ("data-tab", "switchTab") if app == "ui" else ("data-atab", "switchAdminTab")
    out = []
    for i, (tab, key, ko, icon) in enumerate(tabs):
        extra = (' id="tab_btn_accounts"' + ('' if show_accounts else ' style="display:none"')) if (app == "ui" and tab == "accounts") else ""
        active = ' class="active" aria-current="page"' if i == 0 else ""
        out.append(
            f'<button type="button"{active} {attr}="{tab}" onclick="{fn}(\'{tab}\')"{extra}>'
            f'<span class="sn-ico">{icon_svg(icon)}</span><span class="sn-label" data-i18n="{key}">{escape(ko, quote=False)}</span></button>'
        )
    return "".join(out)


def _other_links(app: str, show_accounts: bool = False) -> str:
    tabs, base, prefix = (ADMIN_TABS, "/admin", "admin") if app == "ui" else (UI_TABS, "/ui", "ui")
    return "".join(
        f'<a href="{base}#{tab}" data-shell-link="{prefix}:{tab}">'
        f'<span class="sn-ico">{icon_svg(icon)}</span><span class="sn-label" data-i18n="shell.nav.{prefix}.{tab}">{escape(ko, quote=False)}</span></a>'
        for tab, _key, ko, icon in tabs
        if not (prefix == "ui" and tab == "accounts" and not show_accounts)  # 계정 탭은 '계정 열람 역할'만
    )


def _shell_foot() -> str:
    """메뉴 바닥 줄 — 펼침: 'MORI SOC 0.6.0 · API 문서', 접힘: 같은 높이에 API 문서 아이콘만(접기 단추가 제자리에 있게)."""
    return (f'<div class="shell-foot"><span class="sf-ver">MORI SOC {escape(__version__)}</span>'
            f'<a href="/docs" target="_blank" rel="noreferrer" class="sf-api" title="API 문서" data-i18n-title="auth.foot.api">'
            f'<span class="sn-ico">{icon_svg("nav_book")}</span><span class="sn-label" data-i18n="auth.foot.api">API 문서</span></a></div>')


def sidebar_html(app: str, show_admin: bool = False, show_accounts: bool = False) -> str:
    """왼쪽 메뉴. app = 'ui'(사용자 대시보드) | 'admin'(관리자 콘솔).

    두 화면에서 **메뉴 순서 · 위치가 같다** — 위 '사용자 대시보드', 아래 '관리 콘솔'.
    (예전엔 콘솔에서 묶음 순서가 뒤집혀, 다른 앱으로 넘어갈 때마다 항목 위치가 바뀌었다.)
    자기 화면 묶음은 탭 단추(기존 nav 요소), 다른 화면 묶음은 링크.
    show_admin: /ui 에서 '관리 콘솔' 묶음을 처음부터 보일지(서버가 세션 역할로 판단 — 늦게 나타나 밀리는 현상 방지).
    show_accounts: '계정' 탭을 처음부터 보일지(계정 열람 역할) — 두 화면에서 항목 위치를 같게.
    맨 앞에 '본문으로 건너뛰기' 링크(#main_content)를 둔다 — body 첫 요소가 이 함수의 출력이다.
    """
    ui_title = '<div class="shell-sec" id="shell_sec_ui" data-i18n="shell.section.user_dashboard">사용자 대시보드</div>'
    admin_title = '<div class="shell-sec" id="shell_sec_admin" data-i18n="shell.section.admin">관리 콘솔</div>'
    if app == "ui":
        ui_group = (f'<div class="shell-group">{ui_title}<nav class="tabs-nav shell-nav" id="main_tabs_nav" aria-labelledby="shell_sec_ui">'
                    f'{_own_buttons("ui", show_accounts)}</nav></div>')
        hidden = "" if show_admin else " hidden"   # admin 이 아니면 숨김 — dashboard.js 가 /auth/me 로 한 번 더 맞춤
        admin_group = (f'<div class="shell-other" id="shell_other"{hidden}>{admin_title}'
                       f'<nav class="shell-nav shell-nav-links" aria-labelledby="shell_sec_admin">{_other_links("ui")}</nav></div>')
        sub = ("shell.brand_sub.ui", "보안 운영 대시보드")
        body = f'{ui_group}{admin_group}'
    else:
        ui_group = (f'<div class="shell-other-top" id="shell_other">{ui_title}'
                    f'<nav class="shell-nav shell-nav-links" aria-labelledby="shell_sec_ui">{_other_links("admin", show_accounts)}</nav></div>')
        admin_group = (f'<div class="shell-group">{admin_title}<nav class="tabs-nav shell-nav" id="admin_tabs_nav" '
                       f'aria-labelledby="shell_sec_admin">{_own_buttons("admin")}</nav></div>')
        sub = ("shell.brand_sub.admin", "관리자 콘솔")
        body = f'{ui_group}{admin_group}'
    home = "/ui" if app == "ui" else "/admin"   # 브랜드 링크 = 지금 앱 홈
    # 접은 메뉴(쿠키 mori_nav=mini)는 첫 그리기 전에 적용 — 펼친 채 보였다가 접히는 깜빡임 방지.
    # 쿠키가 없으면(사용자가 고른 적 없음) 1280px 이하 데스크톱은 접힌 메뉴로 시작 (1024 에서 본문 736px 문제)
    pre = ("<script>(function(){var c=document.cookie;"
           "if(/(?:^|; )mori_nav=mini(?:;|$)/.test(c)||(!/(?:^|; )mori_nav=/.test(c)&&window.matchMedia&&"
           "window.matchMedia('(min-width: 901px) and (max-width: 1280px)').matches))"
           "document.documentElement.classList.add('shell-mini');})();</script>")
    skip = '<a class="ui-skip" href="#main_content" data-i18n="shell.skip">본문으로 건너뛰기</a>'
    return pre + skip + f"""<aside class="shell-side" id="shell_side" aria-label="메뉴">
    <div class="shell-head">
      <a class="shell-brand" href="{home}">
        <span class="shell-mark ui-logo-mark sm" aria-hidden="true">M</span>
        <span class="shell-name"><b>MORI</b><span data-i18n="{sub[0]}">{sub[1]}</span></span>
      </a>
      <button type="button" class="shell-close" id="shell_close" aria-label="메뉴 닫기" data-i18n-aria="shell.menu_close" title="메뉴 닫기" data-i18n-title="shell.menu_close">{icon_svg("nav_close")}</button>
    </div>
    <div class="shell-scroll" id="shell_scroll">{body}</div>
    <button type="button" class="shell-collapse" id="shell_mini_btn" aria-pressed="false">
      <span class="sn-ico">{icon_svg("nav_chevron-right")}</span><span class="sn-label" data-i18n="shell.collapse">메뉴 접기</span>
    </button>
    {_shell_foot()}
  </aside>
  <div class="shell-backdrop" id="shell_backdrop" hidden></div>
  <div class="shell-tip" id="shell_tip" role="tooltip" hidden></div>"""


def refresh_button_html(i18n_key: str, ko: str = "새로고침", scope: str = "") -> str:
    """상단 바 새로고침 = 제목 옆 40×40 아이콘 단추(이름은 aria-label · 툴팁). id 는 두 앱 JS 가 그대로 쓴다.

    scope 가 있으면 그 화면에서만 보인다(data-tab-scope, shell.js) — 제목 쪽에 있으므로 숨겨도 오른쪽 단추들이 밀리지 않는다.
    """
    sc = f' data-tab-scope="{scope}"' if scope else ""
    return (f'<button id="refresh_dashboard" type="button" class="ui-btn icon ghost shell-refresh"{sc} aria-label="{ko}" title="{ko}" '
            f'data-i18n-aria="{i18n_key}" data-i18n-title="{i18n_key}">{icon_svg("action_refresh")}</button>')


def topbar_lead_html(title_key: str, title: str, refresh: str = "") -> str:
    """상단 바 왼쪽: ☰(좁은 화면) + 지금 화면 이름 + (새로고침 아이콘). 화면 이름은 shell.js 가 탭 전환 때 바꾼다."""
    return (
        '<button type="button" class="shell-burger" id="shell_burger" aria-controls="shell_side" aria-expanded="false" '
        f'aria-label="메뉴 열기" data-i18n-title="shell.menu" title="메뉴 열기">{icon_svg("nav_menu")}</button>'
        f'<h1 class="shell-title" id="shell_title" data-i18n="{title_key}">{escape(title, quote=False)}</h1>'
        f'{refresh}'
    )


def docs_link_html(href: str, i18n_key: str, ko: str = "운영 문서 / 포털") -> str:
    """상단 바 문서 링크 — 테두리 없는 옅은 링크 + ↗ (단추 무게를 낮춤, georu 상단 바 단계)."""
    return (f'<a class="ui-btn subtle portal-link" href="{href}" target="_blank" rel="noreferrer">'
            f'<span data-i18n="{i18n_key}">{ko}</span>{icon_svg("nav_external")}</a>')


def menu_item(label_key: str, ko: str, *, icon: str = "", href: str = "", attrs: str = "", cls: str = "") -> str:
    """계정 메뉴 항목 한 줄 (.ui-menu-item) — 글자는 안쪽 span 의 data-i18n (아이콘이 언어 전환에 지워지지 않게)."""
    ico = icon_svg(icon) if icon else ""
    klass = f"am-item ui-menu-item{(' ' + cls) if cls else ''}"
    inner = f'{ico}<span data-i18n="{label_key}">{escape(ko, quote=False)}</span>'
    if href:
        return f'<a class="{klass}" href="{href}"{attrs}>{inner}</a>'
    return f'<button type="button" class="{klass}"{attrs}>{inner}</button>'


def account_html(app: str, items: str, lang_toggle: str) -> str:
    """계정 단추 + 메뉴 — /ui · /admin 같은 마크업. [아바타][이름][▾], 메뉴 머리 = 이름 · 역할 칩 · 부서.

    이름 칸 id 는 앱마다 그대로(대시보드 ui_user_badge · 콘솔 admin_user_badge — JS · 점검 스크립트가 씀).
    채우기는 MoriShell.setAccount({username, role, displayName, department}) (shell.js).
    """
    name_id, title_key, lang_key, logout_key = (
        ("ui_user_badge", "dash.account.title", "dash.account.language", "dash.actions.logout") if app == "ui"
        else ("admin_user_badge", "admin.actions.account", "admin.account.language", "admin.actions.logout"))
    return f"""<div class="account-wrap">
          <button id="account_btn" type="button" class="ui-btn acct-btn" aria-expanded="false" aria-controls="account_menu">
            <span class="acct-avatar" id="acct_avatar" aria-hidden="true">{icon_svg("people_user")}</span><span class="acct-name" id="{name_id}" data-i18n="{title_key}">계정</span>{icon_svg("nav_chevron-down", "acct-caret")}
          </button>
          <div id="account_menu" class="acct-menu ui-menu" hidden>
            <div class="am-head"><span class="acct-avatar lg" id="acct_menu_avatar" aria-hidden="true">{icon_svg("people_user")}</span>
              <div class="am-who"><b id="acct_menu_name" data-i18n="{title_key}">계정</b><span class="am-meta"><span class="ui-chip" id="acct_menu_role" hidden></span><span id="acct_menu_dept"></span></span></div></div>
            <div class="ui-menu-sep am-sep"></div>
            {items}
            <div class="ui-menu-sep am-sep"></div>
            <div class="ui-menu-title am-label" data-i18n="{lang_key}">언어 / Language</div>
            {lang_toggle}
            <div class="ui-menu-sep am-sep"></div>
            <a href="/auth/logout" class="logout-btn ui-menu-item">{icon_svg("action_logout")}<span data-i18n="{logout_key}">로그아웃</span></a>
          </div>
        </div>"""


def bottom_nav_html(app: str) -> str:
    """하단 탭 바(≤768px) — 왼쪽 메뉴와 같은 순서 · 아이콘(UI_TABS · ADMIN_TABS). '계정' 탭은 뺀다(열람 역할 전용 · 자리 부족).

    id · data-tab/data-atab · i18n 키(dash.bn.* · admin.s.bn.*)는 그대로 — 역할별 숨김 · switchTab 동기화가 그대로 동작한다.
    """
    if app == "ui":
        tabs, nav_id, attr, fn, cls, prefix = UI_TABS, "bottom_nav", "data-tab", "switchTab", "bottom-nav", "dash.bn"
    else:
        tabs, nav_id, attr, fn, cls, prefix = ADMIN_TABS, "admin_bottom_nav", "data-atab", "switchAdminTab", "admin-bottom-nav", "admin.s.bn"
    btns = []
    for i, (tab, _key, ko, icon) in enumerate(t for t in tabs if t[0] != "accounts"):
        active = ' class="active" aria-current="page"' if i == 0 else ""
        btns.append(f'<button type="button"{active} {attr}="{tab}" onclick="{fn}(\'{tab}\')">'
                    f'<span class="bn-ico">{icon_svg(icon)}</span><span class="bn-label" data-i18n="{prefix}.{tab}">{escape(ko, quote=False)}</span></button>')
    return (f'<nav class="{cls}" id="{nav_id}" aria-label="빠른 이동" data-i18n-aria="shell.tabbar_aria">'
            + "".join(btns) + "</nav>")
