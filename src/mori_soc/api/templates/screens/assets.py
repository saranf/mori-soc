"""자산 현황 화면 탭 HTML 조각.

dashboard_tabs.py 에서 화면 단위로 분리. 순수 문자열 상수 하나만 보유.
#redesign-georu 8단계(docs/redesign-georu-step8-spec.md §1): 공용 부품으로 다시 짬 —
  하위 탭(.ui-tabs, role=tablist · 화살표 키)[PC · 서버 · 취약점 · 내 서버] → 구역마다 KPI(눌러서 거르기) · 툴바 + 공용 표.
  위험성 매트릭스는 팝업 없이 카드 안에 펼친다(D3). 인라인 style · hex · on*= 없음 — 클릭 · 입력은 dashboard.js 의 위임 하나.
  역할 게이트는 그대로(_applyRiskGating — 매트릭스 카드 · [CSV 가져오기] 는 admin · security). 숨김은 .hidden 클래스.
"""

_STATUS_OPTIONS = (
    '<option value="" data-i18n="dash.assets.all_status">전체 상태</option>'
    '<option value="online" data-i18n="ui.status.host.online">온라인</option>'
    '<option value="offline" data-i18n="ui.status.host.offline">오프라인</option>'
    '<option value="unknown" data-i18n="ui.status.host.unknown">알 수 없음</option>'
    '<option value="stale" data-i18n="ui.status.host.stale">오래된 데이터</option>'
)


def _actions(source: str, refresh: bool = True, import_: bool = True) -> str:
    """구역 머리의 버튼 — 처리기는 위임(data-asset-act). [CSV 가져오기] 는 기본 숨김(B9: 역할을 안 뒤 _applyRiskGating 이 켠다)."""
    out = '<div class="asset-actions">'
    if refresh:
        out += (f'<button type="button" class="ui-btn sm" data-asset-act="refresh" data-source="{source}" '
                'data-i18n="dash.assets.refresh">새로고침</button>')
    out += (f'<button type="button" class="ui-btn sm" data-asset-act="export" data-source="{source}" '
            'data-i18n="dash.btn.csv">CSV 내보내기</button>')
    if import_:
        out += ('<button type="button" class="ui-btn sm hidden" data-asset-act="import" '
                'data-i18n="dash.btn.csv_import">CSV 가져오기</button>')
    return out + '</div>'


def _search(kind: str) -> str:
    return (f'<label class="search grow"><span id="{kind}_search_icon" aria-hidden="true"></span>'
            '<span class="ui-sr-only" data-i18n="dash.assets.host_search_ph">호스트명 검색…</span>'
            f'<input type="search" id="{kind}_search_hostname" placeholder="호스트명 검색…" '
            'data-i18n-placeholder="dash.assets.host_search_ph" autocomplete="off" /></label>')


def _host_section(kind: str, title_key: str, title: str, sub_key: str, sub: str, category: bool) -> str:
    cat = ''
    if category:
        cat = ('<label for="zabbix_search_category" class="ui-sr-only" data-i18n="dash.assets.all_category">전체 분류</label>'
               '<select id="zabbix_search_category"><option value="" data-i18n="dash.assets.all_category">전체 분류</option></select>')
    hidden = '' if kind == 'fleet' else ' hidden'
    return f"""
      <div id="assets_{kind}_section" class="asset-panel{hidden}" role="tabpanel" aria-labelledby="asset_tab_{kind}" tabindex="0">
        <section class="card">
          <div class="row-between">
            <h2 data-i18n="{title_key}">{title}</h2>
            {_actions(kind)}
          </div>
          <div class="subtext" data-i18n="{sub_key}">{sub}</div>
          <span id="{kind}_kpi_lbl" class="ui-sr-only" data-i18n="dash.assets.kpi_aria">상태별 거르기</span>
          <div class="ui-kpis asset-kpis" id="{kind}_kpis" role="group" aria-labelledby="{kind}_kpi_lbl"></div>
          <div class="ui-toolbar" role="search" aria-labelledby="asset_tab_{kind}">
            {_search(kind)}
            {cat}
            <label for="{kind}_search_status" class="ui-sr-only" data-i18n="dash.assets.all_status">전체 상태</label>
            <select id="{kind}_search_status">{_STATUS_OPTIONS}</select>
            <label for="{kind}_search_team" class="ui-sr-only" data-i18n="dash.assets.all_team">전체 팀</label>
            <select id="{kind}_search_team"><option value="" data-i18n="dash.assets.all_team">전체 팀</option></select>
            <label class="ui-check"><input type="checkbox" id="{kind}_search_mine" /> <span data-i18n="dash.assets.only_mine">내 자산만</span></label>
            <span class="count" id="{kind}_search_count" aria-live="polite"></span>
          </div>
          <div id="{kind}_table"><span class="empty" data-i18n="dash.dyn.loading">로딩 중…</span></div>
          <p class="asset-hint" data-i18n="dash.assets.row_hint">행을 누르면 상세와 조치현황을 볼 수 있어요.</p>
        </section>
      </div>
"""


_TAB_ASSETS_HTML = """    <!-- ── Tab: 자산 현황 (#redesign-georu 8단계) ─────────────────────────── -->
    <div class=\"tab-panel\" id=\"tab_assets\">
      <span id=\"asset_tabs_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.assets.tabs_aria\">자산 화면 구분</span>
      <div class=\"ui-tabs asset-tabs\" id=\"asset_sub_tabs\" role=\"tablist\" aria-labelledby=\"asset_tabs_lbl\">
        <button type=\"button\" role=\"tab\" id=\"asset_tab_fleet\" data-asset-tab=\"fleet\" aria-controls=\"assets_fleet_section\" aria-selected=\"true\" tabindex=\"0\"><span data-i18n=\"dash.assets.tab.fleet\">PC 자산 (Fleet)</span><span class=\"cnt\" id=\"asset_cnt_fleet\"></span></button>
        <button type=\"button\" role=\"tab\" id=\"asset_tab_zabbix\" data-asset-tab=\"zabbix\" aria-controls=\"assets_zabbix_section\" aria-selected=\"false\" tabindex=\"-1\"><span data-i18n=\"dash.assets.tab.zabbix\">서버 자산 (Zabbix)</span><span class=\"cnt\" id=\"asset_cnt_zabbix\"></span></button>
        <button type=\"button\" role=\"tab\" id=\"asset_tab_trivy\" data-asset-tab=\"trivy\" aria-controls=\"assets_trivy_section\" aria-selected=\"false\" tabindex=\"-1\"><span data-i18n=\"dash.assets.tab.trivy\">취약점 (Trivy)</span><span class=\"cnt\" id=\"asset_cnt_trivy\"></span></button>
        <button type=\"button\" role=\"tab\" id=\"asset_tab_mine\" data-asset-tab=\"mine\" aria-controls=\"assets_mine_section\" aria-selected=\"false\" tabindex=\"-1\"><span data-i18n=\"dash.assets.tab.mine\">내 서버</span><span class=\"cnt\" id=\"asset_cnt_mine\"></span></button>
      </div>
      <div id=\"assets_notice\" aria-live=\"polite\"></div>
""" + _host_section(
    "fleet", "dash.card.assets.fleet", "PC 자산 목록 (Fleet)", "dash.assets.fleet_sub", "Fleet이 관리하는 PC 현황이에요.", False,
) + _host_section(
    "zabbix", "dash.card.assets.zabbix", "서버 자산 목록 (Zabbix)", "dash.assets.zabbix_sub", "Zabbix가 모니터링 중인 서버 현황이에요.", True,
) + """
      <div id=\"assets_trivy_section\" class=\"asset-panel hidden\" role=\"tabpanel\" aria-labelledby=\"asset_tab_trivy\" tabindex=\"0\">
        <!-- 위험성 평가 매트릭스 (R-4) — 카드 안에 늘 펼침(D3). 기본 숨김: /auth/me 실패 때 모두에게 보이지 않게 -->
        <section class=\"card hidden\" id=\"risk_matrix_card\">
          <div class=\"row-between\">
            <h2 data-i18n=\"dash.risk.matrix_title\">위험성 평가 매트릭스</h2>
            <span id=\"risk_matrix_assessed\" class=\"asset-meta\"></span>
          </div>
          <div class=\"subtext\" data-i18n=\"dash.risk.matrix_sub\">위험도는 영향도 × 발생가능성으로 계산해요. 아직 평가 안 한 건 자동 제안 등급으로 잡아요.</div>
          <div id=\"risk_doa_ctl\"></div>
          <div id=\"risk_matrix_box\"><span class=\"empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</span></div>
        </section>
        <section class=\"card\">
          <div class=\"row-between\">
            <h2 data-i18n=\"dash.card.assets.trivy\">취약점 현황 (Trivy)</h2>
            """ + _actions("trivy", refresh=False, import_=False) + """
          </div>
          <div class=\"subtext\" data-i18n=\"dash.assets.trivy_sub\">Trivy가 탐지한 취약점을 호스트별로 집계한 현황입니다. Critical/High 우선 정렬.</div>
          <span id=\"trivy_kpi_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.assets.kpi_aria\">상태별 거르기</span>
          <div class=\"ui-kpis asset-kpis\" id=\"trivy_kpis\" role=\"group\" aria-labelledby=\"trivy_kpi_lbl\"></div>
          <div class=\"ui-toolbar\" role=\"search\" aria-labelledby=\"asset_tab_trivy\">
            """ + _search("trivy") + """
            <label for=\"trivy_search_severity\" class=\"ui-sr-only\" data-i18n=\"dash.assets.all_severity\">전체 심각도</label>
            <select id=\"trivy_search_severity\"><option value=\"\" data-i18n=\"dash.assets.all_severity\">전체 심각도</option><option value=\"critical\" data-i18n=\"dash.assets.sev_gt0_critical\">치명 1건 이상</option><option value=\"high\" data-i18n=\"dash.assets.sev_gt0_high\">높음 1건 이상</option><option value=\"medium\" data-i18n=\"dash.assets.sev_gt0_medium\">중간 1건 이상</option></select>
            <!-- 날짜 범위 한 패턴(.ui-range — MoriUI.range 와 같은 마크업): '~' 가 줄 끝에 혼자 남지 않는다 -->
            <div class=\"ui-range\" role=\"group\" aria-label=\"탐지일\" data-i18n-aria=\"dash.dyn.lbl.detected_date\">
              <span class=\"r-lbl\" aria-hidden=\"true\" data-i18n=\"dash.dyn.lbl.detected_date\">탐지일</span>
              <span class=\"r-fields\"><input type=\"date\" id=\"trivy_search_date_from\" aria-label=\"시작일\" data-i18n-aria=\"dash.inc.date_from\" /><span class=\"r-sep\" aria-hidden=\"true\">~</span><input type=\"date\" id=\"trivy_search_date_to\" aria-label=\"종료일\" data-i18n-aria=\"dash.inc.date_to\" /></span>
            </div>
            <span class=\"count\" id=\"trivy_search_count\" aria-live=\"polite\"></span>
          </div>
          <div id=\"trivy_table\"><span class=\"empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</span></div>
          <p class=\"asset-hint\" data-i18n=\"dash.assets.row_hint\">행을 누르면 상세와 조치현황을 볼 수 있어요.</p>
        </section>
      </div>

      <div id=\"assets_mine_section\" class=\"asset-panel hidden\" role=\"tabpanel\" aria-labelledby=\"asset_tab_mine\" tabindex=\"0\">
        <section class=\"card\">
          <div class=\"row-between\">
            <h2 data-i18n=\"dash.card.assets.mine\">내 담당 서버</h2>
            <div class=\"ui-toolbar asset-mine-tools\">
              <label for=\"mine_group_by\" class=\"tb-lbl\" data-i18n=\"dash.assets.mine.groupby\">그룹 기준</label>
              <select id=\"mine_group_by\">
                <option value=\"category\" data-i18n=\"dash.assets.mine.group.category\">카테고리</option>
                <option value=\"team\" data-i18n=\"dash.assets.mine.group.team\">팀</option>
                <option value=\"importance\" data-i18n=\"dash.assets.mine.group.importance\">중요도</option>
                <option value=\"status\" data-i18n=\"dash.assets.mine.group.status\">상태</option>
                <option value=\"none\" data-i18n=\"dash.assets.mine.group.flat\">없음(전체)</option>
              </select>
              <span class=\"count\" id=\"mine_search_count\" aria-live=\"polite\"></span>
            </div>
          </div>
          <div class=\"subtext\" data-i18n=\"dash.assets.mine.sub\">내가 담당인 PC·서버만 모아서 보여줘요.</div>
          <div id=\"mine_summary\"></div>
          <div id=\"mine_table\"><span class=\"empty\" data-i18n=\"dash.assets.mine.empty\">담당 자산이 없습니다. 계정 메뉴 → 프로필 편집에서 담당 서버를 등록하세요.</span></div>
          <p class=\"asset-hint\" data-i18n=\"dash.mine.hint\">행을 누르면 상세와 조치현황을 볼 수 있어요.</p>
        </section>
      </div>
      <div class=\"status-line\" id=\"assets_status\" aria-live=\"polite\"></div>
    </div>

"""
