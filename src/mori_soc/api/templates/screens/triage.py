"""알림 분류 화면 탭 HTML 조각.

dashboard_tabs.py 에서 화면 단위로 분리. 순수 문자열 상수 하나만 보유.
#redesign-georu 2단계: 공용 부품(static/css/components.css · js/ui-kit.js)으로 다시 짠 첫 화면.
  상태 KPI(눌러서 거르기) → 툴바(검색 · 새로고침 · 자동 갱신) → 공용 표(상태 · 심각도 배지, 소스 칩, 페이지 넘김).
  그리는 쪽: dashboard.js 의 loadTriage · renderTriage · openTriageModal.
"""

_TAB_TRIAGE_HTML = """    <!-- ── Tab: 알림 분류 (Alert Triage) ──────────────────────────────── -->
    <div class=\"tab-panel\" id=\"tab_triage\">
      <section class=\"card\">
        <h2 data-i18n=\"dash.card.triage\">알림 분류</h2>
        <div class=\"subtext\" data-i18n=\"dash.card.triage.sub\">최근 24시간 경보예요. 상태를 눌러 처리하세요.</div>
        <!-- 늘 펼쳐 두던 청록 안내 띠(#triage_help)는 도움말 서랍으로 (screens/help.py — 상태 낱말도 화면과 같게) -->
        <!-- 상태별 집계 = 거르기 단추 (loadTriage 가 실데이터로 채움) -->
        <span id=\"triage_filter_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.triage.filter_aria\">상태별 거르기</span>
        <div class=\"ui-kpis triage-kpis\" id=\"triage_summary\" role=\"group\" aria-labelledby=\"triage_filter_lbl\"></div>
        <div class=\"ui-toolbar\">
          <label class=\"search grow\"><span id=\"triage_search_icon\" aria-hidden=\"true\"></span>
            <span class=\"ui-sr-only\" data-i18n=\"ui.search\">검색</span>
            <input id=\"triage_search\" type=\"search\" placeholder=\"호스트 · 메시지 검색\" data-i18n-placeholder=\"dash.triage.search_ph\" /></label>
          <button id=\"reload_triage\" type=\"button\" class=\"ui-btn\" data-i18n=\"dash.btn.reload\">새로고침</button>
          <label for=\"triage_refresh_sec\" class=\"tb-lbl\" data-i18n=\"dash.autorefresh.label\">자동 갱신</label>
          <select id=\"triage_refresh_sec\">
            <option value=\"30\" data-i18n=\"dash.autorefresh.30s\">30초마다</option>
            <option value=\"60\" data-i18n=\"dash.autorefresh.1m\">1분마다</option>
            <option value=\"180\" data-i18n=\"dash.autorefresh.3m\">3분마다</option>
            <option value=\"0\" data-i18n=\"dash.autorefresh.off\">끄기</option>
          </select>
          <span class=\"count\" id=\"triage_count\" aria-live=\"polite\"></span>
        </div>
        <div id=\"triage_table\"></div>
      </section>
    </div>

"""
