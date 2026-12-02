"""가이드·기준 화면 탭 HTML 조각.

dashboard_tabs.py 에서 화면 단위로 분리. 순수 문자열 상수 하나만 보유.
#redesign-georu 4단계: 인라인 style · hex 제거 — 모양은 .ui-tabs · .ui-prose(components.css) + .guide-*(dashboard.css).
"""

_TAB_GUIDES_HTML = """    <!-- ── Tab: 가이드·기준 ── #redesign-georu 4단계: 왼쪽 목록(.ui-tabs.vertical, 모바일은 가로) + 문서(.ui-prose) -->
    <div class=\"tab-panel\" id=\"tab_guides\">
      <div class=\"guide-layout\">
        <span id=\"guide_nav_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.guide.nav_aria\">가이드 목록</span>
        <div id=\"guide_sub_tabs\" class=\"ui-tabs vertical\" role=\"tablist\" aria-labelledby=\"guide_nav_lbl\" aria-orientation=\"vertical\"></div>
        <section class=\"card guide-doc\" id=\"guide_panel\" role=\"tabpanel\" tabindex=\"0\">
          <header class=\"guide-doc-head\">
            <h2 id=\"guide_content_title\"></h2>
            <span id=\"guide_updated_at\" class=\"guide-doc-meta\"></span>
          </header>
          <div id=\"guide_notice\"></div>
          <article id=\"guide_content_body\" class=\"ui-prose\" aria-live=\"polite\"></article>
        </section>
      </div>
    </div>
"""
