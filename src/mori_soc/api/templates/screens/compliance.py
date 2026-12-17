"""심사 준비 (Compliance) 화면 탭 HTML 조각.

dashboard_tabs.py 에서 화면 단위로 분리. 순수 문자열 상수 하나만 보유.
#redesign-georu 9단계 (docs/redesign-georu-step9-spec.md §1-2): 히어로 + KPI 아래 하위 탭 6개
(할 일 · 통제 카탈로그 · 증적 점검 · 개인정보 흐름 · 코드 리뷰 · 리포트). 색 · 인라인 style · on*= 없음 —
클릭은 dashboard.js 의 [data-cmp] 위임 리스너가 받고, 탭 단추는 권한에 맞춰 JS(_cmpInitTabs)가 채운다.
증적 권한(admin · security)이 필요한 카드 · 패널은 기본 숨김(/auth/me 실패 때도 숨김 — 6단계 B16 과 같은 이유).
"""

_TAB_COMPLIANCE_HTML = """    <!-- ── Tab: 심사 준비 (Compliance PDCA) ──────────────────────────── -->
    <div class=\"tab-panel\" id=\"tab_compliance\">
      <!-- 히어로: 준비율 도넛(MoriUI.ring) + 머리 문장 + 통과 · 경고 · 실패 (loadCompliance 가 채움) -->
      <section class=\"card cmp-hero\" id=\"pdca_hero\">
        <div id=\"pdca_readiness_ring\" class=\"ui-ring lg\" role=\"img\" aria-label=\"\">
          <span class=\"in\"><b id=\"pdca_readiness_pct\">–</b><span id=\"pdca_readiness_label\" data-i18n=\"dash.pdca.ready_label\">준비됨</span></span>
        </div>
        <div class=\"cmp-hero-text\">
          <h2 id=\"cmp_title\" data-i18n=\"dash.card.compliance\">심사 준비</h2>
          <p class=\"lead\" id=\"pdca_hero_headline\"></p>
          <p class=\"hint\" id=\"pdca_hero_checked\"></p>
          <p class=\"hint\" data-i18n=\"dash.compliance.sub_short\">ISMS-P·ISO 27001 통제 점검 현황이에요. 미조치·기한초과부터 처리하면 돼요.</p>
          <!-- 집계 기준 설명은 도움말 서랍(screens/help.py 'criteria' 절)으로 — 본문에는 여는 단추만 -->
          <p class=\"help-link\"><button type=\"button\" class=\"ui-btn subtle sm\" data-help-open data-help-sec=\"criteria\" data-i18n=\"dash.pdca.criteria\">집계 기준 자세히</button></p>
        </div>
        <div class=\"ui-kpis sm\" id=\"pdca_hero_counts\"></div>
      </section>
      <div id=\"cmp_notice\" aria-live=\"polite\"></div>
      <section class=\"ui-kpis\" id=\"pdca_cards\" aria-live=\"polite\">
        <div class=\"ui-empty\" data-i18n=\"dash.status.pdca_loading\">PDCA 데이터를 불러오는 중…</div>
      </section>

      <!-- 하위 탭 — 권한 없는 탭은 만들지 않는다 (JS 가 채움) -->
      <div class=\"ui-tabs cmp-tabs\" id=\"cmp_tabs\" role=\"tablist\" aria-labelledby=\"cmp_title\"></div>

      <!-- ① 할 일 — 미조치 · SoA · 상태 · PDCA 순환 · 카테고리 (모든 역할) -->
      <div class=\"cmp-panel\" role=\"tabpanel\" id=\"cmp_p_todo\">
        <section class=\"card\">
          <div class=\"row-between\">
            <h2 data-i18n=\"dash.pdca.pending_title\">미조치 / 기한 초과 항목</h2>
            <button type=\"button\" class=\"ui-btn sm\" id=\"pdca_pending_csv_btn\" data-cmp=\"pending-csv\">CSV</button>
          </div>
          <p class=\"hint\" data-i18n=\"dash.pdca.pending_sub\">점검에서 실패·경고가 뜬 통제예요. 기한이 지난 항목에는 '기한 지남' 표시가 붙어요.</p>
          <div id=\"pdca_pending_sources\" class=\"ui-chips\"></div>
          <div id=\"pdca_pending_table\"></div>
        </section>
        <!-- SoA — /compliance/soa* 는 admin · security 전용 (B1: 다른 역할에게는 카드도 요청도 없음) -->
        <section class=\"card hidden\" id=\"soa_card\">
          <div class=\"row-between\">
            <h2 data-i18n=\"dash.soa.title\">적용선언서 (SoA · ISO 27001)</h2>
            <span class=\"cmp-acts\">
              <a class=\"ui-btn sm\" href=\"/compliance/soa.csv\" download>CSV</a>
              <a class=\"ui-btn sm\" href=\"/compliance/soa.pdf\" target=\"_blank\" rel=\"noopener\">PDF</a>
            </span>
          </div>
          <p class=\"hint\" data-i18n=\"dash.soa.sub\">ISO 27001 필수 산출물 — 통제별 적용여부·근거·이행상태를 카탈로그와 통제 상태에서 생성해요. 통제 상태를 채울수록 근거·이행상태가 실질화돼요.</p>
          <div id=\"soa_summary\" class=\"ui-kpis sm\"></div>
        </section>
        <div class=\"cmp-cols\">
          <section class=\"card\">
            <h2 data-i18n=\"dash.pdca.status_title\">통제 항목 상태</h2>
            <div id=\"pdca_status_chart\"></div>
          </section>
          <section class=\"card\">
            <h2 data-i18n=\"dash.pdca.cycle_title\">PDCA 순환</h2>
            <div id=\"pdca_cycle_chart\" class=\"ui-kpis sm\"></div>
          </section>
        </div>
        <section class=\"card\">
          <h2 data-i18n=\"dash.pdca.category_title\">카테고리별 현황</h2>
          <p class=\"hint\" id=\"pdca_category_basis\"></p>
          <div id=\"pdca_category_table\"></div>
        </section>
      </div>

      <!-- ② 통제 카탈로그 (admin · security) -->
      <div class=\"cmp-panel\" role=\"tabpanel\" id=\"cmp_p_catalog\" hidden>
        <section class=\"card hidden\" id=\"control_tree_card\">
          <div class=\"row-between\">
            <h2 data-i18n=\"dash.ctl.title\">통제 카탈로그 (ISMS-P × ISO 27001)</h2>
            <span class=\"cmp-acts\">
              <button type=\"button\" class=\"ui-btn sm ghost\" data-cmp=\"ctl-reload\" data-i18n=\"dash.ctl.reload\">새로고침</button>
              <a class=\"ui-btn sm\" href=\"/controls/evidence-bundle.zip\" download data-i18n=\"dash.ctl.zip\">전체 증적 ZIP</a>
            </span>
          </div>
          <div id=\"control_tree_coverage\" class=\"ui-kpis sm\"></div>
          <p class=\"hint\" id=\"control_tree_rule\" data-i18n=\"dash.ctl.review_tip\">커버리지 %는 검토완료(reviewed)+증적 연결 통제만 집계합니다. 나머지는 초안(draft)이며 공식 고시 대비 검토 전입니다.</p>
          <p class=\"hint\" data-i18n=\"dash.ctl.sub_compliance\">인증기준을 누르면 이행 상태·담당자·개선계획·기한을 바로 고칠 수 있어요. 저장한 내용은 계속 유지돼요.</p>
          <!-- 관리 바 — 서버 can_edit(= admin) 일 때만 (판정은 응답 하나, 역할 이름으로 가리지 않음) -->
          <div id=\"ctl_admin_bar\" class=\"ui-toolbar cmp-admin hidden\">
            <button type=\"button\" class=\"ui-btn sm\" data-cmp=\"ctl-add\" data-i18n=\"dash.ctl.add\">통제 추가</button>
            <button type=\"button\" class=\"ui-btn sm\" data-cmp=\"ctl-nlp\" data-i18n=\"dash.ctl.nlp\">법령 텍스트 임포트(NLP)</button>
            <button type=\"button\" class=\"ui-btn sm\" data-cmp=\"ctl-key\" data-i18n=\"dash.ctl.key_btn\">Claude 키</button>
            <span id=\"ctl_key_status\"></span>
            <span class=\"cmp-sep\" aria-hidden=\"true\"></span>
            <label class=\"tb-lbl\" for=\"snap_schedule\" data-i18n=\"dash.ctl.snap_sched\">정기 증적 스냅샷</label>
            <select id=\"snap_schedule\">
              <option value=\"off\" data-i18n=\"dash.ctl.snap_off\">끔</option>
              <option value=\"daily\" data-i18n=\"dash.ctl.snap_daily\">매일</option>
              <option value=\"weekly\" data-i18n=\"dash.ctl.snap_weekly\">매주</option>
              <option value=\"monthly\" data-i18n=\"dash.ctl.snap_monthly\">매월</option>
            </select>
            <label class=\"ui-sr-only\" for=\"snap_scope\" data-i18n=\"dash.ctl.snap_scope\">스냅샷 범위</label>
            <select id=\"snap_scope\">
              <option value=\"mapped\" data-i18n=\"dash.ctl.snap_mapped\">증적 있는 통제만</option>
              <option value=\"all\" data-i18n=\"dash.ctl.snap_all\">전 통제 (증적 소스 없는·draft 통제는 건너뜀)</option>
            </select>
            <button type=\"button\" class=\"ui-btn sm\" id=\"snap_run\" data-cmp=\"snap-run\" data-i18n=\"dash.ctl.snap_now\">지금 일괄 스냅샷</button>
            <span id=\"snap_msg\" class=\"ui-msg\" role=\"status\"></span>
          </div>
          <div id=\"control_tree_box\"><div class=\"ui-empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</div></div>
        </section>
      </div>

      <!-- ③ 증적 점검 — 세그먼트 4개 중 하나만 (감사 표본은 [표본 뽑기] 를 눌러야 요청) -->
      <div class=\"cmp-panel\" role=\"tabpanel\" id=\"cmp_p_evidence\" hidden>
        <section class=\"card\">
          <div class=\"ui-seg cmp-seg\" id=\"cmp_ev_seg\" role=\"group\" aria-labelledby=\"cmp_tab_evidence\">
            <button type=\"button\" aria-pressed=\"true\" data-cmp=\"ev-seg\" data-view=\"fresh\" data-i18n=\"dash.ev.seg.fresh\">신선도</button>
            <button type=\"button\" aria-pressed=\"false\" data-cmp=\"ev-seg\" data-view=\"sample\" data-i18n=\"dash.ev.seg.sample\">감사 표본</button>
            <button type=\"button\" aria-pressed=\"false\" data-cmp=\"ev-seg\" data-view=\"gap\" data-i18n=\"dash.ev.seg.gap\">Gap 기한·예외</button>
            <button type=\"button\" aria-pressed=\"false\" data-cmp=\"ev-seg\" data-view=\"change\" data-i18n=\"dash.ev.seg.change\">월별 변경</button>
          </div>
          <div id=\"evidence_freshness_box\" class=\"cmp-evbox\"></div>
          <div id=\"audit_sample_box\" class=\"cmp-evbox\" hidden></div>
          <div id=\"gap_deadlines_box\" class=\"cmp-evbox\" hidden></div>
          <div id=\"change_report_box\" class=\"cmp-evbox\" hidden></div>
        </section>
      </div>

      <!-- ④ 개인정보 흐름 · ⑤ 코드 리뷰 (admin · security — 서버가 허용하는 역할 그대로, D4) -->
      <div class=\"cmp-panel\" role=\"tabpanel\" id=\"cmp_p_privacy\" hidden><section class=\"card\" id=\"cmp_privacy\"></section></div>
      <div class=\"cmp-panel\" role=\"tabpanel\" id=\"cmp_p_scan\" hidden><div id=\"cmp_scan\"></div></div>

      <!-- ⑥ 리포트 (모든 역할) -->
      <div class=\"cmp-panel\" role=\"tabpanel\" id=\"cmp_p_reports\" hidden>
        <section class=\"card\">
          <h2 data-i18n=\"dash.card.reports\">감사 증적 리포트 다운로드</h2>
          <p class=\"hint\" data-i18n=\"dash.card.reports.sub\">감사 증적으로 쓸 리포트를 CSV로 받을 수 있어요. 미리보기로 컬럼을 먼저 확인하세요.</p>
          <div id=\"report_download_area\" class=\"cmp-tiles\"></div>
        </section>
      </div>
    </div>

"""
