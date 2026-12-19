"""계정 거버넌스 화면 탭 HTML 조각.

dashboard_tabs.py 에서 화면 단위로 분리. 순수 문자열 상수 하나만 보유.
#redesign-georu 5단계: 공용 부품으로 다시 짬 — KPI(계정 · 특권 · 이상 종류별, 눌러서 거르기 · 승인 대기)
  → 하위 탭(.ui-tabs, role=tablist · 화살표 키)[계정 목록 · 접속 발자취 · 승인 대장 · IP] → 탭별 툴바 + 공용 표.
  인라인 style · hex · onclick 없음. 그리는 쪽: dashboard.js 의 loadAccountsGov · loadAccessTrail · renderAccounts ….
  열람 역할(account_view_roles) 게이트 · 쓰기 권한은 예전 그대로(_applyAccountGating · routes/accounts_gov.py).
"""

_TAB_ACCOUNTS_HTML = """    <!-- ── Tab: 계정 거버넌스 (열람 역할 전용, 기본 admin·security) ── #redesign-georu 5단계 -->
    <div class=\"tab-panel\" id=\"tab_accounts\">
      <section class=\"card\">
        <h2 data-i18n=\"dash.acc.title\">계정 거버넌스 (접근권한 검토)</h2>
        <div class=\"subtext\" data-i18n=\"dash.acc.sub\">서버·PC의 로컬 계정을 LDAP·승인 대장과 대조해 이상 계정을 찾아요. ISMS-P 2.5.1·2.5.5·2.5.6 접근권한 검토 증적이에요.</div>
        <span id=\"acc_kpi_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.acc.kpi_aria\">이상 종류별 거르기</span>
        <div class=\"ui-kpis acc-kpis\" id=\"acc_kpis\" role=\"group\" aria-labelledby=\"acc_kpi_lbl\"></div>

        <span id=\"acc_tabs_lbl\" class=\"ui-sr-only\" data-i18n=\"dash.acc.tabs_aria\">계정 화면 구분</span>
        <div class=\"ui-tabs acc-tabs\" id=\"acc_sub_tabs\" role=\"tablist\" aria-labelledby=\"acc_tabs_lbl\">
          <button type=\"button\" role=\"tab\" id=\"acc_tab_list\" data-acc-tab=\"list\" aria-controls=\"acc_panel_list\" aria-selected=\"true\" tabindex=\"0\" data-i18n=\"dash.acc.tab.list\">계정 목록</button>
          <button type=\"button\" role=\"tab\" id=\"acc_tab_trail\" data-acc-tab=\"trail\" aria-controls=\"acc_panel_trail\" aria-selected=\"false\" tabindex=\"-1\" data-i18n=\"dash.acc.tab.trail\">접속 발자취</button>
          <button type=\"button\" role=\"tab\" id=\"acc_tab_approvals\" data-acc-tab=\"approvals\" aria-controls=\"acc_panel_approvals\" aria-selected=\"false\" tabindex=\"-1\" data-i18n=\"dash.acc.tab.approvals\">승인 대장</button>
          <button type=\"button\" role=\"tab\" id=\"acc_tab_ip\" data-acc-tab=\"ip\" aria-controls=\"acc_panel_ip\" aria-selected=\"false\" tabindex=\"-1\" data-i18n=\"dash.acc.tab.ip\">IP</button>
        </div>

        <!-- ① 계정 목록 -->
        <div class=\"acc-panel\" role=\"tabpanel\" id=\"acc_panel_list\" aria-labelledby=\"acc_tab_list\" tabindex=\"0\">
          <!-- 하위 탭 이름을 되풀이하던 소제목은 뺐다(표 caption 이 같은 이름을 낭독) -->
          <div class=\"ui-toolbar\">
            <label class=\"search grow\"><span id=\"acc_search_icon\" aria-hidden=\"true\"></span>
              <span class=\"ui-sr-only\" data-i18n=\"ui.search\">검색</span>
              <input type=\"search\" id=\"acc_search\" placeholder=\"계정/호스트 검색…\" data-i18n-placeholder=\"dash.acc.search_ph\" /></label>
            <label for=\"acc_filter_type\" class=\"ui-sr-only\" data-i18n=\"dash.acc.col.type\">유형</label>
            <select id=\"acc_filter_type\"><option value=\"\" data-i18n=\"dash.acc.f.alltype\">전체 유형</option><option value=\"server\" data-i18n=\"dash.acc.f.server\">서버</option><option value=\"pc\" data-i18n=\"dash.acc.f.pc\">PC</option></select>
            <label for=\"acc_filter_finding\" class=\"ui-sr-only\" data-i18n=\"dash.acc.col.find\">이상</label>
            <select id=\"acc_filter_finding\"><option value=\"\" data-i18n=\"dash.acc.f.allfind\">전체</option><option value=\"flagged\" data-i18n=\"dash.acc.f.flagged\">이상만</option><option value=\"leaver\" data-i18n=\"dash.acc.find.leaver\">퇴사자 잔존</option><option value=\"orphan_priv\" data-i18n=\"dash.acc.find.orphan_priv\">미등록 특권</option><option value=\"builtin_admin\" data-i18n=\"dash.acc.find.builtin_admin\">기본 관리자 계정 · 등록 필요</option><option value=\"unapproved_sudo\" data-i18n=\"dash.acc.find.unapproved_sudo\">미승인 sudo</option><option value=\"dormant\" data-i18n=\"dash.acc.find.dormant\">휴면</option><option value=\"privileged\" data-i18n=\"dash.acc.f.priv\">특권만</option></select>
            <span class=\"count\" id=\"acc_count\" aria-live=\"polite\"></span>
          </div>
          <div id=\"acc_table\"><span class=\"empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</span></div>
        </div>

        <!-- ② 접속 발자취 (Access Trail) — 실제 접속기록 미리보기, 전체는 Loki -->
        <div class=\"acc-panel\" role=\"tabpanel\" id=\"acc_panel_trail\" aria-labelledby=\"acc_tab_trail\" tabindex=\"0\" hidden>
          <div class=\"subtext\" data-i18n=\"dash.acc.trail_sub\">최근 로그인·sudo 기록 미리보기예요. 계정 목록과 대조해 '등록된 계정이 실제로 언제 접속했나'를 봐요. 전체 로그는 Loki에서 보세요. (ISMS-P 2.9.4 접속기록)</div>
          <div class=\"ui-toolbar\">
            <span class=\"count\" id=\"acc_trail_meta\" aria-live=\"polite\"></span>
            <button type=\"button\" class=\"ui-btn sm\" id=\"acc_trail_reload\" data-i18n=\"dash.acc.reload\">새로고침</button>
            <a id=\"acc_trail_grafana\" class=\"ui-btn sm hidden\" target=\"_blank\" rel=\"noopener noreferrer\" hidden data-i18n=\"dash.acc.trail_full\">전체는 Loki에서 →</a>
          </div>
          <div id=\"acc_trail\"><span class=\"empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</span></div>
        </div>

        <!-- ③ 승인 대장 (허용 계정 · sudo) — 한 줄 등록 폼 + 대기 요청 승인/거절 + 삭제 -->
        <div class=\"acc-panel\" role=\"tabpanel\" id=\"acc_panel_approvals\" aria-labelledby=\"acc_tab_approvals\" tabindex=\"0\" hidden>
          <div class=\"subtext\"><span data-i18n=\"dash.acc.approve_sub\">여기 등록한 계정·sudo는 이상으로 안 잡아요. 승인 사유가 곧 증적이에요.</span></div>
          <form class=\"ui-toolbar\" id=\"acc_appr_form\" autocomplete=\"off\">
            <label for=\"acc_appr_user\" class=\"ui-sr-only\" data-i18n=\"dash.acc.col.user\">계정</label>
            <input id=\"acc_appr_user\" placeholder=\"계정 이름(username)\" data-i18n-placeholder=\"dash.acc.appr_user_ph\" />
            <label for=\"acc_appr_kind\" class=\"ui-sr-only\" data-i18n=\"dash.acc.col.kind\">종류</label>
            <select id=\"acc_appr_kind\"><option value=\"account\" data-i18n=\"dash.acc.kind.account\">계정</option><option value=\"sudo\" data-i18n=\"dash.acc.kind.sudo\">sudo 권한</option></select>
            <label for=\"acc_appr_host\" class=\"ui-sr-only\" data-i18n=\"dash.acc.col.scope\">범위</label>
            <input id=\"acc_appr_host\" placeholder=\"host(비우면 전역)\" data-i18n-placeholder=\"dash.acc.appr_host_ph\" />
            <label for=\"acc_appr_reason\" class=\"ui-sr-only\" data-i18n=\"dash.acc.col.reason\">사유</label>
            <input id=\"acc_appr_reason\" class=\"grow\" placeholder=\"승인 사유\" data-i18n-placeholder=\"dash.acc.appr_reason_ph\" />
            <button type=\"submit\" class=\"ui-btn primary\" id=\"acc_appr_add\" data-i18n=\"dash.acc.appr_add\">+ 승인</button>
          </form>
          <div id=\"acc_appr_notice\" aria-live=\"polite\"></div>
          <div id=\"acc_approvals\"><span class=\"empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</span></div>
        </div>

        <!-- ④ IP 리스트 — 팀 · 용도로 골라 CSV (공용 openCsvPreview) -->
        <div class=\"acc-panel\" role=\"tabpanel\" id=\"acc_panel_ip\" aria-labelledby=\"acc_tab_ip\" tabindex=\"0\" hidden>
          <div class=\"subtext\"><span data-i18n=\"dash.acc.ip_sub\">팀·용도로 IP를 골라서 CSV로 뽑을 수 있어요.</span></div>
          <div class=\"ui-toolbar\">
            <label class=\"search grow\"><span id=\"ip_search_icon\" aria-hidden=\"true\"></span>
              <span class=\"ui-sr-only\" data-i18n=\"ui.search\">검색</span>
              <input type=\"search\" id=\"ip_search\" placeholder=\"호스트/IP 검색…\" data-i18n-placeholder=\"dash.acc.ip_search_ph\" /></label>
            <label for=\"ip_filter_team\" class=\"ui-sr-only\" data-i18n=\"dash.acc.ip_col_team\">팀</label>
            <select id=\"ip_filter_team\"><option value=\"\" data-i18n=\"dash.acc.ip_allteam\">전체 팀</option></select>
            <label for=\"ip_filter_cat\" class=\"ui-sr-only\" data-i18n=\"dash.acc.ip_col_cat\">용도</label>
            <select id=\"ip_filter_cat\"><option value=\"\" data-i18n=\"dash.acc.ip_allcat\">전체 용도</option></select>
            <span class=\"count\" id=\"ip_count\" aria-live=\"polite\"></span>
            <button type=\"button\" class=\"ui-btn\" id=\"acc_ip_csv_btn\" data-i18n=\"dash.acc.ip_csv\">선별 CSV</button>
          </div>
          <div id=\"acc_ip_list\"><span class=\"empty\" data-i18n=\"dash.dyn.loading\">로딩 중…</span></div>
        </div>
      </section>
    </div>

"""
