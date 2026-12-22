    const defaultPreferences = window.__MORI__.defaultPreferences;
    const cardLabels = window.__MORI__.cardLabels;
    const sectionLabels = window.__MORI__.sectionLabels;
    const guideLabels = window.__MORI__.guideLabels;
    const nlqGuideExamples = window.__MORI__.nlqGuideExamples;
    const overviewCardsEl = document.getElementById('overview_cards');
    const sourceCoverageEl = document.getElementById('source_coverage');
    const latestStatusEl = document.getElementById('latest_status');
    const riskSummaryEl = document.getElementById('risk_summary');
    const recentActivityEl = document.getElementById('recent_activity');
    const dashboardStatusEl = document.getElementById('dashboard_status');
    const nlqGuideListEl = document.getElementById('nlq_guide_list');
    // Triage
    const triageTableEl = document.getElementById('triage_table');
    const triageModalEl = document.getElementById('triage_modal');
    const triageModalAlertInfoEl = document.getElementById('triage_modal_alert_info');
    const triageModalStatusEl = document.getElementById('triage_modal_status');
    const triageModalAnalystEl = document.getElementById('triage_modal_analyst');
    const triageModalNoteEl = document.getElementById('triage_modal_note');
    const triageModalSaveEl = document.getElementById('triage_modal_save');
    const triageModalStatusLineEl = document.getElementById('triage_modal_status_line');
    // Incidents
    const incidentsListEl = document.getElementById('incidents_list');
    const incTitleEl = document.getElementById('inc_title');
    const incidentStatusEl = document.getElementById('incident_status');
    const incidentModalEl = document.getElementById('incident_modal');
    const incidentModalTitleEl = document.getElementById('incident_modal_title');
    const incidentModalInfoEl = document.getElementById('incident_modal_info');
    const incidentModalStatusEl = document.getElementById('incident_modal_status');
    const incidentModalNotesEl = document.getElementById('incident_modal_notes');
    const incidentModalNoteTextEl = document.getElementById('incident_modal_note_text');
    const incidentModalAnalystEl = document.getElementById('incident_modal_analyst');
    const incidentModalStatusLineEl = document.getElementById('incident_modal_status_line');

    let userPreferences = JSON.parse(JSON.stringify(defaultPreferences));
    let dashboardDetails = {};
    let _lastOverviewData = {};
    let _panelEditOpen = false;
    let _panelSaveTimer = null;
    let currentTriageAlertId = null;
    let currentIncidentId = null;
    let triageDataCache = {};
    // 상태색은 공용 상태표(api/_ui_kit.py → MoriUI.statusBadge)에서 — 화면별 색 표 제거 (#redesign-georu 2단계)
    // 공용 도우미는 ui-kit.js(MoriUI) — 늘 이 파일보다 먼저 실린다. tt 는 {변수} 치환까지 (window.t 와 같음)
    const tt = (k, f, vars) => window.t(k, f, vars);
    const escapeHtml = MoriUI.esc;
    const formatTime = MoriUI.fmtTime;   // 'YYYY-MM-DD HH:mm:ss' (현지 시각, 언어와 무관)
    // 상태 줄 한 칸 — tone 이 있으면 알림 띠(MoriUI.note), 없으면 글자만('저장 중…' 같은 진행 글자 · '' 면 지움)
    // 검색칸 입력은 멈춘 뒤 150ms 에 한 번 그린다 (글자마다 표 전체를 다시 그리지 않게)
    const _debounce = (fn, ms = 150) => { let h = 0; return (...a) => { clearTimeout(h); h = setTimeout(() => fn(...a), ms); }; };
    function _note(el, tone, text) { if (!el) return; if (tone) MoriUI.note(el, tone, text); else el.textContent = text || ''; }
    // '읽는 법' — 카드 위에 늘 펼쳐 두던 안내 띠 대신 옅은 단추 하나. 누르면 도움말 서랍(MoriUI.help)의 그 절로
    function _howto(sec) {
      return `<p class="help-link"><button type="button" class="ui-btn subtle sm" data-help-open data-help-sec="${escapeHtml(sec)}">${MoriUI.icon('nav_help')}<span>${escapeHtml(tt('dash.help.howto', '읽는 법'))}</span></button></p>`;
    }
    document.addEventListener('click', (e) => {
      const b = e.target.closest && e.target.closest('[data-help-open]');
      if (!b) return;
      e.preventDefault();
      const sec = b.getAttribute('data-help-sec');
      Promise.resolve(MoriUI.help.open(undefined, b)).then(() => {
        const el = sec && document.querySelector(`.ui-panel.is-open [data-help-sec="${sec}"]`);
        if (el) { el.scrollIntoView({ block: 'start' }); el.classList.add('is-target'); }
      });
    });
    // 상대 시간 ('3분 전' · '2일 전') — 정확한 시각은 부르는 쪽이 title 로 단다. 30일이 넘으면 날짜
    function _relTime(v) {
      if (!v) return '-';
      const d = new Date(String(v).replace(' ', 'T'));
      if (isNaN(d.getTime())) return formatTime(v);
      const m = Math.round((Date.now() - d.getTime()) / 60000);
      if (m < 1) return tt('dash.rel.now', '방금');
      if (m < 60) return tt('dash.rel.min', '{n}분 전', { n: m });
      const h = Math.round(m / 60);
      if (h < 24) return tt('dash.rel.hour', '{n}시간 전', { n: h });
      const dd = Math.round(h / 24);
      if (dd < 30) return tt('dash.rel.day', '{n}일 전', { n: dd });
      return formatTime(v).slice(0, 10);
    }

    // ── 전역 함수 노출 (onclick 속성에서 직접 호출 함수 선언은 호이스팅됨) ──
    window.switchTab         = switchTab;
    window.switchAssetTab    = switchAssetTab;
    window.downloadAssetsCSV = downloadAssetsCSV;
    window.onDemandRefresh   = onDemandRefresh;
    window.filterAssetTable  = filterAssetTable;
    window.openTriageModal   = openTriageModal;
    window.openIncidentModal = openIncidentModal;
    // (openOwnerModal · closeOwnerModal · openPlanModal · closePlanModal 대입은 8단계에서 지웠다 — 인라인 처리기가 사라졌고 M2 는 삭제, D2)
    window.loadTriage        = loadTriage;
    window.loadIncidents     = loadIncidents;
    window.loadAssets        = loadAssets;
    window.loadDashboard     = loadDashboard;
    window.buildGuideSubTabs = buildGuideSubTabs;
    window.switchGuideTab    = switchGuideTab;
    window.logUserAction     = logUserAction;

    // ── 공통 자동 갱신 (탭별 주기 선택 + 브라우저 저장) ───────────────────────
    // 새 탭에 붙이는 법: 탭 HTML 에 <select id="X_refresh_sec"> (dash.autorefresh.* 키 재사용)
    // 를 넣고 여기서 createAutoRefresh({key,panelId,selectId,onTick}) 한 번 호출하면 끝.
    const AUTO_REFRESH_ALLOWED = [0, 30, 60, 180];   // 끄기 / 30초 / 1분 / 3분
    const AUTO_REFRESH_DEFAULT = 30;

    function createAutoRefresh({ key, panelId, selectId, onTick, isPaused = null, defaultSec = AUTO_REFRESH_DEFAULT }) {
      const storeKey = `mori.${key}.refreshSec`;
      let timer = null;

      function stop() { if (timer) { clearInterval(timer); timer = null; } }

      function readSec() {
        const el = document.getElementById(selectId);
        const raw = el ? el.value : window.localStorage?.getItem(storeKey);
        const sec = parseInt(raw, 10);
        // 저장값이 손상됐거나 허용 목록 밖이면 기본값으로 안전 복귀
        return AUTO_REFRESH_ALLOWED.includes(sec) ? sec : defaultSec;
      }

      function start() {
        stop();
        const sec = readSec();
        if (!sec) return;                     // 끄기
        timer = setInterval(() => {
          const panel = document.getElementById(panelId);
          if (!panel || !panel.classList.contains('active')) { stop(); return; }  // 탭 이탈 시 해제
          if (isPaused && isPaused()) return;                                     // 처리 중이면 건너뜀
          onTick();
        }, sec * 1000);
      }

      // 저장된 선택을 셀렉트에 반영하고, 바꾸면 즉시 적용한다.
      const el = document.getElementById(selectId);
      if (el) {
        const saved = parseInt(window.localStorage?.getItem(storeKey), 10);
        if (AUTO_REFRESH_ALLOWED.includes(saved)) el.value = String(saved);
        el.addEventListener('change', () => {
          try { window.localStorage?.setItem(storeKey, el.value); } catch (e) { /* 저장 불가 환경 무시 */ }
          start();
        });
      }
      return { start, stop };
    }

    // ── Tab Navigation ─────────────────────────────────────────────────────
    function logUserAction(action, detail) {
      fetch('/admin/action-audit-log', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ action, detail }),
      }).catch(() => {});
    }

    function switchTab(tabName) {
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      // 상단 탭 + 하단 탭 모두 active 동기화
      document.querySelectorAll('.tabs-nav button, .bottom-nav button').forEach(b => b.classList.remove('active'));
      const panel = document.getElementById(`tab_${tabName}`);
      if (panel) panel.classList.add('active');
      document.querySelectorAll(`[data-tab="${tabName}"]`).forEach(b => b.classList.add('active'));
      // 페이지 상단으로 스크롤 (모바일에서 탭 전환 시 편의)
      window.scrollTo({ top: 0, behavior: 'smooth' });
      logUserAction('TAB_SWITCH', tabName);
      if (tabName === 'dashboard') _refreshHomeIfStale();   // 다른 탭은 돌아올 때마다 새로 받는다 — 홈만 첫 로딩 값이 남던 것
      if (tabName === 'triage') loadTriage();
      if (tabName === 'incidents') loadIncidents();
      if (tabName === 'assets') loadAssets();
      if (tabName === 'compliance') loadCompliance();
      if (tabName === 'accounts') loadAccountsGov();
      if (tabName === 'guides') {
        buildGuideSubTabs();
        if (currentGuideId) switchGuideTab(currentGuideId);
      }
    }

    // i18n: re-render the active tab's dynamic content when the language changes
    window.onLangChange = function() {
      const activeBtn = document.querySelector('.tabs-nav button.active');
      const tab = activeBtn ? activeBtn.dataset.tab : 'dashboard';
      try {
        if (tab === 'dashboard') {
          // 받아 둔 요약으로 히어로 · 인프라 · 작업 큐까지 모두 다시 그린다 (다시 받지 않음). 아직 못 받았으면 받는다
          if (_dashData) _renderDashboard(true); else loadDashboard();
          // 패널 편집이 열려 있으면 applyI18n 이 되돌린 단추 글자와 체크 이름을 새 언어로 다시 맞춘다
          if (_panelEditOpen) { try { renderPanelEditor(); } catch (e) {} }
          if (_canViewAccounts()) { try { _accLangChange(); } catch (e) {} }
        }
        else if (tab === 'triage') { if (_triageLoadedOnce) _triageLangChange(); else loadTriage(); }
        else if (tab === 'incidents') { if (_incLoadedOnce) _incLangChange(); else loadIncidents(); }
        else if (tab === 'assets') _assetLangChange();     // 받아 둔 자산 · 위험 요약으로 다시 그리기만
        else if (tab === 'compliance') _cmpLangChange();   // 받은 값이 있으면 다시 그리기만 (9단계 B15)
        else if (tab === 'accounts') _accLangChange();
        else if (tab === 'guides') { buildGuideSubTabs(); if (currentGuideId) switchGuideTab(currentGuideId); }
        // 통제 카탈로그 트리는 언어 전환 시 다시 그려야 한/영이 반영됨 (admin·security) — 받은 값이 있으면 다시 받지 않는다 (9단계 B15)
        if (_ctlTree) _renderControlTree();
      } catch (e) { /* re-render best-effort */ }
    };


    function setSectionVisible(key, visible) {
      const element = document.getElementById(`${key}_section`);
      if (!element) return;
      element.classList.toggle('hidden', !visible);
    }

    function applyUserPreferences() {
      const sections = userPreferences.sections || {};
      Object.keys(sectionLabels).forEach((key) => setSectionVisible(key, sections[key] !== false));
    }

    // 현황 블록(요약 카드 상세 모달 · 호스트 · 위험 요약 표 · 최근 활동)은 overview.js 공용 — 대시보드는 카드 이름 · Grafana 링크만 넘긴다
    const _ov = MoriOverview.create({
      cardLabel: (key) => _cardLabel(key),
      captions: { latest_status: ['dash.card.latest_status', '호스트 최신 상태'], risk_summary: ['dash.card.risk_summary', '호스트별 위험 요약'] },
      activityLink: (item) => {                 // Grafana 링크 3단계(상세 · 제한 · 요약 글자). 주소는 safeHref 를 통과할 때만
        const href = MoriUI.safeHref(item.grafana_url);
        if (!href) return '';
        const a = (label) => `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`;
        if (_canViewGrafanaFull()) return a(tt('dash.dyn.grafana_full', 'Grafana 상세 로그'));
        if (_canViewGrafanaLimited()) return a(tt('dash.dyn.grafana_limited', 'Grafana 제한 보기'));
        return `<span title="${escapeHtml(tt('dash.dyn.grafana_no_access', '상세 로그 접근 권한 없음'))}">${escapeHtml(tt('dash.dyn.grafana_summary', '요약'))}</span>`;
      },
    });
    function showOverviewDetail(key) { _ov.showDetail(key, dashboardDetails); }

    // #redesign-georu 6단계 — 대시보드 홈: 공용 부품(MoriUI)으로 다시 짬. 계산식 · 역할 규칙은 그대로.
    let _allowedTabs = [];                    // /auth/me allowed_tabs — applyRoleBasedTabs 가 채운다. 비어 있으면(받기 전 · 실패) 막지 않는다
    function _canOpenTab(tab) {               // B7: 메뉴에 없는 탭으로 가는 링크를 만들지 않는다 (서버 권한과 무관, 보이는 것만 맞춤)
      if (tab === 'accounts') return _canViewAccounts();
      return !_allowedTabs.length || _allowedTabs.includes(tab);
    }
    function _gotoTab(spec) {                 // 'assets:trivy' · 'guides:zabbix_setup' · 'compliance'
      const [tab, sub] = String(spec || '').split(':');
      if (!tab || !_canOpenTab(tab)) return;
      switchTab(tab);
      if (tab === 'assets' && sub) switchAssetTab(sub);
      if (tab === 'guides' && sub && guideSubBtns[sub]) switchGuideTab(sub);
    }
    const _gotoAttr = (spec) => (_canOpenTab(String(spec).split(':')[0]) ? `data-goto="${spec}"` : '');   // '' → MoriUI.kpi 가 <div> 로 그림
    function _syncDashLinks() {               // 템플릿에 박힌 [data-goto] 버튼을 역할에 맞춰 숨김. applyRoleBasedTabs 끝에서 부른다
      document.querySelectorAll('#tab_dashboard button.ui-btn[data-goto]').forEach((b) => {
        if (b.id === 'hero_goto_risk') return;                       // 이 버튼은 renderSecurityHero 가 정한다
        b.classList.toggle('hidden', !_canOpenTab(b.getAttribute('data-goto').split(':')[0]));
      });
    }
    // 홈의 클릭은 여기 하나로 받는다 (템플릿 인라인 처리기 없음)
    document.getElementById('tab_dashboard')?.addEventListener('click', (e) => {
      const t = e.target;
      const g = t.closest('[data-goto]'); if (g) { _gotoTab(g.getAttribute('data-goto')); return; }
      const lv = t.closest('[data-risk-level]'); if (lv) { openRiskLevelModal(lv.getAttribute('data-risk-level')); return; }
      const ov = t.closest('[data-overview-key]'); if (ov) { showOverviewDetail(ov.getAttribute('data-overview-key')); return; }
      const w = t.closest('[data-infra-win]'); if (w) { setInfraWindow(w.getAttribute('data-infra-win')); return; }
      if (t.closest('[data-open-profile]')) { openProfileModal(); return; }
      if (t.closest('#acc_dash_csv_btn')) openCsvPreview({ title: tt('dash.acc.csv_preview_title', '계정 거버넌스 CSV 미리보기'), filename: 'mori-accounts-overview.csv', url: '/accounts/overview.csv' });
    });
    // [패널 편집] 은 상단 바 화면 동작, 고르는 상자는 슬라이드 패널 `layout`
    document.getElementById('panel_edit_toggle')?.addEventListener('click', () => togglePanelEdit());
    document.getElementById('panel_edit_box')?.addEventListener('click', (e) => { if (e.target.closest('#panel_layout_reset')) resetPanelLayout(); });
    document.getElementById('panel_edit_box')?.addEventListener('close', () => {          // ✕ · 딤 · Esc · [완료] 로 닫혀도 상태를 맞춘다
      _panelEditOpen = false;
      const btn = document.getElementById('panel_edit_toggle'); if (btn) btn.setAttribute('aria-expanded', 'false');
    });
    document.getElementById('panel_edit_box')?.addEventListener('change', (e) => {
      const i = e.target.closest('input[data-panel-kind]'); if (i) onPanelToggle(i.getAttribute('data-panel-kind'), i);
    });

    /* 보안 요약 히어로 역할별로 다르게.
       보안/어드민: 위험 KPI(클릭→드릴다운) + 위험 TOP.
       인프라/헬프데스크: 내 담당 서버 취약점 + 조치율(읽기 전용). */

    // 내 서버 취약점 · 조치율 — 서버 값(/assets 의 mine: 내 자산 판정 · 합 · 조치율). 화면은 표시만(J-05)
    function _myVulnSummary() {
      const m = _assetCache.mine || {};
      return { hosts: m.hosts || [], total: m.vulns_total || 0, done: m.vulns_actioned || 0, pct: m.actioned_pct };
    }

    /* 내 서버 취약점·조치율 배너 (인프라·헬프데스크도 열람) */
    // 내 서버 요약 줄 (#mine_summary) — 숫자는 서버(_myVulnSummary), 그리기만 공용 진행 막대. 톤(≥80 · ≥50 · 그 밖)은 표시 규칙(J-06)
    function _myServersVulnBanner() {
      const U = MoriUI;
      const s = _myVulnSummary();
      if (!s.total) return '';
      const tone = s.pct >= 80 ? 'success' : (s.pct >= 50 ? 'warning' : 'danger');
      const text = tt('dash.mine.remediation_summary', '내 서버 취약점 {n}건 · 조치 {m}건 ({p}%)', { n: s.total, m: s.done, p: s.pct });
      return `<p class="asset-mine-sum"><span>${escapeHtml(text)}</span>${U.progress(s.pct, { label: text, tone, small: true })}</p>`;
    }

    let _heroSeq = 0;
    // 히어로의 위험 요약 — 한 번 받아 두고(언어 전환 · 패널 다시 그리기는 다시 받지 않음) 새로고침 · 저장 뒤(force)에만 새로.
    // 결과는 _riskSummary (자산 탭 loadRiskMatrix 가 더 새 값을 넣었으면 그것)
    let _heroRiskPromise = null;
    function _fetchHeroRisk(force) {
      if (!_heroRiskPromise || force) {
        _heroRiskPromise = fetch('/vulnerabilities/risk-summary?source=trivy').then((r) => (r.ok ? r.json() : null)).catch(() => null)
          .then((d) => { _setRiskSummary(d || { failed: true, by_level: {}, items: [] }); });   // 실패는 0 이 아니라 '–'(J-03)
      }
      return _heroRiskPromise.then(() => _riskSummary);
    }
    async function renderSecurityHero(force) {
      const el = document.getElementById('security_hero_body');
      if (!el) return;
      const U = MoriUI;
      const seq = ++_heroSeq;                                                         // B9: 늦게 끝난 옛 호출이 덮어쓰지 않게
      document.getElementById('hero_goto_risk')?.classList.toggle('hidden', !(_canAssessRisk() && _canOpenTab('assets')));
      // summary 를 아직 못 받았으면(실패 포함) 0 이 아니라 '–' — 가짜 숫자 금지
      const ovNum = (o, k) => (Object.keys(o).length ? (o[k] ?? 0) : '–');
      if (_canAssessRisk()) {
        // 홈 위계(Phase B): 상태 띠(호스트 · 증적 공백 · 심사 준비)와 히어로 KPI 4칸을 KPI 한 줄(최대 5)로 합친다.
        //   증적 공백 · 심사 준비는 상태 띠와 같은 응답(받아 둔 약속 — 요청이 늘지 않음). 호스트 수는 아래 인프라 카드에 있다.
        //   '높음 위험'은 매우높음 칸의 둘째 줄로(숫자 그대로 · 칸 · 매트릭스에서 그 구간을 연다). 셋업 CTA 는 증적 공백 칸의 둘째 줄 링크로.
        const [risk, gapData, pdca] = await Promise.all([_fetchHeroRisk(force === true), _canViewEvidence() ? _fetchGaps() : Promise.resolve(null), _fetchHeadPdca()]);
        if (seq !== _heroSeq) return;
        const o = _lastOverviewData || {};                                            // await 뒤에 읽는다
        const bl = risk.by_level || {};
        const rk = (lv) => (risk.failed ? '–' : (bl[lv] || 0));                       // 위험 요약을 못 받았으면 0 이 아니라 '–'
        const vh = rk('매우높음'), hi = rk('높음'), al = ovNum(o, 'alerts_24h'), cv = ovNum(o, 'critical_vulns');
        const tiles = [];
        if (_canViewEvidence()) {
          const gapTotal = gapData ? gapData.total : 0;                               // 서버 합계(작업 큐 6종) — 화면에서 다시 더하지 않는다
          tiles.push({ label: tt('dash.stat.gap', '증적 공백'), value: gapData ? gapTotal : '–', unit: gapData ? tt('dash.dyn.unit_count', '건') : '', icon: 'data_checklist',
            tone: gapData ? (gapTotal > 0 ? 'danger' : 'success') : '', attrs: _gotoAttr('compliance'), title: _metricTip('gaps_total'),
            sub: gapData && _canOpenTab('compliance') ? (gapTotal > 0 ? tt('dash.stat.gap_go', '심사 준비에서 보기 →') : tt('dash.stat.cta_ready', '심사 준비 현황 →')) : '' });
        }
        if (pdca && pdca.total_checks > 0) {
          const sc = pdca.status_counts || {}, readiness = pdca.readiness_pct;   // 서버 값(준비율 = 통과 ÷ 전체 점검) — 심사 준비 링과 같은 필드
          tiles.push({ label: tt('dash.stat.ready', '심사 준비'), value: readiness, unit: '%', icon: 'people_shield',
            sub: U.t('dash.home.ready_sub', '점검 {t}개 중 통과 {p}개', { t: pdca.total_checks, p: sc.pass || 0 }), progress: readiness, attrs: _gotoAttr('compliance'), title: _metricTip('readiness_pct') });
        }
        // 톤은 공용 상태표(kind risk)를 따른다: 매우높음 = critical. 0건이면 톤 없음
        tiles.push(
          { label: tt('dash.hero.critical_risk', '매우높음 위험 (Trivy)'), value: vh, tone: vh > 0 ? 'critical' : '', icon: 'status_error', attrs: 'data-risk-level="매우높음"',
            sub: U.t('dash.hero.high_risk_sub', '높음 위험 {n}', { n: hi }), title: _metricTip('risk_trivy') },
          { label: tt('dash.hero.alerts', '24h 경보'), value: al, tone: al > 0 ? 'danger' : '', icon: 'status_bell', attrs: _gotoAttr('triage'), title: _metricTip('alerts_high_24h') },
          { label: tt('dash.hero.crit_vulns', 'Critical 취약점'), value: cv, tone: cv > 0 ? 'danger' : '', icon: 'status_warning',
            sub: tt('dash.home.all_sources', '모든 소스'), attrs: _gotoAttr('assets:trivy'), title: _metricTip('vulns_open_all') },   // B14: 모든 소스 합 — Trivy 탭은 그 일부
        );
        const kpis = U.kpis(tiles.slice(0, 5));
        const items = risk.items || [];
        const top = items.slice(0, 6).map((it, i) => ({ ...it, _rank: i + 1 }));
        // B15: 사람이 평가하지 않은 등급(자동 제안값)을 구분해 보인다 — 표시만 더함, 계산은 그대로
        const assessedTxt = U.t('dash.home.risk_assessed', '평가 완료 {a} / {t}', { a: risk.assessed ?? '–', t: risk.total ?? '–' });
        el.innerHTML = kpis
          + `<div class="dash-list-head"><span>${escapeHtml(tt('dash.hero.top_title', '위험 TOP'))} <small>· ${escapeHtml(tt('dash.hero.by_score', '위험점수순'))} · ${escapeHtml(assessedTxt)}</small></span>`
          + (_canOpenTab('assets') ? `<button type="button" class="ui-btn sm ghost" data-goto="assets:trivy">${escapeHtml(tt('dash.hero.view_all', '전체 보기 →'))}</button>` : '')
          + '</div><div id="hero_top_list"></div>';
        // 위험도(색 배지) 와 심각도(CVSS — 색 없는 칩)를 모양으로 나눈다. '자동 제안' 칩은 행에서 뺐다(머리줄 '평가 완료 n / m' 이 같은 뜻)
        U.table(document.getElementById('hero_top_list'), [
          { key: '_rank', label: tt('dash.home.col.rank', '순위'), num: true, cls: 'rank', mobile: 'hide' },
          { key: 'level', label: tt('dash.home.col.level', '위험도'), action: true, render: (it) => U.statusBadge('risk', it.level, { small: true }) },
          { key: 'cve', label: tt('dash.home.col.vuln', '취약점'), primary: true, render: (it) => `<strong class="nowrap">${escapeHtml(it.cve)}</strong><span class="sub">${escapeHtml(it.hostname)}</span>` },
          { key: 'severity', label: tt('dash.home.col.severity', '심각도'), render: (it) => U.chip(`CVSS · ${U.statusLabel('severity', it.severity)}`) },
          { key: 'score', label: tt('dash.hero.score', '위험점수'), num: true },
        ], { rows: top, mobile: 'cards', caption: tt('dash.hero.top_title', '위험 TOP'), empty: tt('dash.hero.no_risk', '평가 대상 취약점이 없습니다.'), emptyIcon: 'check', onRowClick: (it) => openRiskModal(it.vuln_id) });
      } else {
        // 인프라/헬프데스크: 내 담당 서버 취약점 + 조치율(위험등급 · 위험점수 없이)
        if (!_assetCache.mine) { try { const r = await fetch('/assets'); if (r.ok) { const a = await r.json(); _assetCache.trivy = a.trivy?.rows || []; _assetCache.mine = a.mine || null; } } catch (e) { /* 아래에서 '–' */ } }
        if (seq !== _heroSeq) return;
        const o = _lastOverviewData || {};
        const s = _myVulnSummary();                                                   // 서버 값(/assets 의 mine)
        const none = s.total === 0;                                                   // B8: 대상이 없으면 100% 가 아니라 '–'
        const pctTone = none ? '' : (s.pct >= 80 ? 'success' : (s.pct >= 50 ? 'warning' : 'danger'));   // 톤 기준 80 · 50 은 표시 규칙(J-06)
        const al = ovNum(o, 'alerts_24h');
        // 담당 서버가 하나도 없으면 '취약점 없음'(0건)이 아니라 '담당 서버가 아직 없어요' + [프로필 편집] (helpdesk 오해 방지)
        const noAssigned = !(_currentProfile.assigned_servers || []).length && !(_currentProfile.display_name || '').trim();
        if (_currentUserRole === 'auditor') {
          // 감사인: '내 서버 조치율'은 맞지 않는 내용 → 심사 준비 · 24h 경보 + 심사 준비로 가는 단추 (같은 받아 둔 응답)
          const pdca = await _fetchHeadPdca();
          if (seq !== _heroSeq) return;
          const tiles = [];
          if (pdca && pdca.total_checks > 0) {
            const sc = pdca.status_counts || {}, readiness = pdca.readiness_pct;
            tiles.push({ label: tt('dash.stat.ready', '심사 준비'), value: readiness, unit: '%', icon: 'people_shield', progress: readiness,
              sub: U.t('dash.home.ready_sub', '점검 {t}개 중 통과 {p}개', { t: pdca.total_checks, p: sc.pass || 0 }), attrs: _gotoAttr('compliance'), title: _metricTip('readiness_pct') });
          }
          tiles.push({ label: tt('dash.hero.alerts', '24h 경보'), value: al, tone: al > 0 ? 'danger' : '', icon: 'status_bell', attrs: _gotoAttr('triage') });
          el.innerHTML = U.kpis(tiles) + (_canOpenTab('compliance')
            ? `<div class="dash-list-head"><span>${escapeHtml(tt('dash.hero.auditor_hint', '심사 준비 탭에서 통제 · 증적 · 리포트를 확인하세요.'))}</span><button type="button" class="ui-btn sm" data-goto="compliance">${escapeHtml(tt('dash.stat.cta_ready', '심사 준비 현황 →'))}</button></div>` : '');
          return;
        }
        if (noAssigned && !s.total) {
          el.innerHTML = U.kpis([{ label: tt('dash.hero.alerts', '24h 경보'), value: al, tone: al > 0 ? 'danger' : '', icon: 'status_bell', attrs: _gotoAttr('triage') }])
            + `<div class="ui-empty i-inbox">${U.icon('data_inbox')}<span>${escapeHtml(tt('dash.hero.no_assigned', '담당 서버가 아직 없어요. 프로필에 담당 서버를 등록하면 여기에 조치 현황이 보여요.'))}</span>`
            + `<button type="button" class="ui-btn" data-open-profile>${escapeHtml(tt('dash.account.edit_profile', '프로필 편집'))}</button></div>`;
          return;
        }
        el.innerHTML = U.kpis([
          { label: tt('dash.hero.my_vulns', '내 서버 취약점'), value: s.total, tone: s.total ? 'danger' : '', icon: 'infra_server', attrs: _gotoAttr('assets:mine') },
          { label: tt('dash.hero.my_remediation', '내 서버 조치율'), value: none ? '–' : s.pct, unit: none ? '' : '%', tone: pctTone, icon: 'action_tool',
            sub: none ? '' : `${s.done} / ${s.total}`, progress: none ? null : s.pct, attrs: _gotoAttr('assets:mine'), title: _metricTip('my_vulns_actioned') },
          { label: tt('dash.hero.alerts', '24h 경보'), value: al, tone: al > 0 ? 'danger' : '', icon: 'status_bell', attrs: _gotoAttr('triage') },
        ]) + `<div class="dash-list-head"><span>${escapeHtml(tt('dash.hero.my_servers_title', '내 담당 서버 조치 현황'))}</span></div><div id="hero_my_list"></div>`;
        U.table(document.getElementById('hero_my_list'), [
          { key: 'hostname', label: tt('dash.home.col.host', '호스트'), render: (h) => `<strong>${escapeHtml(h.hostname)}</strong>` },
          { key: 'critical', label: U.statusLabel('severity', 'CRITICAL'), num: true },
          { key: 'high', label: U.statusLabel('severity', 'HIGH'), num: true },
          { key: 'pct', label: tt('dash.home.col.progress', '조치 진행'), value: (h) => h.pct,
            render: (h) => U.progress(h.pct, { small: true, label: h.hostname }) + `<span class="nowrap">${h.done}/${h.total} (${h.pct}%)</span>` },   // pct 는 서버 값
        ], { rows: s.hosts.slice(0, 6), empty: tt('dash.mine.no_vulns', '취약점 없음'), emptyIcon: 'check', mobile: 'cards', caption: tt('dash.hero.my_servers_title', '내 담당 서버 조치 현황'),
             onRowClick: (h) => openVulnListModal(h.host_id) });
      }
    }
    window.renderSecurityHero = renderSecurityHero;

    /* 첫 방문 안내: 연결된 데이터 소스가 하나도 없을 때만 "무엇부터 하면 되는지" 안내.
       판정은 서버(/dashboard/summary overview.is_empty) — 가짜 상태 아님.
       비어 있지 않으면 안내를 숨기고 평소 대시보드를 그대로 보여준다. */
    function renderFirstRunGuide() {
      const box = document.getElementById('mori_first_run');
      if (!box) return;
      const o = _lastOverviewData || {};
      const empty = o.is_empty === true;                // 서버 판정(보고 중인 소스 0 · 호스트 0 · 불러온 레코드 0)
      box.classList.toggle('hidden', !empty);
    }
    window.renderFirstRunGuide = renderFirstRunGuide;

    /* 상태 헤더 + 셋업 진행 레일 (시안 상단) — 전부 실데이터 바인딩, 가짜 숫자 없음.
       증적 층(증적 공백·통제) 판단은 히어로와 같은 정책으로 admin·security 만.
       실패해도 대시보드 안 깨지도록 각 fetch/전체를 try/catch 로 감쌈. */
    // 지표 정의 툴팁 — 서버 정의(services/metrics.py DEFINITIONS → ui.metric.<이름>)를 그대로 KPI 의 title 로
    const _metricTip = (name) => MoriUI.t('ui.metric.' + name, '');
    let _gapsPromise = null;
    function _fetchGaps(force) {              // B10: 상태 띠 · 작업 큐가 같은 응답을 쓴다
      if (!_canViewEvidence()) return Promise.resolve(null);         // 서버가 403 을 주는 역할은 부르지 않는다
      if (!_gapsPromise || force) _gapsPromise = fetch('/dashboard/evidence-gaps').then((r) => (r.ok ? r.json() : null)).catch(() => null);
      return _gapsPromise;
    }
    let _headPdcaPromise = null;
    function _fetchHeadPdca() {               // 상태 띠 · 셋업 레일의 심사 준비 숫자 — 받아 두고 새로고침에만 새로
      if (!_headPdcaPromise) _headPdcaPromise = fetch('/compliance/pdca').then((r) => (r.ok ? r.json() : null)).catch(() => null);
      return _headPdcaPromise;
    }
    async function renderMoriHeader() {
      const stripSec = document.getElementById('mori_state_strip');
      const railSec = document.getElementById('mori_setup_rail');
      if (!stripSec || !railSec) return;
      const hide = () => { stripSec.classList.add('hidden'); railSec.classList.add('hidden'); };
      // 증적층 열람 권한 없으면(인프라/헬프데스크) 표시하지 않음
      if (!_canAssessRisk()) { hide(); return; }
      const U = MoriUI;
      const o = _lastOverviewData || {};
      // 데이터가 아예 없으면(첫 방문) 헤더 숨김 — 첫 방문 안내 카드가 대신 뜬다
      if (o.is_empty === true) { hide(); return; }

      // ── 심사 준비 진행도 — 판정은 서버(/onboarding/readiness, B7). 예전엔 여기서 직접 판정해 테스트가 안 됐고
      //    "담당자 지정"이 소스 미매핑 수로 완료 판정됐다(B8) ──
      let rd = null;
      try { const r = await fetch('/onboarding/readiness'); if (r.ok) rd = await r.json(); } catch (e) { rd = null; }
      if (!rd || !Array.isArray(rd.steps)) { hide(); return; }
      const byId = Object.fromEntries(rd.steps.map((x) => [x.id, x]));
      const st = (id) => byId[id] || { done: false, count: 0 };

      // ── 상태 띠 — Phase B 홈 위계: 띠의 타일(증적 공백 · 심사 준비)은 히어로의 KPI 한 줄로 합쳤다(renderSecurityHero). 띠는 숨긴 채 둔다(요소 · id 유지) ──
      stripSec.classList.add('hidden');

      const steps = [
        { t: tt('dash.setup.s1','소스 연결'), c: tt('dash.setup.c1', '수집 기록이 있거나 호스트를 보고한 수집 소스가 1개 이상'), tab: 'assets', done: st('sources').done,
          s: st('sources').done ? tt('dash.setup.s1d', '보고 중인 소스 {n}개', { n: st('sources').count }) : tt('dash.setup.s1t','수집 소스 연결 필요') },
        { t: tt('dash.setup.s2','담당자 지정'), c: tt('dash.setup.c2', '수집된 서버·PC 모두에 담당자 지정'), tab: 'assets', done: st('owners').done,
          s: st('owners').count > 0 ? tt('dash.setup.s2_none', '담당자 없음 {n}대', { n: st('owners').count }) : tt('dash.setup.s2_ok', '담당자 지정 완료') },
        { t: tt('dash.setup.s3','통제 확인'), c: tt('dash.setup.c3', '통제 점검 결과(통과/실패 판정)가 1건 이상'), tab: 'compliance', done: st('controls').done,
          s: st('controls').done ? tt('dash.setup.s3d', '{n}개 점검', { n: st('controls').count }) : tt('dash.setup.s3t','통제 카탈로그 확인') },
        { t: tt('dash.setup.s4','공백 조치'), c: tt('dash.setup.c4', '오늘의 작업 큐(증적 공백) 합계 0'), tab: 'compliance', done: st('gaps').done,
          s: st('gaps').count > 0 ? tt('dash.setup.s4t', '{n}건 남음', { n: st('gaps').count }) : tt('dash.setup.s4d','증적 공백 없음') },
        { t: tt('dash.setup.s5','심사 리포트'), c: tt('dash.setup.c5', '증적 공백 0 이고 점검 실패·경고 0'), tab: 'compliance', done: st('report').done,
          s: st('report').done ? tt('dash.setup.s5d','내려받기 가능') : tt('dash.setup.s5t','공백 0건에 열림') },
      ];
      let nowSet = false;
      const doneCount = rd.done, totalSteps = rd.total;      // 서버가 센 값 — 화면에서 다시 세지 않는다
      const goHint = tt('dash.setup.go','클릭하면 이동');
      const railBody = document.getElementById('mori_setup_rail_body');
      if (railBody) {
        railBody.innerHTML = U.stepper(steps.map((st) => {
          let state = 'todo';
          if (st.done) state = 'done'; else if (!nowSet) { state = 'now'; nowSet = true; }
          const go = _gotoAttr(st.tab);
          // 판정 기준을 툴팁에(B7) — 무엇이 되면 완료인지 화면에서 바로 보인다
          const tip = `${st.t} — ${st.c}` + (go ? ` · ${goHint}` : '');
          return { title: st.t, sub: st.s, state, attrs: (go ? `${go} ` : '') + `title="${escapeHtml(tip)}"` };
        }), { label: tt('dash.setup.title', '심사 준비 진행도') });
        railBody.classList.toggle('hidden', doneCount === totalSteps);   // D2: 다 끝나면 머리줄만
      }
      const pctEl = document.getElementById('mori_setup_pct'), noteEl = document.getElementById('mori_setup_note');
      if (pctEl) { pctEl.textContent = `${doneCount} / ${totalSteps} · ${rd.pct}%`; pctEl.title = _metricTip('readiness_steps'); }
      const nowStep = steps.find((s) => !s.done);
      if (noteEl) noteEl.textContent = nowStep
        ? tt('dash.setup.note', '— 다음: {t}', { t: nowStep.t })
        : tt('dash.setup.note_done','— 모든 단계 완료');
      railSec.classList.remove('hidden');
    }
    window.renderMoriHeader = renderMoriHeader;

    /* 빈 상태 CTA 공용: 통제 카탈로그(통제 상태 편집)를 열고 스크롤 — '통제 상태 채우기' 이동처.
       심사 준비 게이지·SoA 등 '통제 상태를 채우면…' 안내가 실제 동작으로 이어지게 한다. */
    function openControlCatalog() {
      try {
        switchTab('compliance');
        // #redesign-georu 9단계 D3: 하위 탭 '통제 카탈로그' 를 고른다(증적 권한이 없으면 _cmpSwitch 가 '할 일' 로)
        if (document.getElementById('cmp_tabs')) _cmpSwitch('catalog');
        const card = document.getElementById('control_tree_card');
        if (card && !card.classList.contains('hidden')) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } catch (e) { /* 헤드리스 등 — 이동만 못 함 */ }
    }
    window.openControlCatalog = openControlCatalog;

    /* 인프라 현황 위젯 24h/12h 전환 + Zabbix/Wazuh 딥링크 (대시보드=인프라 뷰) */
    let _infraWindow = '24h';
    function setInfraWindow(w) {
      _infraWindow = w === '12h' ? '12h' : '24h';
      // B2: 고른 쪽은 aria-pressed 로만 표시 (.ui-seg 가 모양을 맡는다 — 인라인 색 없음)
      document.getElementById('infra_win_24')?.setAttribute('aria-pressed', String(_infraWindow === '24h'));
      document.getElementById('infra_win_12')?.setAttribute('aria-pressed', String(_infraWindow === '12h'));
      renderInfraStatus();
    }
    window.setInfraWindow = setInfraWindow;
    function renderInfraStatus() {
      const el = document.getElementById('infra_status_body');
      if (!el) return;
      const U = MoriUI;
      const o = _lastOverviewData || {};
      const off = o.offline_hosts ?? 0, unk = o.unknown_hosts ?? 0;
      const alertsWin = _infraWindow === '12h' ? (o.alerts_12h ?? 0) : (o.alerts_24h ?? 0);
      // 원본 도구 링크는 타일 아래 한 줄로 (타일 안에 두지 않는다)
      const ext = (url, name) => (url ? `<a class="ui-btn sm ghost" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${U.icon('nav_external')}${escapeHtml(name)}</a>` : '');
      const links = ext(ZABBIX_URL, 'Zabbix') + ext(WAZUH_URL, 'Wazuh');
      // 톤: 0 보다 클 때만. 미상은 kind host 표(unknown = warning)를 따른다
      el.innerHTML = '<div class="ui-kpis sm">' + [
        { label: tt('dash.infra.online', '온라인'), value: o.online_hosts ?? 0, icon: 'status_success' },
        { label: tt('dash.infra.offline', '오프라인'), value: off, tone: off ? 'danger' : '', icon: 'status_error' },
        { label: tt('dash.infra.unknown', '알 수 없음'), value: unk, tone: unk ? 'warning' : '', icon: 'status_warning' },
        { label: _infraWindow === '12h' ? tt('dash.infra.alerts_12', '경보 12h') : tt('dash.infra.alerts_24', '경보 24h'), value: alertsWin, tone: alertsWin ? 'danger' : '', icon: 'status_bell' },
      ].map(U.kpi).join('') + '</div>'
        + (links ? `<div class="dash-links"><span>${escapeHtml(tt('dash.home.links', '원본 도구에서 보기'))}</span>${links}</div>` : '');
    }
    window.renderInfraStatus = renderInfraStatus;

    function renderOverview(overview) {
      if (!overview || typeof overview !== 'object') overview = {};
      _lastOverviewData = overview;
      renderSecurityHero();
      try { renderFirstRunGuide(); } catch (e) {}
      try { renderMoriHeader().catch(function () {}); } catch (e) {}
      renderInfraStatus();
      _renderOverviewCards();
    }
    // 카드 · 패널 이름: 번역 키가 없으면 서버가 준 이름(cardLabels · sectionLabels)으로
    const _cardLabel = (key) => tt('dash.home.card.' + key, cardLabels[key] || key);
    const _sectionLabel = (key) => tt('dash.home.section.' + key, sectionLabels[key] || key);
    function _renderOverviewCards() {             // B10: 패널 편집의 카드 체크는 이것만 부른다 (API 다시 받지 않음)
      if (!overviewCardsEl) return;
      const U = MoriUI, ov = _lastOverviewData || {};
      const n = (k) => ov[k] ?? 0;
      // [키, 값, 아래 글자, 톤(0 보다 클 때만), 아이콘]
      const cards = [
        ['total_hosts', n('total_hosts'), U.t('dash.home.card_sub.total_hosts', '온라인 {on} · 알 수 없음 {unk}', { on: n('online_hosts'), unk: n('unknown_hosts') }), '', 'infra_server'],
        ['offline_hosts', n('offline_hosts'), tt('dash.dyn.sub.offline', '즉시 확인 대상'), n('offline_hosts') ? 'danger' : '', 'status_error'],
        ['alerts_24h', n('alerts_24h'), tt('dash.home.card_sub.alerts_24h', '높음 + 치명'), n('alerts_24h') ? 'danger' : '', 'status_bell'],
        ['critical_vulns', n('critical_vulns'), U.t('dash.home.card_sub.critical_vulns', '높음 {n}', { n: n('high_vulns') }), n('critical_vulns') ? 'danger' : '', 'status_warning'],
        ['sources_reporting', n('sources_reporting'), (Array.isArray(ov.sources_reporting_list) && ov.sources_reporting_list.length) ? ov.sources_reporting_list.join(' / ') : '-', '', 'status_activity'],
        ['sources_healthy', n('sources_healthy'), U.t('dash.dyn.sub.sources_healthy', '보고 중 {n}개 가운데', { n: n('sources_reporting') }), '', 'status_success'],
        ['ingested_records', n('ingested_records'), tt('dash.home.card_sub.ingested_records', '경보 + 취약점 + 질의 + 관측 · 누적 아님'), '', 'nav_list'],
      ].filter(([key]) => (userPreferences.cards || {})[key] !== false);
      // 카드가 모두 꺼져 있으면(기본값) 줄 자체를 숨긴다
      overviewCardsEl.classList.toggle('hidden', !cards.length);
      overviewCardsEl.innerHTML = cards.map(([key, value, sub, tone, icon]) =>
        U.kpi({ label: _cardLabel(key), value, sub, tone, icon, attrs: `data-overview-key="${escapeHtml(key)}"` })).join('');
    }

    /* 패널 편집: 사용자가 직접 표시할 카드/패널을 선택 (개인별 자동 저장) */
    function togglePanelEdit() {
      if (MoriUI.panel.isOpen('layout')) { MoriUI.panel.close('layout'); return; }
      renderPanelEditor();
      _panelShow('layout', {}).then((ok) => {
        if (!ok) return;
        _panelEditOpen = true;
        const btn = document.getElementById('panel_edit_toggle'); if (btn) btn.setAttribute('aria-expanded', 'true');
      });
    }
    window.togglePanelEdit = togglePanelEdit;

    /* 패널 사이즈 자유조절 네이티브 드래그 리사이즈 + localStorage 영속(브라우저별) */
    const _DASH_W_KEY = 'mori_panel_widths';
    let _panelWTimer = null;
    function _applyPanelWidths() {
      let saved = {};
      try { saved = JSON.parse(localStorage.getItem(_DASH_W_KEY) || '{}'); } catch (e) {}
      document.querySelectorAll('#dash_grid > section').forEach((sec) => {
        if (saved[sec.id]) sec.style.width = saved[sec.id] + 'px';
      });
    }
    function _savePanelWidths() {
      const w = {};
      // 사용자가 드래그해 inline width 가 잡힌 패널만 저장(리플로우 폭은 저장하지 않음)
      document.querySelectorAll('#dash_grid > section').forEach((sec) => {
        if (sec.style.width) w[sec.id] = parseInt(sec.style.width, 10);
      });
      try { localStorage.setItem(_DASH_W_KEY, JSON.stringify(w)); } catch (e) {}
    }
    function resetPanelLayout() {
      try { localStorage.removeItem(_DASH_W_KEY); } catch (e) {}
      document.querySelectorAll('#dash_grid > section').forEach((sec) => { sec.style.width = ''; });
      if (dashboardStatusEl) {
        dashboardStatusEl.textContent = tt('dash.panel.layout_reset', '패널 크기 초기화됨');
      }
    }
    // 드래그(마우스 업) 후 잠시 뒤 저장
    document.addEventListener('mouseup', () => {
      if (_panelWTimer) clearTimeout(_panelWTimer);
      _panelWTimer = setTimeout(_savePanelWidths, 300);
    });
    _applyPanelWidths();

    function renderPanelEditor() {
      // 체크의 change 는 #panel_edit_box 위임 리스너가 받는다 (data-panel-kind · data-panel-key)
      const mk = (key, label, kind, on) => `<label class="ui-check"><input type="checkbox" data-panel-kind="${kind}" data-panel-key="${escapeHtml(key)}"${on ? ' checked' : ''} /><span>${escapeHtml(label)}</span></label>`;
      const cardsEl = document.getElementById('panel_edit_cards');
      const sectionsEl = document.getElementById('panel_edit_sections');
      if (cardsEl) {
        cardsEl.innerHTML = Object.keys(cardLabels)
          .map((key) => mk(key, _cardLabel(key), 'card', (userPreferences.cards || {})[key] !== false))
          .join('');
      }
      if (sectionsEl) {
        sectionsEl.innerHTML = Object.keys(sectionLabels)
          .map((key) => mk(key, _sectionLabel(key), 'section', (userPreferences.sections || {})[key] !== false))
          .join('');
      }
    }

    function onPanelToggle(kind, input) {
      const checked = !!input.checked, key = input.getAttribute('data-panel-key');
      if (kind === 'card') {
        (userPreferences.cards = userPreferences.cards || {})[key] = checked;
        _renderOverviewCards();
      } else {
        (userPreferences.sections = userPreferences.sections || {})[key] = checked;
        setSectionVisible(key, checked);
        // 미니 카드 셋이 모두 꺼져 있었으면 /assets 를 받지 않았을 수 있다 → 켤 때 한 번 받는다
        if (checked && _FLEET_SECTIONS.includes(key)) loadFleetStatus();
      }
      savePanelPreferences();
    }

    function savePanelPreferences() {
      if (_panelSaveTimer) clearTimeout(_panelSaveTimer);
      _panelSaveTimer = setTimeout(async () => {
        try {
          const response = await fetch('/dashboard/preferences', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ user_dashboard: { cards: userPreferences.cards || {}, sections: userPreferences.sections || {} } }),
          });
          dashboardStatusEl.textContent = response.ok
            ? tt('dash.panel.saved', '패널 설정 저장됨')
            : `${tt('dash.panel.save_fail', '패널 설정 저장 실패')}: HTTP ${response.status}`;
        } catch (error) {
          dashboardStatusEl.textContent = `${tt('dash.panel.save_fail', '패널 설정 저장 실패')}: ${error.message}`;
        }
      }, 400);
    }

    // #redesign-georu 6단계 — 아래 보조 패널 4개: 공용 표(MoriUI.table) · 타임라인. 열 머리 · 상태는 번역 키 + 상태 배지
    function renderSourceCoverage(items) {      // 수집 소스 현황 — 수집기 상태(collector) + 오래됨 배지
      const U = MoriUI; if (!sourceCoverageEl) return;
      U.table(sourceCoverageEl, [
        { key: 'source', label: tt('dash.home.col.source', '소스'), sortable: true, render: (s) => U.chip(s.source || '-') },
        { key: 'host_count', label: tt('dash.home.col.hosts', '호스트 수'), num: true, sortable: true },
        { key: 'status', label: tt('dash.home.col.status', '상태'), render: MoriOverview.collectorBadges },
        { key: 'last_success_at', label: tt('dash.home.col.last_success', '마지막 성공'), cls: 'muted nowrap', render: (s) => escapeHtml(formatTime(s.last_success_at)) },
        { key: 'last_error_at', label: tt('dash.home.col.last_error', '마지막 오류'), cls: 'muted nowrap', render: (s) => (s.last_error_at ? escapeHtml(formatTime(s.last_error_at)) : '-') },
        { key: 'records_collected', label: tt('dash.home.col.records', '레코드'), num: true },
      ], { rows: items || [], empty: tt('dash.dyn.empty.source_alias', '아직 연결된 source alias가 없습니다.'), caption: tt('dash.card.source_coverage', '수집 소스 현황') });
    }

    function renderLatestStatus(items) { _ov.renderLatestStatus(latestStatusEl, items); }
    function renderRiskSummary(items) { _ov.renderRiskSummary(riskSummaryEl, items); }
    function renderRecentActivity(items) { _ov.renderRecentActivity(recentActivityEl, items); }

    // 결과 · 오류 알림(버튼 1개) — 옛 #info_modal(.guide-dialog) 대신 공용 모달. NLQ 패널 위에 한 층으로 뜬다
    function showInfoModal(title, message) {
      return MoriUI.modal({ title, body: `<p class="m-text">${escapeHtml(message == null ? '' : String(message))}</p>`,
        actions: [{ label: tt('dash.f.confirm', '확인'), kind: 'primary', value: true }] });
    }

    // --- NLQ 예시 ▾ (팝오버 — 고르면 입력칸에 채우고 닫힘. 옛 #nlq_guide_modal 대신) ---
    let _nlqExMenu = null;
    // 예시 한 줄 — 서버가 준 {id, params, text}(이 환경의 실제 호스트 · 소스로 채운 것). id 로 번역 문장을 찾고 같은 자리표시자를 채운다
    function _nlqExText(ex) {
      if (!ex) return '';
      if (typeof ex === 'string') return ex;
      return MoriUI.t('dash.dyn.nlq_ex.' + ex.id, ex.text || '', ex.params || {});
    }
    function _nlqExRender() {
      nlqGuideListEl.innerHTML = `<div class="ui-menu-title">${escapeHtml(tt('dash.modal.guide_copy', '아래 예시를 클릭하면 입력창에 바로 채워집니다.'))}</div>`
        + nlqGuideExamples.map((ex, idx) => `<button type="button" class="ui-menu-item nlq-guide-chip" role="menuitem" data-idx="${idx}">${escapeHtml(_nlqExText(ex))}</button>`).join('');
    }
    function openNlqGuideModal() {                   // 옛 이름 유지 — 해석이 안 될 때도 부른다
      _nlqExRender();
      if (_nlqExMenu && !_nlqExMenu.isOpen()) _nlqExMenu.open();
    }
    nlqGuideListEl.addEventListener('click', (e) => {
      const btn = e.target.closest('.nlq-guide-chip');
      if (!btn) return;
      const idx = Number(btn.dataset.idx);
      nlqTextarea.value = _nlqExText(nlqGuideExamples[idx]);
      lastInterpretedPayload = null;
      nlqInterpretResult.textContent = '';
      nlqTextarea.focus();
    });
    // --- NLQ section ---
    // NLQ 요소들은 script 태그 이후 dialog 안에 있으므로 스크립트 실행 시점에는 존재하지 않음.
    // 변수는 let으로 선언하고 DOMContentLoaded에서 할당·핸들러 등록 (아래 참조).
    let nlqTextarea = null;
    let nlqInterpretBtn = null;
    let nlqRunBtn = null;
    let nlqCsvBtn = null;
    let nlqInterpretResult = null;
    let nlqResultArea = null;
    let lastInterpretedPayload = null;

    async function runNlqQuery(format) {
      const text = nlqTextarea.value.trim();
      if (!text) { showInfoModal(tt('dash.dyn.nlq.need_input_title', '입력 필요'), tt('dash.dyn.nlq.need_input_msg', '질의할 내용을 입력해 주세요.')); return null; }
      let payload = lastInterpretedPayload;
      if (!payload) {
        // auto-interpret first
        try {
          const res = await fetch('/interpret', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({text}) });
          const data = await res.json();
          if (!res.ok) { showInfoModal(tt('dash.dyn.nlq.interpret_err', '해석 오류'), data.detail || String(res.status)); return null; }
          payload = { intent: data.intent, scope: data.scope || {time_range:'24h'}, filters: data.filters || {} };
          lastInterpretedPayload = payload;
          nlqInterpretResult.textContent = `${tt('dash.dyn.nlq.interpret_result', '해석 결과')}: ${data.intent}`;
        } catch (err) { showInfoModal(tt('dash.dyn.nlq.interpret_err', '해석 오류'), err.message); return null; }
      }
      try {
        const url = format === 'csv' ? '/query?format=csv' : '/query';
        const res = await fetch(url, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload) });
        if (format === 'csv') {
          if (!res.ok) { showInfoModal(tt('dash.dyn.err_generic', '오류'), await MoriUI.respDetail(res)); return null; }
          const blob = await res.blob();
          const cd = res.headers.get('content-disposition') || '';
          const match = cd.match(/filename="([^"]+)"/);
          const filename = match ? match[1] : 'mori-query.csv';
          const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = filename; a.click();
          return 'csv_downloaded';
        }
        const data = await res.json();
        if (!res.ok) { showInfoModal(tt('dash.dyn.nlq.query_err', '질의 오류'), data.detail || String(res.status)); return null; }
        return data;
      } catch (err) { showInfoModal(tt('dash.dyn.err_generic', '오류'), err.message); return null; }
    }

    function renderNlqResult(result) {
      const evidence = result.evidence || [];
      const summary = result.summary || '';
      const count = result.meta?.count ?? evidence.length;
      if (!evidence.length) {
        // 0건은 알림창 대신 결과 칸에 빈 상태 (패널 위에 모달을 띄우지 않음)
        nlqResultArea.innerHTML = MoriUI.empty(summary || tt('dash.dyn.nlq.no_result_msg', '조건에 맞는 데이터가 없습니다.'), { icon: 'search' });
        _amShow(nlqCsvBtn, false);
        return;
      }
      _amShow(nlqCsvBtn, true);
      // 결과 표 — 공용 표(정렬 · 쪽 넘김 · 좁은 화면 카드). 머리 글자도 번역
      nlqResultArea.innerHTML = (summary ? MoriUI.alert('info', summary) : '') + '<div id="nlq_result_table"></div>'
        + `<p class="hint">${escapeHtml(MoriUI.t('dash.dyn.nlq.total', '총 {n}건 조회됨', { n: count }))}</p>`;
      MoriUI.table(document.getElementById('nlq_result_table'), [
        { key: '_n', label: '#', num: true, mobile: 'hide', render: (ev) => String(evidence.indexOf(ev) + 1) },
        { key: 'source', label: tt('dash.nlq.col.source', '소스'), sortable: true, render: (ev) => MoriUI.chip(ev.source || '-') },
        { key: 'summary', label: tt('dash.nlq.col.summary', '요약'), primary: true, render: (ev) => escapeHtml(ev.summary || ev.raw_ref || '-') },
        { key: 'record_id', label: tt('dash.nlq.col.record', '레코드 ID'), cls: 'mono', mobile: 'hide', render: (ev) => escapeHtml(ev.record_id || '-') },
      ], { rows: evidence, pageSize: 25, mobile: 'cards', caption: tt('dash.nlq.result_caption', '질의 결과') });
    }

    // nlqRunBtn / nlqCsvBtn 핸들러는 DOMContentLoaded 블록에서 등록 (아래 참조)

    async function loadPreferences() {
      try {
        const response = await fetch('/dashboard/preferences');
        const data = await response.json();
        if (response.ok && data.user_dashboard) {
          // 저장된 설정을 기본값 '위에' 병합 — 사용자가 명시적으로 저장한 키만 우선하고,
          // 건드린 적 없는 키(새로 추가된 패널 포함)는 배포 기본값(기본 off)을 따른다.
          const saved = data.user_dashboard || {};
          userPreferences = {
            cards: Object.assign({}, defaultPreferences.cards, saved.cards || {}),
            sections: Object.assign({}, defaultPreferences.sections, saved.sections || {}),
            asset_columns: Object.assign({}, defaultPreferences.asset_columns, saved.asset_columns || {}),
            guides: Object.assign({}, defaultPreferences.guides, saved.guides || {}),
          };
        }
      } catch (error) {
        dashboardStatusEl.removeAttribute('data-i18n');
        dashboardStatusEl.textContent = `${tt('dash.home.prefs_fail', '화면 설정을 불러오지 못했습니다')}: ${error.message}`;
      }
      applyUserPreferences();
      // /ui#guides 로 바로 들어오면 설정을 받기 전에 가이드 목록이 그려진다 → 받은 뒤 다시 그려 숨긴 가이드가 보이지 않게 (B6 마무리)
      try {
        if (document.getElementById('tab_guides')?.classList.contains('active')) {
          buildGuideSubTabs();
          if (currentGuideId) switchGuideTab(currentGuideId);
        }
      } catch (e) { /* 가이드 탭이 아직 준비 전이면 무시 */ }
    }

    // PC · 서버 · 취약점 미니 카드 — /assets 의 건수만 KPI 타일로 채운다 (본문 3칸: <key>_body).
    const _FLEET_SECTIONS = ['fleet_status', 'zabbix_status', 'trivy_status'];
    let _fleetData = null;                    // 마지막 /assets (미니 카드) — cached 면 다시 받지 않고 그리기만 (언어 전환)
    async function loadFleetStatus(cached) {
      const U = MoriUI;
      if (!_FLEET_SECTIONS.some((k) => (userPreferences.sections || {})[k] !== false)) return;   // B10: 셋 다 꺼져 있으면 받지 않는다
      const put = (id, items) => { const el = document.getElementById(id); if (el) el.innerHTML = '<div class="ui-kpis sm">' + items.map(U.kpi).join('') + '</div>'; };
      try {
        if (!(cached && _fleetData)) {
          const res = await fetch('/assets');
          if (!res.ok) throw new Error('HTTP ' + res.status);
          _fleetData = await res.json();
        }
        const d = _fleetData, f = d.fleet || {}, z = d.zabbix || {}, t = d.trivy || {};
        const num = (v) => (v == null ? '-' : v);
        // 톤은 0 보다 클 때만 (온라인은 색 없음). 심각도 이름 · 톤은 공용 상태표(kind severity)
        const hostTiles = (x, totalKey, totalKo) => [
          { label: tt(totalKey, totalKo), value: num(x.total) },
          { label: tt('dash.assets.online', '온라인'), value: num(x.online) },
          { label: tt('dash.assets.offline', '오프라인'), value: num(x.offline), tone: x.offline ? 'danger' : '' },
        ];
        put('fleet_status_body', hostTiles(f, 'dash.assets.fleet_total', '전체 PC'));
        put('zabbix_status_body', hostTiles(z, 'dash.assets.zabbix_total', '전체 서버'));
        put('trivy_status_body', [
          { label: tt('dash.assets.trivy_affected', '영향받는 호스트'), value: num(t.affected_hosts) },
          { label: tt('dash.assets.trivy_total', 'Trivy 취약점'), value: num(t.total_vulns), title: _metricTip('vulns_open_trivy') },
          { label: U.statusLabel('severity', 'CRITICAL'), value: num(t.critical), tone: t.critical ? 'critical' : '', title: _metricTip('vulns_open_trivy') },
          { label: U.statusLabel('severity', 'HIGH'), value: num(t.high), tone: t.high ? 'danger' : '' },
        ]);
      } catch (e) {
        _FLEET_SECTIONS.forEach((k) => { const el = document.getElementById(k + '_body'); if (el) U.errorInto(el, e.message, () => loadFleetStatus()); });
      }
    }

    let _dashLoadedOnce = false;
    // 홈이 들고 있는 숫자의 나이 — 받은 지 HOME_STALE_MS 가 지났으면 홈으로 돌아올 때 · 창을 다시 볼 때 · 뒤로 가기로
    // 복원됐을 때 새로 받는다. 예전에는 첫 로딩 한 번뿐이라, 다른 탭에서 조치한 뒤 돌아와도 예전 숫자였다(QA: "첫 로딩이 묵은 데이터").
    const HOME_STALE_MS = 60000;
    let _dashLoadedAt = 0;
    function _refreshHomeIfStale(force) {
      const panel = document.getElementById('tab_dashboard');
      if (!panel || !panel.classList.contains('active')) return;
      if (!force && _dashLoadedAt && (Date.now() - _dashLoadedAt) <= HOME_STALE_MS) return;
      // 패널 · 대화 상자를 보고 있는 중이면 화면을 갈지 않는다 — 닫고 돌아오면 그때 받는다
      if ((MoriUI.panel && MoriUI.panel.current && MoriUI.panel.current()) || document.querySelector('dialog[open]')) return;
      loadDashboard();
    }
    window.addEventListener('pageshow', (e) => { if (e.persisted) _refreshHomeIfStale(true); });   // 뒤로 가기 복원(bfcache)
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') _refreshHomeIfStale(); });
    // 상태 줄: '업데이트: 시각' 뒤에 지난 시간을 붙인다(1분 넘으면) — 숫자가 언제 것인지 보이게
    function _renderHomeStatus() {
      if (!_dashData || !_dashLoadedAt) return;
      const mins = Math.floor((Date.now() - _dashLoadedAt) / 60000);
      const t = formatTime(_dashData.generated_at);
      dashboardStatusEl.textContent = mins >= 1
        ? MoriUI.t('dash.home.updated_ago', '업데이트: {t} ({n}분 전)', { t, n: mins })
        : MoriUI.t('dash.home.updated_at', '업데이트: {t}', { t });
    }
    setInterval(_renderHomeStatus, 30000);
    async function loadDashboard() {
      const U = MoriUI, noticeEl = document.getElementById('dash_notice');
      // data-i18n 을 떼어 둔다 — 그러지 않으면 언어 전환 때 applyI18n 이 '초기화 중…' 으로 되돌린다
      dashboardStatusEl.removeAttribute('data-i18n');
      dashboardStatusEl.textContent = tt('dash.dyn.dash_requesting', '대시보드 데이터 요청 중…');
      const fail = (detail) => {                                   // B12: 숨은 #overview_cards 가 아니라 늘 보이는 자리에
        dashboardStatusEl.textContent = `${tt('dash.dyn.dash_load_fail', '대시보드 로드 실패')}: ${detail}`;
        if (noticeEl) U.errorInto(noticeEl, detail, () => loadDashboard());
        try { renderSecurityHero(); } catch (e) {}                 // 히어로가 '로딩 중…' 으로 남지 않게 (경보 · Critical 은 '–')
      };
      try {
        const response = await fetch('/dashboard/summary');
        if (!response.ok) { fail(await MoriUI.respDetail(response)); return; }
        const data = await response.json();
        if (noticeEl) noticeEl.innerHTML = '';
        // B11: 새로고침이면 공백 수도 새로 — 상태 띠와 작업 큐가 같은 응답을 쓴다.
        // 첫 로드는 비우지 않는다: 바로 앞 _applyEvidenceGating 이 막 받은 응답을 그대로 쓴다 (B10: 첫 로드 1번)
        if (_dashLoadedOnce) { _gapsPromise = null; _heroRiskPromise = null; _headPdcaPromise = null; }   // 히어로 위험 · 심사 준비 숫자도 새로
        _dashLoadedOnce = true;
        _dashLoadedAt = Date.now();
        _dashData = data;
        _renderDashboard(false);
      } catch (error) { console.error('[MORI] loadDashboard fetch error:', error); fail(error.message); }
    }
    // 들고 있는 /dashboard/summary 로 홈 전체를 그린다. cached = 언어 전환 — 미니 카드도 받아 둔 값으로 (요청 없음)
    let _dashData = null;
    function _renderDashboard(cached) {
      const data = _dashData;
      dashboardDetails = data.overview_details || {};
      renderOverview(data.overview || {});
      renderSourceCoverage(data.source_coverage || []);
      renderLatestStatus(data.latest_status || []);
      renderRiskSummary(data.risk_summary || []);
      renderRecentActivity(data.recent_activity || []);
      applyUserPreferences();
      loadFleetStatus(cached);
      if (_canViewEvidence()) loadEvidenceGaps();
      dashboardStatusEl.textContent = MoriUI.t('dash.home.updated_at', '업데이트: {t}', { t: formatTime(data.generated_at) });
      _renderHomeStatus();
    }

    document.getElementById('refresh_dashboard')?.addEventListener('click', loadDashboard);

    // ── Triage ──────────────────────────────────────────────────────────────
    function _alertSourceUrl(a) {
      if (a.source === 'zabbix' && ZABBIX_URL) return a.source_event_id ? `${ZABBIX_URL}/tr_events.php?triggerid=${encodeURIComponent(a.rule_id||'')}&eventid=${encodeURIComponent(a.source_event_id)}` : ZABBIX_URL;
      if (a.source === 'wazuh' && WAZUH_URL) return WAZUH_URL;
      if (a.source === 'fleet' && FLEET_URL) return FLEET_URL;
      return '';
    }
    const _triageAuto = createAutoRefresh({
      key: 'triage',
      panelId: 'tab_triage',
      selectId: 'triage_refresh_sec',
      onTick: () => loadTriage(),
      // 경보를 처리하는 중(패널 열림)엔 화면이 갈리지 않게 멈춘다.
      isPaused: () => _isOpen(triageModalEl),
    });
    function _triageAutoRefresh() { _triageAuto.start(); }
    // #redesign-georu 2단계 — 공용 부품(MoriUI)으로 다시 짠 알림 분류.
    //   상태 KPI = 거르기 단추 · 검색 · 공용 표(정렬 · 페이지 넘김) · 상태/심각도 배지(색+아이콘+글자) · 소스 칩.
    //   예전엔 최근 10건만 보였다 → 24시간 전체를 쪽당 10건으로.
    const _SEV_RANK = { critical: 4, high: 3, medium: 2, low: 1, info: 0 };
    let _triageAlerts = [];
    let _triageCounts = {};                                   // 서버 counts{total,pending,reviewing,resolved} — 화면에서 세지 않는다(J-07)
    let _triageFilter = '';
    let _triageGrid = null;
    let _triageLoadedOnce = false;
    const _triageStatusOf = (a) => (a.triage && a.triage.status) || 'pending';   // 배지 · 분류 창은 저장된 원래 상태 그대로
    const _triageBucketOf = (a) => a.triage_bucket || 'pending';   // 옛 상태 이름 → 3단계 변환은 서버(metrics.triage_bucket)

    function _triageInitChrome() {
      const U = MoriUI;
      const si = document.getElementById('triage_search_icon');
      if (si && !si.innerHTML) si.innerHTML = U.icon('action_search');
    }

    function _renderTriageSummary() {
      const sum = document.getElementById('triage_summary');
      if (!sum) return;
      const U = MoriUI;
      const cnt = (b) => _triageCounts[b] ?? '–';
      const item = (key, label, value, tone, icon) => U.kpi({
        label, value, tone, icon,
        attrs: `data-tfilter="${key}" aria-pressed="${_triageFilter === key ? 'true' : 'false'}"`,
      });
      const focusedT = sum.contains(document.activeElement) ? document.activeElement.getAttribute('data-tfilter') : null;
      sum.innerHTML =
        item('', tt('dash.triage.sum_all', '전체'), cnt('total'), '', 'status_bell')
        + item('pending', tt('dash.triage.sum_new', '미확인'), cnt('pending'), 'warning', U.statusMeta('triage', 'pending').icon)
        + item('reviewing', tt('dash.triage.sum_reviewing', '검토 중'), cnt('reviewing'), 'info', U.statusMeta('triage', 'reviewing').icon)
        + item('resolved', tt('dash.triage.sum_resolved', '조치 완료'), cnt('resolved'), 'success', U.statusMeta('triage', 'resolved').icon);
      if (focusedT !== null) sum.querySelector(`[data-tfilter="${focusedT}"]`)?.focus();
    }
    // KPI 거르기 — 위임 리스너 하나 (다시 그려도 그대로)
    document.getElementById('triage_summary')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-tfilter]'); if (!b) return;
      const k = b.getAttribute('data-tfilter');
      _triageFilter = (_triageFilter === k) ? '' : k;
      _renderTriageSummary();
      _renderTriageTable(false);
    });

    function _triageColumns() {
      const U = MoriUI;
      return [
        { key: 'observed_at', label: tt('dash.dyn.lbl.time', '시각'), sortable: true, cls: 'muted nowrap',
          render: (a) => escapeHtml(formatTime(a.observed_at)) },
        { key: 'severity', label: tt('dash.dyn.lbl.severity', '심각도'), sortable: true, value: (a) => _SEV_RANK[a.severity] ?? -1,
          render: (a) => U.statusBadge('severity', a.severity, { small: true })
            + (a.resolved_at ? ' ' + U.statusBadge('triage', 'resolved', { small: true, label: tt('dash.triage.source_resolved', '소스 해소'), title: formatTime(a.resolved_at) }) : '') },
        { key: 'hostname', label: tt('dash.dyn.lbl.host', '호스트'), sortable: true, primary: true, value: (a) => a.hostname || a.host_id || '',
          render: (a) => {
            const owner = (_ownerForHost(a.hostname || '') || '').replace(/^-$/, '');
            return `<strong>${escapeHtml(a.hostname || a.host_id || '-')}</strong>`
              + (owner ? `<div class="sub" title="${escapeHtml(tt('dash.dyn.lbl.server_owner', '서버 담당자'))}">${escapeHtml(owner)}</div>` : '');
          } },
        { key: 'message', label: tt('dash.dyn.lbl.message', '메시지'), secondary: true,
          render: (a) => `<span class="clip" title="${escapeHtml(a.message || '')}">${escapeHtml(a.message || '-')}</span>` },
        { key: 'source', label: tt('dash.dyn.lbl.source', '소스'), sortable: true, mobile: 'hide',
          render: (a) => {
            const u = _alertSourceUrl(a), c = U.chip(a.source || '-');
            return u ? `<a class="chip-link" href="${escapeHtml(u)}" target="_blank" rel="noopener" data-stop title="${escapeHtml((a.source || '') + ' ' + tt('dash.triage.open_source', '원본 열기'))}">${c}</a>` : c;
          } },
        // 같은 사람을 표는 '분석관', 처리 패널은 '담당자'라고 불렀다 → '담당자' 하나로
        { key: 'analyst', label: tt('dash.f.analyst', '담당자'), value: (a) => (a.triage && a.triage.analyst) || '', mobile: 'hide',
          render: (a) => {
            const t = a.triage || {};
            return escapeHtml(t.analyst || '-') + (t.changed_by ? `<div class="sub">${escapeHtml(tt('dash.triage.changed_by_short', '변경'))} · ${escapeHtml(t.changed_by)}</div>` : '');
          } },
        { key: 'status', label: tt('dash.dyn.lbl.status', '상태'), sortable: true, value: (a) => ['pending', 'reviewing', 'resolved'].indexOf(_triageBucketOf(a)),
          render: (a) => U.statusBadge('triage', _triageStatusOf(a), { small: true }) },
        { key: '_act', label: '', action: true, render: () => `<button type="button" class="ui-btn sm" tabindex="-1">${escapeHtml(tt('dash.triage.handle', '처리'))}</button>` },
      ];
    }

    function _renderTriageTable(keepPage) {
      if (!_triageLoadedOnce) return;   // 실패 띠(다시 시도)를 옛 데이터로 덮지 않게
      const q = (document.getElementById('triage_search')?.value || '').trim().toLowerCase();
      const rows = _triageAlerts.filter((a) => (!_triageFilter || _triageBucketOf(a) === _triageFilter)
        && (!q || `${a.hostname || ''} ${a.host_id || ''} ${a.message || ''} ${a.source || ''}`.toLowerCase().includes(q)));
      const countEl = document.getElementById('triage_count');
      if (countEl) countEl.textContent = (q || _triageFilter) ? `${rows.length} / ${_triageAlerts.length}` : '';
      const empty = _triageAlerts.length ? tt('dash.triage.no_match', '조건에 맞는 경보가 없습니다') : tt('dash.dyn.alerts_empty', '최근 7일 경보 · 열린 문제 없음');
      if (!_triageGrid) {
        _triageGrid = MoriUI.table(triageTableEl, _triageColumns(), {
          rows, empty, emptyIcon: _triageAlerts.length ? 'search' : 'check', caption: tt('dash.card.triage', '알림 분류'), rowKey: 'alert_id', mobile: 'cards',
          onRowClick: (a) => openTriageFor(a, _triageGrid),
        });
      } else {
        _triageGrid.setRows(rows, keepPage, { empty });   // (빈 아이콘은 첫 그림 기준 — 다시 받으면 새로 만든다)
      }
    }

    async function loadTriage() {
      _triageInitChrome();
      if (!_triageLoadedOnce) triageTableEl.innerHTML = MoriUI.loading(4);
      try {
        const res = await fetch('/alerts');
        if (!res.ok) throw new Error(tt('dash.dyn.alerts_load_fail', '경보 로드 실패') + ` (${res.status})`);
        const data = await res.json();
        _triageAlerts = data.alerts || [];
        _triageCounts = data.counts || {};
        _triageAlerts.forEach((a) => { if (a.triage) triageDataCache[a.alert_id] = a.triage; });
        const wasLoaded = _triageLoadedOnce;
        _triageLoadedOnce = true;
        if (!wasLoaded) _triageGrid = null;   // 로딩 표시를 지운 자리에 새로 그림
        _renderTriageSummary();
        _renderTriageTable(wasLoaded);        // 자동 갱신 때는 보던 쪽 유지
        _triageAutoRefresh();
      } catch (err) {
        _triageLoadedOnce = false; _triageGrid = null;
        MoriUI.errorInto(triageTableEl, err.message, loadTriage);
      }
    }
    document.getElementById('triage_search')?.addEventListener('input', _debounce(() => _renderTriageTable(false)));
    // 소스 칩 링크는 행 누름(처리 패널)으로 번지지 않게 — 인라인 onclick 대신 위임(잡기 단계)
    triageTableEl?.addEventListener('click', (e) => { if (e.target.closest && e.target.closest('a[data-stop]')) e.stopPropagation(); }, true);
    // 언어 전환: 열 이름 · 배지 글자를 새 언어로 다시 그린다 (받아 둔 데이터로, 서버 왕복 없음)
    function _triageLangChange() {
      _renderTriageSummary();
      if (_triageGrid) _triageGrid.setColumns(_triageColumns(), { caption: tt('dash.card.triage', '알림 분류') });
      _renderTriageTable(true);
    }

    function _setTriageLine(tone, text) { _note(triageModalStatusLineEl, tone, text); }

    function openTriageFor(a, grid) {
      const t = a.triage || {};
      const owner = (_ownerForHost(a.hostname || '') || '').replace(/^-$/, '');
      openTriageModal(a.alert_id, _triageStatusOf(a), t.analyst || '', t.note || '', a.message || '', owner, grid);
    }

    // 취약점 1건(호스트 · CVE · 패키지)의 설치 위치 — 2곳 이상일 때만 "설치 위치 n곳"(경로는 title, 조치 패널에는 목록)
    function _vulnLocPaths(v) {
      return (v.location_list || []).map((l) => [l.path, l.installed_version].filter(Boolean).join(' · ')).filter(Boolean);
    }
    function _vulnLocNote(v, block) {
      const n = Number(v.locations || 0);
      if (n < 2) return '';
      const text = MoriUI.t('dash.vuln.locations', '설치 위치 {n}곳', { n });
      const title = _vulnLocPaths(v).join('\n');
      return `<span class="${block ? 'sub' : 'muted'}"${title ? ` title="${escapeHtml(title)}"` : ''}>${block ? '' : ' · '}${escapeHtml(text)}</span>`;
    }
    function _vulnLocList(v) {
      const paths = _vulnLocPaths(v);
      const more = Number(v.locations || 0) - paths.length;
      return `<ul class="ui-list mono">${paths.map((p) => `<li>${escapeHtml(p)}</li>`).join('')}</ul>`
        + (more > 0 ? `<span class="muted">${escapeHtml(MoriUI.t('dash.vuln.loc_more', '외 {n}곳', { n: more }))}</span>` : '');
    }

    // 고친 것 판정 — 연 때(또는 저장한 때)의 상태 · 담당자 · 메모와 비교. 상태도 [저장]을 눌러야 저장된다(N11 — 요청 1번 · 이력 1건)
    // 기록자 칸은 읽기 전용(로그인한 계정) — 서버가 세션 사용자로 기록하므로 보내지도, 고친 것으로 세지도 않는다
    let _triageBase = '';
    const _triageFormVal = () => [triageModalStatusEl.value, triageModalAnalystEl.value, triageModalNoteEl.value].join('\u0001');
    const _triageDirty = () => _isOpen(triageModalEl) && _triageFormVal() !== _triageBase;
    // [저장 후 다음] — 다음 행이 없으면 끈다
    function _triageNextState(grid) {
      const b = document.getElementById('triage_modal_save_next');
      if (b) b.disabled = !(grid && grid.canStep && grid.canStep(1));
    }
    let _triageNavGrid = null;

    // grid: 표의 행에서 열었을 때(↑/↓ · [저장 후 다음] = 표의 이전/다음 경보)
    function openTriageModal(alertId, status, analyst, note, message, serverOwner, grid) {
      currentTriageAlertId = alertId;
      _triageInitChrome();
      const U = MoriUI;
      const a = _triageAlerts.find((x) => x.alert_id === alertId);
      if (a) {
        const src = _alertSourceUrl(a);
        triageModalAlertInfoEl.innerHTML =
          `<div class="triage-badges">${U.statusBadge('triage', status || 'pending')}${U.statusBadge('severity', a.severity)}${src ? `<a class="chip-link" href="${escapeHtml(src)}" target="_blank" rel="noopener">${U.chip(a.source, { label: tt('dash.dyn.lbl.source', '소스') })}</a>` : U.chip(a.source || '-', { label: tt('dash.dyn.lbl.source', '소스') })}</div>`
          + `<div class="triage-msg">${escapeHtml(message || a.message || '')}</div>`
          + `<div class="triage-meta">${escapeHtml(a.hostname || a.host_id || '-')} · ${escapeHtml(formatTime(a.observed_at))} · <span class="mono">${escapeHtml(alertId)}</span></div>`;
      } else {
        triageModalAlertInfoEl.innerHTML = `<strong>Alert ID:</strong> ${escapeHtml(alertId)}<br><span>${escapeHtml(message)}</span>`;
      }
      const hist = ((triageDataCache[alertId] || {}).history || []).slice(-5).reverse();
      const histEl = document.getElementById('triage_modal_history');
      if (histEl) {
        histEl.innerHTML = hist.length && U
          ? `<h3 class="triage-h">${escapeHtml(tt('dash.triage.history', '처리 이력'))}</h3>`
            // 누가 바꿨는지(changed_by = 로그인한 계정)를 먼저, 담당자가 다른 사람이면 뒤에 따로 적는다(예전엔 담당자만 보여 남이 처리한 것처럼 보였다)
            + hist.map((h) => {
              const by = h.changed_by || h.analyst || '-';
              const assignee = (h.analyst && h.analyst !== by) ? ` <span class="muted">(${escapeHtml(tt('dash.f.analyst', '담당자'))}: ${escapeHtml(h.analyst)})</span>` : '';
              return `<div class="triage-hrow">${U.statusBadge('triage', h.to_status, { small: true })}<span>${escapeHtml(by)}${assignee}</span><span class="muted">${escapeHtml(formatTime(h.changed_at))}</span></div>`;
            }).join('')
          : '';
      }
      triageModalStatusEl.value = (a && a.triage_bucket) || status || 'pending';
      // 서버 담당자가 기본, 기존 analyst가 있으면 그 값 유지
      triageModalAnalystEl.value = analyst || serverOwner || '';
      triageModalNoteEl.value = note || '';
      const actorEl = document.getElementById('triage_modal_actor');
      if (actorEl) actorEl.value = _currentUsername || '';   // 읽기 전용 — 서버가 기록하는 이름을 그대로 보여 준다
      _setTriageLine('', '');
      _triageBase = _triageFormVal();
      if (grid) _triageNavGrid = grid; else if (!_isOpen(triageModalEl)) _triageNavGrid = null;
      const host = (a && (a.hostname || a.host_id)) || '';
      _dlgOpen('triage_modal', Object.assign({ title: tt('dash.triage.modal_title', '경보 처리') + (host ? ' · ' + host : ''), guard: _triageDirty }, grid ? { grid } : {}));
      _triageNextState(_triageNavGrid);
    }

    async function _saveTriage() {
      if (!currentTriageAlertId) return false;
      const body = { status: triageModalStatusEl.value, analyst: triageModalAnalystEl.value, note: triageModalNoteEl.value };
      _setTriageLine('info', tt('dash.dyn.saving', '저장 중...'));
      try {
        const res = await fetch(`/alerts/${encodeURIComponent(currentTriageAlertId)}/triage`, {
          method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
        });
        if (!res.ok) { _setTriageLine('danger', `${tt('dash.dyn.error_prefix', '오류: ')}${await MoriUI.respDetail(res)}`); return false; }
        _setTriageLine('success', tt('dash.dyn.saved', '저장 완료'));
        return true;
      } catch (err) { _setTriageLine('danger', `${tt('dash.dyn.error_prefix', '오류: ')}${err.message}`); return false; }
    }

    document.getElementById('triage_modal_save')?.addEventListener('click', async () => {
      if (await _saveTriage()) { _triageBase = _triageFormVal(); setTimeout(() => { _dlgClose('triage_modal'); loadTriage(); }, 600); }
    });
    // [저장 후 다음] — 저장 → 목록 새로 받기 → 표의 다음 경보(거르기에서 빠졌으면 그 자리에 온 행). 다음이 없으면 닫는다
    document.getElementById('triage_modal_save_next')?.addEventListener('click', async () => {
      if (!(await _saveTriage())) return;
      _triageBase = _triageFormVal();
      await loadTriage();
      const g = _triageNavGrid;
      if (!(g && g.step(1))) _dlgClose('triage_modal');
    });

    document.getElementById('reload_triage')?.addEventListener('click', loadTriage);

    // ── Incidents ────────────────────────────────────────────────────────────
    function buildIncidentParams() {
      const params = new URLSearchParams();
      const search = document.getElementById('inc_search')?.value?.trim();
      const from = document.getElementById('inc_date_from')?.value;
      const to = document.getElementById('inc_date_to')?.value;
      if (search) params.set('search', search);
      if (from) params.set('date_from', from);
      if (to) params.set('date_to', to);
      return params;
    }

    // #redesign-georu 3단계 — 공용 부품으로 다시 짠 인시던트.
    //   상태 KPI = 거르기 단추(열림 · 조사 중 · 해결/종결) · 공용 표 · <dialog> 생성/상세 모달 · 상태 배지(번역 + 아이콘).
    //   예전엔 상태색 표가 둘(INC_STATUS_COLORS 노랑/파랑 · STATUS_COLOR 빨강/노랑)이었고 영어 코드 원문이 흰 글자로 나왔다.
    const _INC_BUCKET = { open: 'open', investigating: 'investigating', resolved: 'done', closed: 'done' };
    let _incidents = [];
    let _incFilter = '';
    let _incGrid = null;
    let _incLoadedOnce = false;
    const _incBucketOf = (i) => _INC_BUCKET[i.status] || i.status;

    function _incInitChrome() {
      const U = MoriUI;
      [['inc_search_icon', 'action_search'], ['inc_create_x', 'nav_close']].forEach(([id, ic]) => {
        const el = document.getElementById(id);
        if (el && !el.innerHTML) el.innerHTML = U.icon(ic);
      });
    }
    function _renderIncidentSummary() {
      const sum = document.getElementById('incident_summary');
      const U = MoriUI;
      if (!sum) return;
      const real = _incidents.filter((i) => !i.is_test);   // 테스트로 표시한 인시던트는 집계에서 뺀다(목록에는 남는다)
      const cnt = (b) => real.filter((i) => _incBucketOf(i) === b).length;
      const item = (key, label, value, tone, icon) => U.kpi({
        label, value, tone, icon, attrs: `data-ifilter="${key}" aria-pressed="${_incFilter === key ? 'true' : 'false'}"`,
      });
      const focusedI = sum.contains(document.activeElement) ? document.activeElement.getAttribute('data-ifilter') : null;
      sum.innerHTML =
        item('', tt('dash.inc.sum_all', '전체'), real.length, '', 'nav_list')
        + item('open', tt('dash.inc.sum_open', '열림'), cnt('open'), 'warning', U.statusMeta('incident', 'open').icon)
        + item('investigating', tt('dash.inc.sum_investigating', '조사 중'), cnt('investigating'), 'info', U.statusMeta('incident', 'investigating').icon)
        + item('done', tt('dash.inc.sum_done', '해결 · 종결'), cnt('done'), 'success', U.statusMeta('incident', 'resolved').icon);
      if (focusedI !== null) sum.querySelector(`[data-ifilter="${focusedI}"]`)?.focus();
    }
    document.getElementById('incident_summary')?.addEventListener('click', (e) => {   // KPI 거르기 — 위임 리스너 하나
      const b = e.target.closest('[data-ifilter]'); if (!b) return;
      const k = b.getAttribute('data-ifilter');
      _incFilter = (_incFilter === k) ? '' : k;
      _renderIncidentSummary();
      _renderIncidentTable(false);
    });

    function _incColumns() {
      const U = MoriUI;
      return [
        // UUID 는 목록에서 숨김(상세 패널에 있음) — 제목만
        { key: 'title', label: tt('dash.f.title', '제목'), sortable: true, primary: true,
          render: (i) => `<strong>${escapeHtml(i.title || '-')}</strong>` + (i.is_test ? ' ' + U.chip(tt('dash.inc.test_chip', '테스트 · 증적 제외')) : '') },
        { key: 'status', label: tt('dash.dyn.lbl.status', '상태'), sortable: true, value: (i) => ['open', 'investigating', 'resolved', 'closed'].indexOf(i.status),
          render: (i) => U.statusBadge('incident', i.status, { small: true }) },
        { key: 'hostname', label: tt('dash.dyn.lbl.host', '호스트'), sortable: true, value: (i) => i.hostname || (i.related_hosts || []).join(', '),
          render: (i) => escapeHtml(i.hostname || (i.related_hosts || []).join(', ') || '-') },
        { key: 'analyst', label: tt('dash.dyn.col.owner', '담당자'), sortable: true, value: (i) => i.analyst || (i.related_owners || []).join(', '),
          render: (i) => {
            const owner = i.analyst || (i.related_owners || []).join(', ') || '-';
            const handler = (i.handler && i.handler !== i.analyst) ? `<div class="sub">${escapeHtml(tt('dash.dyn.lbl.handler', '조치자'))} · ${escapeHtml(i.handler)}</div>` : '';
            return escapeHtml(owner) + handler;
          } },
        { key: 'notes', label: tt('dash.dyn.notes_label', '노트'), num: true, sortable: true, value: (i) => (i.notes || []).length, mobile: 'hide',
          render: (i) => String((i.notes || []).length) },
        // '생성' 열은 '수정'과 값이 거의 같아 뺐다(상세 패널에 둘 다 있음). 수정 시각은 상대 시간 + 정확한 시각은 title
        { key: 'updated_at', label: tt('dash.dyn.updated_label', '수정'), sortable: true, cls: 'muted nowrap',
          render: (i) => `<span title="${escapeHtml(formatTime(i.updated_at))}">${escapeHtml(_relTime(i.updated_at))}</span>` },
      ];
    }

    function _renderIncidentTable(keepPage) {
      const U = MoriUI;
      if (!_incLoadedOnce) return;
      const rows = _incidents.filter((i) => !_incFilter || _incBucketOf(i) === _incFilter);
      const countEl = document.getElementById('inc_count');
      if (countEl) countEl.textContent = _incFilter ? `${rows.length} / ${_incidents.length}` : '';
      const hasQuery = !!buildIncidentParams().toString();
      const empty = (_incidents.length || hasQuery) ? tt('dash.inc.no_match', '조건에 맞는 인시던트가 없습니다') : tt('dash.dyn.incidents_empty', '인시던트 없음');
      if (!_incGrid) {
        _incGrid = U.table(incidentsListEl, _incColumns(), {
          rows, empty, emptyIcon: (_incidents.length || hasQuery) ? 'search' : 'check', caption: tt('dash.card.incidents', '인시던트 관리'), rowKey: 'incident_id', mobile: 'cards',
          onRowClick: (i) => openIncidentModal(i.incident_id, _incGrid),
        });
      } else {
        _incGrid.setRows(rows, keepPage, { empty });
      }
    }

    async function loadIncidents() {
      _incInitChrome();
      if (!_incLoadedOnce) incidentsListEl.innerHTML = MoriUI.loading(4);
      try {
        const params = buildIncidentParams();
        const res = await fetch('/incidents' + (params.toString() ? '?' + params.toString() : ''));
        if (!res.ok) throw new Error(tt('dash.dyn.incidents_load_fail', '인시던트 로드 실패') + ` (${res.status})`);
        const data = await res.json();
        _incidents = data.incidents || [];
        const was = _incLoadedOnce;
        _incLoadedOnce = true;
        if (!was) _incGrid = null;
        _renderIncidentSummary();
        _renderIncidentTable(was);
      } catch (err) {
        _incLoadedOnce = false; _incGrid = null;
        MoriUI.errorInto(incidentsListEl, err.message, loadIncidents);
      }
    }
    function _incLangChange() {
      _renderIncidentSummary();
      if (_incGrid) _incGrid.setColumns(_incColumns(), { caption: tt('dash.card.incidents', '인시던트 관리') });
      _renderIncidentTable(true);
    }

    // 고친 것 판정 — 입력 세 칸 중 하나라도 글자가 있거나 상태를 바꿨으면(저장 단추가 둘이라 닫기 · 넘기기 전에 확인)
    // 기록자 · 작성자 칸(_INC_RECORDER)은 읽기 전용(로그인한 계정)이라 고친 것으로 세지 않는다
    let _incBaseStatus = '';
    const _INC_INPUTS = ['incident_modal_note_text', 'incident_modal_edit_analyst', 'incident_modal_edit_handler'];
    const _INC_RECORDER = ['incident_modal_analyst', 'incident_modal_status_analyst'];
    let _incBaseTest = false;
    const _incDirty = () => _isOpen(incidentModalEl) && (_INC_INPUTS.some((id) => ((document.getElementById(id) || {}).value || '').trim())
      || (document.getElementById('incident_modal_status') || {}).value !== _incBaseStatus
      || !!(document.getElementById('incident_modal_is_test') || {}).checked !== _incBaseTest);
    let _incOpenSeq = 0;
    // grid: 표의 행에서 열었을 때(↑/↓ = 표의 이전/다음 인시던트). 저장 뒤 다시 그리기는 grid 없이(↑/↓ 유지)
    async function openIncidentModal(incidentId, grid) {
      currentIncidentId = incidentId;
      const seq = ++_incOpenSeq;
      _incInitChrome();
      const U = MoriUI;
      let title = tt('dash.dyn.incident_detail_title', '인시던트 상세');
      document.getElementById('incident_modal_badge').innerHTML = '';
      _note(document.getElementById('incident_modal_status_line'), '', '');
      _INC_INPUTS.forEach((id) => { const el = document.getElementById(id); if (el) el.value = ''; });
      _INC_RECORDER.forEach((id) => { const el = document.getElementById(id); if (el) el.value = _currentUsername || ''; });
      let inc = null;
      try {
        // 목록에 없으면(필터 밖 · 방금 바뀜) 전체에서 다시 찾는다
        const res = await fetch('/incidents');
        if (res.ok) inc = ((await res.json()).incidents || []).find((i) => i.incident_id === incidentId) || null;
      } catch (_) {}
      if (!inc) inc = _incidents.find((i) => i.incident_id === incidentId) || null;
      if (seq !== _incOpenSeq) return;                     // ↑/↓ 로 빨리 넘기면 늦게 온 응답은 버린다
      if (inc) {
        title = inc.title;
        if (U) document.getElementById('incident_modal_badge').innerHTML = U.statusBadge('incident', inc.status)
          + (inc.is_test ? ' ' + U.chip(tt('dash.inc.test_chip', '테스트 · 증적 제외')) : '');
        const row = (k, v, cls) => v ? `<dt>${escapeHtml(k)}</dt><dd${cls ? ` class="${cls}"` : ''}>${escapeHtml(v)}</dd>` : '';
        document.getElementById('incident_modal_info').innerHTML = `<dl class="ui-desc">`
          // 폴리시 ④ — UUID 전체 대신 앞 8자리 + …(전체 값은 title). 목록에는 원래 없음
          + (inc.incident_id ? `<dt>ID</dt><dd class="mono" title="${escapeHtml(inc.incident_id)}">${escapeHtml(String(inc.incident_id).slice(0, 8))}${String(inc.incident_id).length > 8 ? '…' : ''}</dd>` : '')
          + row(tt('dash.dyn.lbl.host', '호스트'), inc.hostname || (inc.related_hosts || []).join(', '))
          + row(tt('dash.dyn.col.owner', '담당자'), inc.analyst || (inc.related_owners || []).join(', '))
          + row(tt('dash.dyn.lbl.handler', '조치자'), (inc.handler && inc.handler !== inc.analyst) ? inc.handler : '')
          + row(tt('dash.dyn.created_label', '생성'), formatTime(inc.created_at))
          + row(tt('dash.dyn.updated_label', '수정'), formatTime(inc.updated_at))
          + row(tt('dash.dyn.status_changed_at', '상태 변경 시각'), inc.status_updated_at ? formatTime(inc.status_updated_at) : '')
          + `</dl>`;
        document.getElementById('incident_modal_status').value = inc.status;
        const notes = (inc.notes || []).slice().reverse();
        document.getElementById('incident_modal_notes').innerHTML = notes.length
          ? `<ul class="ui-timeline">${notes.map((n) => `<li><div class="meta">${escapeHtml(formatTime(n.created_at))} · ${escapeHtml(n.analyst || '-')}</div><div class="text">${escapeHtml(n.text)}</div></li>`).join('')}</ul>`
          : (U.empty(tt('dash.dyn.no_notes', '조사 노트 없음')));
      } else {
        document.getElementById('incident_modal_info').innerHTML = U.alert('danger', tt('dash.dyn.incidents_load_fail', '인시던트 로드 실패'));
        document.getElementById('incident_modal_notes').innerHTML = '';
      }
      _incBaseStatus = (document.getElementById('incident_modal_status') || {}).value || '';
      _incBaseTest = !!(inc && inc.is_test);
      const testEl = document.getElementById('incident_modal_is_test');
      if (testEl) testEl.checked = _incBaseTest;
      _dlgOpen('incident_modal', Object.assign({ title, guard: _incDirty }, grid ? { grid } : {}));
    }

    document.getElementById('incident_modal_update_status')?.addEventListener('click', async () => {
      if (!currentIncidentId) return;
      const status = document.getElementById('incident_modal_status').value;
      const newAnalyst = document.getElementById('incident_modal_edit_analyst').value.trim();
      const newHandler = document.getElementById('incident_modal_edit_handler').value.trim();
      const sl = document.getElementById('incident_modal_status_line');
      const body = { status };   // 기록자는 보내지 않는다 — 서버가 로그인한 계정으로 남긴다
      const testEl = document.getElementById('incident_modal_is_test');
      if (testEl) body.is_test = !!testEl.checked;
      if (newAnalyst) body.analyst = newAnalyst;
      if (newHandler) body.handler = newHandler;
      _note(sl, 'info', tt('dash.dyn.saving', '저장 중...'));
      try {
        const res = await fetch(`/incidents/${encodeURIComponent(currentIncidentId)}`, {
          method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
        });
        if (res.ok) { await openIncidentModal(currentIncidentId); _note(sl, 'success', tt('dash.dyn.saved', '저장 완료')); loadIncidents(); }
        else _note(sl, 'danger', `${tt('dash.dyn.error_prefix', '오류: ')}${res.status}`);
      } catch (err) { _note(sl, 'danger', `${tt('dash.dyn.error_prefix', '오류: ')}${err.message}`); }
    });

    document.getElementById('incident_modal_add_note')?.addEventListener('click', async () => {
      if (!currentIncidentId) return;
      const textEl = document.getElementById('incident_modal_note_text');
      const text = textEl.value.trim();
      const sl = document.getElementById('incident_modal_status_line');
      if (!text) { _note(sl, 'warning', tt('dash.dyn.note_required', '노트 내용을 입력하세요.')); textEl.focus(); return; }
      _note(sl, 'info', tt('dash.dyn.adding', '추가 중...'));
      try {
        const res = await fetch(`/incidents/${encodeURIComponent(currentIncidentId)}/notes`, {
          method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ text }),
        });
        if (res.ok) { await openIncidentModal(currentIncidentId); _note(sl, 'success', tt('dash.dyn.note_added', '노트 추가 완료')); loadIncidents(); }
        else _note(sl, 'danger', `${tt('dash.dyn.error_prefix', '오류: ')}${res.status}`);
      } catch (err) { _note(sl, 'danger', `${tt('dash.dyn.error_prefix', '오류: ')}${err.message}`); }
    });

    document.getElementById('create_incident')?.addEventListener('click', async () => {
      const title = incTitleEl.value.trim();
      if (!title) { _note(incidentStatusEl, 'warning', tt('dash.dyn.title_required', '제목을 입력하세요.')); incTitleEl.focus(); return; }
      const hostname = document.getElementById('inc_hostname')?.value.trim() || '';
      const analyst = document.getElementById('inc_analyst')?.value.trim() || '';
      const diffHandler = document.getElementById('inc_diff_handler')?.checked;
      const handler = diffHandler ? (document.getElementById('inc_handler')?.value.trim() || '') : '';
      _note(incidentStatusEl, 'info', tt('dash.dyn.creating', '생성 중...'));
      try {
        const res = await fetch('/incidents', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ title, hostname, analyst: analyst || undefined, handler: handler || undefined }),
        });
        if (res.ok) { closeIncidentCreateModal(); loadIncidents(); }
        else _note(incidentStatusEl, 'danger', `${tt('dash.dyn.error_prefix', '오류: ')}${await MoriUI.respDetail(res)}`);
      } catch (err) { _note(incidentStatusEl, 'danger', `${tt('dash.dyn.error_prefix', '오류: ')}${err.message}`); }
    });

    document.getElementById('reload_incidents')?.addEventListener('click', loadIncidents);

    // 새 인시던트 생성 모달 (<dialog>)
    const _incCreateEl = document.getElementById('incident_create_modal');
    function openIncidentCreateModal() {
      _incInitChrome();
      _note(incidentStatusEl, '', '');
      incTitleEl.value = '';
      ['inc_hostname', 'inc_analyst', 'inc_handler'].forEach((id) => { const el = document.getElementById(id); if (el) el.value = ''; });
      const df = document.getElementById('inc_diff_handler'); if (df) df.checked = false;
      const hr = document.getElementById('inc_handler_row'); if (hr) hr.hidden = true;
      _incHideSuggest();
      MoriUI.showDialog(_incCreateEl);
      incTitleEl.focus();
    }
    function closeIncidentCreateModal() { if (_incCreateEl && _incCreateEl.open) _incCreateEl.close(); }
    window.closeIncidentCreateModal = closeIncidentCreateModal;
    document.getElementById('inc_new_btn')?.addEventListener('click', openIncidentCreateModal);
    if (_incCreateEl) MoriUI.backdropClose(_incCreateEl, closeIncidentCreateModal);   // 안에서 끌어 밖에서 놓으면 닫지 않음
    // 생성 모달 — 인라인 onclick · oninput · onchange 대신 위임 리스너 하나씩 (✕ · [취소] = data-close)
    _incCreateEl?.addEventListener('click', (e) => { if (e.target.closest('[data-close]')) { e.preventDefault(); closeIncidentCreateModal(); } });
    document.getElementById('inc_hostname')?.addEventListener('input', (e) => _incHostSearch(e.target.value));
    document.getElementById('inc_diff_handler')?.addEventListener('change', (e) => { const r = document.getElementById('inc_handler_row'); if (r) r.hidden = !e.target.checked; });

    // 검색 + 날짜 필터 조회 (서버 쪽 검색)
    document.getElementById('inc_filter_btn')?.addEventListener('click', loadIncidents);
    document.getElementById('inc_search')?.addEventListener('keydown', (e) => { if (e.key === 'Enter') loadIncidents(); });

    // CSV 다운로드 — 미리보기 모달로 먼저 보여준 뒤 다운로드
    document.getElementById('inc_csv_btn')?.addEventListener('click', openIncidentCsvPreview);

    /* ── 인시던트 호스트 검색 자동완성 (키보드: ↓↑ 이동 · Enter 고르기 · Esc 닫기) ── */
    let _incHostCacheLoaded = false;
    async function _ensureAssetCacheForIncident() {
      if (_incHostCacheLoaded) return;
      if ((_assetCache.fleet || []).length === 0 && (_assetCache.zabbix || []).length === 0) {
        try {
          const res = await fetch('/assets');
          if (res.ok) {
            const data = await res.json();
            _setHostCache(data);
            if (!_assetCache.trivy?.length) _assetCache.trivy = data.trivy?.rows || [];
          }
        } catch(e) { console.warn('[MORI] asset cache load for incidents failed:', e); }
      }
      _incHostCacheLoaded = true;
    }
    function _incHideSuggest() {
      const sugEl = document.getElementById('inc_host_suggestions');
      if (sugEl) sugEl.hidden = true;
      document.getElementById('inc_hostname')?.setAttribute('aria-expanded', 'false');
    }
    async function _incHostSearch(val) {
      const sugEl = document.getElementById('inc_host_suggestions');
      if (!val) { _incHideSuggest(); return; }
      await _ensureAssetCacheForIncident();
      if (val !== (document.getElementById('inc_hostname')?.value || '')) return;   // 기다리는 사이 입력이 바뀜 → 옛 결과 버림
      const q = val.toLowerCase();
      const seen = new Set();
      const matches = [...(_assetCache.fleet || []), ...(_assetCache.zabbix || [])].filter((h) => {
        if (!h.hostname || seen.has(h.hostname)) return false;
        seen.add(h.hostname);
        return h.hostname.toLowerCase().includes(q);
      }).slice(0, 10);
      if (!matches.length) { _incHideSuggest(); return; }
      sugEl.innerHTML = matches.map((h) => {
        const ownerLabel = [h.owner, h.team].filter(Boolean).join(' / ') || '-';
        return `<button type="button" role="option" data-host="${escapeHtml(h.hostname)}" data-owner="${escapeHtml(h.owner || '')}"><strong>${escapeHtml(h.hostname)}</strong><span>${escapeHtml(tt('dash.dyn.lbl.owner_short', '담당'))}: ${escapeHtml(ownerLabel)}</span></button>`;
      }).join('');
      sugEl.hidden = false;
      document.getElementById('inc_hostname').setAttribute('aria-expanded', 'true');
    }
    function _incSelectHost(hostname, owner) {
      document.getElementById('inc_hostname').value = hostname;
      document.getElementById('inc_analyst').value = owner || '';
      _incHideSuggest();
      document.getElementById('inc_analyst').focus();
    }
    document.getElementById('inc_host_suggestions')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-host]');
      if (b) _incSelectHost(b.getAttribute('data-host'), b.getAttribute('data-owner'));
    });
    document.getElementById('inc_host_suggestions')?.addEventListener('keydown', (e) => {
      const opts = [...document.querySelectorAll('#inc_host_suggestions [data-host]')];
      const i = opts.indexOf(document.activeElement);
      if (e.key === 'ArrowDown') { e.preventDefault(); (opts[i + 1] || opts[0]).focus(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); if (i <= 0) document.getElementById('inc_hostname').focus(); else opts[i - 1].focus(); }
      else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); _incHideSuggest(); document.getElementById('inc_hostname').focus(); }
    });
    document.getElementById('inc_hostname')?.addEventListener('keydown', (e) => {
      const sugEl = document.getElementById('inc_host_suggestions');
      if (e.key === 'ArrowDown' && sugEl && !sugEl.hidden) { e.preventDefault(); sugEl.querySelector('[data-host]')?.focus(); }
      else if (e.key === 'Escape' && sugEl && !sugEl.hidden) { e.preventDefault(); e.stopPropagation(); _incHideSuggest(); }
    });
    // 바깥 클릭 시 닫기
    document.addEventListener('click', (e) => {
      const sugEl = document.getElementById('inc_host_suggestions');
      if (sugEl && !sugEl.contains(e.target) && e.target.id !== 'inc_hostname') _incHideSuggest();
    });

    // ── Asset Collection Board ────────────────────────────────────────────────
    let currentAssetTab = 'fleet';

    // #redesign-georu 8단계 — 자산 모달 여닫기 도우미 (docs/redesign-georu-step8-spec.md §6-2).
    // 정적 <dialog class="ui-modal"> 는 showModal() 로 연다(최상위 층 · Esc · 초점 가둠 · 닫으면 연 곳으로 초점 복귀).
    // onClose: 닫힐 때 상태 비우기(Esc 포함). close 이벤트는 한 박자 늦게 온다 — 그 사이 다시 열었으면(닫고 바로 다른 대상으로) 지우지 않는다
    // Phase B — 읽기 · 행 상세 모달은 오른쪽 슬라이드 패널(MoriUI.panel)로 바뀌었다(host · vulns · risk · todo · export · evidence …).
    //   같은 도우미가 둘 다 다룬다: 요소가 패널이면 panel.open/close/isOpen, <dialog> 면 지금처럼. 패널은 'close' CustomEvent 를 같은 이름으로 쏜다.
    const _pName = (el) => (el && el._moriPanel ? el._moriPanel.name : null);
    function _isOpen(el) { const n = _pName(el); return n ? MoriUI.panel.isOpen(n) : !!(el && el.open); }
    /** 패널 열기(이미 열려 있으면 제목 · ↑/↓ 만 바꿈 — 위에 모달이 떠 있어도 됨).
     *  o: {title, grid(MoriUI.table 핸들 — 행에서 열었을 때 ↑/↓ = 그 표의 이전/다음 행), guard, focus} */
    function _panelShow(name, o) {
      o = o || {};
      const P = MoriUI.panel;
      if ('title' in o) P.title(name, o.title);
      const g = o.grid;
      if (g && g.canStep) P.setNav(name, g.canStep(-1) ? () => g.step(-1) : null, g.canStep(1) ? () => g.step(1) : null);
      else if (!P.isOpen(name)) P.setNav(name, null, null);
      if ('guard' in o) P.guard(name, o.guard);
      if (P.isOpen(name)) return Promise.resolve(true);
      // 모달 안에서는 패널을 열지 않는다(패널은 모달 아래 층) — 떠 있는 모달을 먼저 닫고 연다
      document.querySelectorAll('dialog[open]').forEach((d) => { try { d.close(); } catch (_) { /* 무시 */ } });
      return P.open(name, o.focus ? { focus: o.focus } : {});
    }
    function _dlgInit(id, onClose) {                 // 한 번만: ✕ · [data-close] · (읽기 모달) 바깥 클릭 · close 이벤트
      const el = document.getElementById(id);
      if (!el) return null;
      if (onClose && !el._dlgOnClose) {
        el._dlgOnClose = true;
        el.addEventListener('close', () => { if (el.open) return; try { onClose(); } catch (_) { /* 정리 실패는 무시 */ } });
      }
      if (el._inited) return el;
      el._inited = true;
      if (_pName(el)) return el;                     // 패널: ✕ · 딤 · Esc · [data-panel-close] · 초점 복귀는 부품이 맡는다
      el.addEventListener('click', (e) => { if (e.target.closest('[data-close]')) { e.preventDefault(); el.close(); } });
      if (el.hasAttribute('data-backdrop-close')) MoriUI.backdropClose(el, () => el.close());   // 폼 모달(M3 · M6 · M7)은 걸지 않는다 — 잘못 눌러 입력을 잃지 않게
      const x = el.querySelector('.m-head .x');
      if (x && !x.innerHTML) x.innerHTML = MoriUI.icon('nav_close');
      // 연 행이 다시 그려져 사라졌으면 초점을 지금 구역으로 (§6-2)
      el.addEventListener('close', () => {
        const a = document.activeElement;
        if ((!a || a === document.body) && document.getElementById('tab_assets')?.classList.contains('active')) document.getElementById('assets_' + currentAssetTab + '_section')?.focus();
      });
      return el;
    }
    function _dlgOpen(id, o) {                       // 열린 채 또 부르면 그대로(InvalidStateError 없음) — 본문만 갈아 끼운다. o 는 패널일 때만(_panelShow)
      const el = _dlgInit(id);
      const n = _pName(el);
      if (n) _panelShow(n, o); else MoriUI.showDialog(el);
      return el;
    }
    function _dlgClose(id) {                         // 정리는 close 이벤트(_dlgInit onClose)에서
      const el = document.getElementById(id), n = _pName(el);
      if (n) return MoriUI.panel.close(n);
      MoriUI.closeDialog(el);
      return Promise.resolve(true);
    }
    function _dlgIsOpen(id) { return _isOpen(document.getElementById(id)); }

    // 공용 표 핸들 — 처음엔 만들고, 그다음엔 열(언어) · 행만 바꾼다(쪽 · 정렬 유지). 5단계 _accTable 과 같은 본문 (§3-1).
    // 쪽: 기본은 보던 쪽 유지(새로 받기 · 언어 전환 · 저장 뒤 다시 그림). 사용자가 걸러내기를 바꾸면 filterAssetTable 이
    // _assetPageReset[name] 을 켜서 1쪽으로 (opts.keepPage 로 직접 정해도 된다).
    const _assetGrids = {};   // 이름 → { el, grid }  (fleet · zabbix · trivy · vulnlist · bucket)
    const _assetPageReset = {};
    function _assetTable(name, el, columns, rows, opts) {
      const U = MoriUI;
      if (!el) return null;
      opts = opts || {};
      const g = _assetGrids[name];
      if (g && g.el === el && el.querySelector('.ui-table')) {
        const keep = opts.keepPage !== undefined ? !!opts.keepPage : !_assetPageReset[name];
        g.grid.setData(columns, rows, { keepPage: keep, empty: opts.empty, caption: opts.caption });   // 한 번만 그린다
        return g.grid;
      }
      _assetGrids[name] = { el, grid: U.table(el, columns, Object.assign({ rows }, opts)) };
      return _assetGrids[name].grid;
    }
    // 행 클릭(D1) — 글자를 긁어 복사하던 중이면 열지 않는다 (R9)
    const _rowOpen = (fn) => (row) => { if (String(window.getSelection ? window.getSelection() : '')) return; fn(row); };

    // ── 하위 탭 (MoriUI.tabs — 누름 · 화살표 · Home · End, 로빙 tabindex, 선택이 곧 이동) ──
    //   구역은 hidden 속성과 함께 .hidden 클래스도 맞춘다 (템플릿 기본값 · 시나리오가 클래스로 본다)
    const _ASSET_TABS = ['fleet', 'zabbix', 'trivy', 'mine'];
    const _assetTabShow = MoriUI.tabs('asset_sub_tabs', {
      attr: 'data-asset-tab', visible: () => true,
      onShow: (tab) => {
        currentAssetTab = tab;
        _ASSET_TABS.forEach((t) => document.getElementById(`assets_${t}_section`)?.classList.toggle('hidden', t !== tab));
        if (tab === 'mine') renderMyServers();
        if (tab === 'trivy') loadRiskMatrix();
      },
    });
    function switchAssetTab(tab) { if (_ASSET_TABS.includes(tab)) _assetTabShow(tab); }

    // 중요도(상 · 중 · 하)는 상태가 아니다 → 색 없는 칩, 글자는 번역 (B7 ⑦)
    const _impLabel = (v) => MoriUI.impLabel(String(v || '').trim());
    function _impChip(v) { const k = String(v || '').trim(); return k ? MoriUI.chip(_impLabel(k)) : '-'; }

    /* 내 서버: assigned_servers(호스트명) 또는 owner==display_name 인 자산만 모아 렌더 (판정은 _isMyAsset 하나) */
    let _assetMineCount = 0;
    function renderMyServers() {
      const containerEl = document.getElementById('mine_table');
      const countEl = document.getElementById('mine_search_count');
      const sumEl = document.getElementById('mine_summary');
      if (!containerEl) return;
      const U = MoriUI;
      const fleetHosts = (_assetCache.fleet || []).filter(_isMyAsset);
      const zabbixHosts = (_assetCache.zabbix || []).filter(_isMyAsset);
      const total = fleetHosts.length + zabbixHosts.length;
      _assetMineCount = total;
      _renderAssetCounts();
      if (countEl) countEl.textContent = total ? `${total}` : '';
      if (!total) {
        if (sumEl) sumEl.innerHTML = '';
        containerEl.innerHTML = `<div class="ui-empty i-inbox">${U.icon('data_inbox')}<span>${escapeHtml(tt('dash.assets.mine.empty_pre', '담당 자산이 없습니다. '))}</span>`
          + `<button type="button" class="ui-btn" data-open-profile>${escapeHtml(tt('dash.assets.mine.cta', '프로필 편집에서 담당 서버 등록'))}</button></div>`;
        return;
      }
      if (sumEl) sumEl.innerHTML = _myServersVulnBanner();
      const groupBy = document.getElementById('mine_group_by')?.value || 'category';
      if (groupBy === 'none') {
        containerEl.innerHTML = '<div></div>';
        _renderMineTables(containerEl.firstElementChild, fleetHosts, zabbixHosts);
        return;
      }
      const undef = tt('dash.assets.mine.group.none', '미지정');
      const keyOf = (h, kind) => {
        if (groupBy === 'team') return (h.team || '').trim() || undef;
        if (groupBy === 'importance') return (h.importance || '').trim() || undef;
        if (groupBy === 'status') return (h.status || '').trim() || undef;
        if (kind === 'fleet') return tt('dash.assets.tab.fleet', 'PC 자산 (Fleet)');
        return (h.category || '').trim() || tt('dash.assets.mine.group.uncategorized', '미분류');
      };
      // 묶음 이름 — 값(키)은 그대로 두고 보이는 글자만 번역 (상태 → 상태 이름, 중요도 → 상 · 중 · 하 번역)
      const nameOf = (k) => {
        if (k === undef) return k;
        if (groupBy === 'status') return U.statusLabel('host', k);
        if (groupBy === 'importance') return _impLabel(k);
        return k;
      };
      const groups = {};
      fleetHosts.forEach(h => { const k = keyOf(h, 'fleet'); (groups[k] = groups[k] || { fleet: [], zabbix: [] }).fleet.push(h); });
      zabbixHosts.forEach(h => { const k = keyOf(h, 'zabbix'); (groups[k] = groups[k] || { fleet: [], zabbix: [] }).zabbix.push(h); });
      const names = Object.keys(groups).sort((a, b) => a.localeCompare(b, 'ko'));
      containerEl.innerHTML = names.map((name, i) => {
        const g = groups[name];
        return `<details open class="asset-group"><summary>${escapeHtml(nameOf(name))} <span class="cnt">(${g.fleet.length + g.zabbix.length})</span></summary><div data-mine-group="${i}"></div></details>`;
      }).join('');
      names.forEach((name, i) => _renderMineTables(containerEl.querySelector(`[data-mine-group="${i}"]`), groups[name].fleet, groups[name].zabbix));
    }
    window.renderMyServers = renderMyServers;

    /* D: 내 서버 간소화 표 — 호스트명(+유형 칩) · 중요도 · 상태 · IP. 행을 누르면(D1) 상세 모달.
       통제/리스크/이력 등 상세는 상세 모달로(대시보드 최소화). 묶음마다 새 표(핸들 보관 안 함). */
    function _mineColumns() {
      const U = MoriUI;
      return [
        { key: 'hostname', label: tt('dash.dyn.lbl.hostname', '호스트명'), sortable: true,
          render: (h) => `<strong>${escapeHtml(h.hostname || '-')}</strong> ${U.chip(h._kind === 'fleet' ? tt('dash.assets.kind_pc', 'PC') : tt('dash.mine.server', '서버'))}` },
        { key: 'importance', label: tt('dash.mine.importance', '중요도'), sortable: true, render: (h) => _impChip(h.importance) },
        { key: 'status', label: tt('dash.dyn.lbl.status', '상태'), sortable: true, render: (h) => U.statusBadge('host', h.status || 'unknown', { small: true }) },
        { key: 'primary_ip', label: 'IP', cls: 'mono', render: (h) => escapeHtml(h.primary_ip || '-') },
      ];
    }
    function _renderMineTables(el, fleetHosts, zabbixHosts) {
      const U = MoriUI;
      if (!el) return;
      const rows = [...zabbixHosts.map((h) => ({ ...h, _kind: 'zabbix' })), ...fleetHosts.map((h) => ({ ...h, _kind: 'fleet' }))];   // 서버 먼저, 그다음 PC
      U.table(el, _mineColumns(), { rows, caption: tt('dash.card.assets.mine', '내 담당 서버'), rowKey: 'hostname', mobile: 'cards',
        onRowClick: _rowOpen((h) => openHostDetail(h.hostname, el._moriGrid)) });
    }

    // 보이기 · 숨기기 — hidden 속성 + .hidden 클래스(.ui-btn 은 hidden 속성이 안 먹는다)
    function _amShow(el, show) { if (el) { el.hidden = !show; el.classList.toggle('hidden', !show); } }
    const _amHidden = (el) => !el || el.hidden || el.classList.contains('hidden');

    /* 호스트 상세 모달(M9): 캐시의 전체 필드 + 미조치 3버킷(E, /dashboard/host-remediation) */
    function _hostFromCache(hostname) {
      const all = [...(_assetCache.zabbix || []), ...(_assetCache.fleet || [])];
      return all.find(h => h.hostname === hostname) || null;
    }
    /* 원본 도구 바로가기. 자산 종류에 맞는 소스만: 서버→Zabbix, PC→Fleet, 공통→Grafana. URL 만들기는 그대로 */
    function _hostDeepLinks(h, kind) {
      const U = MoriUI;
      const btn = (href, label) => `<a class="ui-btn sm" href="${escapeHtml(href)}" target="_blank" rel="noopener">${U.icon('nav_external')}${escapeHtml(label)}</a>`;
      const links = [];
      if (kind === 'zabbix' && ZABBIX_URL) links.push(btn(`${ZABBIX_URL}/zabbix.php?action=host.list&filter_set=1&filter_host=${encodeURIComponent(h.hostname)}`, 'Zabbix'));
      if (kind === 'fleet' && FLEET_URL) links.push(btn(`${FLEET_URL}/hosts?query=${encodeURIComponent(h.hostname)}`, 'Fleet'));
      if (GRAFANA_URL) {
        const q = h.host_id ? `{host_id="${h.host_id}"}` : `{hostname="${h.hostname}"}`;
        const panes = encodeURIComponent(JSON.stringify({ pane: { queries: [{ refId: 'A', expr: q, queryType: 'range' }], range: { from: 'now-6h', to: 'now' } } }));
        links.push(btn(`${GRAFANA_URL}/explore?schemaVersion=1&panes=${panes}&orgId=1`, 'Grafana'));
      }
      if (!links.length) return `<p class="hint">${escapeHtml(tt('dash.host.no_links', '연동 URL 미설정 (.env: MORI_ZABBIX_UI_URL·MORI_GRAFANA_URL·MORI_FLEET_UI_URL)'))}</p>`;
      return `<div class="asset-links" role="group" aria-label="${escapeHtml(tt('dash.host.links_title', '원본 도구에서 보기'))}">${links.join('')}</div>`;
    }
    let _hostDetailSeq = 0;                                  // 늦게 온 응답이 다른 호스트의 칸에 그려지지 않게
    _dlgInit('host_detail_modal', () => { ++_hostDetailSeq; });
    // grid: 행에서 열었을 때 그 표(↑/↓ = 표의 이전/다음 호스트). 홈 · 저장 뒤 다시 그리기에서는 없음(↑/↓ 유지)
    async function openHostDetail(hostname, grid) {
      const modal = document.getElementById('host_detail_modal');
      const bodyEl = document.getElementById('host_detail_body');
      if (!modal || !bodyEl) return;
      const U = MoriUI;
      const seq = ++_hostDetailSeq;
      const h = _hostFromCache(hostname) || { hostname };
      const kind = (_assetCache.zabbix || []).some(x => x.hostname === hostname) ? 'zabbix' : 'fleet';  // 서버(Zabbix)면 Zabbix, 아니면 PC(Fleet)
      const _at = kind === 'zabbix' ? 'server' : 'pc';
      const dash = '-';
      const imp = (h.importance || '').trim();
      const ownerLabel = [h.owner, h.team].filter(Boolean).join(' / ') || dash;
      const excStr = h.exception_until ? `${MoriUI.day(h.exception_until)}${h.exception_reason ? ' · ' + h.exception_reason : ''}` : dash;
      const row = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;      // v 는 이미 escape 된 HTML
      const txt = (v) => escapeHtml(String(v == null ? '' : v).trim() || dash);
      const meta = `<dl class="ui-desc host-desc">
        ${row(tt('dash.dyn.lbl.type', '유형'), U.chip(_at === 'server' ? tt('dash.host.kind_server', '서버') : tt('dash.assets.kind_pc', 'PC')))}
        ${row(tt('dash.dyn.lbl.platform', '플랫폼'), txt(_platformName(h.platform)))}
        ${row(tt('dash.mine.importance', '중요도'), imp ? U.chip(_impLabel(imp)) : dash)}
        ${row(tt('dash.mine.category', '분류'), txt(h.category))}
        ${h.isms_control ? row(tt('dash.dyn.lbl.isms_control', 'ISMS-P 통제'), txt(h.isms_control)) : ''}
        ${h.iso27001_control ? row('ISO 27001', txt(h.iso27001_control)) : ''}
        ${h.latest_metric ? row(tt('dash.dyn.lbl.latest_metric', '최근 메트릭'), escapeHtml(tt('dash.metric.' + h.latest_metric, h.latest_metric)) + ': ' + txt(tt('dash.metric.' + h.latest_metric + '.' + h.latest_value, h.latest_value))) : ''}
        ${(h.unavailable_since || h.unavailable_error) ? row(tt('dash.dyn.lbl.unavailable', '불가 지속'), escapeHtml(_unavailableText(h))) : ''}
        ${row(tt('dash.dyn.lbl.status', '상태'), U.statusBadge('host', h.status || 'unknown', { small: true }))}
        ${row('IP', `<span class="mono">${txt(h.primary_ip)}</span>`)}
        ${row(tt('dash.dyn.lbl.owner_team', '담당자 / 팀'), `${escapeHtml(ownerLabel)} <button type="button" class="ui-btn sm" data-host-edit>${escapeHtml(tt('dash.dyn.edit_btn', '수정'))}</button>`)}
        ${h.risk_score != null ? row(tt('dash.dyn.lbl.risk', '리스크'), (h.risk_score && h.risk_level) ? _riskBadge(h.risk_level, true, h.risk_score) : txt(h.risk_score)) : ''}
        ${row(tt('dash.host.exception', '예외'), escapeHtml(excStr))}
        ${h.last_seen_at ? row(tt('dash.dyn.lbl.last_seen', '마지막 확인'), escapeHtml(formatTime(h.last_seen_at))) : ''}
      </dl>`;
      const canAcc = _canViewAccounts();
      bodyEl.innerHTML = _hostDeepLinks(h, kind) + meta
        + `<div id="host_detail_remed" class="m-section">${U.loading(3)}</div>`
        + (kind === 'zabbix' ? '<div id="host_detail_privreq" class="m-section"></div>' : '')
        + (canAcc ? '<div id="host_detail_acct" class="m-section"></div>' : '');
      // [수정] — 값은 onclick 문자열이 아니라 객체에서 읽는다 (열 때마다 대입 — 리스너가 쌓이지 않음)
      bodyEl.onclick = (e) => { if (e.target.closest('[data-host-edit]')) openOwnerModal(h.hostname, h.owner, h.team, h.category, _at, '', '', h.importance); };
      _dlgOpen('host_detail_modal', grid ? { title: hostname, grid } : { title: hostname });
      _loadHostRemed(hostname, seq);
      if (canAcc) _loadHostAccounts(hostname, seq);
      if (kind === 'zabbix') _loadHostPrivReq(hostname);  // 특권/sudo 승인요청 섹션 (5단계)
    }
    window.openHostDetail = openHostDetail;
    function closeHostDetail() { _dlgClose('host_detail_modal'); }
    window.closeHostDetail = closeHostDetail;

    // E: 미조치 3버킷 — 실패는 [다시 시도] 띠
    async function _loadHostRemed(hostname, seq) {
      const U = MoriUI;
      const el = () => (seq === _hostDetailSeq ? document.getElementById('host_detail_remed') : null);
      if (!el()) return;
      el().innerHTML = U.loading(3);
      try {
        const res = await fetch(`/dashboard/host-remediation/${encodeURIComponent(hostname)}`);
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        if (el()) el().innerHTML = _renderRemediation(d);
      } catch (e) {
        if (el()) U.errorInto(el(), String(e.message || e), () => _loadHostRemed(hostname, seq));
      }
    }
    function _remedBucket(title, bucket) {
      const U = MoriUI;
      const items = (bucket && bucket.items) || [];
      if (!items.length) return '';
      // 같은 CVE 가 패키지마다 한 줄 — 패키지 · 버전을 같이 보여 중복처럼 보이지 않게(N9)
      // 취약점 1건 = 호스트 · CVE · 패키지. 같은 패키지가 여러 경로 · 버전으로 깔려 있으면 "설치 위치 n곳"(_vulnLocNote)
      const pkg = (it) => [it.package_name, it.installed_version].filter(Boolean).join(' ') + (it.fixed_version ? ` → ${it.fixed_version}` : '');
      const li = items.map(it => `<li><span class="lbl">${escapeHtml(it.label || it.id)}</span>
        ${pkg(it) ? `<span class="mono">${escapeHtml(pkg(it))}</span>` : ''}${_vulnLocNote(it)}
        ${it.severity ? U.statusBadge('severity', it.severity, { small: true }) : ''}
        ${it.exception_until ? `<span class="muted">~${escapeHtml(MoriUI.day(it.exception_until))}</span>` : ''}
        ${it.plan_target_date ? `<span class="muted">D:${escapeHtml(MoriUI.day(it.plan_target_date))}</span>` : ''}</li>`).join('');
      return `<h4>${escapeHtml(title)}</h4><ul class="asset-remed">${li}</ul>`;
    }
    function _renderRemediation(d) {
      const U = MoriUI;
      const bk = d.buckets || {};
      const n = (b) => (b && b.count) || 0;
      const head = `<h3>${escapeHtml(tt('dash.host.remed_title', '조치현황 (미조치 {n}건)', { n: d.total || 0 }))}</h3>`;
      if (!d.total) return head + U.empty(tt('dash.host.remed_clear', '미조치 항목이 없습니다.'));
      // 버킷은 서버가 나눈 그대로(조치 상태 = metrics.remediation_state, 경보는 따로). 톤은 건수 > 0 일 때만 — 상태표(remediation)대로
      const defs = [
        ['exception_expired', tt('dash.host.bucket_exc', '예외 만료'), 'warning'],
        ['overdue', tt('dash.host.bucket_overdue', '조치기한 초과'), 'danger'],
        ['no_plan', tt('dash.host.bucket_no_plan', '조치 계획 없음'), 'warning'],
        ['planned', tt('dash.host.bucket_planned', '조치 예정(기한 전)'), ''],
        ['alerts', tt('dash.host.bucket_alerts', '미해결 경보'), ''],
      ];
      return head + U.kpis(defs.map(([k, label, tone]) => ({ label, value: n(bk[k]), tone: n(bk[k]) ? tone : '' })))
        + defs.map(([k, label]) => _remedBucket(label, bk[k])).join('');
    }
    // 계정 수집 호스트 ↔ 자산 연결 · 해제 단추(호스트 상세 › 로컬 계정). 성공하면 그 구획만 다시 받는다
    function _bindAcctLinks(root, hostname, seq) {
      const say = (kind, text) => { const el = root.querySelector('.acct-link-status'); if (el) el.innerHTML = text ? MoriUI.alert(kind, text) : ''; };
      const call = async (btn, method, key, body) => {
        btn.disabled = true;
        try {
          const res = await fetch(`/accounts/host-links/${encodeURIComponent(key)}`,
            Object.assign({ method }, body ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}));
          if (!res.ok) throw new Error(await MoriUI.respDetail(res));
          _loadHostAccounts(hostname, seq);
        } catch (e) { btn.disabled = false; say('danger', `${tt('dash.dyn.error_prefix', '오류: ')}${e.message || e}`); }
      };
      root.querySelectorAll('[data-acct-link]').forEach((b) => b.addEventListener('click', () => call(b, 'PUT', b.dataset.acctLink, { asset: hostname })));
      root.querySelectorAll('[data-acct-unlink]').forEach((b) => b.addEventListener('click', () => call(b, 'DELETE', b.dataset.acctUnlink)));
    }
    // 호스트 계정 섹션 (계정 열람 역할 전용, admin 조정 가능) — 실패는 조용히 비움(best-effort)
    async function _loadHostAccounts(hostname, seq) {
      const U = MoriUI;
      try {
        const ar = await fetch(`/accounts/host/${encodeURIComponent(hostname)}`);
        const acctEl = seq === _hostDetailSeq ? document.getElementById('host_detail_acct') : null;
        if (!acctEl) return;
        if (!ar.ok) { acctEl.innerHTML = ''; return; }
        const ad = await ar.json();
        if (seq !== _hostDetailSeq) return;
        const title = escapeHtml(tt('dash.acc.host_title', '로컬 계정'));
        if (!ad.count) {
          // 빈 이유는 서버 값으로: 수집이 아예 없음 / 수집 호스트명이 자산명과 달라 안 이어짐(미연결 호스트 이름) / 이 자산만 없음 (N8)
          const names = ad.unlinked_hosts || [], more = (Number(ad.unlinked_total) || 0) - names.length;
          const hosts = names.join(', ') + (more > 0 ? ' ' + tt('dash.acc.host_unlinked_more', '외 {n}', { n: more }) : '');
          const msg = names.length ? tt('dash.acc.host_unlinked', '이 자산과 연결된 계정 없음 — 계정 수집 호스트명이 자산명과 다를 수 있어요(미연결 호스트: {hosts})', { hosts })
            : ad.inventory_hosts ? tt('dash.acc.host_no_link', '이 자산과 연결된 계정 없음 (다른 호스트의 계정은 수집됨)')
            : tt('dash.acc.host_none', '수집된 계정 없음 (계정 수집 스크립트 또는 osquery push 필요)');
          // 수집 호스트명이 자산명과 달라 안 이어진 경우 — admin · security 는 여기서 바로 이 자산에 연결할 수 있다
          const linkBtns = (ad.can_link && names.length)
            ? `<div class="m-inline-actions">${names.map((n) => `<button type="button" class="ui-btn sm" data-acct-link="${escapeHtml(n)}">${escapeHtml(U.t('dash.acc.link_btn', '‘{host}’ 의 계정을 이 자산에 연결', { host: n }))}</button>`).join('')}</div>` : '';
          acctEl.innerHTML = `<h3>${title}</h3>${U.empty(msg)}${linkBtns}<div class="acct-link-status" aria-live="polite"></div>`;
          _bindAcctLinks(acctEl, hostname, seq);
          return;
        }
        const rows = (ad.accounts || []).map(a => `<li class="acc-privreq-row"><span class="mono">${escapeHtml(a.username)}</span>`
          + (a.is_privileged ? ' ' + U.chip(a.is_sudo ? 'sudo' : tt('dash.acc.priv_chip', '특권')) : '')
          + ((a.findings || []).length ? ` <span class="acc-privreq-act">${a.findings.map(_accFindBadge).join(' ')}</span>` : '') + '</li>').join('');
        // 관리자가 이 자산에 연결한 수집 호스트의 계정이면 그렇다고 적는다(해제 단추는 admin · security)
        const linked = ad.linked_hosts || [];
        const linkedNote = linked.length
          ? `<p class="hint">${escapeHtml(U.t('dash.acc.linked_note', '수집 호스트 {hosts} 의 계정을 이 자산에 연결해 보여 줘요.', { hosts: linked.join(', ') }))}`
            + (ad.can_link ? linked.map((n) => ` <button type="button" class="ui-btn sm ghost" data-acct-unlink="${escapeHtml(n)}">${escapeHtml(U.t('dash.acc.unlink_btn', '‘{host}’ 연결 해제', { host: n }))}</button>`).join('') : '') + '</p>' : '';
        acctEl.innerHTML = `<h3>${title} (${Number(ad.count) || 0}${ad.flagged ? ` · ${Number(ad.flagged) || 0}` : ''})</h3>${linkedNote}<ul class="acc-privreq">${rows}</ul><div class="acct-link-status" aria-live="polite"></div>`;
        _bindAcctLinks(acctEl, hostname, seq);
      } catch (e) { const el = document.getElementById('host_detail_acct'); if (el && seq === _hostDetailSeq) el.innerHTML = ''; }
    }
    const FLEET_URL = window.__MORI__.fleetUrl;
    const ZABBIX_URL = window.__MORI__.zabbixUrl;
    const WAZUH_URL = window.__MORI__.wazuhUrl;
    const GRAFANA_URL = window.__MORI__.grafanaUrl;

    /* PC · 서버 캐시 + hostname 색인 — /assets 를 받을 때 한 번 만든다 (행마다 전체 목록을 훑지 않게). 같은 이름이면 PC(Fleet) 먼저 */
    let _hostByName = new Map();
    function _setHostCache(data) {
      _assetCache.fleet = data.fleet?.hosts || [];
      _assetCache.zabbix = data.zabbix?.hosts || [];
      _assetCache.mine = data.mine || null;
      _hostByName = new Map();
      [..._assetCache.fleet, ..._assetCache.zabbix].forEach((h) => { if (!_hostByName.has(h.hostname)) _hostByName.set(h.hostname, h); });
    }
    /* hostname → 담당자 조회 (Fleet + Zabbix 캐시에서) */
    function _ownerForHost(hostname) {
      const found = _hostByName.get(hostname);
      if (!found) return '-';
      return [found.owner, found.team].filter(Boolean).join(' / ') || '-';
    }
    /* 호스트의 위험 = 그 호스트 취약점의 서버 산정 점수 중 최고 (B2 · D8).
       저장된 평가가 있으면 그 값, 없으면 자동 제안 — 서버(risk-summary)가 정한다. 브라우저에서 다시 계산하지 않는다.
       risk-summary 가 아직 없거나 실패하면 null(표는 '-', 가짜 점수 금지). 항목에 host_id 가 없어 hostname 으로 잇는다. */
    function _hostRisk(r) { return r.risk_score == null ? null : { score: r.risk_score, level: r.risk_level }; }
    /* hostname → 담당자/팀/예외 전체 데이터 */
    function _getOwnerData(hostname) {
      const found = _hostByName.get(hostname);
      return found ? { owner: found.owner || '', team: found.team || '', exception_until: found.exception_until || '', exception_reason: found.exception_reason || '' } : { owner: '', team: '', exception_until: '', exception_reason: '' };
    }

    // 플랫폼 칩 — 수집기 내부 이름(windows · darwin …)을 사람이 읽는 이름으로. 모르는 값은 그대로(데이터 값은 바꾸지 않음 — 보이는 글자만)
    const _PLATFORM_NAMES = { windows: 'Windows', darwin: 'macOS', macos: 'macOS', linux: 'Linux', ubuntu: 'Ubuntu', debian: 'Debian', centos: 'CentOS',
      rhel: 'RHEL', redhat: 'Red Hat', rocky: 'Rocky Linux', amzn: 'Amazon Linux', freebsd: 'FreeBSD', chrome: 'ChromeOS' };
    function _platformName(p) { const k = String(p || '').trim(); return _PLATFORM_NAMES[k.toLowerCase()] || k; }
    /* PC(Fleet)·서버(Zabbix) 자산 표 kind별 차이 — 나머지는 renderAssetTable 로 공통화.
       행 안에는 링크 · 단추를 두지 않는다(§0-7 — 행 클릭이 같이 돈다). Fleet/Zabbix 바로가기는 호스트 상세에. */
    const _ASSET_TABLE_CFG = {
      fleet: {
        empty: () => tt('dash.dyn.empty.fleet', 'Fleet에서 수집된 PC 자산이 없습니다.'),
        caption: () => tt('dash.card.assets.fleet', 'PC 자산 목록 (Fleet)'),
        col2: () => ({ key: 'platform', label: tt('dash.dyn.lbl.platform', '플랫폼'), sortable: true,
          value: (h) => _platformName(h.platform), render: (h) => ((h.platform || '').trim() ? MoriUI.chip(_platformName(h.platform)) : '-') }),
      },
      zabbix: {
        empty: () => tt('dash.dyn.empty.zabbix', 'Zabbix에서 수집된 서버 자산이 없습니다.'),
        caption: () => tt('dash.card.assets.zabbix', '서버 자산 목록 (Zabbix)'),
        col2: () => ({ key: 'category', label: tt('dash.dyn.lbl.category', '분류'), sortable: true, render: (h) => escapeHtml(h.category || '-') }),
      },
    };
    /* PC/서버 자산 표 공통 렌더. kind='fleet'|'zabbix'. 행을 누르면(Enter/Space 포함, D1) 호스트 상세 */
    function renderAssetTable(kind, hosts, containerEl) {
      const cfg = _ASSET_TABLE_CFG[kind];
      if (!cfg || !containerEl) return;
      hosts = hosts || [];
      const U = MoriUI;
      const filtered = !!(_assetCache[kind] || []).length && !hosts.length;      // 전체는 있는데 걸러서 0 인지
      const empty = filtered ? tt('dash.assets.empty_filtered', '조건에 맞는 자산이 없습니다.') : cfg.empty();
      const cols = [
        { key: 'hostname', label: tt('dash.dyn.lbl.hostname', '호스트명'), sortable: true, render: (h) => `<strong>${escapeHtml(h.hostname || '-')}</strong>` },
        cfg.col2(),
      ];
      if (kind === 'zabbix') cols.push({ key: 'importance', label: tt('dash.assets.col.importance', '중요도'), sortable: true, render: (h) => _impChip(h.importance) });
      cols.push(
        { key: 'primary_ip', label: 'IP', cls: 'mono', render: (h) => escapeHtml(h.primary_ip || '-') },
        { key: 'status', label: tt('dash.dyn.lbl.status', '상태'), sortable: true, render: (h) => U.statusBadge('host', h.status || 'unknown', { small: true }) },
        { key: 'owner', label: tt('dash.dyn.lbl.owner_team', '담당자 / 팀'), sortable: true, value: (h) => [h.owner, h.team].filter(Boolean).join(' / '),
          render: (h) => escapeHtml([h.owner, h.team].filter(Boolean).join(' / ') || '-') },
      );
      _assetTable(kind, containerEl, cols, hosts, { pageSize: 10, caption: cfg.caption(), empty, rowKey: 'hostname', mobile: 'cards',
        onRowClick: _rowOpen((h) => openHostDetail(h.hostname, containerEl._moriGrid)) });
    }

    /* 취약점 표 (#redesign-georu 8단계 §4-1) — 행을 누르면(Enter/Space 포함, D1) 그 호스트의 취약점 목록.
       서명 (rows, containerEl) 유지 — filterAssetTable 이 부른다. 행 안에는 링크 · 단추를 두지 않는다(§0-7). */
    const _SEV_KEYS = ['critical', 'high', 'medium', 'low'];
    function _trivyColumns() {
      const U = MoriUI;
      const dash = '-';
      return [
        { key: 'hostname', label: tt('dash.dyn.lbl.host', '호스트'), sortable: true,
          render: (r) => `<strong>${escapeHtml(r.hostname)}</strong><br><span class="mono muted">${escapeHtml(r.host_id)}</span>` },
        { key: 'risk', label: tt('dash.dyn.lbl.risk_score', '위험점수'), sortable: true, value: (r) => { const x = _hostRisk(r); return x ? x.score : -1; },
          render: (r) => {
            const x = _hostRisk(r);
            if (!x || !x.score) return dash;
            return _riskBadge(x.level, true, x.score);   // '자동 제안' 칩은 행에서 뺐다 (홈과 같게 — 평가 여부는 매트릭스 머리 '평가 완료 n / m')
          } },
        { key: 'by_sev', label: tt('dash.assets.col.by_severity', '심각도별'),
          render: (r) => _SEV_KEYS.filter((k) => Number(r[k]) > 0)
            .map((k) => U.statusBadge('severity', k, { small: true, label: `${U.statusLabel('severity', k)} ${Number(r[k])}` })).join(' ') || dash },
        { key: 'total', label: tt('dash.dyn.lbl.total', '합계'), num: true, sortable: true, value: (r) => Number(r.total) || 0,
          render: (r) => escapeHtml(String(Number(r.total) || 0)) },
        { key: 'rem', label: tt('dash.assets.col.remediation', '조치'),
          render: (r) => escapeHtml(U.t('dash.assets.rem_counts', '계획 {p} · 예외 {e}', { p: Number(r.vuln_plans_count) || 0, e: Number(r.vuln_exceptions_count) || 0 }))
            + ((r.action_plan || r.exception_until) ? ' ' + U.chip(tt('dash.assets.host_level', '호스트 단위')) : '') },
        { key: 'owner', label: tt('dash.dyn.lbl.owner', '담당자'), render: (r) => escapeHtml(_ownerForHost(r.hostname)) },
        { key: 'latest_detected_at', label: tt('dash.dyn.lbl.detected_date', '탐지일'), sortable: true, value: (r) => r.latest_detected_at || '',
          render: (r) => escapeHtml(formatTime(r.latest_detected_at)) },
      ];
    }
    function renderTrivyTable(rows, containerEl) {
      if (!containerEl) return;
      rows = rows || [];
      const U = MoriUI;
      const filtered = !!(_assetCache.trivy || []).length && !rows.length;      // 전체는 있는데 걸러서 0 인지
      const empty = filtered ? tt('dash.assets.empty_filtered', '조건에 맞는 자산이 없습니다.') : tt('dash.dyn.trivy_empty', 'Trivy 취약점 데이터가 없습니다.');
      _assetTable('trivy', containerEl, _trivyColumns(), rows, {
        pageSize: 10, caption: tt('dash.card.assets.trivy', '취약점 현황 (Trivy)'), empty,
        rowKey: 'host_id', mobile: 'cards',
        onRowClick: _rowOpen((r) => openVulnListModal(r.host_id, containerEl._moriGrid)),   // 글자를 긁는 중이면 열지 않음 (R9) · ↑/↓ = 표의 이전/다음 호스트
      });
    }


    /* ── 호스트별 취약점 목록 모달(M4) ─────────────────────────────────────────
       선택은 DOM 이 아니라 Set — 공용 표가 쪽 넘김 · 정렬 때 다시 그려도 유지된다(§0-7 · R5). */
    let _currentVulnListHostId = null, _vulnBulkIds = [];
    const _vulnSel = new Set();
    const _VSEV_RANK = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };
    _dlgInit('vuln_list_modal', () => { _currentVulnListHostId = null; _vulnSel.clear(); });
    const _raLabel = (v) => tt('ui.status.risk_assess.' + v, { assessed: '평가 완료', suggested: '자동 제안', doa_accept: '기본 수용' }[v] || v);
    // CVE 조치 상태는 서버 값(remediation_state — 콘솔 조치 화면 · 미조치 목록과 같은 판정). 호스트 단위 계획 · 예외가 적용된 건은 "호스트 단위" 칩
    function _vulnRem(v) { return { state: v.remediation_state || 'no_plan', host: v.remediation_host_level === true }; }
    function _vulnBulkBarHtml() {
      return `<div class="ui-toolbar vuln-bulk" role="group" aria-label="${escapeHtml(tt('dash.vuln.bulk_aria', '일괄 조치'))}">
        <span class="tb-lbl">${escapeHtml(tt('dash.dyn.bulk_selected', '선택'))} <b id="vuln_bulk_count">0</b></span>
        <button type="button" class="ui-btn sm" data-vuln-bulk="plan" disabled>${escapeHtml(tt('dash.dyn.bulk_plan', '일괄 조치 계획'))}</button>
        ${_canAssessRisk() ? `<button type="button" class="ui-btn sm" data-vuln-bulk="exception" disabled>${escapeHtml(tt('dash.dyn.bulk_exception', '일괄 조치 예외'))}</button>` : ''}
        <span class="hint">${escapeHtml(tt('dash.dyn.bulk_hint', '체크한 CVE에 한 번에 적용'))}</span>
      </div>`;
    }
    const _vulnListRow = () => (_assetCache.trivy || []).find((r) => r.host_id === _currentVulnListHostId) || null;
    // 개수 · 머리 체크(checked / indeterminate) · 일괄 단추를 Set 에 맞춘다. 표가 다시 그려지면 머리 체크를 다시 넣는다.
    function _updateVulnBulkCount() {
      const modal = document.getElementById('vuln_list_modal');
      if (!modal) return;
      const row = _vulnListRow();
      const total = row ? (row.vulns || []).length : 0;
      const n = _vulnSel.size;
      const cnt = document.getElementById('vuln_bulk_count'); if (cnt) cnt.textContent = String(n);
      modal.querySelectorAll('[data-vuln-bulk]').forEach((b) => { b.disabled = n === 0; });
      const th = modal.querySelector('#vuln_list_table thead th');
      if (th && !th.querySelector('#vuln_bulk_all')) {
        th.innerHTML = `<input type="checkbox" id="vuln_bulk_all" aria-label="${escapeHtml(tt('dash.vuln.select_all', '모두 선택'))}">`;
      }
      const all = document.getElementById('vuln_bulk_all');
      if (all) { all.checked = n > 0 && n === total; all.indeterminate = n > 0 && n < total; }
    }
    // 모두 선택 = 그 호스트의 모든 취약점 (보이는 쪽만이 아니라 — 예전 동작 유지, R5)
    function _toggleVulnBulkAll(cb) {
      const row = _vulnListRow();
      if (cb && cb.checked && row) (row.vulns || []).forEach((v) => _vulnSel.add(v.vuln_id)); else _vulnSel.clear();
      document.querySelectorAll('#vuln_list_table .vuln_bulk_cb').forEach((x) => { x.checked = _vulnSel.has(x.value); });
      _updateVulnBulkCount();
    }
    function openVulnBulkAction(mode) {
      const row = _vulnListRow();
      const own = new Set(((row && row.vulns) || []).map((v) => v.vuln_id));
      const ids = [..._vulnSel].filter((id) => own.has(id));
      if (!ids.length) return;                               // 0건이면 단추가 꺼져 있다 — 방어만
      _vulnBulkIds = ids; _vulnActionId = null; _vulnActionMode = mode === 'exception' ? 'exception' : 'plan';
      _setupVulnActionModal(null, null);
    }
    function _vulnListColumns(hostRow) {
      const U = MoriUI;
      const dash = '-';
      const hostPlanDate = MoriUI.day(hostRow.action_target_date);
      const hostEx = MoriUI.day(hostRow.exception_until);
      const cols = [
        { key: 'sel', label: '', render: (v) => `<input type="checkbox" class="vuln_bulk_cb" value="${escapeHtml(v.vuln_id)}" aria-label="${escapeHtml(U.t('dash.vuln.select_one', '{cve} 선택', { cve: v.cve || v.vuln_id }))}"${_vulnSel.has(v.vuln_id) ? ' checked' : ''}>` },
        { key: 'cve', label: 'CVE', sortable: true, primary: true, render: (v) => `<strong class="nowrap">${escapeHtml(v.cve || dash)}</strong>` },
        { key: 'severity', label: tt('dash.dyn.lbl.severity', '심각도'), sortable: true, value: (v) => _VSEV_RANK[String(v.severity || '').toLowerCase()] ?? 9,
          render: (v) => (v.severity ? U.statusBadge('severity', v.severity, { small: true }) : dash) },
      ];
      if (_canAssessRisk()) {                                // 위험등급 열은 어드민/보안만 (지금과 같음)
        cols.push({ key: 'risk', label: tt('dash.risk.col', '위험등급'), sortable: true, value: (v) => { const rk = (_riskSummary.map || {})[v.vuln_id]; return rk ? rk.score : -1; },
          render: (v) => {
            const rk = (_riskSummary.map || {})[v.vuln_id];
            const badge = rk ? _riskBadge(rk.level, true, rk.score) : dash;
            // [평가] 는 배지 아래 줄로 — 열 폭을 배지 하나 폭으로 (패널 가로 스크롤 방지)
            return `${badge}<span class="risk-act"><button type="button" class="ui-btn sm" data-vuln-risk="${escapeHtml(v.vuln_id)}">${escapeHtml(tt('dash.risk.btn', '평가'))}</button></span>`;
          } });
      }
      cols.push(
        // 폴리시 ② — 좁은 패널에서 글자 단위로 쪼개지지 않게 nowrap, 70% 패널에 가로 스크롤이 생기지 않게
        // 패키지 + 설치 → 권장 버전을 한 칸 두 줄로 (패키지 이름 / 아래 흐린 줄 '설치 → 권장')
        { key: 'package_name', label: tt('dash.vuln.col.pkg_ver', '패키지 · 버전'), sortable: true, cls: 'nowrap',
          render: (v) => `${escapeHtml(v.package_name || dash)}${v.installed_version ? `<span class="sub"><span class="mono">${escapeHtml(v.installed_version)}</span>${v.fixed_version ? ` → <b class="mono">${escapeHtml(v.fixed_version)}</b>` : ''}</span>` : ''}${_vulnLocNote(v, true)}` },
        { key: 'detected_at', label: tt('dash.dyn.lbl.detected_date', '탐지일'), sortable: true, value: (v) => v.detected_at || '', render: (v) => MoriUI.fmtTimeCell(v.detected_at) },
        { key: 'rem', label: tt('dash.assets.col.rem_state', '조치 상태'), sortable: true, value: (v) => MoriUI.REM_ORDER[_vulnRem(v).state],
          render: (v) => { const r = _vulnRem(v); return U.statusBadge('remediation', r.state, { small: true }) + (r.host ? ' ' + U.chip(tt('dash.assets.host_level', '호스트 단위')) : ''); } },
        // 조치 계획 + 조치 예외를 한 칸 두 줄로 (윗줄 계획 / 아랫줄 '예외: …') — 열 수를 줄여 패널 폭 안에
        { key: 'plan', label: tt('dash.vuln.col.plan_exc', '계획 · 예외'),
          render: (v) => {
            const p = v.plan_text || '';
            const plan = p ? `<span title="${escapeHtml(p)}">${escapeHtml(p.substring(0, 30))}${p.length > 30 ? '…' : ''}</span>${v.plan_target_date ? ` <span class="muted">~${escapeHtml(MoriUI.day(v.plan_target_date))}</span>` : ''}`
              : (hostRow.action_plan ? `<span class="muted">${escapeHtml(tt('dash.dyn.host_level_applied', '호스트 단위 적용'))}${hostPlanDate ? ' ~' + escapeHtml(hostPlanDate) : ''}</span>`
                : `<span class="muted">${escapeHtml(tt('dash.dyn.not_set', '미설정'))}</span>`);
            const why = v.exception_reason || '';
            const exc = v.exception_until ? `~${escapeHtml(v.exception_until)}${why ? ` <span title="${escapeHtml(why)}">${escapeHtml(why.substring(0, 24))}${why.length > 24 ? '…' : ''}</span>` : ''}`
              : (hostEx ? `${escapeHtml(tt('dash.dyn.host_level_applied', '호스트 단위 적용'))} ~${escapeHtml(hostEx)}`
                : escapeHtml(tt('dash.dyn.none', '없음')));
            return `${plan}<span class="sub">${escapeHtml(tt('dash.dyn.lbl.action_exception', '조치 예외'))}: ${exc}</span>`;
          } },
        // 행마다 28px 단추 2~3개 대신 [조치 ▾] 하나 — 메뉴(조치 계획 · 조치 예외)는 _vulnActMenu
        { key: '_act', label: '', action: true, render: (v) => `<button type="button" class="ui-btn sm" data-vuln-menu="${escapeHtml(v.vuln_id)}" aria-haspopup="menu" aria-expanded="false">${escapeHtml(tt('dash.vuln.act_menu', '조치'))} ${MoriUI.icon('nav_chevron-down')}</button>` },
      );
      return cols;
    }
    // 호스트 단위 계획 · 예외 안내 (CVE별 vuln_actions 와 별개 — 읽기 전용). 값은 모두 escape ({html:true} 라 직접)
    function _vulnHostBanner(hostRow) {
      const U = MoriUI;
      const hp = (hostRow.action_plan || '').trim(), hd = (hostRow.action_target_date || '').trim(), hb = (hostRow.action_updated_by || '').trim(), hx = (hostRow.exception_until || '').trim();
      if (!hp && !hx) return '';
      const rows = [];
      if (hp) {
        rows.push(`<dt>${escapeHtml(tt('dash.dyn.host_plan_title', '호스트 단위 조치 계획'))}</dt><dd>${escapeHtml(hp)}</dd>`);
        if (hd) rows.push(`<dt>${escapeHtml(tt('dash.dyn.target_date_label', '목표일'))}</dt><dd>${escapeHtml(hd)}</dd>`);
        if (hb) rows.push(`<dt>${escapeHtml(tt('dash.dyn.author_label', '작성자'))}</dt><dd>${escapeHtml(hb)}</dd>`);
      }
      if (hx) rows.push(`<dt>${escapeHtml(tt('dash.dyn.host_exception_title', '호스트 단위 조치 예외'))}</dt><dd>~${escapeHtml(hx)}${escapeHtml(tt('dash.dyn.until_suffix', ' 까지'))}</dd>`);
      return U.alert('info', `<dl class="ui-desc">${rows.join('')}</dl><p class="hint">${escapeHtml(tt('dash.dyn.cve_priority_note', '※ 아래 CVE별 계획/예외가 설정된 경우 해당 CVE에 한해 우선 적용됩니다.'))}</p>`, { html: true });
    }
    // 목록 본문 그리기. fresh = 다른 호스트로 새로 열 때(1쪽부터), 아니면 저장 뒤 같은 호스트를 다시 그림(쪽 · 정렬 유지)
    function _renderVulnListBody(hostRow, fresh) {
      const U = MoriUI;
      const subEl = document.getElementById('vuln_list_modal_subtitle');
      const bodyEl = document.getElementById('vuln_list_modal_body');
      if (!bodyEl) return;
      const title = `${hostRow.hostname}${tt('dash.dyn.vuln_count_suffix', ' 취약점 ')}${hostRow.total}${tt('dash.dyn.unit_count', '건')}`;
      MoriUI.panel.title('vulns', title);
      if (subEl) subEl.innerHTML = _SEV_KEYS.filter((k) => Number(hostRow[k]) > 0)
        .map((k) => U.statusBadge('severity', k, { small: true, label: `${U.statusLabel('severity', k)} ${Number(hostRow[k])}` })).join(' ');
      const vulns = hostRow.vulns || [];
      if (fresh || !document.getElementById('vuln_list_table')) {
        bodyEl.innerHTML = `<div id="vuln_list_notice" aria-live="polite"></div><div id="vuln_list_banner"></div>`
          + (vulns.length ? _vulnBulkBarHtml() : '') + '<div id="vuln_list_table"></div>';
      }
      document.getElementById('vuln_list_banner').innerHTML = _vulnHostBanner(hostRow);
      const tableEl = document.getElementById('vuln_list_table');
      if (!vulns.length) { tableEl.innerHTML = U.empty(tt('dash.dyn.empty.vulns', '취약점이 없습니다.')); return; }
      _assetTable('vulnlist', tableEl, _vulnListColumns(hostRow), vulns, { pageSize: 10, caption: title, mobile: 'cards', empty: tt('dash.dyn.empty.vulns', '취약점이 없습니다.') });
      _updateVulnBulkCount();
    }
    // grid: 취약점 표의 행에서 열었을 때(↑/↓ = 이전/다음 호스트). 홈 히어로에서는 없음
    function openVulnListModal(hostId, grid) {
      const U = MoriUI;
      const row = (_assetCache.trivy || []).find(r => r.host_id === hostId);
      if (!row) {                                            // 홈 히어로에서도 부르므로 자산 탭 알림 칸 대신 작은 모달
        if (U) U.modal({ title: tt('dash.assets.host_missing_title', '호스트를 찾을 수 없습니다'), body: U.alert('warning', tt('dash.dyn.host_not_found', '호스트 데이터를 찾을 수 없습니다. 자산 새로고침 후 다시 시도해 주세요.')) });
        return;
      }
      const same = _dlgIsOpen('vuln_list_modal') && _currentVulnListHostId === hostId;
      if (!same) _vulnSel.clear();
      _currentVulnListHostId = hostId;
      if (!same) { const t = document.getElementById('vuln_list_table'); if (t) t.innerHTML = ''; }   // 새 호스트는 1쪽부터
      _renderVulnListBody(row, !same);
      _dlgOpen('vuln_list_modal', grid ? { grid } : {});
    }
    function closeVulnListModal() { _dlgClose('vuln_list_modal'); }
    // 자식 모달(M6 · M7)이 저장한 뒤 — M4 가 열려 있으면 본문만 다시 그린다(showModal 을 다시 부르지 않음, §6-3 규칙 4)
    function _refreshVulnList(noticeHtml) {
      if (!_dlgIsOpen('vuln_list_modal') || !_currentVulnListHostId) return false;
      const row = _vulnListRow();
      if (!row) return false;
      const own = new Set((row.vulns || []).map((v) => v.vuln_id));
      [..._vulnSel].forEach((id) => { if (!own.has(id)) _vulnSel.delete(id); });
      _renderVulnListBody(row, false);
      const n = document.getElementById('vuln_list_notice');
      if (n) n.innerHTML = noticeHtml || '';
      return true;
    }
    // [조치 ▾] 메뉴 — 행마다 다시 그려지는 단추가 하나의 팝오버(.ui-menu)를 연다. ↑↓ · Home/End · Esc(단추로 초점) · 바깥 누름으로 닫힘.
    //   항목은 기존 data-vuln-act 단추(위임 리스너가 M6 를 연다 — 패널 위 모달 한 층)
    let _vamOpener = null;
    function _vulnActMenuEl() {
      let el = document.getElementById('vuln_act_menu');
      if (el) return el;
      el = document.createElement('div');
      el.id = 'vuln_act_menu'; el.className = 'ui-menu vuln-act-menu'; el.setAttribute('role', 'menu'); el.hidden = true;
      document.getElementById('vuln_list_modal_body')?.parentNode.appendChild(el);   // 패널 본문(.p-body) 안 — 같이 스크롤 · Tab 가두기 안
      el.addEventListener('keydown', (e) => {
        const items = [...el.querySelectorAll('[role=menuitem]')], i = items.indexOf(document.activeElement);
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); _vulnActMenuClose(true); return; }
        let n = null;
        if (e.key === 'ArrowDown') n = i + 1; else if (e.key === 'ArrowUp') n = i - 1; else if (e.key === 'Home') n = 0; else if (e.key === 'End') n = items.length - 1;
        if (n !== null) { e.preventDefault(); items[(n + items.length) % items.length].focus(); }
      });
      el.addEventListener('click', (e) => { if (e.target.closest('[data-vuln-act]')) _vulnActMenuClose(false); });
      document.addEventListener('click', (e) => { if (!el.hidden && !el.contains(e.target) && !e.target.closest('[data-vuln-menu]')) _vulnActMenuClose(false); });
      document.addEventListener('mori:panelclose', () => _vulnActMenuClose(false));
      return el;
    }
    function _vulnActMenuClose(focusBack) {
      const el = document.getElementById('vuln_act_menu');
      if (!el || el.hidden) return;
      el.hidden = true;
      if (_vamOpener) { _vamOpener.setAttribute('aria-expanded', 'false'); if (focusBack && document.contains(_vamOpener)) _vamOpener.focus(); }
      _vamOpener = null;
    }
    function _vulnActMenu(btn) {
      const el = _vulnActMenuEl();
      if (!el.hidden && _vamOpener === btn) { _vulnActMenuClose(true); return; }
      _vulnActMenuClose(false);
      const id = btn.getAttribute('data-vuln-menu');
      el.innerHTML = `<button type="button" class="ui-menu-item" role="menuitem" data-vuln-act="plan" data-vuln-id="${escapeHtml(id)}">${MoriUI.icon('action_tool')}<span>${escapeHtml(tt('dash.dyn.edit_plan_btn', '조치 계획'))}</span></button>`
        + (_canAssessRisk() ? `<button type="button" class="ui-menu-item" role="menuitem" data-vuln-act="exception" data-vuln-id="${escapeHtml(id)}">${MoriUI.icon('status_warning')}<span>${escapeHtml(tt('dash.dyn.edit_exception_btn', '조치 예외'))}</span></button>` : '');   // 예외 승인은 admin·security (서버와 같음)
      const host = el.parentNode, hr = host.getBoundingClientRect(), br = btn.getBoundingClientRect();
      el.hidden = false;
      el.style.setProperty('--vam-top', `${br.bottom - hr.top + host.scrollTop + 4}px`);
      el.style.setProperty('--vam-right', `${Math.max(8, hr.right - br.right)}px`);
      btn.setAttribute('aria-expanded', 'true');
      _vamOpener = btn;
      el.querySelector('[role=menuitem]')?.focus();
    }
    // 목록 안 단추 · 체크 — data- 속성 위임 (onclick 문자열 끼워 넣기 없음 — XSS 자리 제거)
    (function _vulnListBind() {
      const m = document.getElementById('vuln_list_modal');
      if (!m) return;
      m.addEventListener('click', (e) => {
        const mb = e.target.closest('[data-vuln-menu]'); if (mb) { _vulnActMenu(mb); return; }
        const r = e.target.closest('[data-vuln-risk]'); if (r) { openRiskModal(r.getAttribute('data-vuln-risk')); return; }
        const a = e.target.closest('[data-vuln-act]'); if (a) { openVulnActionModal(a.getAttribute('data-vuln-id'), a.getAttribute('data-vuln-act')); return; }
        const b = e.target.closest('[data-vuln-bulk]'); if (b) { openVulnBulkAction(b.getAttribute('data-vuln-bulk')); return; }
        // 정렬 · 쪽 넘김으로 다시 그려진 머리 체크 — 누른 단추는 이미 표에서 떨어져 나갔을 수 있어(closest 가 못 찾음) 가리지 않고 맞춘다
        requestAnimationFrame(_updateVulnBulkCount);
      });
      m.addEventListener('change', (e) => {
        const t = e.target;
        if (t.id === 'vuln_bulk_all') { _toggleVulnBulkAll(t); return; }
        if (t.classList && t.classList.contains('vuln_bulk_cb')) { if (t.checked) _vulnSel.add(t.value); else _vulnSel.delete(t.value); _updateVulnBulkCount(); }
      });
    })();
    /* ── PDCA Do(조치) 항목 상세 모달 — #redesign-georu 9단계 ①: <dialog class="ui-modal lg">, 표는 미조치 표와 같은 열(_pendCols) ── */
    function openPdcaDoModal() {
      const U = MoriUI;
      const d = _cmpPdca || {};
      const items = d.pending_remediations || [];
      const ps = d.pending_sources || {};
      const subtitleEl = document.getElementById('pdca_do_modal_subtitle');
      const bodyEl = document.getElementById('pdca_do_modal_body');
      if (!bodyEl) return;
      // 번역 값을 HTML 로 넣지 않는다 — 글자로만 (§7)
      if (subtitleEl) {
        subtitleEl.innerHTML = '<span>' + escapeHtml(U.t('dash.dyn.pdca.do_subtitle', '총 {n}건 조치 필요 (기한 초과 {o}건) · ', { n: d.pending_count ?? 0, o: d.overdue_count ?? 0 })
          + _cmpPendSrcText(ps)) + '</span><button type="button" class="ui-btn sm" data-cmp="pending-csv">CSV</button>';
      }
      U.table(bodyEl, _pendCols(), {
        rows: items, pageSize: 25, mobile: 'cards',                             // 정렬은 서버 순서 그대로(기한 초과가 위 — R13)
        empty: tt('dash.dyn.pdca.do_no_items', '조치가 필요한 항목이 없습니다. '), caption: tt('dash.modal.pdca_do_title', 'Do 조치가 필요한 항목'),
      });
      _dlgOpen('pdca_do_modal');
    }

    /* ── 취약점별 조치 계획 / 조치 예외 모달(M6) ─────────────────────────────
       불러오기가 끝나기 전 · 실패하면 입력과 [저장] 을 잠근다(B8 — 빈 폼을 저장해 기존 값을 덮어쓰지 않게). */
    let _vulnActionId = null, _vulnActionMode = 'plan', _vulnActionSeq = 0, _vaBusy = false;
    const _VA_FIELDS = ['vuln_plan_text', 'vuln_plan_target_date', 'vuln_plan_updated_by', 'vuln_exception_until', 'vuln_exception_reason', 'vuln_exception_updated_by'];
    _dlgInit('vuln_action_modal', () => { _vulnActionId = null; _vulnBulkIds = []; ++_vulnActionSeq; });
    function _vaStatus(tone, text) { _note(document.getElementById('vuln_action_modal_status'), tone, text); }
    function _vaLock(locked) {
      _VA_FIELDS.forEach((id) => { const e = document.getElementById(id); if (e) e.disabled = locked; });
      const s = document.getElementById('vuln_action_modal_save'); if (s) s.disabled = locked;
    }
    // 단건(vuln 있음/없음) · 일괄(_vulnBulkIds) 공용 — 제목 · 정보 상자 · 구역 전환 · 값 채우기
    function _setupVulnActionModal(vuln, host) {
      const U = MoriUI;
      const bulk = !_vulnActionId && _vulnBulkIds.length > 0;
      const isEx = _vulnActionMode === 'exception';
      const seq = ++_vulnActionSeq;
      const titleEl = document.getElementById('vuln_action_modal_title');
      if (titleEl) titleEl.textContent = bulk
        ? (isEx ? tt('dash.dyn.bulk_exception', '일괄 조치 예외') : tt('dash.dyn.bulk_plan', '일괄 조치 계획'))
        : (isEx ? tt('dash.dyn.vuln_action.exception_title', '조치 예외 설정') : tt('dash.dyn.vuln_action.plan_title', '조치 계획 작성'));
      const metaEl = document.getElementById('vuln_action_modal_meta');
      if (metaEl) {
        const dt = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;
        if (bulk) metaEl.innerHTML = U.alert('info', U.t('dash.vuln.bulk_note', '선택한 {n}건의 CVE에 같은 내용이 적용됩니다.', { n: _vulnBulkIds.length }));
        else if (vuln) metaEl.innerHTML = `<dl class="ui-desc">${dt('CVE', `<strong>${escapeHtml(vuln.cve || _vulnActionId)}</strong>`)}`
          + dt(tt('dash.dyn.lbl.severity', '심각도'), vuln.severity ? U.statusBadge('severity', vuln.severity, { small: true }) : '-')
          + dt(tt('dash.dyn.lbl.package', '패키지'), `${escapeHtml(vuln.package_name || '-')}${vuln.installed_version ? ` <span class="mono">${escapeHtml(vuln.installed_version)}${vuln.fixed_version ? ` → <b>${escapeHtml(vuln.fixed_version)}</b>` : ''}</span>` : ''}`)
          + dt(tt('dash.dyn.host_label', '호스트'), escapeHtml(host ? host.hostname : '-'))
          + ((vuln.locations || 0) > 1 ? dt(tt('dash.vuln.loc_label', '설치 위치'), _vulnLocList(vuln)) : '') + '</dl>';
        else metaEl.innerHTML = `<dl class="ui-desc">${dt('vuln_id', `<span class="mono">${escapeHtml(_vulnActionId)}</span>`)}</dl>`;
      }
      _vaStatus('', '');
      _amShow(document.getElementById('vuln_plan_section'), !isEx);
      _amShow(document.getElementById('vuln_exception_section'), isEx);
      _amShow(document.getElementById('vuln_action_modal_clear'), !bulk && isEx && !!(vuln && vuln.exception_until));
      _VA_FIELDS.forEach((id) => { const e = document.getElementById(id); if (e) e.value = ''; });
      _dlgOpen('vuln_action_modal');
      if (bulk) { _vaLock(false); return; }
      _vaLock(true);                                         // 기존 값을 받기 전에는 잠금 — 늦게 온 응답이 친 글자를 덮지 않게
      const vid = _vulnActionId;
      fetch(`/vulnerabilities/${encodeURIComponent(vid)}/action`).then(async (r) => {
        if (!r.ok) throw await MoriUI.httpError(r);
        return r.json();
      }).then((d) => {
        if (seq !== _vulnActionSeq) return;
        const set = (id, v) => { const e = document.getElementById(id); if (e) e.value = v || ''; };
        set('vuln_plan_text', d.plan_text); set('vuln_plan_target_date', d.plan_target_date); set('vuln_plan_updated_by', _currentUsername || d.plan_updated_by);   // 서버는 로그인 사용자를 작성자로 기록한다
        set('vuln_exception_until', d.exception_until); set('vuln_exception_reason', d.exception_reason); set('vuln_exception_updated_by', _currentUsername || d.exception_updated_by);
        _vaLock(false);
      }).catch((e) => {
        if (seq !== _vulnActionSeq) return;
        _vaStatus('danger', `${tt('dash.vuln.load_fail', '기존 값을 불러오지 못했습니다. 저장하면 덮어쓸 수 있어 저장을 막았습니다.')} (${String(e.message || e)})`);
      });
    }
    function openVulnActionModal(vulnId, mode) {
      _vulnActionId = vulnId; _vulnActionMode = mode === 'exception' ? 'exception' : 'plan'; _vulnBulkIds = [];
      let foundVuln = null, foundHost = null;
      for (const row of (_assetCache.trivy || [])) {
        const v = (row.vulns || []).find(x => x.vuln_id === vulnId);
        if (v) { foundVuln = v; foundHost = row; break; }
      }
      _setupVulnActionModal(foundVuln, foundHost);
    }
    function closeVulnActionModal() { _dlgClose('vuln_action_modal'); }
    // 저장 · 해제 뒤: 자산을 다시 받고 M4 가 열려 있으면 본문만 다시 그린다 (§6-3 규칙 4 — showModal 을 다시 부르지 않음)
    async function _reloadAfterVulnWrite(noticeHtml) {
      try { await loadAssets(); } catch (_) { /* 상태 줄이 실패를 보인다 */ }
      _refreshVulnList(noticeHtml);
    }
    async function _saveVulnAction() {
      const ids = (_vulnBulkIds.length && !_vulnActionId) ? _vulnBulkIds.slice() : (_vulnActionId ? [_vulnActionId] : []);
      const btn = document.getElementById('vuln_action_modal_save');
      if (!ids.length || _vaBusy || (btn && btn.disabled)) return;
      const U = MoriUI;
      const bulk = !_vulnActionId;
      const path = _vulnActionMode === 'exception' ? 'exception' : 'plan';
      const val = (id) => (document.getElementById(id) || {}).value || '';
      const body = path === 'exception'
        ? { exception_until: val('vuln_exception_until'), exception_reason: val('vuln_exception_reason'), exception_updated_by: val('vuln_exception_updated_by') || tt('dash.dyn.operator', '운영자') }
        : { plan_text: val('vuln_plan_text'), plan_target_date: val('vuln_plan_target_date'), plan_updated_by: val('vuln_plan_updated_by') || tt('dash.dyn.operator', '운영자') };
      _vaBusy = true;
      if (btn) { btn.disabled = true; btn.setAttribute('aria-busy', 'true'); }
      _vaStatus('', tt('dash.dyn.saving', '저장 중...'));
      let okc = 0, failc = 0, lastErr = '';
      try {
        for (const id of ids) {                              // 건마다 차례로 (지금과 같음)
          try {
            const res = await fetch(`/vulnerabilities/${encodeURIComponent(id)}/${path}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
            if (res.ok) okc++; else { failc++; lastErr = await MoriUI.respDetail(res); }
          } catch (e) { failc++; lastErr = String(e.message || e); }
        }
      } finally {
        _vaBusy = false;
        if (btn) { btn.disabled = false; btn.removeAttribute('aria-busy'); }
      }
      if (failc) {                                           // 일부 실패: 오류를 보인 채, 성공한 것은 새 값으로 다시 그린다
        _vaStatus('danger', `${U.t('dash.vuln.partial_fail', '{ok}건 성공, {fail}건 실패', { ok: okc, fail: failc })}${lastErr ? ' — ' + lastErr : ''}`);
        if (okc) await _reloadAfterVulnWrite();
        return;
      }
      _dlgClose('vuln_action_modal');
      if (bulk) _vulnSel.clear();
      await _reloadAfterVulnWrite(U.alert('success', tt('dash.dyn.saved', '저장되었습니다.')));
    }
    // 예외 해제 — confirm() 대신 MoriUI.confirm (M6 위에 쌓인다)
    async function _clearVulnException() {
      const U = MoriUI;
      const id = _vulnActionId;
      if (!id || _vaBusy) return;
      const ok = await U.confirm({ title: tt('dash.modal.clear_exception', '예외 해제'), body: tt('dash.dyn.confirm_clear_exception', '이 취약점의 예외 처리를 해제하시겠습니까?'),
        danger: true, okLabel: tt('dash.modal.clear_exception', '예외 해제') });
      if (!ok || _vulnActionId !== id) return;
      const btn = document.getElementById('vuln_action_modal_clear');
      _vaBusy = true;
      if (btn) { btn.disabled = true; btn.setAttribute('aria-busy', 'true'); }
      _vaStatus('', tt('dash.dyn.clearing', '해제 중...'));
      try {
        const res = await fetch(`/vulnerabilities/${encodeURIComponent(id)}/exception`, { method: 'DELETE' });
        if (!res.ok) throw await MoriUI.httpError(res);
        _dlgClose('vuln_action_modal');
        await _reloadAfterVulnWrite(U.alert('success', tt('dash.dyn.saved', '저장되었습니다.')));
      } catch (err) {
        _vaStatus('danger', `${tt('dash.dyn.error_prefix', '오류: ')}${String(err.message || err)}`);
      } finally {
        _vaBusy = false;
        if (btn) { btn.disabled = false; btn.removeAttribute('aria-busy'); }
      }
    }
    (function _vulnActionBind() {                            // 한 번만 (스크립트가 </body> 앞이라 DOM 이 이미 있다)
      document.getElementById('vuln_action_modal_save')?.addEventListener('click', _saveVulnAction);
      document.getElementById('vuln_action_modal_clear')?.addEventListener('click', _clearVulnException);
    })();

    /* ── 위험성 평가 (R-4) ─────────────────────────────────────────────── */
    let _riskSummary = { items: [], map: {}, by_level: {} };
    // risk-summary 를 받으면 색인 하나 — map: vuln_id → 항목. 호스트 위험점수는 /assets 행의 서버 값(risk_score)이라 여기서 다시 계산하지 않는다(J-08)
    function _setRiskSummary(data) {
      if (data.failed && _riskSummary.level_by_score) data.level_by_score = _riskSummary.level_by_score;
      _riskSummary = data;
      data.map = {};
      (data.items || []).forEach((it) => { data.map[it.vuln_id] = it; });
    }
    let _riskModalVulnId = null, _riskModalSeq = 0, _riskSaving = false, _riskLoading = null, _doaSaving = false;
    let _riskDoa = 4;  // 위험 수용 기준(DoA) 점수 1~9 /settings/risk 에서 로드
    _dlgInit('risk_modal', () => { _riskModalVulnId = null; ++_riskModalSeq; });

    // (통제 이행 상태 EN 표시 _IMPL_EN · _locImpl 은 9단계 ② 에서 지웠다 — 공용 상태표 kind 'control' 이 대신)

    // 위험도 배지 — 공용 상태표 kind 'risk'(색 + 아이콘 + 글자, B3). 점수가 있으면 'N점 · 등급'. 서명 (level, small, score) 유지
    function _riskBadge(level, small, score) {
      const U = MoriUI;
      const lbl = U.statusLabel('risk', level);
      return U.statusBadge('risk', level, { small: !!small, label: (score != null && score !== '') ? `${score}${tt('dash.risk.pt', '점')} · ${lbl}` : lbl });
    }
    window._riskBadge = _riskBadge;

    // 위험 요약 받기 — 받기 → 채우기 → (칸이 있으면) 그리기. 진행 중이면 같은 약속(B11). force = 저장 뒤 새로 받기
    function loadRiskMatrix(force) {
      if (!_canAssessRisk()) return Promise.resolve();   // 위험평가는 admin·security 전용(서버도 403)
      if (_riskLoading && force !== true) return _riskLoading;
      const prev = _riskLoading;
      const p = (async () => {
        if (prev) { try { await prev; } catch (_) { /* 앞 요청 실패는 무시 */ } }
        const U = MoriUI;
        try {
          const res = await fetch('/vulnerabilities/risk-summary?source=trivy');
          if (!res.ok) throw await MoriUI.httpError(res);
          const data = await res.json();
          _setRiskSummary(data);
          if (document.getElementById('risk_matrix_box')) renderRiskMatrix(data);
          // B2: 취약점 표의 위험점수는 이 값 — 표가 이미 그려져 있으면 한 번 더 (걸러내기 값 유지)
          if (document.querySelector('#trivy_table .ui-table')) filterAssetTable('trivy');
        } catch (e) {
          const box = document.getElementById('risk_matrix_box');
          if (box) { if (U) U.errorInto(box, String(e.message || e), () => loadRiskMatrix(true)); else box.textContent = String(e.message || e); }
        }
      })();
      _riskLoading = p;
      p.finally(() => { if (_riskLoading === p) _riskLoading = null; });
      return p;
    }
    window.loadRiskMatrix = loadRiskMatrix;

    // ── DoA(수용가능 위험 기준) 로드/저장 — 위험 역할만 (B10) ──────────────────
    async function loadRiskDoa() {
      if (!_canAssessRisk()) return;
      try {
        const res = await fetch('/settings/risk');
        if (!res.ok) return;
        const d = await res.json();
        if (d.doa != null) _riskDoa = d.doa;
        _renderDoaCtl();
      } catch (e) { /* best-effort */ }
    }

    function _renderDoaCtl() {
      const el = document.getElementById('risk_doa_ctl');
      if (!el) return;
      const canEdit = (_currentUserRole === 'admin');        // 서버 PUT /settings/risk 도 admin 만
      const label = escapeHtml(tt('dash.risk.doa_label', '위험 수용 기준(DoA)'));
      const pt = escapeHtml(tt('dash.risk.pt', '점'));
      if (canEdit) {
        let opts = '';
        for (let i = 1; i <= 9; i++) opts += `<option value="${i}"${i === _riskDoa ? ' selected' : ''}>${i}${pt}</option>`;
        el.innerHTML = `<div class="ui-toolbar risk-doa"><label class="tb-lbl" for="doa_input">${label}</label><select id="doa_input">${opts}</select>
          <button type="button" class="ui-btn sm primary" id="doa_save">${escapeHtml(tt('dash.risk.doa_save', '저장'))}</button><span id="doa_status" aria-live="polite"></span>
          <p class="hint">${escapeHtml(tt('dash.risk.doa_help', '이 점수(1~9) 이하 위험은 기본 수용가능으로 분류됩니다.'))}</p></div>`;
      } else {
        el.innerHTML = `<p class="hint risk-doa">${label}: <b>${escapeHtml(String(_riskDoa))}${pt}</b> ${escapeHtml(tt('dash.risk.doa_readonly', '이하 기본 수용'))}</p>`;
      }
    }

    async function saveRiskDoa() {
      const sel = document.getElementById('doa_input');
      const status = document.getElementById('doa_status');
      const btn = document.getElementById('doa_save');
      if (!sel || _doaSaving) return;
      const U = MoriUI;
      const show = (tone, text) => { if (status) status.innerHTML = U.alert(tone, text); };
      const val = parseInt(sel.value, 10);
      _doaSaving = true;
      if (btn) { btn.disabled = true; btn.setAttribute('aria-busy', 'true'); }
      try {
        const res = await fetch('/settings/risk', {
          method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ doa: val }),
        });
        if (!res.ok) { show('danger', `${tt('dash.risk.doa_err', '저장 실패')}: ${await MoriUI.respDetail(res)}`); return; }
        const d = await res.json();
        _riskDoa = d.doa;
        show('success', tt('dash.risk.doa_ok', '저장됨'));
        loadRiskMatrix(true);  // 매트릭스 수용 칸 갱신
      } catch (e) {
        show('danger', `${tt('dash.risk.doa_err', '저장 실패')}: ${String(e.message || e)}`);
      } finally {
        _doaSaving = false;
        if (btn) { btn.disabled = false; btn.removeAttribute('aria-busy'); }
      }
    }

    // D3: 매트릭스는 카드 안에 늘 펼친다. 이 함수는 "취약점 탭 → 카드로 스크롤"(부르는 곳 호환).
    function openRiskMatrixModal() {
      const onTrivy = document.getElementById('tab_assets')?.classList.contains('active') && currentAssetTab === 'trivy';
      if (!onTrivy) _gotoTab('assets:trivy');
      document.getElementById('risk_matrix_card')?.scrollIntoView({ block: 'start' });
    }
    window.openRiskMatrixModal = openRiskMatrixModal;

    /* 매트릭스 칸 · 등급 칩 → 해당 구간의 실제 취약점 · 호스트 목록 모달(M8). D4: [평가] 는 M8 을 닫지 않고 위에 M7 을 쌓는다 */
    let _riskBucketPred = null, _riskBucketLevel = null;
    _dlgInit('risk_bucket_modal', () => { _riskBucketPred = null; });
    const _riskAssessState = (it) => (it.doa_accept ? 'doa_accept' : it.assessed ? 'assessed' : 'suggested');
    function _riskBucketColumns() {
      const U = MoriUI;
      const cols = [
        { key: 'score', label: tt('dash.risk.col', '위험등급'), sortable: true, value: (it) => Number(it.score) || 0, render: (it) => _riskBadge(it.level, true, it.score) },
        { key: 'cve', label: 'CVE', sortable: true, render: (it) => `<strong>${escapeHtml(it.cve || '-')}</strong>` },
        { key: 'hostname', label: tt('dash.risk.prov.host', '자산'), sortable: true, render: (it) => escapeHtml(it.hostname || '-') },
        { key: 'severity', label: tt('dash.dyn.lbl.severity', '심각도'), sortable: true, value: (it) => _VSEV_RANK[String(it.severity || '').toLowerCase()] ?? 9,
          render: (it) => (it.severity ? U.statusBadge('severity', it.severity, { small: true }) : '-') },
        { key: 'state', label: tt('dash.risk.status', '상태'), render: (it) => { const s = _riskAssessState(it); return U.statusBadge('risk_assess', s, { small: true, label: _raLabel(s) }); } },
      ];
      if (_canAssessRisk()) cols.push({ key: 'act', label: tt('dash.risk.btn', '평가'),
        render: (it) => `<button type="button" class="ui-btn sm" data-vuln-risk="${escapeHtml(it.vuln_id)}">${escapeHtml(tt('dash.risk.btn', '평가'))}</button>` });
      return cols;
    }
    // 구간 목록 그리기 — fresh = 새로 열 때(1쪽부터), 아니면 M7 저장 뒤 같은 구간을 다시 거름(쪽 · 정렬 유지)
    function _riskBucketRows(fresh) {
      const U = MoriUI;
      const bodyEl = document.getElementById('risk_bucket_modal_body');
      if (!bodyEl || !_riskBucketPred) return;
      const items = (_riskSummary.items || []).filter(_riskBucketPred);
      const lvl = U.statusLabel('risk', _riskBucketLevel);
      const title = `${tt('dash.risk.bucket_title', '위험 상세')} · ${lvl} (${items.length})`;
      MoriUI.panel.title('risk', title);
      if (fresh || !document.getElementById('risk_bucket_table')) bodyEl.innerHTML = '<div id="risk_bucket_notice" aria-live="polite"></div><div id="risk_bucket_table"></div>';
      _assetTable('bucket', document.getElementById('risk_bucket_table'), _riskBucketColumns(), items, { pageSize: 10, caption: title, mobile: 'cards', empty: tt('dash.dyn.empty.vulns', '취약점이 없습니다.') });
    }
    function _openRiskBucket(pred, level) {
      _riskBucketPred = pred; _riskBucketLevel = level;
      _riskBucketRows(true);
      _dlgOpen('risk_bucket_modal');
    }
    function _refreshRiskBucket(noticeHtml) {
      if (!_dlgIsOpen('risk_bucket_modal') || !_riskBucketPred) return false;
      _riskBucketRows(false);
      const n = document.getElementById('risk_bucket_notice');
      if (n) n.innerHTML = noticeHtml || '';
      return true;
    }
    function openRiskLevelModal(level) { _openRiskBucket(it => it.level === level, level); }
    function openRiskCellModal(impact, likelihood) {
      impact = Number(impact); likelihood = Number(likelihood);
      _openRiskBucket(it => it.impact === impact && it.likelihood === likelihood, _levelForScore(impact * likelihood));
    }
    function closeRiskBucketModal() { _dlgClose('risk_bucket_modal'); }
    window.openRiskLevelModal = openRiskLevelModal;
    window.openRiskCellModal = openRiskCellModal;
    window.closeRiskBucketModal = closeRiskBucketModal;

    // 점수 → 등급 경계는 서버(risk_assessment.RISK_LEVELS) — risk-summary 의 level_by_score 를 읽기만 한다(J-09)
    function _levelForScore(s) { return (_riskSummary.level_by_score || {})[String(s)] || ''; }

    // 위험성 평가 매트릭스 — 실제 표 + 칸은 <button>(0건은 disabled). 칸 톤은 공용 상태표 risk 의 tone.
    // DoA 이하 칸은 등급 글자를 지우지 않고 .accepted(점선) + "기본 수용" 글자를 더한다(색만으로 전달하지 않음).
    function renderRiskMatrix(data) {
      const box = document.getElementById('risk_matrix_box');
      const assessedEl = document.getElementById('risk_matrix_assessed');
      const U = MoriUI;
      if (data.doa != null) _riskDoa = data.doa;
      if (assessedEl) {
        const acc = (data.accepted != null) ? ` · ${tt('dash.risk.accepted', '기본수용')} ${data.accepted}` : '';
        const head = U.t('dash.risk.assessed_head', '평가 완료 {a} / {t}', { a: data.assessed || 0, t: data.total || 0 });
        assessedEl.textContent = head + acc;
      }
      const ctl = document.getElementById('risk_doa_ctl');
      if (ctl && !ctl.firstElementChild && _canAssessRisk()) _renderDoaCtl();   // /settings/risk 전에 그려도 DoA 칸이 비지 않게
      if (!box) return;
      const cellsData = data.cells || [];                    // 칸별 점수 · 등급 · 건수 · 기본 수용 건수 — 모두 서버 값
      const impactByRow = [3,2,1], likeByCol = [1,2,3];
      const axis = { 3: _impLabel('상'), 2: _impLabel('중'), 1: _impLabel('하') };
      const pt = tt('dash.risk.pt', '점');
      // 축 이름은 표 머리에(따로 떨어진 '발생가능성 → · ↑ 영향도' 줄 대신). 모서리 칸 = 세로축 이름
      const head = `<thead><tr><td></td><th scope="colgroup" colspan="3" class="rm-axis">${escapeHtml(tt('dash.risk.likelihood', '발생가능성'))} →</th></tr>`
        + `<tr><th scope="col" class="rm-axis rm-corner">${escapeHtml(tt('dash.risk.impact', '영향도'))} ↓</th>${likeByCol.map(l => `<th scope="col">${escapeHtml(axis[l])}</th>`).join('')}</tr></thead>`;
      let body = '';
      for (let r = 0; r < 3; r++) {
        let cells = `<th scope="row">${escapeHtml(axis[impactByRow[r]])}</th>`;
        for (let c = 0; c < 3; c++) {
          const imp = impactByRow[r], lk = likeByCol[c];
          const cd = (cellsData[r] && cellsData[r][c]) || {};
          const s = cd.score ?? '–', lvl = cd.level || '', n = Number(cd.count || 0);
          const accepted = cd.within_doa === true;          // DoA 이하 칸 — 칸의 '기본 수용 k' 는 서버가 센 건수(머리줄 기본수용 = 칸 합, D-12)
          const lvLabel = U.statusLabel('risk', lvl);
          // 이름 = 보이는 글자 그대로 + 낭독 전용 꼬리(축 · 건수). aria-label 로 덮지 않는다 (axe label-content-name-mismatch). 0건은 '–'
          const tail = U.t('dash.risk.cell_tail', '영향도 {i} × 발생가능성 {l}, {n}건', { i: axis[imp], l: axis[lk], n });
          cells += `<td><button type="button" class="risk-cell t-${escapeHtml(U.statusMeta('risk', lvl).tone)}${accepted ? ' accepted' : ''}" data-risk-cell="${imp}x${lk}"${n ? '' : ' disabled'}>`
            + `<span class="pt">${s}${escapeHtml(pt)}</span><b class="n">${n ? n : '–'}</b><span class="lv">${escapeHtml(lvLabel)}</span>`
            + (accepted ? `<span class="acc">${escapeHtml(_raLabel('doa_accept') + (n ? ' ' + Number(cd.accepted || 0) : ''))}</span>` : '') + `<span class="ui-sr-only">, ${escapeHtml(tail)}</span></button></td>`;
        }
        body += `<tr>${cells}</tr>`;
      }
      const chips = ['매우높음', '높음', '중간', '낮음'].map(lv => {
        const n = Number((data.by_level && data.by_level[lv]) || 0);
        const inner = `${U.statusBadge('risk', lv, { small: true })} <b>${n}</b>`;
        return n ? `<button type="button" class="ui-chip" data-risk-level="${escapeHtml(lv)}">${inner}</button>` : `<span class="ui-chip">${inner}</span>`;
      }).join(' ');
      // 오른쪽 = 위험점수 TOP 3 (받아 둔 위험 요약 items — 홈 위험 TOP 과 같은 순서). 행을 누르면 평가(M7)
      const top3 = ((data.items || (_riskSummary && _riskSummary.items) || [])).slice(0, 3);
      const topHtml = top3.length
        ? `<ol class="rm-top">${top3.map((it) => `<li><button type="button" class="rm-top-item" data-vuln-risk="${escapeHtml(it.vuln_id)}">${_riskBadge(it.level, true, it.score)}<span class="cve">${escapeHtml(it.cve || '-')}</span><span class="sub">${escapeHtml(it.hostname || '')}</span></button></li>`).join('')}</ol>`
        : U.empty(tt('dash.hero.no_risk', '평가 대상 취약점이 없습니다.'), { icon: 'check' });
      box.innerHTML = `<div class="risk-matrix-wrap rm-layout">
        <div class="rm-left">
          <table class="risk-matrix" aria-label="${escapeHtml(tt('dash.risk.matrix_aria', '위험성 평가 매트릭스 (영향도 × 발생가능성)'))}">${head}<tbody>${body}</tbody></table>
          <div class="risk-legend">${chips}<p class="hint">${escapeHtml(tt('dash.risk.doa_note', 'DoA 기준: {n}점 이하는 기본 수용가능', { n: _riskDoa }))}</p></div>
        </div>
        <div class="rm-right"><h3 class="rm-top-h">${escapeHtml(tt('dash.risk.top3', '위험점수 TOP 3'))}</h3>${topHtml}</div>
      </div>`;
    }
    // 매트릭스 칸 · 칩 · DoA 저장 — 위임 (#tab_assets 위임과 겹쳐도 열기는 같은 결과, DoA 저장은 _doaSaving 이 막는다)
    (function _riskMatrixBind() {
      document.getElementById('risk_matrix_box')?.addEventListener('click', (e) => {
        const cell = e.target.closest('[data-risk-cell]');
        if (cell && !cell.disabled) { const [i, l] = cell.getAttribute('data-risk-cell').split('x').map(Number); openRiskCellModal(i, l); return; }
        const lv = e.target.closest('[data-risk-level]'); if (lv) { openRiskLevelModal(lv.getAttribute('data-risk-level')); return; }
        const tv = e.target.closest('[data-vuln-risk]'); if (tv && _canAssessRisk()) openRiskModal(tv.getAttribute('data-vuln-risk'));
      });
      document.getElementById('risk_doa_ctl')?.addEventListener('click', (e) => { if (e.target.closest('#doa_save')) saveRiskDoa(); });
      document.getElementById('risk_bucket_modal')?.addEventListener('click', (e) => {
        const r = e.target.closest('[data-vuln-risk]'); if (r) openRiskModal(r.getAttribute('data-vuln-risk'));
      });
    })();

    /* 위험성 평가 모달(M7) */
    const _RISK_FIELDS = ['risk_impact', 'risk_likelihood', 'risk_treatment', 'risk_accept_reason', 'risk_accept_approver', 'risk_residual', 'risk_review_due', 'risk_assessed_by'];
    function _riskStatus(tone, text) { _note(document.getElementById('risk_modal_status'), tone, text); }
    function _riskLock(locked) {
      _RISK_FIELDS.forEach((id) => { const e = document.getElementById(id); if (e) e.disabled = locked; });
      const s = document.getElementById('risk_modal_save'); if (s) s.disabled = locked;
    }
    function _riskRecalc() {
      const impEl = document.getElementById('risk_impact'), lkEl = document.getElementById('risk_likelihood');
      const gradeEl = document.getElementById('risk_modal_grade');
      if (!impEl || !lkEl || !gradeEl) return;
      const imp = parseInt(impEl.value, 10) || 2;
      const lk = parseInt(lkEl.value, 10) || 1;
      const s = imp * lk, level = _levelForScore(s);
      const U = MoriUI;
      const note = gradeEl.dataset.suggested === '1' ? ' ' + U.chip(tt('dash.risk.suggested_note', '자동 제안 등급 (저장 전)')) : '';
      gradeEl.innerHTML = `${_riskBadge(level, false, s)} <span class="risk-formula">${escapeHtml(tt('dash.risk.impact', '영향도'))} ${imp} × ${escapeHtml(tt('dash.risk.likelihood', '발생가능성'))} ${lk} = <b>${s}</b></span>${note}`;
    }

    async function openRiskModal(vulnId) {
      const U = MoriUI;
      const seq = ++_riskModalSeq;
      _riskModalVulnId = vulnId;
      _riskStatus('', '');
      // 폼을 비우고 잠근다 — 앞 취약점의 값이 보이는 동안 저장하면 다른 취약점에 들어갔다
      _RISK_FIELDS.forEach((id) => { const e = document.getElementById(id); if (e) e.value = id === 'risk_impact' ? '2' : id === 'risk_likelihood' ? '1' : ''; });
      _riskLock(true);
      const gradeEl = document.getElementById('risk_modal_grade');
      if (gradeEl) { gradeEl.dataset.suggested = '0'; gradeEl.innerHTML = U.loading(1); }
      const it = (_riskSummary.map || {})[vulnId];
      const metaEl = document.getElementById('risk_modal_meta');
      if (metaEl) {
        const dt = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;
        metaEl.innerHTML = it
          ? `<dl class="ui-desc">${dt('CVE', `<strong>${escapeHtml(it.cve)}</strong>`)}${dt(tt('dash.dyn.lbl.severity', '심각도'), it.severity ? U.statusBadge('severity', it.severity, { small: true }) : escapeHtml(it.severity || '-'))}${dt(tt('dash.risk.prov.host', '자산'), escapeHtml(it.hostname))}</dl>`
          : `<dl class="ui-desc">${dt('vuln_id', `<span class="mono">${escapeHtml(vulnId)}</span>`)}</dl>`;
      }
      const prov = document.getElementById('risk_provenance');
      _amShow(prov, false);
      _dlgOpen('risk_modal');
      try {
        const res = await fetch(`/vulnerabilities/${encodeURIComponent(vulnId)}/risk`);
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        if (seq !== _riskModalSeq) return;                  // 그 사이 닫았거나 다른 취약점을 열었다
        if (gradeEl) gradeEl.dataset.suggested = d.suggested ? '1' : '0';
        const set = (id, v) => { const e = document.getElementById(id); if (e) e.value = v; };
        set('risk_impact', String(d.impact || 2));
        set('risk_likelihood', String(d.likelihood || 1));
        set('risk_treatment', d.treatment || '');
        set('risk_accept_reason', d.accept_reason || '');
        set('risk_accept_approver', d.accept_approver || '');
        set('risk_residual', d.residual_level || '');
        set('risk_review_due', d.review_due || '');
        set('risk_assessed_by', _currentUsername || d.assessed_by || '');   // 서버는 로그인 사용자를 평가자로 기록한다
        _riskLock(false);
        _riskRecalc();
        if (_currentUserRole === 'admin' && d.suggestion && d.suggestion.provenance && prov) {   // 산정 근거는 admin 만 (지금 규칙)
          const p = d.suggestion.provenance, inp = d.suggestion.inputs || {};
          const yn = (b) => (b ? tt('dash.risk.prov.yes', '있음') : tt('dash.risk.prov.no', '없음'));
          const impSrc = p.importance_source === 'owner' ? tt('dash.risk.prov.owner', ' (담당자 지정)') : tt('dash.risk.prov.auto', ' (자동분류)');
          const rows = [
            [tt('dash.risk.prov.source', '데이터 소스'), p.data_source],
            [tt('dash.risk.prov.host', '자산(호스트)'), p.hostname],
            [tt('dash.risk.prov.pkg', '패키지'), (p.package_name || '-') + (p.installed_version ? (' ' + p.installed_version) : '') + (p.fixed_version ? (' → ' + p.fixed_version) : '')],
            [tt('dash.risk.prov.importance', '자산 중요도'), (p.importance ? _impLabel(p.importance) : '-') + impSrc],
            [tt('dash.risk.prov.severity', '심각도'), inp.severity ? (U.statusLabel('severity', inp.severity)) : ''],
            [tt('dash.risk.prov.fixed', '패치 존재(보정)'), yn(inp.fixed_available)],
            [tt('dash.risk.prov.exc', '예외 만료(보정)'), yn(inp.exception_expired)],
          ];
          if (p.detected_at) rows.push([tt('dash.risk.prov.detected', '탐지일'), formatTime(p.detected_at)]);
          prov.classList.add('m-section');
          prov.innerHTML = `<h3>${escapeHtml(tt('dash.risk.provenance_title', '산정 근거 (관리자 전용)'))}</h3><dl class="ui-desc">`
            + rows.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v == null || v === '' ? '-' : String(v))}</dd>`).join('') + '</dl>';
          _amShow(prov, true);
        }
      } catch (e) {
        if (seq !== _riskModalSeq) return;
        if (gradeEl) gradeEl.innerHTML = '';
        _riskStatus('danger', `${tt('dash.dyn.error_prefix', '오류: ')}${String(e.message || e)}`);   // [저장] 은 꺼진 채
      }
    }
    window.openRiskModal = openRiskModal;
    function closeRiskModal() { _dlgClose('risk_modal'); }
    window.closeRiskModal = closeRiskModal;

    async function saveRiskAssessment() {
      const vid = _riskModalVulnId;
      const btn = document.getElementById('risk_modal_save');
      if (!vid || _riskSaving || (btn && btn.disabled)) return;   // 연타 · 불러오기 전 저장 막기
      const val = (id) => (document.getElementById(id) || {}).value || '';
      const body = {
        impact: parseInt(val('risk_impact'), 10),
        likelihood: parseInt(val('risk_likelihood'), 10),
        treatment: val('risk_treatment'),
        accept_reason: val('risk_accept_reason'),
        accept_approver: val('risk_accept_approver'),
        residual_level: val('risk_residual'),
        review_due: val('risk_review_due'),
        assessed_by: val('risk_assessed_by'),
      };
      const U = MoriUI;
      _riskSaving = true;
      if (btn) { btn.disabled = true; btn.setAttribute('aria-busy', 'true'); }
      _riskStatus('', '…');
      try {
        const res = await fetch(`/vulnerabilities/${encodeURIComponent(vid)}/risk`, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) { _riskStatus('danger', `${tt('dash.risk.save_fail', '위험성 평가 저장 실패')}: ${await MoriUI.respDetail(res)}`); return; }
        _dlgClose('risk_modal');                              // 바로 닫는다(700ms 사이 한 번 더 누를 수 있었다)
        await loadRiskMatrix(true);
        const ok = U.alert('success', tt('dash.risk.saved_toast', '위험성 평가를 저장했습니다.'));
        const a = _refreshVulnList(ok);                      // B4: _currentVulnListHostId 로 — 다른 호스트의 행으로 바뀌지 않는다
        const b = _refreshRiskBucket(ok);                    // D4: M8 의 행도 새 값으로
        if (!a && !b && document.getElementById('tab_assets')?.classList.contains('active')) {
          const n = document.getElementById('assets_notice'); if (n) n.innerHTML = ok;
        }
        if (document.getElementById('tab_dashboard')?.classList.contains('active')) {
          try { renderSecurityHero(true); } catch (_) { /* 홈 위험 TOP 갱신은 best-effort */ }
        }
      } catch (e) {
        _riskStatus('danger', `${tt('dash.risk.save_fail', '위험성 평가 저장 실패')}: ${String(e.message || e)}`);
      } finally {
        _riskSaving = false;
        if (btn) { btn.disabled = false; btn.removeAttribute('aria-busy'); }
      }
    }
    (function _riskModalBind() {
      const m = document.getElementById('risk_modal');
      if (!m) return;
      m.addEventListener('change', (e) => { if (e.target.id === 'risk_impact' || e.target.id === 'risk_likelihood') _riskRecalc(); });
      m.addEventListener('click', (e) => {
        if (e.target.closest('#risk_modal_save')) saveRiskAssessment();
      });
    })();
    /* 프로필 메뉴 → 내 서버 바로가기 */
    function shortcutMyServers() {
      const menu = document.getElementById('account_menu');
      if (menu) menu.style.display = 'none';
      switchTab('assets');
      switchAssetTab('mine');
    }
    window.shortcutMyServers = shortcutMyServers;

    /* ── 담당자/카테고리 편집 모달(M3) ──────────────────────────────────────
       서명 그대로. 숨긴 줄의 키는 저장 본문에서 뺀다(B17 — 서버는 키가 없으면 옛 값을 지킨다).
       중요도는 /assets 의 값(자동 분류일 수 있음)이 아니라 담당자 대장(GET /assets/owners)의 재정의 값으로 채운다(B18). */
    let _ownerOrigImportance = null, _ownerSeq = 0, _ownerBusy = false;
    function _ownerStatus(tone, text) { _note(document.getElementById('owner_modal_status'), tone, text); }
    function openOwnerModal(hostname, owner, team, category, assetType, exceptionUntil, exceptionReason, importance) {
      const set = (id, v) => { const e = document.getElementById(id); if (e) e.value = v || ''; };
      set('owner_modal_hostname', hostname);
      set('owner_modal_owner', owner);
      set('owner_modal_team', team);
      set('owner_modal_category', category);
      set('owner_modal_exception_until', exceptionUntil);
      set('owner_modal_exception_reason', exceptionReason);
      _ownerStatus('', '');
      // PC 자산은 카테고리 · 중요도 숨김(서버만), 처리 예외 기한은 Trivy 에서만(D2 이후 부르는 곳 없음 — 늘 숨김)
      const isServer = assetType === 'server';
      _amShow(document.getElementById('owner_modal_category_row'), isServer);
      _amShow(document.getElementById('owner_modal_importance_row'), isServer);
      _amShow(document.getElementById('owner_modal_exception_row'), assetType === 'trivy');
      const titleMap = { server: tt('dash.dyn.asset_detail.server', '서버 자산 상세페이지'), pc: tt('dash.dyn.asset_detail.pc', 'PC 자산 상세페이지') };
      const titleEl = document.getElementById('owner_modal_title');
      if (titleEl) titleEl.textContent = `${titleMap[assetType] || tt('dash.dyn.asset_detail.default', '자산 수정')} ${hostname}`;
      const impEl = document.getElementById('owner_modal_importance');
      const seq = ++_ownerSeq;
      _ownerOrigImportance = null;                           // 처음 보인 값 — 저장 때 이 값과 같으면 importance 키를 뺀다(null = 아직 모름)
      if (impEl) {
        impEl.value = '';
        if (isServer) {
          impEl.disabled = true;
          fetch('/assets/owners').then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then((d) => {
            if (seq !== _ownerSeq) return;
            const ent = ((d && d.owners) || []).find((o) => o.hostname === hostname);
            _ownerOrigImportance = ent ? String(ent.importance || '') : '';   // 대장에 없으면 '' = 자동
            impEl.value = _ownerOrigImportance;
          }).catch(() => {                                   // 대장을 못 받으면 예전처럼 보이되, 바꾸지 않으면 키를 뺀다
            if (seq !== _ownerSeq) return;
            impEl.value = importance || '';
            _ownerOrigImportance = impEl.value;
          }).finally(() => { if (seq === _ownerSeq) impEl.disabled = false; });
        }
      }
      _dlgOpen('owner_modal');
    }
    function closeOwnerModal() { _dlgClose('owner_modal'); }

    // 해시 딥링크(/ui#compliance 등) — 콘솔 온보딩 등 외부 화면에서 특정 탭으로 바로 이동.
    document.addEventListener('DOMContentLoaded', () => {
      const VALID = ['dashboard', 'triage', 'incidents', 'assets', 'compliance', 'accounts', 'guides'];
      const goHash = () => {
        const h = (location.hash || '').replace('#', '').trim();
        if (!VALID.includes(h) || typeof switchTab !== 'function') return;
        // 역할로 숨긴 탭(예: 계정 — 열람 역할만)은 주소로도 열지 않는다
        const btn = document.querySelector(`#main_tabs_nav [data-tab="${h}"]`);
        if (btn && btn.style.display === 'none') return;
        // 계정 탭은 역할을 안 뒤에 연다(_applyAccountGating) — 열람 역할이 아닌데 /accounts/* 를 부르지 않게
        if (h === 'accounts' && !(_canViewAccounts())) return;
        switchTab(h);
      };
      try { goHash(); window.addEventListener('hashchange', goHash); } catch (e) {}
    });

    // 담당자 저장 — 보이는 줄의 필드만 보낸다. 성공 → 닫기 → 자산 다시 받기 → 호스트 상세가 열려 있으면 본문 다시 그림
    async function _saveOwnerModal() {
      const btn = document.getElementById('owner_modal_save');
      if (_ownerBusy) return;
      const val = (id) => ((document.getElementById(id) || {}).value || '').trim();
      const hostname = (document.getElementById('owner_modal_hostname') || {}).value || '';
      const body = { hostname, owner: val('owner_modal_owner'), team: val('owner_modal_team') };
      if (!_amHidden(document.getElementById('owner_modal_category_row'))) body.category = val('owner_modal_category');
      const impEl = document.getElementById('owner_modal_importance');
      // 중요도: 줄이 보이고, 처음 보인 값에서 바뀌었을 때만 (자동 분류 값이 "담당자 지정"으로 굳지 않게 — B18)
      if (impEl && !_amHidden(document.getElementById('owner_modal_importance_row')) && _ownerOrigImportance !== null && impEl.value !== _ownerOrigImportance) body.importance = impEl.value;
      if (!_amHidden(document.getElementById('owner_modal_exception_row'))) {
        body.exception_until = val('owner_modal_exception_until');
        body.exception_reason = val('owner_modal_exception_reason');
      }
      _ownerBusy = true;
      if (btn) { btn.disabled = true; btn.setAttribute('aria-busy', 'true'); }
      _ownerStatus('', tt('dash.dyn.saving', '저장 중...'));
      try {
        const res = await fetch('/assets/owners', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _dlgClose('owner_modal');
        try { await loadAssets(); } catch (_) { /* 상태 줄이 실패를 보인다 */ }
        if (_dlgIsOpen('host_detail_modal')) openHostDetail(hostname);   // 옛 담당자가 그대로 보이지 않게
      } catch (e) {
        _ownerStatus('danger', `${tt('dash.dyn.error_prefix', '오류: ')}${String(e.message || e)}`);
      } finally {
        _ownerBusy = false;
        if (btn) { btn.disabled = false; btn.removeAttribute('aria-busy'); }
      }
    }
    document.getElementById('owner_modal_save')?.addEventListener('click', _saveOwnerModal);

    // ── Asset data cache for search/filter ──
    let _assetCache = { fleet: [], zabbix: [], trivy: [] };
    let _trivyFiltered = [];
    let _assetTotals = { fleet: {}, zabbix: {}, trivy: {} };   // KPI 는 서버 합계 그대로 (새 숫자를 만들지 않는다 — §0-6)
    let _assetsLoadedOnce = false, _assetSeq = 0;

    // 자산 탭 알림 칸 (#assets_notice) — 불러오기 실패 · 수집 결과 · "내보낼 데이터 없음". kind 로 무엇이 띄웠는지 기억한다
    function _assetNotice(tone, text, kind) {
      const el = document.getElementById('assets_notice');
      if (!el) return;
      el.dataset.kind = kind || '';
      _note(el, tone, text);
    }

    async function loadAssets() {
      // (홈 미니 카드 숫자는 loadFleetStatus 가 그린다 — 예전 fleet_total 등 10개 id 는 6단계에서 사라져 여기서 쓰면 멈췄다. 8단계 B1)
      const U = MoriUI;
      const statusEl = document.getElementById('assets_status');
      const noticeEl = document.getElementById('assets_notice');
      const seq = ++_assetSeq;
      _assetInitChrome();
      if (statusEl) statusEl.textContent = tt('dash.dyn.assets_loading', '자산 데이터 로딩 중...');
      if (!_assetsLoadedOnce) ['fleet_table', 'zabbix_table', 'trivy_table'].forEach((id) => { const el = document.getElementById(id); if (el) el.innerHTML = U.loading(4); });
      try {
        const res = await fetch('/assets');
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        if (seq !== _assetSeq) return;                              // 늦게 온 옛 응답은 버린다 (언어 전환 연타)
        _setHostCache(data);
        _assetCache.trivy = data.trivy?.rows || [];
        _assetTotals = { fleet: data.fleet || {}, zabbix: data.zabbix || {}, trivy: data.trivy || {} };
        if (noticeEl && noticeEl.dataset.kind === 'load') _assetNotice('', '', '');
        _populateZabbixCategories(_assetCache.zabbix);
        _populateTeams('zabbix_search_team', _assetCache.zabbix);
        _populateTeams('fleet_search_team', _assetCache.fleet);
        // 걸러내기 값을 지키며 그린다 (예전엔 새로 받으면 걸러내기가 풀린 표가 나오고 입력 칸 값만 남았다)
        ['fleet', 'zabbix', 'trivy'].forEach((k) => filterAssetTable(k));
        _renderAssetKpis();
        _renderAssetCounts();
        if (_canAssessRisk()) loadRiskDoa();                        // B10 — DoA 는 매트릭스 카드를 보는 역할만
        // B2: 취약점 표의 위험점수는 서버 값(risk-summary) — 오면 표를 한 번 더 그린다
        Promise.resolve(loadRiskMatrix()).then(() => { if (seq === _assetSeq) filterAssetTable('trivy'); }).catch(() => { /* 매트릭스 칸이 실패를 보인다 */ });
        if (currentAssetTab === 'mine') renderMyServers();
        else { _assetMineCount = (data.mine || {}).assets || 0; _renderAssetCounts(); }   // 서버 값(J-19)
        _assetsLoadedOnce = true;
        _assetGeneratedAt = data.generated_at;
        if (statusEl) statusEl.textContent = `${tt('dash.dyn.assets_updated','자산 현황 업데이트: ')}${formatTime(data.generated_at)}`;
      } catch (err) {
        if (seq !== _assetSeq) return;
        if (statusEl) statusEl.textContent = `${tt('dash.dyn.assets_load_fail', '자산 데이터 로드 실패')}: ${err.message}`;
        if (noticeEl) { noticeEl.dataset.kind = 'load'; U.errorInto(noticeEl, err.message, () => loadAssets()); }
        // 앞서 그린 표는 지우지 않는다(옛 값 + 실패 띠). 한 번도 못 그렸으면 스켈레톤을 치운다
        if (!_assetsLoadedOnce) ['fleet_table', 'zabbix_table', 'trivy_table'].forEach((id) => { const el = document.getElementById(id); if (el) el.innerHTML = ''; });
      }
    }

    // 언어 전환 — 받아 둔 자산 · 위험 요약 · DoA 로 다시 그리기만 (요청 없음). 한 번도 못 받았으면 받는다
    let _assetGeneratedAt = null;
    function _assetLangChange() {
      if (!_assetsLoadedOnce) { loadAssets(); return; }
      _populateZabbixCategories(_assetCache.zabbix);
      _populateTeams('zabbix_search_team', _assetCache.zabbix);
      _populateTeams('fleet_search_team', _assetCache.fleet);
      ['fleet', 'zabbix', 'trivy'].forEach((k) => filterAssetTable(k));
      _renderAssetKpis();
      _renderAssetCounts();
      if (_canAssessRisk()) _renderDoaCtl();
      const box = document.getElementById('risk_matrix_box');
      if (box && box.firstElementChild && !box.querySelector('.ui-alert.t-danger')) renderRiskMatrix(_riskSummary);   // 실패 띠는 그대로 ([다시 시도])
      if (currentAssetTab === 'mine') renderMyServers();
      const statusEl = document.getElementById('assets_status');
      if (statusEl) statusEl.textContent = `${tt('dash.dyn.assets_updated','자산 현황 업데이트: ')}${formatTime(_assetGeneratedAt)}`;
    }

    // 검색 칸 아이콘 (한 번)
    function _assetInitChrome() {
      const U = MoriUI;
      ['fleet', 'zabbix', 'trivy'].forEach((k) => { const el = document.getElementById(k + '_search_icon'); if (el && !el.innerHTML) el.innerHTML = U.icon('action_search'); });
    }

    // ── KPI — 서버 합계만 (§2-3). PC · 서버는 상태 거르기 단추(D7), 취약점은 치명 · 높음이 심각도 거르기 ──
    // 선택 상자와 KPI 는 같은 값 하나를 본다(두 군데 상태를 두지 않는다). 톤은 0 보다 클 때만 — 홈 미니 카드(loadFleetStatus)와 같은 키 · 같은 톤
    function _renderAssetKpis() {
      const U = MoriUI;
      const a = document.activeElement;
      const fk = a && a.closest && a.closest('[data-asset-filter]') ? `${a.getAttribute('data-asset-kind')}:${a.getAttribute('data-asset-filter')}` : null;
      const num = (v) => (v == null ? '–' : v);
      const attrs = (kind, v, cur) => `data-asset-kind="${kind}" data-asset-filter="${v}" aria-pressed="${cur === v ? 'true' : 'false'}"`;
      ['fleet', 'zabbix'].forEach((k) => {
        const box = document.getElementById(k + '_kpis');
        if (!box) return;
        const x = _assetTotals[k] || {};
        const cur = document.getElementById(k + '_search_status')?.value || '';
        box.innerHTML = [
          k === 'fleet'
            ? U.kpi({ label: tt('dash.assets.fleet_total', '전체 PC'), value: num(x.total), icon: 'infra_desktop', attrs: attrs(k, '', cur) })
            : U.kpi({ label: tt('dash.assets.zabbix_total', '전체 서버'), value: num(x.total), icon: 'infra_server', attrs: attrs(k, '', cur) }),
          U.kpi({ label: tt('dash.assets.online', '온라인'), value: num(x.online), icon: 'status_success', attrs: attrs(k, 'online', cur) }),
          U.kpi({ label: tt('dash.assets.offline', '오프라인'), value: num(x.offline), tone: x.offline > 0 ? 'danger' : '', icon: 'status_error', attrs: attrs(k, 'offline', cur) }),
        ].join('');
      });
      const tb = document.getElementById('trivy_kpis');
      if (tb) {
        const t = _assetTotals.trivy || {};
        const cur = document.getElementById('trivy_search_severity')?.value || '';
        tb.innerHTML = [
          U.kpi({ label: tt('dash.assets.trivy_affected', '영향받는 호스트'), value: num(t.affected_hosts), icon: 'infra_server' }),
          U.kpi({ label: tt('dash.assets.trivy_total', 'Trivy 취약점'), value: num(t.total_vulns), icon: 'nav_list', title: _metricTip('vulns_open_trivy') }),
          U.kpi({ label: U.statusLabel('severity', 'CRITICAL'), value: num(t.critical), tone: t.critical > 0 ? 'critical' : '', icon: 'status_error', attrs: attrs('trivy', 'critical', cur), title: _metricTip('vulns_open_trivy') }),
          U.kpi({ label: U.statusLabel('severity', 'HIGH'), value: num(t.high), tone: t.high > 0 ? 'danger' : '', icon: 'status_warning', attrs: attrs('trivy', 'high', cur) }),
        ].join('');
      }
      if (fk) { const [k, v] = fk.split(':'); document.querySelector(`#tab_assets [data-asset-kind="${k}"][data-asset-filter="${v}"]`)?.focus(); }
    }
    // KPI 를 누르면 그 값으로 선택 상자를 맞추고 거른다. 같은 것을 다시 누르면 해제 (5단계 계정 KPI 와 같다)
    function _assetKpiFilter(kind, value) {
      const sel = document.getElementById(kind === 'trivy' ? 'trivy_search_severity' : `${kind}_search_status`);
      if (!sel) return;
      sel.value = (sel.value === value && value !== '') ? '' : value;
      filterAssetTable(kind, true);
    }
    // Zabbix 가 적은 "언제부터 불가 · 왜" → "12일째 (2026-12-07부터) · 오류 문구". 며칠째 죽은 에이전트와 방금 끊긴 것을 가린다.
    function _unavailableText(h) {
      const parts = [];
      const since = h.unavailable_since ? new Date(h.unavailable_since) : null;
      if (since && !isNaN(since)) {
        const days = Math.max(0, Math.floor((Date.now() - since.getTime()) / 86400000));
        parts.push(MoriUI.t('dash.host.unavailable_for', '{n}일째 ({d}부터)', { n: days, d: MoriUI.fmtTime(h.unavailable_since).slice(0, 10) }));
      }
      if (h.unavailable_error) parts.push(h.unavailable_error);
      return parts.join(' · ');
    }
    // 하위 탭 꼬리표 — 숫자만 (0 · 모름은 빈 글자 → .cnt:empty 로 숨김)
    function _renderAssetCounts() {
      const put = (k, v) => { const el = document.getElementById('asset_cnt_' + k); if (el) el.textContent = v > 0 ? String(v) : ''; };
      put('fleet', Number(_assetTotals.fleet?.total) || 0);
      put('zabbix', Number(_assetTotals.zabbix?.total) || 0);
      // Trivy 꼬리표 = 열린 취약점 수(탭 안의 "Trivy 취약점" 카드와 같은 수). 예전엔 영향받는 호스트 수라, 다른 탭의
      // 꼬리표(자산 수)와 같은 뜻으로 읽혀 "취약점 2건"처럼 보였다(QA 2026-12-19). 호스트 수는 툴팁에.
      put('trivy', Number(_assetTotals.trivy?.total_vulns) || 0);
      const tv = document.getElementById('asset_cnt_trivy');
      if (tv) tv.title = MoriUI.t('dash.assets.trivy_cnt_tip', '열린 취약점 {v}건 · 영향받는 호스트 {h}대',
        { v: Number(_assetTotals.trivy?.total_vulns) || 0, h: Number(_assetTotals.trivy?.affected_hosts) || 0 });
      put('mine', _assetMineCount);
    }

    function _populateZabbixCategories(hosts) {
      const sel = document.getElementById('zabbix_search_category');
      if (!sel) return;
      const cur = sel.value;
      const cats = [...new Set(hosts.map(h => h.category).filter(Boolean))].sort();
      // keep first option (전체 분류), remove the rest
      while (sel.options.length > 1) sel.remove(1);
      cats.forEach(c => { const o = document.createElement('option'); o.value = c; o.textContent = c; sel.appendChild(o); });
      if (cur && cats.includes(cur)) sel.value = cur;
    }
    /* 팀 드롭다운 채우기 (Fleet/Zabbix 공통) 자산의 team 값에서 유니크 추출 */
    function _populateTeams(selId, hosts) {
      const sel = document.getElementById(selId);
      if (!sel) return;
      const cur = sel.value;
      const teams = [...new Set(hosts.map(h => (h.team || '').trim()).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'ko'));
      while (sel.options.length > 1) sel.remove(1);
      teams.forEach(t => { const o = document.createElement('option'); o.value = t; o.textContent = t; sel.appendChild(o); });
      if (cur && teams.includes(cur)) sel.value = cur;
    }

    function _updateSearchCount(tab, shown, total) {
      const el = document.getElementById(`${tab}_search_count`);
      if (el) el.textContent = shown === total ? tt('dash.dyn.count_total', '총 {total}건', { total: total }) : tt('dash.dyn.count_partial', '{shown} / {total}건', { shown: shown, total: total });
    }

    /* 프로필 담당 서버(assigned_servers) 또는 담당자(이름) 일치 = 내 자산 */
    function _isMyAsset(h) { return h.is_mine === true; }   // 판정은 서버(metrics.is_my_asset) — /assets 행의 is_mine
    window._isMyAsset = _isMyAsset;
    // 걸러내기 식은 그대로(§2-4). userChange = 사용자가 조건을 바꿈 → 표를 1쪽으로, KPI 눌림 상태를 맞춘다
    function filterAssetTable(tab, userChange) {
      const hostnameVal = (document.getElementById(`${tab}_search_hostname`)?.value || '').trim().toLowerCase();
      if (userChange) _assetPageReset[tab] = true;
      try {
        if (tab === 'fleet' || tab === 'zabbix') {
          const statusVal = document.getElementById(`${tab}_search_status`)?.value || '';
          const teamVal = document.getElementById(`${tab}_search_team`)?.value || '';
          const mineOnly = document.getElementById(`${tab}_search_mine`)?.checked;
          const catVal = tab === 'zabbix' ? (document.getElementById('zabbix_search_category')?.value || '') : '';
          const filtered = _assetCache[tab].filter(h => {
            if (hostnameVal && !String(h.hostname || '').toLowerCase().includes(hostnameVal)) return false;
            if (statusVal && h.status !== statusVal) return false;
            if (teamVal && (h.team || '') !== teamVal) return false;
            if (catVal && h.category !== catVal) return false;
            if (mineOnly && !_isMyAsset(h)) return false;
            return true;
          });
          renderAssetTable(tab, filtered, document.getElementById(`${tab}_table`));
          _updateSearchCount(tab, filtered.length, _assetCache[tab].length);
        } else if (tab === 'trivy') {
          const sevVal = document.getElementById('trivy_search_severity')?.value || '';
          const dateFrom = document.getElementById('trivy_search_date_from')?.value || '';
          const dateTo = document.getElementById('trivy_search_date_to')?.value || '';
          const filtered = _assetCache.trivy.filter(r => {
            if (hostnameVal && !String(r.hostname || '').toLowerCase().includes(hostnameVal)) return false;
            if (sevVal === 'critical' && !(r.critical > 0)) return false;
            if (sevVal === 'high' && !(r.high > 0)) return false;
            if (sevVal === 'medium' && !(r.medium > 0)) return false;
            if (dateFrom || dateTo) {
              const det = r.latest_detected_at ? MoriUI.fmtTime(r.latest_detected_at).slice(0, 10) : '';   // 현지 날짜(B11)
              if (!det) return false;
              if (dateFrom && det < dateFrom) return false;
              if (dateTo && det > dateTo) return false;
            }
            return true;
          });
          _trivyFiltered = filtered;
          renderTrivyTable(filtered, document.getElementById('trivy_table'));
          _updateSearchCount('trivy', filtered.length, _assetCache.trivy.length);
        }
      } finally {
        delete _assetPageReset[tab];
      }
      if (userChange) _renderAssetKpis();
    }

    // CSV 칸 escape 는 _csvCell (CSV 가져오기 블록 — 서버 csv_export._defuse 와 같은 규칙, B12)
    function downloadAssetsCSV(source) {
      if (source === 'trivy') {
        // 클라이언트에서 필터된 데이터 기반 CSV 생성 (걸러낸 것이 있으면 그것, 없으면 전체 — 0건으로 걸렀으면 전체. 규칙 그대로)
        const rows = _trivyFiltered.length ? _trivyFiltered : _assetCache.trivy;
        if (!rows.length) { _assetNotice('info', tt('dash.dyn.no_export_data','내보낼 데이터가 없습니다.'), 'export'); return; }
        const header = [tt('dash.dyn.lbl.host','호스트'),'host_id',tt('dash.dyn.lbl.owner','담당자'),'Critical','High','Medium','Low',tt('dash.dyn.lbl.total','합계'),tt('dash.dyn.lbl.latest_cve','최근CVE'),tt('dash.dyn.lbl.detected_date','탐지일'),tt('dash.dyn.lbl.action_plan','조치계획'),tt('dash.dyn.csv.target_date','목표완료일'),tt('dash.dyn.author_label','작성자'),tt('dash.dyn.csv.exception_until','조치예외기한'),tt('dash.dyn.csv.exception_owner','예외담당자')];
        const csvRows = [header.map(_csvCell).join(',')];
        rows.forEach(r => {
          const owner = _ownerForHost(r.hostname);
          const ownerData = _getOwnerData(r.hostname);
          csvRows.push([r.hostname, r.host_id, owner, r.critical, r.high, r.medium, r.low, r.total,
            r.latest_cve || '', r.latest_detected_at || '', r.action_plan || '',
            r.action_target_date || '', r.action_updated_by || '', r.exception_until || ownerData.exception_until || '', ownerData.owner || ''].map(_csvCell).join(','));
        });
        openCsvPreview({
          title: tt('dash.modal.assets_csv_preview_title','자산 CSV 미리보기'),
          filename: `mori-trivy-filtered-${MoriUI.today()}.csv`,   // 현지 날짜 — toISOString 은 UTC 라 한국 새벽에 전날로 찍혔다
          text: csvRows.join('\n'),
        });
      } else {
        openCsvPreview({
          title: tt('dash.modal.assets_csv_preview_title','자산 CSV 미리보기'),
          filename: `mori-${source}-${MoriUI.today()}.csv`,
          url: `/assets?format=csv&source=${encodeURIComponent(source)}`,
        });
      }
    }

    /* ── On-demand 수집 (새로고침 버튼) — 결과는 #assets_notice 띠 (B8: 서버 status 를 보고, 실패면 서버 detail) ── */
    async function onDemandRefresh(source) {
      const statusEl = document.getElementById('assets_status');
      const btns = [...document.querySelectorAll(`#tab_assets [data-asset-act="refresh"][data-source="${source}"]`)];
      const busy = (on) => btns.forEach((b) => { b.disabled = on; if (on) b.setAttribute('aria-busy', 'true'); else b.removeAttribute('aria-busy'); });
      const fill = (key, ko, extra) => tt(key, ko, Object.assign({ source }, extra || {}));
      busy(true);
      if (statusEl) statusEl.textContent = fill('dash.assets.refresh_busy', '{source} 수집 중…');
      try {
        const res = await fetch('/assets/refresh', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({source}),
        });
        if (res.status === 429) {   // 같은 소스는 30초에 한 번 — 서버 detail 은 한국어라 화면 문구는 i18n 으로
          _assetNotice('warning', fill('dash.assets.refresh_cooldown', '{source} 수집은 30초에 한 번만 요청할 수 있습니다.'), 'refresh');
          if (statusEl) statusEl.textContent = '';
          return;
        }
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json().catch(() => ({}));
        if (data.status === 'success') _assetNotice('success', fill('dash.assets.refresh_done', '{source} 수집을 마쳤습니다.'), 'refresh');
        else if (data.status === 'skipped') _assetNotice('warning', String(data.message || ''), 'refresh');   // U.alert 가 escape 한다
        else _assetNotice('danger', fill('dash.assets.refresh_err', '{source} 수집 오류: {msg}', { msg: String(data.message || data.status || '') }), 'refresh');
        if (statusEl) statusEl.textContent = '';
        // 수집 후 자산 목록 새로고침
        await loadAssets();
      } catch(e) {
        _assetNotice('danger', fill('dash.assets.refresh_err', '{source} 수집 오류: {msg}', { msg: String(e.message || e) }), 'refresh');
        if (statusEl) statusEl.textContent = '';
      } finally {
        busy(false);
      }
    }

    // #redesign-georu 8단계 — 자산 현황: 템플릿 인라인 처리기 없음. 탭 안의 클릭 · 입력은 여기 하나로 받는다 (§1-4).
    // (위험 매트릭스 칸 · 등급 칩 · DoA 저장은 #risk_matrix_box · #risk_doa_ctl 의 위임이 받는다 — 겹쳐 붙이지 않는다)
    (function _assetBind() {
      const root = document.getElementById('tab_assets');
      if (!root) return;
      root.addEventListener('click', (e) => {
        const t = e.target;
        if (t.closest('[data-asset-tab]')) return;            // 하위 탭은 MoriUI.tabs 가 받는다
        const act = t.closest('[data-asset-act]');
        if (act) {
          const s = act.getAttribute('data-source'), a = act.getAttribute('data-asset-act');
          if (a === 'refresh') onDemandRefresh(s); else if (a === 'export') downloadAssetsCSV(s); else if (a === 'import') importAssetOwnersCsv();
          return;
        }
        const f = t.closest('[data-asset-filter]');
        if (f) { _assetKpiFilter(f.getAttribute('data-asset-kind'), f.getAttribute('data-asset-filter')); return; }   // D7
        if (t.closest('[data-open-profile]')) { e.preventDefault(); openProfileModal(); }
      });
      const kindOf = (el) => ((el && el.id) || '').match(/^(fleet|zabbix|trivy)_search_/)?.[1];
      const filterLater = {};                                  // 구역마다 따로 미룬다
      root.addEventListener('input', (e) => { const k = kindOf(e.target); if (k && (e.target.type === 'search' || e.target.type === 'text')) (filterLater[k] ||= _debounce(() => filterAssetTable(k, true)))(); });
      root.addEventListener('change', (e) => {
        if (e.target.id === 'mine_group_by') { renderMyServers(); return; }
        const k = kindOf(e.target);
        if (k && e.target.type !== 'search' && e.target.type !== 'text') filterAssetTable(k, true);
      });
    })();

    // #redesign-georu 9단계 — 심사 준비(tab_compliance). 계산식 · 요청 본문 · 권한 판정은 그대로, 그리기만 공용 부품(MoriUI).
    //   클릭 · 변경은 [data-cmp] 위임 리스너 하나로 받는다(인라인 처리기 없음 — 값은 dataset 에서, B10).
    // ── 블록 공용 헬퍼 (§1-5) ──
    const _cmpEl = (id) => document.getElementById(id);
    const _cmpDate = (v) => (v ? new Date(v).toLocaleDateString(window.lang === 'en' ? 'en-CA' : 'ko-KR') : '–');
    const _ctlKey = (id) => encodeURIComponent(id);            // DOM id 접미사(cst_status_<enc> 등) — 예전과 같은 모양
    // 불러오기 → 그리기. 403 이면 권한 띠, 그 밖의 실패는 [다시 시도] 가 붙은 실패 띠(B13)
    async function _cmpLoadInto(el, url, render, retry) {
      if (!el) return;
      const U = MoriUI;
      el.innerHTML = U.loading(3);
      try {
        const res = await fetch(url);
        if (!res.ok) throw await MoriUI.httpError(res);
        render(await res.json());
      } catch (e) {
        if (e && e.status === 403) el.innerHTML = U.alert('warning', tt('dash.cmp.denied', '이 내용은 admin · security 만 볼 수 있어요.'));
        else U.errorInto(el, String((e && e.message) || e), retry || (() => _cmpLoadInto(el, url, render, retry)));
      }
    }
    // 결과 한 줄 — msg.style.color 대신 톤 클래스(.ui-msg.t-success|danger)
    function _cmpMsg(el, tone, text) {
      if (!el) return;
      el.className = 'ui-msg' + (tone ? ' t-' + tone : '');
      el.textContent = text == null ? '' : String(text);
    }
    // 바깥 주소는 http(s) 만 링크로 (javascript: 등 차단 — B10). 없으면 ''
    function _safeHref(u) { return MoriUI.safeHref(u, { relative: false }) || ''; }
    // 프레임워크 이름 — 히어로 카테고리 표 · 통제 트리 공용(두 벌이던 것을 하나로)
    function _cmpFwLabel(fw) {
      if (fw === 'isms-p') return 'ISMS-P';
      if (fw === 'iso27001') return 'ISO 27001:2022';
      if (fw === 'custom') return tt('dash.ctl.fw.custom', window.lang === 'en' ? 'Custom / Regulation' : 'Custom / 법령');
      return fw || '';
    }

    // ── 심사 준비 하위 탭 (§2-6 — WAI-ARIA tabs, 로빙 tabindex, 화살표 키) ──
    //   [키, 한국어, 증적 권한 필요]. 권한 없는 탭은 만들지 않는다 (판정은 _canViewEvidence 하나 — §9)
    const _CMP_TABS = [
      ['todo', '할 일', false], ['catalog', '통제 카탈로그', true], ['evidence', '증적 점검', true],
      ['privacy', '개인정보 흐름', true], ['scan', '코드 리뷰', true], ['reports', '리포트', false],
    ];
    let _cmpTab = null, _cmpTabsFor = null;
    const _cmpOpened = new Set();                              // 처음 열 때 한 번만 받는 탭
    const _cmpVisibleTabs = () => { const ev = _canViewEvidence(); return _CMP_TABS.filter((t) => !t[2] || ev).map((t) => t[0]); };
    function _cmpInitTabs(force) {
      const bar = _cmpEl('cmp_tabs');
      if (!bar) return;                                        // 옛 마크업(탭 없음) — 아무것도 하지 않는다
      const vis = _cmpVisibleTabs(), sig = vis.join(',');
      if (!force && _cmpTabsFor === sig && bar.children.length) return;   // 역할이 바뀌면(보이는 탭 목록이 다르면) 다시 만든다
      _cmpTabsFor = sig;
      bar.setAttribute('role', 'tablist');
      bar.innerHTML = _CMP_TABS.filter((t) => vis.includes(t[0])).map(([k, ko]) =>
        `<button type="button" role="tab" id="cmp_tab_${k}" aria-controls="cmp_p_${k}" data-cmp-tab="${k}" data-i18n="dash.cmp.tab.${k}">${escapeHtml(tt('dash.cmp.tab.' + k, ko))}</button>`).join('');
      _CMP_TABS.forEach(([k]) => {
        const p = _cmpEl('cmp_p_' + k);
        if (!p) return;
        p.setAttribute('role', 'tabpanel');
        p.setAttribute('aria-labelledby', 'cmp_tab_' + k);
        if (!vis.includes(k)) p.hidden = true;
      });
      let want = _cmpTab;
      if (!want) { try { want = sessionStorage.getItem('mori_cmp_tab'); } catch (e) { /* 저장소 없음 */ } }
      _cmpSwitch(vis.includes(want) ? want : 'todo', { noStore: true });
    }
    function _cmpSwitch(k, o) {
      o = o || {};
      const vis = _cmpVisibleTabs();
      if (!vis.includes(k)) k = 'todo';
      _cmpTab = k;
      vis.forEach((x) => {
        const b = _cmpEl('cmp_tab_' + x);
        if (b) { b.setAttribute('aria-selected', x === k ? 'true' : 'false'); b.tabIndex = x === k ? 0 : -1; }
      });
      _CMP_TABS.forEach(([x]) => { const p = _cmpEl('cmp_p_' + x); if (p) p.hidden = x !== k; });
      if (!o.noStore) { try { sessionStorage.setItem('mori_cmp_tab', k); } catch (e) { /* 저장소 없음 */ } }
      if (o.focus) _cmpEl('cmp_tab_' + k)?.focus();
      if (_cmpEl('cmp_tabs') && _cmpActive()) _cmpOnFirstOpen(k);   // 홈에 있는 동안(저장된 하위 탭 복원)은 받지 않는다 — 탭을 열 때 loadCompliance 가
    }
    const _cmpActive = () => !!document.getElementById('tab_compliance')?.classList.contains('active');
    // 탭을 처음 열 때만 받는다 — 세그먼트 전환 · 탭 오가기로 요청이 쌓이지 않게 (B15)
    function _cmpOnFirstOpen(k) {
      if (k === 'catalog') { _ensureControlTree(); return; }
      if (_cmpOpened.has(k)) return;
      if (k === 'evidence') { _cmpOpened.add(k); _cmpEvSeg(_cmpEvView); }
      else if (k === 'privacy') { _cmpOpened.add(k); openPrivacyFlow(); }
      else if (k === 'scan') { _cmpOpened.add(k); openCodeReviewScan(); }
    }

    // ── 증적 점검 세그먼트 (§3-4) — 상자 4개 중 하나만. 감사 표본은 [표본 뽑기] 를 눌러야 POST 가 나간다(C11 · S4) ──
    const _CMP_EV = {
      fresh: ['evidence_freshness_box', () => loadEvidenceFreshness()],
      sample: ['audit_sample_box', null],
      gap: ['gap_deadlines_box', () => loadGapDeadlines()],
      change: ['change_report_box', () => loadChangeReport()],
    };
    let _cmpEvView = 'fresh';
    function _cmpEvSeg(view) {
      if (!_CMP_EV[view]) view = 'fresh';
      _cmpEvView = view;
      document.querySelectorAll('#cmp_ev_seg [data-view]').forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute('data-view') === view)));
      Object.keys(_CMP_EV).forEach((k) => _amShow(_cmpEl(_CMP_EV[k][0]), k === view));
      const f = _CMP_EV[view][1];
      if (f) { f(); return; }
      const box = _cmpEl('audit_sample_box');                // 아직 뽑지 않았으면 단추만 (요청 없음)
      if (box && !box.children.length) {
        box.innerHTML = `<button type="button" class="ui-btn sm primary" data-cmp="sample-run">${escapeHtml(tt('dash.sample.run', '표본 뽑기'))}</button>`;
      }
    }

    // ── 위임 리스너 (§1-4) — 문서에 한 번만. #tab_compliance · #evidence_modal · #pdca_do_modal · #ctl_edit_modal ·
    //   MoriUI.modal 로 띄운 대화상자까지 같은 [data-cmp] 를 쓰므로 document 에서 받는다. 다시 그려도 리스너는 늘지 않는다(R7).
    const _CMP_PF = {                                          // 개인정보 흐름 단추 → 함수 (함수 본체는 개인정보 블록)
      seed: () => seedPrivacyFlow(), tasks: () => loadProcessingTasks(), ext: () => loadExternalRecipients(),
      policy: () => loadPolicyCompare(), pkg: () => loadIsms3xPackage(), promote: () => promotePrivacyFlow(),
      criteria: () => togglePiiCriteria(), reload: () => loadPrivacyFlow(), reset: () => resetPrivacyFlow(),
      'policy-save': () => savePolicyCompare(), 'criteria-save': () => savePiiCriteria(), 'opts-save': () => saveFlowOpts(),
      csv: () => openCsvPreview({ title: tt('dash.pf.title', '개인정보 처리흐름도 (ISMS-P 3.x)'), filename: 'mori-personal-data-flow.csv', url: '/privacy/data-flow.csv' }),
      'tasks-csv': () => openCsvPreview({ title: tt('dash.pf.tasks', '처리업무 그룹'), filename: 'mori-personal-data-processing-tasks.csv', url: '/privacy/processing-tasks.csv' }),
      'ext-csv': () => openCsvPreview({ title: tt('dash.pf.ext', '외부 수신자 구분'), filename: 'mori-personal-data-external-recipients.csv', url: '/privacy/external-recipients.csv' }),
    };
    function _cmpAct(el) {
      const act = el.getAttribute('data-cmp'), ds = el.dataset;
      const ctl = ds.ctl != null ? ds.ctl : '';
      switch (act) {
        case 'pending-csv': openCsvPreview({ title: tt('dash.pdca.pending_csv_preview_title', 'PDCA 미조치 CSV 미리보기'), filename: 'mori-pdca-pending.csv', url: '/compliance/pdca/pending.csv' }); return true;
        case 'pdca-do': openPdcaDoModal(); return true;
        case 'goto-catalog': openControlCatalog(); return true;
        case 'goto-tab': if (ds.tab && _canOpenTab(ds.tab)) switchTab(ds.tab); return true;
        case 'ctl-toggle': toggleControlDetail(ctl, el.closest('.cmp-ctl')); return true;
        case 'ctl-reload': _ctlReload(); return true;
        case 'ctl-add': openControlEditor(); return true;
        case 'ctl-edit': openControlEditor(ctl); return true;
        case 'ctl-del': deleteControl(ctl); return true;
        case 'ctl-edit-save': saveControlEdit(); return true;
        case 'ctl-nlp': openNlpImport(); return true;
        case 'ctl-key': openClaudeKey(); return true;
        case 'ctl-key-save': saveClaudeKey(false); return true;
        case 'ctl-key-clear': saveClaudeKey(true); return true;
        case 'ctl-save': saveControlStatus(ctl); return true;
        case 'ev-open': openEvidenceModal(ctl); return true;
        case 'ev-add': addEvidenceRecord(ctl); return true;
        case 'ev-auto': autoEvidence(ctl); return true;
        case 'ev-del': deleteEvidenceRecord(ctl, ds.ev || ''); return true;
        case 'ev-appr': transitionEvidence(ctl, ds.target || ''); return true;
        case 'snap-run': runBulkSnapshot(); return true;
        case 'ev-seg': _cmpEvSeg(ds.view); return true;
        case 'sample-run': loadAuditSample(); return true;
        case 'sample-zip': downloadAuditSampleZip(); return true;
        case 'scan-run': runCodeReviewScan(); return true;
        case 'scan-tpl': showCodeReviewTemplate(); return true;
        case 'scan-fs': showFullscanWorkflow(); return true;
        case 'scan-reload': loadRecentCodeReviewScans(); return true;
        case 'scan-backfill': backfillCodeReviewEvidence(); return true;
        case 'scan-del': deleteCodeReviewScan(ds.id || ''); return true;
        case 'scan-diff': showScanDiff(ds.repo || ''); return true;
        case 'scan-csv': _scanCsvPreview(ds.repo || '', ds.commit || ''); return true;
        case 'report-preview': openReportPreview(ds.id || '', _reportLabel(ds.id)); return true;
        case 'pf-review': reviewFlow(ds.id || '', ds.act || ''); return true;
        default:
          if (act && act.indexOf('pf-') === 0 && _CMP_PF[act.slice(3)]) { _CMP_PF[act.slice(3)](); return true; }
          return false;
      }
    }
    {                                                         // 심사 준비 위임 리스너 — 스크립트가 한 번 돌 때 한 번만 붙는다
      document.addEventListener('click', (e) => {
        const tab = e.target.closest && e.target.closest('#cmp_tabs [data-cmp-tab]');
        if (tab) { _cmpSwitch(tab.getAttribute('data-cmp-tab')); return; }
        const el = e.target.closest && e.target.closest('[data-cmp]');
        if (!el || /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) return;   // 입력칸은 change 에서
        if (_cmpAct(el) && el.tagName === 'A') e.preventDefault();
      });
      document.addEventListener('change', (e) => {
        const t = e.target;
        if (!t || !t.closest) return;
        if (t.id === 'snap_schedule' || t.id === 'snap_scope') { saveSnapshotConfig(); return; }
        if (t.id === 'chg_month') { loadChangeReport(t.value); return; }
        if (t.id === 'pf_diagram_view') { loadPrivacyFlow(); return; }
        const el = t.closest('[data-cmp]');
        if (!el || !/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) return;
        const act = el.getAttribute('data-cmp');
        if (act === 'pf-review') reviewFlow(el.dataset.id || '', '', el.value);   // 담당자 칸 — 바꾸면 바로 저장(지금과 같음)
        else if (act === 'chg-month') loadChangeReport(el.value);
      });
      // 탭 키보드 — 화살표 · Home · End (선택이 곧 이동)
      document.addEventListener('keydown', (e) => {
        const tab = e.target.closest && e.target.closest('#cmp_tabs [data-cmp-tab]');
        if (!tab) return;
        const vis = _cmpVisibleTabs(), i = vis.indexOf(tab.getAttribute('data-cmp-tab'));
        const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: vis.length - 1 }[e.key];
        if (next === undefined) return;
        e.preventDefault();
        _cmpSwitch(vis[(next + vis.length) % vis.length], { focus: true });
      });
    }

    // SoA 요약 (§2-5) — admin · security 만(B1: 다른 역할에게는 카드도 요청도 없음). 숫자는 서버 summary 그대로(C10)
    async function loadSoaSummary() {
      const card = _cmpEl('soa_card'), el = _cmpEl('soa_summary');
      if (!el) return;
      if (!_canViewEvidence()) { if (card) card.classList.add('hidden'); return; }
      if (card) card.classList.remove('hidden');
      const U = MoriUI;
      await _cmpLoadInto(el, '/compliance/soa', (d) => {
        const s = d.summary || {};
        // B8: '증적 소스 지정' 은 초안을 포함한 건수(카탈로그 기준 — 증적 기록 유무와 다르다) — 그중 검토 완료 수는 서버 값(J-14)
        const reviewed = Number(s.evidence_wired_reviewed) || 0;
        el.innerHTML = [
          { label: tt('dash.soa.total', '통제'), value: Number(s.total) || 0 },
          { label: tt('dash.soa.applicable', '적용'), value: Number(s.applicable) || 0 },
          { label: tt('dash.soa.excluded', '제외'), value: Number(s.excluded) || 0 },
          { label: tt('dash.soa.implemented', '이행'), value: Number(s.implemented) || 0 },
          { label: tt('dash.soa.not_assessed', '미평가'), value: Number(s.not_assessed) || 0, title: _metricTip('soa_not_assessed'),
            sub: U.t('dash.soa.planned_sub', '계획됨 {n}', { n: Number(s.planned) || 0 }) },
          { label: tt('dash.soa.evidence', '증적 소스 지정'), value: Number(s.evidence_wired) || 0, title: _metricTip('evidence_source_mapped'),
            sub: U.t('dash.soa.reviewed_sub', '그중 검토 완료 {r}', { r: reviewed }) },
          // 증적 기록은 이행 상태와 다른 축 — '소스 지정'(카탈로그)과 '기록 있음'(실제 증적)을 나눠 보인다
          { label: tt('dash.soa.recorded', '증적 기록 있음'), value: Number(s.evidence_recorded) || 0, title: _metricTip('soa_evidence_recorded'),
            sub: U.t('dash.soa.fresh_sub', '그중 최신 {n}', { n: Number(s.evidence_fresh) || 0 }) },
        ].map(U.kpi).join('');
      });
    }
    window.loadSoaSummary = loadSoaSummary;

    // ── 히어로 · KPI · 점검 표 (§2) — loadCompliance 는 받기 + 나눠 부르기만 ──
    let _cmpPdca = null, _cmpSeq = 0;
    const _cmpGrids = {};                                      // MoriUI.table 핸들 — 다시 그려도 쪽 · 정렬 유지
    async function loadCompliance() {
      const seq = ++_cmpSeq;
      _cmpInitTabs();                                          // 권한에 맞춰 탭을 만든다(한 번 — 역할이 바뀌면 다시)
      if (_cmpTab) _cmpOnFirstOpen(_cmpTab);                   // 지금 하위 탭의 첫 열기 (홈에 있는 동안 미뤄 둔 것)
      if (_canViewEvidence()) { loadSoaSummary(); _ensureControlTree(); }   // B1: monitor · auditor 는 /compliance/soa · 트리를 부르지 않는다
      loadReportCards();
      const U = MoriUI;
      const cards = _cmpEl('pdca_cards');
      if (!_cmpPdca && cards) cards.innerHTML = U.loading(2);
      try {
        const res = await fetch('/compliance/pdca');
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        if (seq !== _cmpSeq) return;                           // 늦게 끝난 옛 호출이 덮어쓰지 않게
        _cmpPdca = data;
        _renderCmpAll(data);
      } catch (e) {
        if (seq === _cmpSeq) _renderCmpError(e);               // B14: 옛 값을 남기지 않는다
      }
    }
    function _renderCmpAll(d) {
      _renderCmpHero(d); _renderCmpKpis(d); _renderCmpPending(d); _renderCmpStatus(d); _renderCmpCycle(d); _renderCmpCategories(d);
    }
    // 언어 전환 — 받은 값이 있으면 다시 그리기만(B15), 없으면 받는다
    function _cmpLangChange() {
      _cmpInitTabs(true);
      if (_cmpPdca) {
        _renderCmpAll(_cmpPdca);
        if (_canViewEvidence()) loadSoaSummary();
        loadReportCards();
      } else loadCompliance();
      if (_cmpOpened.has('scan')) openCodeReviewScan();        // 코드 리뷰 패널 글자 — 입력은 남긴 채 다시 그린다
    }
    // 도넛 — 공용 MoriUI.ring(포인트 색 하나, 인라인 style 없음). pct 가 null 이면 '–'
    function _cmpRing(pct, label) {
      const ring = _cmpEl('pdca_readiness_ring');
      if (!ring) return;
      ring.innerHTML = MoriUI.ring(pct, { id: 'pdca_readiness_pct', label, labelId: 'pdca_readiness_label' });
      ring.setAttribute('role', 'img');
      ring.setAttribute('aria-label', pct == null ? label : `${label} ${pct}%`);
    }
    function _renderCmpHero(d) {
      const U = MoriUI;
      const tc = d.total_checks || 0, sc = d.status_counts || {};
      const head = _cmpEl('pdca_hero_headline'), cnt = _cmpEl('pdca_hero_counts'), chk = _cmpEl('pdca_hero_checked');
      if (tc > 0) {
        const rp = d.readiness_pct;                             // 서버 값 — 홈 타일과 같은 필드
        _cmpRing(rp, tt('dash.pdca.ready_label', '준비됨'));
        if (head) head.textContent = U.t('dash.pdca.hero_headline', '점검 {t}건 중 통과 {p}건 · 준비율 {r}%', { t: tc, p: sc.pass || 0, r: rp });
        // D1: 서버 pass_rate(해당 없음 · 미점검 제외)를 이름 붙은 보조 숫자로 — 화면에서 다시 계산하지 않는다
        const na = sc.not_applicable || 0, nc = sc.not_checked || 0;
        if (chk) chk.textContent = (tc - nc - na > 0 && typeof d.pass_rate === 'number')
          ? U.t('dash.pdca.checked_rate', '점검한 항목만 보면 {r}% (해당 없음 {na} · 미점검 {nc} 제외)', { r: d.pass_rate.toFixed(1), na, nc }) : '';   // 서버가 소수 1자리로 준 값을 그대로 보인다(48.0)
        if (cnt) cnt.innerHTML = [                              // 통과를 초록으로 칠하지 않는다 — 경고 · 실패만 톤
          { label: U.statusLabel('check', 'pass'), value: sc.pass || 0, icon: 'action_check' },
          { label: U.statusLabel('check', 'warning'), value: sc.warning || 0, icon: 'status_warning', tone: sc.warning > 0 ? 'warning' : '' },
          { label: U.statusLabel('check', 'fail'), value: sc.fail || 0, icon: 'status_error', tone: sc.fail > 0 ? 'danger' : '' },
        ].map(U.kpi).join('');
      } else {
        // 데이터가 없으면 '–' + '데이터 없음' (0% 를 통과처럼 보이지 않게). 카탈로그로 가는 CTA 는 볼 수 있는 역할에게만
        _cmpRing(null, tt('dash.pdca.ready_empty', '데이터 없음'));
        // 점검 결과(통과/실패 판정)와 통제 증적은 다른 것 — 증적이 있으면 그 수를 같이 보인다(B18)
        const evc = Number(d.controls_with_evidence || 0);
        if (head) head.innerHTML = escapeHtml(evc > 0
          ? U.t('dash.pdca.hero_empty_with_ev', '통제 점검 결과(통과/실패 판정)가 아직 없어요. 증적 기록은 {n}개 통제에 있어요.', { n: evc })
          : tt('dash.pdca.hero_empty', '통제 점검 결과(통과/실패 판정)가 아직 없어요. 통제 상태를 채우면 준비율이 바로 나와요.'))
          + (_canViewEvidence() ? ` <button type="button" class="ui-link" data-cmp="goto-catalog">${escapeHtml(tt('dash.pdca.fill_cta', '통제 상태 채우기 →'))}</button>` : '');
        if (chk) chk.textContent = '';
        if (cnt) cnt.innerHTML = '';
      }
    }
    const _CMP_SRC_KO = { control_check: '통제 점검', trivy: 'Trivy 취약점', alert: '경보', code_review: '코드 리뷰' };
    const _cmpSrcLabel = (s) => tt('dash.cmp.src.' + s, _CMP_SRC_KO[s] || s);
    const _cmpPendSrcText = (ps) => MoriUI.t('dash.pdca.pending_srcs', '통제 {c} · Trivy {t} · 경보 {a} · 코드 리뷰 {r}',
      { c: ps.control_check || 0, t: ps.trivy || 0, a: ps.alert || 0, r: ps.code_review || 0 });   // B9: 출처 4종 모두
    function _renderCmpKpis(d) {
      const U = MoriUI, el = _cmpEl('pdca_cards');
      if (!el) return;
      const tc = d.total_checks || 0, sc = d.status_counts || {}, ps = d.pending_sources || {};
      const wr = d.weakness_pct ?? null;                       // 서버 값((실패 + 경고) ÷ 전체 점검) — 점검이 없으면 null
      const pend = d.pending_count || 0, over = d.overdue_count || 0;
      el.innerHTML = [
        { label: tt('dash.dyn.pdca.pending_total_card', '미조치 합계'), value: pend, tone: pend > 0 ? 'warning' : '', icon: 'data_checklist',
          sub: _cmpPendSrcText(ps), attrs: 'data-cmp="pdca-do"', title: _metricTip('pending_total') },
        { label: tt('dash.dyn.pdca.overdue_card', '기한초과'), value: over, tone: over > 0 ? 'danger' : '', icon: 'status_clock',
          sub: tt('dash.dyn.pdca.combined_sources', '통제+Trivy+Alert'), attrs: 'data-cmp="pdca-do"', title: _metricTip('gaps_overdue') },
        { label: tt('dash.pdca.weakness_rate', '취약률 (Fail/Weakness)'), value: wr == null ? '–' : wr, unit: wr == null ? '' : '%', icon: 'status_activity',
          tone: wr == null ? '' : (wr >= 30 ? 'danger' : 'warning'),               // 표시 규칙: 30% 이상이면 위험 색
          title: _metricTip('weakness_pct'),
          sub: tc > 0 ? U.t('dash.pdca.weak_sub', '실패 {f} · 경고 {w} / 점검 {t} (통과 {p})', { f: sc.fail || 0, w: sc.warning || 0, t: tc, p: sc.pass || 0 })
            : tt('dash.dyn.pdca.no_control_data', '통제 점검 데이터 없음') },
      ].map(U.kpi).join('');
    }
    // 미조치 표 열 — 심사 준비 표 · PDCA Do 모달 공용 (표 코드 두 벌을 하나로)
    const _pendCols = () => {
      const U = MoriUI;
      return [
        { key: 'source', label: tt('dash.dyn.pdca.source', '출처'), mobile: 'hide', render: (r) => U.chip(_cmpSrcLabel(r.source)) },
        { key: 'control_id', label: tt('dash.dyn.pdca.control_id', '통제 ID'), cls: 'mono nowrap', secondary: true },
        { key: 'target', label: tt('dash.dyn.pdca.target', '대상'), primary: true, value: (r) => r.entity_type + ':' + r.entity_id,
          render: (r) => `<span class="clip">${escapeHtml(r.entity_type)}:${escapeHtml(r.entity_id)}</span>` },
        { key: 'status', label: tt('dash.dyn.lbl.status', '상태'), action: true, render: (r) => U.statusBadge('check', r.status, { small: true }) },
        // 폴리시(패널 점검) — 패널 `todo` 폭에서 '보안\n팀' · '2026. 11.\n27.' 로 쪼개지던 칸: 담당자 · 기한은 nowrap, 기한 지남 배지는 아래 줄
        { key: 'owner', label: tt('dash.dyn.lbl.owner', '담당자'), cls: 'nowrap', render: (r) => escapeHtml(r.owner || '-') },
        { key: 'remediation_due_at', label: tt('dash.dyn.pdca.due', '조치 기한'), cls: 'nowrap',   // B4: 기한 지난 행에 '기한 지남' 배지
          render: (r) => escapeHtml(_cmpDate(r.remediation_due_at)) + (r.overdue ? '<span class="sub">' + U.statusBadge('remediation', 'overdue', { small: true }) + '</span>' : '') },
        { key: 'note', label: tt('dash.dyn.pdca.note', '비고'), sortable: false, mobile: 'hide', render: (r) => `<span class="clip wide">${escapeHtml(r.note || '')}</span>` },
      ];
    };
    function _renderCmpPending(d) {
      const U = MoriUI, ps = d.pending_sources || {};
      const srcEl = _cmpEl('pdca_pending_sources');
      if (srcEl) srcEl.innerHTML = ['control_check', 'trivy', 'alert', 'code_review'].map((k) => U.chip(ps[k] || 0, { label: _cmpSrcLabel(k) })).join('');
      const el = _cmpEl('pdca_pending_table');
      if (!el) return;
      const rows = d.pending_remediations || [];               // 정렬은 서버 순서 그대로(R13)
      const opts = { empty: tt('dash.dyn.pdca.no_pending', '미조치 항목이 없습니다. '), caption: tt('dash.pdca.pending_title', '미조치 / 기한 초과 항목') };
      const g = _cmpGrids.pending;
      if (g && g.el === el && el.querySelector('.ui-table')) {
        g.grid.setData(_pendCols(), rows, Object.assign({ keepPage: true }, opts));
        return;
      }
      _cmpGrids.pending = { el, grid: U.table(el, _pendCols(), Object.assign({ rows, pageSize: 10, mobile: 'cards' }, opts)) };
    }
    const _CMP_CHECKS = ['pass', 'fail', 'warning', 'not_applicable', 'not_checked'];
    function _renderCmpStatus(d) {
      const U = MoriUI, el = _cmpEl('pdca_status_chart');
      if (!el) return;
      const sc = d.status_counts || {}, sp = d.status_pct || {};       // 비율도 서버 값(소수 1자리)
      // 막대는 모두 포인트 색 — 상태는 배지가 말한다
      el.innerHTML = '<dl class="cmp-bars">' + _CMP_CHECKS.map((s) => {
        const cnt = sc[s] || 0, pct = Number(sp[s] || 0).toFixed(1);
        return `<dt>${U.statusBadge('check', s, { small: true })}</dt><dd>${U.progress(Number(pct), { label: U.statusLabel('check', s), small: true })}<span class="num">${cnt} (${pct}%)</span></dd>`;
      }).join('') + '</dl>';
    }
    function _renderCmpCycle(d) {
      const U = MoriUI, el = _cmpEl('pdca_cycle_chart');
      if (!el) return;
      const p = d.pdca || {};                                  // C6 서버 값 그대로 (do 는 통제 + Trivy + Alert + 코드 리뷰 — 출처를 sub 에 밝힌다)
      el.innerHTML = [
        ['plan', 'Plan', 'dash.dyn.pdca.plan_desc', '미점검 항목'], ['do', 'Do', 'dash.dyn.pdca.do_desc', '조치 필요'],
        ['check', 'Check', 'dash.dyn.pdca.check_desc', '점검 완료'], ['act', 'Act', 'dash.dyn.pdca.act_desc', '통과 (Pass)'],
      ].map(([k, label, key, ko]) => {
        const v = p[k] || 0, isDo = k === 'do' && v > 0;
        return U.kpi({ label, value: v, tone: isDo ? 'warning' : '', attrs: isDo ? 'data-cmp="pdca-do"' : '',
          sub: tt(key, ko) + (k === 'do' ? ' · ' + _cmpPendSrcText(d.pending_sources || {}) : '') });
      }).join('');
    }
    // ISMS-P 도메인/섹션 영어 표시(카탈로그는 한국어뿐) — ISO 는 이미 영어라 표에 없으면 원문
    const _CMP_DOMAIN_EN = {
      '1. 관리체계 수립 및 운영':'1. Management system establishment & operation',
      '2. 보호대책 요구사항':'2. Protection measure requirements',
      '3. 개인정보 처리단계별 요구사항':'3. Personal data processing-stage requirements',
      '1.1 관리체계 기반 마련':'1.1 Management system foundation',
      '1.2 위험 관리':'1.2 Risk management',
      '1.3 관리체계 운영':'1.3 Management system operation',
      '1.4 관리체계 점검 및 개선':'1.4 Management system review & improvement',
      '2.1 정책, 조직, 자산 관리':'2.1 Policy, organization & asset management',
      '2.2 인적 보안':'2.2 Human resource security',
      '2.3 외부자 보안':'2.3 Third-party security',
      '2.4 물리 보안':'2.4 Physical security',
      '2.5 인증 및 권한관리':'2.5 Authentication & authorization',
      '2.6 접근통제':'2.6 Access control',
      '2.7 암호화 적용':'2.7 Cryptography',
      '2.8 정보시스템 도입 및 개발 보안':'2.8 System acquisition & development security',
      '2.9 시스템 및 서비스 운영관리':'2.9 System & service operation',
      '2.10 시스템 및 서비스 보안관리':'2.10 System & service security',
      '2.11 사고 예방 및 대응':'2.11 Incident prevention & response',
      '2.12 재해복구':'2.12 Disaster recovery',
      '3.1 개인정보 수집 시 보호조치':'3.1 Protection at collection',
      '3.2 개인정보 보유 및 이용 시 보호조치':'3.2 Protection at retention & use',
      '3.3 개인정보 제공 시 보호조치':'3.3 Protection at provision',
      '3.4 개인정보 파기 시 보호조치':'3.4 Protection at destruction',
      '3.5 정보주체 권리보호':'3.5 Data subject rights',
    };
    // ISO 27001 도메인은 카탈로그가 영어뿐 — 한국어 화면에서는 '한국어 (영어)' 한 패턴으로 (보이는 글자만, 키 · 값은 그대로)
    const _CMP_DOMAIN_KO = { 'A.5 Organizational controls': 'A.5 조직적 통제 (Organizational)', 'A.6 People controls': 'A.6 인적 통제 (People)',
      'A.7 Physical controls': 'A.7 물리적 통제 (Physical)', 'A.8 Technological controls': 'A.8 기술적 통제 (Technological)' };
    const _cmpDomain = (v) => (window.lang === 'en' ? (_CMP_DOMAIN_EN[v] || v) : (_CMP_DOMAIN_KO[v] || v));
    function _renderCmpCategories(d) {
      const U = MoriUI, el = _cmpEl('pdca_category_table');
      if (!el) return;
      const cats = d.categories || [];
      const basis = _cmpEl('pdca_category_basis');
      if (!cats.length) {
        el.innerHTML = U.empty(tt('dash.dyn.pdca.no_check_data', '점검 데이터가 없습니다.'));
        if (basis) basis.textContent = '';
        return;
      }
      // D1(다): 분모를 밝힌다 — 통제 수 · 점검이 연결된 통제 수(화면 합, 표시만)
      if (basis) {
        const sumT = cats.reduce((s, c) => s + (c.total || 0), 0), sumN = cats.reduce((s, c) => s + ((c.total || 0) - (c.not_checked || 0)), 0);
        basis.textContent = U.t('dash.pdca.category_basis', '통제 {t}개 기준 — 점검이 연결된 통제 {n}개, 나머지는 미점검이에요.', { t: sumT, n: sumN });
      }
      // 서버가 이미 트리 순서(ISMS-P 먼저 · 섹션 번호 자연 정렬)로 준다 — 프레임워크 → 도메인 → 섹션. 도메인 합은 섹션을 더한 값(C7)
      const groups = [];
      cats.forEach((c) => {
        const fw = c.framework || '', dom = c.domain || c.category;
        let g = groups.length ? groups[groups.length - 1] : null;
        if (!g || g.fw !== fw || g.domain !== dom) {
          g = { fw, domain: dom, rows: [], agg: { pass: 0, fail: 0, warning: 0, not_applicable: 0, not_checked: 0, total: 0 } };
          groups.push(g);
        }
        g.rows.push(c);
        Object.keys(g.agg).forEach((k) => { g.agg[k] += c[k] || 0; });
      });
      const L = (s) => escapeHtml(U.statusLabel('check', s));
      const n = (v, strong) => { const x = Number(v) || 0; return strong && x > 0 ? `<b>${x}</b>` : String(x); };   // 색 대신 굵기 — 0 이 아닌 실패 · 경고만
      // '해당 없음' 열을 더한다 — 가로 합이 total 과 맞게(표시만, 계산 없음)
      const head = `<thead><tr><th scope="col">${escapeHtml(tt('dash.pdca.col.section', '섹션'))}</th><th scope="col" class="num">${L('pass')}</th><th scope="col" class="num">${L('fail')}</th>`
        + `<th scope="col" class="num">${L('warning')}</th><th scope="col" class="num">${escapeHtml(tt('dash.pdca.col.na', U.statusLabel('check', 'not_applicable')))}</th>`
        + `<th scope="col" class="num">${L('not_checked')}</th><th scope="col" class="num">${escapeHtml(tt('dash.dyn.lbl.total', '합계'))}</th></tr></thead>`;
      const table = (rows) => `<div class="ui-table-wrap"><table class="ui-table">${head}<tbody>${rows.map((c) => `<tr><td>${escapeHtml(_cmpDomain(c.category))}</td>`
        + `<td class="num">${n(c.pass)}</td><td class="num">${n(c.fail, true)}</td><td class="num">${n(c.warning, true)}</td><td class="num">${n(c.not_applicable)}</td>`
        + `<td class="num">${n(c.not_checked)}</td><td class="num">${n(c.total)}</td></tr>`).join('')}</tbody></table></div>`;
      const sum = (a) => `${L('pass')} ${n(a.pass)} · ${L('fail')} ${n(a.fail, true)} · ${L('warning')} ${n(a.warning, true)} · ${escapeHtml(tt('dash.dyn.lbl.total', '합계'))} ${n(a.total)}`;
      // 섹션이 하나뿐인 도메인(ISO 27001 A.5~A.8 등)은 도메인마다 한 행짜리 표를 되풀이하지 않고 프레임워크마다 표 하나로 모은다
      let lastFw = null, html = '', singles = [];
      const flush = () => { if (singles.length) { html += `<div class="cmp-dom">${table(singles)}</div>`; singles = []; } };
      groups.forEach((g) => {
        if (g.fw !== lastFw) { flush(); lastFw = g.fw; html += `<h3 class="cmp-fw">${escapeHtml(_cmpFwLabel(g.fw))}</h3>`; }
        const single = g.rows.length === 1 && g.rows[0].category === g.domain;   // 섹션이 하나뿐이면 접지 않는다(지금 규칙)
        if (single) { singles.push(g.rows[0]); return; }
        flush();
        html += `<details class="ui-fold cmp-dom"><summary>${escapeHtml(_cmpDomain(g.domain))} <span class="sub">${sum(g.agg)}</span></summary>${table(g.rows)}</details>`;
      });
      flush();
      el.innerHTML = html;
    }
    // B14: 실패하면 KPI 자리에 실패 띠 + [다시 시도], 링은 '–', 표 · 차트는 비운다 (옛 값이 남지 않게)
    function _renderCmpError(e) {
      const U = MoriUI;
      _cmpPdca = null;
      const msg = tt('dash.dyn.pdca.load_fail', 'Compliance 데이터를 불러올 수 없습니다.') + ' — ' + String((e && e.message) || e);
      _cmpRing(null, tt('dash.pdca.ready_empty', '데이터 없음'));
      ['pdca_hero_headline', 'pdca_hero_checked'].forEach((id) => { const x = _cmpEl(id); if (x) x.textContent = ''; });
      ['pdca_hero_counts', 'pdca_pending_sources', 'pdca_pending_table', 'pdca_status_chart', 'pdca_cycle_chart', 'pdca_category_table'].forEach((id) => { const x = _cmpEl(id); if (x) x.innerHTML = ''; });
      const basis = _cmpEl('pdca_category_basis'); if (basis) basis.textContent = '';
      delete _cmpGrids.pending;
      U.errorInto(_cmpEl('pdca_cards'), msg, () => loadCompliance());
    }

    // ── 리포트 6종 (9단계 ③ §4-4) — 타일 + [미리보기] · CSV · PDF. 주소 · 파일 이름은 서버 값 그대로(산출물은 고정 팔레트, 범위 밖)
    //   이름은 화면 키 dash.report.name.<id>(없으면 서버 label — D9). 서버 응답은 바꾸지 않는다
    let _reportTypes = {};
    function _reportLabel(id) {
      const rt = _reportTypes[id] || {};
      return tt('dash.report.name.' + id, rt.label || id || '');
    }
    async function loadReportCards() {
      const area = document.getElementById('report_download_area');
      if (!area) return;
      const U = MoriUI;
      try {
        const res = await fetch('/compliance/reports');
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        const list = data.report_types || [];
        _reportTypes = {};
        list.forEach((rt) => { _reportTypes[rt.id] = rt; });
        area.innerHTML = list.length ? list.map((rt) => {
          const pdf = rt.url_pdf || (rt.url_json ? rt.url_json + '?format=pdf' : '');
          return `<article class="cmp-tile"><h3>${escapeHtml(_reportLabel(rt.id))}</h3><span class="cmp-acts">`
            + `<button type="button" class="ui-btn sm" data-cmp="report-preview" data-id="${escapeHtml(rt.id)}">${escapeHtml(tt('dash.dyn.preview_btn', '미리보기'))}</button>`
            + (rt.url_csv ? `<a class="ui-btn sm" href="${escapeHtml(rt.url_csv)}" download>CSV</a>` : '')
            + (pdf ? `<a class="ui-btn sm" href="${escapeHtml(pdf)}" download>PDF</a>` : '') + '</span></article>';
        }).join('') : U.empty();
      } catch (e) {
        U.errorInto(area, tt('dash.dyn.report_list_fail', '리포트 목록을 불러올 수 없습니다.') + ' — ' + String((e && e.message) || e), () => loadReportCards());
      }
    }

    /* ── 감사 증적 리포트 미리보기 ─────────────────────────────────────────── */
    function _parseSimpleCsv(text) {
      // BOM 제거
      if (text.charCodeAt(0) === 0xFEFF) text = text.slice(1);
      const rows = [];
      let row = [], cur = '', inQ = false, i = 0;
      while (i < text.length) {
        const ch = text[i];
        if (inQ) {
          if (ch === '"' && text[i+1] === '"') { cur += '"'; i += 2; continue; }
          if (ch === '"') { inQ = false; i++; continue; }
          cur += ch; i++; continue;
        }
        if (ch === '"') { inQ = true; i++; continue; }
        if (ch === ',') { row.push(cur); cur = ''; i++; continue; }
        if (ch === '\r') { i++; continue; }
        if (ch === '\n') { row.push(cur); rows.push(row); row = []; cur = ''; i++; continue; }
        cur += ch; i++;
      }
      if (cur.length > 0 || row.length > 0) { row.push(cur); rows.push(row); }
      return rows;
    }

    // 미리보기 — 8단계 openCsvPreview 를 그대로 부른다(선택 인자 pdfUrl). 이름은 id 로 다시 찾는다(인라인에 글자를 끼우지 않음 — B10)
    function openReportPreview(reportType) {
      const rt = _reportTypes[reportType] || {};
      return openCsvPreview({
        title: `${_reportLabel(reportType)}${tt('dash.dyn.preview_suffix', ' 미리보기')}`,
        subtitle: tt('dash.modal.report_preview_sub', 'CSV 파일이 아래와 같은 형태로 생성됩니다. (상위 50행만 표시)'),
        filename: '',                                        // 서버 Content-Disposition 이름 그대로 (예전과 같음)
        url: rt.url_csv || `/compliance/reports/${encodeURIComponent(reportType)}?format=csv`,
        pdfUrl: rt.url_pdf || `/compliance/reports/${encodeURIComponent(reportType)}?format=pdf`,
      });
    }

    /* ── 인시던트 CSV 미리보기 후 다운로드 (리포트 미리보기 모달 재사용) ────────── */
    async function openIncidentCsvPreview() {
      const params = buildIncidentParams();
      params.set('format', 'csv');
      return openCsvPreview({
        title: tt('dash.modal.incident_csv_preview_title', '인시던트 CSV 미리보기'),
        subtitle: tt('dash.modal.incident_csv_preview_sub', '변경 이력(history)은 CSV에 포함되지 않습니다. 각 인시던트는 최신 상태 1행으로 표시됩니다. (상위 50행 미리보기)'),
        filename: 'incidents.csv',
        url: '/incidents?' + params.toString(),
      });
    }

    // ── Guides ───────────────────────────────────────────────────────────────
    // #redesign-georu 4단계 — 왼쪽 목록(.ui-tabs.vertical, role=tablist · 화살표 키) + 문서(.ui-prose).
    //   예전엔 탭 · 본문 · 마크다운이 모두 인라인 style + hex 였고, 관리자가 숨긴 가이드도 보였다(B6).
    let currentGuideId = null;
    const guideSubBtns = {};
    const guideSubTabsEl = document.getElementById('guide_sub_tabs');
    const _guideCache = {};                 // `${id}:${lang}` → 응답 (탭을 오갈 때 다시 받지 않게, 언어별로 따로)
    function _visibleGuideIds() {           // B6: 관리자가 저장한 값(userPreferences)을 우선, 없으면 배포 기본값
      const prefs = (userPreferences && userPreferences.guides) || defaultPreferences.guides || {};
      return Object.keys(guideLabels || {}).filter((id) => prefs[id] !== false);
    }
    function buildGuideSubTabs() {
      if (!guideSubTabsEl) return;
      const ids = _visibleGuideIds();
      guideSubTabsEl.innerHTML = '';
      Object.keys(guideSubBtns).forEach((k) => delete guideSubBtns[k]);
      if (!ids.length) {                    // 다 숨겨진 경우 — 빈 상태 안내
        currentGuideId = null;
        const msg = tt('dash.guide.none_visible', '표시할 가이드가 없습니다. 관리자 콘솔 › 설정에서 켤 수 있어요.');
        const titleEl = document.getElementById('guide_content_title');
        const updatedEl = document.getElementById('guide_updated_at');
        const noticeEl = document.getElementById('guide_notice');
        const bodyEl = document.getElementById('guide_content_body');
        if (titleEl) titleEl.textContent = '';
        if (updatedEl) updatedEl.textContent = '';
        if (noticeEl) noticeEl.innerHTML = '';
        if (bodyEl) bodyEl.innerHTML = MoriUI.empty(msg);
        return;
      }
      if (!ids.includes(currentGuideId)) currentGuideId = ids[0];   // 숨겨진 가이드를 보고 있었으면 첫 가이드로
      ids.forEach((id) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.id = 'guide_tab_' + id;
        btn.setAttribute('role', 'tab');
        btn.setAttribute('aria-controls', 'guide_panel');
        btn.textContent = tt('dash.dyn.guide.' + id, guideLabels[id]);
        btn.addEventListener('click', () => switchGuideTab(id));
        guideSubTabsEl.appendChild(btn);
        guideSubBtns[id] = btn;
      });
      _syncGuideTabs();
    }
    function _syncGuideTabs() {
      Object.entries(guideSubBtns).forEach(([id, btn]) => {
        const on = id === currentGuideId;
        btn.setAttribute('aria-selected', on ? 'true' : 'false');
        btn.tabIndex = on ? 0 : -1;          // 로빙 tabindex — 목록 안 이동은 화살표 키로
      });
      const cur = guideSubBtns[currentGuideId];
      if (cur) document.getElementById('guide_panel')?.setAttribute('aria-labelledby', cur.id);
    }
    // 화살표 · Home · End 로 탭 이동 (WAI-ARIA tabs, 선택이 곧 이동)
    guideSubTabsEl?.addEventListener('keydown', (e) => {
      const ids = Object.keys(guideSubBtns), i = ids.indexOf(currentGuideId);
      const next = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: ids.length - 1 }[e.key];
      if (next === undefined || !ids.length) return;
      e.preventDefault();
      const id = ids[(next + ids.length) % ids.length];
      switchGuideTab(id); guideSubBtns[id].focus();
    });
    function switchGuideTab(guideId) { currentGuideId = guideId; _syncGuideTabs(); loadGuide(guideId); }

    // 마크다운(가벼운 판) → HTML — 공용 static/js/markdown.js(MoriMarkdown.render, 콘솔 가이드 미리보기와 한 벌). 이름은 그대로 둔다(가이드 · 도움말이 부른다)
    function renderMarkdownLite(text) { return window.MoriMarkdown.render(text); }

    async function loadGuide(guideId) {
      const titleEl = document.getElementById('guide_content_title');
      const bodyEl = document.getElementById('guide_content_body');
      const updatedEl = document.getElementById('guide_updated_at');
      const noticeEl = document.getElementById('guide_notice');
      if (!titleEl || !bodyEl || !guideId) return;
      const U = MoriUI;
      const lang = window.lang || 'ko';
      const key = guideId + ':' + lang;
      let g = _guideCache[key];
      if (!g) {
        bodyEl.innerHTML = U.loading(6);
        try {
          const res = await fetch(`/guides/${encodeURIComponent(guideId)}?lang=${encodeURIComponent(lang)}`);
          if (!res.ok) throw new Error('HTTP ' + res.status);
          g = await res.json();
          _guideCache[key] = g;
        } catch (e) {
          if (currentGuideId !== guideId) return;   // 그 사이 다른 가이드로 옮겼으면 그리지 않음
          if (U) U.errorInto(bodyEl, e.message, () => loadGuide(guideId));
          else bodyEl.textContent = tt('dash.dyn.error_prefix', '오류: ') + e.message;
          return;
        }
        if (currentGuideId !== guideId || (window.lang || 'ko') !== lang) return;   // 늦게 온 응답이 다른 문서를 덮지 않게
      }
      titleEl.textContent = g.title || guideId;
      if (updatedEl) {
        updatedEl.innerHTML = g.updated_at
          ? escapeHtml(tt('dash.dyn.guide_updated_prefix', '수정: ') + MoriUI.fmtTime(g.updated_at).slice(0, 10))
          : (U.chip(tt('dash.guide.default', '기본 내용')));
      }
      if (noticeEl) {
        // 관리자가 고친 글은 서버가 영어판으로 바꾸지 않는다(routes/guides.py) — 영어 화면에서 한국어가 나오는 이유를 알림
        const msg = lang === 'en' && g.updated_at && !g.title_en
          ? tt('dash.guide.en_fallback', '관리자가 고친 가이드라 영어판이 없어 한국어로 보여요.') : '';
        noticeEl.innerHTML = msg ? (U.alert('info', msg)) : '';
      }
      bodyEl.innerHTML = renderMarkdownLite(g.content || '');
    }

    // ── Role-based tab visibility ─────────────────────────────────────────────
    let _currentUserRole = 'user';
    let _currentUsername = '';
    let _currentProfile = { display_name: '', department: '', assigned_servers: [] };
    // Grafana 접근 등급: admin/monitor → full, security → limited, auditor/helpdesk/user → summary only
    const _GRAFANA_FULL_ROLES = ['admin', 'monitor'];
    const _GRAFANA_LIMITED_ROLES = ['security'];
    function _canViewGrafanaFull() { return _GRAFANA_FULL_ROLES.includes(_currentUserRole); }
    function _canViewGrafanaLimited() { return _GRAFANA_LIMITED_ROLES.includes(_currentUserRole); }
    /* 위험성 평가는 보안 판단이라 어드민/보안 담당자만. 인프라·헬프데스크는 취약점/조치 현황만 열람. */
    const _RISK_ROLES = ['admin', 'security'];
    function _canAssessRisk() { return _RISK_ROLES.includes(_currentUserRole); }
    window._canAssessRisk = _canAssessRisk;
    function _applyRiskGating() {
      const ok = _canAssessRisk();
      // 템플릿 기본이 hidden (8단계 — /auth/me 실패 때 모두에게 보이지 않게). 역할 목록 · 함수 이름은 그대로
      document.getElementById('risk_matrix_card')?.classList.toggle('hidden', !ok);
      // B9: [CSV 가져오기] — 서버(/assets/owners/import)가 admin · security 만 받는다. 막힐 버튼을 미리 안 보이게만 (서버 규칙 그대로)
      document.querySelectorAll('#tab_assets [data-asset-act="import"]').forEach((b) => b.classList.toggle('hidden', !ok));
    }
    window._applyRiskGating = _applyRiskGating;
    /* 증적 층(증적 공백 + CSOP 증적)도 보안 판단이라 admin·security 만. /evidence·/dashboard/evidence-gaps 서버 정책과 동일. */
    const _EVIDENCE_ROLES = ['admin', 'security'];
    function _canViewEvidence() { return _EVIDENCE_ROLES.includes(_currentUserRole); }
    function _applyEvidenceGating() {
      const show = _canViewEvidence();
      ['evidence_gap_card', 'control_tree_card'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.toggle('hidden', !show);   // 홈 작업 큐 · 통제 카탈로그는 템플릿 기본이 hidden (B16: /auth/me 실패 때 모두에게 보이지 않게)
      });
      _cmpInitTabs(true);   // 9단계: 역할이 바뀌면 심사 준비 하위 탭을 다시 만든다
      if (show) loadEvidenceGaps();
      // 통제 트리 · SoA 는 심사 준비 탭에서만 보인다 — 홈 첫 로드에 받지 않고 그 탭을 열 때(loadCompliance · 하위 탭 첫 열기) 받는다.
      // 권한 없는 역할은 SoA 카드를 지금 숨긴다(B1 — 카드도 요청도 없음). 심사 준비 탭이 이미 열려 있으면(역할이 늦게 옴) 지금 받는다
      if (!show) _cmpEl('soa_card')?.classList.add('hidden');
      if (_cmpActive()) { loadSoaSummary(); if (show) _ensureControlTree(); }
    }
    // 계정 거버넌스 열람 역할 서버(account_view_roles)에서 주입, admin이 조정. 기본 admin·security.
    let _accountViewRoles = ['admin', 'security'];
    function _canViewAccounts() { return _accountViewRoles.includes(_currentUserRole); }
    window._canViewAccounts = _canViewAccounts;
    function _applyAccountGating() {
      const show = _canViewAccounts();
      document.querySelectorAll('[data-tab="accounts"]').forEach(btn => btn.style.display = show ? '' : 'none');
      // 열람 역할이 아닌데 계정 탭이 열려 있으면(주소로 들어온 경우) 대시보드로
      if (!show && document.getElementById('tab_accounts')?.classList.contains('active')) switchTab('dashboard');
      // 주소가 #accounts 인데 역할 확인을 기다리느라 아직 못 연 경우 → 지금 연다
      if (show && location.hash === '#accounts' && !document.getElementById('tab_accounts')?.classList.contains('active')) switchTab('accounts');
      const dash = document.getElementById('acc_gov_dash_section');
      if (dash) dash.style.display = show ? '' : 'none';
      if (dash) dash.classList.toggle('hidden', !show);   // 템플릿 기본이 hidden (6단계)
      if (show) loadAccountsGov();  // 대시보드 요약 + 계정 탭 데이터 로딩
    }
    window._applyAccountGating = _applyAccountGating;
    // M2-7: 통제 이행 상태 — 색 · 글자는 공용 상태표(kind control), 소스는 칩(색 없음 — 9단계 §0-7). 아래는 폼 옵션 순서(값은 한국어 원문 = 서버 저장값)
    const _CTL_STATUSES = ['미정','이행','부분이행','미이행','해당없음'];
    let _ctlCanEdit = false;
    // ── 증적 점검 4종 (9단계 ② §3-4) — 신선도 · 감사 표본 · Gap 기한·예외 · 월별 변경. 세그먼트 전환은 _cmpEvSeg ──
    //   상자마다 [닫기] 없음(세그먼트가 고른다). 도움말은 사전의 신뢰 HTML(색 없이 굵은 글자) → MoriUI.alert(html).
    //   요청 경로 · 본문은 그대로, 그리기만 공용 부품. 숫자는 서버 값(C11 · 신선도 5단계를 한 색으로 뭉치지 않음).
    const _cmpDays = (n) => (n == null ? '–' : `${Number(n)}${tt('dash.fresh.days', '일 전')}`);
    function _cmpEvHead(title, extra) {
      return `<div class="row-between cmp-evhead"><h3>${escapeHtml(title)}</h3>${extra || ''}</div>`;
    }
    async function loadEvidenceFreshness() {
      const box = _cmpEl('evidence_freshness_box');
      if (!box) return;
      const U = MoriUI;
      box.innerHTML = _cmpEvHead(tt('dash.fresh.btn', '증적 신선도'))
        + _howto('fresh')
        + '<div class="cmp-evbody"></div>';
      const el = box.querySelector('.cmp-evbody');
      await _cmpLoadInto(el, '/controls/evidence-freshness', (d) => {
        const rows = d.controls || [];
        const order = ['evidence_stale', 'review_required', 'evidence_available', 'human_verified', 'no_evidence'];
        // 정렬은 서버 순서(검토 · 갱신 필요 순)가 기본 — 머리를 누르면 바뀐다
        _assetTable('cmp_fresh', el, [
          { key: 'control_id', label: tt('dash.fresh.h_ctl', '통제'), sortable: true, cls: 'mono nowrap', render: (r) => `<b>${escapeHtml(r.control_id)}</b>` },
          { key: 'status', label: tt('dash.fresh.h_status', '상태'), sortable: true, value: (r) => order.indexOf(r.status),
            render: (r) => U.statusBadge('freshness', r.status, { small: true }) },
          { key: 'age_days', label: tt('dash.fresh.h_collected', '최근 수집'), sortable: true, num: true, render: (r) => escapeHtml(_cmpDays(r.age_days)) },
          { key: 'review_age_days', label: tt('dash.fresh.h_reviewed', '최근 검토'), sortable: true, num: true, render: (r) => escapeHtml(_cmpDays(r.review_age_days)) },
          { key: 'count', label: tt('dash.fresh.h_count', '증적 수'), num: true, sortable: true,
            render: (r) => escapeHtml(String(Number(r.count) || 0)) + (r.missing ? ` <b>· ${escapeHtml(tt('dash.fresh.missing', '미수집'))} ${Number(r.missing) || 0}</b>` : '') },
          { key: 'sources', label: tt('dash.fresh.h_src', '소스'), sortable: false, render: (r) => `<span class="ui-chips">${(r.sources || []).map((x) => U.chip(x)).join('')}</span>` },
        ], rows, { pageSize: 25, empty: tt('dash.fresh.empty', '증적이 연결된 통제가 없어요.'), caption: tt('dash.fresh.btn', '증적 신선도') });
      });
    }

    // ── 위험 기반 감사 표본(#13) — 자산 모집단에서 결정적 표본 추출. [표본 뽑기] 를 눌러야 POST(계산만, 저장 없음) ──
    async function _samplePopulation() {
      // 자산 담당자를 모집단으로(중요도=위험). 실기업에선 계정·권한 목록으로 확장 가능. 응답 모양은 /assets/owners 그대로
      const res = await fetch('/assets/owners');
      const owners = (res.ok ? (await res.json()).owners : []) || [];
      return owners.map(o => ({ id: o.hostname, hostname: o.hostname, owner: o.owner||'',
        team: o.team||'', category: o.category||'', risk: o.importance||'', scope: (o.scope_tags||[]).join('|') }));
    }
    // 결정적 표본의 조건 — 한 글자도 바꾸지 않는다(C11)
    const _SAMPLE_OPTS = { risk_field: 'risk', high_cap: 20, sample_rate: 0.1, order_field: 'id', control_id: 'assets' };
    async function loadAuditSample() {
      const box = _cmpEl('audit_sample_box');
      if (!box) return;
      const U = MoriUI;
      const runBtn = `<button type="button" class="ui-btn sm primary" data-cmp="sample-run">${escapeHtml(tt('dash.sample.run', '표본 뽑기'))}</button>`;
      box.innerHTML = _cmpEvHead(tt('dash.sample.btn', '감사 표본'), runBtn)
        + _howto('sample')
        + '<div class="cmp-evbody"></div>';
      const el = box.querySelector('.cmp-evbody');
      el.innerHTML = U.loading(3);
      box.querySelector('[data-cmp="sample-run"]').disabled = true;
      try {
        const population = await _samplePopulation();
        const res = await fetch('/controls/audit-sample', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ population, risk_field: _SAMPLE_OPTS.risk_field, high_cap: _SAMPLE_OPTS.high_cap, sample_rate: _SAMPLE_OPTS.sample_rate,
            order_field: _SAMPLE_OPTS.order_field, control_id: _SAMPLE_OPTS.control_id, period: '' }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        const num = (v) => escapeHtml(String(Number(v) || 0));
        // 고위험 수는 서버 high_count 만 — 화면 정규식으로 다시 가르지 않는다(B17)
        el.innerHTML = `<dl class="ui-desc cmp-desc">
            <dt>${escapeHtml(tt('dash.sample.method', '선정 기준'))}</dt><dd>${escapeHtml(d.method || '–')}</dd>
            <dt>${escapeHtml(tt('dash.sample.pop', '모집단'))}</dt><dd>${num(d.population)}</dd>
            <dt>${escapeHtml(tt('dash.sample.picked', '표본'))}</dt><dd>${num(d.sample_count)} (${escapeHtml(String(Number(d.coverage_pct) || 0))}%)</dd>
            <dt>${escapeHtml(tt('dash.sample.high', '고위험'))}</dt><dd>${num(d.high_count)}</dd></dl>`
          + (d.population_warning ? U.alert('warning', String(d.population_warning)) : '')
          + `<div class="ui-toolbar cmp-evtools"><button type="button" class="ui-btn sm" data-cmp="sample-zip">${escapeHtml(tt('dash.sample.zip', '표본 패키지 ZIP'))}</button>`
          + '<span id="sample_msg" class="ui-msg" role="status"></span></div><div class="cmp-sample-table"></div>';
        _assetTable('cmp_sample', el.querySelector('.cmp-sample-table'), [
          { key: 'hostname', label: tt('dash.sample.h_host', '자산'), sortable: true, cls: 'mono', render: (s) => `<b>${escapeHtml(s.hostname || s.id)}</b>` },
          { key: 'risk', label: tt('dash.sample.h_risk', '위험'), sortable: true, render: (s) => (s.risk ? U.chip(s.risk) : '–') },   // 색 구분 없이 값만(B17)
          { key: 'owner', label: tt('dash.sample.h_owner', '담당자'), sortable: true, render: (s) => escapeHtml(s.owner || '–') },
          { key: 'scope', label: tt('dash.sample.h_scope', '범위'), render: (s) => escapeHtml(s.scope || '–') },
        ], d.sample || [], { pageSize: 25, empty: tt('ui.empty', '표시할 항목이 없습니다'), caption: tt('dash.sample.btn', '감사 표본') });
      } catch (e) {
        U.errorInto(el, String((e && e.message) || e), () => loadAuditSample());
      } finally {
        const b = box.querySelector('[data-cmp="sample-run"]'); if (b) b.disabled = false;
      }
    }
    async function downloadAuditSampleZip() {
      const msg = _cmpEl('sample_msg');
      try {
        const population = await _samplePopulation();
        const res = await fetch('/controls/audit-sample.zip', {method:'POST', headers:{'Content-Type':'application/json'},
          body: JSON.stringify({ population, risk_field: _SAMPLE_OPTS.risk_field, high_cap: _SAMPLE_OPTS.high_cap, sample_rate: _SAMPLE_OPTS.sample_rate,
            order_field: _SAMPLE_OPTS.order_field, control_id: _SAMPLE_OPTS.control_id })});
        if (!res.ok) throw await MoriUI.httpError(res);
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a'); a.href = url; a.download = 'mori-audit-sample-assets.zip';
        document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
        _cmpMsg(msg, '', '');
      } catch (e) { _cmpMsg(msg, 'danger', tt('dash.ctl.load_fail', '불러오지 못했어요') + ' — ' + String((e && e.message) || e)); }   // B13: 실패를 알린다
    }

    // ── Gap 조치 기한·예외 만료(#14) — 초과·만료 표면화(자동연장 금지) ─────────────────────
    async function loadGapDeadlines() {
      const box = _cmpEl('gap_deadlines_box');
      if (!box) return;
      const U = MoriUI;
      box.innerHTML = _cmpEvHead(tt('dash.gapdl.btn', 'Gap 기한·예외'))
        + _howto('gapdl')
        + '<div class="cmp-evbody"></div>';
      const el = box.querySelector('.cmp-evbody');
      await _cmpLoadInto(el, '/gaps/deadlines', (d) => {
        const head = `<thead><tr><th scope="col">${escapeHtml(tt('dash.gapdl.h_ctl', '통제'))}</th><th scope="col">${escapeHtml(tt('dash.gapdl.h_owner', '담당'))}</th>`
          + `<th scope="col">${escapeHtml(tt('dash.gapdl.h_due', '기한'))}</th><th scope="col">${escapeHtml(tt('dash.gapdl.h_left', '남은 날'))}</th></tr></thead>`;
        const left = (r) => {
          const n = Number(r.days_left);
          if (r.days_left == null || isNaN(n)) return '–';
          return n < 0 ? `${U.statusBadge('remediation', 'overdue', { small: true })} ${escapeHtml(String(Math.abs(n)))}${escapeHtml(tt('dash.gapdl.over', '일 초과'))}`
            : `${escapeHtml(String(n))}${escapeHtml(tt('dash.gapdl.left', '일 남음'))}`;
        };
        // 구획 배지: 기한 초과 = remediation:overdue · 예외 만료 = exception_expired · 임박 = exception_soon. 0건은 회색 "없음"(초록 아님)
        const sec = (kind, title, rows, emptyMsg, count) => {
          rows = rows || [];
          return `<section class="cmp-gapsec"><h4>${U.statusBadge('remediation', kind, { small: true })} ${escapeHtml(title)} <span class="sub">(${count ?? '–'})</span></h4>`
            + (rows.length
              ? `<div class="ui-table-wrap"><table class="ui-table">${head}<tbody>${rows.map((r) => `<tr><td><span class="mono"><b>${escapeHtml(r.control_id || '-')}</b></span> ${escapeHtml(r.title || '')}</td>`
                + `<td>${escapeHtml(r.assignee || '–')}</td><td class="nowrap">${escapeHtml(r.due_date || '–')}</td><td class="nowrap">${left(r)}</td></tr>`).join('')}</tbody></table></div>`
              : `<p class="hint">${escapeHtml(emptyMsg)}</p>`) + '</section>';
        };
        el.innerHTML = sec('overdue', tt('dash.gapdl.overdue', '조치 기한 초과'), d.overdue, tt('dash.gapdl.none_over', '기한 초과 없음'), (d.counts || {}).overdue)
          + sec('exception_expired', tt('dash.gapdl.expired', '예외 만료(재검토 필요)'), d.expired_exception, tt('dash.gapdl.none_exp', '만료 예외 없음'), (d.counts || {}).expired_exception)
          + sec('exception_soon', tt('dash.gapdl.soon', '예외 만료 임박(14일)'), d.expiring_soon, tt('dash.gapdl.none_soon', '임박 예외 없음'), (d.counts || {}).expiring_soon);
      });
    }

    // ── 월별 evidence change report(#15) — 지난달 대비 변경을 MORI 데이터에서 도출. 달 바꿈은 위임 change(#chg_month) ──
    async function loadChangeReport(month) {
      const box = _cmpEl('change_report_box');
      if (!box) return;
      const U = MoriUI;
      const cur = _cmpEl('chg_month');
      const want = month != null ? month : (cur ? cur.value : '');
      box.innerHTML = _cmpEvHead(tt('dash.chg.btn', '월별 변경'),
        `<span class="cmp-acts"><label class="tb-lbl" for="chg_month">${escapeHtml(tt('dash.chg.month', '기준 달'))}</label><input id="chg_month" type="month" value="${escapeHtml(want || '')}"></span>`)
        + _howto('chg')
        + '<div class="cmp-evbody"></div>';
      const el = box.querySelector('.cmp-evbody');
      const q = want ? ('?month=' + encodeURIComponent(want)) : '';
      await _cmpLoadInto(el, '/controls/change-report' + q, (d) => {
        const inp = _cmpEl('chg_month');
        if (inp && !inp.value && d.month) inp.value = d.month;
        // 상태 코드(approved · candidate→remediation …)는 번역 키로 (B11). 모르는 코드는 원문
        const st = (k) => String(k).split('→').map((x) => tt('dash.chg.st.' + x.trim(), x.trim())).join(' → ');
        const kv = (obj, label) => { const e = Object.entries(obj || {}); return e.length ? e.map(([k, v]) => `${escapeHtml(label ? label(k) : k)} <b>${escapeHtml(String(Number(v) || 0))}</b>`).join(' · ') : '–'; };
        const n = (v) => { const x = Number(v) || 0; return x ? `<b>${x}</b>` : '–'; };
        const gaps = (arr) => (arr && arr.length) ? '<ul class="cmp-list">' + arr.map((g) => `<li><span class="mono">${escapeHtml(g.control_id || '-')}</span> ${escapeHtml(g.title || '')}</li>`).join('') + '</ul>' : '';
        el.innerHTML = `<dl class="ui-desc cmp-desc">
          <dt>${escapeHtml(tt('dash.chg.new_ev', '새 증적'))}</dt><dd>${n(d.new_evidence_count)}${Object.keys(d.new_evidence_by_control || {}).length ? ' · ' + kv(d.new_evidence_by_control) : ''}</dd>
          <dt>${escapeHtml(tt('dash.chg.appr', '증적 승인/대체'))}</dt><dd>${kv(d.approvals_by_status, st)}</dd>
          <dt>${escapeHtml(tt('dash.chg.new_gap', '신규 Gap'))}</dt><dd>${n(d.new_gap_count)}${gaps(d.new_gaps)}</dd>
          <dt>${escapeHtml(tt('dash.chg.gap_trans', 'Gap 전이'))}</dt><dd>${kv(d.gap_transitions, st)}</dd>
          <dt>${escapeHtml(tt('dash.chg.resolved', '재검증(resolved)'))}</dt><dd>${n((d.gap_transitions || {}).resolved)}</dd>
          <dt>${escapeHtml(tt('dash.chg.exc', '신규 예외'))}</dt><dd>${n((d.gap_transitions || {}).accepted_exception)}</dd></dl>`;
      });
    }

    // ── 통제 카탈로그 트리 (9단계 §3-1) — 받기(loadControlTree) · 그리기(_renderControlTree) 나눔 ──
    //   응답은 _ctlTree 에 두고 언어 전환 때는 다시 그리기만(B15). 커버리지 숫자는 서버 값 그대로(C8).
    let _ctlTree = null, _ctlSeq = 0, _ctlAdminLoaded = false;
    const _ctlOpen = new Set();                                // 펼친 도메인(fw|domain) — 다시 그려도 유지
    const _ctlOpenRows = new Set();                            // 펼친 통제 행 id
    const _ctlDetailCache = {};                                // id → GET /controls/detail/{id} 응답. 저장 · 기록 뒤 지운다
    const _ctlRow = (id) => document.querySelector('.cmp-ctl[data-ctl="' + CSS.escape(String(id)) + '"]');   // B12: 행 선택자는 이것 하나
    async function loadControlTree() {
      const box = _cmpEl('control_tree_box');
      if (!box) return;
      const U = MoriUI;
      const seq = ++_ctlSeq;
      if (!_ctlTree) box.innerHTML = U.loading(4);
      try {
        const res = await fetch('/controls/tree');
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        if (seq !== _ctlSeq) return;
        _ctlTree = data;
        _ctlCanEdit = !!data.can_edit;                         // 편집 판정은 서버 can_edit 하나 — 역할 이름으로 보지 않는다(§9)
        if (_ctlCanEdit && !_ctlAdminLoaded) { _ctlAdminLoaded = true; loadSnapshotConfig(); loadClaudeKeyStatus(); }   // 처음 한 번만
        _renderControlTree();
      } catch (e) {
        if (seq !== _ctlSeq) return;
        _ctlTree = null;
        U.errorInto(box, tt('dash.ctl.err', '통제 카탈로그를 불러오지 못했습니다.') + ' — ' + String((e && e.message) || e), () => loadControlTree());
      }
    }
    window.loadControlTree = loadControlTree;
    // 아직 없으면 한 번만 받는다 (심사 준비 탭 첫 열기 · 카탈로그 하위 탭이 겹쳐 불러도 요청 1번)
    let _ctlLoading = null;
    function _ensureControlTree() {
      if (_ctlTree || _ctlLoading) return;
      _ctlLoading = loadControlTree().finally(() => { _ctlLoading = null; });
    }
    // [새로고침] — 다른 사람이 고친 상태까지 다시 받는다(R8)
    function _ctlReload() { Object.keys(_ctlDetailCache).forEach((k) => delete _ctlDetailCache[k]); loadControlTree(); }
    // D2: 머리 숫자를 '검토 완료 + 증적' 과 '초안 증적' 으로 나눈다 — 합(= 예전 mapped 수)은 그대로, 초안이 커버리지처럼 읽히지 않게
    function _ctlHeadCounts(c) {   // c = 트리 노드의 counts(서버) — 화면에서 세지 않는다(J-15)
      c = c || {};
      return MoriUI.t('dash.ctl.head_counts', '검토 완료 + 증적 {r} · 초안 증적 {d} / 전체 {t}', { r: c.reviewed_mapped ?? '–', d: c.draft_mapped ?? '–', t: c.total ?? '–' });
    }
    function _renderControlTree() {
      const U = MoriUI, d = _ctlTree, box = _cmpEl('control_tree_box');
      if (!d || !box) return;
      const cov = d.coverage || {};
      const covEl = _cmpEl('control_tree_coverage');
      if (covEl) {
        const tiles = [];
        // lite = 기본 연결 소스만, full = 지원 가능한 전체 소스 — 어떤 소스로 셌는지 부제에 붙인다(B19)
        const _covSub = (c) => `${c.covered}/${c.total}` + (Array.isArray(c.sources) && c.sources.length
          ? ' · ' + U.t('dash.ctl.cov.sources', '{list} 기준', { list: c.sources.join('·') }) : '');
        // 커버리지는 하나 — 지금 보고 중인 소스 기준(connected). 지원하는 소스를 다 연결했을 때의 값(full)은 부제로만.
        // 예전엔 lite · full · 검토율 세 숫자가 나란히 떠서 어느 것이 커버리지인지 알 수 없었다(QA: 24.2% · 29.9% · 29.9%)
        if (cov.connected) {
          const allPct = (cov.full && cov.full.pct !== cov.connected.pct) ? ' · ' + U.t('dash.ctl.cov.all_sources', '모두 연결하면 {p}%', { p: cov.full.pct }) : '';
          tiles.push({ label: tt('dash.ctl.cov.connected', '커버리지 (연결된 소스)'), value: cov.connected.pct, unit: '%', sub: _covSub(cov.connected) + allPct,
            progress: cov.connected.pct, title: _metricTip('coverage') });
        } else if (cov.lite) {
          tiles.push({ label: tt('dash.ctl.cov.lite', 'lite 커버리지'), value: cov.lite.pct, unit: '%', sub: _covSub(cov.lite), progress: cov.lite.pct, title: _metricTip('coverage') });
        }
        if (cov.review) tiles.push({ label: tt('dash.ctl.cov.review', '카탈로그 검토 진행률'), value: cov.review.pct, unit: '%', progress: cov.review.pct,
          title: _metricTip('catalog_review'),
          sub: U.t('dash.ctl.cov.review_sub', '{r}/{t} · 초안 {d}', { r: cov.review.reviewed, t: cov.review.total, d: cov.review.draft }) });
        covEl.innerHTML = tiles.map(U.kpi).join('');
      }
      _amShow(_cmpEl('ctl_admin_bar'), _ctlCanEdit);  // 통제 추가 · NLP · Claude 키 · 스냅샷 = can_edit(admin)
      const smap = d.status_map || {};
      let html = '';
      (d.tree || []).forEach((fw) => {
        html += `<h3 class="cmp-fw">${escapeHtml(_cmpFwLabel(fw.framework))} <span class="sub">${escapeHtml(_ctlHeadCounts(fw.counts))}</span></h3>`;
        fw.domains.forEach((dm) => {
          const key = fw.framework + '|' + dm.domain;
          html += `<details class="ui-fold cmp-ctl-dom" data-dom="${escapeHtml(key)}"${_ctlOpen.has(key) ? ' open' : ''}>`
            + `<summary>${escapeHtml(_cmpDomain(dm.domain))} <span class="sub">${escapeHtml(_ctlHeadCounts(dm.counts))}</span></summary>`;
          dm.sections.forEach((s) => { html += (s.section ? `<h4 class="cmp-ctl-sec">${escapeHtml(_cmpDomain(s.section))}</h4>` : '') + _ctlRowsHtml(s, smap); });
          html += '</details>';
        });
      });
      box.innerHTML = html || U.empty(tt('dash.ctl.none', '카탈로그가 비어 있습니다.'));
      _ctlOpenRows.forEach((id) => {                           // 펼쳐 두었던 행은 다시 펼친다(캐시가 있으면 요청 없음)
        const row = _ctlRow(id), det = row && row.querySelector('.cmp-ctl-detail');
        if (!det) { _ctlOpenRows.delete(id); return; }
        det.hidden = false;
        row.querySelector('.cmp-ctl-head')?.setAttribute('aria-expanded', 'true');
        _ctlRenderDetail(id, det);
      });
    }
    // 도메인 펼침 기억 — toggle 은 거품이 일지 않아 잡기 단계에서 받는다
    _cmpEl('control_tree_box')?.addEventListener('toggle', (e) => {
      const det = e.target;
      if (!det || !det.matches || !det.matches('details.cmp-ctl-dom')) return;
      const k = det.getAttribute('data-dom');
      if (det.open) _ctlOpen.add(k); else _ctlOpen.delete(k);
    }, true);
    const _ctlDomId = (id) => 'ctld_' + Array.from(String(id)).map((ch) => (/[A-Za-z0-9_-]/.test(ch) ? ch : '_' + ch.codePointAt(0).toString(16))).join('');
    function _ctlRowsHtml(section, smap) {                     // 섹션 하나의 행 — 느려지면 도메인이 열릴 때 그리도록 바꿀 수 있게 따로 둔다
      return '<ul class="cmp-ctl-list">' + section.controls.map((c) => _ctlRowHtml(c, smap[c.id])).join('') + '</ul>';
    }
    const _ctlStBadge = (st) => ((st && st.status && st.status !== '미정') ? MoriUI.statusBadge('control', st.status, { small: true }) : '');
    function _ctlRowHtml(c, st) {
      const U = MoriUI, id = String(c.id), k = _ctlKey(id), lang = window.lang === 'en' ? 'en' : 'ko';
      const title = (lang === 'en' ? c.title_en : c.title_ko) || c.title_ko || c.title_en || '';
      // 초안 꼬리표는 늘 붙는다(정직한 지표 — 지금과 같은 조건)
      const draft = (c.status && c.status !== 'reviewed') ? U.statusBadge('catalog', 'draft', { small: true, title: tt('dash.ctl.draft_tip', '초안 — 공식 고시 대비 검토 전') }) : '';
      const srcs = (c.evidence_sources || []).map((s) => U.chip(s)).join('');
      const dId = _ctlDomId(id), eid = escapeHtml(id);
      // B3: 보이지 않던 빈 단추 → 글자가 있는 단추. 수정 · 삭제는 can_edit(admin) 일 때만
      const acts = (c.mapped ? `<a class="ui-btn sm ghost" href="/controls/detail/${escapeHtml(k)}/evidence.pdf?lang=${lang}" target="_blank" rel="noopener" aria-label="${escapeHtml(tt('dash.ctl.pdf', '증적 팩 PDF') + ': ' + id)}">${U.icon('action_download')}<span>PDF</span></a>` : '')
        + (_ctlCanEdit ? `<button type="button" class="ui-btn sm ghost" data-cmp="ctl-edit" data-ctl="${eid}" aria-label="${escapeHtml(tt('dash.ctl.edit', '수정') + ': ' + id)}">${escapeHtml(tt('dash.ctl.edit', '수정'))}</button>`
          + `<button type="button" class="ui-btn sm ghost danger-text" data-cmp="ctl-del" data-ctl="${eid}" aria-label="${escapeHtml(tt('dash.ctl.del', '삭제') + ': ' + id)}">${escapeHtml(tt('dash.ctl.del', '삭제'))}</button>` : '');
      return `<li class="cmp-ctl" data-ctl="${eid}" data-mapped="${c.mapped ? 1 : 0}">`
        + `<button type="button" class="cmp-ctl-head" data-cmp="ctl-toggle" data-ctl="${eid}" aria-expanded="false" aria-controls="${dId}">`
        + `<span class="mono">${eid}</span> <span class="t">${escapeHtml(title)}</span>${draft}<span class="ctl-st">${_ctlStBadge(st)}</span>${srcs ? `<span class="ui-chips">${srcs}</span>` : ''}</button>`
        + (acts ? `<span class="cmp-ctl-acts">${acts}</span>` : '')
        + `<div class="cmp-ctl-detail" id="${dId}" hidden></div></li>`;
    }
    // 저장 뒤 그 행의 이행 상태 배지만 바꾼다(트리를 다시 받지 않음 — 열린 상세 · 스크롤 유지)
    function _ctlUpdateRowBadge(id) {
      const row = _ctlRow(id), el = row && row.querySelector('.ctl-st');
      if (el) el.innerHTML = _ctlStBadge(((_ctlTree && _ctlTree.status_map) || {})[id]);
    }

    // ── 행 상세 (§3-2) — 행 머리 단추(클릭 · Enter)로 펼친다 ──
    async function toggleControlDetail(id, row) {
      id = String(id);
      row = row || _ctlRow(id);
      const box = row && row.querySelector('.cmp-ctl-detail'), head = row && row.querySelector('.cmp-ctl-head');
      if (!box) return;
      if (!box.hidden) { box.hidden = true; head?.setAttribute('aria-expanded', 'false'); _ctlOpenRows.delete(id); return; }
      box.hidden = false;
      head?.setAttribute('aria-expanded', 'true');
      _ctlOpenRows.add(id);
      await _ctlRenderDetail(id, box);
    }
    // 상세 응답 — 행 펼침 · 증적 모달 · 편집기가 같이 쓴다(따로 받던 것을 하나로, B15)
    async function _ctlFetchDetail(id, force) {
      id = String(id);
      if (!force && _ctlDetailCache[id]) return _ctlDetailCache[id];
      const res = await fetch('/controls/detail/' + _ctlKey(id));
      if (!res.ok) throw await MoriUI.httpError(res);
      return (_ctlDetailCache[id] = await res.json());
    }
    async function _ctlRenderDetail(id, box) {
      const U = MoriUI;
      if (!box) return;
      if (!_ctlDetailCache[id]) box.innerHTML = U.loading(3);
      try {
        const d = await _ctlFetchDetail(id);
        if (box.hidden) return;
        box.innerHTML = _ctlDetailHtml(id, d);
        _ctlRenderChecks(id, box.querySelector('[data-chk-sec]'));
      } catch (e) {
        U.errorInto(box, tt('dash.ctl.err', '통제 카탈로그를 불러오지 못했습니다.') + ' — ' + String((e && e.message) || e), () => _ctlRenderDetail(id, box));
      }
    }
    function _ctlDetailHtml(id, d) {
      const U = MoriUI, lang = window.lang === 'en' ? 'en' : 'ko', k = escapeHtml(_ctlKey(id));
      const part = (title, body) => `<section class="cmp-ctl-part"><h5>${escapeHtml(title)}</h5>${body}</section>`;
      let h = '';
      const live = d.evidence_live || [];
      if (live.length) {
        h += part(tt('dash.ctl.live', '실증적 (현재)'), '<ul class="cmp-live">' + live.map((e) => {
          const lbl = (lang === 'en' ? e.label_en : e.label_ko) || e.source;
          const sm = (lang === 'en' ? e.summary_en : e.summary_ko) || '-';
          // 그 화면으로 가는 단추는 메뉴에 있는 탭일 때만
          const name = (e.tab && _canOpenTab(e.tab)) ? `<button type="button" class="ui-link" data-cmp="goto-tab" data-tab="${escapeHtml(e.tab)}">${escapeHtml(lbl)}</button>` : escapeHtml(lbl);
          const bd = e.breakdown || [];
          const sub = bd.length ? '<ul class="sub">' + bd.map((r) => `<li>${escapeHtml(r.label)}: ${escapeHtml(r.value)}</li>`).join('')
            + (e.more ? `<li>… +${escapeHtml(String(Number(e.more) || 0))}</li>` : '') + '</ul>' : '';
          return `<li>${name}: <b>${escapeHtml(sm)}</b>${sub}</li>`;
        }).join('') + '</ul>');
      }
      if ((d.mapped_to || []).length) {
        h += part(tt('dash.ctl.map', '매핑'), '<ul>' + d.mapped_to.map((m) => `<li><span class="mono">${escapeHtml(m.id)}</span> ${escapeHtml((lang === 'en' ? m.title_en : m.title_ko) || '')} <span class="sub">(${escapeHtml(m.relation)})</span></li>`).join('') + '</ul>');
      }
      if ((d.defects || []).length) {
        h += part(tt('dash.ctl.def', '관련 결함'), '<ul>' + d.defects.map((x) => `<li>${escapeHtml((lang === 'en' ? x.title_en : x.title_ko) || '')}`
          + (typeof x.gap_count === 'number' ? ` · ${escapeHtml(tt('dash.ctl.gap', '현재 공백'))} <b>${x.gap_count}</b>` : '') + '</li>').join('') + '</ul>');
      }
      // v0.6 세부점검 — 통제 아래의 실제 평가 단위. 통제 판정은 여기서 rollup 된다(_ctlRenderChecks 가 따로 받아 채운다)
      h += `<section class="cmp-ctl-part cmp-chk" data-chk-sec><h5>${escapeHtml(tt('dash.chk.title', '세부점검'))}</h5>${MoriUI.loading(2)}</section>`;
      const evN = (d.evidence_records || []).length;            // 수기 증적은 모달에서 (데이터는 서버가 가진다)
      h += part(tt('dash.ctl.ev_title', '수기 증적'), `<button type="button" class="ui-btn sm" data-cmp="ev-open" data-ctl="${escapeHtml(id)}">${escapeHtml(tt('dash.ctl.ev_open', '증적 누적 보기·기록'))} (${evN})</button>`);
      h += _ctlStatusForm(id, d.runtime_status || {});
      h += part(tt('dash.ctl.download', '증적 팩 다운로드'), `<span class="cmp-ctl-dl"><a class="ui-btn sm" href="/controls/detail/${k}/evidence.csv">CSV</a>`
        + `<a class="ui-btn sm" href="/controls/detail/${k}/evidence.pdf?lang=${lang}" target="_blank" rel="noopener">PDF</a></span>`);
      return h;
    }

    /* v0.6 세부점검 — 읽기 전용. 배지는 MoriUI.statusBadge(톤 + 아이콘 + 글자) 하나로만 낸다:
       색만으로 의미를 전달하지 않고, 색은 테마 토큰(_ui_kit.STATUS 의 check_assessment · check_evidence)에서 온다. */
    async function _ctlRenderChecks(id, sec) {
      const U = MoriUI;
      if (!sec) return;
      const lang = window.lang === 'en' ? 'en' : 'ko';
      const head = `<h5>${escapeHtml(tt('dash.chk.title', '세부점검'))}</h5>`;
      try {
        const res = await fetch('/controls/detail/' + _ctlKey(id) + '/checks');
        if (!res.ok) throw await U.httpError(res);
        const d = await res.json();
        if (!d.checks_defined) {
          // 저작하지 않은 것을 평가 완료처럼 보이게 하지 않는다.
          sec.innerHTML = head + `<p class="cmp-chk-note"><b>${escapeHtml(tt('dash.chk.undefined', '세부점검 미정의'))}</b> — ${escapeHtml(tt('dash.chk.undefined_hint', ''))}</p>`;
          return;
        }
        const ru = d.rollup || {};
        let s = head + `<p class="cmp-chk-note">${escapeHtml(tt('dash.chk.sub', ''))}</p>`;
        s += `<div class="cmp-chk-sum">${escapeHtml(tt('dash.chk.rollup', '통제 판정'))} `
          + U.statusBadge('check_assessment', ru.assessment_status || 'not_assessed', { small: true })
          + ` ${escapeHtml(tt('dash.chk.evidence', '연결된 증적'))} `
          + U.statusBadge('check_evidence', ru.evidence_status || 'missing', { small: true }) + '</div>';
        s += `<p class="cmp-chk-note">${escapeHtml(tt('dash.chk.rollup_hint', ''))}</p>`;
        if ((ru.reason || []).length) {
          s += `<div class="cmp-chk-note"><b>${escapeHtml(tt('dash.chk.reason', '판정 근거'))}</b><ul class="cmp-list">`
            + ru.reason.map((r) => `<li>${escapeHtml(r)}</li>`).join('') + '</ul></div>';
        }
        s += '<ul class="cmp-chk-list">' + (d.checks || []).map((c) => {
          const ev = c.evidence || {}, pb = c.playbook || {};
          const focus = (pb.auditor_focus || {})[lang] || (pb.auditor_focus || {}).ko || '';
          let row = `<li><div><span class="mono">${escapeHtml(c.display_code || '')}</span> ${escapeHtml(c.title || '')}</div><div class="cmp-chk-meta">`
            + U.statusBadge('check_assessment', c.assessment_status || 'not_assessed', { small: true })
            + U.statusBadge('check_evidence', c.evidence_status || 'missing', { small: true });
          if (c.applicability === 'not_applicable') row += `<span>${escapeHtml(tt('dash.chk.ap.not_applicable', '해당없음'))}</span>`;
          if (ev.total) {
            row += `<span>${escapeHtml(tt('dash.chk.evidence', '연결된 증적'))} ${Number(ev.total) || 0}`
              + ` (${escapeHtml(tt('dash.chk.evidence_auto', '자동'))} ${Number(ev.automated) || 0} / `
              + `${escapeHtml(tt('dash.chk.evidence_manual', '수기'))} ${Number(ev.manual) || 0})</span>`;
          }
          if (c.reviewer) row += `<span>${escapeHtml(tt('dash.chk.reviewer', '검토자'))} ${escapeHtml(c.reviewer)}</span>`;
          row += '</div>';
          if (focus) row += `<p class="cmp-chk-note">${escapeHtml(tt('dash.chk.auditor_focus', '심사원 확인 포인트'))}: ${escapeHtml(focus)}</p>`;
          // caveats — 이 증적으로 증명되지 않는 것. MORI 가 과장하지 않는 자리다.
          if ((pb.caveats || []).length) {
            row += `<div class="cmp-chk-caveat"><b>${escapeHtml(tt('dash.chk.caveats', '이 증적으로 증명되지 않는 것'))}</b><ul class="cmp-list">`
              + pb.caveats.map((x) => `<li>${escapeHtml(x)}</li>`).join('') + '</ul></div>';
          }
          return row + '</li>';
        }).join('') + '</ul>';
        sec.innerHTML = s;
      } catch (e) {
        U.errorInto(sec, tt('dash.chk.err', '세부점검을 불러오지 못했습니다.') + ' — ' + String((e && e.message) || e), () => _ctlRenderChecks(id, sec));
      }
    }

    /* M2-7: 통제 이행 상태 편집 폼 (admin·security — _canViewEvidence, 지금과 같음). 그 밖은 읽기 전용 배지.
       <select> 의 value 는 한국어 원문(서버 저장값), 보이는 글자만 번역(R9). 입력 id 는 cst_<칸>_<enc> 그대로 */
    function _ctlStatusForm(id, rs) {
      const U = MoriUI, k = escapeHtml(_ctlKey(id));
      if (!_canViewEvidence()) {
        return `<section class="cmp-ctl-part"><h5>${escapeHtml(tt('dash.ctl.status', '이행 상태'))}</h5>${U.statusBadge('control', rs.status || '미정', { small: true })}</section>`;
      }
      const cur = rs.status || '미정';
      const opts = _CTL_STATUSES.map((s) => `<option value="${escapeHtml(s)}"${cur === s ? ' selected' : ''}>${escapeHtml(U.statusLabel('control', s))}</option>`).join('');
      const upd = rs.updated_at ? ` <span class="sub">${escapeHtml(tt('dash.ctl.updated', '수정'))}: ${escapeHtml(MoriUI.fmtTime(rs.updated_at).slice(0, 10))} · ${escapeHtml(rs.updated_by || '')}</span>` : '';
      const field = (p, label, ctrl) => `<div class="field"><label for="cst_${p}_${k}">${escapeHtml(label)}</label>${ctrl}</div>`;
      const inp = (p, v, type) => `<input type="${type || 'text'}" id="cst_${p}_${k}" value="${escapeHtml(v || '')}" />`;
      return `<section class="cmp-ctl-part cmp-ctl-form"><h5>${escapeHtml(tt('dash.ctl.status_edit', '이행 상태 편집'))}${upd}</h5>`
        + `<div class="m-cols">`
        + field('status', tt('dash.ctl.status', '이행 상태'), `<select id="cst_status_${k}">${opts}</select>`)
        + field('owner', tt('dash.ctl.owner', '담당자'), inp('owner', rs.owner))
        + field('due', tt('dash.ctl.due', '조치 기한'), inp('due', rs.due_date, 'date'))
        + `</div>`
        + field('plan', tt('dash.ctl.plan', '개선계획'), inp('plan', rs.improvement_plan))
        + field('exc', tt('dash.ctl.exc', '예외 사유'), inp('exc', rs.exception_reason))
        + `<div class="cmp-ctl-save"><button type="button" class="ui-btn sm primary" data-cmp="ctl-save" data-ctl="${escapeHtml(id)}">${escapeHtml(tt('dash.ctl.save', '저장'))}</button>`
        + `<span id="cst_msg_${k}" class="ui-msg" role="status"></span></div></section>`;
    }

    // 본문 5필드 · PUT /controls/status/{id} 그대로. 성공 뒤 트리 전체를 다시 받지 않고 그 행만 고친다(§3-2)
    let _ctlSaving = false;
    async function saveControlStatus(id) {
      id = String(id);
      const k = _ctlKey(id), g = (p) => document.getElementById('cst_' + p + '_' + k);
      const msg = g('msg');
      if (!g('status') || _ctlSaving) return;                  // 두 번 눌러도 PUT 은 한 번(R7)
      const body = {
        status: g('status').value,
        owner: g('owner').value.trim(),
        improvement_plan: g('plan').value.trim(),
        exception_reason: g('exc').value.trim(),
        due_date: g('due').value,
      };
      const btn = document.querySelector('[data-cmp="ctl-save"][data-ctl="' + CSS.escape(id) + '"]');
      _ctlSaving = true;
      if (btn) btn.disabled = true;
      _cmpMsg(msg, '', tt('dash.dyn.saving', '저장 중…'));
      try {
        const res = await fetch('/controls/status/' + k, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        const rec = await res.json().catch(() => null);
        const saved = Object.assign({}, body, (rec && typeof rec === 'object' && !Array.isArray(rec)) ? rec : {});
        if (_ctlTree) { _ctlTree.status_map = _ctlTree.status_map || {}; _ctlTree.status_map[id] = saved; }   // 실패하면 캐시를 고치지 않는다(R8)
        if (_ctlDetailCache[id]) _ctlDetailCache[id].runtime_status = saved;
        _ctlUpdateRowBadge(id);
        _cmpMsg(msg, 'success', tt('dash.ctl.saved', '저장됨 (재시작 후에도 유지)'));
      } catch (e) {
        _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e));   // B13: 서버 detail 을 보인다
      } finally {
        _ctlSaving = false;
        if (btn) btn.disabled = false;
      }
    }
    window._applyEvidenceGating = _applyEvidenceGating;

    // ── M2-8: 수기 증적 레코드 (문서화) — 9단계 ② §3-3: <dialog id="evidence_modal" class="ui-modal lg"> + 타임라인 ──
    //   함수 인자는 인코딩하지 않은 통제 id(위임 리스너가 data-ctl 에서 읽음). URL 에만 encodeURIComponent, DOM id 접미사는 _ctlKey.
    //   참조 링크는 http(s) 일 때만 <a>(javascript: 차단 — B10), 그 밖은 글자.
    function _evRecordsInto(el, id, records) {
      const U = MoriUI;
      if (!el) return;
      const k = escapeHtml(_ctlKey(id)), cid = escapeHtml(id);
      const canEdit = _canViewEvidence();
      const SHOW = 3;
      const item = (r) => {
        const isAuto = r.source === 'auto';
        const meta = [r.collected_at, r.collected_by].filter(Boolean).map((v) => escapeHtml(v)).join(' · ');
        const href = !isAuto ? _safeHref(r.reference) : '';
        const ref = (!isAuto && r.reference)
          ? (href ? `<a class="ui-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer" aria-label="${escapeHtml(tt('dash.ctl.ev_ref_open', '참조 열기') + ': ' + r.title)}">${U.icon('nav_external')}<span>${escapeHtml(r.reference)}</span></a>`
            : `<span class="mono">${escapeHtml(r.reference)}</span>`) : '';
        const del = canEdit ? `<button type="button" class="ui-btn sm ghost danger-text" data-cmp="ev-del" data-ctl="${cid}" data-ev="${escapeHtml(r.id)}" aria-label="${escapeHtml(tt('dash.ctl.del', '삭제') + ': ' + (r.title || ''))}">${escapeHtml(tt('dash.ctl.del', '삭제'))}</button>` : '';
        let body = '';
        if (r.body) {
          if (isAuto) {
            const summ = _evSummary(r.body);
            body = (summ ? `<div class="sub">${escapeHtml(summ)}</div>` : '')
              + `<details class="ui-fold"><summary>${escapeHtml(tt('dash.ctl.ev_detail', '상세'))}</summary><pre class="ui-code">${escapeHtml(r.body)}</pre></details>`;
          } else body = `<div class="sub pre">${escapeHtml(r.body)}</div>`;
        }
        return `<li><div class="meta">${meta || '–'}${isAuto ? ' ' + U.chip(tt('dash.ctl.ev_auto', '자동')) : ''}${ref ? ' · ' + ref : ''}</div>`
          + `<div class="cmp-ev-row"><span class="text"><b>${escapeHtml(r.title)}</b></span>${del}</div>${body}</li>`;
      };
      let h = `<section class="cmp-ev-list"><h3>${escapeHtml(tt('dash.ctl.ev_title', '수기 증적'))} <span class="sub">(${records.length})</span></h3>`;
      if (records.length) {
        h += '<ul class="ui-timeline">' + records.slice(0, SHOW).map(item).join('') + '</ul>';
        const rest = records.slice(SHOW);
        if (rest.length) h += `<details class="ui-fold"><summary>${escapeHtml(tt('dash.ctl.ev_more', '더보기'))} (${rest.length})</summary><ul class="ui-timeline">${rest.map(item).join('')}</ul></details>`;
      } else h += U.empty(tt('dash.ctl.ev_none', '문서화된 수기 증적이 없습니다.'));
      h += '</section>';
      if (canEdit) {
        h += `<section class="m-section"><h3>${escapeHtml(tt('dash.ctl.ev_new', '새 증적 기록'))}</h3>
          <div class="ui-toolbar"><button type="button" class="ui-btn sm" data-cmp="ev-auto" data-ctl="${cid}" title="${escapeHtml(tt('dash.ctl.ev_auto_tip', '현재 실증적(라이브 집계)을 날짜 찍힌 증적으로 자동 생성'))}">${escapeHtml(tt('dash.ctl.ev_auto_btn', '실증적 자동 기록'))}</button>
            <span id="evr_auto_msg_${k}" class="ui-msg" role="status"></span></div>
          <div class="m-cols">
            <div class="field"><label for="evr_title_${k}">${escapeHtml(tt('dash.ctl.ev_f_title', '제목'))}</label><input id="evr_title_${k}" placeholder="${escapeHtml(tt('dash.ctl.ev_ttl_ph', '증적 제목(예: 접근권한 검토 회의록)'))}" /></div>
            <div class="field"><label for="evr_date_${k}">${escapeHtml(tt('dash.ctl.ev_f_date', '수집일'))}</label><input type="date" id="evr_date_${k}" /></div>
          </div>
          <div class="field"><label for="evr_ref_${k}">${escapeHtml(tt('dash.ctl.ev_f_ref', '참조 (링크 · 위치)'))}</label><input id="evr_ref_${k}" placeholder="${escapeHtml(tt('dash.ctl.ev_ref_ph', '참조 링크/위치'))}" /></div>
          <div class="field"><label for="evr_body_${k}">${escapeHtml(tt('dash.ctl.ev_f_body', '내용'))}</label><textarea id="evr_body_${k}" rows="3" placeholder="${escapeHtml(tt('dash.ctl.ev_body_ph', '증적 내용/설명'))}"></textarea></div>
          <span id="evr_msg_${k}" class="ui-msg" role="status"></span></section>`;
      }
      el.innerHTML = h;
    }
    async function addEvidenceRecord(id) {
      id = String(id);
      const k = _ctlKey(id), g = (p) => document.getElementById('evr_' + p + '_' + k);
      const titleEl = g('title'), msg = g('msg');
      if (!titleEl) return;
      const title = titleEl.value.trim();
      if (!title) {
        titleEl.setAttribute('aria-invalid', 'true'); titleEl.focus();
        _cmpMsg(msg, 'danger', tt('dash.ctl.ev_need_ttl', '제목을 입력하세요'));
        return;
      }
      titleEl.removeAttribute('aria-invalid');
      // 본문 4필드 그대로
      const body = { title, body: g('body').value.trim(), collected_at: g('date').value, reference: g('ref').value.trim() };
      const btn = document.getElementById('evidence_modal_add');
      if (btn) btn.disabled = true;
      try {
        const res = await fetch('/controls/detail/' + encodeURIComponent(id) + '/evidence-records', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _refreshControlDetail(id);
      } catch (e) { _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e)); }
      finally { if (btn) btn.disabled = false; }
    }
    async function autoEvidence(id) {
      id = String(id);
      const msg = document.getElementById('evr_auto_msg_' + _ctlKey(id));
      _cmpMsg(msg, '', tt('dash.ctl.ev_auto_run', '스냅샷 생성 중…'));
      try {
        const res = await fetch('/controls/detail/' + encodeURIComponent(id) + '/evidence-records/auto', { method: 'POST' });
        if (!res.ok) throw await MoriUI.httpError(res);
        _refreshControlDetail(id);
      } catch (e) { _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e)); }
    }
    // 수기 증적 누적을 별도 모달로 표시(+기록/자동/삭제도 여기서). 상세 응답은 행 펼침과 같은 캐시(_ctlFetchDetail)
    // 기록 폼에 글자가 있으면 패널을 닫기 전에 확인 (MoriUI.panel guard)
    function _evDirty() {
      const m = document.getElementById('evidence_modal');
      return !!m && [...m.querySelectorAll('[id^="evr_title_"], [id^="evr_ref_"], [id^="evr_body_"], [id^="evr_date_"]')].some((e) => (e.value || '').trim());
    }
    async function openEvidenceModal(id) {
      id = String(id);
      const U = MoriUI;
      const modal = _cmpEl('evidence_modal');
      if (!modal) return;
      modal.dataset.ctl = id;                                   // _refreshControlDetail 이 이 값으로 열린 모달을 찾는다
      const bodyEl = _cmpEl('evidence_modal_body');
      const add = _cmpEl('evidence_modal_add');               // 주 행동 [기록] 은 바닥 줄 — 이 통제 id 를 싣는다(위임 리스너가 data-ctl 을 읽음)
      if (add) { add.dataset.ctl = id; const can = _canViewEvidence(); add.hidden = !can; add.classList.toggle('hidden', !can); }
      if (bodyEl && !bodyEl.children.length) bodyEl.innerHTML = U.loading(3);
      _dlgOpen('evidence_modal', { title: id + ' · ' + tt('dash.ctl.ev_title', '수기 증적'), guard: _evDirty });
      try {
        const d = await _ctlFetchDetail(id);
        if (modal.dataset.ctl !== id) return;                   // 그 사이 다른 통제를 열었으면 덮어쓰지 않는다
        _evRecordsInto(bodyEl, id, d.evidence_records || []);
        await _evApprovalInto(bodyEl, id);
      } catch (e) {
        U.errorInto(bodyEl, tt('dash.ctl.err', '불러오지 못했습니다.') + ' — ' + String((e && e.message) || e), () => openEvidenceModal(id));
      }
    }
    // ── 증적 승인(#4) — 검토(admin·security) → 승인(admin). 직무분리를 켜면 검토자는 승인 못 함(서버가 막는다)
    //   승인하면 그 시점 증적 내용 해시가 불변 스냅샷으로 남고, 증적이 바뀌면 다시 '검토 전'이 된다.
    async function _evApprovalInto(bodyEl, id) {
      const U = MoriUI;
      const res = await fetch('/controls/evidence/' + encodeURIComponent(id) + '/approvals');
      if (!res.ok || !bodyEl) return;                            // 권한 없음(admin·security 아님) — 칸을 그리지 않는다
      const d = await res.json();
      const st = d.current_status || 'draft', cid = escapeHtml(id);
      const btn = (target, label, cls) => `<button type="button" class="ui-btn sm ${cls}" data-cmp="ev-appr" data-ctl="${cid}" data-target="${target}">${escapeHtml(label)}</button>`;
      const role = _currentUserRole;
      let acts = '';
      if (st === 'draft' && ['admin', 'security'].includes(role)) acts += btn('reviewed', tt('dash.ctl.appr_review', '검토 완료로 표시'), '');
      if (st === 'reviewed' && role === 'admin') acts += btn('approved', tt('dash.ctl.appr_approve', '승인'), 'primary');
      if (st === 'reviewed' && ['admin', 'security'].includes(role)) acts += ' ' + btn('draft', tt('dash.ctl.appr_return', '반려 (다시 검토)'), 'ghost');
      if (st === 'revoked' && ['admin', 'security'].includes(role)) acts += btn('draft', tt('dash.ctl.appr_rereview', '다시 검토 시작'), '');   // 철회본은 재검토로만 되살린다
      const hist = (d.approvals || []).slice(0, 5).map((a) => {
        const who = a.status === 'approved' ? a.approver : (a.reviewer || a.actor);
        return `<li><div class="meta">${escapeHtml(MoriUI.fmtTime(a.created_at || a.approved_at || a.reviewed_at || ''))} · ${escapeHtml(who || '-')}</div>`
          + `<div>${U.statusBadge('ev_approval', a.status, { small: true })} <span class="mono sub" title="${escapeHtml(tt('dash.ctl.appr_hash_tip', '승인 당시 증적 내용 해시'))}">${escapeHtml(a.version || '')}</span>`
          + (a.supersede_reason ? ` <span class="sub" title="${escapeHtml(tt('dash.ctl.appr_by_tip', '이 승인본을 대체한 새 승인본'))}">→ ${escapeHtml((String(a.supersede_reason).match(/[0-9a-f]{12}/) || [a.supersede_reason])[0])}</span>` : '') + '</div></li>';   // 서버 사유 글자('대체: <버전>')는 한국어 — 버전만
      }).join('');
      const sec = document.createElement('section');
      sec.className = 'm-section';
      sec.innerHTML = `<h3>${escapeHtml(tt('dash.ctl.appr_title', '증적 승인'))} ${U.statusBadge('ev_approval', st)}</h3>`
        + `<p class="sub">${escapeHtml(tt('dash.ctl.appr_help', '검토 → 승인 순서입니다. 승인하면 지금 증적 내용의 해시가 바뀌지 않는 기록으로 남고, 이후 증적이 바뀌면 다시 \'검토 전\'이 됩니다. 이전 승인본은 지우지 않고 \'대체됨\'으로 남습니다.'))}</p>`
        + (acts ? `<div class="ui-toolbar">${acts}<span id="appr_msg_${escapeHtml(_ctlKey(id))}" class="ui-msg" role="status"></span></div>` : '')
        + (hist ? `<ul class="ui-timeline">${hist}</ul>` : U.empty(tt('dash.ctl.appr_none', '아직 검토 · 승인 기록이 없습니다.')));
      const list = bodyEl.querySelector('.cmp-ev-list');   // 증적 목록 바로 아래 · 기록 폼 위 — 폼 밑에 묻히지 않게
      if (list) list.after(sec); else bodyEl.prepend(sec);
    }
    async function transitionEvidence(id, target) {
      id = String(id);
      const U = MoriUI;
      if (target === 'approved') {
        const ok = await U.confirm({ title: tt('dash.ctl.appr_approve', '승인'),
          body: tt('dash.ctl.appr_confirm', '지금 증적 내용을 승인본으로 고정할까요? 승인 기록은 지울 수 없습니다.') + ' — ' + id });
        if (!ok) return;
      }
      const msg = document.getElementById('appr_msg_' + _ctlKey(id));
      try {
        const res = await fetch('/controls/evidence/' + encodeURIComponent(id) + '/transition', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ target }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _refreshControlDetail(id);
      } catch (e) { _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e)); }   // 직무분리 · 권한 거부는 서버 문구 그대로
    }
    // 자동 스냅샷 본문에서 '[라벨] 요약' 집계줄만 뽑아 한 줄 요약으로 (글자만 — escape 는 부르는 쪽)
    function _evSummary(body) {
      const parts = String(body || '').split('\n')
        .filter(l => /^\s*\[.+?\]/.test(l)).map(l => l.trim());
      return parts.join('   ·   ');
    }
    // ── 정기 증적 스냅샷 설정 (admin) ──────────────────────────────────────────
    async function loadSnapshotConfig() {
      try {
        const res = await fetch('/controls/evidence-snapshot/config');
        if (!res.ok) return;
        const d = await res.json();
        const sch = _cmpEl('snap_schedule'); if (sch) sch.value = d.schedule || 'off';
        const sc = _cmpEl('snap_scope'); if (sc) sc.value = d.scope || 'mapped';
        if (d.last_run) _cmpMsg(_cmpEl('snap_msg'), '', `${tt('dash.ctl.snap_last', '최근')}: ${MoriUI.fmtTime(d.last_run).slice(0, 10)}`);
      } catch (e) { /* 설정을 못 받으면 기본값 그대로 */ }
    }
    // 주기 · 범위를 바꾸면 바로 저장(위임 change 리스너). 본문 {schedule, scope} 그대로
    async function saveSnapshotConfig() {
      const msg = _cmpEl('snap_msg'), sch = _cmpEl('snap_schedule'), sc = _cmpEl('snap_scope');
      if (!sch || !sc) return;
      try {
        const res = await fetch('/controls/evidence-snapshot/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ schedule: sch.value, scope: sc.value }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _cmpMsg(msg, 'success', tt('dash.ctl.saved', '저장됨'));
      } catch (e) { _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e)); }
    }
    // 지금 일괄 스냅샷 — 증적이 '더해지는' 동작이라 위험 확인은 아니다. 본문에 범위 글자를 넣는다
    async function runBulkSnapshot() {
      const U = MoriUI, msg = _cmpEl('snap_msg'), sc = _cmpEl('snap_scope');
      const scope = sc && sc.selectedIndex >= 0 ? sc.options[sc.selectedIndex].text : '';
      const ok = await U.confirm({ title: tt('dash.ctl.snap_now', '지금 일괄 스냅샷'),
        body: tt('dash.ctl.snap_confirm', '설정된 범위의 전 통제를 지금 일괄 스냅샷할까요?') + (scope ? ' — ' + scope : '') });
      if (!ok) return;
      const btn = _cmpEl('snap_run');
      if (btn) btn.disabled = true;
      _cmpMsg(msg, '', tt('dash.ctl.snap_running', '일괄 스냅샷 중…'));
      try {
        const res = await fetch('/controls/evidence-snapshot/run', { method: 'POST' });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _cmpMsg(msg, 'success', `${Number(d.count) || 0}${tt('dash.ctl.snap_done', '건 스냅샷됨')}`);
        Object.keys(_ctlDetailCache).forEach((k) => delete _ctlDetailCache[k]);   // 수기 증적 건수가 바뀐다
      } catch (e) { _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e)); }
      finally { if (btn) btn.disabled = false; }
    }
    // 삭제 — 위험 확인(D6, 기본 초점 [취소]). 실패는 서버 detail 을 보인다(B13)
    async function deleteEvidenceRecord(id, eid) {
      id = String(id); eid = String(eid);
      const U = MoriUI;
      if (!eid) return;
      const rec = ((_ctlDetailCache[id] || {}).evidence_records || []).find((r) => String(r.id) === eid);
      const ok = await U.confirm({ title: tt('dash.ctl.ev_del_title', '수기 증적 삭제'), danger: true, okLabel: tt('dash.ctl.del', '삭제'),
        body: tt('dash.ctl.ev_del_confirm', '이 수기 증적을 삭제할까요?') + (rec && rec.title ? ' — ' + rec.title : '') });
      if (!ok) return;
      const msg = document.getElementById('evr_msg_' + _ctlKey(id));
      try {
        const res = await fetch('/controls/detail/' + encodeURIComponent(id) + '/evidence-records/' + encodeURIComponent(eid), { method: 'DELETE' });
        if (!res.ok) throw await MoriUI.httpError(res);
        _refreshControlDetail(id);
      } catch (e) {
        if (msg) _cmpMsg(msg, 'danger', tt('dash.ctl.del_fail', '삭제하지 못했어요') + ' — ' + String((e && e.message) || e));
        else U.modal({ title: tt('dash.ctl.ev_del_title', '수기 증적 삭제'), body: U.alert('danger', tt('dash.ctl.del_fail', '삭제하지 못했어요') + ' — ' + String((e && e.message) || e)) });
      }
    }
    // 증적 기록 · 삭제 · 승격 뒤 — 캐시를 지우고, 열린 증적 모달 · 열린 행 상세를 다시 그린다.
    //   B12: 행은 .cmp-ctl[data-ctl] 로 찾는다(인라인 onclick 선택자 없음). id 는 인코딩하지 않은 원래 값(옛 호출의 enc 도 받는다)
    function _refreshControlDetail(id) {
      id = String(id);
      try { if (/%[0-9A-Fa-f]{2}/.test(id)) id = decodeURIComponent(id); } catch (e) { /* 그대로 */ }
      delete _ctlDetailCache[id];
      const modal = _cmpEl('evidence_modal');
      if (modal && _isOpen(modal) && (modal.dataset.ctl === id || modal.dataset.enc === _ctlKey(id))) openEvidenceModal(id);
      const row = _ctlRow(id), box = row && row.querySelector('.cmp-ctl-detail');
      if (box && !box.hidden) _ctlRenderDetail(id, box);
    }

    // ── M2-8: 카탈로그 통제 편집/추가 (admin — can_edit) — MoriUI.modal 폼 (9단계 §4-1, D7) ──
    //   입력 id 는 ce_* 그대로, 본문 9필드 · POST /controls 그대로. 모든 칸에 보이는 label.
    async function openControlEditor(id) {
      const U = MoriUI;
      const isEdit = id != null && id !== '';
      let c = { id: '', framework: 'custom', domain: '', section: '', title_ko: '', title_en: '', intent_ko: '', evidence_hint_ko: '', evidence_sources: [], status: 'draft' };
      if (isEdit) {
        id = String(id);
        try { const d = await _ctlFetchDetail(id, true); const ctl = d.control || {}; c = { ...c, ...ctl, id: ctl.id || id, evidence_sources: ctl.evidence_sources || [] }; }
        catch (e) { c.id = id; }                               // 못 받아도 ID 는 채워 둔다(지금과 같음)
      }
      const f = (fid, label, ctrl) => `<div class="field"><label for="${fid}">${escapeHtml(label)}</label>${ctrl}</div>`;
      const inp = (fid, v, extra) => `<input type="text" id="${fid}" value="${escapeHtml(v || '')}"${extra || ''} />`;
      const body = document.createElement('div');
      body.innerHTML = `<div class="m-cols">`
        + f('ce_id', tt('dash.ctl.f_id', 'ID (예: PIPA-5)'), inp('ce_id', c.id, (isEdit ? ' readonly' : '') + ' required aria-required="true"'))
        + f('ce_framework', tt('dash.ctl.f_framework', '프레임워크'), inp('ce_framework', c.framework || 'custom'))
        + f('ce_domain', tt('dash.ctl.f_domain', '도메인/영역'), inp('ce_domain', c.domain))
        + f('ce_section', tt('dash.ctl.f_section', '섹션'), inp('ce_section', c.section))
        + `</div>`
        + f('ce_title_ko', tt('dash.ctl.f_title_ko', '제목(한글)'), inp('ce_title_ko', c.title_ko))
        + f('ce_title_en', tt('dash.ctl.f_title_en', '제목(영문)'), inp('ce_title_en', c.title_en))
        + f('ce_intent_ko', tt('dash.ctl.f_intent', '취지/설명'), `<textarea id="ce_intent_ko" rows="3">${escapeHtml(c.intent_ko || '')}</textarea>`)
        + f('ce_hint', tt('dash.ctl.f_hint', '증적 힌트'), inp('ce_hint', c.evidence_hint_ko))
        + f('ce_sources', tt('dash.ctl.f_sources', '증적 소스(콤마: zabbix,trivy,fleet…)'), inp('ce_sources', (c.evidence_sources || []).join(','), ' class="mono"'))
        + `<p id="ce_msg" class="ui-msg" role="alert"></p>`;
      U.modal({
        title: isEdit ? tt('dash.ctl.edit_ttl', '통제 수정') + ' — ' + c.id : tt('dash.ctl.add_ttl', '통제 추가'), body, size: 'lg',
        actions: [{ label: tt('dash.ctl.cancel', '취소'), kind: 'ghost', value: null },
                  { label: tt('dash.ctl.save', '저장'), kind: 'primary', value: (dlg) => { saveControlEdit(dlg); return undefined; } }],   // undefined → 성공할 때까지 닫지 않는다
      });
    }
    let _ceSaving = false;
    async function saveControlEdit(dlg) {
      const v = (fid) => (document.getElementById(fid)?.value || '').trim();
      const msg = _cmpEl('ce_msg');
      if (_ceSaving || !_cmpEl('ce_id')) return;
      const body = { id: v('ce_id'), framework: v('ce_framework') || 'custom', domain: v('ce_domain'),
        section: v('ce_section'), title_ko: v('ce_title_ko'), title_en: v('ce_title_en'),
        intent_ko: v('ce_intent_ko'), evidence_hint_ko: v('ce_hint'), evidence_sources: v('ce_sources') };
      const needId = !body.id, needTitle = !body.title_ko && !body.title_en;
      ['ce_id', 'ce_title_ko', 'ce_title_en'].forEach((fid) => _cmpEl(fid)?.removeAttribute('aria-invalid'));
      if (needId || needTitle) {
        if (needId) _cmpEl('ce_id')?.setAttribute('aria-invalid', 'true');
        if (needTitle) { _cmpEl('ce_title_ko')?.setAttribute('aria-invalid', 'true'); _cmpEl('ce_title_en')?.setAttribute('aria-invalid', 'true'); }
        _cmpMsg(msg, 'danger', tt('dash.ctl.need_id_ttl', 'ID와 제목은 필수'));
        _cmpEl(needId ? 'ce_id' : 'ce_title_ko')?.focus();
        return;
      }
      _ceSaving = true;
      _cmpMsg(msg, '', tt('dash.dyn.saving', '저장 중…'));
      try {
        const res = await fetch('/controls', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        delete _ctlDetailCache[body.id];
        const d = dlg || _cmpEl('ce_id')?.closest('dialog');
        if (d && d.open) d.close();
        loadControlTree();                                     // 구조가 바뀌므로 여기서는 다시 받는다
      } catch (e) { _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e)); }
      finally { _ceSaving = false; }
    }

    // 통제 삭제(또는 숨김) — 위험 확인(D6). 실패도 알린다(B13). DELETE /controls/{id} 그대로
    async function deleteControl(id) {
      const U = MoriUI;
      id = String(id);
      const ok = await U.confirm({ title: tt('dash.ctl.del_title', '통제 삭제'), body: tt('dash.ctl.del_confirm', '이 통제를 삭제(또는 숨김)할까요?') + ' — ' + id,
        danger: true, okLabel: tt('dash.ctl.del', '삭제') });
      if (!ok) return;
      try {
        const res = await fetch('/controls/' + _ctlKey(id), { method: 'DELETE' });
        if (!res.ok) throw await MoriUI.httpError(res);
        delete _ctlDetailCache[id];
        _ctlOpenRows.delete(id);
        loadControlTree();                                     // 구조가 바뀌므로 다시 받는다
      } catch (e) {
        U.modal({ title: tt('dash.ctl.del_title', '통제 삭제'), body: U.alert('danger', tt('dash.ctl.del_fail', '삭제하지 못했어요') + ' — ' + String((e && e.message) || e)) });
      }
    }

    // ── M2-8: 법령 텍스트 NLP 임포트 (admin) — MoriUI.modal. 결과는 닫지 않고 모달 안에 ──
    function openNlpImport() {
      const U = MoriUI;
      const body = document.createElement('div');
      body.innerHTML = `<p class="hint">${escapeHtml(tt('dash.ctl.nlp_help', '법령 원문을 붙여넣으면 통제 초안으로 바꿔서 저장해요. Claude 키가 있으면 더 정확하게, 없으면 조항 단위로 나눠요.'))}</p>`
        + `<div class="m-cols"><div class="field"><label for="nlp_framework">${escapeHtml(tt('dash.ctl.nlp_fw', '프레임워크(예: 개인정보보호법)'))}</label><input type="text" id="nlp_framework" /></div>`
        + `<div class="field"><label for="nlp_prefix">${escapeHtml(tt('dash.ctl.nlp_prefix', 'ID 접두어 (예: PIPA)'))}</label><input type="text" id="nlp_prefix" value="REG" class="mono" /></div></div>`
        + `<div class="field"><label for="nlp_text">${escapeHtml(tt('dash.ctl.nlp_text', '법령 · 고시 원문'))}</label><textarea id="nlp_text" rows="8" placeholder="${escapeHtml(tt('dash.ctl.nlp_ph', '법령/고시 전문을 붙여넣으세요…'))}"></textarea></div>`
        + `<div id="nlp_msg" aria-live="polite"></div>`;
      U.modal({
        title: tt('dash.ctl.nlp_ttl', '법령/고시 텍스트 → 통제 초안'), body, size: 'lg',
        actions: [{ label: tt('dash.ctl.cancel', '취소'), kind: 'ghost', value: null },
                  { label: tt('dash.ctl.nlp_run', '변환·저장'), kind: 'primary', value: (dlg) => { runNlpImport(dlg); return undefined; } }],
      });
    }
    let _nlpBusy = false;
    async function runNlpImport(dlg) {
      const U = MoriUI, msg = _cmpEl('nlp_msg'), textEl = _cmpEl('nlp_text');
      if (!msg || !textEl || _nlpBusy) return;
      const text = textEl.value.trim();
      if (!text) { msg.innerHTML = U.alert('danger', tt('dash.ctl.nlp_need', '텍스트를 붙여넣으세요')); textEl.focus(); return; }
      const goBtn = dlg && dlg.querySelector('.m-foot [data-act="1"]');
      _nlpBusy = true;
      if (goBtn) { goBtn.disabled = true; goBtn.textContent = tt('dash.ctl.nlp_running', '변환 중…'); }
      msg.innerHTML = U.loading(2);
      try {
        const res = await fetch('/controls/import-nlp', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text, framework: (_cmpEl('nlp_framework')?.value || '').trim() || 'custom', id_prefix: (_cmpEl('nlp_prefix')?.value || '').trim() || 'REG' }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        const via = d.method === 'claude' ? 'Claude API' : (d.method === 'heuristic' ? tt('dash.ctl.nlp_heur', '휴리스틱') : String(d.method || ''));
        // 새로 만든 통제는 초안 — 검토 전에는 커버리지에 들지 않음을 같이 적는다(정직한 지표)
        msg.innerHTML = U.alert('success', `${Number(d.count) || 0}${tt('dash.ctl.nlp_done', '건 저장됨')} (${via})`)
          + U.alert('info', tt('dash.ctl.nlp_draft_note', '새로 만든 통제는 모두 초안이에요. 검토를 마치기 전에는 커버리지에 들어가지 않아요.'));
        loadControlTree();
      } catch (e) {
        msg.innerHTML = U.alert('danger', tt('dash.ctl.save_fail', '저장 실패') + ' — ' + String((e && e.message) || e));
      } finally {
        _nlpBusy = false;
        if (goBtn) { goBtn.disabled = false; goBtn.textContent = tt('dash.ctl.nlp_run', '변환·저장'); }
      }
    }

    // ── 코드 보안 리뷰 원격 트리거 (Option A — GitHub workflow_dispatch) — 9단계 §4-3, '코드 리뷰' 탭(#cmp_scan) ──
    //   서버 권한 admin · security(D4). 도움말 5덩이는 글자 그대로 접이(.ui-fold)로(D8). 사전 값은 글자라 모두 escape
    function openCodeReviewScan() {
      const box = _cmpEl('cmp_scan');
      if (!box) return;
      const U = MoriUI;
      // 다시 그려도(언어 전환) 입력은 남긴다 — 토큰은 화면에만 있고 저장하지 않는다(B16)
      const keep = {};
      ['scan_url', 'scan_ref', 'scan_token'].forEach((id) => { const el = _cmpEl(id); if (el) keep[id] = el.value; });
      const keepMode = (document.querySelector('input[name="scan_mode"]:checked') || {}).value;
      const T = (k, f) => escapeHtml(tt(k, f));
      const li = (keys) => keys.map(([k, f]) => `<li>${T(k, f)}</li>`).join('');
      const fold = (k, f, body) => `<details class="ui-fold"><summary>${T(k, f)}</summary><div class="ui-prose">${body}</div></details>`;
      const tree = (file, note) => `<pre class="ui-code"><code>${T('dash.ctl.scan_files_root', '레포 루트')}/\n└─ ${escapeHtml(file)}${note ? '  ← ' + note : ''}</code></pre>`;
      box.innerHTML = `<section class="card cmp-scan-req">
          <h2>${T('dash.ctl.scan_ttl', 'GitHub 레포 코드 보안 리뷰 요청')}</h2>
          <p class="hint">${T('dash.ctl.scan_help', '레포 URL과 GitHub 토큰(actions:write)을 넣으면 그 레포의 CI에서 무료 보안 스캔(Semgrep)이 돌고 결과가 MORI로 자동 회수돼요. MORI는 코드를 가져오지 않고 토큰도 저장하지 않아요. 대상 레포에 code-review-semgrep.yml 1개만 있으면 돼요.')}</p>
          <p class="hint">${T('dash.ctl.scan_warn_pr', '온디맨드 스캔 = 무료 Semgrep(SAST)로 기존 코드 전체를 스캔해요. 대상 레포에 code-review-semgrep.yml 1개만 두면 이 버튼으로 바로 스캔돼요. (더 깊은 유료 Claude 리뷰는 code-review-fullscan.yml 참고.)')}</p>
          <div class="m-cols">
            <div class="field"><label for="scan_url">${T('dash.ctl.scan_url', '레포 URL')}</label><input type="url" id="scan_url" placeholder="${T('dash.ctl.scan_url_ph', 'https://github.com/owner/repo')}" /></div>
            <div class="field"><label for="scan_ref">${T('dash.ctl.scan_ref_ph', '브랜치(기본 main)')}</label><input type="text" id="scan_ref" value="main" /></div>
          </div>
          <fieldset class="ui-checks"><legend>${T('dash.ctl.scan_mode', '스캔 방식')}</legend>
            <label class="ui-check"><input type="radio" name="scan_mode" value="code-review-semgrep.yml" checked> ${T('dash.ctl.scan_mode_free', '무료 Semgrep(SAST·PII)')}</label>
            <label class="ui-check"><input type="radio" name="scan_mode" value="code-review-fullscan.yml"> ${T('dash.ctl.scan_mode_ai', '유료 Claude 심층(라이프사이클 완벽)')}</label>
            <p class="hint">${T('dash.ctl.scan_mode_note', '유료는 레포에 code-review-fullscan.yml + ANTHROPIC_API_KEY 필요(고급 팝업 참고)')}</p>
          </fieldset>
          <div class="field"><label for="scan_token">${T('dash.ctl.scan_token_ph', 'GitHub 토큰 (actions:write · 저장 안 함)')}</label><input type="password" id="scan_token" autocomplete="off" /></div>
          <div class="cmp-scan-run"><button type="button" class="ui-btn primary" id="scan_run_btn" data-cmp="scan-run">${T('dash.ctl.scan_run', '스캔 요청')}</button>
            <span id="scan_msg" class="ui-msg" role="status"></span></div>
        </section>
        <section class="card cmp-scan-help">
          ${fold('dash.ctl.scan_guide_t', '처음이신가요? code-review-semgrep(무료) 셋업 방법 보기',
            `<p>${T('dash.ctl.scan_guide_what', 'code-review-semgrep = 대상 GitHub 레포의 .github/workflows/ 에 넣는 무료 자동화 파일이에요. 실행하면 Semgrep(무료 SAST)이 기존 코드 전체를 스캔해 결과를 MORI로 보내요. (MORI는 코드를 가져오지 않아요)')}</p>
            <p><b>${T('dash.ctl.scan_guide_steps', '대상 레포에 한 번만 준비하면 돼요:')}</b></p>
            <ol>${li([['dash.ctl.scan_guide_s1', '레포 .github/workflows/ 에 code-review-semgrep.yml 1개 복사 (MORI 저장소의 같은 파일)'],
                      ['dash.ctl.scan_guide_s2', '레포 Settings → Secrets 에 1개만 등록: MORI_INGEST_URL (무료 — ANTHROPIC 키 불필요, 등록 방법 아래 ↓)'],
                      ['dash.ctl.scan_guide_s3', '아래에 GitHub 토큰(그 레포 actions:write) 입력 — 저장하지 않고 이번 실행에만 써요']])}</ol>
            ${fold('dash.ctl.scan_sec_t', '시크릿 등록 방법 (GitHub에서 처음이면)',
              `<ol>${li([['dash.ctl.scan_sec_1', '대상 레포 페이지 상단 Settings 탭'], ['dash.ctl.scan_sec_2', '좌측 메뉴 Secrets and variables → Actions'],
                        ['dash.ctl.scan_sec_3', 'New repository secret 버튼 클릭'], ['dash.ctl.scan_sec_4', 'Name=MORI_INGEST_URL, Secret=이 MORI 주소(예: https://mori.example.com) → Add secret'],
                        ['dash.ctl.scan_sec_5', '(선택) 유료 Claude 심층 스캔을 쓸 때만 ANTHROPIC_API_KEY 도 추가']])}</ol>
              <p class="hint">${T('dash.ctl.scan_sec_note', '※ OIDC로 인증하므로 별도 ingest 토큰 시크릿은 필요 없어요.')}</p>`)}
            <p><b>${T('dash.ctl.scan_files_t', '파일 위치')}</b></p>
            ${tree('.github/workflows/code-review-semgrep.yml')}
            <p class="hint">${T('dash.ctl.scan_files_warn', '파일 1개면 끝이에요(무료 Semgrep). 더 깊은 유료 Claude 리뷰는 아래 고급 참고.')}</p>
            <p><button type="button" class="ui-btn sm" data-cmp="scan-tpl">${T('dash.ctl.scan_tpl_btn', '워크플로(.yml) 보기·복사')}</button> <span id="scan_tpl_msg" class="ui-msg" role="status"></span></p>
            <div id="scan_tpl_wrap"></div>`)}
          ${fold('dash.ctl.fs_t', '고급: 유료 Claude 심층 리뷰 (선택)',
            `<p>${T('dash.ctl.fs_what', 'Semgrep(무료)보다 깊은 로직 리뷰가 필요하면 Claude fullscan을 쓰세요. Anthropic 크레딧이 듭니다. 한 번의 Claude 호출로 보안 findings(2.8)와 개인정보 흐름(3.x)이 함께 나와요. 파일 1개 + 시크릿 2개.')}</p>
            ${tree('.github/workflows/code-review-fullscan.yml', T('dash.ctl.fs_only', '이 파일 하나만'))}
            <p class="hint">${T('dash.ctl.fs_noscript', '스캐너(.py)는 MORI가 서빙 — 워크플로가 실행 때 최신본을 자동으로 받아요(재복사 불필요).')}</p>
            <p>${T('dash.ctl.fs_secrets', '레포 Secrets 2개: ANTHROPIC_API_KEY(console.anthropic.com 발급) · MORI_INGEST_URL')}</p>
            <p><button type="button" class="ui-btn sm" data-cmp="scan-fs">${T('dash.ctl.fs_yml', '워크플로(.yml) 복사')}</button> <span id="scan_fs_msg" class="ui-msg" role="status"></span></p>
            <div id="scan_fs_wrap"></div>
            <p class="hint">${T('dash.ctl.fs_run', '실행: 대상 레포 Actions → code-review-fullscan → Run workflow. → 스캔 이력에 Claude(유료) 배지 + 개인정보 흐름도가 함께 갱신돼요.')}</p>`)}
          ${fold('dash.ctl.scan_tok_t', 'GitHub 토큰이 뭔가요? 어떻게 발급하나요?',
            `<p>${T('dash.ctl.scan_tok_what', 'MORI가 그 레포의 리뷰 워크플로를 원격 실행하려면 GitHub 권한이 필요해요. 개인 액세스 토큰(PAT)을 발급해 아래에 넣으면 이번 실행에만 쓰고 저장하지 않아요. (스캔은 GitHub에서 돌고 MORI는 코드를 안 가져와요)')}</p>
            <p><b>${T('dash.ctl.scan_tok_how', '발급 방법 (fine-grained 권장):')}</b></p>
            <ol>${li([['dash.ctl.scan_tok_1', 'GitHub 우측 상단 프로필 → Settings'], ['dash.ctl.scan_tok_2', '좌측 맨 아래 Developer settings → Personal access tokens → Fine-grained tokens'],
                      ['dash.ctl.scan_tok_3', 'Generate new token → Repository access = 대상 레포만 선택'], ['dash.ctl.scan_tok_4', 'Permissions → Actions = Read and write 부여'],
                      ['dash.ctl.scan_tok_5', 'Generate token → 나온 값(ghp_… 또는 github_pat_…)을 복사해 아래에 붙여넣기']])}</ol>
            <p class="hint">${T('dash.ctl.scan_tok_note', '※ 최소 권한(그 레포·Actions write)만 주세요. 토큰은 서버에 저장되지 않아요.')}</p>`)}
          ${fold('dash.ctl.scan_res_t', '스캔 후 결과는 어디서 확인하나요?',
            `<p><b>${T('dash.ctl.scan_res_step1', '1) 먼저 GitHub에서 실행 확인')}</b></p>
            <p>${T('dash.ctl.scan_res_gh', '대상 레포 → Actions 탭 → "code-review-semgrep" 실행(초록 체크)이 떠야 해요. 안 뜨면 그 레포에 code-review-semgrep.yml·시크릿이 없는 거예요.')}</p>
            <p><b>${T('dash.ctl.scan_res_step2', '2) MORI에서 결과 확인 (잠시 후 새로고침)')}</b></p>
            <ul>${li([['dash.ctl.scan_res_triage', 'Alert Triage 탭 — findings가 보라색 code_review 배지로 떠요. 상태(접수→조사중→완료)를 눌러 처리.'],
                      ['dash.ctl.scan_res_gap', '대시보드 "미조치 코드 보안 리뷰" 타일 — 미처리 건수(누르면 트리아지로).'],
                      ['dash.ctl.scan_res_ctl', 'Compliance → 통제 카탈로그 2.8.1·2.8.5 / A.8.25·A.8.28 — 이 통제에 증적으로 연결(통제별 증적 PDF/CSV).']])}</ul>
            <p class="hint">${T('dash.ctl.scan_res_note', '※ 반영에 1~3분 걸릴 수 있어요. 바로 안 보이면 페이지 새로고침(또는 워커 주기 후) 하세요. 안 보이면: 레포 MORI_INGEST_URL 시크릿이 이 MORI 주소인지·MORI가 외부에서 접근 가능한지 확인.')}</p>`)}
          ${fold('dash.ctl.scan_legend_t', '결과 읽는 법 — 배지·용어 설명',
            `<ul>${li([['dash.ctl.scan_legend_verified', '‘검증됨(OIDC)’: GitHub이 서명한 레포·커밋·실행ID를 MORI가 검증한 결과예요 — 출처 위조 불가. ‘미검증’은 서명 없이(정적 토큰/무인증) 받은 결과라 출처를 그대로 신뢰하기 어려워요.'],
                      ['dash.ctl.scan_legend_findings', '‘findings N건’: 스캔이 찾은 보안 이슈 수. 각 건은 Alert Triage 탭에 code_review 배지로 떠서 접수→조사중→완료로 처리해요.'],
                      ['dash.ctl.scan_legend_pii', '개인정보(PII)도 함께 탐지돼요 — 주민등록번호·휴대전화·카드번호·하드코딩 비밀키. 발견되면 ‘개인정보 흐름도’ 화면의 [PII 스캔으로 시드]로 흐름표 후보 행이 자동 생성돼요(3.x 개인정보 통제 증적으로 연결).'],
                      ['dash.ctl.scan_legend_csv', '‘결과 CSV’: 그 스캔의 findings 목록(파일·라인·심각도·룰)을 파일로 받아 확인해요.'],
                      ['dash.ctl.scan_legend_backfill', '‘과거 스캔 증적 반영’: 이력의 스캔을 2.8 개발보안 통제(2.8.1·2.8.5·A.8.25·A.8.28) 증적으로 소급 등록해요.'],
                      ['dash.ctl.scan_legend_ctl', '반영 확인: Compliance → 통제 카탈로그의 해당 통제 상세에 날짜 찍힌 증적 레코드로 연결돼요(통제별 증적 PDF/CSV로도 확인).']])}</ul>`)}
        </section>
        <section class="card cmp-scan-hist">
          <div class="row-between"><h2>${T('dash.ctl.scan_hist_t', '최근 코드 리뷰 스캔 이력')}</h2>
            <span class="ui-toolbar"><button type="button" class="ui-btn sm ghost" data-cmp="scan-reload">${U.icon('action_refresh')}<span>${T('dash.btn.reload', '새로고침')}</span></button>
              <button type="button" class="ui-btn sm" data-cmp="scan-backfill" title="${T('dash.ctl.scan_backfill_hint', '자동 승격 도입 전 과거 스캔을 2.8 통제 증적으로 소급 반영')}">${T('dash.ctl.scan_backfill', '과거 스캔 증적 반영')}</button></span></div>
          <div id="scan_hist_msg" aria-live="polite"></div>
          <div id="scan_recent">${U.loading(3)}</div>
        </section>`;
      Object.keys(keep).forEach((id) => { const el = _cmpEl(id); if (el) el.value = keep[id]; });
      if (keepMode) { const r = box.querySelector(`input[name="scan_mode"][value="${CSS.escape(keepMode)}"]`); if (r) r.checked = true; }
      loadRecentCodeReviewScans();
    }


    // ── 개인정보 처리흐름도 (ISMS-P 3.x) — 9단계 ③ §4-2. 개인정보 흐름 탭(#cmp_privacy, admin · security — 서버 _require_privacy_role 그대로, D4) ──
    //   툴바 + 하위 탭 6개(흐름표 · 처리업무 · 외부 수신자 · 처리방침 대조 · 3.x 패키지 · PII 기준) — 패널마다 자기 자리라 오가도 흐름표가 남는다.
    //   단추는 [data-cmp="pf-*"] 위임(_CMP_PF). 요청 경로 · 메서드 · 본문은 그대로, 그리기만 공용 부품. 서버 글자(legal_note · note · 확인 상태 원문)는 줄이지 않는다.
    const _PF_TABS = [['flow', '흐름표', 'reload'], ['tasks', '처리업무', 'tasks'], ['ext', '외부 수신자', 'ext'],
      ['policy', '처리방침 대조', 'policy'], ['pkg', '3.x 증적 패키지', 'pkg'], ['criteria', 'PII 기준', 'criteria']];
    let _pfRowCount = 0, _pfSeq = 0;
    const _pfCat = (c) => tt('dash.pf.cat.' + c, c);
    function _pfShow(view) {
      _PF_TABS.forEach(([k]) => {
        const b = _cmpEl('pf_tab_' + k), p = _cmpEl('pf_view_' + k);
        if (b) { b.setAttribute('aria-selected', k === view ? 'true' : 'false'); b.tabIndex = k === view ? 0 : -1; }
        if (p) p.hidden = k !== view;
      });
    }
    // 실패: 403 만 권한 글자, 그 밖(500 · 네트워크)은 [다시 시도] 가 붙은 실패 띠 (B13)
    function _pfFail(el, e, retry) {
      const U = MoriUI;
      if (!el) return;
      if (e && e.status === 403) el.innerHTML = U.alert('warning', tt('dash.pf.denied', '권한이 없어요 (admin·security)'));
      else U.errorInto(el, String((e && e.message) || e), retry);
    }
    const _pfErrText = (e) => (e && e.status === 403) ? tt('dash.pf.denied', '권한이 없어요 (admin·security)') : String((e && e.message) || e);
    function openPrivacyFlow() {
      const box = _cmpEl('cmp_privacy');
      if (!box) return;
      const U = MoriUI;
      const B = (act, key, ko, cls) => `<button type="button" class="ui-btn sm${cls ? ' ' + cls : ''}" data-cmp="pf-${act}">${escapeHtml(tt(key, ko))}</button>`;
      const P = (k) => `<div role="tabpanel" id="pf_view_${k}" class="cmp-pf-panel" aria-labelledby="pf_tab_${k}"${k === 'flow' ? '' : ' hidden'}></div>`;
      box.innerHTML = `<h2>${escapeHtml(tt('dash.pf.title', '개인정보 처리흐름도 (ISMS-P 3.x)'))}</h2>
        <p class="hint">${escapeHtml(tt('dash.pf.help', '개인정보 항목이 수집→저장→이용→파기로 흐르는 경로와 저장위치(DB/테이블)를 기록해요. 코드 스캔에서 발견된 개인정보/비밀정보로 자동 생성돼요. MORI는 코드를 읽지 않아요.'))}</p>
        <div class="ui-toolbar cmp-pf-tools">${B('seed', 'dash.pf.seed', 'PII 스캔으로 시드')}${B('promote', 'dash.pf.promote', '3.x 통제 증적 승격')}${B('reload', 'dash.pf.reload', '새로고침', 'ghost')}
          <span class="cmp-sep" aria-hidden="true"></span>${B('csv', 'dash.pf.csv', 'CSV')}<a class="ui-btn sm" href="/privacy/data-flow.pdf" target="_blank" rel="noopener">${escapeHtml(tt('dash.pf.pdf', 'PDF'))}</a>
          <span class="cmp-sep" aria-hidden="true"></span>${B('reset', 'dash.pf.reset', '리셋', 'ghost danger-text')}
          <span id="pf_msg" class="ui-msg" role="status"></span></div>
        <div class="ui-tabs cmp-pf-tabs" role="tablist" id="pf_tabs" aria-label="${escapeHtml(tt('dash.pf.tabs_label', '개인정보 흐름 구획'))}">${_PF_TABS.map(([k, ko, act]) =>
          `<button type="button" role="tab" id="pf_tab_${k}" aria-controls="pf_view_${k}" aria-selected="${k === 'flow'}" tabindex="${k === 'flow' ? 0 : -1}" data-cmp="pf-${act}">${escapeHtml(tt('dash.pf.tab.' + k, ko))}</button>`).join('')}</div>
        ${_PF_TABS.map(([k]) => P(k)).join('')}`;
      // 흐름표 패널 뼈대 — 요약 KPI → 흐름도(보기 고르기) → 읽는 법 → 상세 표
      _cmpEl('pf_view_flow').innerHTML = `<div id="pf_summary" class="ui-kpis sm"></div>
        <div class="row-between cmp-pf-dia"><label class="tb-lbl" for="pf_diagram_view">${escapeHtml(tt('dash.pf.diagram', '처리 흐름도 (수집→저장→이용→파기)'))}</label>
          <select id="pf_diagram_view"><option value="overview">${escapeHtml(tt('dash.pf.view_overview', '총괄(생명주기×조직)'))}</option>
            <option value="linear">${escapeHtml(tt('dash.pf.view_linear', '항목별(단계 표)'))}</option></select></div>
        <div id="pf_diagram" class="ui-table-wrap cmp-pf-svg"></div>
        <details class="ui-fold"><summary>${escapeHtml(tt('dash.pf.legend_t', '읽는 법'))}</summary><p class="hint">${escapeHtml(tt('dash.pf.legend', '읽는 법: ‘PII 시드’ 배지 = 코드 스캔에서 자동 발견된 개인정보 처리 지점이에요(저장위치·테이블에 코드 파일:라인). 단계는 수집→저장→이용→파기 순이고, 오른쪽 ‘제3자/국외’는 그 항목에 해당 처리가 있다는 뜻이에요. 이 표는 읽기 전용 증적이며, ‘3.x 통제 증적 승격’으로 3.1.1·3.2.1·3.4.1 통제에 연결돼요.'))}</p></details>
        <h3>${escapeHtml(tt('dash.pf.detail', '처리흐름 상세'))}</h3><div id="pf_rows"></div><div id="pf_gaps"></div>`;
      // 하위 탭 키보드 — 화살표 · Home · End 로 고르면 그 패널을 연다 (요소에 붙이므로 다시 그려도 쌓이지 않는다)
      _cmpEl('pf_tabs').addEventListener('keydown', (e) => {
        const t = e.target.closest('[role="tab"]');
        if (!t) return;
        const keys = _PF_TABS.map((x) => x[0]), i = keys.indexOf(t.id.replace('pf_tab_', ''));
        const n = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: keys.length - 1 }[e.key];
        if (n === undefined) return;
        e.preventDefault();
        const b = _cmpEl('pf_tab_' + keys[(n + keys.length) % keys.length]);
        if (b) { b.focus(); b.click(); }
      });
      loadPrivacyFlow();
    }

    async function loadPrivacyFlow() {
      const U = MoriUI;
      const rowsBox = _cmpEl('pf_rows');
      if (!rowsBox) return;
      _pfShow('flow');
      const seq = ++_pfSeq;
      const dia = _cmpEl('pf_diagram'), sumEl = _cmpEl('pf_summary'), gapEl = _cmpEl('pf_gaps');
      if (!rowsBox.children.length) rowsBox.innerHTML = U.loading(3);
      try {
        const res = await fetch('/privacy/data-flow');
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        if (seq !== _pfSeq) return;
        const rows = d.rows || [], meta = d.meta || {};
        _pfRowCount = rows.length;
        const viewSel = _cmpEl('pf_diagram_view');
        const svgUrl = (viewSel && viewSel.value === 'linear') ? '/privacy/data-flow.svg' : '/privacy/data-flow-overview.svg';
        // 흐름도 SVG 는 서버가 글자를 escape 하고 고정 팔레트로 그린다(§0-6) — SVG 응답일 때만 넣는다
        try {
          const sv = await fetch(svgUrl);
          const ct = sv.headers.get('content-type') || '';
          if (dia) dia.innerHTML = (sv.ok && /image\/svg\+xml/i.test(ct)) ? await sv.text() : '';
        } catch (e) { if (dia) dia.innerHTML = ''; }
        // 요약(AI 심층 결과일 때) — 서버 meta.summary · gaps 그대로(C13)
        const s = meta.summary || {}, gaps = meta.gaps || [];
        const kp = [];
        if (s.items != null) kp.push({ label: tt('dash.pf.f_item', '개인정보 항목'), value: s.items });
        if (s.tables != null) kp.push({ label: tt('dash.pf.sum_tables', '저장 테이블'), value: s.tables });
        if (s.encryption) kp.push({ label: tt('dash.pf.sum_enc', '저장 암호화'), value: s.encryption });
        if (gaps.length) kp.push({ label: tt('dash.pf.sum_gaps', '파기 흐름 개선 지점'), value: gaps.length, icon: 'status_warning' });
        if (sumEl) sumEl.innerHTML = kp.map(U.kpi).join('');
        if (gapEl) gapEl.innerHTML = gaps.length ? `<h4>${U.icon('status_warning')} ${escapeHtml(tt('dash.pf.gaps_title', '파기 흐름 개선 필요 지점'))}</h4><ul class="cmp-list">${gaps.map((g) => `<li>${escapeHtml(String(g))}</li>`).join('')}</ul>` : '';
        const pre = (v) => `<span class="pre">${escapeHtml(v || '—')}</span>`;
        _assetTable('cmp_pf_flow', rowsBox, [
          { key: 'item', label: tt('dash.pf.f_item', '개인정보 항목'), sortable: true,
            render: (r) => `<b>${escapeHtml(r.item || tt('dash.pf.no_item', '(미기재)'))}</b> <span class="ui-chips">${r.category ? U.chip(_pfCat(r.category)) : ''}${r.source === 'pii_scan' ? U.chip(tt('dash.pf.seed_chip', 'PII 시드')) : ''}</span>` },
          { key: 'collection_source', label: tt('dash.pf.st_collect', '수집'), cls: 'pre', render: (r) => pre(r.collection_source) },
          { key: 'store', label: tt('dash.pf.st_store', '저장'), value: (r) => r.storage_location || '',
            render: (r) => `${escapeHtml(r.storage_location || '—')}${r.storage_table ? `<span class="sub">${escapeHtml(r.storage_table)}</span>` : ''}` },
          { key: 'purpose', label: tt('dash.pf.st_use', '이용'), render: (r) => pre(r.purpose) },
          { key: 'destruction', label: tt('dash.pf.st_dispose', '파기'), render: (r) => pre(r.destruction) },
          { key: 'third', label: tt('dash.pf.f_third_party', '제3자·국외'), sortable: false,
            render: (r) => pre([r.third_party ? tt('dash.pf.third', '제3자') + ': ' + r.third_party : '', r.overseas ? tt('dash.pf.overseas', '국외') + ': ' + r.overseas : ''].filter(Boolean).join('\n')) },
          { key: 'review_status', label: tt('dash.pf.f_review', '담당자·확인'), sortable: true, render: (r) => {
            const ok = r.review_status === 'confirmed';
            const who = [r.reviewed_by, r.reviewed_at ? MoriUI.fmtTime(r.reviewed_at).slice(0, 10) : ''].filter(Boolean).join(' ');
            return `<div class="cmp-pf-review"><input type="text" value="${escapeHtml(r.assignee || '')}" data-cmp="pf-review" data-id="${escapeHtml(r.id)}"`
              + ` aria-label="${escapeHtml(U.t('dash.pf.assignee_for', '담당자: {item}', { item: r.item || tt('dash.pf.no_item', '(미기재)') }))}" placeholder="${escapeHtml(tt('dash.pf.r_assignee', '담당자'))}">`
              + U.statusBadge('flowreview', ok ? 'confirmed' : 'pending', { small: true, title: who })
              + `<button type="button" class="ui-btn sm ghost" data-cmp="pf-review" data-id="${escapeHtml(r.id)}" data-act="${ok ? 'reopen' : 'confirm'}">${escapeHtml(ok ? tt('dash.pf.r_reopen', '재검토') : tt('dash.pf.r_confirm', '확인'))}</button></div>`;
          } },
        ], rows, { pageSize: 25, empty: tt('dash.pf.empty', '흐름표가 비어 있어요.'), caption: tt('dash.pf.detail', '처리흐름 상세') });
      } catch (e) {
        if (seq === _pfSeq) _pfFail(rowsBox, e, () => loadPrivacyFlow());
      }
    }

    // ── 흐름별 담당자 확인(#9) — 담당자 지정 + 사람 확정을 증적으로 고정. 본문 {action?, assignee?} 그대로 ─────────────────
    async function reviewFlow(id, action, assignee) {
      const body = {};
      if (action) body.action = action;
      if (assignee !== undefined) body.assignee = assignee;
      const msg = _cmpEl('pf_msg');
      try {
        const res = await fetch(`/privacy/data-flow/${encodeURIComponent(id)}/review`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        if (action) {
          _cmpMsg(msg, 'success', action === 'confirm' ? tt('dash.pf.r_done', '담당자 확인 기록됨') : tt('dash.pf.r_reopened', '재검토로 전환'));
          loadPrivacyFlow();
        } else _cmpMsg(msg, 'success', tt('dash.pf.r_saved', '담당자 저장됨'));   // 담당자만 바꿔도 결과를 보인다
      } catch (e) { _cmpMsg(msg, 'danger', _pfErrText(e)); }
    }

    // ── 처리업무 자동 그룹화(#6) — 스캔 흐름을 처리업무 단위 초안으로 ──────────────────
    async function loadProcessingTasks() {
      _pfShow('tasks');
      const box = _cmpEl('pf_view_tasks'), U = MoriUI;
      if (!box) return;
      box.innerHTML = _howto('tasks')
        + `<div class="ui-toolbar cmp-pf-tools"><button type="button" class="ui-btn sm" data-cmp="pf-tasks-csv">${escapeHtml(tt('dash.pf.csv', 'CSV'))}</button></div><div class="cmp-pf-body"></div>`;
      const el = box.querySelector('.cmp-pf-body');
      el.innerHTML = U.loading(3);
      try {
        const res = await fetch('/privacy/processing-tasks');
        if (!res.ok) throw await MoriUI.httpError(res);
        const tasks = (await res.json()).tasks || [];
        const c = (k, key, ko) => ({ key: k, label: tt(key, ko), render: (t) => escapeHtml(t[k] || '-') });
        _assetTable('cmp_pf_tasks', el, [
          { key: 'task', label: tt('dash.pf.t_task', '처리업무'), sortable: true, render: (t) => `<b>${escapeHtml(t.task)}</b>` },
          c('subjects', 'dash.pf.t_subj', '정보주체'), c('items', 'dash.pf.t_items', '개인정보 항목'), c('system', 'dash.pf.t_sys', '시스템/저장'),
          c('collect_code', 'dash.pf.t_collect', '수집 근거'), c('dispose_code', 'dash.pf.t_dispose', '파기 근거'), c('controls', 'dash.pf.t_ctl', '관련 통제'),
          // 서버 글자('담당자 승인' | '자동 후보(검토 필요)')는 번역되는 배지로, 원문은 title 로 남긴다(§0-7)
          { key: 'confirm_status', label: tt('dash.pf.t_status', '확인 상태'), sortable: true,
            render: (t) => U.statusBadge('flowreview', t.confirm_status === '담당자 승인' ? 'confirmed' : 'pending', { small: true, title: t.confirm_status || '' }) },
        ], tasks, { pageSize: 25, empty: tt('dash.pf.tasks_empty', '처리업무 초안이 없어요. 먼저 PII 스캔으로 시드하세요.'), caption: tt('dash.pf.tab.tasks', '처리업무') });
      } catch (e) { _pfFail(el, e, () => loadProcessingTasks()); }
    }

    // ── 외부 수신자 구분(#7) — 위탁·제3자·국외이전 후보 ────────────────────────────────
    async function loadExternalRecipients() {
      _pfShow('ext');
      const box = _cmpEl('pf_view_ext'), U = MoriUI;
      if (!box) return;
      box.innerHTML = _howto('ext')
        + `<div class="ui-toolbar cmp-pf-tools"><button type="button" class="ui-btn sm" data-cmp="pf-ext-csv">${escapeHtml(tt('dash.pf.csv', 'CSV'))}</button></div><div class="cmp-pf-body"></div>`;
      const el = box.querySelector('.cmp-pf-body');
      el.innerHTML = U.loading(3);
      try {
        const res = await fetch('/privacy/external-recipients');
        if (!res.ok) throw await MoriUI.httpError(res);
        const recs = (await res.json()).recipients || [];
        _assetTable('cmp_pf_ext', el, [
          { key: 'recipient', label: tt('dash.pf.e_recip', '외부 수신자'), sortable: true, render: (r) => `<b>${escapeHtml(r.recipient)}</b>` },
          // 후보 구분(위탁 · 제3자 · 국외)은 상태가 아니라 분류 → 색 없는 칩
          { key: 'candidate_types', label: tt('dash.pf.e_type', '후보 구분'), render: (r) => `<span class="ui-chips">${String(r.candidate_types || '').split(' · ').filter(Boolean).map((x) => U.chip(x)).join('')}</span>` },
          { key: 'items', label: tt('dash.pf.t_items', '개인정보 항목'), render: (r) => escapeHtml(r.items || '-') },
          { key: 'purpose', label: tt('dash.pf.e_purpose', '목적'), render: (r) => escapeHtml(r.purpose || '-') },
          { key: 'overseas', label: tt('dash.pf.e_overseas', '국외'), render: (r) => escapeHtml(r.overseas || '-') },
          { key: 'confirm', label: tt('dash.pf.e_confirm', '확인'), render: (r) => U.statusBadge('flowreview', 'pending', { small: true, title: r.confirm || '' }) },
        ], recs, { pageSize: 25, empty: tt('dash.pf.ext_empty', '외부 수신자 후보가 없어요. 흐름표에 제3자/국외 값이 있으면 표시돼요.'), caption: tt('dash.pf.tab.ext', '외부 수신자') });
      } catch (e) { _pfFail(el, e, () => loadExternalRecipients()); }
    }

    // ── 처리방침 vs 코드 불일치(#8) — 문서 주장과 기술 현실 비교. 불일치는 '후보' 라 위험 배지를 쓰지 않는다 ────────────
    function renderPolicyDiff(pol, diff) {
      const U = MoriUI;
      diff = diff || {};
      // 대조할 처리방침이 없으면 '불일치 없음' 이 아니라 '먼저 입력' — 빈 입력을 일치로 보이지 않게
      if (!((pol && pol.items) || []).length) return `<p class="hint">${escapeHtml(tt('dash.pf.p_need_policy', '처리방침 항목을 먼저 입력하세요. 입력 전에는 대조 결과가 없어요.'))}</p>`;
      const none = `<p class="hint">${escapeHtml(tt('dash.pf.p_none', '불일치 없음'))}</p>`;
      const chips = (arr) => (arr && arr.length) ? `<span class="ui-chips">${arr.map((x) => U.chip(x)).join('')}</span>` : none;
      const h = (key, ko, warn) => `<h4>${warn ? U.icon('status_warning') + ' ' : ''}${escapeHtml(tt(key, ko))}</h4>`;
      const rm = diff.retention_mismatch || [];
      return _howto('policy')
        + `<section class="cmp-pf-diff">${h('dash.pf.p_only_code', '코드·DB에만 있음(미고지 후보)', (diff.only_in_code || []).length)}${chips(diff.only_in_code)}</section>`
        + `<section class="cmp-pf-diff">${h('dash.pf.p_only_policy', '처리방침에만 있음(과다 고지/미탐)', (diff.only_in_policy || []).length)}${chips(diff.only_in_policy)}</section>`
        + `<section class="cmp-pf-diff">${h('dash.pf.p_retention', '보유기간 불일치 후보', rm.length)}`
        + (rm.length ? `<div class="ui-table-wrap"><table class="ui-table"><thead><tr><th scope="col">${escapeHtml(tt('dash.pf.t_items', '개인정보 항목'))}</th><th scope="col">${escapeHtml(tt('dash.pf.p_code_ret', '코드상 보유'))}</th><th scope="col">${escapeHtml(tt('dash.pf.p_policy_ret', '처리방침'))}</th></tr></thead><tbody>`
          + rm.map((m) => `<tr><td><b>${escapeHtml(m.item || '-')}</b></td><td>${escapeHtml(m.code)}</td><td>${escapeHtml(m.policy)}</td></tr>`).join('') + '</tbody></table></div>' : none)
        + '</section>';
    }
    async function loadPolicyCompare() {
      _pfShow('policy');
      const box = _cmpEl('pf_view_policy'), U = MoriUI;
      if (!box) return;
      box.innerHTML = U.loading(3);
      try {
        const res = await fetch('/privacy/policy-compare');
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        const pol = d.policy || { items: [], retention: '' };
        const f = (id, key, ko, ph, phko, val, tag) => `<div class="field"><label for="${id}">${escapeHtml(tt(key, ko))}</label>`
          + (tag === 'textarea' ? `<textarea id="${id}" rows="3" placeholder="${escapeHtml(tt(ph, phko))}">${escapeHtml(val)}</textarea>`
            : `<input id="${id}" type="text" placeholder="${escapeHtml(tt(ph, phko))}" value="${escapeHtml(val)}">`) + '</div>';
        box.innerHTML = `<p class="hint">${escapeHtml(tt('dash.pf.p_input', '처리방침에 고지한 수집항목(쉼표·줄바꿈 구분)과 보유기간을 입력하면 코드·DB와 대조해요.'))}</p>
          <div class="cmp-pf-form">${f('pol_items', 'dash.pf.p_l_items', '고지한 수집항목', 'dash.pf.p_ph_items', '예: 이메일, 이름, 전화번호', (pol.items || []).join(', '), 'textarea')}
            ${f('pol_ret', 'dash.pf.p_l_ret', '보유기간', 'dash.pf.p_ph_ret', '예: 회원 탈퇴 즉시 파기', pol.retention || '')}
            <div class="cmp-pf-cols">${f('pol_ver', 'dash.pf.p_l_ver', '처리방침 버전', 'dash.pf.p_ver', '처리방침 버전(예: 2026.1)', pol.policy_version || '')}
              ${f('pol_eff', 'dash.pf.p_l_eff', '시행일', 'dash.pf.p_eff', '시행일(예: 2026-01-01)', pol.effective_from || '')}</div>
            <div class="ui-toolbar"><button type="button" class="ui-btn sm primary" data-cmp="pf-policy-save">${escapeHtml(tt('dash.pf.p_compare', '저장·대조'))}</button>
              <span id="pol_msg" class="ui-msg" role="status"></span></div></div>`
          + U.alert('info', d.legal_note || tt('dash.pf.p_legal', '법적 판정이 아니라 검토 대상입니다 — 확정은 개인정보 담당자 검토 필요.'))   // 서버 글자 그대로 · 늘 보임
          + `<div id="pol_diff">${renderPolicyDiff(pol, d.diff || {})}</div>`;
      } catch (e) { _pfFail(box, e, () => loadPolicyCompare()); }
    }
    async function savePolicyCompare() {
      const v = (id) => ((_cmpEl(id) || {}).value || '');
      const items = v('pol_items').split(/[,\n·]/).map(s=>s.trim()).filter(Boolean);
      const retention = v('pol_ret').trim();
      const policy_version = v('pol_ver').trim();
      const effective_from = v('pol_eff').trim();
      const msg = _cmpEl('pol_msg');
      try {
        const res = await fetch('/privacy/policy-compare', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ items, retention, policy_version, effective_from }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _cmpMsg(msg, 'success', tt('dash.pf.p_saved', '대조 완료'));
        const diffEl = _cmpEl('pol_diff');
        if (diffEl) diffEl.innerHTML = renderPolicyDiff(d.policy || {}, d.diff || {});
      } catch (e) { _cmpMsg(msg, 'danger', _pfErrText(e)); }
    }

    // ── ISMS-P 3.x 증적 패키지(#10) — 통제별 근거·산출물·요약을 묶어 제출 ──────────────────
    async function loadIsms3xPackage() {
      _pfShow('pkg');
      const box = _cmpEl('pf_view_pkg'), U = MoriUI;
      if (!box) return;
      box.innerHTML = U.loading(3);
      try {
        const res = await fetch('/privacy/isms-3x-package');
        if (!res.ok) throw await MoriUI.httpError(res);
        const m = await res.json();
        const rv = m.review_summary || {}, ps = m.policy_summary || {};
        const n = (x) => escapeHtml(String(Number(x) || 0));
        box.innerHTML = _howto('pkg')
          + `<div class="ui-toolbar cmp-pf-tools"><a class="ui-btn sm" href="/privacy/isms-3x-package.zip" target="_blank" rel="noopener">${escapeHtml(tt('dash.pf.pkg_zip', '증적 패키지 ZIP 내려받기'))}</a></div>`
          + (m.domain ? `<h3>${escapeHtml(m.domain)}</h3>` : '')
          + `<div class="ui-table-wrap"><table class="ui-table"><thead><tr><th scope="col">${escapeHtml(tt('dash.pf.k_control', '통제'))}</th><th scope="col">${escapeHtml(tt('dash.fresh.h_status', '상태'))}</th><th scope="col" class="num">${escapeHtml(tt('dash.pf.k_evrows', '근거 행'))}</th></tr></thead><tbody>`
          + (m.controls || []).map((c) => `<tr><td><span class="mono"><b>${escapeHtml(c.control_id)}</b></span> ${escapeHtml(c.name)}</td>`
            + `<td>${U.statusBadge('freshness', c.has_evidence ? 'evidence_available' : 'no_evidence', { small: true })}</td><td class="num">${n(c.evidence_rows)}</td></tr>`).join('')
          + '</tbody></table></div>'
          + `<h4>${escapeHtml(tt('dash.pf.k_artifacts', '포함 산출물'))}</h4><ul class="cmp-list">${(m.artifacts || []).map((a) => `<li>${escapeHtml(a.name)} — ${n(a.rows)}${escapeHtml(tt('dash.pf.k_rows', '건'))} <span class="mono">(${escapeHtml(a.file)})</span></li>`).join('')}</ul>`
          + `<dl class="ui-desc cmp-desc"><dt>${escapeHtml(tt('dash.pf.k_review', '담당자 확인'))}</dt><dd><b>${n(rv.confirmed)}</b> / ${n(rv.total)}</dd>`
          + `<dt>${escapeHtml(tt('dash.pf.k_policy', '처리방침 불일치'))}</dt><dd>${escapeHtml(tt('dash.pf.p_only_code', '코드에만'))} ${n(ps.only_in_code)} · ${escapeHtml(tt('dash.pf.p_only_policy', '방침에만'))} ${n(ps.only_in_policy)} · ${escapeHtml(tt('dash.pf.p_retention', '보유기간'))} ${n(ps.retention_mismatch)}</dd></dl>`
          + (m.note ? U.alert('info', String(m.note)) : '');                // 서버 글자 그대로 · 늘 보임
      } catch (e) { _pfFail(box, e, () => loadIsms3xPackage()); }
    }

    async function seedPrivacyFlow() {
      const msg = _cmpEl('pf_msg');
      try {
        const res = await fetch('/privacy/data-flow/seed-from-scan', { method: 'POST' });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _cmpMsg(msg, 'success', tt('dash.pf.seeded', '시드됨: ') + (Number(d.seeded) || 0));
        loadPrivacyFlow();
      } catch (e) { _cmpMsg(msg, 'danger', _pfErrText(e)); }
    }

    async function promotePrivacyFlow() {
      const msg = _cmpEl('pf_msg');
      try {
        const res = await fetch('/privacy/data-flow/promote-evidence', { method: 'POST' });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _cmpMsg(msg, 'success', tt('dash.pf.promoted', '통제 증적 승격됨: ') + (Number(d.evidence_promoted) || 0));
        ['3.1.1', '3.2.1', '3.4.1'].forEach((k) => { delete _ctlDetailCache[k]; });   // 승격된 통제 상세의 증적이 바뀐다
      } catch (e) { _cmpMsg(msg, 'danger', (e && e.status === 403) ? _pfErrText(e) : tt('dash.pf.promote_fail', '승격 실패(흐름표가 비었거나 권한 없음)') + ' — ' + _pfErrText(e)); }
    }

    // 리셋 — 위험 확인(D6), 지워질 행 수를 문장에 넣는다
    async function resetPrivacyFlow() {
      const U = MoriUI;
      const ok = await U.confirm({ title: tt('dash.pf.reset_title', '흐름표 리셋'), danger: true, okLabel: tt('dash.pf.reset', '리셋'),
        body: U.t('dash.pf.reset_confirm_n', '흐름표 {n}행을 모두 비웁니다. 재스캔하면 다시 채워져요. 계속할까요?', { n: _pfRowCount }) });
      if (!ok) return;
      const msg = _cmpEl('pf_msg');
      try {
        const res = await fetch('/privacy/data-flow/reset', { method: 'POST' });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _cmpMsg(msg, 'success', tt('dash.pf.reset_done', '리셋됨: ') + (Number(d.cleared) || 0));
        loadPrivacyFlow();
      } catch (e) { _cmpMsg(msg, 'danger', _pfErrText(e)); }
    }

    // PII 기준 — 하위 탭 패널(D7). 이름은 예전 그대로(위임 pf-criteria 가 부른다)
    async function togglePiiCriteria() {
      _pfShow('criteria');
      const el = _cmpEl('pf_view_criteria'), U = MoriUI;
      if (!el) return;
      el.innerHTML = U.loading(3);
      try {
        const res = await fetch('/privacy/pii-criteria');
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        const defs = (d.defaults || []).map((x) => x.item).filter((v, i, a) => a.indexOf(v) === i);
        const custom = (d.custom || []).map((t) => `${t.term}=${t.item}`).join('\n');
        let opts = { route_match: false, orm_extra: false };
        try { const o = await fetch('/privacy/flow-opts'); if (o.ok) opts = await o.json(); } catch (e) { /* 기본값 */ }
        const ck = (id, on, key, ko) => `<label class="ui-check"><input type="checkbox" id="${id}"${on ? ' checked' : ''}><span>${escapeHtml(tt(key, ko))}</span></label>`;
        el.innerHTML = `<p class="hint">${tt('dash.pf.criteria_help', '스캔은 기본셋 + 아래 커스텀 기준을 함께 써요. 한 줄에 하나씩 <b>정규식=항목라벨</b> (예: 배송지|shippingAddr=주소).')}</p>
          <h4>${escapeHtml(tt('dash.pf.criteria_default', '기본 탐지 항목'))}</h4><span class="ui-chips">${defs.map((x) => U.chip(x)).join('')}</span>
          <div class="field cmp-pf-crit"><label for="pf_criteria_txt">${escapeHtml(tt('dash.pf.criteria_custom', '커스텀 기준 (정규식=항목라벨)'))}</label><textarea id="pf_criteria_txt" class="mono" rows="5">${escapeHtml(custom)}</textarea></div>
          <div class="ui-toolbar"><button type="button" class="ui-btn sm primary" data-cmp="pf-criteria-save">${escapeHtml(tt('dash.pf.criteria_save', '기준 저장'))}</button><span id="pf_criteria_msg" class="ui-msg" role="status"></span></div>
          <h4>${escapeHtml(tt('dash.pf.opts_title', '무료 파서 고급 옵션(옵트인)'))}</h4>
          <div class="ui-checks">${ck('pf_opt_route', opts.route_match, 'dash.pf.opt_route', '항목별 라우트 매칭(수집·이용·파기 경로 연결)')}${ck('pf_opt_orm', opts.orm_extra, 'dash.pf.opt_orm', '추가 ORM 파싱(TypeORM·Sequelize·JPA)')}</div>
          <div class="ui-toolbar"><button type="button" class="ui-btn sm" data-cmp="pf-opts-save">${escapeHtml(tt('dash.pf.opts_save', '옵션 저장'))}</button><span id="pf_opts_msg" class="ui-msg" role="status"></span></div>`;
      } catch (e) { _pfFail(el, e, () => togglePiiCriteria()); }
    }
    async function saveFlowOpts() {
      const body = {route_match:(document.getElementById('pf_opt_route')||{}).checked||false, orm_extra:(document.getElementById('pf_opt_orm')||{}).checked||false};
      const msg = _cmpEl('pf_opts_msg');
      try {
        const res = await fetch('/privacy/flow-opts', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _cmpMsg(msg, 'success', tt('dash.pf.criteria_saved', '저장됨 — 다음 스캔부터 반영'));
      } catch (e) { _cmpMsg(msg, 'danger', _pfErrText(e)); }
    }

    async function savePiiCriteria() {
      const txt = (document.getElementById('pf_criteria_txt')||{}).value || '';
      // item:'개인정보' 기본값은 저장 데이터라 그대로 둔다(번역하지 않음)
      const custom = txt.split('\n').map(l => l.trim()).filter(Boolean).map(l => {
        const i = l.lastIndexOf('='); return i<0 ? {term:l, item:'개인정보'} : {term:l.slice(0,i).trim(), item:l.slice(i+1).trim()||'개인정보'};
      });
      const msg = _cmpEl('pf_criteria_msg');
      try {
        const res = await fetch('/privacy/pii-criteria', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ custom }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _cmpMsg(msg, 'success', tt('dash.pf.criteria_saved', '저장됨 — 다음 스캔부터 반영'));
      } catch (e) { _cmpMsg(msg, 'danger', _pfErrText(e)); }
    }

    // 스캔 요청 — 본문 {repo_url, github_token, ref, workflow} 그대로, 성공 뒤 토큰 칸을 비운다. 토큰 값은 어디에도 남기지 않는다
    let _scanBusy = false;
    async function runCodeReviewScan() {
      const msg = _cmpEl('scan_msg'), urlEl = _cmpEl('scan_url'), tokEl = _cmpEl('scan_token');
      if (!urlEl || !tokEl || _scanBusy) return;
      const repo_url = urlEl.value.trim();
      const github_token = tokEl.value.trim();
      const ref = (_cmpEl('scan_ref')?.value || '').trim() || 'main';
      const modeEl = document.querySelector('input[name="scan_mode"]:checked');
      const workflow = modeEl ? modeEl.value : 'code-review-semgrep.yml';
      urlEl.removeAttribute('aria-invalid'); tokEl.removeAttribute('aria-invalid');
      if (!repo_url) { urlEl.setAttribute('aria-invalid', 'true'); urlEl.focus(); _cmpMsg(msg, 'danger', tt('dash.ctl.scan_need_url', '레포 URL을 넣으세요')); return; }
      if (!github_token) { tokEl.setAttribute('aria-invalid', 'true'); tokEl.focus(); _cmpMsg(msg, 'danger', tt('dash.ctl.scan_need_tok', 'GitHub 토큰을 넣으세요')); return; }
      const btn = _cmpEl('scan_run_btn');
      _scanBusy = true;
      if (btn) btn.disabled = true;
      _cmpMsg(msg, '', tt('dash.ctl.scan_running', '요청 중…'));
      try {
        const res = await fetch('/controls/code-review/scan', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ repo_url, github_token, ref, workflow }) });
        if (!res.ok) { const e = await MoriUI.httpError(res); throw new Error(e.message + ' (' + res.status + ')'); }
        const d = await res.json().catch(() => ({}));
        tokEl.value = '';                                      // 토큰은 화면에서 바로 비운다
        _cmpMsg(msg, 'success', `${d.owner || ''}/${d.repo || ''} ${tt('dash.ctl.scan_done', '스캔 요청됨 — 완료되면 트리아지·증적에 반영돼요')}`);   // textContent — escape 불필요
      } catch (e) {
        _cmpMsg(msg, 'danger', tt('dash.ctl.scan_fail', '요청 실패') + ' — ' + String((e && e.message) || e));
      } finally {
        _scanBusy = false;
        if (btn) btn.disabled = false;
      }
    }
    // 워크플로 파일 보기 + 복사 — 공용 코드 블록(MoriUI.code, [복사] 단추 포함). 자동 복사도 지금처럼 한 번 시도
    async function _scanShowWorkflow(field, wrapId, msgId, preId, label, copiedKey, copiedKo) {
      const U = MoriUI, wrap = _cmpEl(wrapId), msg = _cmpEl(msgId);
      if (!wrap) return;
      wrap.innerHTML = U.loading(2);
      try {
        const res = await fetch('/controls/code-review/workflow-template');
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        const text = d[field] || '';
        if (!text) throw new Error(tt('dash.ctl.load_fail', '불러오지 못했어요'));
        wrap.innerHTML = U.code(text, { id: preId, label });
        if (navigator.clipboard) {
          try { await navigator.clipboard.writeText(text); _cmpMsg(msg, 'success', tt(copiedKey, copiedKo)); } catch (e) { /* 권한 없음 — [복사] 단추를 쓰면 된다 */ }
        }
      } catch (e) {
        wrap.innerHTML = '';
        _cmpMsg(msg, 'danger', tt('dash.ctl.load_fail', '불러오지 못했어요') + ' — ' + String((e && e.message) || e));
      }
    }
    function showCodeReviewTemplate() {
      return _scanShowWorkflow('content', 'scan_tpl_wrap', 'scan_tpl_msg', 'scan_tpl', 'code-review-semgrep.yml',
        'dash.ctl.scan_tpl_copied', '클립보드에 복사됨 — 레포 .github/workflows/code-review-semgrep.yml 에 붙여넣기');
    }
    function showFullscanWorkflow() {
      return _scanShowWorkflow('fullscan_content', 'scan_fs_wrap', 'scan_fs_msg', 'scan_fs', 'code-review-fullscan.yml',
        'dash.ctl.fs_yml_copied', '복사됨 — 레포 .github/workflows/code-review-fullscan.yml 로 저장');
    }
    // findings CSV 미리보기 — 주소는 URLSearchParams 로 (repo · commit 이 있을 때만, 지금과 같음)
    function _scanCsvPreview(repo, commit) {
      const q = new URLSearchParams();
      if (repo) q.set('repo', repo);
      if (commit) q.set('commit', commit);
      openCsvPreview({ title: tt('dash.ctl.scan_csv_title', '코드 리뷰 findings CSV 미리보기'), filename: 'mori-code-review-findings.csv',
        url: '/controls/code-review/findings.csv' + (q.toString() ? ('?' + q.toString()) : '') });
    }
    // 스캔 이력 — 묶음 · 비결정 계산(C12)은 그대로, 그리기만. 값은 모두 data-* 로(B10 — 인라인 처리기 없음)
    async function loadRecentCodeReviewScans() {
      const box = _cmpEl('scan_recent');
      if (!box) return;
      const U = MoriUI;
      try {
        const res = await fetch('/evidence?delta=code_review_scan&limit=10');
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        const evs = d.events || [];
        if (!evs.length) { box.innerHTML = U.empty(tt('dash.ctl.scan_hist_empty', '아직 스캔 이력이 없어요. 스캔을 요청하면 여기에 떠요 (0건 클린 스캔도 기록돼요).')); return; }
        // findings 수 · 비결정 판정은 서버 값(metrics.scan_event_rows): findings_count(모르면 null) · findings_vary = 같은 입력인데 수가 다름(J-20)
        const _fc = (e) => e.findings_count;
        const _nondet = evs.some((e) => e.findings_vary === true);
        const noteEl = _nondet ? U.alert('warning', tt('dash.ctl.scan_nondet_note', '※ AI(Claude) 스캔은 같은 커밋이어도 실행마다 findings 가 달라질 수 있어요(LLM 비결정성). 무료(Semgrep)는 결정적이에요. 무엇이 달라졌는지는 "변경 비교"로 확인하세요.')) : '';
        // ISO 문자열을 잘라 쓰면 UTC 가 그대로 보여 다른 화면(브라우저 현지 시각)과 9시간 어긋났다(B11)
        const when = (e) => MoriUI.fmtTime(e.received_at || (e.envelope || {}).scan_time || '');
        const delBtn = (e) => (e.id ? `<button type="button" class="ui-btn sm ghost danger-text" data-cmp="scan-del" data-id="${escapeHtml(e.id)}" aria-label="${escapeHtml(tt('dash.ctl.scan_del', '이력 삭제') + ': ' + when(e))}">${escapeHtml(tt('dash.ctl.del', '삭제'))}</button>` : '');
        const _row = (e) => {
          const env = e.envelope || {};
          const repo = env.repo || e.host_id || '?';
          const commit = (env.commit || '').slice(0, 8);
          const sig = env.input_signature;
          const badges = U.statusBadge('scan', env.verified ? 'verified' : 'unverified', { small: true })
            + (env.tool ? ' ' + U.chip(env.tool) : '')
            + (e.findings_vary === true ? ' ' + U.statusBadge('scan', 'varies', { small: true, title: tt('dash.ctl.scan_nondet_row_t', '같은 입력(sig)인데 findings 수가 달라요 — AI 비결정성. 데이터 오류가 아니라 LLM 특성입니다.') }) : '')
            + provenanceBadges(e.provenance);
          // 재현성 입력(#2): scanner · model · signature — 같은 입력 식별/추적용
          const repro = [env.scanner && ('scanner ' + env.scanner), env.model && ('model ' + env.model),
                         env.input_signature && ('sig ' + env.input_signature),
                         env.findings_hash && (tt('dash.ctl.scan_result_hash', '결과해시') + ' ' + String(env.findings_hash).replace('sha256:', '').slice(0, 12))].filter(Boolean).join(' · ');
          const gh = _safeHref(env.run_url);
          const acts = (gh ? `<a class="ui-btn sm ghost" href="${escapeHtml(gh)}" target="_blank" rel="noopener noreferrer">${U.icon('nav_external')}<span>GitHub</span></a>` : '')
            + `<button type="button" class="ui-btn sm ghost" data-cmp="scan-csv" data-repo="${escapeHtml(env.repo || '')}" data-commit="${escapeHtml(env.commit || '')}">${escapeHtml(tt('dash.ctl.scan_csv_dl', '결과 CSV'))}</button>`
            + (env.repo ? `<button type="button" class="ui-btn sm ghost" data-cmp="scan-diff" data-repo="${escapeHtml(env.repo)}">${escapeHtml(tt('dash.ctl.diff_btn', '변경 비교'))}</button>` : '')
            + delBtn(e);
          return `<div class="cmp-scan-h"><span class="mono">${escapeHtml(repo)}${commit ? '@' + escapeHtml(commit) : ''}</span> ${badges}</div>`
            + `<p>${escapeHtml(e.summary || '')} <span class="sub">${escapeHtml(when(e))}</span></p>`
            + (repro ? `<p class="sub mono" title="${escapeHtml(tt('dash.ctl.scan_repro', '재현성 입력 — 결정적 도구(Semgrep)는 같은 입력이면 같은 결과. AI(Claude)는 같은 입력이어도 실행마다 달라질 수 있음(비결정).'))}">${escapeHtml(repro)}</p>` : '')
            + `<div class="cmp-scan-acts">${acts}</div>`;
        };
        // 동일 입력(repo|commit|sig) 스캔을 한 묶음으로 — 최신 1건만 펼치고 이전 N회는 접어서 findings 추이 표시
        const groups = []; const gmap = {};
        evs.forEach((e) => {
          const env = e.envelope || {};
          const key = [env.repo || e.host_id || '?', env.commit || '', env.input_signature || ('id:' + e.id)].join('|');
          if (!gmap[key]) { gmap[key] = []; groups.push(gmap[key]); }
          gmap[key].push(e);   // evs 는 최신순 → 묶음 안 [0] = 최신
        });
        box.innerHTML = noteEl + groups.map((items) => {
          let h = `<article class="cmp-scan">${_row(items[0])}`;
          if (items.length >= 2) {
            const chrono = items.slice().reverse();             // 오래된 → 최신 순 findings 추이
            const counts = chrono.map(_fc);
            const vary = new Set(counts.filter((x) => x != null)).size > 1;
            const trail = counts.map((c) => (c == null ? '?' : c)).join(' → ');
            const label = vary
              ? MoriUI.t('dash.ctl.scan_grp_vary', '이전 {n}회 · findings 변동: {t}', { n: items.length - 1, t: trail })
              : MoriUI.t('dash.ctl.scan_grp_same', '이전 {n}회 · 동일 결과', { n: items.length - 1 });
            const prior = items.slice(1).map((e2) => {
              const env2 = e2.envelope || {}, fc2 = _fc(e2);
              return `<li>${escapeHtml(when(e2))} · findings ${fc2 == null ? '?' : fc2}${env2.tool ? ' · ' + escapeHtml(env2.tool) : ''} ${delBtn(e2)}</li>`;
            }).join('');
            h += `<details class="ui-fold"><summary>${vary ? U.icon('status_warning') : ''}${escapeHtml(label)}</summary><ul class="cmp-scan-prior">${prior}</ul></details>`;
          }
          return h + '</article>';
        }).join('');
      } catch (e) {
        if (e && e.status === 403) box.innerHTML = U.alert('warning', tt('dash.ctl.scan_hist_denied', '목록을 볼 수 없어요 (admin·security 권한 필요)'));
        else U.errorInto(box, tt('dash.ctl.scan_hist_err', '이력을 불러오지 못했어요') + ' — ' + String((e && e.message) || e), () => loadRecentCodeReviewScans());
      }
    }

    // 이력 삭제 — 위험 확인(D6), 실패는 이력 카드 위 띠로(alert() 대신)
    async function deleteCodeReviewScan(id) {
      const U = MoriUI, msg = _cmpEl('scan_hist_msg');
      if (!id) return;
      const ok = await U.confirm({ title: tt('dash.ctl.scan_del_title', '스캔 이력 삭제'), body: tt('dash.ctl.scan_del_confirm', '이 스캔 이력을 삭제할까요?'),
        danger: true, okLabel: tt('dash.ctl.del', '삭제') });
      if (!ok) return;
      try {
        const res = await fetch('/controls/code-review/scan/' + encodeURIComponent(id), { method: 'DELETE' });
        if (!res.ok) throw await MoriUI.httpError(res);
        if (msg) msg.innerHTML = '';
        loadRecentCodeReviewScans();
      } catch (e) {
        if (msg) msg.innerHTML = U.alert('danger', (e && e.status === 403 ? tt('dash.ctl.scan_hist_denied', '목록을 볼 수 없어요 (admin·security 권한 필요)') : String((e && e.message) || e)));
      }
    }
    // 과거 스캔 소급 반영 — 결과는 한 문장 키(영어 어순)로, 이력 카드 위 띠에
    async function backfillCodeReviewEvidence() {
      const U = MoriUI, msg = _cmpEl('scan_hist_msg');
      if (msg) msg.innerHTML = U.loading(1);
      try {
        const res = await fetch('/controls/code-review/backfill-evidence', { method: 'POST' });
        if (!res.ok) { const e = await MoriUI.httpError(res); if (msg) msg.innerHTML = U.alert('danger', tt('dash.ctl.scan_backfill_denied', '권한이 없거나 실패했어요 (admin·security 필요)') + ' — ' + e.message); return; }
        const d = await res.json();
        if (msg) msg.innerHTML = U.alert('success', U.t('dash.ctl.scan_backfill_result', '과거 스캔 {s}건 → 통제 증적 {e}건 반영됨. 통제 상세에서 확인하세요.',
          { s: Number(d.scans) || 0, e: Number(d.evidence_promoted) || 0 }));
        Object.keys(_ctlDetailCache).forEach((k) => delete _ctlDetailCache[k]);   // 2.8.x · A.8.x 상세의 증적 건수가 바뀐다
        loadRecentCodeReviewScans();
      } catch (e) {
        if (msg) msg.innerHTML = U.alert('danger', tt('dash.ctl.scan_backfill_err', '반영 중 오류가 났어요'));
      }
    }

    // ── M2-8: Claude API 키 관리 (admin, env 우선 → DB 폴백) — 9단계 §4-1. 키 값은 화면 · 콘솔 · 오류 글자에 남기지 않는다 ──
    const _keySrc = (st) => (st.source === 'env' ? tt('dash.ctl.key_env', '환경변수') : tt('dash.ctl.key_db', '저장됨'));
    async function loadClaudeKeyStatus() {
      const el = _cmpEl('ctl_key_status'), U = MoriUI;
      if (!el) return;
      try {
        const r = await fetch('/controls/claude-key');
        if (!r.ok) { el.textContent = ''; return; }
        const d = await r.json();
        el.innerHTML = U.statusBadge('apikey', d.configured ? 'on' : 'off', { small: true,
          title: d.configured ? ('Claude · ' + _keySrc(d) + (d.masked ? ' ' + d.masked : '')) : '' });   // 마스킹된 값만
      } catch (e) { el.textContent = ''; }
    }
    async function openClaudeKey() {
      const U = MoriUI;
      let st = { configured: false, source: 'none', masked: '', env_locked: false };
      try { const r = await fetch('/controls/claude-key'); if (r.ok) st = await r.json(); } catch (e) { /* 모르면 '키 없음' 으로 */ }
      const row = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;
      const body = document.createElement('div');
      body.innerHTML = `<p class="hint">${escapeHtml(tt('dash.ctl.key_help', '키를 저장하면 법령 변환이 Claude로 더 정확해져요. 키는 서버에만 저장되고 화면엔 마스킹돼 보여요.'))}</p>`
        + `<dl class="ui-desc">${row(tt('dash.ctl.key_cur', '현재 상태'), U.statusBadge('apikey', st.configured ? 'on' : 'off', { small: true })
          + (st.configured ? ` · ${escapeHtml(_keySrc(st))}` + (st.masked ? ` <span class="mono">${escapeHtml(st.masked)}</span>` : '') : ''))}</dl>`
        + (st.env_locked ? U.alert('warning', tt('dash.ctl.key_envlock', '환경변수 키가 설정돼 있어 UI 저장값보다 우선합니다.')) : '')
        + `<div class="field"><label for="claude_key_input">${escapeHtml(tt('dash.ctl.key_ttl', 'Claude API 키 설정'))}</label>`
        + `<input type="password" id="claude_key_input" autocomplete="off" placeholder="sk-ant-..." class="mono"${st.env_locked ? ' disabled' : ''} /></div>`
        + `<div class="cmp-key-acts"><button type="button" class="ui-btn primary" data-cmp="ctl-key-save"${st.env_locked ? ' disabled' : ''}>${escapeHtml(tt('dash.ctl.key_save', '저장'))}</button>`
        + `<button type="button" class="ui-btn ghost danger-text" data-cmp="ctl-key-clear"${(!st.configured || st.env_locked) ? ' disabled' : ''}>${escapeHtml(tt('dash.ctl.key_clear', '삭제'))}</button>`
        + `<span id="claude_key_msg" class="ui-msg" role="status"></span></div>`;
      U.modal({ title: tt('dash.ctl.key_ttl', 'Claude API 키 설정'), body,
        actions: [{ label: tt('dash.ctl.cancel', '취소'), kind: 'ghost', value: null }] });
    }
    // 본문 {api_key} · PUT 그대로. 지우기는 위험 확인(D6 — 예전엔 확인 없이 지웠다). 성공하면 바로 닫는다(0.8초 타이머 없음 — B16)
    let _keyBusy = false;
    async function saveClaudeKey(clear) {
      const U = MoriUI, msg = _cmpEl('claude_key_msg'), input = _cmpEl('claude_key_input');
      if (!input || _keyBusy) return;
      const val = clear ? '' : (input.value || '').trim();
      if (!clear && !val) { input.setAttribute('aria-invalid', 'true'); input.focus(); _cmpMsg(msg, 'danger', tt('dash.ctl.key_need', '키를 입력하세요')); return; }
      if (clear) {
        const ok = await U.confirm({ title: tt('dash.ctl.key_clear_title', 'Claude 키 삭제'), body: tt('dash.ctl.key_clear_confirm', '저장된 Claude 키를 지울까요? 법령 변환이 휴리스틱으로 돌아가요.'),
          danger: true, okLabel: tt('dash.ctl.key_clear', '삭제') });
        if (!ok) return;
      }
      input.removeAttribute('aria-invalid');
      _keyBusy = true;
      _cmpMsg(msg, '', tt('dash.dyn.saving', '저장 중…'));
      try {
        const r = await fetch('/controls/claude-key', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ api_key: val }) });
        if (!r.ok) throw new Error('HTTP ' + r.status);           // 서버 글자에 키가 섞일 일은 없지만, 상태 번호만 보인다
        input.value = '';
        loadClaudeKeyStatus();
        const dlg = input.closest('dialog');
        if (dlg && dlg.open) dlg.close();
      } catch (e) {
        _cmpMsg(msg, 'danger', tt('dash.ctl.save_fail', '저장 실패') + ' (' + String((e && e.message) || e) + ')');
      } finally { _keyBusy = false; }
    }

    // ── 계정 거버넌스 (admin·security) ─────────────────────────────────────────
    // #redesign-georu 5단계 — 공용 부품(MoriUI)으로 다시 짠 계정 탭.
    //   KPI(계정 · 특권 · 이상 종류별 = 거르기 단추, 승인 대기 = 승인 대장으로) → 하위 탭 4개(role=tablist · 화살표 키)
    //   → 탭별 툴바 + 공용 표. 상태색은 공용 상태표(account · access · approval · host), 특권 · 유형 · 팀 · 용도는 칩(색 없음).
    //   예전엔 표 4개가 인라인 style + hex, 승인/반려/삭제가 onclick 안에 id 를 넣었고 confirm()/alert()/prompt() 를 썼다.
    //   열람 게이트(_applyAccountGating) · 쓰기 권한(서버 _require_gov) 은 그대로 — 화면은 권한을 새로 판단하지 않는다.
    let _accData = { accounts: [], counts: {}, summary: {}, ip_list: [], dormant_days: 90 };
    let _accApprovals = [], _accPending = '–';
    let _accLoadedOnce = false;
    let _accSubTab = 'list';
    const _accGrids = {};                 // 표 이름 → MoriUI.table 핸들 (다시 불러와도 쪽 · 정렬 유지)
    const _ACC_FIND_KEYS = ['leaver', 'orphan_priv', 'builtin_admin', 'unapproved_sudo', 'dormant'];   // 서버 FINDING_KINDS 와 같은 순서
    const _ACC_FIND_FALLBACK = { leaver: '퇴사자 잔존', orphan_priv: '미등록 특권', builtin_admin: '기본 관리자 계정 · 등록 필요', unapproved_sudo: '미승인 sudo', dormant: '휴면' };
    const _ACC_SUB_TABS = ['list', 'trail', 'approvals', 'ip'];
    const _accEl = (id) => document.getElementById(id);
    const _accFindLabel = (k) => tt('dash.acc.find.' + k, _ACC_FIND_FALLBACK[k] || k);

    // 공용 표를 처음엔 만들고, 그다음엔 열(언어) · 행만 바꾼다. 그 칸에 다른 HTML(빈 상태 안내)을 그렸으면 새로 만든다.
    function _accTable(name, el, columns, rows, opts) {
      const U = MoriUI;
      const g = _accGrids[name];
      if (g && g.el === el && el.querySelector('.ui-table')) {
        g.grid.setData(columns, rows, { keepPage: true, empty: opts.empty, caption: opts.caption });
        return;
      }
      _accGrids[name] = { el, grid: U.table(el, columns, Object.assign({ rows }, opts)) };
    }
    // 빈 상태 + 다음 할 일(글자는 escape, 링크 · 단추 HTML 은 이 파일이 만든 것만)
    function _accEmptyNext(el, name, msg, actionHtml) {
      const U = MoriUI;
      delete _accGrids[name];
      el.innerHTML = `<div class="ui-empty i-inbox">${U.icon('data_inbox')}<span>${escapeHtml(msg)}</span>${actionHtml || ''}</div>`;   // 수집 전 = inbox
    }
    function _accNotice(tone, text) { _note(_accEl('acc_appr_notice'), tone, text); }
    // 수집 설정 안내 — 계정 수집 on/off 는 콘솔 › 권한 관리(admin 전용). admin 이 아니면 링크 없이 글자만.
    function _accCollectHint() {
      if (_currentUserRole !== 'admin') return '';
      return `<a class="ui-btn sm" href="/admin#access">${escapeHtml(tt('dash.acc.collect_link', '계정 수집 설정 열기'))}</a>`;
    }

    function _accInitChrome() {
      const U = MoriUI;
      ['acc_search_icon', 'ip_search_icon'].forEach((id) => { const el = _accEl(id); if (el && !el.innerHTML) el.innerHTML = U.icon('action_search'); });
    }

    // ── 하위 탭 (MoriUI.tabs — 누름 · 화살표 · Home · End, 로빙 tabindex, 선택이 곧 이동) ──
    const _accTabShow = MoriUI.tabs('acc_sub_tabs', { attr: 'data-acc-tab', visible: () => true, onShow: (k) => { _accSubTab = k; } });
    const _accSyncTabs = () => _accTabShow(_accSubTab);
    function switchAccSubTab(k) { if (_ACC_SUB_TABS.includes(k)) _accTabShow(k); }
    window.switchAccSubTab = switchAccSubTab;

    // ── KPI (탭 위 · 대시보드 요약 공용) ──
    function _accKpiItems(withPressed) {
      const U = MoriUI;
      const s = _accData.summary || {}, c = _accData.counts || {};
      const cur = _accEl('acc_filter_finding')?.value || '';
      const pressed = (k) => withPressed ? ` aria-pressed="${cur === k ? 'true' : 'false'}"` : '';
      const total = s.accounts ?? '–';                       // 서버 값만(J-18) — 목록 길이로 대신하지 않는다
      const tone = { leaver: 'danger', orphan_priv: 'warning', builtin_admin: 'info', unapproved_sudo: 'warning', dormant: 'info' };
      const items = [
        U.kpi({ label: tt('dash.acc.accounts', '계정'), value: total, icon: 'people_users',
          sub: `${tt('dash.acc.hosts', '호스트')} ${s.hosts || 0}`, attrs: `data-acc-filter=""${pressed('')}` }),
        U.kpi({ label: tt('dash.acc.priv', '특권 (로컬 계정)'), value: s.local_privileged ?? s.privileged ?? '–', icon: 'people_shield', title: _metricTip('accounts_local_privileged'),
          attrs: `data-acc-filter="privileged"${pressed('privileged')}` }),
      ];
      _ACC_FIND_KEYS.forEach((k) => {
        const v = c[k] || 0;
        // 휴면은 로그인 기록이 있는 계정만 판정한다 — 기록 없는 계정 수를 같이 적는다(0건을 "휴면 없음"으로 읽지 않게)
        const sub = (k === 'dormant' && s.dormant_undetermined) ? `${tt('dash.acc.dormant_undet', '판정 불가')} ${s.dormant_undetermined}` : undefined;
        items.push(U.kpi({ label: _accFindLabel(k), value: v, tone: v ? tone[k] : '', icon: U.statusMeta('account', k).icon, sub,
          attrs: `data-acc-filter="${k}"${pressed(k)}` }));
      });
      return items;
    }
    function _renderAccKpis() {
      const U = MoriUI;
      const box = _accEl('acc_kpis');
      if (box) {
        const focused = box.contains(document.activeElement) ? document.activeElement.getAttribute('data-acc-filter') : null;
        const pending = _accPending;                         // 서버 값(/accounts/approvals 의 pending)
        box.innerHTML = _accKpiItems(true).join('')
          + U.kpi({ label: tt('dash.acc.req.pending_title', '승인 대기 요청'), value: pending, tone: pending > 0 ? 'warning' : '', title: _metricTip('account_approvals_pending'),
            icon: 'status_clock', attrs: 'data-acc-goto="approvals"' });
        if (focused !== null) box.querySelector(`[data-acc-filter="${focused}"]`)?.focus();
      }
      // 대시보드 홈 요약(#acc_gov_dash_section, screens/dashboard.py) — 틀은 그대로, 타일만 공용 KPI. 누르면 계정 탭으로 가서 거름.
      const sumEl = _accEl('acc_summary');
      const s = _accData.summary || {};
      if (sumEl) sumEl.textContent = `${tt('dash.acc.hosts','호스트')} ${s.hosts||0} · ${tt('dash.acc.accounts','계정')} ${s.accounts||0} · ${tt('dash.acc.priv','특권')} ${s.privileged||0} · ${tt('dash.acc.dir','디렉터리')} ${s.directory||0}`;
      const cardsEl = _accEl('acc_finding_cards');
      if (cardsEl) cardsEl.innerHTML = _accKpiItems(false).slice(2).join('');
    }
    function _accApplyFilter(k) {
      const sel = _accEl('acc_filter_finding');
      if (sel) sel.value = k;
      switchAccSubTab('list');
      renderAccounts();
      _renderAccKpis();
    }

    async function loadAccountsGov() {
      const tableEl = _accEl('acc_table');
      if (!tableEl) return;
      const U = MoriUI;
      _accInitChrome();
      _accSyncTabs();
      if (!_accLoadedOnce) tableEl.innerHTML = U.loading(4);
      try {
        const [ovRes, apRes] = await Promise.all([fetch('/accounts/overview'), fetch('/accounts/approvals')]);
        if (!ovRes.ok) throw new Error('HTTP ' + ovRes.status);
        _accData = await ovRes.json();
        const ap = apRes.ok ? await apRes.json() : {};
        _accApprovals = ap.approvals || []; _accPending = ap.pending ?? '–';
        _accLoadedOnce = true;
        _renderAccKpis();
        renderAccounts(); renderAccApprovals(); renderAccIpList(); loadAccessTrail();
      } catch (e) {
        _accLoadedOnce = false;
        delete _accGrids.accounts;
        U.errorInto(tableEl, e.message, loadAccountsGov);
      }
    }
    window.loadAccountsGov = loadAccountsGov;
    // 언어 전환 — 받아 둔 값으로 다시 그리기만 (받은 적이 없으면 받는다)
    function _accLangChange() {
      if (!_accLoadedOnce) { loadAccountsGov(); return; }
      _accInitChrome();
      _renderAccKpis();
      renderAccounts(); renderAccApprovals(); renderAccIpList(); _renderAccessTrail();
    }

    // 접속 발자취 — 최근 접속기록 미리보기(전체는 Loki). Loki 미설정 시 안내 + Grafana 링크.
    const _TRAIL_EV_FALLBACK = { login: '로그인', sudo: 'sudo', session_opened: '세션 시작', session_closed: '세션 종료' };
    function _trailColumns() {
      const U = MoriUI;
      return [
        { key: 'time', label: tt('dash.acc.trail_time','시각'), sortable: true, cls: 'nowrap muted', render: (e) => escapeHtml(e.time || '-') },
        { key: 'user', label: tt('dash.acc.trail_user','계정'), sortable: true, cls: 'mono', render: (e) => escapeHtml(e.user || '-') },
        { key: 'event', label: tt('dash.acc.trail_event','유형'), sortable: true,
          render: (e) => U.chip(tt('dash.acc.ev.' + e.event, _TRAIL_EV_FALLBACK[e.event] || e.event || '-'))
            + (e.detail ? `<span class="sub clip" title="${escapeHtml(e.detail)}">${escapeHtml(e.detail)}</span>` : '') },
        { key: 'host', label: tt('dash.acc.trail_host','호스트'), sortable: true, render: (e) => escapeHtml(e.host || '-') },
        { key: 'source_ip', label: tt('dash.acc.trail_ip','출발 IP'), sortable: true, cls: 'mono', render: (e) => escapeHtml(e.source_ip || '-') },
        { key: 'result', label: tt('dash.acc.trail_result','결과'), sortable: true,
          render: (e) => (e.result === 'success' || e.result === 'fail') ? U.statusBadge('access', e.result, { small: true }) : '<span class="muted">-</span>' },
      ];
    }
    let _accTrail = null;                     // 마지막 /accounts/access-trail (언어 전환 때 다시 그리기만)
    async function loadAccessTrail() {
      const el = _accEl('acc_trail'); if (!el) return;
      if (!_accGrids.trail) el.innerHTML = MoriUI.loading(3);
      try {
        const r = await fetch('/accounts/access-trail?limit=30');
        if (!r.ok) throw new Error('HTTP ' + r.status);
        _accTrail = await r.json();
        _renderAccessTrail();
      } catch (e) { _accTrail = null; delete _accGrids.trail; MoriUI.errorInto(el, e.message, loadAccessTrail); }
    }
    function _renderAccessTrail() {
      const el = _accEl('acc_trail'), d = _accTrail; if (!el || !d) return;
      const U = MoriUI;
      const meta = _accEl('acc_trail_meta');
      const gl = _accEl('acc_trail_grafana');
      {
        // 링크는 서버가 준 Grafana 주소 — MoriUI.safeHref 허용 목록(http(s) · 같은 사이트 경로 /grafana 등)만. 그 밖에는 링크를 감추고 주소도 지운다
        if (gl) {
          const href = typeof d.grafana_url === 'string' ? MoriUI.safeHref(d.grafana_url) : null;
          if (href) gl.href = href; else gl.removeAttribute('href');
          gl.hidden = !href; gl.classList.toggle('hidden', !href);
        }
        if (!d.available) {
          delete _accGrids.trail;
          if (meta) meta.textContent = '';
          el.innerHTML = U.alert('info', tt('dash.acc.trail_off','Loki 접속기록 미연결 — MORI_LOKI_URL 설정 시 최근 접속이 여기 떠요. 전체 로그는 Loki에서 확인하세요.'),
            { title: tt('dash.acc.trail_off_title', '접속기록이 아직 연결되지 않았어요') });
          return;
        }
        const rows = d.entries || [];
        if (meta) meta.textContent = rows.length ? `${tt('dash.acc.trail_recent','최근')} ${d.shown || rows.length}${tt('dash.acc.trail_count','건 미리보기')}` : '';
        _accTable('trail', el, _trailColumns(), rows, {
          mobile: 'cards', empty: tt('dash.acc.trail_empty','최근 접속기록 없음'), caption: tt('dash.acc.trail_title','접속 발자취 (누가 · 언제 · 어디서)'), pageSize: 10,
        });
      }
    }
    window.loadAccessTrail = loadAccessTrail;

    // 이상 배지 — 공용 상태표(account: leaver 위험 · orphan_priv/unapproved_sudo 주의 · dormant 안내)
    function _accFindBadge(f) {
      const U = MoriUI;
      return U.statusBadge('account', f, { small: true, label: _accFindLabel(f) });
    }
    function _accColumns() {
      const U = MoriUI;
      const dd = _accData.dormant_days || 90;
      return [
        { key: 'host_key', label: tt('dash.acc.col.host','호스트'), sortable: true, render: (a) => `<strong>${escapeHtml(a.host_key)}</strong>`
          + (a.asset_linked === false ? ' ' + MoriUI.statusBadge('collector', 'unknown', { small: true, label: tt('dash.acc.unlinked', '자산 미연결') }) : '')
          + (a.linked_asset ? `<span class="sub">→ ${escapeHtml(a.linked_asset)}</span>` : '') },   // 관리자가 자산에 연결한 수집 호스트
        { key: 'host_type', label: tt('dash.acc.col.type','유형'), sortable: true,
          render: (a) => U.chip(a.host_type === 'pc' ? tt('dash.acc.f.pc','PC') : tt('dash.acc.f.server','서버')) },
        { key: 'username', label: tt('dash.acc.col.user','계정'), sortable: true,
          render: (a) => `<span class="mono">${escapeHtml(a.username)}</span>`
            + (a.disabled ? `<span class="sub">${escapeHtml(tt('dash.acc.disabled','비활성'))}</span>` : '') },
        { key: 'is_privileged', label: tt('dash.acc.col.priv','특권'), sortable: true, value: (a) => (a.is_privileged ? (a.is_sudo ? 2 : 1) : 0),
          render: (a) => a.is_privileged ? U.chip(a.is_sudo ? 'sudo' : tt('dash.acc.priv_chip', '특권')) : '<span class="muted">-</span>' },
        { key: 'in_directory', label: tt('dash.acc.col.dir','디렉터리'), sortable: true, value: (a) => (a.in_directory ? 1 : 0),
          render: (a) => a.in_directory ? escapeHtml(tt('dash.acc.dir_yes','등록')) : `<span class="muted">${escapeHtml(tt('dash.acc.dir_no','미등록'))}</span>` },
        { key: 'login_age_days', label: tt('dash.acc.col.login','최근 로그인'), sortable: true, num: true,
          render: (a) => a.login_age_days != null
            ? `<span${a.login_age_days > dd ? '' : ' class="muted"'}>${escapeHtml(U.t('dash.acc.days_ago', '{n}일 전', { n: a.login_age_days }))}</span>`
            : `<span class="muted">${escapeHtml(a.last_login ? '-' : tt('dash.acc.never','기록 없음'))}</span>` },
        { key: 'findings', label: tt('dash.acc.col.find','이상'), sortable: true, value: (a) => (a.findings || []).length,
          render: (a) => (a.findings || []).length ? `<span class="ui-chips">${a.findings.map(_accFindBadge).join('')}</span>` : '<span class="muted">-</span>' },
      ];
    }
    function renderAccounts() {
      const tableEl = _accEl('acc_table'); if (!tableEl || !_accLoadedOnce) return;
      const q = (_accEl('acc_search')?.value || '').trim().toLowerCase();
      const ft = _accEl('acc_filter_type')?.value || '';
      const ff = _accEl('acc_filter_finding')?.value || '';
      const all = _accData.accounts || [];
      const rows = all.filter((a) => {
        const f = a.findings || [];
        if (q && !(String(a.username || '').toLowerCase().includes(q) || String(a.host_key || '').toLowerCase().includes(q))) return false;
        if (ft && a.host_type !== ft) return false;
        if (ff === 'flagged' && !f.length) return false;
        if (ff === 'privileged' && !a.is_privileged) return false;
        if (ff && !['flagged', 'privileged'].includes(ff) && !f.includes(ff)) return false;
        return true;
      });
      const cnt = _accEl('acc_count');
      if (cnt) cnt.textContent = rows.length === all.length ? (all.length ? `${all.length}` : '') : `${rows.length} / ${all.length}`;
      if (!all.length) {          // 수집 전 — 무엇을 해야 하는지 알려 준다
        _accEmptyNext(tableEl, 'accounts', tt('dash.acc.none_collected', '아직 수집된 계정이 없어요. 관리 콘솔 › 권한 관리 › 계정 수집을 켜고 Fleet(osquery) 또는 수집 스크립트로 보내면 여기에 나타나요.'), _accCollectHint());
        return;
      }
      _accTable('accounts', tableEl, _accColumns(), rows, {
        empty: tt('dash.acc.none','해당 계정이 없습니다. (osquery push 전이거나 필터)'), caption: tt('dash.acc.list_title','계정 목록 (서버 · PC)'),
        rowKey: _accKey, mobile: 'cards', onRowClick: (a) => openAccountDetail(a, _accGrids.accounts && _accGrids.accounts.grid),
      });
    }
    window.renderAccounts = renderAccounts;

    // ── 계정 행 상세 (슬라이드 패널 `account`, 560) — 접근권한 검토는 이상 계정을 하나씩 확인하는 일이라 ↑/↓ 로 넘겨 본다.
    //    읽기 전용(받아 둔 /accounts 행 그대로 — 새 요청 없음). [호스트 상세] 는 같은 자리의 host 패널로 바꿔 연다
    const _accKey = (a) => `${a.host_key}|${a.username}`;
    function openAccountDetail(a, grid) {
      const U = MoriUI;
      U.panel.define('account', { titleKey: 'dash.acc.detail_title', title: '계정 상세', width: '560', dock: false,
        content: '<div id="acc_detail_body"></div>',
        foot: `<button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">${escapeHtml(tt('ui.close', '닫기'))}</button>` });
      const body = document.getElementById('acc_detail_body');
      if (!body || !a) return;
      const dd = _accData.dormant_days || 90;
      const row = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;
      const finds = a.findings || [];
      const hostKnown = !!_hostFromCache(a.host_key);
      body.innerHTML = `<dl class="ui-desc">`
        + row(tt('dash.acc.col.host', '호스트'), `<strong>${escapeHtml(a.host_key)}</strong> ${U.chip(a.host_type === 'pc' ? tt('dash.acc.f.pc', 'PC') : tt('dash.acc.f.server', '서버'))}`)
        + row(tt('dash.acc.col.user', '계정'), `<span class="mono">${escapeHtml(a.username)}</span>${a.disabled ? ' ' + U.chip(tt('dash.acc.disabled', '비활성')) : ''}`)
        + row(tt('dash.acc.col.priv', '특권'), a.is_privileged ? U.chip(a.is_sudo ? 'sudo' : tt('dash.acc.priv_chip', '특권')) : '-')
        + row(tt('dash.acc.col.dir', '디렉터리'), escapeHtml(a.in_directory ? tt('dash.acc.dir_yes', '등록') : tt('dash.acc.dir_no', '미등록')))
        + row(tt('dash.acc.col.login', '최근 로그인'), a.login_age_days != null
          ? escapeHtml(U.t('dash.acc.days_ago', '{n}일 전', { n: a.login_age_days })) + (a.last_login ? ` <span class="muted">(${escapeHtml(formatTime(a.last_login))})</span>` : '')
          : escapeHtml(tt('dash.acc.never', '기록 없음')))
        + `</dl>`
        + `<div class="m-section"><h3>${escapeHtml(tt('dash.acc.col.find', '이상'))}</h3>`
        + (finds.length ? `<ul class="acc-find-list">${finds.map((f) => `<li>${_accFindBadge(f)}<span>${escapeHtml(tt('dash.acc.find_desc.' + f, ''))}</span></li>`).join('')}</ul>`
          : U.empty(tt('dash.acc.no_finding', '이상 없음'), { icon: 'check' }))
        + (a.login_age_days != null && a.login_age_days > dd ? `<p class="hint">${escapeHtml(U.t('dash.acc.dormant_hint', '{n}일 넘게 로그인하지 않았어요.', { n: dd }))}</p>` : '')
        + `</div>`
        + (hostKnown ? `<div class="m-inline-actions"><button type="button" class="ui-btn" data-acc-host="${escapeHtml(a.host_key)}">${escapeHtml(tt('dash.acc.open_host', '호스트 상세'))}</button></div>` : '');
      body.onclick = (e) => { const h = e.target.closest('[data-acc-host]'); if (h) openHostDetail(h.getAttribute('data-acc-host')); };
      _panelShow('account', Object.assign({ title: `${a.username}@${a.host_key}` }, grid ? { grid } : {}));
    }

    // ── 승인 대장 — 대기 요청이 위, 승인된 항목이 아래. 단추는 data- 속성 + 위임(아래 리스너) ──
    function _apprColumns() {
      const U = MoriUI;
      const btn = (act, id, label, cls) => `<button type="button" class="ui-btn sm ${cls}" data-appr-act="${act}" data-appr-id="${escapeHtml(id)}">${escapeHtml(label)}</button>`;
      return [
        { key: 'username', label: tt('dash.acc.col.user','계정'), sortable: true,
          render: (a) => `<span class="mono">${escapeHtml(a.username)}</span>`
            + (a.requested_by ? `<span class="sub">${escapeHtml(tt('dash.acc.req.by','요청'))}: ${escapeHtml(a.requested_by)}</span>` : '') },
        { key: 'kind', label: tt('dash.acc.col.kind','종류'), sortable: true, render: (a) => U.chip(a.kind ? tt('dash.acc.kind.' + a.kind, a.kind) : '-') },   // account/sudo 원문 대신 번역
        { key: 'host_key', label: tt('dash.acc.col.scope','범위'), sortable: true, value: (a) => (a.scope === 'host' ? a.host_key : ''),
          render: (a) => a.scope === 'host' ? escapeHtml(a.host_key || '-') : `<span class="muted">${escapeHtml(tt('dash.acc.global','전역'))}</span>` },
        { key: 'reason', label: tt('dash.acc.col.reason','사유'), sortable: true,
          render: (a) => a.reason ? `<span class="clip" title="${escapeHtml(a.reason)}">${escapeHtml(a.reason)}</span>` : '<span class="muted">-</span>' },
        { key: 'status', label: tt('dash.dyn.lbl.status','상태'), sortable: true, value: (a) => (a.status === 'pending' ? 0 : 1),
          render: (a) => U.statusBadge('approval', a.status || 'approved', { small: true })
            + (a.approver ? `<span class="sub">${escapeHtml(tt('dash.acc.col.approver','승인자'))}: ${escapeHtml(a.approver)}</span>` : '') },
        { key: '_act', label: tt('dash.acc.col.actions','작업'), cls: 'nowrap', render: (a) => a.status === 'pending'
            ? btn('approve', a.id, tt('dash.acc.req.approve','승인'), 'primary') + ' ' + btn('reject', a.id, tt('dash.acc.req.reject','거절'), 'ghost danger-text')
            : btn('delete', a.id, tt('dash.acc.appr_del','삭제'), 'ghost danger-text') },
      ];
    }
    function renderAccApprovals() {
      const el = _accEl('acc_approvals'); if (!el) return;
      const rows = _accApprovals.slice().sort((a, b) => (a.status === 'pending' ? 0 : 1) - (b.status === 'pending' ? 0 : 1));
      if (!rows.length) {
        _accEmptyNext(el, 'approvals', tt('dash.acc.appr_none_next', '등록된 승인이 없어요. 위 입력줄로 허용 계정 · sudo 를 등록하거나, 자산 현황의 서버 상세에서 들어온 승인 요청을 여기서 승인하세요.'));
        return;
      }
      _accTable('approvals', el, _apprColumns(), rows, {
        empty: tt('dash.acc.appr_none','등록된 승인이 없습니다.'), caption: tt('dash.acc.approve_title','승인 대장 (허용 계정 · sudo)'),
      });
    }
    function _accApprById(id) { return _accApprovals.find((a) => a.id === id) || {}; }
    // 쓰기 실패 메시지 — 서버 detail 이 있으면 그대로(글자로만 그림)

    async function _loadHostPrivReq(hostname) {
      const el = document.getElementById('host_detail_privreq'); if (!el) return;
      const U = MoriUI;
      try {
        const r = await fetch(`/accounts/host/${encodeURIComponent(hostname)}/privileged`);
        if (!r.ok) { el.innerHTML = ''; return; }
        const d = await r.json();
        if (!d.count) { el.innerHTML = ''; return; }
        // 승인 요청 단추 — 값은 data- 속성(escape), 실행은 위임. 예전 onclick 안 문자열 끼워 넣기 제거.
        const rows = d.privileged.map((a) => {
          const action = (a.approval_status === 'none')
            ? `<button type="button" class="ui-btn sm primary" data-privreq-user="${escapeHtml(a.username)}" data-privreq-kind="${a.is_sudo ? 'sudo' : 'account'}">${escapeHtml(tt('dash.acc.req.btn','승인 요청'))}</button>`
            : (U.statusBadge('approval', a.approval_status, { small: true }));
          return `<li class="acc-privreq-row"><span class="mono">${escapeHtml(a.username)}</span> ${U.chip(a.is_sudo ? 'sudo' : tt('dash.acc.priv_chip', '특권'))}<span class="acc-privreq-act">${action}</span></li>`;
        }).join('');
        el.innerHTML = `<h3 class="acc-privreq-title">${escapeHtml(tt('dash.acc.req.title','특권/sudo 계정 승인 요청'))}</h3>
          <p class="acc-privreq-sub">${escapeHtml(tt('dash.acc.req.sub','미승인 특권 계정은 승인 요청하면 admin·보안이 검토합니다.'))}</p><div class="acc-privreq-notice" aria-live="polite"></div><ul class="acc-privreq">${rows}</ul>`;
        el.onclick = (e) => {      // 모달을 열 때마다 새 칸이라 속성 대입(중복 리스너 없음)
          const b = e.target.closest('[data-privreq-user]'); if (!b) return;
          requestAccApproval(hostname, b.getAttribute('data-privreq-user'), b.getAttribute('data-privreq-kind'));
        };
      } catch (e) { el.innerHTML = ''; }
    }
    // 승인 요청 — prompt() 대신 MoriUI.modal 사유 입력, 결과는 alert() 대신 칸 안 알림 띠
    async function requestAccApproval(hostKey, username, kind) {
      const U = MoriUI;
      const body = `<p class="hint">${escapeHtml(U.t('dash.acc.req.target', '{host} · {user} ({kind})', { host: hostKey, user: username, kind }))}</p>`
        + `<div class="field"><label for="acc_req_reason">${escapeHtml(tt('dash.acc.col.reason','사유'))}</label>`
        + `<textarea id="acc_req_reason" rows="3" placeholder="${escapeHtml(tt('dash.acc.req.reason_prompt','승인 요청 사유를 입력하세요 (예: 배포 자동화 계정)'))}"></textarea></div>`;
      const reason = await U.modal({ title: tt('dash.acc.req.btn','승인 요청'), body,
        actions: [{ label: tt('ui.cancel','취소'), kind: 'ghost', value: null },
                  { label: tt('dash.acc.req.btn','승인 요청'), kind: 'primary', value: (dlg) => dlg.querySelector('#acc_req_reason').value.trim() }] });
      if (reason == null) return;
      const show = (tone, text) => { const n = document.querySelector('#host_detail_privreq .acc-privreq-notice'); if (n) n.innerHTML = U.alert(tone, text); };
      try {
        const res = await fetch('/accounts/approval-requests', { method:'POST', headers:{'Content-Type':'application/json'},
          body: JSON.stringify({ host_key: hostKey, username, kind, reason: reason || '' }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        await _loadHostPrivReq(hostKey);
        if (_canViewAccounts()) loadAccountsGov();
        show('success', tt('dash.acc.req.done','승인 요청을 보냈습니다. admin·보안 검토 후 반영됩니다.'));
      } catch (e) { show('danger', tt('dash.dyn.error_prefix','오류: ') + (e.message || e)); }
    }
    async function approveAccRequest(id) {
      try {
        const r = await fetch('/accounts/approvals/' + encodeURIComponent(id) + '/approve', { method:'POST' });
        if (!r.ok) throw await MoriUI.httpError(r);
        _accNotice('success', tt('dash.acc.req.approved_done', '승인했어요. 이 계정은 이제 이상으로 잡히지 않아요.'));
        await loadAccountsGov();
      } catch (e) { _accNotice('danger', tt('dash.dyn.error_prefix','오류: ') + (e.message || e)); }
    }
    async function rejectAccRequest(id) {
      const U = MoriUI;
      const a = _accApprById(id);
      const ok = await U.confirm({ danger: true, title: tt('dash.acc.req.reject_title', '승인 요청 거절'),
        body: tt('dash.acc.req.reject_confirm','이 승인 요청을 거절할까요?') + (a.username ? ` (${a.username} · ${a.kind || ''})` : ''),
        okLabel: tt('dash.acc.req.reject','거절') });
      if (!ok) return;
      try {
        const r = await fetch('/accounts/approvals/' + encodeURIComponent(id) + '/reject', { method:'POST' });
        if (!r.ok) throw await MoriUI.httpError(r);
        _accNotice('', '');
        await loadAccountsGov();
      } catch (e) { _accNotice('danger', tt('dash.dyn.error_prefix','오류: ') + (e.message || e)); }
    }
    async function addAccApproval() {
      const g = _accEl;
      const userEl = g('acc_appr_user');
      const username = (userEl?.value || '').trim();
      if (!username) { _accNotice('warning', tt('dash.acc.appr_need_user', '계정 이름(username)을 입력하세요.')); userEl?.focus(); return; }
      const host = g('acc_appr_host').value.trim();
      const body = { username, kind: g('acc_appr_kind').value, reason: g('acc_appr_reason').value.trim() };
      if (host) { body.scope = 'host'; body.host_key = host; }
      const btn = g('acc_appr_add');
      if (btn) btn.disabled = true;
      try {
        const res = await fetch('/accounts/approvals', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        ['acc_appr_user','acc_appr_host','acc_appr_reason'].forEach((i) => { g(i).value = ''; });
        _accNotice('success', tt('dash.acc.appr_added', '승인 대장에 등록했어요.'));
        await loadAccountsGov();
      } catch (e) { _accNotice('danger', tt('dash.dyn.error_prefix','오류: ') + (e.message || e)); }
      finally { if (btn) btn.disabled = false; }
    }
    // 삭제 — 지우면 그 계정이 다시 이상으로 잡히므로 위험 확인을 한 번 받는다
    async function deleteAccApproval(id) {
      const U = MoriUI;
      const a = _accApprById(id);
      const ok = await U.confirm({ danger: true, title: tt('dash.acc.appr_del_title', '승인 삭제'),
        body: U.t('dash.acc.appr_del_confirm', "'{user}' 승인을 삭제할까요? 이 계정은 다시 이상으로 잡혀요.", { user: a.username || id }),
        okLabel: tt('dash.acc.appr_del','삭제') });
      if (!ok) return;
      try {
        const res = await fetch('/accounts/approvals/' + encodeURIComponent(id), { method:'DELETE' });
        if (!res.ok) throw await MoriUI.httpError(res);
        _accNotice('', '');
        await loadAccountsGov();
      } catch (e) { _accNotice('danger', tt('dash.dyn.error_prefix','오류: ') + (e.message || e)); }
    }

    function _ipFiltered() {
      const q = (_accEl('ip_search')?.value || '').trim().toLowerCase();
      const tm = _accEl('ip_filter_team')?.value || '';
      const cat = _accEl('ip_filter_cat')?.value || '';
      return (_accData.ip_list || []).filter((h) => {
        if (q && !(String(h.hostname || '').toLowerCase().includes(q) || String(h.primary_ip || '').toLowerCase().includes(q))) return false;
        if (tm && (h.team || '') !== tm) return false;
        if (cat && (h.category || '') !== cat) return false;
        return true;
      });
    }
    function _ipColumns() {
      const U = MoriUI;
      return [
        { key: 'hostname', label: tt('dash.dyn.lbl.hostname','호스트명'), sortable: true, render: (h) => `<strong>${escapeHtml(h.hostname || '-')}</strong>` },
        { key: 'primary_ip', label: tt('dash.acc.ip_col_ip','IP'), sortable: true, cls: 'mono', render: (h) => escapeHtml(h.primary_ip || '-') },
        { key: 'team', label: tt('dash.acc.ip_col_team','팀'), sortable: true, render: (h) => h.team ? U.chip(h.team) : '<span class="muted">-</span>' },
        { key: 'category', label: tt('dash.acc.ip_col_cat','용도'), sortable: true, render: (h) => h.category ? U.chip(h.category) : '<span class="muted">-</span>' },
        { key: 'status', label: tt('dash.dyn.lbl.status','상태'), sortable: true,
          render: (h) => U.statusBadge('host', ['online', 'offline', 'stale'].includes(h.status) ? h.status : 'unknown', { small: true }) },
      ];
    }
    function renderAccIpList() {
      const el = _accEl('acc_ip_list'); if (!el) return;
      const all = _accData.ip_list || [];
      // 팀/용도 옵션 채우기(고른 값 유지)
      const fillSel = (id, vals) => { const s = _accEl(id); if (!s) return; const cur = s.value; while (s.options.length > 1) s.remove(1); [...new Set(vals.filter(Boolean))].sort((a, b) => String(a).localeCompare(String(b), 'ko')).forEach((v) => { const o = document.createElement('option'); o.value = v; o.textContent = v; s.appendChild(o); }); if (cur) s.value = cur; };
      fillSel('ip_filter_team', all.map((h) => h.team));
      fillSel('ip_filter_cat', all.map((h) => h.category));
      const rows = _ipFiltered();
      const cnt = _accEl('ip_count'); if (cnt) cnt.textContent = all.length ? `${rows.length} / ${all.length}` : '';
      if (!all.length) { _accEmptyNext(el, 'ip', tt('dash.acc.ip_none_next', '등록된 호스트가 없어요. 자산 현황에서 호스트가 수집되면 여기에 IP 가 보여요.')); return; }
      _accTable('ip', el, _ipColumns(), rows, { mobile: 'cards', empty: tt('dash.acc.ip_none','호스트 없음'), caption: tt('dash.acc.ip_title','IP 리스트') });
    }

    // ── 화면 리스너 — 블록에서 한 번만 붙인다 (다시 그려도 남음). 인라인 onclick/oninput 대신. ──
    (function _accBind() {
      const on = (id, ev, fn) => _accEl(id)?.addEventListener(ev, fn);
      on('acc_search', 'input', () => renderAccounts());
      on('acc_filter_type', 'change', () => renderAccounts());
      on('acc_filter_finding', 'change', () => { renderAccounts(); _renderAccKpis(); });
      on('ip_search', 'input', () => renderAccIpList());
      on('ip_filter_team', 'change', () => renderAccIpList());
      on('ip_filter_cat', 'change', () => renderAccIpList());
      on('acc_ip_csv_btn', 'click', () => exportIpCsv());
      on('acc_trail_reload', 'click', () => loadAccessTrail());
      on('acc_appr_form', 'submit', (e) => { e.preventDefault(); addAccApproval(); });
      on('acc_kpis', 'click', (e) => {
        const g = e.target.closest('[data-acc-goto]');
        if (g) { switchAccSubTab(g.getAttribute('data-acc-goto')); _accEl('acc_tab_' + g.getAttribute('data-acc-goto'))?.focus(); return; }
        const b = e.target.closest('[data-acc-filter]'); if (!b) return;
        const k = b.getAttribute('data-acc-filter');
        const cur = _accEl('acc_filter_finding')?.value || '';
        _accApplyFilter(cur === k ? '' : k);          // 같은 것을 다시 누르면 거르기 해제
      });
      // 대시보드 홈 요약 타일 → 계정 탭으로 가서 그 이상만
      on('acc_finding_cards', 'click', (e) => {
        const b = e.target.closest('[data-acc-filter]'); if (!b) return;
        const sel = _accEl('acc_filter_finding'); if (sel) sel.value = b.getAttribute('data-acc-filter');
        switchAccSubTab('list');
        switchTab('accounts');
      });
      on('acc_approvals', 'click', (e) => {
        const b = e.target.closest('[data-appr-act]'); if (!b) return;
        const id = b.getAttribute('data-appr-id'), act = b.getAttribute('data-appr-act');
        if (act === 'approve') approveAccRequest(id); else if (act === 'reject') rejectAccRequest(id); else if (act === 'delete') deleteAccApproval(id);
      });
    })();
    /* CSV 미리보기 본문 (M10) — 위 50행만(D9), 쪽 넘김 · 정렬 없음 → MoriUI.table 대신 고정 머리 표. 칸은 전부 escape.
       openReportPreview(심사 준비)도 이 함수를 쓴다. */
    function _renderCsvPreviewBody(bodyEl, text) {
      const U = MoriUI;
      const rows = _parseSimpleCsv((text || '').replace(/^﻿/, ''));
      if (rows.length === 0) {
        if (U) bodyEl.innerHTML = U.empty(tt('dash.dyn.no_data', '데이터가 없습니다.')); else bodyEl.textContent = tt('dash.dyn.no_data', '데이터가 없습니다.');
        return;
      }
      const headers = rows[0] || [];
      const dataRows = rows.slice(1).filter(r => r.length > 0 && !(r.length === 1 && r[0] === ''));
      const limit = 50;
      const shown = dataRows.slice(0, limit);
      const t = (k, f, v) => (U.t(k, f, v));
      const note = dataRows.length > limit
        ? t('dash.dyn.report_overflow', '… 총 {n}행 중 상위 {limit}행만 표시됩니다. 전체는 CSV 다운로드로 확인하세요.', { n: dataRows.length, limit })
        : t('dash.dyn.report_total_rows', '총 {n}행', { n: dataRows.length });
      // 열이 많은 표(자산 점검 16열 등): 열 수를 적고, 옆으로 넘기라고 알린다. 첫 열은 고정 · 머리글은 줄바꿈(dashboard.css)
      const cols = t('dash.dyn.report_cols', '열 {n}개', { n: headers.length });
      const wide = headers.length > 8 ? ' · ' + t('dash.dyn.report_scroll_hint', '표를 옆으로 넘기면 나머지 열이 보여요') : '';
      const head = '<thead><tr>' + headers.map(h => `<th scope="col">${escapeHtml(h)}</th>`).join('') + '</tr></thead>';
      const body = shown.map(r => '<tr>' + headers.map((_, idx) => `<td title="${escapeHtml(r[idx] || '')}">${escapeHtml(r[idx] || '')}</td>`).join('') + '</tr>').join('');
      bodyEl.innerHTML = `<div class="ui-table-wrap csv-preview-wrap" tabindex="0"><table class="ui-table">${head}<tbody>${body}</tbody></table></div><p class="hint">${escapeHtml(note + ' · ' + cols + wide)}</p>`;
    }

    /* 범용 CSV 미리보기+다운로드 (report_preview_modal 재사용).
       opts:{title, subtitle, filename, url|text, pdfUrl} — 서명 유지(자산 · 계정 · IP · 인시던트 · 심사 준비 6곳이 부른다).
       pdfUrl(선택, 9단계 §0-9): 있으면 [PDF 다운로드] 를 그 주소로 보이고, 없으면 숨긴다. */
    let _csvPreviewObjUrl = null, _csvPreviewSeq = 0;
    function _csvPreviewRevoke() { if (_csvPreviewObjUrl) { try { URL.revokeObjectURL(_csvPreviewObjUrl); } catch (_) { /* 이미 해제 */ } _csvPreviewObjUrl = null; } }
    _dlgInit('report_preview_modal', () => { _csvPreviewRevoke(); ++_csvPreviewSeq; });
    async function openCsvPreview(opts) {
      opts = opts || {};
      const U = MoriUI;
      const modal = document.getElementById('report_preview_modal');
      const bodyEl = document.getElementById('report_preview_body');
      const dlEl = document.getElementById('report_preview_download');
      const dlPdfEl = document.getElementById('report_preview_download_pdf');
      const subEl = document.getElementById('report_preview_subtitle');
      if (!modal || !bodyEl) return;
      const seq = ++_csvPreviewSeq;
      _csvPreviewRevoke();                                   // 앞에서 만든 Blob 주소 — 열 때마다 새던 것
      if (dlPdfEl) {
        if (opts.pdfUrl) dlPdfEl.setAttribute('href', opts.pdfUrl); else dlPdfEl.removeAttribute('href');
        _amShow(dlPdfEl, !!opts.pdfUrl);
      }
      if (subEl) subEl.textContent = opts.subtitle || tt('dash.modal.csv_preview_sub', 'CSV 파일이 아래와 같은 형태로 생성됩니다. (상위 50행 미리보기)');
      if (dlEl) { dlEl.setAttribute('download', opts.filename != null ? opts.filename : 'export.csv'); dlEl.setAttribute('href', opts.url || '#'); }
      if (U) bodyEl.innerHTML = U.loading(4); else bodyEl.textContent = tt('dash.dyn.loading_fetch', '불러오는 중…');
      _dlgOpen('report_preview_modal', { title: opts.title || tt('dash.modal.csv_preview_title', 'CSV 미리보기') });
      try {
        let text = opts.text;
        if (opts.url) {
          // 미리보기도 파일을 받아 가는 요청이라 서버가 원장에 남긴다(EXPORT) — 실제 내려받기와 구분되게 표시를 붙인다
          const res = await fetch(opts.url, { headers: { 'X-MORI-Preview': '1' } });
          if (!res.ok) throw await MoriUI.httpError(res);
          text = await res.text();
        } else if (dlEl) {
          const blob = new Blob(['﻿' + (text || '')], { type: 'text/csv;charset=utf-8' });
          _csvPreviewObjUrl = URL.createObjectURL(blob);
          dlEl.setAttribute('href', _csvPreviewObjUrl);
        }
        if (seq !== _csvPreviewSeq) return;                  // 그 사이 닫았거나 다른 미리보기를 열었다
        _renderCsvPreviewBody(bodyEl, text || '');
      } catch (e) {
        if (seq !== _csvPreviewSeq) return;
        const msg = String(e.message || e);
        if (U) U.errorInto(bodyEl, msg, () => openCsvPreview(opts)); else bodyEl.textContent = msg;
      }
    }
    window.openCsvPreview = openCsvPreview;

    function exportIpCsv() {
      const rows = _ipFiltered();
      const head = ['hostname','ip','team','category','status'];
      const csv = [head.join(',')].concat(rows.map(h => [h.hostname, h.primary_ip||'', h.team||'', h.category||'', h.status||''].map(_csvCell).join(','))).join('\n');   // 수식 시작 글자 무력화(B12) 포함
      openCsvPreview({
          title: tt('dash.modal.ip_csv_preview_title','IP 리스트 CSV 미리보기'),
          filename: `mori-ip-list-${MoriUI.today()}.csv`,
          text: csv,
        });
    }

    /* 범용 CSV 가져오기 (openCsvPreview 와 짝, M11). opts:{title,url,templateUrl,onDone} — 서명 그대로.
       MoriUI.modal 로 그때그때 만든다(예전 _ensureCsvImportModal 의 div 상자 삭제). [가져오기] 는 결과를 모달 안에 보인 채 닫지 않는다. */
    async function openCsvImport(opts) {
      opts = opts || {};
      const U = MoriUI;
      const body = document.createElement('div');
      body.innerHTML = `<p class="hint">${escapeHtml(tt('dash.csvimport.hint', '파일을 선택하거나 CSV 내용을 붙여넣으세요. 첫 줄은 헤더입니다.'))}${opts.templateUrl ? ` <a class="csv-tpl" href="${escapeHtml(opts.templateUrl)}">${escapeHtml(tt('dash.csvimport.template', '양식 다운로드'))}</a>` : ''}</p>
        <div class="field"><label for="csv_import_file">${escapeHtml(tt('dash.csvimport.file', 'CSV 파일'))}</label><input type="file" id="csv_import_file" accept=".csv,text/csv" /></div>
        <div class="field"><label for="csv_import_text">${escapeHtml(tt('dash.csvimport.paste', 'CSV 내용'))}</label><textarea id="csv_import_text" rows="7" class="mono" placeholder="hostname,owner,team,…"></textarea></div>
        <div id="csv_import_result" aria-live="polite"></div>`;
      const fileEl = body.querySelector('#csv_import_file'), textEl = body.querySelector('#csv_import_text'), resEl = body.querySelector('#csv_import_result');
      fileEl.addEventListener('change', () => {                // 파일 → 글상자 (BOM 제거)
        const f = fileEl.files && fileEl.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => { textEl.value = String(reader.result || '').replace(/^﻿/, ''); };
        reader.readAsText(f, 'utf-8');
      });
      let busy = false;
      const run = async (dlg) => {
        if (busy) return;
        const csv = textEl.value;
        if (!csv.trim()) { resEl.innerHTML = U.alert('danger', tt('dash.csvimport.empty', 'CSV 내용이 비어 있습니다.')); return; }   // 요청 없음
        const goBtn = dlg.querySelector('.m-foot [data-act="1"]');
        busy = true;
        if (goBtn) { goBtn.disabled = true; goBtn.setAttribute('aria-busy', 'true'); }
        resEl.innerHTML = U.loading(2);
        try {
          const r = await fetch(opts.url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ csv }) });
          if (!r.ok) throw await MoriUI.httpError(r);
          const d = await r.json().catch(() => null);
          if (!d) throw new Error('HTTP ' + r.status);
          const errs = d.errors || [], warns = d.warnings || [];
          const lines = [escapeHtml(U.t('dash.csvimport.done', '{n}건 가져옴', { n: Number(d.imported) || 0 }))]
            .concat(errs.map((x) => escapeHtml(x)), warns.map((x) => escapeHtml(x)));
          resEl.innerHTML = U.alert((errs.length || warns.length) ? 'warning' : 'success', lines.join('<br>'), { html: true });
          if (opts.onDone) { try { opts.onDone(d); } catch (e) { /* 호출한 쪽의 새로고침 실패는 무시 */ } }
        } catch (e) {
          resEl.innerHTML = U.alert('danger', tt('dash.csvimport.fail', '가져오기 실패: ') + String(e.message || e));
        } finally {
          busy = false;
          if (goBtn) { goBtn.disabled = false; goBtn.removeAttribute('aria-busy'); }
        }
      };
      await U.modal({
        title: opts.title || tt('dash.csvimport.title', 'CSV 가져오기'), body,
        actions: [{ label: tt('ui.close', '닫기'), kind: 'ghost', value: null },
                  { label: tt('dash.csvimport.run', '가져오기'), kind: 'primary', value: (dlg) => { run(dlg); return undefined; } }],   // undefined → 닫지 않는다
      });
    }
    window.openCsvImport = openCsvImport;

    function importAssetOwnersCsv() {
      openCsvImport({
        title: tt('dash.csvimport.assets_title', '자산 담당자 CSV 가져오기'),
        url: '/assets/owners/import',
        templateUrl: '/assets/owners/import-template.csv',
        onDone: () => { try { if (window.loadAssets) window.loadAssets(); } catch (e) {} },
      });
    }
    window.importAssetOwnersCsv = importAssetOwnersCsv;

    /* CSV 칸 하나 — 따옴표로 감싸고("…""…"), 수식으로 읽힐 글자(= + - @ 탭 CR)로 시작하면 앞에 ' (서버 csv_export._defuse 와 같은 규칙, 숫자는 그대로) — B12 */
    // 수식 시작 글자(= + - @ 탭 CR)로 시작하는 칸은 ' 를 붙여 무력화 — 서버(csv_export._defuse)와 같은 규칙.
    // 예외는 둘뿐: 평범한 숫자(-5 · +1,234.5)와, 값 없음 자리표시자("-" 하나 — 예전엔 '- 로 나갔다)
    const _CSV_PLAIN_NUMBER = /^[+-]?\d[\d,]*(\.\d+)?$/;
    function _csvCell(v) {
      let s = String(v == null ? '' : v);
      const t = s.trim();
      if (s && '=+-@\t\r'.includes(s[0]) && !['-', '—', '–'].includes(t) && !_CSV_PLAIN_NUMBER.test(t)) s = "'" + s;
      return '"' + s.replace(/"/g, '""') + '"';
    }

    /* 증적 출처 태그(CODE · API · POLICY · RULE · AI · HUMAN) — 분류라 칩(색 없음, 9단계 §0-7). 뜻은 title(dash.prov.<TAG>) */
    function provenanceBadges(tags) {
      if (!tags || !tags.length) return '';
      return ' ' + tags.map((t) => `<span class="ui-chip" title="${escapeHtml(tt('dash.prov.' + t, t))}"><b>${escapeHtml(t)}</b></span>`).join(' ');
    }
    window.provenanceBadges = provenanceBadges;

    /* 스캔 간 변경 비교(#3) — 신규/제거 findings + 변경 원인(코드/룰셋/AI) + 비결정성 경고.
       Phase B: 읽기 전용 긴 내용이라 오른쪽 슬라이드 패널 `diff`(70%). 제목은 글자로만 넣는다(panel.title = textContent). */
    async function showScanDiff(repo) {
      const U = MoriUI;
      U.panel.define('diff', { titleKey: 'dash.ctl.diff_title', title: '스캔 변경 비교', width: '70%', dock: false,
        foot: `<button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">${escapeHtml(tt('ui.close', '닫기'))}</button>` });
      const body = U.panel.body('diff');
      body.innerHTML = U.loading(3);
      _panelShow('diff', { title: `${tt('dash.ctl.diff_title', '스캔 변경 비교')} — ${repo}` });
      const load = async () => {
        body.innerHTML = U.loading(3);
        try {
          const r = await fetch('/controls/code-review/scan-diff?repo=' + encodeURIComponent(repo));
          if (!r.ok) throw await MoriUI.httpError(r);
          const d = await r.json();
          if (!d.ok) { body.innerHTML = U.alert('info', tt('dash.ctl.diff_need2', '비교하려면 이 레포의 스캔이 2개 이상 필요해요.')); return; }
          const causeMap = { code: tt('dash.ctl.diff_cause_code', '코드 변경'), ruleset: tt('dash.ctl.diff_cause_ruleset', '룰셋 변경'), ai: tt('dash.ctl.diff_cause_ai', 'AI·도구 변경') };
          const causes = (d.causes || []).map(c => causeMap[c] || c).join(', ') || tt('dash.ctl.diff_same_input', '동일 입력');
          const cm = (x) => escapeHtml(String((x && x.commit) || '?').slice(0, 8));   // 자른 뒤 escape (엔티티가 잘려 깨지지 않게)
          const tool = (x) => escapeHtml((x && x.tool) || '');
          const df = d.diff || {};
          const row = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;
          body.innerHTML = `<dl class="ui-desc">
            ${row(`${tt('dash.ctl.diff_prev', '이전')} → ${tt('dash.ctl.diff_cur', '현재')}`, `<span class="mono">${cm(d.prev)}</span> (${tool(d.prev)}) → <span class="mono">${cm(d.cur)}</span> (${tool(d.cur)})`)}
            ${row(tt('dash.ctl.diff_new', '신규'), `<b>${Number(df.new_count) || 0}</b>`)}
            ${row(tt('dash.ctl.diff_removed', '제거'), `<b>${Number(df.removed_count) || 0}</b>`)}
            ${row(tt('dash.ctl.diff_unchanged', '유지'), escapeHtml(String(Number(df.unchanged_count) || 0)))}
            ${row('Δ', escapeHtml(String(d.count_delta ?? 0)))}
            ${row(tt('dash.ctl.diff_cause', '변경 원인'), `<b>${escapeHtml(causes)}</b>`)}
          </dl>` + (d.nondeterministic ? U.alert('danger', tt('dash.ctl.diff_nondet', '입력이 같은데 결과가 달라요 — 비결정성(스캐너 확인 필요)')) : '')
            + U.alert('info', tt('dash.ctl.diff_basis', '읽는 법: 스캔 한 번 = 한 줄. 작업 큐 ‘미조치 코드 보안 리뷰’는 레포별 최신 스캔에 있는 높음 이상만 세요. 이전 스캔에만 있던 건은 ‘새 스캔으로 대체됨’으로 바뀌어 건수에서 빠져요(조치 완료가 아니라 최신 스캔에 안 나왔다는 뜻). 다시 나오면 미확인으로 돌아와요.'))
            + (d.exact === false ? U.alert('warning', tt('dash.ctl.diff_inexact', '이전 스캔은 finding 목록을 기록하기 전 것이라 신규·유지 건수가 정확하지 않을 수 있어요(Δ 는 정확). 다음 스캔부터 정확해요.')) : '');
        } catch (e) { U.errorInto(body, String(e.message || e), load); }
      };
      load();
    }
    // 오늘의 작업 큐 (#redesign-georu 6단계) — 건수 타일 8개(합계는 그중 6개 — 서버 tiles[].in_total). 0건은 톤 · 아이콘 없음, 못 가는 탭은 눌러지지 않는 <div>
    const _GAP_TILES = [   // [키, i18n 키, 한국어, 이동, 톤(건수 > 0 일 때)]
      ['vuln_pending', 'dash.gap.vuln', '조치 안 된 Critical/High', 'compliance', 'danger'],
      ['exceptions_expiring', 'dash.gap.exc', '예외 만료 D-7 이내', 'assets', 'warning'],
      ['untriaged_alerts', 'dash.gap.alert', '미확인 경보 (높음 이상 · 7일 + 열린 문제)', 'triage', 'warning'],
      ['code_review_pending', 'dash.gap.code_review', '미조치 코드 보안 리뷰 (높음 이상)', 'compliance', 'warning'],   // 트리아지 비노출 — 심사 준비 › 코드 리뷰(B6)
      ['overdue', 'dash.gap.overdue', '조치 기한 초과', 'compliance', 'danger'],
      ['unmapped_assets', 'dash.gap.unmapped', '미매핑 자산 (자산 대사)', 'assets', 'warning'],
      ['access_uncovered', 'dash.gap.access', '접속기록 미수집 서버', 'accounts', 'danger'],
      ['control_pending', 'dash.gap.control', '미조치 통제', 'compliance', 'warning'],
    ];
    async function loadEvidenceGaps(force) {
      const box = document.getElementById('evidence_gap_box');
      if (!box) return;
      const U = MoriUI;
      if (!box.firstChild) box.innerHTML = U.loading(2);
      const data = await _fetchGaps(force === true);                 // 상태 띠와 같은 응답 (B10 · B11)
      if (!data) { U.errorInto(box, tt('dash.gap.err', '증적 공백을 불러오지 못했습니다.'), () => loadEvidenceGaps(true)); return; }
      const g = data.gaps || {};
      const outside = new Set((data.tiles || []).filter((x) => x.in_total === false).map((x) => x.key));   // 증적 공백 합계에 안 들어가는 타일(서버 판정)
      const tsEl = document.getElementById('evidence_gap_ts');
      if (tsEl && data.generated_at) tsEl.textContent = tt('dash.gap.updated', '기준 ') + formatTime(data.generated_at);
      box.innerHTML = '<div class="ui-kpis sm">' + _GAP_TILES.map(([k, key, ko, tab, tone]) => {
        const n = Number(g[k] || 0);
        // 미확인 경보 타일은 높음 이상 · 7일 + 열린 문제만 센다 — 트리아지 화면의 전체 미확인 수를 부제로(B9)
        const sub = (k === 'untriaged_alerts' && typeof data.untriaged_alerts_all === 'number')
          ? U.t('dash.gap.alert_all', '전체 미확인 {n}건', { n: data.untriaged_alerts_all }) : '';
        const label = tt(key, ko) + (outside.has(k) ? ' ' + tt('dash.gap.not_in_total', '(합계 제외)') : '');
        return U.kpi({ label, value: n, sub, tone: n > 0 ? tone : '', icon: n > 0 ? (tone === 'danger' ? 'status_error' : 'status_warning') : '', attrs: _gotoAttr(tab) });
      }).join('') + '</div>';
    }
    window.loadEvidenceGaps = loadEvidenceGaps;
    function _tabOrderKey() { return 'mori_tab_order_' + (((document.getElementById('ui_user_badge')||{}).textContent || 'anon').trim() || 'anon'); }
    function _saveTabOrder() {
      const nav = document.getElementById('main_tabs_nav');
      if (!nav) return;
      const order = [...nav.querySelectorAll('button[data-tab]')].map(b => b.dataset.tab);
      try { localStorage.setItem(_tabOrderKey(), JSON.stringify(order)); } catch (e) {}
    }
    function _applyTabOrder() {
      const nav = document.getElementById('main_tabs_nav');
      if (!nav) return;
      let order = null;
      try { order = JSON.parse(localStorage.getItem(_tabOrderKey()) || 'null'); } catch (e) {}
      if (!Array.isArray(order)) return;
      // 저장된 순서대로 재배치. 목록에 없는(새로 추가된) 탭은 뒤에 그대로 남음.
      order.forEach(tab => {
        const btn = nav.querySelector(`button[data-tab="${tab}"]`);
        if (btn) nav.appendChild(btn);
      });
    }
    function _initTabReorder() {
      const nav = document.getElementById('main_tabs_nav');
      if (!nav || nav._reorderInit) return;
      nav._reorderInit = true;
      let dragEl = null;
      nav.querySelectorAll('button[data-tab]').forEach(btn => {
        btn.setAttribute('draggable', 'true');
        btn.style.cursor = 'grab';
      });
      nav.addEventListener('dragstart', e => {
        const b = e.target.closest('button[data-tab]');
        if (!b) return;
        dragEl = b; b.style.opacity = '0.4';
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
      });
      nav.addEventListener('dragend', () => {
        if (dragEl) dragEl.style.opacity = '';
        dragEl = null;
        _saveTabOrder();
      });
      nav.addEventListener('dragover', e => {
        if (!dragEl) return;
        e.preventDefault();
        const target = e.target.closest('button[data-tab]');
        if (!target || target === dragEl) return;
        const rect = target.getBoundingClientRect();
        // 왼쪽 세로 메뉴(앱 셸)면 위/아래, 가로 탭이면 왼/오른쪽 절반으로 판단
        const vertical = getComputedStyle(nav).flexDirection === 'column';
        const before = vertical ? (e.clientY - rect.top) < rect.height / 2 : (e.clientX - rect.left) < rect.width / 2;
        nav.insertBefore(dragEl, before ? target : target.nextSibling);
      });
    }

    async function applyRoleBasedTabs() {
      try {
        const res = await fetch('/auth/me');
        if (!res.ok) return;
        const me = await res.json();
        _currentUserRole = me.role || 'user';
        _currentUsername = me.username || '';
        if (Array.isArray(me.account_view_roles) && me.account_view_roles.length) _accountViewRoles = me.account_view_roles;
        _currentProfile = {
          display_name: me.display_name || '',
          department: me.department || '',
          assigned_servers: Array.isArray(me.assigned_servers) ? me.assigned_servers : [],
        };
        const allowed = me.allowed_tabs || [];
        _allowedTabs = allowed;   // 홈의 이동 링크를 메뉴와 맞춘다 (_canOpenTab)
        ['dashboard', 'triage', 'incidents', 'assets', 'compliance', 'guides'].forEach(tab => {
          const navBtn = document.querySelector(`.tabs-nav [data-tab="${tab}"]`);
          const bnBtn = document.querySelector(`.bottom-nav [data-tab="${tab}"]`);
          const visible = allowed.includes(tab);
          if (navBtn) navBtn.style.display = visible ? '' : 'none';
          if (bnBtn) bnBtn.style.display = visible ? '' : 'none';
        });
        // 현재 활성 탭이 허용되지 않으면 첫 번째 허용 탭으로 전환
        const activeNavBtn = document.querySelector('.tabs-nav button.active');
        const activeTab = activeNavBtn ? activeNavBtn.dataset.tab : 'dashboard';
        // '계정' 탭은 allowed_tabs 가 아니라 계정 열람 역할로 따로 판단한다(_applyAccountGating) — 여기서 내쫓지 않는다
        if (allowed.length > 0 && !allowed.includes(activeTab) && activeTab !== 'accounts') {
          switchTab(allowed[0]);
        }
        const badge = document.getElementById('ui_user_badge');
        if (badge && me.username) { badge.removeAttribute('data-i18n'); badge.textContent = me.username; }
        if (window.MoriShell) MoriShell.setAccount({ username: me.username, role: me.role, displayName: me.display_name, department: me.department });   // 계정 단추 · 메뉴 머리(역할 칩)
        const adminLink = document.getElementById('ui_admin_console_link');
        if (adminLink) adminLink.style.display = (_currentUserRole === 'admin') ? 'block' : 'none';
        // 왼쪽 메뉴의 '관리 콘솔' 묶음도 같은 조건 (앱 셸 3.5단계)
        const shellOther = document.getElementById('shell_other');
        if (shellOther) shellOther.hidden = (_currentUserRole !== 'admin');
        _applyRiskGating();
        _applyEvidenceGating();
        _applyAccountGating();
        _syncDashLinks();    // 홈의 [data-goto] 버튼을 역할에 맞춰 숨김 (B7)
        _initTabReorder();   // 상단 메뉴 드래그 정렬 활성화
        _applyTabOrder();    // 사용자별 저장된 순서 복원
        // 히어로는 여기서 그리지 않는다 — 바로 뒤 loadDashboard → renderOverview 가 역할이 정해진 뒤에 한 번 그린다 (B9)
      } catch(e) { /* 비로그인 상태에서도 대시보드는 동작 */ }
    }

    // ── 계정 메뉴 — 여닫기 · Esc · aria-expanded 는 셸 공용(shell.js MoriShell · MoriUI.menu). 여기서는 채우기만(위 setAccount) ──

    // ── 프로필 편집 모달 ───────────────────────────────────────────────────────
    window.openProfileModal = function() {
      const menu = document.getElementById('account_menu');
      if (menu) menu.style.display = 'none';
      document.getElementById('profile_display_name').value = _currentProfile.display_name || '';
      document.getElementById('profile_department').value = _currentProfile.department || '';
      document.getElementById('profile_assigned_servers').value = (_currentProfile.assigned_servers || []).join('\n');
      _note(document.getElementById('profile_modal_status'), '', '');
      _dlgOpen('profile_modal');
    };
    window.closeProfileModal = function() { _dlgClose('profile_modal'); };
    document.getElementById('profile_modal_save')?.addEventListener('click', () => saveProfile());
    async function saveProfile() {
      const st = document.getElementById('profile_modal_status');
      const display_name = document.getElementById('profile_display_name').value.trim();
      const department = document.getElementById('profile_department').value.trim();
      const assigned_servers = document.getElementById('profile_assigned_servers').value;
      _note(st, '', tt('dash.profile.saving', '저장 중...'));
      try {
        const res = await fetch('/auth/profile', {
          method: 'POST', headers: {'Content-Type':'application/json'},
          body: JSON.stringify({ display_name, department, assigned_servers })
        });
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        _currentProfile = {
          display_name: data.display_name || '',
          department: data.department || '',
          assigned_servers: Array.isArray(data.assigned_servers) ? data.assigned_servers : [],
        };
        _note(st, 'success', tt('dash.profile.saved', '저장 완료 '));
        _assetCache.mine = null;                                 // 내 자산 판정은 서버 — 프로필이 바뀌었으니 다시 받는다
        if (typeof loadAssets === 'function') loadAssets(); else renderMyServers();
        renderSecurityHero();
        setTimeout(closeProfileModal, 700);
      } catch(e) {
        _note(st, 'danger', tt('dash.profile.save_fail', '저장 실패: ') + e.message);
      }
    }

    // ── NLQ 핸들러 ─────────────────────────────────────────────────────────
    // nlq_textarea, nlq_interpret_btn 등 모든 NLQ 요소는 script 태그 이후의 dialog 안에 있음.
    // DOMContentLoaded 이후(전체 HTML 파싱 완료)에 요소를 얻고 핸들러를 등록한다.
    document.addEventListener('DOMContentLoaded', () => {
      nlqTextarea      = document.getElementById('nlq_textarea');
      nlqInterpretBtn  = document.getElementById('nlq_interpret_btn');
      nlqRunBtn        = document.getElementById('nlq_run_btn');
      nlqCsvBtn        = document.getElementById('nlq_csv_btn');
      nlqInterpretResult = document.getElementById('nlq_interpret_result');
      nlqResultArea    = document.getElementById('nlq_result_area');

      // 예시 ▾ 팝오버 — 키보드 ↑↓ · Esc · 바깥 누름은 MoriUI.menu 가 맡는다. 열 때마다 지금 언어로 다시 그림
      _nlqExMenu = MoriUI.menu('nlq_guide_link', nlqGuideListEl, { root: document.getElementById('nlq_guide_link').parentNode, onOpen: () => {} });
      document.getElementById('nlq_guide_link')?.addEventListener('click', _nlqExRender, true);

      nlqInterpretBtn?.addEventListener('click', async () => {
        const text = nlqTextarea.value.trim();
        if (!text) { showInfoModal(tt('dash.dyn.nlq.need_input_title','입력 필요'), tt('dash.dyn.nlq.need_input_msg','질의할 내용을 입력해 주세요.')); return; }
        nlqInterpretResult.textContent = tt('dash.dyn.nlq.interpreting','해석 중...');
        try {
          const res = await fetch('/interpret', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({text}) });
          const data = await res.json();
          if (!res.ok) { nlqInterpretResult.textContent = `${tt('dash.dyn.error_prefix','오류: ')}${data.detail || res.status}`; return; }
          lastInterpretedPayload = { intent: data.intent, scope: data.scope || {time_range:'24h'}, filters: data.filters || {} };
          nlqInterpretResult.textContent = `${tt('dash.dyn.nlq.interpret_result','해석 결과')}: ${data.intent} (${data.recognized ? tt('dash.dyn.nlq.recognized','인식됨') : tt('dash.dyn.nlq.fuzzy','유사 매칭')})${data.warnings?.length ? ' ' + data.warnings.join(', ') : ''}`;
          logUserAction('INTERPRET', text.substring(0, 200));
          if (!data.recognized) { openNlqGuideModal(); }
        } catch (err) { nlqInterpretResult.textContent = `${tt('dash.dyn.error_prefix','오류: ')}${err.message}`; }
      });

      nlqRunBtn?.addEventListener('click', async () => {
        nlqResultArea.textContent = tt('dash.dyn.running','실행 중...');
        logUserAction('QUERY', (nlqTextarea?.value||'').substring(0, 200));
        const result = await runNlqQuery('json');
        if (!result) { nlqResultArea.textContent = ''; return; }
        renderNlqResult(result);
      });

      nlqCsvBtn?.addEventListener('click', async () => {
        await runNlqQuery('csv');
      });

      // NLQ 여는 곳 = 독의 [질의] 자리 (옛 오른쪽 아래 FAB 는 표 끝 열 · 단추를 덮어 지움). 모든 탭에서 같은 자리
      MoriUI.dock.setSlot('nlq', { labelKey: 'dash.nlq.dock', label: '질의', icon: 'action_search', order: 90, panel: 'nlq',
        onClick: (btn) => { if (MoriUI.panel.isOpen('nlq')) MoriUI.panel.close('nlq'); else MoriUI.panel.open('nlq', { opener: btn, focus: '#nlq_textarea' }); } });
    });

    async function initialize() {
      try { await loadPreferences(); } catch(e) { console.error('[MORI] loadPreferences error:', e); }
      try { await applyRoleBasedTabs(); } catch(e) { console.error('[MORI] applyRoleBasedTabs error:', e); }
      // loadDashboard 는 실패를 스스로 처리한다(상태 줄 + #dash_notice) — 여기서는 만일의 예외만 기록
      try { await loadDashboard(); } catch(e) { console.error('[MORI] loadDashboard error:', e); }
    }

    initialize();
