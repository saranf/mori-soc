"""대시보드 화면 탭 HTML 조각.

dashboard_tabs.py 에서 화면 단위로 분리. 순수 문자열 상수 하나만 보유.
"""

_TAB_DASHBOARD_HTML = """    <!-- ── Tab: Dashboard ── #redesign-georu 6단계: 공용 부품(.ui-kpi · .ui-stepper · .ui-seg · 공용 표). 이동은 data-goto, 처리기는 dashboard.js 위임 -->
    <div class=\"tab-panel active\" id=\"tab_dashboard\">
      <!-- 첫 줄 = 카드 (LNB · GNB 점검 '첫 줄 구조'): 업데이트 시각은 상단 바 제목 옆 보조 글자(#dashboard_status), [패널 편집]은 상단 바 화면 동작
           (data-tab-scope="dashboard"), 고르는 상자는 슬라이드 패널 `layout`(templates/dashboard.py) -->
      <div id=\"dash_notice\"></div>
      <!-- 상태 요약: admin · security (renderMoriHeader). 전부 실데이터 -->
      <section id=\"mori_state_strip\" class=\"dash-strip hidden\" aria-labelledby=\"mori_state_lbl\">
        <h2 id=\"mori_state_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.home.state_aria\">현재 상태 요약</h2>
        <div class=\"ui-kpis\" id=\"mori_state_strip_body\"></div>
        <div class=\"dash-strip-cta\" id=\"mori_state_cta\"></div>
      </section>
      <!-- 셋업 진행: 5단계 완료 · 지금을 실데이터로 판정 -->
      <section class=\"card hidden\" id=\"mori_setup_rail\">
        <div class=\"mori-setup-head\">
          <h2 id=\"mori_setup_title\" data-i18n=\"dash.setup.title\">심사 준비 진행도</h2>
          <span class=\"note\" id=\"mori_setup_note\"></span>
          <span class=\"pct\" id=\"mori_setup_pct\"></span>
        </div>
        <div id=\"mori_setup_rail_body\"></div>
      </section>
      <!-- 첫 방문 안내: 연결된 소스가 없을 때만 (renderFirstRunGuide) -->
      <section class=\"card dash-firstrun hidden\" id=\"mori_first_run\">
        <div class=\"eyebrow\" data-i18n=\"dash.firstrun.step\">지금 할 일 · 1단계</div>
        <h2 data-i18n=\"dash.firstrun.title\">아직 연결된 데이터 소스가 없어요</h2>
        <div class=\"subtext\" data-i18n=\"dash.firstrun.body\">MORI는 Zabbix·Fleet 같은 도구가 모은 정보로 증적을 만듭니다. 가이드를 따라 하나만 연결해도 이 화면이 채워지기 시작해요.</div>
        <div class=\"acts\">
          <button type=\"button\" class=\"ui-btn primary\" data-goto=\"guides:zabbix_setup\" data-i18n=\"dash.firstrun.zabbix\">Zabbix 연결 가이드 →</button>
          <button type=\"button\" class=\"ui-btn\" data-goto=\"guides:fleet_install\" data-i18n=\"dash.firstrun.fleet\">Fleet 연결 가이드 →</button>
        </div>
      </section>
      <!-- 요약 카드 (패널 편집으로 켬, 기본 꺼짐) -->
      <section class=\"ui-kpis dash-overview hidden\" id=\"overview_cards\" aria-labelledby=\"panel_edit_cards_lbl\"></section>
      <!-- 보안 히어로: 역할별 (renderSecurityHero) -->
      <section class=\"card\" id=\"security_hero_section\">
        <div class=\"row-between\">
          <h2 data-i18n=\"dash.hero.section\">지금 봐야 할 보안 현황</h2>
          <button type=\"button\" id=\"hero_goto_risk\" class=\"ui-btn sm ghost hidden\" data-goto=\"assets:trivy\" data-i18n=\"dash.hero.goto_risk\">위험 매트릭스 →</button>
        </div>
        <div id=\"security_hero_body\" class=\"dash-body\"><span class=\"empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</span></div>
      </section>
      <div id=\"dash_grid\">
          <!-- 오늘의 작업 큐 (admin · security — _applyEvidenceGating 가 켠다) -->
          <section class=\"card hidden\" id=\"evidence_gap_card\">
            <div class=\"row-between\">
              <h2 data-i18n=\"dash.gap.title\">오늘의 작업 큐 (증적 공백)</h2>
              <span id=\"evidence_gap_ts\" class=\"dash-meta\"></span>
            </div>
            <div class=\"subtext\" data-i18n=\"dash.gap.sub\">아직 증적이 안 남은 미조치 항목이에요. 카드를 누르면 해당 탭으로 가요. 위 ‘증적 공백’ 숫자는 ‘(합계 제외)’가 붙지 않은 6개 타일의 합이에요.</div>
            <div id=\"evidence_gap_box\"></div>
          </section>
          <section class=\"card\" id=\"infra_status_section\">
            <div class=\"row-between\">
              <h2 id=\"infra_title\" data-i18n=\"dash.infra.title\">인프라 현황</h2>
              <div class=\"ui-seg\" role=\"group\" aria-labelledby=\"infra_title\">
                <button type=\"button\" id=\"infra_win_24\" data-infra-win=\"24h\" aria-pressed=\"true\">24h</button>
                <button type=\"button\" id=\"infra_win_12\" data-infra-win=\"12h\" aria-pressed=\"false\">12h</button>
              </div>
            </div>
            <div id=\"infra_status_body\" class=\"dash-body\"></div>
          </section>
          <!-- 계정 거버넌스 요약 (계정 열람 역할 — _applyAccountGating 가 켠다). 타일은 5단계 _renderAccKpis 가 그린다 -->
          <section class=\"card hidden\" id=\"acc_gov_dash_section\">
            <div class=\"row-between\">
              <h2 data-i18n=\"dash.acc.title\">계정 거버넌스 (접근권한 검토)</h2>
              <div class=\"dash-acts\">
                <span id=\"acc_summary\" class=\"dash-meta\"></span>
                <button type=\"button\" id=\"acc_dash_csv_btn\" class=\"ui-btn sm\" data-i18n=\"dash.acc.csv\">CSV</button>
                <button type=\"button\" class=\"ui-btn sm ghost\" data-goto=\"accounts\" data-i18n=\"dash.acc.detail\">계정 탭에서 상세 →</button>
              </div>
            </div>
            <div class=\"subtext\" data-i18n=\"dash.acc.sub\">서버·PC의 로컬 계정을 LDAP·승인 대장과 대조해 이상 계정을 찾아요. ISMS-P 2.5.1·2.5.5·2.5.6 접근권한 검토 증적이에요.</div>
            <div class=\"ui-kpis sm\" id=\"acc_finding_cards\"></div>
          </section>
          <section class=\"card\" id=\"fleet_status_section\">
            <div class=\"row-between\">
              <h2 data-i18n=\"dash.fleet.title\">PC 자산 현황</h2>
              <button type=\"button\" class=\"ui-btn sm ghost\" data-goto=\"assets\" data-i18n=\"dash.fleet.detail\">자산 현황에서 상세 →</button>
            </div>
            <div id=\"fleet_status_body\" class=\"dash-body\"></div>
          </section>
          <section class=\"card\" id=\"zabbix_status_section\">
            <div class=\"row-between\">
              <h2 data-i18n=\"dash.zabbix.title\">서버 자산 현황</h2>
              <button type=\"button\" class=\"ui-btn sm ghost\" data-goto=\"assets:zabbix\" data-i18n=\"dash.fleet.detail\">자산 현황에서 상세 →</button>
            </div>
            <div id=\"zabbix_status_body\" class=\"dash-body\"></div>
          </section>
          <section class=\"card\" id=\"trivy_status_section\">
            <div class=\"row-between\">
              <h2 data-i18n=\"dash.vuln.title\">취약점 현황</h2>
              <button type=\"button\" class=\"ui-btn sm ghost\" data-goto=\"assets:trivy\" data-i18n=\"dash.fleet.detail\">자산 현황에서 상세 →</button>
            </div>
            <div id=\"trivy_status_body\" class=\"dash-body\"></div>
          </section>
          <section class=\"card\" id=\"source_coverage_section\">
            <h2 data-i18n=\"dash.card.source_coverage\">수집 소스 현황</h2>
            <div class=\"subtext\" data-i18n=\"dash.card.source_coverage.sub\">운영자가 노출을 허용한 경우에만 source 상태를 표시합니다.</div>
            <div id=\"source_coverage\"></div>
          </section>
          <section class=\"card\" id=\"latest_status_section\">
            <h2 data-i18n=\"dash.card.latest_status\">호스트 최신 상태</h2>
            <div class=\"subtext\" data-i18n=\"dash.card.latest_status.sub\">조치가 필요한 offline / unknown 호스트를 우선 확인합니다.</div>
            <div id=\"latest_status\"></div>
          </section>
          <section class=\"card\" id=\"risk_summary_section\">
            <h2 data-i18n=\"dash.card.risk_summary\">호스트별 위험 요약</h2>
            <div class=\"subtext\" data-i18n=\"dash.card.risk_summary.sub\">alert, 취약점, 상태를 기준으로 우선 대응 대상을 확인합니다.</div>
            <div id=\"risk_summary\"></div>
          </section>
          <section class=\"card\" id=\"recent_activity_section\">
            <h2 data-i18n=\"dash.card.recent_activity\">최근 활동</h2>
            <div class=\"subtext\" data-i18n=\"dash.card.recent_activity.sub\">운영자가 허용한 범위에서 최근 이벤트와 관측값을 보여줍니다.</div>
            <div id=\"recent_activity\"></div>
          </section>
      </div>
    </div>
"""
