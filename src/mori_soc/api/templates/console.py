"""어드민 콘솔 페이지 (render_query_console_html)."""
from html import escape as _html_escape

from mori_soc.api._ui_kit import icon_svg
from mori_soc.api.templates._common import *  # noqa: F401,F403
from mori_soc.api.templates._common import cached_i18n_script, cached_ui_kit_script_tag
from mori_soc.api.templates._shell import (
    account_html,
    bottom_nav_html,
    menu_item,
    refresh_button_html,
    sidebar_html,
    topbar_lead_html,
)
from mori_soc.api.templates.console_tabs import ADMIN_TABS_HTML

# 계정 메뉴 항목 (/admin) — 개발용 JSON 링크 3개는 '개발자 도구' 접이 하나로 (메뉴 길이 346 → 짧게)
_ADMIN_DOCS_ITEM = menu_item("admin.links.docs", "운영 문서 / 포털", icon="nav_external", href="__DOCS_PORTAL_URL__",
                             attrs=' target="_blank" rel="noreferrer"')
_ADMIN_ACCOUNT_ITEMS = (
    '<button id="query_guide" type="button" class="am-item ui-menu-item">' + icon_svg("nav_help")
    + '<span data-i18n="admin.actions.query_guide">Query Guide</span></button>'
    + '<div class="ui-menu-sep am-sep"></div>'
    + "__ADMIN_DOCS_ITEM__"
    + menu_item("admin.links.api", "API 문서 (Swagger)", icon="nav_book", href="/docs", attrs=' target="_blank" rel="noreferrer"')
    + '<details class="ui-fold am-fold"><summary class="ui-menu-item" data-i18n="admin.account.dev_tools">개발자 도구</summary>'
    + '<a class="am-item ui-menu-item sub" href="/health" target="_blank" rel="noreferrer">Health JSON</a>'
    + '<a class="am-item ui-menu-item sub" href="/dashboard/summary" target="_blank" rel="noreferrer">Dashboard JSON</a>'
    + '<a class="am-item ui-menu-item sub" href="/catalog" target="_blank" rel="noreferrer">Query Catalog JSON</a></details>'
)


def render_query_console_html(
    docs_url: str = DOCS_PORTAL_URL, theme: str = DEFAULT_THEME, show_admin: bool = True, show_accounts: bool = False,
    nlq_examples: list | None = None,
) -> str:
    payload_json = json.dumps(DEFAULT_UI_PAYLOAD, indent=2, ensure_ascii=False)
    default_payload_json = json.dumps(DEFAULT_UI_PAYLOAD, ensure_ascii=False)
    from mori_soc.services.intent_parser import guide_example_items
    guide_examples_json = json.dumps(nlq_examples if nlq_examples is not None else guide_example_items(None),
                                     ensure_ascii=False).replace("</", "<\\/")
    default_preferences_json = json.dumps(DEFAULT_USER_DASHBOARD_PREFERENCES, ensure_ascii=False)
    card_labels_json = json.dumps(USER_DASHBOARD_CARD_LABELS, ensure_ascii=False)
    section_labels_json = json.dumps(USER_DASHBOARD_SECTION_LABELS, ensure_ascii=False)
    asset_column_labels_json = json.dumps(USER_DASHBOARD_ASSET_COLUMN_LABELS, ensure_ascii=False)
    guide_labels_json = json.dumps(USER_DASHBOARD_GUIDE_LABELS, ensure_ascii=False)
    html = """<!doctype html>
<html lang="ko" data-theme="__THEME__">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title data-i18n-doctitle="admin.doctitle">MORI 관리자 콘솔</title>
  <link rel="stylesheet" href="/static/css/tokens.css" />
  <link rel="stylesheet" href="/static/css/components.css" />
  <link rel="stylesheet" href="/static/css/console.css" />
  <link rel="stylesheet" href="/static/css/shell.css" />
</head>
<body class="has-shell app-admin">
  __SHELL_SIDE__
  <div class="wrap">
    <header class="topbar">
      __SHELL_LEAD__
      <!-- 상단 바 한 벌(LNB · GNB 점검): 제목 옆 새로고침 아이콘(현황 탭에서만 — 제목 쪽이라 숨겨도 오른쪽이 밀리지 않음) ·
           오른쪽 [테마 색 점][계정 ▾]. 계정 단추 · 메뉴는 두 앱 같은 마크업(_shell.account_html), 역할 칩은 메뉴 머리 -->
      <div class="top-actions">
        __THEME_PICKER__
        __ACCOUNT__
      </div>
    </header>

    <main id="main_content" class="shell-main">
__ADMIN_TABS__    </main>
  </div>

  <!-- ── 어드민 하단 탭 바 (모바일 전용) — 왼쪽 메뉴와 같은 순서 · 아이콘 (_shell.bottom_nav_html) ── -->
  __BOTTOM_NAV__

  <!-- #redesign-georu 7단계 — 공용 모달(.ui-modal). ✕ 아이콘 · 바깥 클릭 닫기는 console.js 가 처음 열 때 붙인다.
       Phase B: 바닥 [닫기] (이력 상세 · 다른 읽기 창과 같은 모양) -->
  <dialog id="query_guide_modal" class="ui-modal" aria-labelledby="query_guide_title">
    <div class="m-head">
      <h2 id="query_guide_title" data-i18n="admin.s.dlg.nlq_guide_title">자연어 질의 가이드</h2>
      <form method="dialog"><button class="x" type="submit" id="query_guide_x" aria-label="닫기" data-i18n-title="ui.close" title="닫기"></button></form>
    </div>
    <div class="m-body">
      <p class="hint" id="query_guide_message"></p>  <!-- openGuideModal 이 채운다(data-i18n 없음 — 언어 전환 때 기본 글자로 되돌아가지 않게) -->
      <div class="guide-list" id="query_guide_list"></div>
    </div>
    <div class="m-foot"><form method="dialog"><button type="submit" class="ui-btn" data-i18n="ui.close">닫기</button></form></div>
  </dialog>

  <!-- 요약 카드 상세 — 오른쪽 슬라이드 패널(Phase B, 후보 §2-9). overview.js 가 id 로 찾고, 대시보드처럼 <dialog> 이면 옛 방식으로 연다.
       ↑/↓ 로 다음 카드. 제목은 패널 머리가 그린다(#overview_modal_title 은 글자 보관용 — 숨김) -->
  <aside data-panel="overview" id="overview_modal" data-panel-tab="overview" data-width="60%" data-dock="none"
         data-title-key="admin.s.dlg.overview_title" data-title="카드 상세">
    <span id="overview_modal_title" hidden></span>
    <p class="hint" id="overview_modal_copy" data-i18n="admin.s.dlg.overview_copy">선택한 카드의 상세 목록입니다.</p>
    <div id="overview_modal_body"></div>
    <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
  </aside>

  <!-- 도움말 서랍(MoriUI.help) — 탭마다 하나. 독 [도움말] 로 연다. '읽는 법' · 용어 접이를 본문에서 여기로 옮겼다(Phase B) -->
  <template data-help="overview">
    <h3 data-i18n="admin.help.ov.title">현황 읽는 법</h3>
    <p data-i18n="admin.help.ov.kpi">요약 카드를 누르면 오른쪽에 상세 목록이 열려요. ↑/↓ 로 다음 카드로 넘어가요.</p>
    <p data-i18n="admin.help.ov.diag">시스템 진단(오른쪽 독)은 데이터 현황과 수집기 상태예요. 수집기에 문제가 있으면 독 단추에 점이 찍혀요.</p>
    <h3 data-i18n="onboarding.gloss.title">용어 · 배지 뜻 (처음이면 열어보세요)</h3>
    <ul>
      <li data-i18n="onboarding.gloss.evidence">증적 층: MORI 는 도구를 대체하지 않고, 도구가 만든 신호를 인증 심사용 증적으로 남깁니다.</li>
      <li data-i18n="onboarding.gloss.maturity">성숙도: 실검증=라이브 API로 검증된 커넥터 · 부분(수신형)=고객 CI가 결과를 보냄 · 준비중=미검증.</li>
      <li data-i18n="onboarding.gloss.state">연결 상태: 연결됨=데이터 수집됨 · 설정됨=env 완료·수집 대기 · 수신 대기=push 대기 · 미설정=env 부족.</li>
      <li data-i18n="onboarding.gloss.provenance">provenance(출처): 어떤 레포·커밋·실행에서 나온 증적인지. OIDC 로 서명 검증되면 위조 불가.</li>
    </ul>
  </template>
  <template data-help="assets">
    <h3 data-i18n="admin.own.help_summary">읽는 법</h3>
    <p data-i18n-html="admin.dyn.scope_help">자산에 붙인 범위 태그별로 <b>모니터링(기술 신호)으로 수집되는 비율</b>이에요.</p>
    <p data-i18n="admin.help.own.actions">행의 [수정] 으로 담당자 · 분류를 고치고, ⋯ 메뉴에서 범위 태그를 붙이거나 자산 정보를 지워요.</p>
  </template>
  <template data-help="logs">
    <h3 data-i18n="admin.help.log.title">감사 로그 보는 법</h3>
    <p data-i18n="admin.help.log.row">행을 누르면 오른쪽에 전문이 열려요. 패널 머리에서 ↑/↓ 로 이전 · 다음 기록을 차례로 봐요(쪽 끝에서는 다음 쪽으로).</p>
    <p data-i18n="admin.help.log.filter">검색어 · 분류 · 기간을 바꾸면 바로 다시 찾아요. 서버는 최근 1,000건까지만 돌려줘요.</p>
  </template>

  <script>
    window.__MORI_ADMIN__ = {
      defaultPayload: __DEFAULT_PAYLOAD_JSON__,
      guideExamples: __GUIDE_EXAMPLES__,
      defaultUserDashboardPreferences: __USER_DASHBOARD_PREFS_JSON__,
      userDashboardCardLabels: __CARD_LABELS_JSON__,
      userDashboardSectionLabels: __SECTION_LABELS_JSON__,
      userDashboardAssetColumnLabels: __ASSET_COLUMN_LABELS_JSON__,
      userDashboardGuideLabels: __GUIDE_LABELS_JSON__,
      docsUrl: "__DOCS_PORTAL_URL__"
    };
  </script>
  __UI_KIT__
  <!-- i18n 런타임은 페이지 스크립트보다 먼저 — window.t · window.lang 을 모듈 맨 위에서 바로 쓴다 (applyI18n 은 DOMContentLoaded 까지 미룸) -->
  __I18N_SCRIPT__
  <script src="/static/js/theme.js"></script>
  <script src="/static/js/ui-kit.js"></script>
  <script src="/static/js/overview.js"></script>
  <script src="/static/js/markdown.js"></script>
  <script src="/static/js/console.js"></script>
  <script src="/static/js/shell.js"></script>
</body>
</html>"""
    return with_asset_versions(
        html.replace("__ADMIN_TABS__", ADMIN_TABS_HTML)
        .replace("__THEME__", normalize_theme(theme))
        .replace("__THEME_PICKER__", theme_picker_html(theme))
        .replace("__UI_KIT__", cached_ui_kit_script_tag())
        .replace("__SHELL_SIDE__", sidebar_html("admin", show_admin=show_admin, show_accounts=show_accounts))
        .replace("__SHELL_LEAD__", topbar_lead_html("admin.tab.overview", "현황", refresh_button_html("admin.actions.refresh", scope="overview")))
        # 문서 포털 URL 이 비면(운영 미설정) 메뉴 항목을 숨긴다(B15)
        .replace("__ACCOUNT__", account_html("admin", _ADMIN_ACCOUNT_ITEMS.replace("__ADMIN_DOCS_ITEM__", _ADMIN_DOCS_ITEM if docs_url else ""), "__I18N_TOGGLE__"))
        .replace("__BOTTOM_NAV__", bottom_nav_html("admin"))
        .replace("__PAYLOAD_JSON__", payload_json)
        .replace("__DEFAULT_PAYLOAD_JSON__", default_payload_json)
        .replace("__GUIDE_EXAMPLES__", guide_examples_json)
        # docs_url 은 관리자가 저장하는 값 — JS 문자열 자리는 JSON 으로, 나머지(href · value 속성)는 HTML escape
        .replace('docsUrl: "__DOCS_PORTAL_URL__"', "docsUrl: " + json.dumps(docs_url).replace("<", "\\u003c"))
        .replace("__DOCS_PORTAL_URL__", _html_escape(docs_url, quote=True))
        .replace("__USER_DASHBOARD_PREFS_JSON__", default_preferences_json)
        .replace("__CARD_LABELS_JSON__", card_labels_json)
        .replace("__SECTION_LABELS_JSON__", section_labels_json)
        .replace("__ASSET_COLUMN_LABELS_JSON__", asset_column_labels_json)
        .replace("__GUIDE_LABELS_JSON__", guide_labels_json)
        .replace("__I18N_TOGGLE__", _i18n_toggle_html(fixed=False))
        .replace("__I18N_SCRIPT__", cached_i18n_script("admin"))
    )


