"""인시던트 화면 탭 HTML 조각.

dashboard_tabs.py 에서 화면 단위로 분리. 순수 문자열 상수 하나만 보유.
#redesign-georu 3단계: 공용 부품으로 다시 짬 — 상태 KPI(거르기) → 툴바(검색 · 기간 · 새 인시던트 · CSV) → 공용 표.
  생성 모달은 네이티브 <dialog class="ui-modal">(인라인 처리기 없음 — data-close · 위임 리스너), 상세는 슬라이드 패널 `incident`.
  그리는 쪽: dashboard.js 의 loadIncidents · openIncidentModal.
"""

_TAB_INCIDENTS_HTML = """    <!-- ── Tab: Incidents ─────────────────────────────────────────────── -->
    <div class=\"tab-panel\" id=\"tab_incidents\">
      <section class=\"card\">
        <h2 data-i18n=\"dash.card.incidents\">인시던트 관리</h2>
        <div class=\"subtext\" data-i18n=\"dash.card.incidents.sub\">여러 경보를 하나의 인시던트로 묶고 조사 노트를 남깁니다.</div>
        <span id=\"inc_filter_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.inc.filter_aria\">상태별 거르기</span>
        <div class=\"ui-kpis\" id=\"incident_summary\" role=\"group\" aria-labelledby=\"inc_filter_lbl\"></div>
        <div class=\"ui-toolbar\">
          <label class=\"search grow\"><span id=\"inc_search_icon\" aria-hidden=\"true\"></span>
            <span class=\"ui-sr-only\" data-i18n=\"ui.search\">검색</span>
            <input type=\"search\" id=\"inc_search\" placeholder=\"제목 · 담당자 · 상태 검색\" data-i18n-placeholder=\"dash.inc.search_ph\" /></label>
          <div class=\"ui-range\" role=\"group\" aria-label=\"기간\" data-i18n-aria=\"dash.inc.period\">
            <span class=\"r-lbl\" aria-hidden=\"true\" data-i18n=\"dash.inc.period\">기간</span>
            <span class=\"r-fields\"><input type=\"date\" id=\"inc_date_from\" aria-label=\"시작일\" data-i18n-aria=\"dash.inc.date_from\" /><span class=\"r-sep\" aria-hidden=\"true\">~</span><input type=\"date\" id=\"inc_date_to\" aria-label=\"종료일\" data-i18n-aria=\"dash.inc.date_to\" /></span>
          </div>
          <button id=\"inc_filter_btn\" type=\"button\" class=\"ui-btn\" data-i18n=\"dash.inc.filter_btn\">조회</button>
          <span class=\"count\" id=\"inc_count\" aria-live=\"polite\"></span>
          <button id=\"inc_csv_btn\" type=\"button\" class=\"ui-btn\" data-i18n=\"dash.inc.csv_btn\">CSV 다운로드</button>
          <button id=\"inc_new_btn\" type=\"button\" class=\"ui-btn primary\" data-i18n=\"dash.inc.new_btn\">+ 새 인시던트</button>
        </div>
        <div id=\"incidents_list\"></div>
      </section>
    </div>

    <!-- 새 인시던트 생성 모달 -->
    <dialog id=\"incident_create_modal\" class=\"ui-modal\" aria-labelledby=\"inc_create_title\">
      <div class=\"m-head\">
        <h2 id=\"inc_create_title\" data-i18n=\"dash.inc.create_title\">새 인시던트 생성</h2>
        <button type=\"button\" class=\"x\" id=\"inc_create_x\" data-close aria-label=\"닫기\" data-i18n-title=\"ui.close\" title=\"닫기\"></button>
      </div>
      <div class=\"m-body\">
        <div class=\"field\">
          <label for=\"inc_title\" data-i18n=\"dash.f.title\">제목</label>
          <input id=\"inc_title\" placeholder=\"예: 특정 서버 무단 접근 시도\" data-i18n-placeholder=\"dash.inc.title_ph\" />
        </div>
        <div class=\"field inc-host-field\">
          <label for=\"inc_hostname\"><span data-i18n=\"dash.inc.host\">관련 호스트</span> <span class=\"hint\" data-i18n=\"dash.inc.host_hint\">(검색)</span></label>
          <input id=\"inc_hostname\" placeholder=\"호스트명 입력…\" data-i18n-placeholder=\"dash.inc.host_ph\" autocomplete=\"off\"
            role=\"combobox\" aria-autocomplete=\"list\" aria-controls=\"inc_host_suggestions\" aria-expanded=\"false\" />
          <div id=\"inc_host_suggestions\" class=\"ui-suggest\" role=\"listbox\" hidden></div>
        </div>
        <div class=\"field\">
          <label for=\"inc_analyst\"><span data-i18n=\"dash.f.analyst\">담당자</span> <span class=\"hint\" data-i18n=\"dash.inc.analyst_hint\">(호스트 담당자 자동 입력)</span></label>
          <input id=\"inc_analyst\" placeholder=\"예: 홍길동\" data-i18n-placeholder=\"dash.ph.name_example\" />
        </div>
        <label class=\"check\">
          <input type=\"checkbox\" id=\"inc_diff_handler\" />
          <span data-i18n=\"dash.inc.diff_handler\">담당자와 조치자가 다름</span>
        </label>
        <div class=\"field\" id=\"inc_handler_row\" hidden>
          <label for=\"inc_handler\" data-i18n=\"dash.f.handler\">조치자</label>
          <input id=\"inc_handler\" placeholder=\"예: 김보안\" data-i18n-placeholder=\"dash.ph.handler_example\" />
        </div>
        <div id=\"incident_status\" aria-live=\"polite\"></div>
      </div>
      <div class=\"m-foot\">
        <button type=\"button\" data-close class=\"ui-btn ghost\" data-i18n=\"dash.f.cancel\">취소</button>
        <button type=\"button\" id=\"create_incident\" class=\"ui-btn primary\" data-i18n=\"dash.inc.create_btn\">인시던트 생성</button>
      </div>
    </dialog>

"""
