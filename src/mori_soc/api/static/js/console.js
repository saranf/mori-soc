    const defaultPayload = window.__MORI_ADMIN__.defaultPayload;
    const guideExamples = window.__MORI_ADMIN__.guideExamples;
    // 글자 — window.t(키, 한국어 대체, {변수}) (i18n 런타임이 이 스크립트보다 먼저 읽힌다)
    const tt = (k, f, vars) => window.t(k, f, vars);
    const overviewCardsEl = document.getElementById('overview_cards');
    const latestStatusEl = document.getElementById('latest_status');
    const riskSummaryEl = document.getElementById('risk_summary');
    const recentActivityEl = document.getElementById('recent_activity');
    const quickQueriesEl = document.getElementById('quick_queries');
    const dashboardStatusEl = document.getElementById('dashboard_status');
    const queryStatusEl = document.getElementById('query_status');
    const intentEl = document.getElementById('intent');
    const nlpTextEl = document.getElementById('nlp_text');
    const timeRangeEl = document.getElementById('time_range');
    const hostIdEl = document.getElementById('host_id');
    const hostnameEl = document.getElementById('hostname');
    const severityEl = document.getElementById('severity');
    const sourceEl = document.getElementById('source');
    const filtersEl = document.getElementById('filters');
    const payloadEl = document.getElementById('payload');
    const resultEl = document.getElementById('result');
    const interpretationHintEl = document.getElementById('interpretation_hint');
    const guideExamplesEl = document.getElementById('guide_examples');
    const guideModalEl = document.getElementById('query_guide_modal');
    const guideMessageEl = document.getElementById('query_guide_message');
    const guideListEl = document.getElementById('query_guide_list');
    const docsPortalUrlEl = document.getElementById('docs_portal_url');
    const userDashboardCardsEl = document.getElementById('user_dashboard_cards');
    const userDashboardSectionsEl = document.getElementById('user_dashboard_sections');
    const userDashboardAssetColumnsEl = document.getElementById('user_dashboard_asset_columns');
    const userDashboardGuidesEl = document.getElementById('user_dashboard_guides');
    const dashboardPreferencesStatusEl = document.getElementById('dashboard_preferences_status');

    // Webhooks
    const webhooksListEl = document.getElementById('webhooks_list');
    const whNameEl = document.getElementById('wh_name');
    const whUrlEl = document.getElementById('wh_url');
    const webhookStatusEl = document.getElementById('webhook_status');


    const defaultUserDashboardPreferences = window.__MORI_ADMIN__.defaultUserDashboardPreferences;
    const userDashboardCardLabels = window.__MORI_ADMIN__.userDashboardCardLabels;
    const userDashboardSectionLabels = window.__MORI_ADMIN__.userDashboardSectionLabels;
    const userDashboardAssetColumnLabels = window.__MORI_ADMIN__.userDashboardAssetColumnLabels;
    const userDashboardGuideLabels = window.__MORI_ADMIN__.userDashboardGuideLabels;
    let dashboardDetails = {};
    let userDashboardPreferences = JSON.parse(JSON.stringify(defaultUserDashboardPreferences));
    let queryMode = 'natural';

    // ── 전역 함수 노출 (onclick 속성에서 직접 호출 함수 선언은 호이스팅됨) ──
    window.switchAdminTab       = switchAdminTab;

    // 공용 도우미 (ui-kit.js 가 먼저 읽힌다) — 이름은 호출부가 많아 그대로 둔다
    const escapeHtml = MoriUI.esc;
    const formatTime = MoriUI.fmtTime;        // 대시보드와 같은 언어 무관 형식 (#redesign-georu 2단계)
    const _noteLine = MoriUI.note;            // 상태 글자 한 줄 (모달 안 · 표 위) — 현황 · 설정 · 권한 공용
    // 검색칸 — 글자마다 표를 다시 그리지 않게 잠깐 기다렸다 한 번 (서버 왕복 없음)
    const _debounce = (fn, ms = 150) => { let h = 0; return () => { clearTimeout(h); h = setTimeout(fn, ms); }; };

    // 옛 클라이언트 페이저 _pg · _pgApply · _pgSize · _pgGo 는 지웠다 — 마지막 호출부(수집기 신선도 표)가 공용 MoriUI.table 로 바뀌었다 (#redesign-georu 7단계 §1-6)

    function logUserAction(action, detail) {
      fetch('/admin/action-audit-log', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ action, detail }),
      }).catch(() => {});
    }

    // ── 설정 › 대시보드 기본값 ── #redesign-georu 7단계: 공용 체크(.ui-checks) · 상태는 _noteLine (B9 · B10)
    function renderPreferenceGroup(container, labels, values, prefix) {     // 서명 · data-pref-key · id 규칙 유지 (readPreferenceGroup 그대로)
      if (!container) return;
      container.className = 'ui-checks';
      container.innerHTML = Object.entries(labels).map(([key, label]) =>
        `<label class="ui-check" for="${prefix}_${escapeHtml(key)}"><input type="checkbox" id="${prefix}_${escapeHtml(key)}" data-pref-key="${escapeHtml(key)}"${values[key] !== false ? ' checked' : ''} />`
        + `<span>${escapeHtml(tt('admin.dyn.pref.' + prefix + '.' + key, label))}</span></label>`).join('');
    }

    function renderDashboardPreferences(keepEdits) {
      // keepEdits: 언어 전환 때 — 저장하지 않은 체크 상태를 지키며 글자만 다시 그린다 (아직 안 그렸으면 할 일 없음)
      if (keepEdits && !userDashboardCardsEl?.querySelector('[data-pref-key]')) return;
      const prefs = keepEdits ? _readDashboardPreferences() : userDashboardPreferences;
      renderPreferenceGroup(userDashboardCardsEl, userDashboardCardLabels, prefs.cards || {}, 'user_card');
      renderPreferenceGroup(userDashboardSectionsEl, userDashboardSectionLabels, prefs.sections || {}, 'user_section');
      renderPreferenceGroup(userDashboardAssetColumnsEl, userDashboardAssetColumnLabels, prefs.asset_columns || {}, 'user_asset_col');
      renderPreferenceGroup(userDashboardGuidesEl, userDashboardGuideLabels, prefs.guides || {}, 'user_guide');
      const note = document.getElementById('set_prefs_note');
      // 기본값은 DB 에 저장돼 재시작 후에도 유지된다(B12) — "재시작하면 초기화" 안내는 없앴다
      if (note) note.innerHTML = MoriUI.alert('info', tt('admin.set.prefs.user_first', '사용자가 개인 설정을 저장했으면 그쪽이 이 기본값보다 먼저예요.'));
      _prefsSync();
    }
    // 바뀐 것 표시 (review 2-14) — 서버에서 받은 값과 다른 체크 · 주소 수. 아무것도 안 바뀌면 [저장] 꺼짐(받지 못했으면 켜 둔다)
    let _prefsSaved = null;                      // {docs, prefs} — 마지막으로 받은/저장한 값
    function _prefsSync() {
      const btn = document.getElementById('save_dashboard_preferences'), out = document.getElementById('set_prefs_dirty');
      if (!_prefsSaved) { if (btn) btn.disabled = false; if (out) out.textContent = ''; return; }
      const cur = _readDashboardPreferences(); let n = 0;
      Object.keys(cur).forEach((g) => Object.keys(cur[g]).forEach((k) => { if (cur[g][k] !== (((_prefsSaved.prefs || {})[g] || {})[k] !== false)) n += 1; }));
      if ((docsPortalUrlEl?.value || '').trim() !== (_prefsSaved.docs || '')) n += 1;
      if (btn) btn.disabled = !n;
      if (out) out.textContent = n ? tt('admin.set.prefs.dirty', '바뀐 항목 {n}개 — 아직 저장하지 않았어요', { n }) : '';
    }
    function _prefsMarkSaved() { _prefsSaved = { docs: (docsPortalUrlEl?.value || '').trim(), prefs: JSON.parse(JSON.stringify(userDashboardPreferences || {})) }; }
    [userDashboardCardsEl, userDashboardSectionsEl, userDashboardAssetColumnsEl, userDashboardGuidesEl].forEach((el) => el?.addEventListener('change', _prefsSync));
    docsPortalUrlEl?.addEventListener('input', _prefsSync);

    function readPreferenceGroup(container) {
      if (!container) return {};
      return Object.fromEntries(Array.from(container.querySelectorAll('[data-pref-key]')).map((input) => [input.dataset.prefKey, input.checked]));
    }
    function _readDashboardPreferences() {
      return {
        cards: readPreferenceGroup(userDashboardCardsEl),
        sections: readPreferenceGroup(userDashboardSectionsEl),
        asset_columns: readPreferenceGroup(userDashboardAssetColumnsEl),
        guides: readPreferenceGroup(userDashboardGuidesEl),
      };
    }

    async function loadDashboardPreferences() {
      _noteLine(dashboardPreferencesStatusEl, 'info', tt('admin.set.prefs.loading', '설정을 불러오는 중…'));
      try {
        const response = await fetch('/admin/dashboard/preferences');
        if (!response.ok) {
          _noteLine(dashboardPreferencesStatusEl, 'danger', `${tt('admin.set.prefs.load_fail', '설정을 불러오지 못했습니다')}: ${await MoriUI.respDetail(response)}`);
          return;
        }
        const data = await response.json();
        docsPortalUrlEl.value = data.docs_url || window.__MORI_ADMIN__.docsUrl;
        userDashboardPreferences = data.user_dashboard || JSON.parse(JSON.stringify(defaultUserDashboardPreferences));
        _prefsMarkSaved();
        renderDashboardPreferences();
        _noteLine(dashboardPreferencesStatusEl, '', '');          // 성공은 조용히
      } catch (error) {
        _noteLine(dashboardPreferencesStatusEl, 'danger', `${tt('admin.set.prefs.load_fail', '설정을 불러오지 못했습니다')}: ${error.message}`);
      }
    }

    async function saveDashboardPreferences() {
      const btn = document.getElementById('save_dashboard_preferences');
      _noteLine(dashboardPreferencesStatusEl, 'info', tt('admin.set.prefs.saving', '저장 중…'));
      const payload = {
        docs_url: docsPortalUrlEl.value.trim() || window.__MORI_ADMIN__.docsUrl,
        user_dashboard: _readDashboardPreferences(),
      };
      if (btn) btn.disabled = true;
      try {
        const response = await fetch('/admin/dashboard/preferences', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {   // B10: 접힌 개발 도구의 #result 가 아니라 이 자리에
          _noteLine(dashboardPreferencesStatusEl, 'danger', `${tt('admin.set.prefs.save_fail', '저장하지 못했습니다')}: ${await MoriUI.respDetail(response)}`);
          return;
        }
        const data = await response.json();
        docsPortalUrlEl.value = data.docs_url || payload.docs_url;
        userDashboardPreferences = data.user_dashboard || payload.user_dashboard;
        _prefsMarkSaved();
        renderDashboardPreferences();
        _noteLine(dashboardPreferencesStatusEl, 'success', tt('admin.set.prefs.saved', '저장했습니다. 새 기본값은 개인 설정이 없는 사용자에게 적용돼요.'));
      } catch (error) {
        _noteLine(dashboardPreferencesStatusEl, 'danger', `${tt('admin.set.prefs.save_fail', '저장하지 못했습니다')}: ${error.message}`);
      } finally {
        _prefsSync();                            // 저장 성공이면 꺼지고, 실패면 바뀐 것이 남아 다시 누를 수 있다
      }
    }

    function compactScope() {
      const scope = {
        time_range: timeRangeEl.value.trim() || '24h',
        host_id: hostIdEl.value.trim(),
        hostname: hostnameEl.value.trim(),
        severity: severityEl.value.trim(),
        source: sourceEl.value.trim(),
      };
      return Object.fromEntries(Object.entries(scope).filter(([, value]) => value));
    }

    function setQueryMode(mode) {
      queryMode = mode;
    }

    function populateFormFromPayload(payload, options = {}) {
      intentEl.value = payload.intent || defaultPayload.intent;
      const scope = payload.scope || {};
      timeRangeEl.value = scope.time_range || '24h';
      hostIdEl.value = scope.host_id || '';
      hostnameEl.value = scope.hostname || '';
      severityEl.value = scope.severity || '';
      sourceEl.value = scope.source || '';
      filtersEl.value = JSON.stringify(payload.filters || {}, null, 2);
      setQueryMode(options.mode || 'structured');
      syncPayload();
    }

    function syncPayload() {
      let filters = {};
      try {
        filters = filtersEl.value.trim() ? JSON.parse(filtersEl.value) : {};
      } catch (error) {
        queryStatusEl.textContent = `${tt('admin.dyn.filters_json_error','filters JSON 오류: ')}${error.message}`;
        return null;
      }
      const payload = { intent: intentEl.value, scope: compactScope(), filters };
      payloadEl.value = JSON.stringify(payload, null, 2);
      queryStatusEl.textContent = tt('admin.set.dev.st.payload_ready', '요청 본문을 만들었습니다');
      return payload;
    }

    // 예시 한 줄 — 서버가 준 {id, params, text}(이 환경의 실제 호스트 · 소스로 채운 것). id 로 번역 문장을 찾고 같은 자리표시자를 채운다
    function guideText(ex) {
      if (!ex) return '';
      if (typeof ex === 'string') return ex;
      return window.MoriUI.t('admin.dyn.nlq_ex.' + ex.id, ex.text || '', ex.params || {});
    }
    function normalizeGuideExamples(examples) {
      return Array.isArray(examples) && examples.length ? examples : guideExamples;
    }

    function renderGuideButtons(container, examples) {
      if (!container) return;
      const items = normalizeGuideExamples(examples);
      container.innerHTML = items.map((example, index) =>
        `<button class="ui-btn sm" type="button" data-guide-index="${index}">${escapeHtml(guideText(example))}</button>`).join('');
      container.querySelectorAll('[data-guide-index]').forEach((button) => {
        button.addEventListener('click', () => {
          const idx = Number(button.dataset.guideIndex);
          const example = guideText(items[idx]);
          nlpTextEl.value = example;
          setQueryMode('natural');
          queryStatusEl.textContent = tt('admin.set.dev.st.guide_loaded', '예시를 넣었습니다: {text}', { text: example });
          if (guideModalEl && guideModalEl.open) {
            guideModalEl.close();
            // 계정 메뉴에서 연 가이드 — 설정 › 개발 도구가 아니면 그리로 옮긴다 (아무 일도 안 일어난 것처럼 보이지 않게)
            if (!document.getElementById('atab_settings')?.classList.contains('active')) switchAdminTab('settings');
            _setShow('dev');
            nlpTextEl.focus();
          }
        });
      });
    }

    function renderInterpretationHint(data) {
      const warnings = Array.isArray(data?.warnings) ? data.warnings : [];
      if (!warnings.length && data?.recognized !== false) {
        interpretationHintEl.innerHTML = '';
        return;
      }
      const title = data?.recognized === false ? tt('admin.dyn.hint_rewrite','이 질문은 다시 써주는 편이 좋습니다.') : tt('admin.dyn.hint_more','추가 힌트가 있습니다.');
      interpretationHintEl.innerHTML = MoriUI.alert(data?.recognized === false ? 'warning' : 'info', warnings.map((w) => escapeHtml(w)).join('<br>'), { title, html: true });
    }

    let _guideModalBound = false;
    function openGuideModal(message, examples) {
      if (!guideModalEl) return;
      guideMessageEl.textContent = message || tt('admin.dyn.guide_default_msg','질문 의도를 정확히 해석하지 못하면 아래 예시를 눌러 다시 시작할 수 있습니다.');
      renderGuideButtons(guideListEl, examples);
      if (!_guideModalBound) {                                // ✕ 아이콘 · 바깥 클릭 닫기는 처음 열 때 한 번만 (공용 overview.js 의 개요 모달과 같은 방식)
        _guideModalBound = true;
        const x = document.getElementById('query_guide_x');
        if (x && !x.innerHTML) x.innerHTML = MoriUI.icon('nav_close');
        MoriUI.backdropClose(guideModalEl, () => guideModalEl.close());
      }
      MoriUI.showDialog(guideModalEl);
    }

    // 현황 블록(요약 카드 상세 모달 · 호스트 · 위험 요약 표 · 최근 활동)은 overview.js 공용 (대시보드와 같은 열).
    // 콘솔만 다른 점: 호스트 표 끝에 마지막 경보 열, 최근 활동에 Grafana 링크 없음(권한 규칙을 새로 만들지 않기 위해)
    const _ov = MoriOverview.create({
      cardLabel: (key) => _ovCardLabel(key),
      captions: { latest_status: ['admin.h.latest_status', '호스트 최신 상태'], risk_summary: ['admin.h.risk_summary', '호스트별 위험 요약'] },
      extraHostCols: () => [{ key: 'last_alert_at', label: tt('ui.ov.col.last_alert', '마지막 경보'), cls: 'muted nowrap', render: (r) => escapeHtml(formatTime(r.last_alert_at)) }],
    });
    function showOverviewDetail(key) { _ov.showDetail(key, dashboardDetails); }

    // #redesign-georu 7단계 — 요약 KPI 한 줄 (D4: 요약 띠 #admin_state_strip 은 없앴다 — 띠의 3개 값은 카드에 다 있다).
    // 대시보드 _renderOverviewCards 와 같은 순서 · 톤 규칙 · 아이콘. 다른 점: 사용자 설정으로 가리지 않고 7개 다, 정상 수집기가 보고 중보다 적으면 주의 톤.
    const _ovCardLabel = (key) => tt('admin.ov.card.' + key, userDashboardCardLabels[key] || key);
    const _OV_METRIC = { total_hosts: 'hosts_total', offline_hosts: 'hosts_offline', alerts_24h: 'alerts_high_24h', critical_vulns: 'vulns_open_all', sources_reporting: 'sources_reporting', sources_healthy: 'sources_healthy', ingested_records: 'ingested_records' };
    function renderOverview(overview) {
      const U = window.MoriUI; if (!overviewCardsEl) return;
      const n = (k) => (overview && overview[k]) ?? 0;
      // 보고 중인데 정상이 하나도 없으면 위험, 일부만 정상이면 주의 (Phase B — review 2-9)
      const srcTone = n('sources_reporting') > 0 && !n('sources_healthy') ? 'danger'
        : (n('sources_reporting') > 0 && n('sources_healthy') < n('sources_reporting') ? 'warning' : '');
      // [키, 값, 아래 글자, 톤(0 보다 클 때만), 아이콘]
      overviewCardsEl.innerHTML = [
        ['total_hosts', n('total_hosts'), U.t('admin.ov.card_sub.total_hosts', '온라인 {on} · 알 수 없음 {unk}', { on: n('online_hosts'), unk: n('unknown_hosts') }), '', 'infra_server'],
        ['offline_hosts', n('offline_hosts'), tt('admin.dyn.sub.offline', '즉시 확인 대상'), n('offline_hosts') ? 'danger' : '', 'status_error'],
        ['alerts_24h', n('alerts_24h'), tt('admin.ov.card_sub.alerts_24h', '높음 + 치명'), n('alerts_24h') ? 'danger' : '', 'status_bell'],
        ['critical_vulns', n('critical_vulns'), U.t('admin.ov.card_sub.critical_vulns', '높음 {n}', { n: n('high_vulns') }), n('critical_vulns') ? 'danger' : '', 'status_warning'],
        ['sources_reporting', n('sources_reporting'), (overview && Array.isArray(overview.sources_reporting_list) && overview.sources_reporting_list.length) ? overview.sources_reporting_list.join(' / ') : '-', '', 'status_activity'],
        ['sources_healthy', n('sources_healthy'), U.t('admin.ov.card_sub.sources_healthy', '보고 중 {n}개 가운데', { n: n('sources_reporting') }), srcTone, 'status_success'],
        ['ingested_records', n('ingested_records'), tt('admin.ov.card_sub.ingested_records', '경보 + 취약점 + 질의 + 관측 · 누적 아님'), '', 'nav_list'],
      ].map(([key, value, sub, tone, icon]) => U.kpi({ label: _ovCardLabel(key), value, sub, tone, icon, attrs: `data-overview-key="${escapeHtml(key)}"`,
        title: _OV_METRIC[key] ? tt('ui.metric.' + _OV_METRIC[key], '') : '' })).join('');   // 툴팁 = 서버 지표 정의(services/metrics.py DEFINITIONS)
    }
    // <button class="ui-kpi"> 라 role · tabindex · keydown 처리기가 필요 없다. 위임 리스너 하나 (다시 그려도 그대로)
    overviewCardsEl?.addEventListener('click', (e) => { const b = e.target.closest('[data-overview-key]'); if (b) showOverviewDetail(b.dataset.overviewKey); });
    document.querySelectorAll('.ov-diag-ic').forEach((el) => { el.innerHTML = MoriUI.icon('status_activity'); });   // 진단 여는 단추 아이콘 (독과 같은 그림)

    // ── 온보딩(실사용 시작) 카드 — #redesign-georu 7단계 §1-4: 받기(loadOnboarding) · 그리기(_renderOnboarding) 를 나눴다 ──
    // admin·security 전용 엔드포인트라 403 이면 카드를 조용히 숨긴다(다른 롤엔 노출 안 함 — 지금과 같음).
    // 조각(#onb_*)만 다시 그린다 → 언어를 바꿔도 다시 받지 않고, 열어 둔 접이식 · 연결 테스트 결과가 남는다.
    let _onb = null;                            // {status, connectors, scan, golive, ctodo}
    const _connResults = {};                    // 커넥터 id → {ok, text} — 표를 다시 그려도 결과를 되살린다
    // B5: 응답의 _ko/_en 쌍에서 지금 언어 쪽을 (없으면 다른 쪽). base 가 '' 이면 ko/en 필드 (go-live 단계 · 스캔 단계)
    const _L = (o, base) => {
      const k = base ? base + '_' : '';
      return (o && (window.lang === 'en' ? (o[k + 'en'] || o[k + 'ko']) : (o[k + 'ko'] || o[k + 'en']))) || '';
    };
    // 체크리스트 단계 → 해당 화면으로 이동. 커넥터는 같은 카드 안 스크롤, 나머지(경보/통제/개인정보/증적)는 사용자 대시보드 해시 딥링크
    const _ONB_GOTO = { triage: '/ui#triage', controls: '/ui#compliance', privacy: '/ui#compliance', evidence: '/ui#compliance' };
    function _onbGo(action) {                   // 옛 window.onbStepGo 를 대신한다 (인라인 onclick 없음)
      if (action === 'connectors') { document.getElementById('onboarding_connectors_h')?.scrollIntoView({ behavior: 'smooth', block: 'center' }); return; }
      if (_ONB_GOTO[action]) window.location.href = _ONB_GOTO[action];
    }
    function _onbHide(card) { card.hidden = true; }
    function _onbShow(card) { card.hidden = false; }

    async function loadOnboarding() {
      const card = document.getElementById('onboarding_card'); if (!card) return;
      try {
        const [sr, cr, xr, gr, tr] = await Promise.all(['status', 'connectors', 'scan-setup', 'go-live', 'control-todo'].map((p) => fetch('/onboarding/' + p)));
        if (!sr.ok || !cr.ok) { _onbHide(card); return; }       // admin · security 가 아니면 403 → 조용히 숨김 (지금과 같음)
        _onb = {
          status: await sr.json(), connectors: (await cr.json()).connectors || [],
          scan: xr.ok ? await xr.json() : null, golive: gr.ok ? await gr.json() : null, ctodo: tr.ok ? await tr.json() : null,
        };
      } catch (e) { _onbHide(card); return; }
      _renderOnboarding();
    }

    // 결과 글자 — 색 대신 글자 + 아이콘 (.onb-result.ok|.err, 색은 CSS 토큰). B6: 글자는 textContent (escape 하지 않는다)
    function _onbResult(out, ok, text) {
      if (!out) return;
      const U = window.MoriUI;
      out.className = 'onb-result' + (ok == null ? '' : (ok ? ' ok' : ' err'));
      out.innerHTML = ok == null ? '' : U.icon(ok ? 'status_success' : 'status_error');
      if (text) { const s = document.createElement('span'); s.textContent = text; out.appendChild(s); }
    }

    function _onbConnectorCols() {
      const U = window.MoriUI;
      return [
        { key: 'label', label: tt('admin.onb.col.connector', '커넥터'), sortable: true, primary: true, value: (c) => _L(c, 'label') || c.id,
          render: (c) => escapeHtml(_L(c, 'label') || c.id || '-') + (c.kind ? `<span class="sub">${U.chip(tt('admin.onb.kind.' + c.kind, c.kind))}</span>` : '') },
        // 성숙도는 상태가 아니라 분류라 칩 (색 없음 — §0-7)
        { key: 'maturity', label: tt('admin.onb.col.maturity', '성숙도'), render: (c) => U.chip(tt('onboarding.mat.' + c.maturity, c.maturity || '-')) },
        { key: 'state', label: tt('admin.dyn.col.status', '상태'),
          render: (c) => U.statusBadge('connector', c.state || 'not_configured', { small: true }) + (c.is_stale ? ' ' + U.statusBadge('collector', 'stale', { small: true }) : '') },
        { key: 'last_success_at', label: tt('admin.onb.col.last_sync', '마지막 동기화'), cls: 'nowrap',
          render: (c) => escapeHtml(formatTime(c.last_success_at)) + (c.records_collected != null ? `<span class="sub">${escapeHtml(U.t('admin.onb.records', '수집 {n} · 저장 {s}', { n: c.records_collected, s: c.entities_saved ?? 0 }))}</span>` : '') },
        // 빠진 env 는 칩 목록 — 줄바꿈이 칩 단위로만 (예전 <code> 나열은 이름 중간에서 꺾였다)
        { key: 'missing_env', label: tt('admin.onb.col.missing', '빠진 설정'),
          render: (c) => ((c.missing_env || []).length ? `<span class="ui-chips onb-env">${c.missing_env.map((v) => `<span class="ui-chip mono">${escapeHtml(v)}</span>`).join('')}</span>` : '-') },
        { key: 'actions', label: tt('admin.onb.col.actions', '동작'), action: true, render: (c) => {
          if (!c.testable) return '-';
          return `<button type="button" class="ui-btn sm" data-conn-test="${escapeHtml(c.id)}">${escapeHtml(tt('onboarding.test', '연결 테스트'))}</button> <span class="onb-result" data-conn-result aria-live="polite"></span>`;
        } },
      ];
    }

    function _renderOnboarding() {
      const card = document.getElementById('onboarding_card'), U = MoriUI; if (!card || !_onb) return;
      const { status, connectors, scan, golive, ctodo } = _onb;
      const cl = status.checklist || { steps: [], done_count: 0, total: 0 };
      const set = (id, html) => { const el = document.getElementById(id); if (el) el.innerHTML = html; };
      const esc = escapeHtml;
      // 진행 · 보안 태세
      const prog = document.getElementById('onb_progress');
      if (prog) prog.textContent = U.t('admin.onb.progress', '진행 {done}/{total}', { done: cl.done_count ?? 0, total: cl.total ?? 0 });
      const insecure = status.insecure_defaults || [];
      set('onb_posture', U.statusBadge('posture', status.security_posture || 'unknown', { title: insecure.length ? insecure.join(', ') : '' }));
      // 단계 — 공용 stepper. 다 마쳤으면 알림 한 줄
      const allDone = cl.complete || (cl.total > 0 && cl.done_count >= cl.total);
      const goHint = tt('onboarding.step.go', '클릭하면 이동');
      set('onb_steps', allDone ? U.alert('success', tt('admin.onb.all_done', '온보딩을 마쳤어요.'))
        : U.stepper((cl.steps || []).map((s) => ({
            title: tt('onboarding.step.' + s.id, _L(s, 'label')),
            state: s.done ? 'done' : (cl.next_step === s.id ? 'now' : 'todo'),
            attrs: `data-onb-go="${esc(s.action || '')}" title="${esc(goHint)}"`,
          })), { label: tt('onboarding.title', '도입 체크리스트 (한 번 해보기)') }));
      // 알림 — HTTPS 미구성(운영 모드) · 배포 점검(브라우저 딥링크가 localhost 를 가리키면 원격서 깨짐)
      const alerts = [];
      if (status.production_mode && status.https_ok === false) {
        alerts.push(U.alert('danger', tt('onboarding.https_hint', '운영 모드이나 HTTPS 미구성 — MORI_PUBLIC_URL 을 https 로 하거나 MORI_BEHIND_TLS_PROXY=true')));
      }
      const dw = status.deployment_warnings || [];
      if (dw.length) {
        alerts.push(U.alert('warning', esc(tt('onboarding.deploy_hint', '배포 점검 — 아래 env 가 localhost 를 가리키거나 미설정이라 원격 접속 시 링크가 깨질 수 있어요:')) + ' '
          + dw.map((w) => `<code>${esc(w.var)}</code>(${esc(w.issue === 'unset' ? tt('onboarding.deploy_unset', '미설정') : 'localhost')})`).join(', '), { html: true }));
      }
      set('onb_alerts', alerts.join(''));
      // 커넥터 표 — 지난 연결 테스트 결과를 되살린다
      const connEl = document.getElementById('onb_connectors');
      if (connEl) {
        U.table(connEl, _onbConnectorCols(), { rows: connectors, mobile: 'cards', empty: tt('ui.empty', '표시할 항목이 없습니다'), caption: tt('onboarding.connectors', '커넥터 연결 상태') });
        connEl.querySelectorAll('[data-conn-test]').forEach((btn) => {
          const r = _connResults[btn.dataset.connTest];
          if (r) _onbResult(btn.parentElement.querySelector('[data-conn-result]'), r.ok, r.text);
        });
      }
      // 접이식 3개(통제 · 스캔 · 전환) — 공용 구분선 목록(.ui-folds > .ui-fold.block, Phase B). 제목 + 오른쪽 .meta(진행 · 배지).
      // 다시 그릴 때 열림 상태를 보존한다. 용어 · 배지 뜻은 도움말 서랍(<template data-help="overview">)으로 옮겼다
      const more = document.getElementById('onb_more');
      if (more) {
        const opened = new Set(Array.from(more.querySelectorAll('details[open]')).map((d) => d.dataset.fold));
        const fold = (id, title, meta, body) => `<details class="ui-fold block onb-fold" data-fold="${id}"${opened.has(id) ? ' open' : ''}>`
          + `<summary><span class="t">${esc(title)}</span>${meta ? `<span class="meta">${meta}</span>` : ''}</summary><div class="body">${body}</div></details>`;
        const parts = [];
        // 오늘 채울 통제 top-N + 진행률(통제 카탈로그 성숙도 재활용)
        if (ctodo && (ctodo.total || 0) > 0) {
          const title = tt('onboarding.ctodo.title', '오늘 채울 통제');
          parts.push(fold('ctodo', title,
            `${U.progress(ctodo.percent, { small: true, label: title })} <span class="sub">${esc(ctodo.done)}/${esc(ctodo.total)}</span>`,
            `<p class="hint">${esc(tt('onboarding.ctodo.hint', '증적 소스가 있어 완료에 가장 가까운 통제부터 추천합니다.'))}</p>`
            + '<ul class="onb-list">' + (ctodo.todos || []).map((t) => `<li><code>${esc(t.id)}</code> ${esc(_L(t, 'title'))} ${U.chip(t.framework || '-')}</li>`).join('') + '</ul>'));
        }
        // 코드 스캔 붙이기(무료 기본) — 단계 + 필요 GitHub 시크릿 + 워크플로 복사
        if (scan) {
          const secrets = (scan.github_secrets || []).map((sec) => `<li><code>${esc(sec.name)}</code> `
            + U.chip(sec.required ? tt('onboarding.scan.required', '필수') : tt('onboarding.scan.optional', '선택'))
            + ` — ${esc(tt('admin.onb.secret.' + sec.name, sec.note_ko || ''))}</li>`).join('');   // note_ko 는 영어판이 없다 → 번역 키 (B5)
          parts.push(fold('scan', tt('onboarding.scan.title', '코드 스캔 붙이기 (무료 기본 · Semgrep)'),
            U.statusBadge('readiness', scan.ready ? 'ready' : 'not_ready', { small: true })
            + (scan.ready ? '' : ` <span class="sub">${esc(tt('onboarding.scan.set_public', 'MORI_PUBLIC_URL 먼저 설정'))}</span>`),
            `<p class="hint">${esc(tt('onboarding.scan.free_note', 'ANTHROPIC 키 없이 무료로 시작합니다. AI 심층(유료)은 선택 업그레이드입니다.'))}</p>`
            + '<ol class="onb-list">' + (scan.steps || []).map((s) => `<li>${esc(tt('onboarding.scan.step.' + s.id, _L(s, '')))}</li>`).join('') + '</ol>'
            + '<ul class="onb-list">' + secrets + '</ul>'
            + `<div class="onb-actions"><button type="button" class="ui-btn sm" data-scan-copy>${esc(tt('onboarding.scan.copy', '워크플로 복사'))}</button>`
            + ` <code>${esc(scan.workflow_filename || '')}</code> <span class="onb-result" data-scan-copy-result aria-live="polite"></span></div>`));
        }
        // 데모 → 실전 전환 준비(비파괴) — stepper 가 아니라 체크 목록 + 전환 안내
        if (golive) {
          const items = (golive.steps || []).map((s) => `<li class="${s.done ? 'done' : 'todo'}">${U.icon(s.done ? 'status_success' : 'status_neutral')}`
            + `<span>${esc(tt('onboarding.golive.step.' + s.id, _L(s, '')))}</span><span class="ui-sr-only"> — ${esc(tt(s.done ? 'ui.step.done' : 'ui.step.todo', s.done ? '완료' : '대기'))}</span></li>`).join('');
          parts.push(fold('golive', tt('onboarding.golive.title', '데모 → 실전 전환 준비'),
            U.statusBadge('readiness', golive.ready ? 'ready' : 'not_ready', { small: true }) + ` <span class="sub">${esc(golive.done_count ?? 0)}/${esc(golive.total ?? 0)}</span>`,
            `<ul class="onb-list onb-check">${items}</ul><p class="hint">${esc(_L(golive, 'clear_demo_hint') || tt('onboarding.golive.clear_hint', ''))}</p>`));
        }
        more.innerHTML = parts.join('');
      }
      // 업데이트 안내(M9) — 버전 숫자는 LNB 바닥 한 곳만 보인다(LNB 점검 "버전 이중 표기")
      const ver = document.getElementById('onb_version');
      if (ver) ver.textContent = tt('onboarding.update_hint', '업데이트: git pull 후 docker compose up -d --build');
      _onbRenderNext(cl, allDone);
      _onbShow(card);
    }

    // ── 온보딩 접기 (Phase B — review 2-9 위계): 접힘은 기억하고, 접힌 동안은 "다음 할 일 1개" 띠만 ──
    const _ONB_FOLD_KEY = 'mori.admin.onb.collapsed';
    const _lsGet = (k) => { try { return window.localStorage.getItem(k); } catch (e) { return null; } };
    const _lsSet = (k, v) => { try { if (v == null) window.localStorage.removeItem(k); else window.localStorage.setItem(k, v); } catch (e) { /* 막힌 저장소 — 기억만 못 함 */ } };
    function _onbRenderNext(cl, allDone) {
      const box = document.getElementById('onb_next'); if (!box) return;
      const U = MoriUI, esc = escapeHtml;
      const next = (cl.steps || []).find((s) => s.id === cl.next_step) || (cl.steps || []).find((s) => !s.done);
      if (allDone || !next) { box.innerHTML = U.alert('success', tt('admin.onb.all_done', '온보딩을 마쳤어요.')); return; }
      box.innerHTML = `<span class="onb-next-k">${esc(tt('admin.onb.next', '다음 할 일'))}</span>`
        + `<b>${esc(tt('onboarding.step.' + next.id, _L(next, 'label')))}</b>`
        + (next.action ? `<button type="button" class="ui-btn sm primary" data-onb-go="${esc(next.action)}">${esc(tt('admin.onb.go', '바로 가기'))}</button>` : '');
    }
    function _onbSetCollapsed(on, remember) {
      const body = document.getElementById('onb_body'), next = document.getElementById('onb_next'), btn = document.getElementById('onb_toggle');
      if (!body || !btn) return;
      body.hidden = on; if (next) next.hidden = !on;
      btn.setAttribute('aria-expanded', on ? 'false' : 'true');
      btn.setAttribute('data-i18n', on ? 'admin.onb.expand' : 'admin.onb.collapse');   // 언어 전환에도 맞는 글자
      btn.textContent = on ? tt('admin.onb.expand', '펼치기') : tt('admin.onb.collapse', '접기');
      if (remember) _lsSet(_ONB_FOLD_KEY, on ? '1' : null);
    }
    _onbSetCollapsed(_lsGet(_ONB_FOLD_KEY) === '1', false);
    document.getElementById('onb_toggle')?.addEventListener('click', (e) => _onbSetCollapsed(e.currentTarget.getAttribute('aria-expanded') === 'true', true));
    document.getElementById('onb_gloss_btn')?.addEventListener('click', (e) => MoriUI.help.open('overview', e.currentTarget));

    // 연결 테스트 — 현재 서버 env 로 라이브 시도, 성공/실패를 그 자리에 정직 표기. 표는 다시 그리지 않는다(결과가 사라지므로)
    async function _testConnector(id, btn) {
      const out = btn.parentElement && btn.parentElement.querySelector('[data-conn-result]');
      const orig = btn.textContent;
      btn.disabled = true; btn.textContent = tt('onboarding.testing', '테스트 중...');
      _onbResult(out, null, '');
      let res;
      try {
        const r = await fetch(`/onboarding/connectors/${encodeURIComponent(id)}/test`, { method: 'POST' });
        const d = await r.json();
        res = d.ok
          ? { ok: true, text: `${tt('onboarding.test.ok', '연결 성공')} · ${tt('onboarding.test.sample', '표본')} ${d.sample_count} (${d.elapsed_ms}ms)` }
          : { ok: false, text: `${tt('onboarding.test.fail', '연결 실패')}: ${String(d.error || d.detail || '')}`.slice(0, 200) };   // B6: escape 하지 않는다 (textContent)
      } catch (e) {
        res = { ok: false, text: `${tt('onboarding.test.fail', '연결 실패')}: ${e.message}` };
      } finally {
        btn.disabled = false; btn.textContent = orig;
      }
      _connResults[id] = res;
      _onbResult(out, res.ok, res.text);
    }
    // 워크플로 복사 — 클립보드에 워크플로 YAML 을 담아 고객 레포에 붙여넣게 한다
    async function _copyWorkflow(btn) {
      const out = btn.parentElement && btn.parentElement.querySelector('[data-scan-copy-result]');
      const content = _onb && _onb.scan && _onb.scan.workflow_content;
      try {
        if (!content) throw new Error('empty');
        await navigator.clipboard.writeText(content);
        _onbResult(out, true, tt('onboarding.scan.copied', '복사됨'));
      } catch (e) {
        _onbResult(out, false, tt('onboarding.scan.copy_fail', '복사 실패 — 수동 선택'));
      }
    }
    // 클릭은 카드에 위임 리스너 하나 (조각을 다시 그려도 그대로)
    document.getElementById('onboarding_card')?.addEventListener('click', (e) => {
      const go = e.target.closest('[data-onb-go]'); if (go) { _onbGo(go.dataset.onbGo); return; }
      const test = e.target.closest('[data-conn-test]'); if (test) { _testConnector(test.dataset.connTest, test); return; }
      const copy = e.target.closest('[data-scan-copy]'); if (copy) _copyWorkflow(copy);
    });

    // #redesign-georu 7단계 — 현황 아래 표 3개: 6단계 대시보드 것을 따라 쓴다(§1-7 · D10). 옛 Source Coverage 타일은 수집기 상태 표로 합쳤다(D3 — renderCollectors)
    function renderLatestStatus(items) { _ov.renderLatestStatus(latestStatusEl, items); }
    function renderRiskSummary(items) { _ov.renderRiskSummary(riskSummaryEl, items); }
    function renderRecentActivity(items) { _ov.renderRecentActivity(recentActivityEl, items); }

    // 설정 › 개발 도구 — 빠른 질의 (item.label 은 서버가 한국어로만 준다 → 그대로. label_en 은 서버 일)
    function renderQuickQueries(items) {
      if (!quickQueriesEl) return;
      if (!items.length) {
        quickQueriesEl.innerHTML = MoriUI.empty(tt('admin.dyn.none_quick','추천 질의가 없습니다.'));
        return;
      }
      quickQueriesEl.innerHTML = items.map((item, index) =>
        `<button class="ui-btn sm" type="button" data-quick-index="${index}">${escapeHtml(item.label)}</button>`).join('');
      quickQueriesEl.querySelectorAll('[data-quick-index]').forEach((button) => {
        button.addEventListener('click', () => {
          const item = items[Number(button.dataset.quickIndex)];
          nlpTextEl.value = item.text || '';
          populateFormFromPayload(item.payload || defaultPayload, { mode: 'natural' });
          queryStatusEl.textContent = tt('admin.set.dev.st.quick_loaded', '빠른 질의를 넣었습니다: {label}', { label: item.label });
        });
      });
    }

    async function loadCatalog() {
      try {
        const response = await fetch('/catalog');
        if (!response.ok) throw await MoriUI.httpError(response);
        const data = await response.json();
        const queries = data.queries || [];
        intentEl.innerHTML = queries.map((query) => `<option value="${escapeHtml(query.intent)}">${escapeHtml(query.name)} (${escapeHtml(query.intent)})</option>`).join('');   // S2d
        populateFormFromPayload(defaultPayload, { mode: 'natural' });
        queryStatusEl.textContent = tt('admin.set.dev.st.catalog_loaded', '질의 {n}종을 불러왔습니다', { n: queries.length });
      } catch (error) {
        queryStatusEl.textContent = tt('admin.set.dev.st.catalog_fail', '질의 목록을 불러오지 못했습니다: {detail}', { detail: error.message });
      }
    }

    // #redesign-georu 7단계 — 현황 받기: /dashboard/summary 한 번으로 KPI · 표 3 · 수집기 표. 온보딩 · 데이터 현황은 따로 받는다(§1-3)
    let _ovData = null;                         // 마지막 /dashboard/summary (언어 전환 때 다시 그림 — B4)
    let _ovLang = null;                         // 현황을 마지막으로 그린 언어 — 다른 탭에서 언어를 바꾸고 돌아오면 다시 그린다
    async function loadDashboard() {
      const U = window.MoriUI, noticeEl = document.getElementById('overview_notice');
      const status = (text) => { if (dashboardStatusEl) dashboardStatusEl.textContent = text; };
      status(tt('admin.ov.loading', '현황을 불러오는 중…'));
      const fail = (detail) => {
        status(`${tt('admin.ov.load_fail', '현황을 불러오지 못했습니다')}: ${detail}`);
        if (noticeEl) U.errorInto(noticeEl, detail, loadDashboard);
      };
      try {
        const response = await fetch('/dashboard/summary');
        if (!response.ok) { fail(await MoriUI.respDetail(response)); return; }
        _ovData = await response.json();
        if (noticeEl) noticeEl.innerHTML = '';
        dashboardDetails = _ovData.overview_details || {};
        _renderOverviewAll();
        renderQuickQueries(_ovData.recommended_queries || []);          // 설정 › 개발 도구 (그대로)
      } catch (error) { fail(error.message); }
    }
    // 들고 있는 /dashboard/summary 로 KPI · 표 3 · 수집기 표 · 상태 줄을 그린다 (받기와 나눔 — 언어 전환 때 다시 받지 않는다, B4)
    function _renderOverviewAll() {
      if (!_ovData) return;
      const d = _ovData;
      _ovLang = window.lang;
      renderOverview(d.overview || {});
      renderLatestStatus(d.latest_status || []);
      renderRiskSummary(d.risk_summary || []);
      renderRecentActivity(d.recent_activity || []);
      renderCollectors(d.source_coverage || []);
      if (dashboardStatusEl) dashboardStatusEl.textContent = tt('admin.ov.updated_at', '업데이트: {t}', { t: formatTime(d.generated_at) });
    }
    function _rerenderOverview() { _renderOverviewAll(); _renderOnboarding(); _renderHealth(); }
    // 현황 탭 첫 진입 — 요약 · 온보딩 · 데이터 현황을 따로(권한 · 실패가 서로 막지 않게). 새로고침 버튼은 각 로더를 직접 부른다
    // 현황 숫자의 나이 — 받은 지 1분이 지났으면 현황 탭으로 돌아올 때 · 창을 다시 볼 때 · 뒤로 가기로 복원됐을 때 새로 받는다
    // (예전엔 "처음 한 번"뿐이라 다른 탭에서 작업한 뒤 돌아와도 예전 숫자였다)
    const OVERVIEW_STALE_MS = 60000;
    let _ovLoadedAt = 0;
    function loadOverviewTab() {
      _tabLoaded.overview = true;
      _ovLoadedAt = Date.now();
      loadDashboard(); loadOnboarding(); loadAdminPhase2Health();
    }
    function _overviewIsStale() { return !_ovLoadedAt || (Date.now() - _ovLoadedAt) > OVERVIEW_STALE_MS; }
    function _refreshOverviewIfStale(force) {
      if (!document.getElementById('atab_overview')?.classList.contains('active')) return;
      if (!force && !_overviewIsStale()) return;
      if ((window.MoriUI.panel && window.MoriUI.panel.current && window.MoriUI.panel.current()) || document.querySelector('dialog[open]')) return;
      loadOverviewTab();
    }
    window.addEventListener('pageshow', (e) => { if (e.persisted) _refreshOverviewIfStale(true); });
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') _refreshOverviewIfStale(); });

    async function interpretNaturalText(options = {}) {
      const text = nlpTextEl.value.trim();
      if (!text) {
        queryStatusEl.textContent = tt('admin.dyn.enter_nlq','자연어 질문을 입력하세요.');
        renderInterpretationHint({ warnings: [tt('admin.dyn.enter_question_first','질문을 먼저 입력해 주세요.')], recognized: false });
        return null;
      }
      queryStatusEl.textContent = options.statusText || tt('admin.set.dev.st.interpreting', '질문을 해석하는 중…');
      try {
        const response = await fetch('/interpret', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text }),
        });
        if (!response.ok) {
          queryStatusEl.textContent = tt('admin.set.dev.st.interpret_fail', '해석하지 못했습니다: {detail}', { detail: await MoriUI.respDetail(response) });
          return null;
        }
        const data = await response.json();
        renderInterpretationHint(data);
        const examples = normalizeGuideExamples(data.guide_example_items || data.guide_examples);
        renderGuideButtons(guideExamplesEl, examples);
        if (data.recognized === false) {
          if (options.openGuideOnUnrecognized !== false) {
            openGuideModal((data.warnings || [])[0], examples);
          }
          queryStatusEl.textContent = tt('admin.set.dev.st.interpret_guide', '해석하지 못했어요. 예시를 골라 보세요');
          return { recognized: false, data };
        }
        const payload = { intent: data.intent, scope: data.scope || {}, filters: data.filters || {} };
        populateFormFromPayload(payload, { mode: 'natural' });
        logUserAction('INTERPRET', text.substring(0, 200));
        queryStatusEl.textContent = (data.warnings || []).length ? tt('admin.set.dev.st.interpret_hints', '해석했습니다(힌트 있음)') : tt('admin.set.dev.st.interpret_done', '해석했습니다');
        return { recognized: true, data, payload };
      } catch (error) {
        setResultError(error.stack || String(error));
        queryStatusEl.textContent = tt('admin.set.dev.st.interpret_fail', '해석하지 못했습니다: {detail}', { detail: error.message });
        return null;
      }
    }

    async function resolvePayloadForRun() {
      if (queryMode === 'natural' && nlpTextEl.value.trim()) {
        const interpreted = await interpretNaturalText({ statusText: tt('admin.set.dev.st.interpreting_before', '실행 전에 질문을 해석하는 중…') });
        if (!interpreted || interpreted.recognized === false) {
          return null;
        }
        return interpreted.payload;
      }
      return syncPayload();
    }

    function extractFilename(response) {
      const disposition = response.headers.get('content-disposition') || '';
      const match = disposition.match(/filename="?([^";]+)"?/i);
      return match ? match[1] : 'mori-query.csv';
    }

    function queryResultCount(data) {
      if (typeof data?.meta?.count === 'number') {
        return data.meta.count;
      }
      return Array.isArray(data?.evidence) ? data.evidence.length : 0;
    }

    function hasQueryResults(data) {
      return queryResultCount(data) > 0;
    }

    // B11: 0건이면 브라우저 경고창 대신 결과 칸에 안내 띠 한 줄 (서버 요약이 있으면 그 글자)
    function setResultEmpty(data) {
      const message = typeof data?.summary === 'string' && data.summary.trim()
        ? data.summary.trim()
        : tt('admin.dyn.none_query_result','조회 결과가 없습니다.');
      resultEl.innerHTML = MoriUI.alert('info', message);
    }

    function downloadTextFile(text, filename, mimeType = 'text/csv;charset=utf-8') {
      const blob = new Blob([text], { type: mimeType });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    }

    function setResultText(msg) {
      resultEl.innerHTML = `<span class="result-placeholder">${escapeHtml(String(msg))}</span>`;
    }

    function setResultError(msg) {   // JSON 원문 · 스택이라 줄바꿈을 지킨다
      resultEl.innerHTML = `<pre class="ui-code">${escapeHtml(String(msg))}</pre>`;
    }

    // 질의 결과 — 요약 띠 + 공용 표(#, 소스 칩, 요약, 레코드 ID) + 건수. 소스별 색 구분(.result-badge.*)은 없앤다
    function renderQueryResult(data) {
      const U = window.MoriUI;
      const evidence = Array.isArray(data?.evidence) ? data.evidence : [];
      const summary = typeof data?.summary === 'string' ? data.summary : '';
      const count = typeof data?.meta?.count === 'number' ? data.meta.count : evidence.length;
      if (!evidence.length) { setResultEmpty(data); return; }
      resultEl.innerHTML = (summary ? U.alert('info', summary) : '') + '<div class="set-qtable"></div>'
        + `<div class="status-line"><span class="count">${escapeHtml(tt('admin.set.dev.total', '총 {n}건', { n: count }))}</span></div>`;
      const rows = evidence.map((ev, i) => Object.assign({ _no: i + 1 }, ev));
      U.table(resultEl.querySelector('.set-qtable'), [
        { key: '_no', label: tt('admin.set.dev.col.no', '#'), num: true },
        { key: 'source', label: tt('admin.ov.col.source', '소스'), sortable: true, render: (ev) => U.chip(ev.source || '-') },
        { key: 'summary', label: tt('admin.set.dev.col.summary', '요약'), render: (ev) => escapeHtml(ev.summary || ev.raw_ref || '-') },
        { key: 'record_id', label: tt('admin.set.dev.col.record_id', '레코드 ID'), cls: 'nowrap', render: (ev) => `<span class="mono">${escapeHtml(ev.record_id || '-')}</span>` },
      ], { rows, caption: tt('admin.set.dev.lbl.response', '응답') });
    }

    // 요청 · 응답은 오른쪽 패널(Phase B) — 실행 결과가 나오면 연다 (이미 열려 있으면 그대로)
    function _showRequestPanel() {
      if (!MoriUI.panel.isOpen('request')) MoriUI.panel.open('request', { opener: document.getElementById('run') });
    }
    async function runQuery() {
      const payload = await resolvePayloadForRun();
      if (!payload) return;
      try { await _runQueryInner(payload); } finally { _showRequestPanel(); }
    }
    async function _runQueryInner(payload) {
      queryStatusEl.textContent = tt('admin.set.dev.st.running', '질의를 실행하는 중…');
      try {
        const response = await fetch('/query', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          const contentType = response.headers.get('content-type') || '';
          if (contentType.includes('application/json')) {
            const data = await response.json();
            setResultError(JSON.stringify(data, null, 2));
          } else {
            setResultError(await response.text());
          }
          queryStatusEl.textContent = tt('admin.set.dev.st.query_fail', '질의에 실패했습니다: {detail}', { detail: `HTTP ${response.status}` });
          return;
        }
        const data = await response.json();
        if (!hasQueryResults(data)) {
          setResultEmpty(data);                                   // B11 — 경고창 없음
          queryStatusEl.textContent = tt('admin.set.dev.st.no_results', '결과가 없습니다');
          return;
        }
        renderQueryResult(data);
        queryStatusEl.textContent = tt('admin.set.dev.st.done', '질의를 마쳤습니다');
      } catch (error) {
        setResultError(error.stack || String(error));
        queryStatusEl.textContent = tt('admin.set.dev.st.query_fail', '질의에 실패했습니다: {detail}', { detail: error.message });
      }
    }

    async function downloadCsv() {
      const payload = await resolvePayloadForRun();
      if (!payload) return;
      try { await _downloadCsvInner(payload); } finally { _showRequestPanel(); }
    }
    async function _downloadCsvInner(payload) {
      queryStatusEl.textContent = tt('admin.set.dev.st.csv_checking', 'CSV 를 받기 전에 결과를 확인하는 중…');
      try {
        const previewResponse = await fetch('/query', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const previewData = await previewResponse.json();
        if (!previewResponse.ok) {
          setResultError(JSON.stringify(previewData, null, 2));
          queryStatusEl.textContent = tt('admin.set.dev.st.query_fail', '질의에 실패했습니다: {detail}', { detail: `HTTP ${previewResponse.status}` });
          return;
        }
        if (!hasQueryResults(previewData)) {
          setResultEmpty(previewData);                            // B11 — 경고창 없음
          queryStatusEl.textContent = tt('admin.set.dev.st.csv_skipped', '결과가 없어 CSV 를 받지 않았습니다');
          return;
        }

        const response = await fetch('/query?format=csv', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          const contentType = response.headers.get('content-type') || '';
          if (contentType.includes('application/json')) {
            const data = await response.json();
            setResultError(JSON.stringify(data, null, 2));
          } else {
            setResultError(await response.text());
          }
          queryStatusEl.textContent = tt('admin.set.dev.st.csv_fail', 'CSV 를 받지 못했습니다: {detail}', { detail: `HTTP ${response.status}` });
          return;
        }
        const csvText = await response.text();
        const filename = extractFilename(response);
        downloadTextFile(csvText, filename, response.headers.get('content-type') || 'text/csv;charset=utf-8');
        renderQueryResult(previewData);
        queryStatusEl.textContent = tt('admin.set.dev.st.csv_started', '{file} 내려받기를 시작했습니다', { file: filename });
      } catch (error) {
        setResultError(error.stack || String(error));
        queryStatusEl.textContent = tt('admin.set.dev.st.csv_fail', 'CSV 를 받지 못했습니다: {detail}', { detail: error.message });
      }
    }

    async function interpretText() {
      await interpretNaturalText();
    }

    function resetForm() {
      nlpTextEl.value = tt('admin.s.nlq_default','오프라인 호스트 보여줘');
      populateFormFromPayload(defaultPayload, { mode: 'natural' });
      setResultText(tt('admin.dyn.not_run_yet','아직 실행 전입니다.'));
      interpretationHintEl.innerHTML = '';
      queryStatusEl.textContent = tt('admin.set.dev.st.reset', '입력을 초기화했습니다');
    }

    async function copyPayload() {
      try {
        await navigator.clipboard.writeText(payloadEl.value);
        queryStatusEl.textContent = tt('admin.set.dev.st.copied', '요청 본문을 복사했습니다');
      } catch (error) {
        queryStatusEl.textContent = tt('admin.set.dev.st.copy_fail', '복사하지 못했습니다: {detail}', { detail: error.message });
      }
    }

    nlpTextEl.addEventListener('input', () => setQueryMode('natural'));
    [intentEl, timeRangeEl, hostIdEl, hostnameEl, severityEl, sourceEl].forEach((element) => {
      const handleStructuredInput = () => {
        setQueryMode('structured');
        syncPayload();
      };
      element.addEventListener('input', handleStructuredInput);
      element.addEventListener('change', handleStructuredInput);
    });
    filtersEl.addEventListener('input', () => {
      setQueryMode('structured');
      syncPayload();
    });
    document.getElementById('interpret')?.addEventListener('click', interpretText);
    document.getElementById('run')?.addEventListener('click', runQuery);
    document.getElementById('download_csv')?.addEventListener('click', downloadCsv);
    document.getElementById('reset')?.addEventListener('click', resetForm);
    document.getElementById('copy_payload')?.addEventListener('click', copyPayload);
    document.getElementById('query_guide')?.addEventListener('click', () => openGuideModal('', guideExamples));
    document.getElementById('query_guide_link')?.addEventListener('click', (e) => { e.preventDefault(); openGuideModal('', guideExamples); });
    document.getElementById('refresh_dashboard')?.addEventListener('click', loadDashboard);
    document.getElementById('save_dashboard_preferences')?.addEventListener('click', saveDashboardPreferences);
    filtersEl.value = JSON.stringify(defaultPayload.filters, null, 2);
    renderGuideButtons(guideExamplesEl, guideExamples);

    // ── Asset Owners ───────────────────────────────────────────────────────
    // #redesign-georu 4단계 — 공용 표 + 정적 <dialog> 폼 + MoriUI.confirm/modal.
    // 인라인 onclick 제거(B7: 호스트명의 ' 가 JS 문자열을 끊던 문제) → data- 속성 + 위임 리스너.
    const ownersListEl = document.getElementById('owners_list');
    const ownerStatusEl = document.getElementById('owner_status');
    const ownHostnameEl = document.getElementById('own_hostname');
    const ownOwnerEl = document.getElementById('own_owner');
    const ownEmailEl = document.getElementById('own_email');
    const ownTeamEl = document.getElementById('own_team');
    const ownCategoryEl = document.getElementById('own_category');
    const ownImportanceEl = document.getElementById('own_importance');
    const ownerFormTitleEl = document.getElementById('owner_form_title');
    const ownerModalEl = document.getElementById('owner_edit_modal');
    const ownNoticeEl = document.getElementById('own_notice');
    let _ownersCache = [], _ownerGrid = null, _ownKnownTags = [];
    const _IMP_RANK = { '상': 0, '중': 1, '하': 2 };
    // 자산 쓰기(등록 · 수정 · 범위 태그 · 삭제)를 보여 줄 역할 — UI 만 가린다(서버 RBAC 는 그대로). 일괄 가져오기(서버: admin · security)와 같은 줄
    const _OWN_EDIT_ROLES = ['admin', 'security'];
    const _ownCanEdit = () => _OWN_EDIT_ROLES.includes(_adminCurrentRole);
    const _DOTS = '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" fill="currentColor"><circle cx="3" cy="8" r="1.6"/><circle cx="8" cy="8" r="1.6"/><circle cx="13" cy="8" r="1.6"/></svg>';   // ⋯ (글리프는 글꼴마다 작게 보여 그림으로)
    function _ownerColumns() {
      const U = window.MoriUI;
      const cols = [
        { key: 'hostname', label: tt('admin.s.lbl.hostname','호스트명'), sortable: true, primary: true,
          render: (o) => `<strong>${escapeHtml(o.hostname)}</strong>` + (o.email ? `<span class="sub">${escapeHtml(o.email)}</span>` : '') },
        { key: 'owner', label: tt('admin.s.lbl.owner','담당자'), sortable: true, secondary: true,
          render: (o) => o.owner ? escapeHtml(o.owner) : `<span class="muted">${escapeHtml(tt('admin.own.no_owner','미지정'))}</span>` },
        { key: 'team', label: tt('admin.s.lbl.team','팀'), sortable: true, render: (o) => escapeHtml(o.team || '-') },
        { key: 'category', label: tt('admin.own.col.category','분류'), sortable: true, render: (o) => o.category ? U.chip(o.category) : '<span class="muted">-</span>' },
        { key: 'importance', label: tt('admin.s.lbl.importance','중요도'), sortable: true, value: (o) => _IMP_RANK[o.importance] ?? 9,
          render: (o) => o.importance ? U.chip(MoriUI.impLabel(o.importance)) : `<span class="muted">${escapeHtml(tt('admin.own.imp_auto','자동'))}</span>` },
        { key: 'scope_tags', label: tt('admin.own.col.tags','범위 태그'), value: (o) => (o.scope_tags || []).join(','),
          render: (o) => (o.scope_tags || []).length ? `<span class="ui-chips">${o.scope_tags.map((t) => U.chip(t)).join('')}</span>` : '<span class="muted">-</span>' },
        { key: 'updated_at', label: tt('admin.dyn.col.updated','업데이트'), sortable: true, cls: 'muted nowrap', mobile: 'hide', render: (o) => escapeHtml(formatTime(o.updated_at)) },
      ];
      if (!_ownCanEdit()) return cols;                 // 읽기 전용 역할 — 동작 열 자체가 없다 (빈 머리 · 눌러도 안 되는 단추 없음)
      // 행 동작: [수정] 하나 + ⋯ 메뉴(범위 태그 · 삭제) — review 2-11 (예전: 글자 · 테두리 · 빨간 글자 세 모양)
      cols.push({ key: '_act', label: '', action: true, cls: 'nowrap', render: (o) => {
        const h = escapeHtml(o.hostname);   // data- 속성 값 (HTML 컨텍스트 → escape 로 충분, JS 로 실행되지 않음)
        const more = escapeHtml(tt('admin.own.more_aria', '{host} 동작 더 보기', { host: o.hostname }));
        return `<span class="own-acts"><button type="button" class="ui-btn sm" data-own-act="edit" data-host="${h}">${escapeHtml(tt('admin.dyn.edit','수정'))}</button>`
          + `<button type="button" class="ui-btn sm ghost icon own-more" data-own-more aria-haspopup="menu" aria-label="${more}" title="${more}">${_DOTS}</button>`
          + `<span class="ui-menu own-menu" role="menu" hidden>`
          + `<button type="button" class="ui-menu-item" role="menuitem" data-own-act="scope" data-host="${h}">${escapeHtml(tt('admin.own.scope_menu','범위 태그 편집'))}</button>`
          + `<span class="ui-menu-sep" role="separator"></span>`
          + `<button type="button" class="ui-menu-item danger-text" role="menuitem" data-own-act="delete" data-host="${h}">${escapeHtml(tt('admin.dyn.delete','삭제'))}</button>`
          + `</span></span>`;
      } });
      return cols;
    }
    // ⋯ 메뉴 — 공용 MoriUI.menu (aria-expanded · ↑↓ · Esc 로 단추에 초점). 표 감싸개의 스크롤에 잘리지 않게 열 때 화면 고정 자리로 띄운다
    function _ownMenu(btn) {
      const pop = btn.nextElementSibling; if (!pop) return null;
      // 자리는 열기 전에 — 메뉴 부품은 열면서 첫 항목에 초점을 주므로, 그때 이미 화면 고정 자리여야 쪽이 스크롤되지 않는다
      const place = () => {
        const wasHidden = pop.hidden;
        pop.style.position = 'fixed'; pop.style.visibility = 'hidden'; pop.hidden = false;
        const r = btn.getBoundingClientRect(), h = pop.getBoundingClientRect().height;
        pop.style.right = Math.max(8, window.innerWidth - r.right) + 'px';
        pop.style.top = (r.bottom + 4 + h > window.innerHeight - 8 ? Math.max(8, r.top - 4 - h) : r.bottom + 4) + 'px';   // 아래가 모자라면 위로
        pop.hidden = wasHidden; pop.style.visibility = '';
        btn._openY = window.scrollY;
      };
      btn.addEventListener('click', place);                  // 메뉴 부품의 여닫기 리스너보다 먼저 붙는다(먼저 돈다)
      btn.addEventListener('keydown', (e) => { if (e.key === 'ArrowDown') place(); });
      place();
      return MoriUI.menu(btn, pop, { root: btn.parentNode });
    }
    // 위임 — 블록 맨 위에서 한 번만 붙인다 (표를 다시 그려도 남음)
    ownersListEl?.addEventListener('click', (e) => {
      const m = e.target.closest('[data-own-more]');
      if (m) { if (!m._moriMenu) { const api = _ownMenu(m); if (api) api.open(); } return; }   // 처음 누름만 여기서 — 다음부터는 메뉴 부품이 여닫는다
      const b = e.target.closest('[data-own-act]'); if (!b) return;
      const host = b.getAttribute('data-host'), act = b.getAttribute('data-own-act');
      if (act === 'edit') editOwner(host); else if (act === 'delete') deleteOwner(host); else if (act === 'scope') editScopeTags(host);
    });
    // 쪽 스크롤이면 닫는다(화면 고정 자리라 행과 어긋남). 캡처하지 않는다 — 메뉴 항목에 초점을 줄 때 표 감싸개가 스크롤해도 닫히지 않게
    // 스크롤 이벤트는 한 박자 늦게 오므로(누르기 직전 스크롤) 연 뒤 실제로 24px 넘게 움직였을 때만
    window.addEventListener('scroll', () => document.querySelectorAll('.own-more[aria-expanded="true"]').forEach((b) => {
      if (b._moriMenu && Math.abs(window.scrollY - (b._openY ?? window.scrollY)) > 24) b._moriMenu.close(false);
    }), { passive: true });

    function _ownFilteredRows() {
      const q = (document.getElementById('own_search')?.value || '').trim().toLowerCase();
      if (!q) return _ownersCache;
      return _ownersCache.filter((o) => [o.hostname, o.owner, o.team, o.email, o.category, ...(o.scope_tags || [])]
        .some((s) => String(s || '').toLowerCase().includes(q)));
    }
    function _renderOwners() {
      const U = window.MoriUI;
      if (!ownersListEl) return;
      const rows = _ownFilteredRows();
      const cnt = document.getElementById('own_count');
      if (cnt) cnt.textContent = rows.length === _ownersCache.length ? `${_ownersCache.length}${tt('admin.dyn.count_suffix','건')}` : `${rows.length} / ${_ownersCache.length}`;
      const empty = _ownersCache.length ? tt('admin.own.no_match', '조건에 맞는 자산이 없어요') : tt('admin.dyn.none_owners','등록된 담당자 없음');
      if (_ownerGrid) _ownerGrid.setRows(rows, false, { empty });
      else _ownerGrid = U.table(ownersListEl, _ownerColumns(), { rows, empty, emptyIcon: _ownersCache.length ? 'search' : 'inbox', mobile: 'cards', caption: tt('admin.h.asset_owners','자산 담당자 관리') });
      const nb = document.getElementById('own_new_btn'); if (nb) nb.hidden = !_ownCanEdit();
    }
    async function _fetchOwners() {
      const res = await fetch('/assets/owners');
      if (!res.ok) throw await MoriUI.httpError(res);
      _ownersCache = (await res.json()).owners || [];
    }
    async function loadOwners() {
      if (!ownersListEl) return;
      const U = window.MoriUI;
      const si = document.getElementById('own_search_icon');
      if (si && !si.innerHTML) si.innerHTML = U.icon('action_search');
      const x = document.getElementById('owner_modal_x');
      if (x && !x.innerHTML) x.innerHTML = U.icon('nav_close');
      if (!_ownerGrid) ownersListEl.innerHTML = U.loading(4);
      try {
        await _fetchOwners();
        _renderOwners();
        loadScopeCoverage();
      } catch (e) { _ownerGrid = null; U.errorInto(ownersListEl, e.message, loadOwners); }
    }
    document.getElementById('own_search')?.addEventListener('input', _debounce(_renderOwners));

    // ── 인증범위 태그·커버리지(#12) — KPI + 태그별 커버리지 배지 ─────────────────
    async function loadScopeCoverage() {
      const box = document.getElementById('scope_cov_box'), U = window.MoriUI;
      if (!box) return;
      try {
        const res = await fetch('/assets/scope-coverage');
        if (!res.ok) { box.innerHTML = ''; return; }
        const d = await res.json();
        const pct = (c) => (!c.assets ? 'none' : c.coverage_pct >= 90 ? 'good' : c.coverage_pct >= 60 ? 'partial' : 'poor');
        const is = d.in_scope || {};
        _ownKnownTags = d.known_tags || [];
        // 수집된 전체 자산 기준(B8)
        const noOwner = d.assets_without_owner ?? '-';   // 서버 값만 — 등록 목록(다른 모집단)으로 대신하지 않는다(J-22)
        box.innerHTML = U.kpis([                       // 4장 모두 아이콘 (review 2-11 — 예전엔 첫 장만)
            { label: tt('admin.own.kpi.total','담당자 등록 자산'), value: d.total_assets ?? 0, icon: 'infra_server', title: tt('ui.metric.assets_registered', ''),
              sub: d.collected_assets != null ? U.t('admin.own.kpi.total_sub', '수집된 자산 {n}대 가운데', { n: d.collected_assets }) : '' },
            { label: tt('admin.dyn.scope_cov','인증범위 커버리지'), value: is.assets ? is.coverage_pct : '-', unit: is.assets ? '%' : '',
              sub: `${is.monitored || 0} / ${is.assets || 0}`, tone: { good: 'success', partial: 'warning', poor: 'danger', none: '' }[pct(is)], icon: 'people_shield' },
            { label: tt('admin.own.kpi.uncovered','미커버 자산'), value: is.unmonitored || 0, tone: is.unmonitored ? 'danger' : '', icon: 'status_warning' },
            { label: tt('admin.own.kpi.no_owner','담당자 없음'), value: noOwner, tone: noOwner > 0 ? 'warning' : '', icon: 'people_user', title: tt('ui.metric.hosts_without_owner', '') },
          ])
          + '<div class="own-tags">' + ((d.tags || []).length
              ? d.tags.map((t) => U.statusBadge('coverage', pct(t), { label: `${t.tag} ${t.monitored}/${t.assets} (${t.coverage_pct}%)` })).join('')
              : `<span class="hint">${escapeHtml(tt('admin.own.scope_notag2','범위 태그가 붙은 자산이 없어요. 행의 ⋯ 메뉴 › 범위 태그 편집으로 지정하세요.'))}</span>`) + '</div>';
          // '읽는 법' 접이는 도움말 서랍(<template data-help="assets">)으로 옮겼다 (Phase B — 후보 §2-11)
      } catch (e) { box.innerHTML = ''; }
    }

    // 범위 태그 편집 — prompt() 대신 MoriUI.modal (B9). 칩을 누르면 입력칸에 덧붙인다.
    async function editScopeTags(host) {
      const U = MoriUI;
      const o = _ownersCache.find((x) => x.hostname === host) || {};
      const body = document.createElement('div');   // Node 로 만들어 칩 리스너를 직접 붙인다 (document 위임보다 안전)
      body.innerHTML = `<div class="field"><label for="scope_tags_in">${escapeHtml(tt('admin.own.col.tags','범위 태그'))}</label>`
        + `<input id="scope_tags_in" value="${escapeHtml((o.scope_tags || []).join(', '))}" /></div>`
        + `<p class="hint">${escapeHtml(tt('admin.own.scope_hint','쉼표로 구분해요. 아래 태그를 누르면 넣어져요.'))}</p>`
        + `<div class="ui-chips own-picks">${_ownKnownTags.map((t) => `<button type="button" class="ui-chip own-pick" data-tag="${escapeHtml(t)}" aria-pressed="false"><span class="plus" aria-hidden="true">+</span><b>${escapeHtml(t)}</b></button>`).join('')}</div>`;
      // 누를 수 있는 칩은 표 안의 읽기 전용 칩과 다르게: + 표시 · 28px · 이미 들어간 태그는 눌림(다시 누르면 뺌)
      const _cur = () => body.querySelector('#scope_tags_in').value.split(',').map((s) => s.trim()).filter(Boolean);
      const _syncPicks = () => { const cur = _cur(); body.querySelectorAll('[data-tag]').forEach((c) => c.setAttribute('aria-pressed', cur.includes(c.getAttribute('data-tag')) ? 'true' : 'false')); };
      body.addEventListener('click', (e) => {
        const c = e.target.closest('[data-tag]'); if (!c) return;
        const inp = body.querySelector('#scope_tags_in'), tag = c.getAttribute('data-tag');
        let cur = _cur();
        cur = cur.includes(tag) ? cur.filter((x) => x !== tag) : cur.concat(tag);
        inp.value = cur.join(', ');
        _syncPicks();
        inp.focus();
      });
      body.addEventListener('input', _syncPicks);
      _syncPicks();
      const val = await U.modal({ title: U.t('admin.own.scope_title', '{host} 범위 태그', { host }), body,
        actions: [{ label: tt('admin.dyn.cancel','취소'), kind: 'ghost', value: null },
                  { label: tt('admin.s.btn.save','저장'), kind: 'primary', value: (dlg) => dlg.querySelector('#scope_tags_in').value }] });
      if (val == null) return;
      try {
        const res = await fetch('/assets/owners', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ hostname: host, scope_tags: val }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _noteLine(ownNoticeEl, '', '');
        await loadOwners();
      } catch (e) { _noteLine(ownNoticeEl, 'danger', `${tt('admin.dyn.error_prefix','오류: ')}${e.message}`); }
    }

    // ── 등록 · 수정 모달 ──
    function _resetOwnerForm() {
      ownHostnameEl.value = ''; ownOwnerEl.value = ''; ownEmailEl.value = '';
      ownTeamEl.value = ''; ownCategoryEl.value = ''; ownImportanceEl.value = '';
      ownHostnameEl.readOnly = false;
      ownerFormTitleEl.setAttribute('data-i18n', 'admin.dyn.new_asset');   // 언어 전환 때도 제목을 따라가게
      ownerFormTitleEl.textContent = tt('admin.dyn.new_asset','새 자산 등록');
      _ownerSubmitLabel('admin.own.btn_add', '등록');   // 새 자산 = "등록", 고치기 = "저장" (review 2-11 — 예전 "등록 / 수정")
      _noteLine(ownerStatusEl, '', '');
    }
    function _ownerSubmitLabel(key, ko) { const b = document.getElementById('add_owner'); if (b) { b.setAttribute('data-i18n', key); b.textContent = tt(key, ko); } }
    function _openOwnerModal(focusEl) {
      MoriUI.showDialog(ownerModalEl);
      focusEl?.focus();
    }
    function _closeOwnerModal() { MoriUI.closeDialog(ownerModalEl); }
    async function editOwner(host) {
      let o = _ownersCache.find((x) => x.hostname === host);
      if (!o) { try { await _fetchOwners(); } catch (e) { /* 아래에서 안내 */ } o = _ownersCache.find((x) => x.hostname === host); }
      if (!o) { _noteLine(ownNoticeEl, 'warning', `'${host}' ${tt('admin.dyn.info_not_found','정보를 찾을 수 없습니다.')}`); return; }
      _resetOwnerForm();
      ownHostnameEl.value = o.hostname;
      ownHostnameEl.readOnly = true;
      ownOwnerEl.value = o.owner || '';
      ownEmailEl.value = o.email || '';
      ownTeamEl.value = o.team || '';
      ownCategoryEl.value = o.category || '';
      ownImportanceEl.value = o.importance || '';
      ownerFormTitleEl.removeAttribute('data-i18n');                       // 호스트명이 들어간 제목은 applyI18n 이 덮지 않게
      ownerFormTitleEl.textContent = tt('admin.own.edit_title', '{host} 수정', { host });
      _ownerSubmitLabel('admin.s.btn.save', '저장');
      _openOwnerModal(ownOwnerEl);
    }
    document.getElementById('own_new_btn')?.addEventListener('click', () => { _resetOwnerForm(); _openOwnerModal(ownHostnameEl); });
    document.getElementById('cancel_edit_owner')?.addEventListener('click', _closeOwnerModal);
    document.getElementById('owner_modal_x')?.addEventListener('click', _closeOwnerModal);
    ownerModalEl?.addEventListener('close', _resetOwnerForm);
    if (ownerModalEl) MoriUI.backdropClose(ownerModalEl, _closeOwnerModal);   // 안에서 끌어 밖에서 놓으면 닫지 않음

    async function deleteOwner(host) {
      const U = MoriUI;
      const ok = await U.confirm({ danger: true, title: tt('admin.own.delete_title','자산 정보 삭제'),
        body: U.t('admin.own.confirm_delete', "'{host}' 자산 정보를 삭제할까요? 담당자 · 분류 · 범위 태그가 지워지고 되돌릴 수 없어요.", { host }),
        okLabel: tt('admin.dyn.delete','삭제') });
      if (!ok) return;
      try {
        const res = await fetch(`/assets/owners/${encodeURIComponent(host)}`, { method: 'DELETE' });
        if (!res.ok) { _noteLine(ownNoticeEl, 'danger', `${tt('admin.dyn.delete_fail_prefix','삭제 실패: ')}${await MoriUI.respDetail(res)}`); return; }   // B9
        _noteLine(ownNoticeEl, '', '');
        await loadOwners();
      } catch (e) { _noteLine(ownNoticeEl, 'danger', `${tt('admin.dyn.delete_fail_prefix','삭제 실패: ')}${e.message}`); }
    }

    const addOwnerBtn = document.getElementById('add_owner');
    addOwnerBtn?.addEventListener('click', async () => {
      const hostname = ownHostnameEl.value.trim();
      if (!hostname) { _noteLine(ownerStatusEl, 'warning', tt('admin.dyn.enter_hostname','호스트명을 입력하세요.')); ownHostnameEl.focus(); return; }
      _noteLine(ownerStatusEl, 'info', tt('admin.dyn.saving','저장 중…'));
      addOwnerBtn.disabled = true;
      try {
        const res = await fetch('/assets/owners', {
          method: 'POST', headers: {'Content-Type':'application/json'},
          body: JSON.stringify({
            hostname,
            owner: ownOwnerEl.value.trim(),
            email: ownEmailEl.value.trim(),
            team: ownTeamEl.value.trim(),
            category: ownCategoryEl.value.trim(),
            importance: ownImportanceEl.value,
          })
        });
        if (!res.ok) throw await MoriUI.httpError(res);
        _closeOwnerModal();
        _noteLine(ownNoticeEl, 'success', tt('admin.dyn.save_done','저장 완료 ').trim());
        await loadOwners();
      } catch(e) { _noteLine(ownerStatusEl, 'danger', `${tt('admin.dyn.error_prefix','오류: ')}${e.message}`); }
      finally { addOwnerBtn.disabled = false; }
    });
    document.getElementById('reload_owners')?.addEventListener('click', () => { _noteLine(ownNoticeEl, '', ''); loadOwners(); });

    // ── Webhooks ───────────────────────────────────────────────────────────
    // #redesign-georu 7단계 — 공용 표 + data-wh-* 위임(인라인 onclick 없음) · 주소 가림(D8) · MoriUI.confirm
    let _whRows = [], _whGrid = null;
    // D8: 주소 자체가 비밀이다 → scheme://host/ + 첫 경로 조각 4자 + … + 끝 4자. 전체는 title 에도 넣지 않는다
    function _maskWebhook(url) {
      const s = String(url || '');
      try {
        const u = new URL(s);
        const first = (u.pathname.split('/').filter(Boolean)[0] || '').slice(0, 4);
        return `${u.protocol}//${u.host}/${first}…${s.length > 12 ? s.slice(-4) : ''}`;
      } catch (_) {
        return s.length > 12 ? `${s.slice(0, 8)}…${s.slice(-4)}` : '…';
      }
    }
    function _whColumns() {
      return [
        { key: 'name', label: tt('admin.set.wh.col.name', '채널'), sortable: true, primary: true, render: (w) => `<strong>${escapeHtml(w.name || '-')}</strong>` },
        { key: 'url', label: tt('admin.set.wh.col.url', '주소'), secondary: true, render: (w) => `<span class="mono">${escapeHtml(_maskWebhook(w.url))}</span>` },
        { key: 'created_at', label: tt('admin.dyn.col.created', '등록일'), sortable: true, cls: 'muted nowrap', render: (w) => escapeHtml(formatTime(w.created_at)) },
        { key: '_act', label: '', action: true, cls: 'nowrap', render: (w) => {   // 빈 머리 → 낭독 글자 '동작' (axe empty-table-header)
          const id = escapeHtml(w.id);   // data- 속성 값 (HTML 컨텍스트 → escape 로 충분)
          return `<button type="button" class="ui-btn sm" data-wh-test data-wh-id="${id}">${escapeHtml(tt('admin.dyn.test', '테스트'))}</button>`
            + ` <button type="button" class="ui-btn sm ghost danger-text" data-wh-del data-wh-id="${id}">${escapeHtml(tt('admin.dyn.delete', '삭제'))}</button>`;
        } },
      ];
    }
    function _renderWebhooks() {
      const U = MoriUI; if (!webhooksListEl) return;
      const empty = tt('admin.dyn.none_webhooks', '등록된 webhook 없음');
      if (_whGrid) _whGrid.setRows(_whRows, false, { empty });
      else _whGrid = U.table(webhooksListEl, _whColumns(), { rows: _whRows, empty, emptyIcon: 'inbox', mobile: 'cards', caption: tt('admin.h.slack', 'Slack Webhook 관리') });
    }
    async function loadWebhooks() {
      const U = window.MoriUI;
      if (webhooksListEl && !_whGrid) webhooksListEl.innerHTML = U.loading(2);
      try {
        const res = await fetch('/webhooks');
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        _whRows = data.webhooks || [];
        _renderWebhooks();
      } catch (e) {
        _whGrid = null;
        U.errorInto(webhooksListEl, e.message, loadWebhooks);
      }
    }
    async function testWebhook(id, btn) {
      if (btn) btn.disabled = true;
      _noteLine(webhookStatusEl, 'info', tt('admin.dyn.sending', '전송 중…'));
      try {
        const res = await fetch(`/webhooks/${encodeURIComponent(id)}/test`, { method: 'POST' });
        if (res.ok) _noteLine(webhookStatusEl, 'success', tt('admin.set.wh.test_ok', '테스트 메시지를 보냈습니다.'));
        else _noteLine(webhookStatusEl, 'danger', `${tt('admin.set.wh.test_fail', '보내지 못했습니다')}: ${await MoriUI.respDetail(res)}`);   // 서버 사유(slack delivery failed: …)를 보인다
      } catch (e) {
        _noteLine(webhookStatusEl, 'danger', `${tt('admin.set.wh.test_fail', '보내지 못했습니다')}: ${e.message}`);
      } finally {
        if (btn) btn.disabled = false;
      }
    }
    async function deleteWebhook(id, btn) {
      const w = _whRows.find((x) => String(x.id) === String(id)) || { name: '' };
      const ok = await MoriUI.confirm({
        title: tt('admin.set.wh.del_title', 'Webhook 삭제'),
        body: tt('admin.set.wh.del_body', '"{name}" 로 더는 알림을 보내지 않아요.', { name: w.name || '' }),
        danger: true, okLabel: tt('admin.dyn.delete', '삭제'),
      });
      if (!ok) return;
      if (btn) btn.disabled = true;
      try {
        const res = await fetch(`/webhooks/${encodeURIComponent(id)}`, { method: 'DELETE' });
        if (!res.ok) throw await MoriUI.httpError(res);
        _noteLine(webhookStatusEl, '', '');
        await loadWebhooks();
      } catch (e) {
        _noteLine(webhookStatusEl, 'danger', `${tt('admin.set.wh.del_fail', '삭제하지 못했습니다')}: ${e.message}`);
        if (btn) btn.disabled = false;
      }
    }
    // 위임 — 표를 다시 그려도 남는다
    webhooksListEl?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-wh-id]'); if (!b) return;
      const id = b.getAttribute('data-wh-id');
      if (b.hasAttribute('data-wh-test')) testWebhook(id, b); else if (b.hasAttribute('data-wh-del')) deleteWebhook(id, b);
    });
    document.getElementById('add_webhook')?.addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      const url = whUrlEl.value.trim();
      if (!url) { _noteLine(webhookStatusEl, 'warning', tt('admin.dyn.enter_url', 'URL을 입력하세요.')); whUrlEl.focus(); return; }
      _noteLine(webhookStatusEl, 'info', tt('admin.dyn.adding', '추가 중…'));
      btn.disabled = true;
      try {
        const res = await fetch('/webhooks', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: whNameEl.value.trim() || 'Slack Webhook', url }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        whNameEl.value = ''; whUrlEl.value = '';
        _noteLine(webhookStatusEl, 'success', tt('admin.set.wh.added', '추가했습니다.'));
        await loadWebhooks();
      } catch (err) {
        _noteLine(webhookStatusEl, 'danger', `${tt('admin.set.wh.add_fail', '추가하지 못했습니다')}: ${err.message}`);
      } finally {
        btn.disabled = false;
      }
    });
    document.getElementById('reload_webhooks')?.addEventListener('click', () => { _noteLine(webhookStatusEl, '', ''); loadWebhooks(); });

    // ── Guide Editor ───────────────────────────────────────────────────────
    const guideEditSelectEl = document.getElementById('guide_edit_select');
    const guideEditTitleEl = document.getElementById('guide_edit_title');
    const guideEditContentEl = document.getElementById('guide_edit_content');
    const guideEditStatusEl = document.getElementById('guide_edit_status');

    // #redesign-georu 7단계 — 선택 목록은 userDashboardGuideLabels(8종)로 채운다(B8). 편집 대상은 늘 한국어 원문(B7: ?lang=ko).
    let _guideCurrentId = '', _guideUpdatedAt = null, _guideDirty = false;
    function _fillGuideSelect() {             // 언어 전환 때 고른 값을 지키며 다시 채운다
      if (!guideEditSelectEl) return;
      const cur = guideEditSelectEl.value || _guideCurrentId;
      guideEditSelectEl.innerHTML = Object.entries(userDashboardGuideLabels || {}).map(([id, ko]) =>
        `<option value="${escapeHtml(id)}">${escapeHtml(tt('admin.dyn.pref.user_guide.' + id, ko))}</option>`).join('');
      if (cur && Object.prototype.hasOwnProperty.call(userDashboardGuideLabels || {}, cur)) guideEditSelectEl.value = cur;
      const note = document.getElementById('guide_lang_note');
      if (note) note.innerHTML = MoriUI.alert('info', tt('admin.set.guide.lang_note', '여기서는 한국어 본문을 고쳐요. 저장하면 영어 화면에도 이 글이 그대로 보여요.'));
    }
    function _renderGuideState() {            // 기본 내용이면 칩, 고친 글이면 마지막 저장 시각
      if (!guideEditStatusEl) return;
      if (_guideUpdatedAt) guideEditStatusEl.textContent = tt('admin.set.guide.saved_at', '마지막 저장: {t}', { t: formatTime(_guideUpdatedAt) });
      else guideEditStatusEl.innerHTML = MoriUI.chip(tt('admin.set.guide.default_chip', '기본 내용'));
    }
    // 고친 뒤 저장하지 않고 다른 가이드를 고르면 내용이 사라진다 → 확인
    async function _guideConfirmDiscard() {
      if (!_guideDirty) return true;
      return MoriUI.confirm({ title: tt('admin.set.guide.discard_title', '저장하지 않은 내용'),
        body: tt('admin.set.guide.discard_body', '고친 내용이 사라져요. 계속할까요?'), danger: true });
    }
    async function loadGuideForEdit(guideId) {
      if (!guideId) return;
      _noteLine(guideEditStatusEl, 'info', tt('admin.set.guide.loading', '불러오는 중…'));
      try {
        const res = await fetch(`/guides/${encodeURIComponent(guideId)}?lang=ko`);   // B7: 쿠키 언어(en)를 따르지 않게
        if (!res.ok) throw await MoriUI.httpError(res);
        const g = await res.json();
        guideEditTitleEl.value = g.title || '';
        guideEditContentEl.value = g.content || '';
        _guideCurrentId = guideId; _guideUpdatedAt = g.updated_at || null; _guideDirty = false;
        _renderGuideState();
        if (MoriUI.panel.isOpen('preview')) _guidePreviewRender();
      } catch (e) { _noteLine(guideEditStatusEl, 'danger', `${tt('admin.set.guide.load_fail', '가이드를 불러오지 못했습니다')}: ${e.message}`); }
    }

    _fillGuideSelect();                        // 설정 탭 로더(loadGuideForEdit(guideEditSelectEl.value))가 값을 읽기 전에 채운다
    [guideEditTitleEl, guideEditContentEl].forEach((el) => el?.addEventListener('input', () => { _guideDirty = true; }));
    // 마크다운 미리보기 — 오른쪽 패널(Phase B, 후보 §2-14). 사용자 가이드 화면과 같은 렌더러 · .ui-prose. 열려 있는 동안 고치면 바로 다시 그림
    function _guidePreviewRender() {
      const el = document.getElementById('guide_preview'); if (!el || !guideEditContentEl) return;
      el.innerHTML = window.MoriMarkdown ? window.MoriMarkdown.render(guideEditContentEl.value)
        : `<pre class="ui-code">${escapeHtml(guideEditContentEl.value)}</pre>`;   // 렌더러가 없으면 원문 그대로(escape)
      el.querySelectorAll('pre, .ui-table-wrap').forEach((x) => { x.tabIndex = 0; });   // 가로로 넘치는 코드 · 표를 키보드로 스크롤 (axe scrollable-region-focusable)
      const title = (guideEditTitleEl?.value || '').trim();
      MoriUI.panel.title('preview', tt('admin.set.guide.preview_title', '미리보기') + (title ? ' · ' + title : ''));
    }
    MoriUI.panel.on('preview', 'open', _guidePreviewRender);
    const _guidePreviewLive = _debounce(() => { if (MoriUI.panel.isOpen('preview')) _guidePreviewRender(); }, 200);
    [guideEditTitleEl, guideEditContentEl].forEach((el) => el?.addEventListener('input', _guidePreviewLive));
    document.getElementById('guide_edit_load')?.addEventListener('click', async () => {
      if (!(await _guideConfirmDiscard())) return;
      loadGuideForEdit(guideEditSelectEl.value);
    });
    guideEditSelectEl?.addEventListener('change', async () => {
      if (!(await _guideConfirmDiscard())) { if (_guideCurrentId) guideEditSelectEl.value = _guideCurrentId; return; }
      loadGuideForEdit(guideEditSelectEl.value);
    });
    document.getElementById('guide_edit_save')?.addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      const guideId = guideEditSelectEl.value;
      const title = guideEditTitleEl.value.trim();
      const content = guideEditContentEl.value;
      if (!title) { _noteLine(guideEditStatusEl, 'warning', tt('admin.set.guide.enter_title', '제목을 입력하세요.')); guideEditTitleEl.focus(); return; }
      // 기본 내용(updated_at 없음)을 처음 덮을 때만 확인 — 이미 고친 글은 바로 저장
      if (!_guideUpdatedAt && guideId === _guideCurrentId) {
        const ok = await MoriUI.confirm({ title: tt('admin.set.guide.overwrite_title', '기본 내용 덮어쓰기'),
          body: tt('admin.set.guide.lang_note', '여기서는 한국어 본문을 고쳐요. 저장하면 영어 화면에도 이 글이 그대로 보여요.') + ' '
            + tt('admin.set.guide.overwrite_body', '기본 가이드를 이 내용으로 바꿔요. 되돌리는 기능은 없어요.'),
          okLabel: tt('ui.save', '저장') });
        if (!ok) return;
      }
      _noteLine(guideEditStatusEl, 'info', tt('ui.saving', '저장 중…'));
      btn.disabled = true;
      try {
        const res = await fetch(`/guides/${encodeURIComponent(guideId)}`, {
          method: 'PUT', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({title, content}),
        });
        if (!res.ok) throw await MoriUI.httpError(res);
        const g = await res.json().catch(() => ({}));
        _guideCurrentId = guideId; _guideUpdatedAt = g.updated_at || new Date().toISOString(); _guideDirty = false;
        _noteLine(guideEditStatusEl, 'success', tt('admin.set.guide.saved', '저장했습니다.'));
      } catch (err) {
        _noteLine(guideEditStatusEl, 'danger', `${tt('admin.set.guide.save_fail', '저장하지 못했습니다')}: ${err.message}`);
      } finally {
        btn.disabled = false;
      }
    });

    // ── 7단계 — 하위 탭 (공용 MoriUI.tabs: 클릭 · ←→ · Home · End, 로빙 tabindex, 숨긴 탭은 건너뜀). 권한 탭도 같이 쓴다 ──
    // 하위 탭마다 독 자리 — 개발 도구 = [요청 · 응답], 가이드 편집 = [미리보기] (독은 탭 단위라 하위 탭은 자리(setSlot)로 바꿔 끼운다)
    const _SET_SLOTS = {
      dev: { panel: 'request', labelKey: 'admin.set.dev.dock', label: '요청 · 응답', icon: 'nav_list' },
      guides: { panel: 'preview', labelKey: 'admin.set.guide.preview_btn', label: '미리보기', icon: 'nav_book' },
    };
    function _setDockSlots(name) {
      Object.keys(_SET_SLOTS).forEach((k) => MoriUI.dock.removeSlot('set_' + k));
      const cur = MoriUI.panel.current();
      if (cur && Object.keys(_SET_SLOTS).some((k) => _SET_SLOTS[k].panel === cur && k !== name)) MoriUI.panel.close();   // 다른 하위 탭의 패널은 닫는다
      const c = _SET_SLOTS[name]; if (!c) return;
      MoriUI.dock.setSlot('set_' + name, { labelKey: c.labelKey, label: c.label, icon: c.icon, tabs: ['settings'], panel: c.panel, order: 10,
        onClick: (b) => MoriUI.panel.toggle(c.panel, { opener: b }) });
    }
    const _setShow = MoriUI.tabs('set_tabs', { attr: 'data-set-tab', onShow: _setDockSlots });
    // 설정 탭 — 언어 전환 때 다시 받지 않고 글자만 다시 그린다 (onLangChange 의 settings 분기에서 부른다)
    function _settingsRelang() {
      renderDashboardPreferences(true);
      renderGuideButtons(guideExamplesEl, guideExamples);
      _fillGuideSelect();
      _renderGuideState();
      if (_whGrid) _whGrid.setColumns(_whColumns(), { empty: tt('admin.dyn.none_webhooks', '등록된 webhook 없음'), caption: tt('admin.h.slack', 'Slack Webhook 관리') });
    }

    /* ── Admin Tab switching ──────────────────────────────── */
    const _tabLoaded = {};                       // 탭별 "처음 한 번 받았음" (#redesign-georu 7단계 §4-6). 새로고침 버튼은 로더를 직접 부른다
    function switchAdminTab(tab) {
      document.querySelectorAll('.atab-panel').forEach(el => el.classList.remove('active'));
      // 상단 탭 + 하단 탭 모두 active 동기화
      document.querySelectorAll('#admin_tabs_nav button, #admin_bottom_nav button').forEach(btn => btn.classList.remove('active'));
      const panel = document.getElementById('atab_' + tab);
      if (panel) panel.classList.add('active');
      document.querySelectorAll('[data-atab="' + tab + '"]').forEach(btn => btn.classList.add('active'));
      window.scrollTo({ top: 0, behavior: 'smooth' });
      // 탭별 lazy 로더 dispatch — #redesign-georu 7단계: 현황 · 설정은 "처음 한 번 + 명시적 새로고침"(_tabLoaded)
      if (tab === 'logs') { loadUnifiedLog(); }
      if (tab === 'remediation') { loadAdminRemediation(); }
      if (tab === 'assets') { _ownerGrid = null; loadOwners(); }   // B8 — 언어를 바꿀 때도 열 이름 · 칩을 다시 그림
      if (tab === 'overview') { if (!_tabLoaded.overview || _overviewIsStale()) loadOverviewTab(); else if (_ovLang !== window.lang) _rerenderOverview(); }   // 받은 지 1분이 지났으면 새로, 아니고 언어만 바뀌었으면 들고 있는 데이터로 다시 그림
      if (tab === 'settings' && !_tabLoaded.settings) { _tabLoaded.settings = true; loadDashboardPreferences(); loadCatalog(); loadWebhooks(); loadGuideForEdit(guideEditSelectEl.value); }
      // 권한: 처음 한 번만(저장 안 한 행렬 · 체크가 탭을 오가도 남게 — §3-5). 가입 요청만은 들어올 때마다(대기 건수가 바뀌는 유일한 데이터 — §4-6)
      if (tab === 'access') { if (!_tabLoaded.access) { _tabLoaded.access = true; _loadAccessTab(); } else loadSignupRequests(); }
    }
    // 권한 하위 탭 4개 (D7). admin 이 아니면 applyAdminRoleTabs 가 users · policy 를 숨긴다
    const _accShow = MoriUI.tabs('acc_tabs', { attr: 'data-acc-tab' });
    function _loadAccessTab() {                  // 역할에 맞는 것만 — admin 전용 API 는 security 에게 부르지 않는다(B12 · B17)
      loadSignupRequests(); loadRolePermissions(); loadUserTabPermissions();
      if (_adminCurrentRole === 'admin') { loadLdapUsers(); loadAccountViewRoles(); loadAccountCollection(); }
      // admin 이 아니면 admin 전용 하위 탭(사용자 · 정책)은 applyAdminRoleTabs 가 숨긴다 — 가짜 기본값을 그리지 않게 받지도 않는다
    }
    // 언어 전환 — 권한 탭은 다시 받지 않고 그린다(행렬 · 열람 역할은 체크 상태를 지킨다)
    function _accessRelang() {
      if (!_tabLoaded.access) return;
      _renderRolePerm(true);
      if (_utGrid) _utGrid.setColumns(_utColumns(), _utOpts());
      if (_adminCurrentRole === 'admin') { _renderAcctRoles(true); _acctColRenderHint(); }
      _signupRelang();                                                        // 다시 받지 않고 열 · 글자만
      if (_adminCurrentRole === 'admin') _ldapRelang();
    }

    // i18n: refresh the active admin tab's dynamic content when the language changes
    window.onLangChange = function() {
      const activePanel = document.querySelector('.atab-panel.active');
      const tab = activePanel ? activePanel.id.replace('atab_', '') : 'overview';
      try {
        // 설정: 다시 받지 않고 글자만 — 어느 탭에 있든 먼저 (가이드 select · 예시 버튼 · webhook 열). aria-label 은 applyI18n(data-i18n-aria) 이 한다
        _settingsRelang();
        // B4: 현황은 다시 받지 않고(스크롤도 튀지 않게) 들고 있는 데이터로 KPI · 표 · 온보딩 · 데이터 현황을 다시 그린다
        if (tab === 'overview') { _rerenderOverview(); return; }
        if (tab === 'settings') return;
        if (tab === 'access') { _accessRelang(); return; }   // 저장 안 한 체크를 잃지 않게 다시 받지 않는다
        switchAdminTab(tab);   // logs · remediation · assets 는 지금처럼 다시 받는다
      } catch (e) { /* best-effort */ }
    };

    // ── 계정 메뉴 — 여닫기 · Esc · aria-expanded 는 셸 공용(shell.js MoriShell · MoriUI.menu). 채우기는 applyAdminRoleTabs 의 setAccount ──

    // ── 권한 › 가입 요청 ── #redesign-georu 7단계 §3-3: 공용 표 + 승인 모달 · 결과 모달 (S1 · S2b)
    // 이름 · 메일 · 사유 등은 **공개 가입 폼**에서 온다 → 표는 전부 escapeHtml, 모달 값은 textContent 만.
    // 행 버튼은 목록에 위임하고 data-k(_signupRows 의 번호)로 행 객체를 찾는다 — id 를 HTML 속성 → JS 문자열로 되읽지 않는다
    const signupListEl = document.getElementById('signup_requests_list');
    const signupStatusEl = document.getElementById('signup_requests_status');
    const _SIGNUP_ROLES = ['user', 'helpdesk', 'monitor', 'auditor', 'security', 'admin'];   // 서버 _SIGNUP_ROLES 와 같은 6종
    let _signupGrid = null, _signupRows = [];
    // [[이름표, 값(글자 또는 Node)]] → dl.ui-desc (값은 textContent)
    function _descList(pairs) {
      const dl = document.createElement('dl'); dl.className = 'ui-desc';
      pairs.forEach(([k, v]) => {
        const dt = document.createElement('dt'); dt.textContent = k;
        const dd = document.createElement('dd');
        if (v instanceof Node) dd.appendChild(v); else dd.textContent = v == null || v === '' ? '-' : String(v);
        dl.append(dt, dd);
      });
      return dl;
    }
    // 모달 안 입력칸 하나 (.field) — [감싼 div, 입력 요소]
    function _fieldEl(labelText, control) {
      const f = document.createElement('div'); f.className = 'field';
      const id = 'accf_' + Math.random().toString(36).slice(2, 8);
      const l = document.createElement('label'); l.setAttribute('for', id); l.textContent = labelText;
      control.id = id; f.append(l, control);
      return f;
    }
    const _roleOptLabel = (r) => _adminRoleLabel(r) + ' (' + r + ')';   // 글자 — 쓰는 곳이 textContent · escapeHtml
    function _signupColumns() {
      return [
        { key: 'name', label: tt('admin.acc.su.col.applicant', '신청자'), sortable: true, primary: true,
          render: (r) => `<strong>${escapeHtml(r.name || '-')}</strong><span class="sub mono">@${escapeHtml(r.username || '-')}</span>` },
        { key: 'email', label: tt('admin.s.lbl.email', '이메일'), secondary: true, render: (r) => escapeHtml(r.email || '-') },
        { key: 'department', label: tt('admin.acc.su.col.dept', '부서'), render: (r) => escapeHtml(r.department || '-') },
        { key: 'reason', label: tt('admin.acc.su.col.reason', '사유'),
          render: (r) => `<span class="clip wide" title="${escapeHtml(r.reason || '')}">${escapeHtml(r.reason || tt('admin.dyn.no_reason', '(사유 없음)'))}</span>` },
        { key: 'created_at', label: tt('admin.dyn.col.created', '등록일'), sortable: true, cls: 'muted nowrap', render: (r) => escapeHtml(formatTime(r.created_at)) },
        { key: '_act', label: tt('admin.onb.col.actions', '동작'), cls: 'nowrap', action: true,
          render: (r) => { const k = _signupRows.indexOf(r);
            return `<button type="button" class="ui-btn sm primary" data-su="approve" data-k="${k}">${escapeHtml(tt('admin.dyn.approve', '승인'))}</button> `
              + `<button type="button" class="ui-btn sm ghost" data-su="reject" data-k="${k}">${escapeHtml(tt('admin.dyn.reject', '거절'))}</button>`; } },
      ];
    }
    // 할 일 없음 → 체크 아이콘(초록) — 돋보기는 '검색 결과 없음' 뜻 (review 2-12)
    const _signupOpts = () => ({ empty: tt('admin.dyn.none_signup_pending', '처리할 가입 요청이 없습니다.'), emptyIcon: 'check', mobile: 'cards', caption: tt('admin.h.signup_requests', '가입 요청 관리') });
    async function loadSignupRequests() {
      const U = MoriUI; if (!signupListEl) return;
      if (!_signupGrid) signupListEl.innerHTML = U.loading(2);
      try {
        const res = await fetch('/auth/signup-requests');
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        // 처리 대기(pending)만 — 승인한 계정은 사용자(LDAP) 탭, 이력은 감사 로그에서
        _signupRows = (Array.isArray(data.requests) ? data.requests : []).filter((r) => r && r.status === 'pending');
        const cnt = document.getElementById('acc_signup_cnt');
        if (cnt) { cnt.textContent = String(_signupRows.length); cnt.hidden = !_signupRows.length; }
        const o = _signupOpts();
        if (_signupGrid) _signupGrid.setData(_signupColumns(), _signupRows, Object.assign({ keepPage: true }, o));   // 한 번만 그린다
        else _signupGrid = U.table(signupListEl, _signupColumns(), Object.assign({ rows: _signupRows }, o));
      } catch (e) {
        _signupGrid = null;
        U.errorInto(signupListEl, e.message, loadSignupRequests);
      }
    }
    // 언어 전환 — 들고 있는 행으로 열 이름 · 버튼 글자만 다시 그린다 (_accessRelang 이 부른다)
    function _signupRelang() { if (_signupGrid) _signupGrid.setColumns(_signupColumns(), _signupOpts()); else loadSignupRequests(); }
    signupListEl?.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-su]'); if (!b) return;
      const r = _signupRows[Number(b.getAttribute('data-k'))]; if (!r) return;
      if (b.getAttribute('data-su') === 'approve') _approveSignup(r); else _rejectSignup(r);
    });
    // 승인 모달 — 역할 · 초기 비밀번호를 고른다. PATCH 는 모달이 닫힌 뒤(값 함수는 {role, password} 만 돌려준다)
    async function _approveSignup(r) {
      const U = MoriUI;
      const roles = _adminCurrentRole === 'admin' ? _SIGNUP_ROLES : _SIGNUP_ROLES.filter((x) => x !== 'admin');   // D2: admin 부여는 admin 만
      const wrap = document.createElement('div');
      wrap.appendChild(_descList([
        [tt('admin.acc.su.col.applicant', '신청자'), r.name],
        [tt('admin.acc.su.username', '아이디'), r.username],
        [tt('admin.s.lbl.email', '이메일'), r.email],
        [tt('admin.acc.su.col.dept', '부서'), r.department],
        [tt('admin.acc.su.col.reason', '사유'), r.reason || tt('admin.dyn.no_reason', '(사유 없음)')],
      ]));
      const sel = document.createElement('select');
      roles.forEach((x) => { const o = document.createElement('option'); o.value = x; o.textContent = _roleOptLabel(x); sel.appendChild(o); });
      sel.value = 'user';
      const pw = document.createElement('input'); pw.type = 'password'; pw.autocomplete = 'new-password';
      pw.placeholder = tt('admin.dyn.signup.pw_ph', '초기 PW(비우면 자동)');
      const form = document.createElement('div'); form.className = 'acc-form';
      form.append(_fieldEl(tt('admin.dyn.signup.role', '부여 역할'), sel), _fieldEl(tt('admin.dyn.signup.initpw', '초기 비밀번호'), pw));
      const warn = document.createElement('div'); warn.hidden = true;
      warn.innerHTML = U.alert('warning', tt('admin.acc.su.priv_warn', '이 역할은 권한 관리 화면을 쓸 수 있어요. 신청자를 확인했나요?'));
      wrap.append(form, warn);
      const done = U.modal({
        title: tt('admin.acc.su.approve_title', '가입 승인'), body: wrap,
        actions: [
          { label: tt('ui.cancel', '취소'), kind: 'ghost', value: null },
          { label: tt('admin.dyn.approve', '승인'), kind: 'primary', value: () => ({ role: sel.value, password: pw.value.trim() }) },
        ],
      });
      const okBtn = wrap.closest('dialog')?.querySelector('[data-act="1"]');   // modal 은 열면서 바로 DOM 에 붙는다
      const sync = () => {   // admin · security 를 고르면 경고 + 버튼 글자 "{role} 로 승인"
        const priv = sel.value === 'admin' || sel.value === 'security';
        warn.hidden = !priv;
        if (okBtn) okBtn.textContent = priv ? U.t('admin.acc.su.approve_as', '{role} 로 승인', { role: _adminRoleLabel(sel.value) }) : tt('admin.dyn.approve', '승인');
      };
      sel.addEventListener('change', sync); sync();
      const v = await done;
      if (v) await handleSignupRequest(r, 'approved', v);
    }
    async function _rejectSignup(r) {
      const U = MoriUI;
      const ok = await U.confirm({
        title: tt('admin.acc.su.reject_title', '가입 요청 거절'), danger: true, okLabel: tt('admin.dyn.reject', '거절'),
        body: U.t('admin.acc.su.reject_body', '{name}({email}) 님의 요청을 거절해요. 신청자에게 따로 알리지 않아요.', { name: r.name || '-', email: r.email || '-' }),
      });
      if (ok) await handleSignupRequest(r, 'rejected');
    }
    // r = 행 객체(예전 서명의 id 가 아니다). extra = 승인 모달의 {role, password}
    async function handleSignupRequest(r, status, extra) {
      if (!r || !r.id) return;
      _noteLine(signupStatusEl, 'info', tt('admin.dyn.processing', '처리 중…'));
      const body = { status };
      if (status === 'approved') {
        body.role = (extra && extra.role) || 'user';
        if (extra && extra.password) body.password = extra.password;
      }
      try {
        const res = await fetch('/auth/signup-requests/' + encodeURIComponent(r.id), {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
        });
        if (!res.ok) throw await MoriUI.httpError(res);   // 409 이미 있는 계정 · 502 LDAP 생성 실패 · 403(D2) 의 detail 그대로
        const data = await res.json();
        _noteLine(signupStatusEl, 'success', status === 'approved' ? tt('admin.dyn.approve_done', '승인 완료') : tt('admin.dyn.reject_done', '거절 완료'));
        loadSignupRequests();
        if (status === 'approved' && data && data.username) await _showSignupResult(data);
      } catch (e) {
        _noteLine(signupStatusEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`);
      }
    }
    // 승인 결과 — 초기 비밀번호는 이때 한 번만 보인다 → 바깥 클릭 · Esc 로 닫히지 않게(dismissible:false). 값은 전부 textContent (S2b)
    function _showSignupResult(data) {
      const U = MoriUI;
      const wrap = document.createElement('div');
      const role = document.createElement('span'); role.innerHTML = U.chip(_adminRoleLabel(data.role || 'user'));   // chip 은 글자를 escape 한다
      const backend = data.backend === 'ldap' ? tt('admin.acc.su.backend.ldap', 'LDAP 디렉터리') : tt('admin.acc.su.backend.local', '로컬 계정');
      wrap.appendChild(_descList([
        [tt('admin.acc.su.username', '아이디'), data.username],
        [tt('admin.dyn.signup.role', '부여 역할'), role],
        [tt('admin.acc.su.backend', '계정 위치'), backend],
      ]));
      const lbl = document.createElement('p'); lbl.className = 'hint acc-pw-label'; lbl.textContent = tt('admin.dyn.signup.initpw', '초기 비밀번호');
      const row = document.createElement('div'); row.className = 'acc-pw';
      const pre = document.createElement('pre'); pre.className = 'ui-code'; pre.textContent = String(data.initial_password || '');
      const copy = document.createElement('button'); copy.type = 'button'; copy.className = 'ui-btn sm'; copy.textContent = tt('ui.copy', '복사');
      copy.addEventListener('click', () => {
        const ok = () => { copy.textContent = tt('ui.copied', '복사됨'); };
        const fail = () => { const sel = window.getSelection(); const rg = document.createRange(); rg.selectNodeContents(pre); sel.removeAllRanges(); sel.addRange(rg);
          copy.textContent = tt('admin.acc.copy_fail', '직접 선택해 복사하세요'); };
        try { navigator.clipboard.writeText(pre.textContent).then(ok, fail); } catch (e) { fail(); }
      });
      row.append(pre, copy);
      const notes = document.createElement('div'); notes.className = 'acc-notes';
      notes.innerHTML = U.alert('warning', tt('admin.dyn.signup.copy_note', '사용자에게 전달하세요. 이 비밀번호는 지금 한 번만 보여요.'))
        + (data.backend === 'local' ? U.alert('info', tt('admin.acc.su.local_note', '로컬 계정이라 서버를 다시 시작하면 사라져요. 계속 쓰려면 LDAP 을 켜세요.')) : '');
      wrap.append(lbl, row, notes);
      return U.modal({
        title: tt('admin.dyn.approve_done', '승인 완료'), dismissible: false, body: wrap,
        actions: [{ label: tt('admin.acc.su.pw_done', '전달했어요'), kind: 'primary', value: true }],
      });
    }
    document.getElementById('reload_signup_requests')?.addEventListener('click', loadSignupRequests);

    // ── 권한 › 사용자(LDAP) ── #redesign-georu 7단계 §3-4: admin 전용. 공용 표 + 추가 모달 + 확인 창(confirm · prompt 대신 MoriUI)
    // 행은 data-k(_ldapAll 의 번호)로 찾는다 — uid 를 인라인 처리기 문자열에 넣지 않는다(S2c). LDAP 이 꺼져 있으면 /admin/ldap/users 를 부르지 않는다(409 회피)
    const ldapListEl = document.getElementById('ldap_users_list');
    const ldapStatusMsgEl = document.getElementById('ldap_users_status');
    const ldapAddModalEl = document.getElementById('ldap_add_modal');
    let _ldapRoles = _SIGNUP_ROLES.slice();
    let _ldapGrid = null, _ldapAll = [], _ldapRows = [];
    let _ldapGroups = [];   // 서비스 그룹(groupOfNames) — Zabbix JIT 등 같은 LDAP 을 보는 서비스의 권한 단위
    // 서버 default_local_users 의 이름(L4) — 같은 uid 를 LDAP 으로 만들거나 바꾸면 내장 계정이 덮인다. 서버도 409 로 막는다
    const _LDAP_BUILTIN = ['admin', 'security', 'monitor', 'auditor', 'helpdesk'];
    const _ldapIsSelf = (uid) => !!_adminMe && uid === _adminMe;
    const _ldapLockReason = (uid) => _ldapIsSelf(uid) ? tt('admin.acc.ldap.self_locked', '내 계정의 역할 · 삭제는 여기서 바꿀 수 없어요.')
      : _LDAP_BUILTIN.includes(uid) ? tt('admin.acc.ldap.builtin_locked', '내장 계정과 같은 이름이라 바꿀 수 없어요.') : '';
    const _ldapRoleOpts = (cur) => _ldapRoles.map((r) => `<option value="${escapeHtml(r)}"${r === cur ? ' selected' : ''}>${escapeHtml(_roleOptLabel(r))}</option>`).join('');
    function _ldapColumns() {
      const U = window.MoriUI;
      return [
        { key: 'uid', label: tt('admin.acc.ldap.uid', '아이디 (uid)'), sortable: true, primary: true,
          render: (u) => `<span class="mono">${escapeHtml(u.uid)}</span>` + (_ldapIsSelf(u.uid) ? ' ' + U.chip(tt('admin.acc.me', '나')) : '') },
        { key: 'cn', label: tt('admin.acc.ldap.cn', '이름 (cn)'), sortable: true, secondary: true, render: (u) => escapeHtml(u.cn || '-') },
        { key: 'mail', label: tt('admin.s.lbl.email', '이메일'), render: (u) => escapeHtml(u.mail || '-') },
        { key: 'role', label: tt('admin.dyn.ldap.role', 'MORI 역할'), sortable: true,
          render: (u) => { const lock = _ldapLockReason(u.uid);
            return `<select class="acc-role" data-ldap-role data-k="${_ldapAll.indexOf(u)}" aria-label="${escapeHtml(tt('admin.acc.ldap.role_aria', '{uid} 의 MORI 역할', { uid: u.uid }))}"`
              + (lock ? ` disabled title="${escapeHtml(lock)}"` : '') + `>${_ldapRoleOpts(u.role)}</select>`; } },
        { key: 'groups', label: tt('admin.acc.ldap.groups', '서비스 그룹'),
          render: (u) => (u.groups || []).length ? u.groups.map((g) => U.chip(g)).join(' ') : '-' },
        { key: '_act', label: tt('admin.onb.col.actions', '동작'), cls: 'nowrap', action: true,
          render: (u) => { const lock = _ldapLockReason(u.uid), k = _ldapAll.indexOf(u);
            return (_ldapGroups.length ? `<button type="button" class="ui-btn sm" data-ldap="groups" data-k="${k}">${escapeHtml(tt('admin.acc.ldap.groups_btn', '그룹'))}</button> ` : '')
              + `<button type="button" class="ui-btn sm" data-ldap="pw" data-k="${k}">${escapeHtml(tt('admin.dyn.ldap.resetpw', '비밀번호 재설정'))}</button> `
              + `<button type="button" class="ui-btn sm ghost" data-ldap="del" data-k="${k}"${lock ? ` disabled title="${escapeHtml(lock)}"` : ''}>${escapeHtml(tt('admin.dyn.delete', '삭제'))}</button>`; } },
      ];
    }
    function _ldapIcons() {
      const U = MoriUI;
      const si = document.getElementById('ldap_search_icon'); if (si && !si.innerHTML) si.innerHTML = U.icon('action_search');
      const x = document.getElementById('ldap_add_x'); if (x && !x.innerHTML) x.innerHTML = U.icon('nav_close');   // 이름표는 data-i18n-aria
    }
    function _ldapFillNewRole() {
      const s = document.getElementById('ldap_new_role'); if (!s) return;
      const cur = s.value || 'user';
      s.innerHTML = _ldapRoleOpts(_ldapRoles.includes(cur) ? cur : 'user');
    }
    let _ldapStatus = null;
    function _ldapBadge() {               // 상태 배지 — 켜졌으면 접속 주소 · base DN 도 (글자는 escape)
      const U = MoriUI, badge = document.getElementById('ldap_status_badge'), st = _ldapStatus;
      if (!badge || !st) return;
      badge.innerHTML = U.statusBadge('service', st.enabled ? 'enabled' : 'disabled')
        + (st.enabled ? ` <span class="sub mono">${escapeHtml([st.url, st.base_dn].filter(Boolean).join(' · '))}</span>` : '');
    }
    function _ldapRender(withCols) {           // withCols: 받은 직후 · 언어 전환 — 열도 새로. 검색은 행만
      if (!ldapListEl) return;
      const q = (document.getElementById('ldap_search')?.value || '').trim().toLowerCase();
      _ldapRows = q ? _ldapAll.filter((u) => [u.uid, u.cn, u.mail].some((v) => String(v || '').toLowerCase().includes(q))) : _ldapAll.slice();
      const cnt = document.getElementById('ldap_count'); if (cnt) cnt.textContent = tt('admin.acc.ldap.count', '{n}명', { n: _ldapRows.length });
      const o = { empty: q ? tt('admin.acc.ldap.no_match', '검색 결과가 없어요') : tt('admin.dyn.ldap.none', '디렉터리에 사용자가 없습니다.'), caption: tt('admin.h.ldap', 'LDAP 사용자 관리') };
      if (_ldapGrid) _ldapGrid.setData(withCols ? _ldapColumns() : null, _ldapRows, Object.assign({ keepPage: true }, o));
      else _ldapGrid = MoriUI.table(ldapListEl, _ldapColumns(), Object.assign({ rows: _ldapRows, mobile: 'cards', emptyIcon: q ? 'search' : 'inbox' }, o));
    }
    async function loadLdapUsers() {
      if (!ldapListEl) return;
      const U = window.MoriUI;
      const badge = document.getElementById('ldap_status_badge');
      const form = document.getElementById('ldap_add_form');
      _ldapIcons();
      if (!_ldapGrid) ldapListEl.innerHTML = U.loading(3);
      try {
        const sres = await fetch('/admin/ldap/status');
        // B12: 403 은 "세션 만료"가 아니다 — admin 만 쓰는 화면이라는 안내. 401 만 다시 로그인
        if (sres.status === 403 || sres.status === 401) {
          _ldapGrid = null; if (form) form.hidden = true; if (badge) badge.innerHTML = '';
          ldapListEl.innerHTML = U.alert('warning', sres.status === 403 ? tt('admin.acc.admin_only', 'admin 만 볼 수 있어요.') : tt('admin.dyn.ldap.reauth', '세션이 만료됐습니다. 새로고침 후 다시 로그인하세요.'));
          return;
        }
        if (!sres.ok) throw await MoriUI.httpError(sres);
        const st = await sres.json();
        if (Array.isArray(st.roles) && st.roles.length) {   // 서버 목록을 따르되 순서는 권한이 낮은 것부터
          const known = _SIGNUP_ROLES.filter((r) => st.roles.includes(r));
          _ldapRoles = known.concat(st.roles.filter((r) => !known.includes(r)));
        }
        _ldapFillNewRole();
        _ldapStatus = st; _ldapBadge();
        if (!st.enabled) {
          if (form) form.hidden = true;
          _ldapGrid = null; _ldapAll = [];
          // 꺼짐은 안내 띠 하나 (review 2-12 — 예전: 돋보기 빈 상태 + 배지가 다른 이야기). 배지는 제목 옆
          ldapListEl.innerHTML = U.alert('info', tt('admin.dyn.ldap.off_note', 'LDAP이 꺼져 있습니다. .env 의 MORI_LDAP_ENABLED=true 로 켜면 여기서 관리할 수 있습니다.'),
            { title: tt('admin.acc.ldap.off_title', 'LDAP이 꺼져 있어요') });
          return;
        }
        if (form) form.hidden = false;
        try {   // 그룹 목록 실패는 사용자 목록을 막지 않는다 — 그룹 열·버튼만 빠진다
          const gres = await fetch('/admin/ldap/groups');
          _ldapGroups = gres.ok ? ((await gres.json()).groups || []).filter((g) => g && g.cn) : [];
        } catch (_) { _ldapGroups = []; }
        const res = await fetch('/admin/ldap/users');
        if (!res.ok) throw await MoriUI.httpError(res);
        const data = await res.json();
        _ldapAll = Array.isArray(data.users) ? data.users.filter((u) => u && u.uid) : [];
        _ldapRender(true);
      } catch (e) {
        _ldapGrid = null;
        U.errorInto(ldapListEl, e.message, loadLdapUsers);
      }
    }
    // 언어 전환 — LDAP 표 · 상태 배지 · 추가 모달 역할 옵션 (표가 없으면 = 꺼짐 · 오류 → 다시 받아 안내 글자를 바꾼다)
    function _ldapRelang() { if (_ldapGrid) { _ldapBadge(); _ldapFillNewRole(); _ldapRender(true); } else loadLdapUsers(); }
    ldapListEl?.addEventListener('change', (e) => {
      const s = e.target.closest('select[data-ldap-role]'); if (!s) return;
      const u = _ldapAll[Number(s.getAttribute('data-k'))]; if (u) ldapSetRole(u, s.value, s);
    });
    ldapListEl?.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-ldap]'); if (!b || b.disabled) return;
      const u = _ldapAll[Number(b.getAttribute('data-k'))]; if (!u) return;
      const act = b.getAttribute('data-ldap');
      if (act === 'del') ldapDeleteUser(u); else if (act === 'groups') ldapEditGroups(u); else ldapResetPw(u);
    });
    document.getElementById('ldap_search')?.addEventListener('input', _debounce(() => _ldapRender()));
    document.getElementById('reload_ldap_users')?.addEventListener('click', loadLdapUsers);

    // 추가 — 정적 <dialog id="ldap_add_modal"> (자산 담당자 모달과 같은 방식)
    function _openLdapAdd() {
      if (!ldapAddModalEl) return;
      ['ldap_new_uid', 'ldap_new_cn', 'ldap_new_mail', 'ldap_new_pw'].forEach((i) => { const el = document.getElementById(i); if (el) el.value = ''; });
      _noteLine(document.getElementById('ldap_add_status'), '', '');
      _ldapIcons(); _ldapFillNewRole();
      const role = document.getElementById('ldap_new_role'); if (role) role.value = 'user';
      MoriUI.showDialog(ldapAddModalEl);
      document.getElementById('ldap_new_uid')?.focus();
    }
    function _closeLdapAdd() { MoriUI.closeDialog(ldapAddModalEl); }
    async function ldapAddUser() {
      const g = (id) => document.getElementById(id);
      const st = g('ldap_add_status'), btn = g('ldap_add_submit');
      const uid = (g('ldap_new_uid')?.value || '').trim();
      const password = (g('ldap_new_pw')?.value || '').trim();
      if (!uid || !password) { _noteLine(st, 'danger', tt('admin.dyn.ldap.need_uid_pw', 'uid 와 초기 비밀번호는 필수입니다.')); return; }
      const lock = _ldapLockReason(uid); if (lock) { _noteLine(st, 'danger', lock); return; }   // L3 · L4 (서버도 막는다)
      const body = { uid, cn: (g('ldap_new_cn')?.value || '').trim(), mail: (g('ldap_new_mail')?.value || '').trim(), password, role: g('ldap_new_role')?.value || 'user' };
      if (btn) btn.disabled = true;
      try {
        const res = await fetch('/admin/ldap/users', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _closeLdapAdd();
        _noteLine(ldapStatusMsgEl, 'success', tt('admin.dyn.ldap.added', '추가됨') + ': ' + d.uid + ' (' + _adminRoleLabel(d.role) + ')');
        await loadLdapUsers();
      } catch (e) {
        _noteLine(st, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`);
      } finally { if (btn) btn.disabled = false; }
    }
    document.getElementById('ldap_new_btn')?.addEventListener('click', _openLdapAdd);
    document.getElementById('ldap_add_submit')?.addEventListener('click', ldapAddUser);
    document.getElementById('ldap_add_cancel')?.addEventListener('click', _closeLdapAdd);
    document.getElementById('ldap_add_x')?.addEventListener('click', _closeLdapAdd);
    ldapAddModalEl?.addEventListener('close', () => { const pw = document.getElementById('ldap_new_pw'); if (pw) pw.value = ''; });   // 비밀번호를 DOM 에 남기지 않는다
    if (ldapAddModalEl) MoriUI.backdropClose(ldapAddModalEl, _closeLdapAdd);

    // 서비스 그룹 — 체크박스 모달. 같은 LDAP 을 보는 서비스(Zabbix 등)가 그룹으로 권한을 정한다(다음 로그인부터)
    async function ldapEditGroups(u) {
      const U = MoriUI;
      const wrap = document.createElement('div');
      wrap.appendChild(_descList([[tt('admin.acc.ldap.uid', '아이디 (uid)'), u.uid]]));
      const note = document.createElement('p'); note.className = 'muted';
      note.textContent = tt('admin.acc.ldap.groups_note', '같은 LDAP 을 보는 서비스(Zabbix 등)는 그룹으로 권한을 정해요. 바꾼 권한은 그 서비스에 다음에 로그인할 때 적용돼요.');
      wrap.appendChild(note);
      const have = new Set(u.groups || []), boxes = [];
      const list = document.createElement('div'); list.className = 'ui-checks'; list.style.flexDirection = 'column';
      _ldapGroups.forEach((g) => {
        const lab = document.createElement('label'); lab.className = 'ui-check';
        const cb = document.createElement('input'); cb.type = 'checkbox'; cb.value = g.cn; cb.checked = have.has(g.cn);
        const t = document.createElement('span'); t.textContent = g.description ? `${g.cn} — ${g.description}` : g.cn;
        lab.append(cb, t); list.appendChild(lab); boxes.push(cb);
      });
      wrap.appendChild(list);
      const picked = await U.modal({
        title: tt('admin.acc.ldap.groups_title', '서비스 그룹'), body: wrap,
        actions: [
          { label: tt('ui.cancel', '취소'), kind: 'ghost', value: null },
          { label: tt('ui.save', '저장'), kind: 'primary', value: () => boxes.filter((c) => c.checked).map((c) => c.value) },
        ],
      });
      if (!picked) return;
      try {
        const res = await fetch('/admin/ldap/users/' + encodeURIComponent(u.uid) + '/groups', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ groups: picked }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _noteLine(ldapStatusMsgEl, 'success', tt('admin.acc.ldap.groups_saved', '그룹 저장됨') + ': ' + d.uid + ' (' + ((d.groups || []).join(', ') || '-') + ')');
        await loadLdapUsers();
      } catch (e) { _noteLine(ldapStatusMsgEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
    }

    // 삭제 — 되돌릴 수 없고 같은 LDAP 을 쓰는 다른 서비스 로그인도 막힌다 → danger 확인(기본 초점 취소)
    async function ldapDeleteUser(u) {
      const U = MoriUI;
      const lock = _ldapLockReason(u.uid); if (lock) { _noteLine(ldapStatusMsgEl, 'warning', lock); return; }
      const ok = await U.confirm({
        title: tt('admin.acc.ldap.del_title', 'LDAP 사용자 삭제'), danger: true, okLabel: tt('admin.dyn.delete', '삭제'),
        body: U.t('admin.acc.ldap.del_body', '{uid} 계정을 디렉터리에서 지워요. 같은 LDAP 을 쓰는 Grafana · Zabbix · Fleet 로그인도 같이 막혀요. 되돌릴 수 없어요.', { uid: u.uid }),
      });
      if (!ok) return;
      try {
        const res = await fetch('/admin/ldap/users/' + encodeURIComponent(u.uid), { method: 'DELETE' });
        if (!res.ok) throw await MoriUI.httpError(res);
        _noteLine(ldapStatusMsgEl, 'success', tt('admin.dyn.ldap.deleted', '삭제됨') + ': ' + u.uid);
        await loadLdapUsers();
      } catch (e) { _noteLine(ldapStatusMsgEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
    }

    // 비밀번호 재설정 — prompt() 대신 모달 폼(두 번 입력). 비거나 다르면 값 함수가 undefined → 모달이 닫히지 않고 오류를 보인다
    async function ldapResetPw(u) {
      const U = MoriUI;
      const wrap = document.createElement('div');
      wrap.appendChild(_descList([[tt('admin.acc.ldap.uid', '아이디 (uid)'), u.uid]]));
      const mk = () => { const i = document.createElement('input'); i.type = 'password'; i.autocomplete = 'new-password'; return i; };
      const p1 = mk(), p2 = mk();
      const err = document.createElement('div'); err.setAttribute('aria-live', 'polite');
      const form = document.createElement('div'); form.className = 'acc-form';
      form.append(_fieldEl(tt('admin.acc.ldap.pw_new', '새 비밀번호'), p1), _fieldEl(tt('admin.acc.ldap.pw_again', '한 번 더'), p2));
      wrap.append(form, err);
      const pw = await U.modal({
        title: tt('admin.acc.ldap.pw_title', '비밀번호 재설정'), body: wrap,
        actions: [
          { label: tt('ui.cancel', '취소'), kind: 'ghost', value: null },
          { label: tt('ui.save', '저장'), kind: 'primary', value: () => {
            const a = p1.value.trim(), b = p2.value.trim();
            if (!a) { err.innerHTML = U.alert('danger', tt('admin.acc.ldap.pw_empty', '새 비밀번호를 입력하세요.')); p1.focus(); return undefined; }
            if (a !== b) { err.innerHTML = U.alert('danger', tt('admin.acc.ldap.pw_mismatch', '두 칸이 달라요.')); p2.focus(); return undefined; }
            return a; } },
        ],
      });
      if (!pw) return;
      try {
        const res = await fetch('/admin/ldap/users/' + encodeURIComponent(u.uid) + '/password', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password: pw }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        _noteLine(ldapStatusMsgEl, 'success', tt('admin.dyn.ldap.pw_done', '비밀번호 재설정됨') + ': ' + u.uid);
      } catch (e) { _noteLine(ldapStatusMsgEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
    }

    // 역할 변경 — select 를 바꾸자마자 보내지 않는다: 확인 → 저장. 취소 · 실패하면 select 를 원래 값으로 되돌린다
    async function ldapSetRole(u, role, selectEl) {
      const U = window.MoriUI;
      const back = () => { if (selectEl) selectEl.value = u.role; };
      if (!role || role === u.role) { back(); return; }
      const lock = _ldapLockReason(u.uid); if (lock) { back(); _noteLine(ldapStatusMsgEl, 'warning', lock); return; }   // L3 · L4
      if (u.role === 'admin' && role !== 'admin' && _ldapAll.filter((x) => x.role === 'admin').length <= 1) {      // L5 마지막 admin
        back(); _noteLine(ldapStatusMsgEl, 'warning', tt('admin.acc.ldap.last_admin', 'admin 이 한 명뿐이라 역할을 낮출 수 없어요.')); return;
      }
      const ok = await U.confirm({
        title: tt('admin.acc.ldap.role_title', '역할 변경'), danger: u.role === 'admin' || role === 'admin', okLabel: tt('admin.acc.ldap.role_title', '역할 변경'),
        body: U.t('admin.acc.ldap.role_body', '{uid}: {from} → {to}. 다음 로그인부터 적용돼요.', { uid: u.uid, from: _adminRoleLabel(u.role || 'user'), to: _adminRoleLabel(role) }),
      });
      if (!ok) { back(); return; }
      try {
        const res = await fetch('/admin/ldap/users/' + encodeURIComponent(u.uid) + '/role', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role }) });
        if (!res.ok) throw await MoriUI.httpError(res);
        u.role = role;
        _noteLine(ldapStatusMsgEl, 'success', tt('admin.dyn.ldap.role_done', '역할 변경됨') + ': ' + u.uid + ' → ' + _adminRoleLabel(role));
      } catch (e) { back(); _noteLine(ldapStatusMsgEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
    }


    // ── 통합 이력 로그 (모든 이력 소스 병합 + 검색) ───────────────────────────
    // #redesign-georu 4단계 — 공용 표 + 분류 칩(색 없음) + 로그인 배지 + 행 상세 모달.
    const ulogListEl = document.getElementById('ulog_list');
    const ulogStatusEl = document.getElementById('ulog_status');
    const ulogNoticeEl = document.getElementById('ulog_notice');
    const ULOG_CAT = {   // 분류 → [i18n 키, 한국어] (분류는 상태가 아니라서 색이 없다)
      login: ['admin.dyn.cat.login', '로그인'], action: ['admin.dyn.cat.action', '행동'], asset: ['admin.dyn.cat.asset', '자산'],
      vuln: ['admin.dyn.cat.vuln', '취약점'], triage: ['admin.dyn.cat.triage', '트리아지'], incident: ['admin.dyn.cat.incident', '인시던트'],
      evidence: ['admin.dyn.cat.evidence', '증적'], account: ['admin.dyn.cat.account', '계정'], control_evidence: ['admin.dyn.cat.control_evidence', '통제증적'],
    };
    const _ulogCat = (c) => { const m = ULOG_CAT[c]; return m ? tt(m[0], m[1]) : (c || '-'); };
    // 서버가 한국어로 만드는 action 앞머리 → 키 (audit.py 의 '변경' · '승인 <kind>' · '증적 <source>')
    const _ULOG_ACT_PREFIX = [['변경', 'changed'], ['승인 ', 'approved'], ['증적 ', 'evidence']];
    function _ulogActionHtml(l) {
      const U = window.MoriUI, a = l.action || '';
      const AUTH = ((window.MORI_UI || {}).status || {}).auth || {};     // 상태표에 있는 로그인 이벤트만 배지로
      if (AUTH[a]) return U.statusBadge('auth', a, { small: true });
      const tri = l.category === 'triage' && a.split('→');               // 'pending→reviewing'
      if (tri && tri.length === 2) return U.statusBadge('triage', tri[0] || 'pending', { small: true }) + ' → ' + U.statusBadge('triage', tri[1], { small: true });
      for (const [p, k] of _ULOG_ACT_PREFIX) if (a.startsWith(p)) return escapeHtml(tt('admin.log.act.' + k, p.trim()) + (a.slice(p.length) ? ' ' + a.slice(p.length) : ''));
      const label = tt('admin.log.act.' + a, '');                       // 아는 코드면 번역, 모르면 코드 그대로
      return label ? escapeHtml(label) : `<span class="mono">${escapeHtml(a || '-')}</span>`;
    }
    let _ulogGrid = null, _ulogRows = [];
    function _ulogColumns() {
      const U = window.MoriUI;
      return [
        { key: 'ts', label: tt('admin.dyn.col.time', '시각'), sortable: true, cls: 'muted nowrap', secondary: true, render: (l) => escapeHtml(formatTime(l.ts)) },
        { key: 'category', label: tt('admin.dyn.col.category', '분류'), sortable: true, value: (l) => _ulogCat(l.category), render: (l) => U.chip(_ulogCat(l.category)) },
        { key: 'actor', label: tt('admin.dyn.col.actor', '행위자'), sortable: true },
        { key: 'action', label: tt('admin.dyn.col.action', '액션'), primary: true, render: _ulogActionHtml },
        { key: 'target', label: tt('admin.dyn.col.target', '대상'), render: (l) => `<span class="clip" title="${escapeHtml(l.target || '')}">${escapeHtml(l.target || '-')}</span>` },
        { key: 'detail', label: tt('admin.dyn.col.detail', '상세'), mobile: 'hide', render: (l) => `<span class="clip" title="${escapeHtml(l.detail || '')}">${escapeHtml(l.detail || '-')}</span>` },
        // 행 끝 › — 누르면 상세가 열린다는 단서 (review 2-13). 꾸밈이라 낭독하지 않는다
        { key: '_go', label: '', action: true, cls: 'ulog-go', render: () => `<span aria-hidden="true">${U.icon('nav_chevron-right')}</span>` },
      ];
    }
    // ── 이력 상세 — 오른쪽 패널 `log` (Phase B, 후보 "상"). 예전 U.modal 과 같은 설명 목록 + 잘리던 대상 · 상세는 전문.
    // ↑/↓(패널 머리) · 이전/다음 단추로 지금 보이는 순서(정렬 · 쪽)대로 넘긴다. 쪽 끝에서는 다음 쪽으로 넘어간다(georu history goPage)
    let _ulogCur = -1;                                   // 지금 연 행의 data-i (표가 정렬한 순서의 번호)
    function _ulogDetailHtml(l) {
      const U = window.MoriUI, row = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;
      return `<div class="ulog-head">${_ulogActionHtml(l)} ${U.chip(_ulogCat(l.category))}<span class="sub">${escapeHtml(formatTime(l.ts))}</span></div>`
        + '<dl class="ui-desc">'
        + row(tt('admin.dyn.col.time', '시각'), escapeHtml(formatTime(l.ts)))
        + row(tt('admin.dyn.col.category', '분류'), U.chip(_ulogCat(l.category)))
        + row(tt('admin.dyn.col.actor', '행위자'), escapeHtml(l.actor || '-'))
        + row(tt('admin.dyn.col.action', '액션'), _ulogActionHtml(l))
        + row(tt('admin.dyn.col.target', '대상'), `<span class="mono">${escapeHtml(l.target || '-')}</span>`)
        + `<dt>${escapeHtml(tt('admin.dyn.col.detail', '상세'))}</dt><dd class="pre">${escapeHtml(l.detail || '-')}</dd>`
        + row(tt('admin.dyn.col.source', '출처'), escapeHtml(l.source || '-')) + '</dl>';
    }
    function _ulogMarkCurrent() {
      ulogListEl?.querySelectorAll('tbody tr.is-current').forEach((tr) => { tr.classList.remove('is-current'); tr.removeAttribute('aria-current'); });
      const tr = ulogListEl?.querySelector(`tbody tr[data-i="${_ulogCur}"]`);
      if (tr && MoriUI.panel.isOpen('log')) { tr.classList.add('is-current'); tr.setAttribute('aria-current', 'true'); }
    }
    // i 번째 행으로 — 지금 쪽에 없으면 그 쪽으로 넘긴 뒤 그 행을 누른다(행 누름 = 표의 onRowClick → _openUlogDetail)
    function _ulogGo(i) {
      if (!ulogListEl || !_ulogGrid || i < 0 || i >= _ulogRows.length) return;
      let tr = ulogListEl.querySelector(`tbody tr[data-i="${i}"]`);
      if (!tr) {
        const size = Number(ulogListEl.querySelector('.ui-pager select')?.value) || 10;
        _ulogGrid.setPage(Math.floor(i / size) + 1);
        tr = ulogListEl.querySelector(`tbody tr[data-i="${i}"]`);
      }
      if (tr) { _ulogCur = i; tr.click(); }
    }
    function _openUlogDetail(l) {
      const box = document.getElementById('ulog_detail'); if (!box || !l) return;
      box.innerHTML = _ulogDetailHtml(l);
      const i = _ulogCur, n = _ulogRows.length;
      MoriUI.panel.open('log', {
        title: tt('admin.log.detail_title', '이력 상세') + (n ? ` · ${i + 1} / ${n}` : ''),
        onPrev: i > 0 ? () => _ulogGo(i - 1) : null,
        onNext: i >= 0 && i < n - 1 ? () => _ulogGo(i + 1) : null,
      }).then((ok) => {
        _ulogMarkCurrent();
        // 끝 항목에서 이전/다음 단추가 꺼지면 초점이 사라진다 → 패널 제목으로 (↑/↓ 는 머리에 초점이 있을 때 동작)
        const el = MoriUI.panel.element('log'), a = document.activeElement;
        if (ok && el && (!el.contains(a) || a.disabled)) el.querySelector('.p-title')?.focus({ preventScroll: true });
      });
    }
    // 어느 행을 눌렀는지 — 표의 위임 리스너(버블)보다 먼저(캡처) 번호를 잡는다
    const _ulogPick = (e) => { const tr = e.target.closest && e.target.closest('tbody tr.clickable[data-i]'); if (tr && ulogListEl.contains(tr)) _ulogCur = Number(tr.getAttribute('data-i')); };
    ulogListEl?.addEventListener('click', _ulogPick, true);
    ulogListEl?.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') _ulogPick(e); }, true);
    // 닫으면 마지막으로 본 행으로 초점(넘겨 본 뒤에도 목록에서 그 자리) — 부품의 초점 복귀 뒤에 한 번 더
    MoriUI.panel.on('log', 'close', () => setTimeout(() => {
      _ulogMarkCurrent();
      const tr = ulogListEl?.querySelector(`tbody tr[data-i="${_ulogCur}"]`);
      if (tr && !MoriUI.panel.current()) tr.focus({ preventScroll: false });
    }, 0));
    async function loadUnifiedLog() {
      if (!ulogListEl) return;
      const U = window.MoriUI;
      _ulogGrid = null;                                   // 언어 전환 때 열 이름을 새 언어로 다시 그림
      const si = document.getElementById('ulog_search_icon');
      if (si && !si.innerHTML) si.innerHTML = U.icon('action_search');
      ulogListEl.innerHTML = U.loading(5);
      const q = (document.getElementById('ulog_q')?.value || '').trim();
      const category = document.getElementById('ulog_category')?.value || '';
      const df = document.getElementById('ulog_from')?.value || '';
      const dt = document.getElementById('ulog_to')?.value || '';
      const params = new URLSearchParams();
      if (q) params.set('q', q);
      if (category) params.set('category', category);
      if (df) params.set('date_from', df);
      if (dt) params.set('date_to', dt);
      let url = '/admin/logs';
      if (params.toString()) url += '?' + params.toString();
      if (ulogNoticeEl) ulogNoticeEl.innerHTML = '';
      const _seq = (loadUnifiedLog._seq = (loadUnifiedLog._seq || 0) + 1);   // 늦게 온 옛 응답이 새 거르기 결과를 덮지 않게
      try {
        const res = await fetch(url);
        if (_seq !== loadUnifiedLog._seq) return;
        if (!res.ok) {
          if (ulogStatusEl) ulogStatusEl.textContent = '';
          if (res.status === 403) ulogListEl.innerHTML = U.alert('warning', tt('admin.log.forbidden', '통합 로그는 admin · security · auditor 만 볼 수 있어요'));
          else U.errorInto(ulogListEl, await MoriUI.respDetail(res), loadUnifiedLog);
          return;
        }
        const data = await res.json();
        if (_seq !== loadUnifiedLog._seq) return;
        _ulogRows = data.logs || [];
        const total = Number(data.total ?? _ulogRows.length);
        // 통합 이력의 건수는 출처별 최근 창의 합 — 해시체인 검증 건수(행동 로그)와 다른 모집단이라 라벨을 달리한다(D-20)
        if (ulogStatusEl) { ulogStatusEl.textContent = tt('admin.log.total_window', '통합 이력 {n}건 (출처별 최근 창 기준)', { n: total }); ulogStatusEl.title = tt('ui.metric.audit_unified_total', ''); }
        _ulogCur = -1;
        _ulogGrid = U.table(ulogListEl, _ulogColumns(), { rows: _ulogRows, empty: tt('admin.dyn.none_log','이력 없음'), emptyIcon: (q || category || df || dt) ? 'search' : 'inbox',
          mobile: 'cards', caption: tt('admin.h.unified_log','통합 이력 로그'), onRowClick: _openUlogDetail });
        if (MoriUI.panel.isOpen('log')) MoriUI.panel.close();   // 목록이 바뀌면 열린 상세는 맞지 않는다
        // B10 — 서버는 최근 1,000건까지만 준다. 잘렸으면 알린다.
        if (ulogNoticeEl && total > _ulogRows.length) {
          ulogNoticeEl.innerHTML = U.alert('info', tt('admin.log.truncated', '최근 {shown}건만 보여요 (조건에 맞는 {total}건 중). 기간 · 검색어로 좁혀 보세요.', { shown: _ulogRows.length, total }));
        }
      } catch(e) {
        U.errorInto(ulogListEl, e.message, loadUnifiedLog);
      }
      _loadAuditChain();
    }
    // 감사로그 해시체인 검증 한 줄 — 변조 감지가 실제로 동작함을 목록 위에서 바로 보인다(GET /admin/audit-log/verify)
    async function _loadAuditChain() {
      const el = document.getElementById('ulog_chain');
      if (!el) return;
      const U = window.MoriUI;
      try {
        const res = await fetch('/admin/audit-log/verify');
        if (!res.ok) { el.innerHTML = ''; return; }
        const d = await res.json();
        // full=false 인 DB 검증은 최근 창만 본 것 — '전체'라고 쓰지 않는다(체인 시작점 미확인)
        const src = d.source !== 'db' ? tt('admin.log.chain_src.memory', '최근 메모리 창')
          : d.full === false ? tt('admin.log.chain_src.db_window', 'DB 최근 저장분 — 체인 시작점은 확인하지 않음') : tt('admin.log.chain_src.db', 'DB 저장분 전체');
        // DB 기록 실패로 보류된 항목은 체인 밖이다 — '정상' 옆에 숨기지 않는다
        const pend = d.unpersisted > 0 ? U.alert('warning', tt('admin.log.chain_unpersisted', 'DB 기록에 실패해 보류 중인 감사 항목 {n}건 — 아직 체인에 들어가지 않았습니다. 다음 기록이 성공하면 이어서 저장됩니다.', { n: d.unpersisted })) : '';
        // 체인 대상은 행동 감사로그뿐(scope=action_audit) — 아래 통합 이력 총계와 섞어 읽지 않게 한 줄 덧붙인다(B4)
        const note = d.scope === 'action_audit'
          ? `<p class="muted">${escapeHtml(tt('admin.log.chain_scope_note', '아래 통합 이력은 여러 출처를 합친 조회 화면이며, 해시체인 대상은 행동 감사로그입니다.'))}</p>` : '';
        el.innerHTML = (d.ok
          ? U.alert('success', tt('admin.log.chain_ok', '행동 감사로그 무결성 정상 — 행동 로그 {count}건 해시체인 검증 ({source})', { count: d.count ?? 0, source: src }))
          : U.alert('danger', tt('admin.log.chain_broken', '행동 감사로그 변조 의심 — seq {seq} 에서 해시체인이 끊겼습니다 ({source})', { seq: d.broken_at ?? '?', source: src }))) + pend + note;
      } catch (e) {
        el.innerHTML = '';
      }
    }
    document.getElementById('ulog_reload')?.addEventListener('click', loadUnifiedLog);
    // [검색] 단추는 없앴다 (review 2-13 — 분류 · 날짜는 바꾸면 바로 다시 조회). 검색어도 잠깐 멈추면 다시 조회, Enter 는 바로
    document.getElementById('ulog_q')?.addEventListener('input', _debounce(loadUnifiedLog, 400));
    document.getElementById('ulog_category')?.addEventListener('change', loadUnifiedLog);
    document.getElementById('ulog_from')?.addEventListener('change', loadUnifiedLog);
    document.getElementById('ulog_to')?.addEventListener('change', loadUnifiedLog);
    document.getElementById('ulog_q')?.addEventListener('keydown', e => { if (e.key === 'Enter') loadUnifiedLog(); });

    // ── 권한 › 탭 권한 · 계정 정책 ── #redesign-georu 7단계 §3-5 ~ §3-8
    // 저장은 전부 "바뀐 것 확인 → 저장". 권한을 줄이는 저장은 danger 확인, 아무것도 안 바뀌면 저장 버튼이 꺼져 있다.
    const ROLE_PERM_TABS = [                     // /ui 탭 id — 서버 허용 목록(rbac.py)과 같은 6개
      { id: 'dashboard', label: '대시보드', labelKey: 'admin.dyn.tab.dashboard' },
      { id: 'triage', label: '알림 분류', labelKey: 'admin.dyn.tab.triage' },
      { id: 'incidents', label: '인시던트', labelKey: 'admin.dyn.tab.incidents' },
      { id: 'assets', label: '자산 현황', labelKey: 'admin.dyn.tab.assets' },
      { id: 'compliance', label: '심사 준비', labelKey: 'admin.dyn.tab.compliance' },
      { id: 'guides', label: '가이드', labelKey: 'admin.dyn.tab.guides' },
    ];
    const ROLE_PERM_ROLES = [                    // 저장 대상 — admin 은 잠금(보내지 않는다, §3-8 L2)
      { key: 'security', label: '보안담당자 (security)', labelKey: 'admin.dyn.role.security' },
      { key: 'monitor', label: '서버모니터 (monitor)', labelKey: 'admin.dyn.role.monitor' },
      { key: 'auditor', label: '감사자 (auditor)', labelKey: 'admin.dyn.role.auditor' },
      { key: 'helpdesk', label: '헬프데스크 (helpdesk)', labelKey: 'admin.dyn.role.helpdesk' },
      { key: 'user', label: '일반사용자 (user)', labelKey: 'admin.dyn.role.user' },
    ];
    const _ROLE_ADMIN = { key: 'admin', label: '관리자 (admin)', labelKey: 'admin.dyn.role.admin' };
    const _permTabLabel = (id) => { const t = ROLE_PERM_TABS.find((x) => x.id === id); return t ? tt(t.labelKey, t.label) : id; };
    const _permRoleLabel = (key) => { const r = [_ROLE_ADMIN, ...ROLE_PERM_ROLES].find((x) => x.key === key); return r ? tt(r.labelKey, r.label) : key; };
    const _isForbidden = (e) => e && e.status === 403;
    async function _fetchJson(url, init) {       // 실패하면 서버 detail 글자 + status 를 단 Error
      const res = await fetch(url, init);
      if (!res.ok) throw await MoriUI.httpError(res);
      return res.json();
    }
    // 403 은 "세션 만료"가 아니라 "admin 만" 으로 보인다 (B12). 그 밖은 실패 띠 + 다시 시도
    function _permLoadFail(el, e, retry) {
      if (_isForbidden(e)) { el.innerHTML = MoriUI.alert('warning', tt('admin.acc.admin_only', 'admin 만 볼 수 있어요.')); return; }
      MoriUI.errorInto(el, e.message, retry);
    }

    // ── 역할별 탭 권한 — 행렬 표 (행 = 역할, 열 = 탭, admin 행 잠금 — D6) ──
    const rolePermListEl = document.getElementById('roleperm_list');
    const rolePermStatusEl = document.getElementById('roleperm_status');
    const rolePermSaveBtn = document.getElementById('save_roleperm');
    let _rolePermSaved = null;                   // 서버에서 받은 값 {role: [tab…]} (바뀐 것 비교 · 되돌리기). null = 아직 못 받음
    function _rolePermRead() {                   // 화면 → {role: [tab…]} (data-role 이 있고 disabled 가 아닌 칸만 — admin 은 안 잡힌다)
      const out = {}; ROLE_PERM_ROLES.forEach((r) => { out[r.key] = []; });
      document.querySelectorAll('#roleperm_list input[type=checkbox][data-role]:not(:disabled)').forEach((cb) => {
        if (cb.checked && out[cb.dataset.role]) out[cb.dataset.role].push(cb.dataset.tab);
      });
      return out;
    }
    function _rolePermDiff() {                   // [{role, added[], removed[], empty}]
      const cur = _rolePermRead();
      return ROLE_PERM_ROLES.map((r) => {
        const a = (_rolePermSaved && _rolePermSaved[r.key]) || [], b = cur[r.key];
        return { role: r.key, added: b.filter((t) => !a.includes(t)), removed: a.filter((t) => !b.includes(t)), empty: !b.length };
      }).filter((d) => d.added.length || d.removed.length);
    }
    function _renderRolePerm(keep) {             // keep: 언어 전환 — 저장 안 한 체크를 지켜서 다시 그림
      if (!rolePermListEl || !_rolePermSaved) return;
      const cur = keep ? _rolePermRead() : _rolePermSaved;
      const adminTabs = _rolePermSaved.admin || ROLE_PERM_TABS.map((t) => t.id);
      const U = window.MoriUI;
      // 칸 전체가 누르는 자리(label · 40px) — 16px 체크박스만 맞히지 않아도 된다 (review 2-12). 바뀐 칸은 테두리 + 점(.acc-dot)
      const cell = (roleKey, roleLbl, tab, checked, locked) => {
        const aria = escapeHtml(roleLbl + ' · ' + tt(tab.labelKey, tab.label));
        return locked
          ? `<td><label class="acc-cell"><input type="checkbox"${checked ? ' checked' : ''} disabled aria-label="${aria}" /></label></td>`
          : `<td><label class="acc-cell"><input type="checkbox" data-role="${escapeHtml(roleKey)}" data-tab="${escapeHtml(tab.id)}"${checked ? ' checked' : ''} aria-label="${aria}" /><span class="acc-dot" aria-hidden="true"></span></label></td>`;
      };
      const adminLbl = _permRoleLabel('admin');
      const always = tt('admin.acc.role_always_all', '항상 전체');
      const rows = [`<tr class="locked"><th scope="row">${escapeHtml(adminLbl)} ${U.chip(always)}</th>`
        + ROLE_PERM_TABS.map((t) => cell('admin', adminLbl, t, adminTabs.includes(t.id), true)).join('') + '</tr>'];
      ROLE_PERM_ROLES.forEach((r) => {
        const lbl = tt(r.labelKey, r.label), on = cur[r.key] || [];
        rows.push(`<tr><th scope="row">${escapeHtml(lbl)}</th>` + ROLE_PERM_TABS.map((t) => cell(r.key, lbl, t, on.includes(t.id), false)).join('') + '</tr>');
      });
      rolePermListEl.innerHTML = `<div class="ui-table-wrap"><table class="ui-table acc-matrix">`
        + `<caption class="ui-sr-only">${escapeHtml(tt('admin.h.role_perms', '역할별 탭 권한 관리'))}</caption>`
        + `<thead><tr><th scope="col">${escapeHtml(tt('admin.acc.role_col', '역할'))}</th>${ROLE_PERM_TABS.map((t) => `<th scope="col">${escapeHtml(tt(t.labelKey, t.label))}</th>`).join('')}</tr></thead>`
        + `<tbody>${rows.join('')}</tbody></table></div>`;
      _rolePermSync();
    }
    function _rolePermSync() {                   // 바뀐 칸 표시 · 저장 버튼 · "바뀐 칸 n개"
      let n = 0;
      rolePermListEl?.querySelectorAll('input[data-role]').forEach((cb) => {
        const was = ((_rolePermSaved && _rolePermSaved[cb.dataset.role]) || []).includes(cb.dataset.tab);
        const changed = was !== cb.checked; if (changed) n += 1;
        cb.closest('td')?.classList.toggle('changed', changed);
      });
      if (rolePermSaveBtn) rolePermSaveBtn.disabled = !_rolePermSaved || !n;
      const rv = document.getElementById('reload_roleperm'); if (rv) rv.disabled = !_rolePermSaved || !n;   // [되돌리기]도 바뀐 것이 있을 때만
      const dirty = document.getElementById('roleperm_dirty');
      if (dirty) dirty.innerHTML = n ? MoriUI.alert('warning', tt('admin.acc.dirty', '바뀐 칸 {n}개 — 아직 저장하지 않았어요', { n })) : '';
    }
    async function loadRolePermissions() {
      if (!rolePermListEl) return;
      const U = window.MoriUI;
      _rolePermSaved = null;
      if (rolePermSaveBtn) rolePermSaveBtn.disabled = true;
      const dirty = document.getElementById('roleperm_dirty'); if (dirty) dirty.innerHTML = '';
      const rv = document.getElementById('reload_roleperm'); if (rv) rv.disabled = true;
      rolePermListEl.innerHTML = U.loading(3);
      try {
        const data = await _fetchJson('/admin/role-permissions');
        const perms = data.permissions || {}, saved = {};
        Object.keys(perms).forEach((k) => { saved[k] = Array.isArray(perms[k]) ? perms[k].slice() : []; });
        _rolePermSaved = saved;
        _renderRolePerm(false);
      } catch (e) { _permLoadFail(rolePermListEl, e, loadRolePermissions); }
    }
    async function saveRolePermissions() {
      const U = window.MoriUI;
      const diff = _rolePermDiff();
      if (!_rolePermSaved || !diff.length) return;
      const cur = _rolePermRead();
      // ① 탭이 0개인 역할은 저장하지 않는다 — 그 역할 사용자의 /ui 메뉴가 전부 사라진다 (§3-8 L1)
      const empty = ROLE_PERM_ROLES.filter((r) => !cur[r.key].length);
      if (empty.length) { _noteLine(rolePermStatusEl, 'danger', empty.map((r) => tt('admin.acc.role_empty', '{role} 역할에 탭이 하나도 없어요. 하나 이상 남겨 주세요.', { role: tt(r.labelKey, r.label) })).join(' ')); return; }
      // ② 무엇이 바뀌는지 목록으로 확인 (줄이는 저장이면 danger — 기본 초점이 [취소])
      // 추가 · 제거 배지(색 + 기호 + 낭독 글자) · 영향 인원 — 사용자별 탭 표(이 화면에 보이는 계정)에서 개별 설정이 없는 같은 역할 사람 수
      const chg = (kind, t) => `<span class="acc-chg ${kind}"><span aria-hidden="true">${kind === 'add' ? '+' : '−'}</span>`
        + `<span class="ui-sr-only">${escapeHtml(kind === 'add' ? tt('admin.acc.chg_add', '추가') : tt('admin.acc.chg_rm', '제거'))} </span>${escapeHtml(_permTabLabel(t))}</span>`;
      const impact = (role) => {
        if (!_utGrid) return '';
        const n = _utRows.filter((u) => u.role === role && !u.has_override).length;
        return ` <span class="hint acc-impact">${escapeHtml(tt('admin.acc.role_impact', '이 화면의 사용자 {n}명에게 적용', { n }))}</span>`;
      };
      const items = diff.map((d) => {
        const parts = d.added.map((t) => chg('add', t)).concat(d.removed.map((t) => chg('rm', t)));
        return `<li><b>${escapeHtml(_permRoleLabel(d.role))}</b> ${parts.join(' ')}${impact(d.role)}</li>`;
      }).join('');
      const ok = await U.confirm({ title: tt('admin.acc.role_confirm_title', '탭 권한 저장'), html: true, danger: diff.some((d) => d.removed.length),
        body: `<ul class="acc-diff">${items}</ul><p class="hint">${escapeHtml(tt('admin.acc.role_confirm_hint', '저장하면 해당 역할 사용자가 다음에 화면을 열 때부터 적용돼요.'))}</p>`,
        okLabel: tt('admin.s.btn.save', '저장') });
      if (!ok) return;
      // ③ 본문 = admin 을 뺀 5개 역할 전부 (이전과 같은 모양)
      if (rolePermSaveBtn) rolePermSaveBtn.disabled = true;
      _noteLine(rolePermStatusEl, 'info', tt('admin.dyn.saving', '저장 중…'));
      try {
        const data = await _fetchJson('/admin/role-permissions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cur) });
        const perms = data.permissions || cur, saved = {};
        Object.keys(perms).forEach((k) => { saved[k] = Array.isArray(perms[k]) ? perms[k].slice() : []; });
        if (!saved.admin && _rolePermSaved.admin) saved.admin = _rolePermSaved.admin;
        _rolePermSaved = saved;
        _renderRolePerm(false);
        _noteLine(rolePermStatusEl, 'success', tt('admin.dyn.roleperm_saved', '권한을 저장하면 다음에 화면을 열 때부터 적용돼요.'));
        if (_utGrid) loadUserTabPermissions();   // 역할 기본값 칸이 바뀐다
      } catch (e) {
        _rolePermSync();                         // 바꾼 칸은 그대로 남겨 다시 저장할 수 있게
        _noteLine(rolePermStatusEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`);
      }
    }
    rolePermListEl?.addEventListener('change', (e) => { if (e.target.matches('input[data-role]')) { _rolePermSync(); _noteLine(rolePermStatusEl, '', ''); } });
    // 되돌리기 — 바뀐 칸이 있을 때만 켜지고, 버리기 전에 확인 (review 2-12 · TOP 14 — 예전엔 확인 없이 폐기)
    document.getElementById('reload_roleperm')?.addEventListener('click', async () => {
      const n = _rolePermDiff().reduce((a, d) => a + d.added.length + d.removed.length, 0);
      if (n) {
        const ok = await MoriUI.confirm({ title: tt('admin.acc.revert_title', '바뀐 칸 되돌리기'), danger: true, okLabel: tt('admin.acc.revert', '되돌리기'),
          body: tt('admin.acc.revert_body', '저장하지 않은 {n}칸을 서버에 저장된 값으로 되돌려요.', { n }) });
        if (!ok) return;
      }
      _noteLine(rolePermStatusEl, '', ''); loadRolePermissions();
    });
    rolePermSaveBtn?.addEventListener('click', saveRolePermissions);

    // ── 사용자별 탭 — 표 + [편집] 모달 + [저장] (D5 · B13: 체크박스를 눌러도 바로 저장하지 않는다) ──
    const utListEl = document.getElementById('usertab_list');
    const utStatusEl = document.getElementById('usertab_status');
    let _utGrid = null, _utRows = [];
    const _utActive = (u) => (u.has_override && Array.isArray(u.user_tabs) ? u.user_tabs : (u.role_default_tabs || []));
    const _sameSet = (a, b) => a.length === b.length && a.every((x) => b.includes(x));
    const _utOpts = () => ({ empty: tt('admin.dyn.none_users', '등록된 사용자가 없습니다.'), emptyIcon: 'inbox', mobile: 'cards', caption: tt('admin.h.user_tabs', '유저별 대시보드 탭 관리') });
    function _utColumns() {
      const U = window.MoriUI;
      return [
        { key: 'username', label: tt('admin.acc.ut.col.user', '사용자'), sortable: true, primary: true,
          render: (u) => `<strong>${escapeHtml(u.username)}</strong>${u.username === _adminMe ? ' ' + U.chip(tt('admin.acc.me', '나')) : ''}` },
        { key: 'role', label: tt('admin.acc.role_col', '역할'), sortable: true, render: (u) => U.chip(_adminRoleLabel(u.role)) },
        { key: 'has_override', label: tt('admin.acc.ut.col.setting', '설정'), sortable: true, value: (u) => (u.has_override ? 0 : 1),
          render: (u) => U.statusBadge('tab_override', u.has_override ? 'custom' : 'default', { small: true }) },
        { key: '_tabs', label: tt('admin.acc.ut.col.tabs', '보이는 탭'),
          render: (u) => { const l = _utActive(u); return l.length ? `<span class="ui-chips">${l.map((t) => U.chip(_permTabLabel(t))).join('')}</span>` : '-'; } },
        { key: '_act', label: tt('admin.onb.col.actions', '동작'), cls: 'nowrap', action: true,
          render: (u) => `<button type="button" class="ui-btn sm" data-ut="edit" data-user="${escapeHtml(u.username)}">${escapeHtml(tt('admin.acc.ut.edit', '편집'))}</button>` },
      ];
    }
    async function loadUserTabPermissions() {
      if (!utListEl) return;
      const U = window.MoriUI;
      if (!_utGrid) utListEl.innerHTML = U.loading(3);
      try {
        const data = await _fetchJson('/admin/user-tab-permissions');
        _utRows = Array.isArray(data.users) ? data.users : [];
        if (_utGrid) _utGrid.setRows(_utRows, true);
        else _utGrid = U.table(utListEl, _utColumns(), Object.assign({ rows: _utRows }, _utOpts()));
      } catch (e) { _utGrid = null; _permLoadFail(utListEl, e, loadUserTabPermissions); }
    }
    // 행 버튼 — 사용자명은 data- 속성(HTML 컨텍스트)으로만 두고 행 객체를 다시 찾는다 (인라인 처리기 없음 — S2c)
    utListEl?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-ut]'); if (!b) return;
      const u = _utRows.find((x) => x.username === b.getAttribute('data-user'));
      if (u && b.getAttribute('data-ut') === 'edit') _editUserTabs(u);
    });
    async function _editUserTabs(u) {
      const U = MoriUI;
      const def = u.role_default_tabs || [], cur = _utActive(u);
      const body = document.createElement('div');   // Node — 체크 리스너를 직접 붙인다
      body.className = 'acc-ut';                   // 본문 grid gap 12 · 체크 6개는 3열 (review 2-12 — 예전 5+1 줄바꿈)
      body.innerHTML = (u.username === _adminMe ? U.alert('warning', tt('admin.acc.ut.self_warn', '내 계정이에요. 뺀 탭은 사용자 대시보드에서 바로 안 보여요(관리 콘솔은 그대로 쓸 수 있어요).')) : '')
        + `<p class="hint">${U.chip(_adminRoleLabel(u.role))} ${escapeHtml(U.statusLabel('tab_override', 'default'))}: ${escapeHtml(def.map(_permTabLabel).join(' · ') || '-')}</p>`
        + `<div class="ui-checks acc-ut-checks">${ROLE_PERM_TABS.map((t) => `<label class="ui-check"><input type="checkbox" data-utab="${escapeHtml(t.id)}"${cur.includes(t.id) ? ' checked' : ''} /><span>${escapeHtml(tt(t.labelKey, t.label))}</span></label>`).join('')}</div>`
        + '<div class="ut-err" aria-live="polite"></div>';
      const read = () => Array.from(body.querySelectorAll('input[data-utab]:checked')).map((cb) => cb.dataset.utab);
      const mark = () => body.querySelectorAll('input[data-utab]').forEach((cb) => cb.closest('.ui-check')?.classList.toggle('changed', cb.checked !== def.includes(cb.dataset.utab)));   // 역할 기본값과 다른 칸
      body.addEventListener('change', () => { mark(); _noteLine(body.querySelector('.ut-err'), '', ''); });
      mark();
      const actions = [{ label: tt('admin.dyn.cancel', '취소'), kind: 'ghost', value: null }];
      if (u.has_override) actions.push({ label: tt('admin.acc.ut.use_default', '역할 기본값으로'), kind: 'ghost', value: 'reset' });
      actions.push({ label: tt('admin.s.btn.save', '저장'), kind: 'primary', value: () => {
        const tabs = read();
        if (!tabs.length) { _noteLine(body.querySelector('.ut-err'), 'danger', tt('admin.acc.ut.empty', '탭을 하나 이상 골라 주세요.')); return undefined; }   // §3-8 L1 — 닫지 않는다
        return { tabs };
      } });
      const v = await U.modal({ title: tt('admin.acc.ut.edit_title', '{user} 님의 탭', { user: u.username }), body, actions });
      if (v == null) return;
      if (v === 'reset') { await _resetUserTabsFor(u); return; }
      const tabs = ROLE_PERM_TABS.map((t) => t.id).filter((id) => v.tabs.includes(id));   // 순서 고정
      if (_sameSet(tabs, def)) {                 // 역할 기본값과 같으면 개별 설정을 만들지 않는다 (B13)
        if (u.has_override) await _deleteUserTabs(u);
        return;
      }
      if (u.has_override && _sameSet(tabs, cur)) return;   // 바뀐 것 없음
      await _saveUserTabs(u, tabs);
    }
    async function _saveUserTabs(u, tabs) {
      _noteLine(utStatusEl, 'info', tt('admin.dyn.saving', '저장 중…'));
      try {
        await _fetchJson(`/admin/user-tab-permissions/${encodeURIComponent(u.username)}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tabs }) });
        _noteLine(utStatusEl, 'success', `${u.username}: ${tt('admin.dyn.saved_relogin', '저장했어요. 다음에 화면을 열 때부터 적용돼요.')}`);
        await loadUserTabPermissions();
      } catch (e) { _noteLine(utStatusEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
    }
    async function _deleteUserTabs(u) {
      _noteLine(utStatusEl, 'info', tt('admin.dyn.saving', '저장 중…'));
      try {
        await _fetchJson(`/admin/user-tab-permissions/${encodeURIComponent(u.username)}`, { method: 'DELETE' });
        _noteLine(utStatusEl, 'success', `${u.username}: ${tt('admin.dyn.reset_done', '초기화됨')}`);
        await loadUserTabPermissions();
      } catch (e) { _noteLine(utStatusEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
    }
    async function _resetUserTabsFor(u) {        // 개별 설정 초기화 — 확인 후 DELETE
      const U = MoriUI;
      const ok = await U.confirm({ title: tt('admin.acc.ut.reset_title', '개별 설정 초기화'),
        body: tt('admin.acc.ut.reset_body', '{user} 님은 역할({role}) 기본 탭을 따르게 돼요.', { user: u.username, role: _adminRoleLabel(u.role) }),
        okLabel: tt('admin.dyn.reset', '초기화') });
      if (ok) await _deleteUserTabs(u);
    }
    document.getElementById('reload_usertab')?.addEventListener('click', () => { _noteLine(utStatusEl, '', ''); loadUserTabPermissions(); });

    // ── 계정 거버넌스 열람 역할 (admin 전용 — D2 · B12) ──
    const acctRoleListEl = document.getElementById('acctrole_list');
    const acctRoleStatusEl = document.getElementById('acctrole_status');
    const acctRoleSaveBtn = document.getElementById('save_acctrole');
    let _acctRolesSaved = null, _acctRolesAll = [], _acctRolesLocked = [];
    const _acctRolesRead = () => Array.from(document.querySelectorAll('#acctrole_list input[data-acctrole]:checked')).map((cb) => cb.dataset.acctrole);   // disabled 인 admin 도 :checked 에 잡힌다(서버가 어차피 앞에 붙임)
    function _acctRolesDiff() {
      const cur = _acctRolesRead(), was = _acctRolesSaved || [];
      return { cur, added: cur.filter((r) => !was.includes(r)), removed: was.filter((r) => !cur.includes(r)) };
    }
    function _acctRolesSync() {
      const d = _acctRolesDiff();
      const dirty = !!_acctRolesSaved && !!(d.added.length || d.removed.length);
      if (acctRoleSaveBtn) acctRoleSaveBtn.disabled = !dirty;
      const rv = document.getElementById('reload_acctrole'); if (rv) rv.disabled = !dirty;   // [되돌리기] · [저장] 같은 조건 (review 2-12)
    }
    function _renderAcctRoles(keep) {
      if (!acctRoleListEl || !_acctRolesSaved) return;
      const U = window.MoriUI, cur = keep ? _acctRolesRead() : _acctRolesSaved;
      acctRoleListEl.innerHTML = _acctRolesAll.map((r) => {
        const locked = _acctRolesLocked.includes(r);
        return `<label class="ui-check${locked ? ' locked' : ''}"><input type="checkbox" data-acctrole="${escapeHtml(r)}"${cur.includes(r) || locked ? ' checked' : ''}${locked ? ' disabled' : ''} />`
          + `<span>${escapeHtml(_permRoleLabel(r))}</span>${locked ? ' ' + U.chip(tt('admin.dyn.locked_short', '항상 포함')) : ''}</label>`;
      }).join('');
      _acctRolesSync();
    }
    async function loadAccountViewRoles() {
      if (!acctRoleListEl) return;
      const U = window.MoriUI;
      _acctRolesSaved = null;
      if (acctRoleSaveBtn) acctRoleSaveBtn.disabled = true;
      const rv = document.getElementById('reload_acctrole'); if (rv) rv.disabled = true;
      acctRoleListEl.innerHTML = U.loading(1);
      try {
        const data = await _fetchJson('/accounts/view-roles');
        _acctRolesAll = Array.isArray(data.all_roles) && data.all_roles.length ? data.all_roles : ['admin', 'security', 'monitor', 'auditor', 'helpdesk', 'user'];
        _acctRolesLocked = Array.isArray(data.locked) ? data.locked : ['admin'];
        _acctRolesSaved = Array.isArray(data.roles) ? data.roles.slice() : [];
        _renderAcctRoles(false);
      } catch (e) { _permLoadFail(acctRoleListEl, e, loadAccountViewRoles); }   // 403 → "admin 만" (가짜 기본값을 그리지 않는다)
    }
    acctRoleListEl?.addEventListener('change', () => { _acctRolesSync(); _noteLine(acctRoleStatusEl, '', ''); });
    document.getElementById('reload_acctrole')?.addEventListener('click', () => { _noteLine(acctRoleStatusEl, '', ''); loadAccountViewRoles(); });
    acctRoleSaveBtn?.addEventListener('click', async () => {
      const U = MoriUI; if (!_acctRolesSaved) return;
      const d = _acctRolesDiff(); if (!d.added.length && !d.removed.length) return;
      const names = (l) => l.map(_permRoleLabel).join(', ');
      const parts = [];
      if (d.removed.length) parts.push(tt('admin.acc.vr.remove_body', '{roles} 역할은 계정 탭 · 호스트 상세의 계정 정보 · /accounts API 를 더는 볼 수 없어요.', { roles: names(d.removed) }));
      if (d.added.length) parts.push(tt('admin.acc.vr.add_body', '{roles} 역할이 로컬 계정 목록(민감정보)을 볼 수 있게 돼요.', { roles: names(d.added) }));
      const ok = await U.confirm({ title: tt('admin.acc.vr.confirm_title', '열람 역할 저장'), body: parts.join(' '), danger: d.removed.length > 0, okLabel: tt('admin.s.btn.save', '저장') });
      if (!ok) return;
      acctRoleSaveBtn.disabled = true;
      _noteLine(acctRoleStatusEl, 'info', tt('admin.dyn.saving', '저장 중…'));
      try {
        const data = await _fetchJson('/accounts/view-roles', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ roles: d.cur }) });
        _acctRolesSaved = Array.isArray(data.roles) ? data.roles.slice() : d.cur;
        _renderAcctRoles(false);
        _noteLine(acctRoleStatusEl, 'success', tt('admin.dyn.acctrole_saved', '저장되었습니다. 대상 사용자 재로그인 후 계정 탭이 보입니다.'));
      } catch (e) { _acctRolesSync(); _noteLine(acctRoleStatusEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
    });

    // ── 계정 수집 on/off + 수집 경로 (admin 전용 — 실패를 삼키지 않는다, B12) ──
    const acctColEnEl = document.getElementById('acctcol_enabled');
    const acctColSrcEl = document.getElementById('acctcol_source');   // .ui-seg (Phase B — 옛 <select>). 값은 눌린 단추의 data-value
    const _acctColSrc = () => (acctColSrcEl?.querySelector('button[aria-pressed="true"]')?.getAttribute('data-value') === 'script' ? 'script' : 'fleet');
    const _acctColSetSrc = (v) => acctColSrcEl?.querySelectorAll('button[data-value]').forEach((b) => b.setAttribute('aria-pressed', b.getAttribute('data-value') === v ? 'true' : 'false'));
    const acctColStatusEl = document.getElementById('acctcol_status');
    const acctColSaveBtn = document.getElementById('save_acctcol');
    let _acctColSaved = null;                    // {enabled, source} — null 이면 못 받음(입력칸 잠금)
    function _acctColRenderHint() {
      const hint = document.getElementById('acctcol_hint'), cmd = document.getElementById('acctcol_cmd');
      if (!hint || !cmd) return;
      // 스크립트 경로일 때만 복붙 명령. 토큰은 환경변수로 넘겨 화면에 남기지 않는다
      const show = !!_acctColSaved && !!acctColEnEl?.checked && _acctColSrc() === 'script';
      hint.hidden = !show;
      if (!show) return;
      const txt = document.getElementById('acctcol_hint_text');
      if (txt) { const m = tt('admin.s.acct_collect_script_hint', 'Fleet이 없는 서버에서는 아래 스크립트를 실행하면 로컬 계정이 수집됩니다(cron 등록 포함). 토큰은 서버의 환경변수로 넘기세요 — 화면에 노출하지 않습니다.');
        txt.innerHTML = MoriUI.alert('info', m); }
      cmd.textContent =
        `# ${tt('admin.acc.col.cmd_comment', '대상 서버에서 실행 (토큰은 환경변수로 넣으세요 — 화면 · 스크린샷에 남기지 마세요)')}\n` +
        `export MORI_INGEST_URL=${location.origin}\n` +
        `export MORI_INGEST_TOKEN=${tt('admin.acc.col.cmd_token_ph', '<서버 .env 의 MORI_INGEST_TOKEN>')}\n` +
        `sudo -E bash scripts/mori-collect-accounts.sh --cron`;
    }
    function _acctColSync() {
      const changed = !!_acctColSaved && (!!acctColEnEl?.checked !== _acctColSaved.enabled || _acctColSrc() !== _acctColSaved.source);
      if (acctColSaveBtn) acctColSaveBtn.disabled = !changed;
      const rv = document.getElementById('reload_acctcol'); if (rv) rv.disabled = !changed;   // [되돌리기] · [저장] 같은 조건
      _acctColRenderHint();
    }
    function _acctColLock(locked) { if (acctColEnEl) acctColEnEl.disabled = locked; acctColSrcEl?.querySelectorAll('button').forEach((b) => { b.disabled = locked; }); }
    async function loadAccountCollection() {
      if (!acctColEnEl || !acctColSrcEl) return;
      _acctColSaved = null; _acctColLock(true); _acctColSync();
      _noteLine(acctColStatusEl, 'info', tt('admin.dyn.loading', '로딩 중…'));
      try {
        const d = await _fetchJson('/accounts/collection');
        _acctColSaved = { enabled: d.enabled !== false, source: d.source === 'script' ? 'script' : 'fleet' };
        acctColEnEl.checked = _acctColSaved.enabled; _acctColSetSrc(_acctColSaved.source);
        _acctColLock(false);
        _noteLine(acctColStatusEl, '', '');
      } catch (e) {                              // 기본값(켜짐 · Fleet)을 실제 값처럼 보이지 않는다
        _noteLine(acctColStatusEl, _isForbidden(e) ? 'warning' : 'danger', _isForbidden(e) ? tt('admin.acc.admin_only', 'admin 만 볼 수 있어요.') : `${tt('admin.dyn.load_fail_prefix', '로드 실패: ')}${e.message}`);
      }
      _acctColSync();
    }
    acctColEnEl?.addEventListener('change', () => { _acctColSync(); _noteLine(acctColStatusEl, '', ''); });
    acctColSrcEl?.addEventListener('click', (e) => { const b = e.target.closest('button[data-value]'); if (!b || b.disabled) return; _acctColSetSrc(b.getAttribute('data-value')); _acctColSync(); _noteLine(acctColStatusEl, '', ''); });
    document.getElementById('reload_acctcol')?.addEventListener('click', loadAccountCollection);
    acctColSaveBtn?.addEventListener('click', async () => {
      const U = MoriUI; if (!_acctColSaved) return;
      const enabled = !!acctColEnEl?.checked, source = _acctColSrc();
      if (_acctColSaved.enabled && !enabled) {   // 켜짐 → 꺼짐: 수집 중단 (§3-8 L7)
        const ok = await U.confirm({ danger: true, title: tt('admin.acc.col.off_title', '계정 수집 끄기'),
          body: tt('admin.acc.col.off_body', 'MORI 가 계정 데이터를 받지 않아요(/ingest/accounts 403). 이미 받은 데이터는 그대로 남아요. 계정 탭의 검토 결과가 더는 갱신되지 않아요.'),
          okLabel: tt('admin.s.btn.save', '저장') });
        if (!ok) return;
      }
      acctColSaveBtn.disabled = true;
      _noteLine(acctColStatusEl, 'info', tt('admin.dyn.saving', '저장 중…'));
      try {
        const d = await _fetchJson('/accounts/collection', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ enabled, source }) });
        _acctColSaved = { enabled: d.enabled !== false, source: d.source === 'script' ? 'script' : 'fleet' };
        acctColEnEl.checked = _acctColSaved.enabled; _acctColSetSrc(_acctColSaved.source);
        _noteLine(acctColStatusEl, 'success', _acctColSaved.enabled
          ? tt('admin.dyn.acctcol_on', '저장되었습니다. 계정 수집이 켜졌습니다.')
          : tt('admin.dyn.acctcol_off', '저장되었습니다. 계정 수집이 꺼져 MORI가 계정 데이터를 받지 않습니다.'));
      } catch (e) { _noteLine(acctColStatusEl, 'danger', `${tt('admin.dyn.error_prefix', '오류: ')}${e.message}`); }
      _acctColSync();
    });

    // ── 현황 › 시스템 진단: 데이터 현황 · 수집기 상태 ── #redesign-georu 7단계 §1-6
    // 옛 STATUS_BADGE · _statusBadge · _sourceBadge 는 부르는 곳이 없어 지웠다(§0-7 · §8 — 통제 점검은 kind `check` 가 맡는다).
    let _health = null;                         // {pdca, incidents} — 언어 전환 때 다시 받지 않고 다시 그림 (B4)
    async function loadAdminPhase2Health() {
      const el = document.getElementById('phase2_health'); if (!el) return;
      const U = window.MoriUI;
      el.innerHTML = U.loading(2);
      try {
        // 하나가 실패해도 다른 칸은 보이게 — 권한이 없거나 실패한 칸만 '-'
        const [pr, ir] = await Promise.all([fetch('/compliance/pdca').catch(() => null), fetch('/incidents').catch(() => null)]);
        _health = { pdca: pr && pr.ok ? await pr.json() : null, incidents: ir && ir.ok ? await ir.json() : null };
        _renderHealth();
      } catch (e) {
        U.errorInto(el, e.message, loadAdminPhase2Health);
      }
    }
    function _renderHealth() {
      const el = document.getElementById('phase2_health'), U = window.MoriUI; if (!el || !_health) return;
      const p = _health.pdca, inc = _health.incidents;
      const sc = (p && p.status_counts) || {};
      const items = [
        // B2: 응답에 summary 는 없다 — total_checks 를 그대로 쓴다. 0건이면 시드 누락 의심이라 주의 톤
        { label: tt('admin.dyn.metric.total_checks', '전체 점검'), value: p ? (p.total_checks ?? 0) : '-',
          sub: p ? U.t('admin.ov.health.checks_sub', '통과 {pass} · 실패 {fail} · 경고 {warn}', { pass: sc.pass ?? 0, fail: sc.fail ?? 0, warn: sc.warning ?? 0 }) : '',
          tone: p && !p.total_checks ? 'warning' : '' },
        // B3: 남은 일이 있으면 주의 · 기한 초과는 위험 (예전에는 0 보다 크면 초록으로 거꾸로였다)
        { label: tt('admin.dyn.metric.pending', '미조치'), value: p ? (p.pending_count ?? 0) : '-', tone: p && p.pending_count ? 'warning' : '' },
        { label: tt('admin.dyn.metric.overdue', '기한 초과'), value: p ? (p.overdue_count ?? 0) : '-', tone: p && p.overdue_count ? 'danger' : '' },
        { label: tt('admin.ov.health.incidents', '인시던트'), value: inc ? (inc.total ?? '-') : '-' },   // 서버 total 만(J-25)
      ];
      el.innerHTML = '<div class="ui-kpis sm">' + items.map((it) => U.kpi(it)).join('') + '</div>';
    }

    // 초 단위 lag을 사람이 읽을 수 있는 문자열로 변환
    function _humanizeLag(seconds) {
      if (seconds == null || !isFinite(seconds)) return '-';
      const s = Math.max(0, Math.floor(seconds));
      const U = (k, f) => tt('admin.dyn.unit.' + k, f);
      if (s < 60) return s + U('sec','초');
      if (s < 3600) return Math.floor(s/60) + U('min','분');
      if (s < 86400) {
        const h = Math.floor(s/3600); const m = Math.floor((s%3600)/60);
        return m ? `${h}${U('hour','시간')} ${m}${U('min','분')}` : `${h}${U('hour','시간')}`;
      }
      const d = Math.floor(s/86400); const h = Math.floor((s%86400)/3600);
      return h ? `${d}${U('day','일')} ${h}${U('hour','시간')}` : `${d}${U('day','일')}`;
    }

    // 수집기 상태 표 (D3 — 옛 Source Coverage 타일 + freshness 표를 하나로).
    // /dashboard/summary 의 source_coverage 를 그대로 쓴다 — 없는 라우트 GET /dashboard 를 부르던 B1(늘 404)이 사라진다.
    function renderCollectors(items) {
      const el = document.getElementById('admin_source_freshness'), U = window.MoriUI; if (!el) return;
      const lag = (s) => s.lag_seconds ?? null;               // 서버가 응답 시각 기준으로 계산한 값(마지막 성공 뒤 지난 초)
      U.table(el, [
        { key: 'source', label: tt('admin.ov.col.source', '소스'), sortable: true, primary: true, render: (s) => U.chip(s.source || '-') },
        { key: 'status', label: tt('admin.dyn.col.status', '상태'), action: true, render: MoriOverview.collectorBadges },   // 오류이면서 오래됨(zabbix)도 둘 다 보인다
        { key: 'host_count', label: tt('admin.ov.col.hosts', '호스트 수'), num: true, sortable: true,
          render: (s) => escapeHtml(s.host_count ?? 0) + (s.scan_artifacts ? `<span class="sub">${escapeHtml(U.t('admin.ov.scan_artifacts', '이미지 대상 {n}', { n: s.scan_artifacts }))}</span>` : '') },
        { key: 'lag', label: tt('admin.ov.col.lag', '마지막 성공'), sortable: true, value: (s) => lag(s) ?? Infinity, cls: 'nowrap',
          render: (s) => (lag(s) == null ? '-' : escapeHtml(_humanizeLag(lag(s)) + tt('admin.dyn.ago_suffix', ' 전'))) + `<span class="sub">${escapeHtml(formatTime(s.last_success_at))}</span>` },
        { key: 'stale_threshold_seconds', label: tt('admin.ov.col.sla', '기준(SLA)'), cls: 'muted nowrap', render: (s) => escapeHtml(s.stale_threshold_seconds ? _humanizeLag(s.stale_threshold_seconds) : '-') },
        // 폴리시 ⑤ — 좁은 칸에서 '23 / 정규화 / 23 / 저장 46' 처럼 세로로 쌓이던 것: 숫자 · 아래 흐린 줄 모두 한 줄(nowrap), 메시지 칸이 대신 줄어든다
        { key: 'records_collected', label: tt('admin.dyn.col.collected', '수집'), num: true, cls: 'nowrap',
          render: (s) => escapeHtml(s.records_collected ?? 0) + `<span class="sub">${escapeHtml(U.t('admin.ov.saved_sub', '정규화 {env} · 저장 {save}', { env: s.envelopes_normalized ?? 0, save: s.entities_saved ?? 0 }))}</span>` },
        { key: 'message', label: tt('admin.dyn.col.message', '메시지'), render: (s) => `<span class="clip wide" title="${escapeHtml(s.message || '')}">${escapeHtml(s.message || '-')}</span>`
            + (s.last_error_at ? `<span class="sub"${s.last_error_message ? ` title="${escapeHtml(s.last_error_message)}"` : ''}>${escapeHtml(tt('admin.dyn.recent_error_prefix', '최근 에러: ') + formatTime(s.last_error_at)
                + (s.last_error_message ? ' — ' + String(s.last_error_message).slice(0, 120) : ''))}</span>` : '')
            // 식별 흔들림(Trivy) — 같은 취약점이 스캔마다 새 행으로 들어오는 중. 숫자는 건 단위라 맞지만 스캔 범위를 고쳐야 한다
            + ((s.identity_churn && s.identity_churn.suspected) ? `<span class="sub t-warning">${escapeHtml(U.t('admin.ov.identity_churn', '식별 흔들림 의심: 최근 30일에 닫힌 {n}행이 조치가 아니라 같은 취약점의 재스캔이에요(열린 {m}건). 스캔 범위와 호스트명을 확인하세요.', { n: s.identity_churn.superseded_rows, m: s.identity_churn.open_findings }))}</span>` : '') },   // 메시지도(B22)
      ], { rows: items || [], mobile: 'cards', empty: tt('admin.dyn.none_source_syncs', 'source_syncs 기록 없음'), emptyIcon: 'inbox', caption: tt('admin.h.collector_health', '수집기 상태') });
      // 진단 패널이 닫혀 있어도 이상을 알린다 — 오류 · 오래됨이 하나라도 있으면 독 · 여는 단추에 점 (후보 §2-9)
      const bad = (items || []).some((x) => x.needs_attention || (x.identity_churn && x.identity_churn.suspected));   // 오류 · 오래됨 · 식별 흔들림 판정은 서버(source_coverage[])
      if (bad) MoriUI.panel.mark('diag'); else MoriUI.panel.unmark('diag');
    }
    document.getElementById('admin_reload_freshness')?.addEventListener('click', () => loadDashboard());

    // ── Remediation: 취약점 조치 + 호스트별 조치 계획 ─────────────────────────
    // #redesign-georu 4단계 — /assets 한 번 → 취약점 조치 표 + 호스트별 계획 표 (B1~B4 해결).
    // 필드는 실제 payload 기준: trivy.rows[].vulns[] 에 plan_* · exception_* 가 평평하게, 호스트 계획은 action_plan · action_target_date.
    const _REM_FILTERS = {   // KPI 거르기 (다시 누르면 해제)
      critical: (v) => v.severity === 'critical',
      high: (v) => v.severity === 'high',
      // "계획 없음"과 "기한 지남"은 다른 상태 — 합쳐 한 숫자로 보이면 105건이 기한 초과처럼 읽혔다(B10)
      no_plan: (v) => v._state === 'no_plan',
      overdue: (v) => v._state === 'overdue',
      exception: (v) => v._state === 'exception',
    };
    let _remVulns = [], _remPlans = [], _remCounts = {}, _remVulnGrid = null, _remPlanGrid = null, _remFilter = '';
    async function loadAdminRemediation() {
      const el = document.getElementById('admin_vuln_actions'), pl = document.getElementById('admin_action_plans');
      if (!el || !pl) return;
      const U = window.MoriUI;
      const si = document.getElementById('rem_search_icon');
      if (si && !si.innerHTML) si.innerHTML = U.icon('action_search');
      _remVulnGrid = _remPlanGrid = null;                // 언어 전환 때 열 이름까지 다시 그림
      el.innerHTML = U.loading(4); pl.innerHTML = U.loading(2);
      try {
        const res = await fetch('/assets');
        if (!res.ok) throw await MoriUI.httpError(res);
        const d = await res.json();
        _remVulns = [];
        // 조치 상태(_state)와 KPI 건수는 서버 값 — remediation_state · trivy.remediation_counts(J-23). 화면은 거르고 표시만
        _remCounts = (d.trivy || {}).remediation_counts || {};
        ((d.trivy || {}).rows || []).forEach((h) => (h.vulns || []).forEach((v) => {
          if (v.severity === 'critical' || v.severity === 'high') _remVulns.push({ ...v, hostname: h.hostname || h.host_id, _state: v.remediation_state || 'no_plan' });
        }));
        // 기본 정렬: 상태 순서 → 심각도 (표는 열 정렬만 가지므로 미리 정렬해 넘긴다)
        _remVulns.sort((a, b) => (MoriUI.REM_ORDER[a._state] - MoriUI.REM_ORDER[b._state]) || ((a.severity === 'critical' ? 0 : 1) - (b.severity === 'critical' ? 0 : 1)));
        const seen = new Set();
        _remPlans = [];
        [['zabbix', (d.zabbix || {}).hosts], ['fleet', (d.fleet || {}).hosts], ['trivy', (d.trivy || {}).rows]].forEach(([src, arr]) => (arr || []).forEach((h) => {
          const k = h.host_id || h.hostname;
          if (!(h.action_plan || h.action_target_date) || seen.has(k)) return;
          seen.add(k);
          const due = MoriUI.day(h.action_target_date);
          _remPlans.push({ hostname: h.hostname || h.host_id || '', source: src, text: h.action_plan || '', due, by: h.action_updated_by || '', overdue: h.action_overdue === true });   // 기한 지남 판정은 서버
        }));
        _renderRemKpis(); _renderRemVulns(); _renderRemPlans();
      } catch (e) {
        U.errorInto(el, e.message, loadAdminRemediation); pl.innerHTML = '';
        const k = document.getElementById('admin_rem_kpis'); if (k) k.innerHTML = '';
      }
    }
    function _renderRemKpis() {
      const box = document.getElementById('admin_rem_kpis'), U = window.MoriUI;
      if (!box) return;
      const n = (key) => _remCounts[key] ?? '–';
      const item = (key, label, tone, icon) => U.kpi({ label, value: n(key), tone, icon, title: tt('ui.metric.remediation_counts', ''),
        attrs: `data-rf="${key}" aria-pressed="${_remFilter === key ? 'true' : 'false'}"` });
      const focused = box.contains(document.activeElement) ? document.activeElement.getAttribute('data-rf') : null;
      box.innerHTML = item('critical', tt('admin.rem.kpi.critical', '치명 (Trivy)'), 'danger', 'status_error')
        // '높음' 은 표 배지(severity:HIGH = danger)와 대시보드 Trivy KPI 와 같은 톤 + ⚠ (review 2-10 · TOP 13)
        + item('high', tt('admin.rem.kpi.high', '높음 (Trivy)'), 'danger', 'status_warning')
        + item('no_plan', tt('admin.rem.kpi.no_plan', '계획 없음'), 'warning', 'status_clock')
        + item('overdue', tt('admin.rem.kpi.overdue', '기한 지남'), 'danger', 'status_error')
        + item('exception', tt('admin.rem.kpi.exception', '예외 적용'), '', 'status_neutral');
      box.querySelectorAll('[data-rf]').forEach((b) => b.addEventListener('click', () => {
        const k = b.getAttribute('data-rf');
        _remFilter = (_remFilter === k) ? '' : k;
        _renderRemKpis(); _renderRemVulns();
      }));
      if (focused) box.querySelector(`[data-rf="${focused}"]`)?.focus();
    }
    function _remVulnColumns() {
      const U = window.MoriUI;
      return [
        { key: 'hostname', label: tt('admin.dyn.col.host', '호스트'), sortable: true, primary: true, cls: 'nowrap', render: (v) => `<strong>${escapeHtml(v.hostname || '-')}</strong>` },
        { key: 'cve', label: 'CVE', sortable: true, secondary: true, cls: 'mono nowrap', value: (v) => v.cve || v.vuln_id, render: (v) => escapeHtml(v.cve || v.vuln_id || '-') },
        { key: 'package_name', label: tt('admin.dyn.col.package', '패키지'), sortable: true,
          render: (v) => escapeHtml(v.package_name || '-') + (v.installed_version ? `<span class="sub mono">${escapeHtml(v.installed_version)}${v.fixed_version ? ' → ' + escapeHtml(v.fixed_version) : ''}</span>` : '') },
        { key: 'severity', label: tt('admin.dyn.col.severity', '심각도'), sortable: true, action: true, value: (v) => (v.severity === 'critical' ? 0 : 1),
          render: (v) => U.statusBadge('severity', v.severity, { small: true }) },
        { key: '_state', label: tt('admin.dyn.col.status', '상태'), sortable: true, value: (v) => MoriUI.REM_ORDER[v._state],
          render: (v) => U.statusBadge('remediation', v._state, { small: true }) },
        { key: 'plan_text', label: tt('admin.dyn.col.action_plan', '조치 계획'),
          render: (v) => v.plan_text ? `<span class="clip" title="${escapeHtml(v.plan_text)}">${escapeHtml(v.plan_text)}</span><span class="sub">${escapeHtml(tt('admin.dyn.due_prefix', '기한 '))}${escapeHtml(v.plan_target_date || '-')} · ${escapeHtml(v.plan_updated_by || '-')}</span>` : '<span class="muted">-</span>' },
        { key: 'exception_until', label: tt('admin.dyn.col.exception', '예외'), sortable: true,
          render: (v) => v.exception_until ? `~${escapeHtml(v.exception_until)}<span class="sub clip" title="${escapeHtml(v.exception_reason || '')}">${escapeHtml(v.exception_reason || '')}</span>` : '<span class="muted">-</span>' },
      ];
    }
    function _renderRemVulns() {
      const el = document.getElementById('admin_vuln_actions'), U = window.MoriUI;
      if (!el) return;
      const q = (document.getElementById('rem_search')?.value || '').trim().toLowerCase();
      const f = _REM_FILTERS[_remFilter];
      const rows = _remVulns.filter((v) => (!f || f(v))
        && (!q || [v.hostname, v.cve, v.vuln_id, v.package_name].some((s) => String(s || '').toLowerCase().includes(q))));
      const filtering = !!(f || q);
      const empty = !_remVulns.length ? tt('admin.rem.none', '치명 · 높음 취약점이 없어요') : tt('admin.rem.no_match', '조건에 맞는 취약점이 없어요');
      const cnt = document.getElementById('rem_count');
      if (cnt) cnt.textContent = filtering ? `${rows.length} / ${_remVulns.length}` : '';
      if (_remVulnGrid) _remVulnGrid.setRows(rows, false, { empty });
      else _remVulnGrid = U.table(el, _remVulnColumns(), { rows, empty, emptyIcon: _remVulns.length ? 'search' : 'check', mobile: 'cards', caption: tt('admin.h.trivy_remediation', 'Trivy 취약점 조치 상태') });
    }
    function _renderRemPlans() {
      const el = document.getElementById('admin_action_plans'), U = window.MoriUI;
      if (!el) return;
      const cols = [
        { key: 'hostname', label: tt('admin.dyn.col.host', '호스트'), sortable: true, primary: true, render: (r) => `<strong>${escapeHtml(r.hostname || '-')}</strong>` },
        { key: 'source', label: tt('admin.dyn.col.source', '출처'), action: true, render: (r) => U.chip(r.source) },
        { key: 'due', label: tt('admin.dyn.col.target_date', '목표일'), sortable: true,
          render: (r) => escapeHtml(r.due || '-') + (r.overdue ? ' ' + U.statusBadge('remediation', 'overdue', { small: true }) : '') },
        { key: 'text', label: tt('admin.dyn.col.plan_content', '계획 내용'), render: (r) => `<span class="clip wide" title="${escapeHtml(r.text)}">${escapeHtml(r.text || '-')}</span>` },
        { key: 'by', label: tt('admin.dyn.col.changed_by', '변경자'), render: (r) => escapeHtml(r.by || '-') },
      ];
      _remPlanGrid = U.table(el, cols, { rows: _remPlans, mobile: 'cards', emptyIcon: 'inbox', empty: tt('admin.dyn.none_action_plans', '등록된 조치 계획 없음'), caption: tt('admin.h.action_plans', '호스트별 조치 계획') });
    }
    document.getElementById('admin_reload_vulns')?.addEventListener('click', loadAdminRemediation);
    document.getElementById('rem_search')?.addEventListener('input', _debounce(_renderRemVulns));

    /* ── 관리자 콘솔 역할별 탭 ── #redesign-georu 7단계 §4-6: 없는 탭(compliance · triage) 삭제(B15) ── */
    const _adminRoleLabel = (r) => tt('admin.dyn.rolename.' + r, ({ admin: '어드민', security: '보안담당자', monitor: '서버모니터', auditor: '감사자', helpdesk: '헬프데스크', user: '사용자' })[r] || r);
    // admin: 전체, security: 현황/조치/자산/권한/감사 로그, monitor · helpdesk: 현황/자산, auditor: 현황/감사 로그(읽기 전용), user: 현황
    // 관리 콘솔의 탭은 role_permissions(/ui 탭)와 무관한 화면 고정값이다 → /ui 탭을 어떻게 저장해도 admin 은 /admin#access 로 고칠 수 있다(§3-8)
    const _ADMIN_TABS = ['overview', 'remediation', 'assets', 'access', 'logs', 'settings'];
    const _ADMIN_TAB_BY_ROLE = {                 // 화면에 있는 탭만 — 보이는 결과는 이전과 같다
      admin:    ['overview', 'remediation', 'assets', 'access', 'logs', 'settings'],
      security: ['overview', 'remediation', 'assets', 'access', 'logs'],
      monitor:  ['overview', 'assets'],
      auditor:  ['overview', 'logs'],
      helpdesk: ['overview', 'assets'],
      user:     ['overview'],
    };
    // 권한 탭 안의 admin 전용 하위 탭 · 버튼 (B12 — 서버도 admin 만 받는다: ldap_admin · accounts_gov)
    const _ADMIN_ONLY_IDS = ['acc_tab_users', 'acc_panel_users', 'acc_tab_policy', 'acc_panel_policy', 'query_guide'];
    let _adminCurrentRole = 'user', _adminMe = '';   // 가입 승인 역할 목록 · LDAP 본인 행도 쓴다
    async function applyAdminRoleTabs() {
      let me = null;
      try { const res = await fetch('/auth/me'); if (res.ok) me = await res.json(); } catch (e) { /* 아래에서 user 로 */ }
      const role = (me && _ADMIN_TAB_BY_ROLE[me.role]) ? me.role : 'user';     // B16: 실패 · 모르는 역할이면 가장 좁게
      _adminCurrentRole = role; _adminMe = (me && me.username) || '';
      const allowed = _ADMIN_TAB_BY_ROLE[role];
      _ADMIN_TABS.forEach((tab) => document.querySelectorAll('[data-atab="' + tab + '"]').forEach((btn) => { btn.hidden = !allowed.includes(tab); }));
      const active = document.querySelector('.atab-panel.active');
      if (!allowed.includes(active ? active.id.replace('atab_', '') : 'overview')) window.switchAdminTab(allowed[0]);   // 셸 래퍼(제목 · 독)를 거친다
      // 계정 단추(이름 = #admin_user_badge) · 메뉴 머리(역할 칩 · 부서) — 셸 공용, 글자는 textContent 만 (S2)
      if (window.MoriShell && me) MoriShell.setAccount({ username: _adminMe, role: role, displayName: me.display_name, department: me.department });
      const isAdmin = role === 'admin';
      _ADMIN_ONLY_IDS.forEach((id) => { const el = document.getElementById(id); if (el) el.hidden = !isAdmin; });
      if (!isAdmin && _accShow) _accShow('signup');                             // 숨긴 하위 탭이 열려 있지 않게
    }

    // 해시 딥링크(/admin#access 등) — 왼쪽 메뉴의 '관리 콘솔' 링크 · 대시보드에서 넘어올 때. 역할로 숨긴 탭은 무시.
    function _adminGoHash() {
      const h = (location.hash || '').replace('#', '').trim().replace(/[^a-z_]/g, '');   // 한 번만 정리해 조회 · 전환 둘 다에 씀
      if (!h) return;
      const btn = document.querySelector('#admin_tabs_nav [data-atab="' + h + '"]');
      if (btn && !btn.hidden) window.switchAdminTab(h);                         // style.display → hidden 속성 (§0-6) · 셸 래퍼(제목 · 독 · 패널)를 거친다
    }
    window.addEventListener('hashchange', _adminGoHash);

    // B17: 역할과 상관없이 9개를 차례로(await) 받지 않는다 — 열린 탭의 로더만 돈다(나머지는 탭에 들어갈 때 switchAdminTab 이)
    async function initialize() {
      await applyAdminRoleTabs();
      _adminGoHash();                            // 해시가 있으면 그 탭이 열리며 그 탭 로더가 돈다
      if (_tabLoaded.overview) return;           // 역할 · 해시 처리 중에 이미 현황을 열었다
      if (document.getElementById('atab_overview')?.classList.contains('active')) loadOverviewTab();
      else loadDashboard();                      // 다른 탭으로 들어와도 상태 줄 · 빠른 질의(설정)를 위해 요약은 한 번 받는다 — 현황에 들어가면 전부 받는다
    }

    initialize().catch(err => {
      console.error('[MORI Admin] initialize error:', err);
      if (dashboardStatusEl) dashboardStatusEl.textContent = `${tt('admin.dyn.init_error','초기화 오류: ')}${err.message}`;
    });
