// MORI 공용 UI 부품 (docs/redesign-georu-plan.md 다음 계획 1단계) — window.MoriUI
// 모양은 static/css/components.css (.ui-*), 상태표 · 아이콘은 서버가 넣는 window.MORI_UI (api/_ui_kit.py).
// 글자는 i18n 사전(window.t)의 ui.* 키. 모든 사용자 데이터는 esc() 를 거친다.
//
// 공용 도우미 (라운드 1 — dashboard.js · console.js 에 따로 있던 것을 한 곳으로):
//   safeHref(u, {relative=true})  링크 주소 허용 목록 — 통과하면 그 문자열, 아니면 null (renderMarkdownLite 와 같은 규칙)
//   fmtTime(v)                    'YYYY-MM-DD HH:mm:ss'(브라우저 현지 시각) · 빈 값 '-' · 못 읽는 값은 그대로
//   fmtTimeCell(v)                표 칸 HTML — 날짜(nowrap) + 아래 흐린 줄 시각(.sub)
//   today()                       오늘 'YYYY-MM-DD'(현지)
//   note(el, tone, text)          상태 글자 한 줄 — 알림 띠(alert) · text 가 비면 지움
//   respDetail(res)               (async) 응답 본문 detail 글자, 없으면 'HTTP <코드>' (422 목록 detail 은 msg 를 이어 붙임)
//   httpError(res)                (async) Error — .status · .detail · .code · .retryable(5xx · 429)
//   REM_ORDER · day(v)   취약점 조치 상태(서버 remediation_state: overdue|no_plan|exception_expired|planned|exception)의 할 일 순서 · 기한/예외일 날짜
//   impLabel(v)                   중요도 상/중/하 → 지금 언어 글자 (ui.importance.*)
//   tabs(nav, {attr, onShow, vertical, visible})  WAI-ARIA 탭 목록(로빙 tabindex) → show(name) 함수
//   showDialog(el) · closeDialog(el)  <dialog> 열기(열려 있으면 다시 열지 않음) · 닫기
//
// 공용 부품 2차 (Phase A — docs/redesign-georu-plan.md "공용 부품 API — 2차"):
//   empty(text, {icon:'inbox'|'plug'|'check'|'search'})   빈 상태 — 수집 전 inbox · 꺼짐 plug · 할 일 없음 check · 검색 결과 없음 search(기본)
//   table(..., {mobile:'cards'})   ≤600px 카드 목록 — 열 {primary, secondary, action, mobile:'hide'}
//   range({label, from:{id}, to:{id}})   날짜 범위 한 패턴 (.ui-range — '~' 가 줄 끝에 혼자 남지 않음)
//   menu(btn, pop, opts)   팝오버 메뉴 (테마 · 계정) — aria-expanded · Esc(초점 복귀) · ↑↓ · 바깥 누름 · 하나만 열림
//   panel.*   오른쪽 슬라이드 패널 — open/close/toggle/isOpen/current/title/setNav/guard/on/mark/unmark/define/setup
//   dock.*    오른쪽 가운데 독 막대 — render(tab)/setSlot(key, o)/removeSlot(key)/currentTab()
//   help.*    도움말 서랍 — open(tab)/close()/toggle(tab)/has(tab), 내용은 <template data-help="tab">
(function () {
  'use strict';
  var BOOT = window.MORI_UI || { status: {}, icons: {} };

  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function t(key, fallback, vars) {
    var s = window.t ? window.t(key, fallback) : (fallback != null ? fallback : key);
    if (vars) Object.keys(vars).forEach(function (k) { s = String(s).split('{' + k + '}').join(vars[k]); });
    return s;
  }
  function icon(name, cls) {
    var body = BOOT.icons[name];
    if (!body) return '';
    return '<svg' + (cls ? ' class="' + cls + '"' : '') + ' viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + body + '</svg>';
  }

  // ── 상태 ──────────────────────────────────────────────
  // 값이 표에 없으면 대문자로 한 번 더 찾는다 (경보 심각도 'high' → 'HIGH')
  function statusKey(kind, value) {
    var tbl = BOOT.status[kind] || {};
    if (value != null && !tbl[value] && tbl[String(value).toUpperCase()]) return String(value).toUpperCase();
    return value;
  }
  function statusMeta(kind, value) {
    var m = (BOOT.status[kind] || {})[statusKey(kind, value)];
    return m || { tone: 'neutral', icon: 'status_neutral' };
  }
  function statusLabel(kind, value) {
    return t('ui.status.' + kind + '.' + statusKey(kind, value), value == null || value === '' ? '-' : String(value));
  }
  /** 상태 배지 — 색 + 아이콘 + 글자. opts: {small, label(직접 글자), title} */
  function statusBadge(kind, value, opts) {
    opts = opts || {};
    var m = statusMeta(kind, value);
    var label = opts.label != null ? opts.label : statusLabel(kind, value);
    return '<span class="ui-badge t-' + m.tone + (opts.small ? ' sm' : '') + '"' +
      (opts.title ? ' title="' + esc(opts.title) + '"' : '') + ' data-status="' + esc(kind + ':' + value) + '">' +
      icon(m.icon) + '<span>' + esc(label) + '</span></span>';
  }
  /** 칩 — 상태가 아닌 분류(소스 · 중요도 · 태그). 색 없음. opts: {label: '앞 글자'} */
  function chip(text, opts) {
    opts = opts || {};
    return '<span class="ui-chip">' + (opts.label ? esc(opts.label) + ' ' : '') + '<b>' + esc(text) + '</b></span>';
  }

  // ── KPI ───────────────────────────────────────────────
  /** {label, value, unit, sub, tone, icon, attrs, title(툴팁 — 숫자 읽는 법), progress(0~100 → 아래에 진행 막대)} — attrs 가 있으면 눌러지는 <button> (예: 'onclick="switchTab(\'triage\')"') */
  function kpi(o) {
    var tag = o.attrs ? 'button' : 'div';
    return '<' + tag + ' class="ui-kpi' + (o.tone ? ' t-' + o.tone : '') + '"' + (o.attrs ? ' type="button" ' + o.attrs : '') + (o.title ? ' title="' + esc(o.title) + '"' : '') + '>' +
      '<span class="k">' + (o.icon ? icon(o.icon) : '') + esc(o.label) + '</span>' +
      '<span class="v">' + esc(o.value == null ? '-' : o.value) + (o.unit ? '<small>' + esc(o.unit) + '</small>' : '') + '</span>' +
      (o.sub ? '<span class="s">' + esc(o.sub) + '</span>' : '') +
      (o.progress != null ? progress(o.progress, { label: o.label }) : '') + '</' + tag + '>';
  }
  function kpis(list) { return '<div class="ui-kpis">' + list.map(kpi).join('') + '</div>'; }

  // ── 단계 표시 · 진행 막대 (6단계) ─────────────────────────
  /** 단계 표시. steps: [{title, sub, state:'done'|'now'|'todo', attrs}] — attrs 가 있으면 눌러지는 <button>. opts: {label} */
  function stepper(steps, opts) {
    opts = opts || {};
    return '<ol class="ui-stepper"' + (opts.label ? ' aria-label="' + esc(opts.label) + '"' : '') + '>' + steps.map(function (s, i) {
      var st = s.state || 'todo', tag = s.attrs ? 'button' : 'div', stateText = t('ui.step.' + st, st);
      return '<li class="' + st + '"' + (st === 'now' ? ' aria-current="step"' : '') + '><' + tag + ' class="step"' + (s.attrs ? ' type="button" ' + s.attrs : '') + '>' +
        '<span class="n" aria-hidden="true">' + (st === 'done' ? icon('action_check') : (i + 1)) + '</span>' +
        '<span class="t">' + esc(s.title) + (st === 'now' ? '<span class="tag">' + esc(stateText) + '</span>' : '<span class="ui-sr-only"> — ' + esc(stateText) + '</span>') + '</span>' +
        (s.sub ? '<span class="s">' + esc(s.sub) + '</span>' : '') + '</' + tag + '></li>';
    }).join('') + '</ol>';
  }
  /** 진행 막대 — 네이티브 <progress> (인라인 style 없음, 낭독기가 값을 읽음). opts: {label, tone:'success|warning|danger', small} */
  function progress(pct, opts) {
    opts = opts || {};
    var v = Math.max(0, Math.min(100, Math.round(Number(pct) || 0)));
    return '<progress class="ui-progress' + (opts.tone ? ' t-' + opts.tone : '') + (opts.small ? ' sm' : '') + '" max="100" value="' + v + '"' +
      (opts.label ? ' aria-label="' + esc(opts.label) + '"' : '') + '>' + v + '%</progress>';
  }

  // ── 도넛 · 코드 블록 (9단계) ─────────────────────────────
  /** 도넛 — SVG 원 2개, 인라인 style 없음(stroke-dasharray 는 표현 속성). 막대는 포인트 색 하나.
   *  pct 가 null 이면 값 '–' · 호 없음. opts: {id(값 <b> 의 id), label, labelId} — 바깥 요소에 role="img" + aria-label 을 붙인다 */
  function ring(pct, opts) {
    opts = opts || {};
    var has = pct != null && pct !== '' && !isNaN(pct), v = has ? Math.max(0, Math.min(100, Math.round(Number(pct)))) : 0;
    return '<svg viewBox="0 0 36 36" aria-hidden="true" focusable="false"><circle class="track" cx="18" cy="18" r="15.9155" pathLength="100"></circle>' +
      (has && v > 0 ? '<circle class="bar" cx="18" cy="18" r="15.9155" pathLength="100" stroke-dasharray="' + v + ' 100"></circle>' : '') + '</svg>' +
      '<span class="in"><b' + (opts.id ? ' id="' + esc(opts.id) + '"' : '') + '>' + (has ? v + '%' : '–') + '</b>' +
      (opts.label ? '<span' + (opts.labelId ? ' id="' + esc(opts.labelId) + '"' : '') + '>' + esc(opts.label) + '</span>' : '') + '</span>';
  }
  /** 코드 블록 + [복사]. 본문은 escape 됨. opts: {id(<pre> 의 id), label(복사 단추 낭독 글자)}
   *  복사는 문서에 붙인 위임 리스너 하나([data-ui-copy]) — 클립보드가 안 되면 글자를 골라 준다 */
  function code(text, opts) {
    opts = opts || {};
    var copy = t('ui.copy', '복사');
    return '<div class="ui-code-wrap"><button type="button" class="ui-btn sm ghost" data-ui-copy' +
      (opts.label ? ' aria-label="' + esc(copy + ': ' + opts.label) + '"' : '') + '>' + icon('action_copy') + '<span>' + esc(copy) + '</span></button>' +
      '<pre class="ui-code"' + (opts.id ? ' id="' + esc(opts.id) + '"' : '') + '><code>' + esc(text == null ? '' : text) + '</code></pre></div>';
  }
  function selectText(el) {
    try { var r = document.createRange(); r.selectNodeContents(el); var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r); } catch (e) { /* 고를 수 없으면 그대로 */ }
  }
  document.addEventListener('click', function (e) {
    var b = e.target && e.target.closest ? e.target.closest('[data-ui-copy]') : null;
    if (!b) return;
    var wrap = b.closest('.ui-code-wrap'), pre = wrap && wrap.querySelector('pre');
    if (!pre) return;
    var lbl = b.querySelector('span');
    function ok() { if (lbl) { lbl.textContent = t('ui.copied', '복사됨'); setTimeout(function () { lbl.textContent = t('ui.copy', '복사'); }, 1500); } }
    function fail() { selectText(pre); }
    try { if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(pre.textContent).then(ok, fail); else fail(); } catch (err) { fail(); }
  });

  // ── 빈 상태 · 불러오는 중 · 실패 · 알림 띠 ──────────────────
  // 빈 상태 아이콘은 뜻을 나눈다 — 수집 전(inbox) · 꺼짐(plug) · 할 일 없음(check) · 검색 결과 없음(search, 기본)
  var EMPTY_ICON = { inbox: 'data_inbox', plug: 'infra_plug', check: 'status_success', search: 'action_search' };
  /** 빈 상태. opts: {icon:'inbox'|'plug'|'check'|'search'(기본)} */
  function empty(text, opts) {
    var kind = opts && EMPTY_ICON[opts.icon] ? opts.icon : 'search';
    return '<div class="ui-empty i-' + kind + '">' + icon(EMPTY_ICON[kind]) + '<span>' + esc(text || t('ui.empty', '표시할 항목이 없습니다')) + '</span></div>';
  }
  function loading(lines) {
    var n = lines || 3, w = ['w80', 'w60', 'w40'], out = '<div role="status" aria-label="' + esc(t('ui.loading', '불러오는 중…')) + '">';
    for (var i = 0; i < n; i++) out += '<span class="ui-skeleton line ' + w[i % 3] + '"></span>';
    return out + '</div>';
  }
  var TONE_ICON = { info: 'status_info', success: 'status_success', warning: 'status_warning', danger: 'status_error' };
  /** 알림 띠 HTML. body 는 글자(escape 됨). opts: {title, html(true 면 body 를 그대로)} */
  function alert(tone, body, opts) {
    opts = opts || {};
    var role = tone === 'danger' || tone === 'warning' ? 'alert' : 'status';
    return '<div class="ui-alert t-' + tone + '" role="' + role + '">' + icon(TONE_ICON[tone] || 'status_info') +
      '<div class="body">' + (opts.title ? '<b>' + esc(opts.title) + '</b>' : '') + (opts.html ? body : esc(body)) + '</div></div>';
  }
  /** 실패 띠 + [다시 시도] 를 container 에 그린다 */
  function errorInto(container, message, retry) {
    if (!container) return;
    container.innerHTML = '<div class="ui-alert t-danger" role="alert">' + icon('status_error') +
      '<div class="body"><b>' + esc(t('ui.error', '불러오지 못했습니다')) + '</b>' + esc(message || '') + '</div>' +
      (retry ? '<button type="button" class="ui-btn sm">' + icon('action_refresh') + esc(t('ui.retry', '다시 시도')) + '</button>' : '') + '</div>';
    if (retry) container.querySelector('button').addEventListener('click', retry);
  }

  // ── 데이터 표 + 페이지 넘김 ───────────────────────────────
  // columns: [{key, label, labelKey, render(row)→HTML, value(row)→정렬값, num, sortable, cls}]
  // opts: {rows, pageSize=10, sizes=[10,25,50,100], empty, emptyIcon, onRowClick(row), caption, mobile:'cards'}
  //   mobile:'cards' — 600px 이하에서 행을 카드로 (같은 DOM · CSS 만 바뀜 → 초점 · 위임 리스너 그대로).
  //     열 표시: primary(굵은 첫 줄 · 없으면 첫 열) · secondary(둘째 줄) · action(오른쪽 위, 늘 보임) · mobile:'hide'(카드에서 숨김),
  //     나머지는 '이름 값' 줄. action 열 머리가 비면 낭독 글자 '동작'(ui.table.actions)을 넣는다.
  // 기존 _pgApply 와 같게: 10행 이하면 페이지 바를 숨긴다.
  // 같은 container 에 다시 부르면 새로 만들지 않고 그 표(container._moriGrid)를 새 열 · 옵션으로 처음부터 다시 그린다
  // (리스너는 container 에 한 번만 — 정렬 · 쪽 넘김 · 행 누름 모두 위임).
  function table(container, columns, opts) {
    if (container._moriGrid) { container._moriGrid._reset(columns, opts); return container._moriGrid; }
    var state, sizes, view = [];   // view = 마지막 render() 의 정렬된 행 (data-i 가 가리키는 배열)
    function init(cols, o) {
      columns = cols; opts = o || {};
      state = { rows: opts.rows || [], page: 1, size: opts.pageSize || 10, sortKey: null, sortDir: 1, sel: null, selI: -1 };
      sizes = opts.sizes || [10, 25, 50, 100];
    }
    init(columns, opts);
    function colLabel(c) { return c.labelKey ? t(c.labelKey, c.label) : c.label; }
    function cellValue(c, r) { return c.value ? c.value(r) : r[c.key]; }
    // 고른 행(패널이 보여 주는 행) — opts.rowKey(열 이름 | 함수)가 있을 때만. 키로 기억하므로 다시 그려도(자동 갱신 · 정렬) 같은 행
    function keyOf(r) { if (!r || !opts.rowKey) return null; var k = typeof opts.rowKey === 'function' ? opts.rowKey(r) : r[opts.rowKey]; return k == null ? null : String(k); }
    function selIndex() { if (state.sel == null) return -1; for (var i = 0; i < view.length; i++) if (keyOf(view[i]) === state.sel) return i; return -1; }
    function sorted() {
      if (!state.sortKey) return state.rows;
      var c = columns.filter(function (x) { return x.key === state.sortKey; })[0];
      if (!c) return state.rows;   // 열을 바꿔 정렬 열이 없어짐 — 받은 순서대로
      return state.rows.slice().sort(function (a, b) {
        var va = cellValue(c, a), vb = cellValue(c, b);
        // 빈 값은 늘 맨 뒤 — 둘 다 비면 0 (비교가 일관돼야 정렬이 매번 같다)
        if (va == null && vb == null) return 0; if (va == null) return 1; if (vb == null) return -1;
        return (typeof va === 'number' && typeof vb === 'number' ? va - vb : String(va).localeCompare(String(vb), undefined, { numeric: true })) * state.sortDir;
      });
    }
    function render() {
      var rows = sorted(), total = rows.length;
      view = rows;
      var pages = Math.max(1, Math.ceil(total / state.size));
      if (state.page > pages) state.page = pages;
      var start = (state.page - 1) * state.size, pageRows = rows.slice(start, start + state.size);
      var cards = opts.mobile === 'cards';
      var hasPrimary = columns.some(function (c) { return c.primary; });
      var head = columns.map(function (c) {
        var aria = state.sortKey === c.key ? (state.sortDir > 0 ? 'ascending' : 'descending') : null;
        var lbl = colLabel(c);
        var inner = c.sortable ? '<button type="button" class="sort" data-sort="' + esc(c.key) + '">' + esc(lbl) + '</button>'
          : (!lbl && c.action ? '<span class="ui-sr-only">' + esc(t('ui.table.actions', '동작')) + '</span>' : esc(lbl));
        return '<th scope="col"' + (c.num ? ' class="num"' : '') + (aria ? ' aria-sort="' + aria + '"' : '') + '>' + inner + '</th>';
      }).join('');
      function cardCls(c, ci) {
        if (!cards) return '';
        if (c.mobile === 'hide') return 'c-hide';
        if (c.action) return 'c-action';
        if (c.primary || (!hasPrimary && ci === 0)) return 'c-primary';
        return c.secondary ? 'c-secondary' : 'c-meta';
      }
      var body = pageRows.length ? pageRows.map(function (r, i) {
        var cur = state.sel != null && keyOf(r) === state.sel;
        return '<tr data-i="' + (start + i) + '"' + (opts.onRowClick ? ' class="clickable" tabindex="0"' : '') + (cur ? ' aria-current="true"' : '') + '>' + columns.map(function (c, ci) {
          var html = c.render ? c.render(r) : esc(r[c.key] == null ? '-' : r[c.key]);
          var cls = ((c.num ? 'num ' : '') + (c.cls || '') + ' ' + cardCls(c, ci)).trim();
          return '<td' + (cls ? ' class="' + cls + '"' : '') + (cards ? ' data-label="' + esc(colLabel(c)) + '"' : '') + '>' + html + '</td>';
        }).join('') + '</tr>';
      }).join('') : '<tr><td colspan="' + columns.length + '">' + empty(opts.empty, { icon: opts.emptyIcon }) + '</td></tr>';
      var html = '<div class="ui-table-wrap" tabindex="0"' + (opts.caption ? ' aria-label="' + esc(opts.caption) + '"' : '') + '><table class="ui-table' + (cards ? ' cards' : '') + '">' +
        (opts.caption ? '<caption class="ui-sr-only">' + esc(opts.caption) + '</caption>' : '') +
        '<thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>';
      html += pager(state.page, pages, total, state.size, sizes, opts.caption);
      // 다시 그려도 키보드 초점 유지 (정렬 · 쪽 넘김 · 자동 갱신)
      var fk = focusKey(container);
      container.innerHTML = html;
      restoreFocus(container, fk);
    }
    // 위임 리스너가 이 표의 요소만 다루게 — 칸 안에 다른 표가 들어 있어도(중첩) 그 표의 행 · 단추는 건너뛴다
    function own(el, sel) {
      var hit = el && el.closest ? el.closest(sel) : null;
      if (!hit) return null;
      var wrap = hit.closest('.ui-table-wrap, .ui-pager');
      return wrap && wrap.parentNode === container ? hit : null;
    }
    function rowOf(tr) { return view[Number(tr.getAttribute('data-i'))]; }
    // 행 표시만 바꾼다(다시 그리지 않음 — 초점 · 스크롤 그대로)
    function paintSel() {
      Array.prototype.forEach.call(container.querySelectorAll('tbody tr[data-i]'), function (tr) {
        if (!own(tr, 'tbody tr')) return;
        var on = state.sel != null && keyOf(rowOf(tr)) === state.sel;
        if (on) tr.setAttribute('aria-current', 'true'); else tr.removeAttribute('aria-current');
      });
    }
    function select(r) {
      state.sel = keyOf(r); state.selI = state.sel == null ? -1 : view.indexOf(r);
      paintSel();
    }
    function openRow(r) { if (opts.rowKey) select(r); opts.onRowClick(r); }
    // 이웃 행(정렬 · 거르기 뒤 view 기준). 고른 행이 목록에서 빠졌으면(거르기) 마지막 자리 기준 — 다음 = 그 자리에 온 행
    function stepTarget(dir) {
      var i = selIndex();
      var t = i >= 0 ? i + dir : (state.selI >= 0 ? (dir > 0 ? state.selI : state.selI - 1) : -1);
      return t >= 0 && t < view.length ? t : -1;
    }
    if (!container._moriSelHook) {   // 패널이 닫히면 고른 행 표시를 지운다 (다른 패널로 바뀔 때도)
      container._moriSelHook = true;
      document.addEventListener('mori:panelclose', function () { if (container._moriGrid) container._moriGrid.select(null); });
    }
    container.addEventListener('click', function (e) {
      var b = own(e.target, 'button.sort');
      if (b) {
        var k = b.getAttribute('data-sort');
        if (state.sortKey === k) state.sortDir = -state.sortDir; else { state.sortKey = k; state.sortDir = 1; }
        render(); return;
      }
      var pg = own(e.target, '.ui-pager [data-page]');
      if (pg) { if (!pg.disabled) { state.page = Number(pg.getAttribute('data-page')); render(); } return; }
      var tr = opts.onRowClick && own(e.target, 'tbody tr.clickable');
      if (tr) openRow(rowOf(tr));
    });
    container.addEventListener('keydown', function (e) {
      // 행 자체에 초점이 있을 때만 — 안의 링크 · 단추의 Enter/Space 는 그대로 둔다
      var tr = opts.onRowClick && own(e.target, 'tbody tr.clickable');
      if (!tr || e.target !== tr) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openRow(rowOf(tr)); }
    });
    container.addEventListener('change', function (e) {
      var sel = own(e.target, '.ui-pager select');
      if (sel) { state.size = Number(sel.value); state.page = 1; render(); }
    });
    render();
    var grid = {
      // keepPage: 자동 갱신처럼 같은 목록을 새로 받을 때 보던 쪽 유지. o.empty: 빈 상태 글자 바꾸기
      setRows: function (rows, keepPage, o) { state.rows = rows || []; if (!keepPage) state.page = 1; if (o && o.empty) opts.empty = o.empty; render(); },
      setPage: function (p) { state.page = p; render(); },
      render: render,
      // 언어 전환 등으로 열 정의만 바꿀 때 — 정렬 · 쪽 상태는 유지
      setColumns: function (cols, o) { columns = cols; if (o && o.empty) opts.empty = o.empty; if (o && o.caption) opts.caption = o.caption; render(); },
      // 열 · 행을 함께 바꾸고 한 번만 그린다. o: {keepPage, empty, caption}
      setData: function (cols, rows, o) {
        o = o || {};
        if (cols) columns = cols;
        state.rows = rows || [];
        if (!o.keepPage) state.page = 1;
        if (o.empty) opts.empty = o.empty;
        if (o.caption) opts.caption = o.caption;
        render();
      },
      _reset: function (cols, o) { var keep = state && state.sel; init(cols, o); if (opts.rowKey) state.sel = keep || null; render(); },
      // ── 패널 ↑/↓ (opts.rowKey 필요) — 고른 행 표시(aria-current) · 이웃 행으로 옮기며 onRowClick 을 다시 부른다(쪽 넘김 포함)
      select: function (r) { if (r == null) { state.sel = null; state.selI = -1; paintSel(); } else select(r); },
      selectKey: function (k) { state.sel = k == null ? null : String(k); state.selI = selIndex(); paintSel(); },
      selected: function () { var i = selIndex(); return i >= 0 ? view[i] : null; },
      canStep: function (dir) { return !!opts.onRowClick && stepTarget(dir) >= 0; },
      step: function (dir) {
        var t = stepTarget(dir);
        if (t < 0 || !opts.onRowClick) return false;
        var r = view[t], pg = Math.floor(t / state.size) + 1;
        state.sel = keyOf(r); state.selI = t;
        if (pg !== state.page) { state.page = pg; render(); } else paintSel();
        var tr = container.querySelector('tbody tr[data-i="' + t + '"]');
        if (tr && tr.scrollIntoView) tr.scrollIntoView({ block: 'nearest' });
        opts.onRowClick(r);
        return true;
      },
      view: function () { return view.slice(); },
    };
    container._moriGrid = grid;
    return grid;
  }
  var FOCUS_ATTRS = ['data-page', 'data-sort', 'data-i'];
  function focusKey(container) {
    var a = document.activeElement;
    if (!a || !container.contains(a)) return null;
    for (var i = 0; i < FOCUS_ATTRS.length; i++) if (a.hasAttribute(FOCUS_ATTRS[i])) return [FOCUS_ATTRS[i], a.getAttribute(FOCUS_ATTRS[i]), a.tagName];
    return a.tagName === 'SELECT' ? ['select', '', 'SELECT'] : null;
  }
  function restoreFocus(container, k) {
    if (!k) return;
    var el = k[0] === 'select' ? container.querySelector('.ui-pager select')
      : container.querySelector(k[2].toLowerCase() + '[' + k[0] + '="' + String(k[1]).replace(/"/g, '') + '"]:not(:disabled)');
    if (!el && k[0] === 'data-page') el = container.querySelector('.ui-pager [aria-current="page"]');
    if (el) el.focus();
  }
  /** 배경(::backdrop) 클릭으로 닫기 — 안에서 누르고 밖에서 뗀 드래그(글자 선택)는 닫지 않는다 */
  function backdropClose(dlg, close) {
    var downOnBackdrop = false;
    dlg.addEventListener('mousedown', function (e) { downOnBackdrop = e.target === dlg; });
    dlg.addEventListener('click', function (e) { if (e.target === dlg && downOnBackdrop) close(); downOnBackdrop = false; });
  }
  function pager(page, pages, total, size, sizes, caption) {
    var hidden = total <= 10 ? ' hidden' : '';
    var from = total ? (page - 1) * size + 1 : 0, to = Math.min(total, page * size);
    var nums = [], i;
    for (i = 1; i <= pages; i++) {
      if (i === 1 || i === pages || Math.abs(i - page) <= 1) nums.push(i);
      else if (nums[nums.length - 1] !== '…') nums.push('…');
    }
    var btns = nums.map(function (n) {
      return n === '…' ? '<span class="gap">…</span>'
        : '<button type="button" data-page="' + n + '"' + (n === page ? ' aria-current="page"' : '') + '>' + n + '</button>';
    }).join('');
    // 랜드마크 이름 — 표 이름 + '쪽 넘김' (패널 표와 뒤 본문 표가 같이 있을 때 axe landmark-unique, 폴리시 점검)
    var lbl = t('ui.pager.label', '쪽 넘김');
    return '<nav class="ui-pager" aria-label="' + esc(caption ? caption + ' · ' + lbl : lbl) + '"' + hidden + '>' +
      '<span>' + esc(t('ui.pager.range', '{from}–{to} / 전체 {total}', { from: from, to: to, total: total })) + '</span>' +
      '<span class="pages"><button type="button" data-page="' + Math.max(1, page - 1) + '"' + (page <= 1 ? ' disabled' : '') + '>' + esc(t('ui.pager.prev', '이전')) + '</button>' +
      btns + '<button type="button" data-page="' + Math.min(pages, page + 1) + '"' + (page >= pages ? ' disabled' : '') + '>' + esc(t('ui.pager.next', '다음')) + '</button></span>' +
      '<label>' + esc(t('ui.pager.size', '쪽당')) + ' <select>' + sizes.map(function (s) { return '<option' + (s === size ? ' selected' : '') + '>' + s + '</option>'; }).join('') + '</select></label>' +
      '</nav>';
  }

  // ── 모달: <dialog> 하나 ────────────────────────────────
  // modal({title, body(HTML 문자열 또는 Node), size:'lg', danger, actions:[{label, kind:'primary|danger|ghost', value}], dismissible=true})
  // → Promise(value). 닫기(Esc · ✕ · 바깥 클릭)는 null.
  function modal(o) {
    return new Promise(function (resolve) {
      var dlg = document.createElement('dialog');
      dlg.className = 'ui-modal' + (o.size === 'lg' ? ' lg' : '') + (o.danger ? ' danger' : '');
      var id = 'uim_' + Math.random().toString(36).slice(2, 8);
      dlg.setAttribute('aria-labelledby', id + '_t');
      var actions = o.actions || [{ label: t('ui.close', '닫기'), kind: 'primary', value: true }];
      dlg.innerHTML = '<div class="m-head"><h2 id="' + id + '_t">' + esc(o.title || '') + '</h2>' +
        (o.dismissible === false ? '' : '<button type="button" class="x" data-close aria-label="' + esc(t('ui.close', '닫기')) + '">' + icon('nav_close') + '</button>') + '</div>' +
        '<div class="m-body"></div><div class="m-foot">' + actions.map(function (a, i) {
          return '<button type="button" class="ui-btn ' + (a.kind || '') + '" data-act="' + i + '">' + esc(a.label) + '</button>';
        }).join('') + '</div>';
      var bodyEl = dlg.querySelector('.m-body');
      if (o.body instanceof Node) bodyEl.appendChild(o.body); else bodyEl.innerHTML = o.body || '';
      var result = null;
      function done(v) { result = v; dlg.close(); }
      dlg.addEventListener('close', function () { dlg.remove(); resolve(result); });
      dlg.addEventListener('cancel', function (e) { if (o.dismissible === false) e.preventDefault(); });
      dlg.addEventListener('click', function (e) {
        var c = e.target.closest('[data-close]'); if (c) done(null);
        var a = e.target.closest('[data-act]'); if (a) {
          var act = actions[Number(a.getAttribute('data-act'))];
          var v = typeof act.value === 'function' ? act.value(dlg) : act.value;
          if (v !== undefined) done(v);
        }
      });
      if (o.dismissible !== false) backdropClose(dlg, function () { done(null); });
      document.body.appendChild(dlg);
      if (window.applyI18n) window.applyI18n(dlg);
      dlg.showModal();
      var focusEl = dlg.querySelector('.m-body input, .m-body textarea, .m-body select') ||
        dlg.querySelector(o.danger ? '[data-act="0"]' : '.m-foot .primary, .m-foot .danger') || dlg.querySelector('[data-act]');
      if (focusEl) focusEl.focus();
    });
  }
  /** 확인 → Promise<boolean>. danger 면 빨간 확인 버튼 + 기본 초점은 취소 */
  function confirmDialog(o) {
    return modal({
      title: o.title, body: o.html ? o.body : '<p class="m-text">' + esc(o.body || '') + '</p>', danger: o.danger,
      actions: [
        { label: o.cancelLabel || t('ui.cancel', '취소'), kind: 'ghost', value: false },
        { label: o.okLabel || t('ui.confirm', '확인'), kind: o.danger ? 'danger' : 'primary', value: true },
      ],
    }).then(function (v) { return v === true; });
  }

  // ── 공용 도우미 (라운드 1 — 머리 주석 목록 참고) ─────────────────
  /** 링크 주소 허용 목록 (보안). 제어 문자(브라우저가 앞의 \u0001 등을 지우고 javascript: 로 해석) · 역슬래시(\\host → 바깥 사이트)가
   *  섞인 주소는 버린다. 통과: https?://호스트 · /경로(// 제외) · #닻 · ./ ../ · 스킴 없는 상대 이름. 그 밖은 null.
   *  opts.relative=false 면 https?:// 만 통과. */
  function safeHref(u, opts) {
    var s = String(u == null ? '' : u), relative = !opts || opts.relative !== false;
    if (!s || /[\u0000- \u007f-\u009f\\]/.test(s)) return null;
    if (/^https?:\/\/[^/]/i.test(s)) return s;
    if (!relative) return null;
    if (/^\/(?!\/)/.test(s) || /^#/.test(s) || /^\.\.?\//.test(s)) return s;
    if (/^[a-z0-9_-][a-z0-9_.\/%#?=&-]*$/i.test(s) && !/^[a-z][a-z0-9+.-]*:/i.test(s)) return s;
    return null;
  }
  function p2(n) { return String(n).padStart(2, '0'); }
  function ymd(d) { return d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate()); }
  /** 'YYYY-MM-DD HH:mm:ss' (브라우저 현지 시각, 언어와 무관). 빈 값 '-', 날짜로 못 읽으면 받은 값 그대로 */
  function fmtTime(v) {
    if (!v) return '-';
    var d = new Date(v);
    if (isNaN(d.getTime())) return v;
    return ymd(d) + ' ' + p2(d.getHours()) + ':' + p2(d.getMinutes()) + ':' + p2(d.getSeconds());
  }
  /** 표 칸용 시각 — 날짜(줄바꿈 없음) + 아래 흐린 줄에 시:분:초 (좁은 패널 표에서 '2026-11-\n23\n20:18:36' 처럼 쪼개지지 않게). HTML 을 돌려준다(escape 함) */
  function fmtTimeCell(v) {
    var s = fmtTime(v), i = s.indexOf(' ');
    if (i < 0) return '<span class="nowrap">' + esc(s) + '</span>';
    return '<span class="nowrap" title="' + esc(s) + '">' + esc(s.slice(0, i)) + '</span><span class="sub nowrap">' + esc(s.slice(i + 1)) + '</span>';
  }
  /** 오늘 'YYYY-MM-DD' (현지) */
  function today() { return ymd(new Date()); }
  /** 상태 글자 한 줄 (모달 안 · 표 위). text 가 비면 지운다 */
  function note(el, tone, text) {
    if (!el) return;
    if (!text) { el.innerHTML = ''; return; }
    el.innerHTML = alert(tone, text);
  }
  /** 응답 본문의 detail (없으면 'HTTP <코드>'). FastAPI 422 의 [{msg, loc}] 는 msg 를 '; ' 로 잇는다 */
  function respDetail(res) {
    var d = 'HTTP ' + res.status;
    return Promise.resolve().then(function () { return res.clone().json(); }).then(function (j) {
      var x = j && j.detail;
      if (!x) return d;
      if (typeof x === 'string') return x;
      if (Array.isArray(x)) {
        var msgs = x.map(function (i) { return i && typeof i === 'object' ? i.msg : i; }).filter(Boolean);
        if (msgs.length) return msgs.join('; ');
      }
      return JSON.stringify(x);
    }, function () { return d; });   // 본문이 JSON 이 아님
  }
  /** 실패 응답 → Error(message = respDetail). .status · .detail · .code(본문 code, 있으면) · .retryable(5xx · 429) */
  function httpError(res) {
    return respDetail(res).then(function (detail) {
      var err = new Error(detail);
      err.status = res.status; err.detail = detail; err.retryable = res.status >= 500 || res.status === 429; err.code = null;
      return Promise.resolve().then(function () { return res.clone().json(); }).then(function (j) {
        if (j && j.code != null) err.code = j.code;
        else if (j && j.detail && typeof j.detail === 'object' && !Array.isArray(j.detail) && j.detail.code != null) err.code = j.detail.code;
        return err;
      }, function () { return err; });
    });
  }
  /** 기한 · 예외일의 날짜 'YYYY-MM-DD' — 서버(metrics.day_of)와 같은 규칙: 값에 적힌 날짜(UTC). 조치 상태 판정은 서버 remediation_state */
  function day(v) { return String(v || '').substring(0, 10); }
  var REM_ORDER = { overdue: 0, no_plan: 1, exception_expired: 2, planned: 3, exception: 4 };   // 할 일이 위로
  var IMP_KEY = { '상': 'high', '중': 'mid', '하': 'low' };
  /** 중요도 상/중/하 → 지금 언어 글자. 모르는 값은 그대로 */
  function impLabel(v) { return IMP_KEY[v] ? t('ui.importance.' + IMP_KEY[v], v) : v; }
  /** WAI-ARIA 탭 목록 — 누름 · ←→(vertical 이면 ↑↓ 도) · Home · End, 로빙 tabindex, aria-controls 패널의 hidden.
   *  nav: 요소 또는 id. o: {attr(탭 이름 속성, 기본 'data-tab'), onShow(name), vertical, visible(tab)→bool(기본: hidden 아님)}
   *  → show(name) 함수 (nav 가 없으면 아무것도 안 하는 함수) */
  function tabs(nav, o) {
    o = o || {};
    if (typeof nav === 'string') nav = document.getElementById(nav);
    if (!nav) return function () {};
    var attr = o.attr || 'data-tab';
    var visible = o.visible || function (tb) { return !tb.hidden; };
    function list() { return Array.prototype.filter.call(nav.querySelectorAll('[role="tab"]'), visible); }
    function show(name) {
      list().forEach(function (tb) {
        var on = tb.getAttribute(attr) === name;
        tb.setAttribute('aria-selected', on ? 'true' : 'false'); tb.tabIndex = on ? 0 : -1;
        var pnl = document.getElementById(tb.getAttribute('aria-controls')); if (pnl) pnl.hidden = !on;
      });
      if (o.onShow) o.onShow(name);
    }
    nav.addEventListener('click', function (e) { var tb = e.target.closest('[role="tab"]'); if (tb) show(tb.getAttribute(attr)); });
    nav.addEventListener('keydown', function (e) {
      var l = list(), i = l.indexOf(document.activeElement);
      var keys = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: l.length - 1 };
      if (o.vertical) { keys.ArrowDown = i + 1; keys.ArrowUp = i - 1; }
      var n = keys[e.key];
      if (n === undefined || i < 0) return;
      e.preventDefault();
      var tb = l[(n + l.length) % l.length]; show(tb.getAttribute(attr)); tb.focus();
    });
    return show;
  }
  /** <dialog> 열기 — 이미 열려 있으면 그대로(열린 채 showModal() 은 InvalidStateError), showModal 이 없으면 open 속성 */
  function showDialog(el) {
    if (!el || el.open) return;
    if (typeof el.showModal === 'function') el.showModal(); else el.setAttribute('open', 'open');
  }
  function closeDialog(el) {
    if (!el) return;
    if (typeof el.close === 'function') { if (el.open) el.close(); } else el.removeAttribute('open');
  }


  // ══ 공용 부품 2차 (Phase A) ═══════════════════════════════════════════════════════════════
  // ── 날짜 범위 — '시작 ~ 끝' 한 패턴 (.ui-range). 두 칸과 '~' 는 한 묶음이라 줄이 바뀌어도 '~' 가 혼자 남지 않는다 ──
  /** o: {label, from:{id, value, min, max}, to:{…}, fromLabel, toLabel} → HTML. 라벨이 없으면 묶음 이름만 낭독 글자로 */
  function range(o) {
    o = o || {};
    var f = o.from || {}, tt2 = o.to || {}, lbl = o.label || '';
    var fl = o.fromLabel || t('ui.range.from', '시작일'), tl = o.toLabel || t('ui.range.to', '종료일');
    function inp(x, aria) {
      return '<input type="date"' + (x.id ? ' id="' + esc(x.id) + '"' : '') + (x.value ? ' value="' + esc(x.value) + '"' : '') +
        (x.min ? ' min="' + esc(x.min) + '"' : '') + (x.max ? ' max="' + esc(x.max) + '"' : '') +
        ' aria-label="' + esc((lbl ? lbl + ' ' : '') + aria) + '" />';
    }
    return '<div class="ui-range" role="group"' + (lbl ? ' aria-label="' + esc(lbl) + '"' : '') + '>' +
      (lbl ? '<span class="r-lbl" aria-hidden="true">' + esc(lbl) + '</span>' : '') +
      '<span class="r-fields">' + inp(f, fl) + '<span class="r-sep" aria-hidden="true">~</span>' + inp(tt2, tl) + '</span></div>';
  }

  // ── 팝오버 메뉴 (테마 고르기 · 계정 메뉴 한 벌) ─────────────────────────────────────────
  /** btn(요소|id) 이 pop(요소|id) 을 여닫는다. aria-expanded · Esc(버튼으로 초점 복귀) · ↑↓ Home End · 바깥 누름 · 초점이 나가면 닫힘 ·
   *  항목(a · button)을 누르면 닫힘(.lang-toggle · summary 제외) · 다른 메뉴가 열리면 닫힘. 숨김은 hidden 속성.
   *  opts: {items(선택자), onOpen, onClose, closeOnSelect=true} → {open, close(returnFocus), toggle, isOpen} */
  function menu(btn, pop, o) {
    if (typeof btn === 'string') btn = document.getElementById(btn);
    if (typeof pop === 'string') pop = document.getElementById(pop);
    if (!btn || !pop) return null;
    if (btn._moriMenu) return btn._moriMenu;
    o = o || {};
    var root = o.root || btn.parentNode;
    var ITEMS = o.items || '[role^="menuitem"], .ui-menu-item, a[href], button:not([disabled]), summary';
    function items() { return Array.prototype.filter.call(pop.querySelectorAll(ITEMS), function (el) { return el.getClientRects().length > 0; }); }
    function isOpen() { return !pop.hidden && pop.style.display !== 'none'; }
    function open() {
      pop.style.display = ''; pop.hidden = false; btn.setAttribute('aria-expanded', 'true');
      try { document.dispatchEvent(new CustomEvent('mori:menuopen', { detail: { menu: pop } })); } catch (e) { /* 무시 */ }
      var cur = pop.querySelector('[aria-checked="true"]') || items()[0];
      if (cur) cur.focus();
      if (o.onOpen) o.onOpen();
    }
    function close(returnFocus) {
      var was = isOpen();
      pop.hidden = true; pop.style.display = ''; btn.setAttribute('aria-expanded', 'false');
      if (returnFocus) btn.focus();
      if (was && o.onClose) o.onClose();
    }
    function toggle() { if (isOpen()) close(false); else open(); }
    btn.setAttribute('aria-expanded', isOpen() ? 'true' : 'false');
    if (pop.id) btn.setAttribute('aria-controls', pop.id);
    btn.addEventListener('click', function (e) { e.stopPropagation(); toggle(); });
    btn.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && isOpen()) { e.preventDefault(); close(true); }
      else if (e.key === 'ArrowDown' && !isOpen()) { e.preventDefault(); open(); }
    });
    pop.addEventListener('keydown', function (e) {
      var l = items(), i = l.indexOf(document.activeElement), n = null;
      if (e.key === 'Escape') { e.preventDefault(); close(true); return; }
      if (e.key === 'ArrowDown') n = i + 1; else if (e.key === 'ArrowUp') n = i - 1; else if (e.key === 'Home') n = 0; else if (e.key === 'End') n = l.length - 1;
      if (n === null || !l.length) return;
      e.preventDefault(); l[(n + l.length) % l.length].focus();
    });
    pop.addEventListener('click', function (e) {
      if (o.closeOnSelect === false) return;
      var it = e.target.closest ? e.target.closest('a[href], button, [role^="menuitem"]') : null;
      if (it && pop.contains(it) && !it.closest('.lang-toggle, summary')) close(false);
    });
    document.addEventListener('click', function (e) { if (isOpen() && !root.contains(e.target)) close(false); });
    root.addEventListener('focusout', function (e) { if (isOpen() && e.relatedTarget && !root.contains(e.relatedTarget)) close(false); });
    document.addEventListener('mori:menuopen', function (e) { if (isOpen() && (!e.detail || e.detail.menu !== pop)) close(false); });
    var api = { open: open, close: close, toggle: toggle, isOpen: isOpen };
    btn._moriMenu = api;
    return api;
  }
  function closeMenus() { try { document.dispatchEvent(new CustomEvent('mori:menuopen', { detail: { menu: null } })); } catch (e) { /* 무시 */ } }

  // ── 오른쪽 슬라이드 패널 (georu ui-panel.js → MoriUI.panel) ─────────────────────────────
  // 마크업: <aside class="ui-panel" data-panel="host" data-title-key="…" data-title="호스트 상세" data-width="62%|520"
  //          [data-dock="none"] [data-dock-label-key] [data-dock-icon] [data-panel-tab]> 내용(id 유지) [<div data-panel-foot>바닥 단추</div>] </aside>
  //   여는 단추 [data-panel-open="host"] · 안쪽 [data-panel-close]. 처음부터 DOM 에 있고 닫혀도 지우지 않는다(내용 노드를 옮기기만 함).
  //   닫힘 = translateX(100%) + visibility:hidden + inert + aria-hidden. 한 번에 하나, 다른 패널을 열면 딤을 유지한 채 바꾼다.
  //   딤은 LNB 오른쪽(--shell-w, 접힘을 따라감)부터. 모달(<dialog open>)이 위에 있으면 키(Esc · Tab · ↑↓)를 양보한다.
  var PANELS = {}, openName = null, dimEl = null;
  var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])';
  function lsGet(k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { if (v == null) window.localStorage.removeItem(k); else window.localStorage.setItem(k, String(v)); } catch (e) { /* 막힌 저장소 — 기억만 못 함 */ } }
  function mq(q) { return !!(window.matchMedia && window.matchMedia(q).matches); }
  function isNarrow() { return mq('(max-width: 900px)'); }
  function shellW() {
    if (isNarrow() || !document.body.classList.contains('has-shell')) return 0;
    return parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--shell-w')) || 0;
  }
  function appKey() {
    var b = document.body;
    if (b.classList.contains('app-ui')) return 'ui';
    if (b.classList.contains('app-admin')) return 'admin';
    return (location.pathname.replace(/[^a-z0-9]+/gi, '_').replace(/^_|_$/g, '') || 'page');
  }
  function tabOf(el) {
    var p = el.closest ? el.closest('[data-tab-panel], .tab-panel, .atab-panel') : null;
    if (!p) return '';
    return p.getAttribute('data-tab-panel') || (p.id || '').replace(/^a?tab_/, '');
  }
  function visibleEls(root, sel) { return Array.prototype.filter.call(root.querySelectorAll(sel), function (el) { return el.getClientRects().length > 0 && !el.closest('[inert]'); }); }
  function panelTitleText(st) { return st.customTitle != null ? st.customTitle : (st.titleKey ? t(st.titleKey, st.title) : st.title); }
  function widthKey(st) { return 'mori.panel.' + appKey() + '.' + (st.tab || '-') + '.' + st.name + '.w'; }
  function panelLimits() { var avail = window.innerWidth - shellW(), min = Math.min(360, avail); return { min: min, max: Math.max(min, avail - 80) }; }
  function defaultWidth(st) {
    var avail = window.innerWidth - shellW(), w = String(st.width || '520');
    return /%$/.test(w) ? avail * parseFloat(w) / 100 : (parseFloat(w) || 520);
  }
  function setOpenW() {
    var st = openName && PANELS[openName];
    document.documentElement.style.setProperty('--panel-open-w', st ? Math.round(st.el.getBoundingClientRect().width) + 'px' : '0px');
  }
  function applyWidth(st, px) {
    var el = st.el, grip = el.querySelector(':scope > .p-grip'), lim = panelLimits();
    el.style.setProperty('--panel-w-def', Math.round(defaultWidth(st)) + 'px');
    if (isNarrow()) { el.style.removeProperty('--panel-w'); st.cur = null; }   // 900px 이하는 CSS 가 폭을 정함 (기억도 읽지 않음)
    else {
      var w = px != null ? px : (Number(lsGet(widthKey(st))) || defaultWidth(st));
      st.cur = Math.round(Math.max(lim.min, Math.min(lim.max, w)));
      el.style.setProperty('--panel-w', st.cur + 'px');
    }
    if (grip) {
      grip.setAttribute('aria-valuemin', String(Math.round(lim.min))); grip.setAttribute('aria-valuemax', String(Math.round(lim.max)));
      grip.setAttribute('aria-valuenow', String(st.cur || Math.round(el.getBoundingClientRect().width)));
    }
    if (openName === st.name) setOpenW();
  }
  function panelLabels(st) {
    var el = st.el, h = el.querySelector(':scope > .p-head .p-title');
    if (h) h.textContent = panelTitleText(st);
    var x = el.querySelector(':scope > .p-head .x'), pv = el.querySelector(':scope > .p-head .p-prev'), nx = el.querySelector(':scope > .p-head .p-next'),
      grip = el.querySelector(':scope > .p-grip');
    if (x) { x.setAttribute('aria-label', t('ui.close', '닫기')); x.title = t('ui.close', '닫기'); }
    if (pv) { pv.setAttribute('aria-label', t('ui.panel.prev', '이전 항목')); pv.title = pv.getAttribute('aria-label') + ' (↑)'; }
    if (nx) { nx.setAttribute('aria-label', t('ui.panel.next', '다음 항목')); nx.title = nx.getAttribute('aria-label') + ' (↓)'; }
    if (grip) grip.setAttribute('aria-label', t('ui.panel.resize', '패널 폭 조절'));
  }
  function navButtons(st) {
    var el = st.el, nav = el.querySelector(':scope > .p-head .p-nav');
    if (!nav) return;
    nav.hidden = !st.onPrev && !st.onNext;
    nav.querySelector('.p-prev').disabled = !st.onPrev;
    nav.querySelector('.p-next').disabled = !st.onNext;
  }
  /** 패널 하나를 꾸민다 (마크업 aside → 머리 · 본문 · 바닥 · 손잡이). 이미 꾸민 것은 그대로. cfg 는 data-* 대신 줄 값 */
  function setupPanel(el, cfg) {
    cfg = cfg || {};
    var name = cfg.name || el.getAttribute('data-panel');
    if (!name) return null;
    if (el._moriPanel) return el._moriPanel;
    var st = { el: el, name: name, hooks: { open: [], close: [] }, guard: null, onPrev: null, onNext: null, customTitle: null, once: null };
    st.tab = cfg.tab != null ? cfg.tab : (el.getAttribute('data-panel-tab') || tabOf(el));
    st.titleKey = cfg.titleKey || el.getAttribute('data-title-key') || '';
    st.title = cfg.title || el.getAttribute('data-title') || '';
    st.width = String(cfg.width || el.getAttribute('data-width') || '520');
    var noDock = cfg.dock === false || el.getAttribute('data-dock') === 'none';
    st.dock = noDock ? null : {
      labelKey: cfg.dockLabelKey || el.getAttribute('data-dock-label-key') || st.titleKey,
      label: cfg.dockLabel || el.getAttribute('data-dock-label') || st.title,
      icon: cfg.dockIcon || el.getAttribute('data-dock-icon') || 'nav_list',
    };
    // <aside> 에는 role=dialog 를 줄 수 없다(axe aria-allowed-role) → 같은 속성 · 자식을 가진 <div> 로 바꿔 끼운다.
    // 꾸미기는 ui-kit.js 를 읽는 즉시(페이지 스크립트보다 먼저) 하므로 페이지 코드는 id 로 새 요소를 받는다
    if (el.tagName === 'ASIDE') {
      var d = document.createElement('div');
      Array.prototype.forEach.call(el.attributes, function (a) { d.setAttribute(a.name, a.value); });
      while (el.firstChild) d.appendChild(el.firstChild);
      if (el.parentNode) el.parentNode.replaceChild(d, el);
      el = d; st.el = d;
    }
    if (!el.id) el.id = 'ui_panel_' + name.replace(/[^a-z0-9_-]/gi, '_');
    var foot = el.querySelector(':scope > [data-panel-foot]');
    var kids = Array.prototype.slice.call(el.childNodes).filter(function (n) { return n !== foot; });
    var grip = document.createElement('div');
    grip.className = 'p-grip'; grip.setAttribute('role', 'separator'); grip.setAttribute('aria-orientation', 'vertical'); grip.tabIndex = 0;
    var head = document.createElement('div');
    head.className = 'p-head';
    head.innerHTML = '<h2 class="p-title" id="' + esc(el.id) + '_title" tabindex="-1"></h2>' +
      '<span class="p-nav" hidden><button type="button" class="p-prev">' + icon('nav_chevron-up') + '</button>' +
      '<button type="button" class="p-next">' + icon('nav_chevron-down') + '</button></span>' +
      '<button type="button" class="x" data-panel-close>' + icon('nav_close') + '</button>';
    var body = document.createElement('div');
    body.className = 'p-body';
    kids.forEach(function (n) { body.appendChild(n); });   // 옮기기만 — id · 리스너 그대로
    el.appendChild(head); el.appendChild(body);
    if (foot) { foot.classList.add('p-foot'); el.appendChild(foot); }
    el.appendChild(grip);   // 맨 뒤 — Tab 순서가 머리 → 본문 → 바닥 → 손잡이 (자리는 CSS 로 왼쪽 모서리)
    el.classList.add('ui-panel', 'is-ready');
    el.hidden = false;
    el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', el.id + '_title');
    el.setAttribute('aria-hidden', 'true'); el.inert = true;
    if (el.parentNode !== document.body) document.body.appendChild(el);   // main 의 overflow · 숨은 탭에 묶이지 않게
    el._moriPanel = st;
    PANELS[name] = st;
    head.querySelector('.p-prev').addEventListener('click', function () { if (st.onPrev) navGo(st, st.onPrev); });
    head.querySelector('.p-next').addEventListener('click', function () { if (st.onNext) navGo(st, st.onNext); });
    gripBind(st, grip);
    panelLabels(st);
    if (window.applyI18n) window.applyI18n(el);
    dockRender();
    return st;
  }
  function gripBind(st, grip) {
    grip.addEventListener('pointerdown', function (e) {
      if (isNarrow() || e.button !== 0) return;
      e.preventDefault();
      try { grip.setPointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
      var sx = e.clientX, sw = st.cur || st.el.getBoundingClientRect().width;
      st.el.classList.add('is-resizing');
      function mv(ev) { applyWidth(st, sw + (sx - ev.clientX)); }
      function up() {
        grip.removeEventListener('pointermove', mv); grip.removeEventListener('pointerup', up); grip.removeEventListener('pointercancel', up);
        st.el.classList.remove('is-resizing');
        if (st.cur) lsSet(widthKey(st), st.cur);
        try { window.dispatchEvent(new Event('resize')); } catch (err) { /* 무시 */ }   // 안쪽 차트 · 표가 폭을 다시 잰다
      }
      grip.addEventListener('pointermove', mv); grip.addEventListener('pointerup', up); grip.addEventListener('pointercancel', up);
    });
    grip.addEventListener('dblclick', function () { lsSet(widthKey(st), null); applyWidth(st); });
    grip.addEventListener('keydown', function (e) {
      if (isNarrow()) return;
      var lim = panelLimits(), cur = st.cur || st.el.getBoundingClientRect().width, w = null;
      if (e.key === 'ArrowLeft') w = cur + 40; else if (e.key === 'ArrowRight') w = cur - 40;
      else if (e.key === 'Home') w = lim.max; else if (e.key === 'End') w = lim.min;
      if (w === null) return;
      e.preventDefault(); applyWidth(st, w); lsSet(widthKey(st), st.cur);
    });
  }
  function getPanel(name) {
    if (PANELS[name]) return PANELS[name];
    var q = '[data-panel="' + String(name).replace(/["\\]/g, '') + '"]';   // 꾸민 뒤에는 PANELS 에 있음
    var el = document.querySelector('aside' + q + ', div' + q + ':not(.ui-dock-btn)');
    return el ? setupPanel(el) : null;
  }
  /** 마크업 없이 만들기. cfg: {title, titleKey, width, content(Node|HTML), foot(Node|HTML), tab, dock:false, dockIcon, dockLabel, dockLabelKey} */
  function define(name, cfg) {
    cfg = cfg || {};
    if (PANELS[name]) return PANELS[name];
    var el = document.createElement('aside');
    el.setAttribute('data-panel', name);
    if (cfg.content instanceof Node) el.appendChild(cfg.content); else if (cfg.content) el.innerHTML = cfg.content;
    if (cfg.foot) {
      var f = document.createElement('div'); f.setAttribute('data-panel-foot', '');
      if (cfg.foot instanceof Node) f.appendChild(cfg.foot); else f.innerHTML = cfg.foot;
      el.appendChild(f);
    }
    document.body.appendChild(el);
    var c = {}; Object.keys(cfg).forEach(function (k) { c[k] = cfg[k]; }); c.name = name; if (c.tab == null) c.tab = '';
    return setupPanel(el, c);
  }
  // 고친 것이 있으면 확인 → true(바로 진행) | Promise<boolean>
  function guardCheck(st) {
    var dirty = false;
    try { dirty = !!(st.guard && st.guard()); } catch (e) { dirty = false; }
    if (!dirty) return true;
    return confirmDialog({ title: t('ui.panel.guard_title', '고친 내용을 버릴까요?'), body: t('ui.panel.guard_body', '저장하지 않은 내용이 있어요. 닫으면 고친 내용이 사라집니다.'),
      danger: true, okLabel: t('ui.panel.discard', '버리고 닫기'), cancelLabel: t('ui.panel.keep', '계속 고치기') });
  }
  function after(okOrPromise, fn) {   // 확인이 필요 없으면 같은 흐름에서 바로 (열자마자 안쪽 칸에 초점을 줄 수 있게)
    if (okOrPromise === true) return Promise.resolve(fn());
    return Promise.resolve(okOrPromise).then(function (ok) { return ok ? fn() : false; });
  }
  function ensureDim() {
    if (dimEl) return dimEl;
    dimEl = document.createElement('div');
    dimEl.className = 'ui-panel-dim'; dimEl.hidden = true;
    dimEl.addEventListener('click', function () { panelClose(); });
    document.body.appendChild(dimEl);
    return dimEl;
  }
  function doOpen(st, opts, keepOpener) {
    var el = st.el;
    if (!keepOpener) st.opener = opts.opener || (document.activeElement && document.activeElement !== document.body ? document.activeElement : null);
    st.once = opts.onClose || null;
    closeMenus();
    applyWidth(st);
    ensureDim().hidden = false;
    dimEl.classList.add('is-on');
    el.inert = false; el.removeAttribute('aria-hidden'); el.classList.add('is-open');
    openName = st.name;
    document.documentElement.classList.add('ui-panel-open');
    panelLabels(st); navButtons(st); setOpenW();
    var f = opts.focus ? el.querySelector(opts.focus) : null;
    (f || el.querySelector(':scope > .p-head .p-title')).focus({ preventScroll: true });
    st.hooks.open.forEach(function (fn) { try { fn(el); } catch (e) { setTimeout(function () { throw e; }); } });
    if (opts.onOpen) opts.onOpen(el);
    el.dispatchEvent(new CustomEvent('open', { detail: { name: st.name } }));
    document.dispatchEvent(new CustomEvent('mori:panelopen', { detail: { name: st.name } }));
    dockPressed();
    return true;
  }
  function returnFocus(st) {
    var op = st.opener;
    if (op && document.contains(op) && op.getClientRects().length && !op.closest('[inert]') && !op.disabled) { op.focus({ preventScroll: true }); return; }
    // 연 행이 다시 그려져 사라졌으면 지금 구역으로 (dashboard.js 모달 닫기 규칙과 같음)
    var m = document.querySelector('.tab-panel.active, .atab-panel.active') || document.getElementById('main_content') || document.querySelector('main');
    if (m) { if (!m.hasAttribute('tabindex')) m.setAttribute('tabindex', '-1'); m.focus({ preventScroll: true }); }
  }
  function doClose(st, o) {
    o = o || {};
    var el = st.el;
    el.classList.remove('is-open'); el.inert = true; el.setAttribute('aria-hidden', 'true');
    if (openName === st.name) openName = null;
    if (!o.switching) {
      if (dimEl) { dimEl.classList.remove('is-on'); dimEl.hidden = true; }
      document.documentElement.classList.remove('ui-panel-open');
      setOpenW();
    }
    st.hooks.close.forEach(function (fn) { try { fn(el); } catch (e) { setTimeout(function () { throw e; }); } });
    var once = st.once; st.once = null;
    if (once) once(el);
    el.dispatchEvent(new CustomEvent('close', { detail: { name: st.name } }));
    document.dispatchEvent(new CustomEvent('mori:panelclose', { detail: { name: st.name } }));
    if (!o.switching && !o.noFocus) returnFocus(st);
    dockPressed();
    return true;
  }
  /** 열기 → Promise<boolean>. opts: {title(이번 대상 이름), width, focus(안쪽 선택자), opener, onOpen(el), onClose(el),
   *  onPrev, onNext(↑/↓ · 이전/다음 단추 — null 이면 숨김), guard(()→고친 것 있음)}. 모달 안에서는 열지 않는다(false) */
  function panelOpen(name, opts) {
    opts = opts || {};
    var st = getPanel(name) || define(name, opts);
    if (document.querySelector('dialog[open]')) {
      if (window.console) console.warn('MoriUI.panel: 모달 안에서는 패널을 열지 않습니다 —', name);
      return Promise.resolve(false);
    }
    if ('title' in opts) st.customTitle = opts.title;
    if (opts.width) st.width = String(opts.width);
    if ('onPrev' in opts || 'onNext' in opts) { st.onPrev = opts.onPrev || null; st.onNext = opts.onNext || null; }
    if ('guard' in opts) st.guard = opts.guard || null;
    if (openName === st.name) { panelLabels(st); navButtons(st); if (opts.onOpen) opts.onOpen(st.el); return Promise.resolve(true); }
    if (!openName) return Promise.resolve(doOpen(st, opts));
    var prev = PANELS[openName], opener = prev.opener;
    return after(guardCheck(prev), function () { doClose(prev, { switching: true }); st.opener = opts.opener || opener; return doOpen(st, opts, true); });
  }
  /** 닫기 → Promise<boolean> (고친 것이 있어 사용자가 [계속 고치기]를 고르면 false). name 을 안 주면 열린 패널 */
  function panelClose(name) {
    var st = name ? PANELS[name] : (openName && PANELS[openName]);
    if (!st || openName !== st.name) return Promise.resolve(true);
    return after(guardCheck(st), function () { return doClose(st); });
  }
  function panelToggle(name, opts) { return openName === name ? panelClose(name) : panelOpen(name, opts); }
  function navGo(st, fn) { return after(guardCheck(st), function () { fn(); return true; }); }
  /** 탭 전환 전 (shell.js). 열린 패널이 없거나 깨끗하면 닫고 true, 고친 것이 있으면 확인을 띄우고 false — 확인되면 닫은 뒤 retry() */
  function beforeLeave(retry) {
    if (!openName) return true;
    var st = PANELS[openName], g = guardCheck(st);
    if (g === true) { doClose(st, { noFocus: true }); return true; }
    g.then(function (ok) { if (ok) { doClose(st, { noFocus: true }); if (retry) retry(); } });
    return false;
  }
  document.addEventListener('keydown', function (e) {
    if (!openName || e.defaultPrevented) return;
    if (document.querySelector('dialog[open]')) return;   // 위에 뜬 모달에 양보 (패널 위 확인창이 정식 흐름)
    var st = PANELS[openName], el = st.el;
    if (e.key === 'Escape') { e.preventDefault(); panelClose(); return; }
    if (e.key === 'Tab') {
      var f = visibleEls(el, FOCUSABLE);
      if (!f.length) { e.preventDefault(); return; }
      var a = document.activeElement, first = f[0], last = f[f.length - 1];
      if (!el.contains(a)) { e.preventDefault(); first.focus(); }
      else if (e.shiftKey && (a === first || !f.includes(a) && a.classList.contains('p-title'))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && a === last) { e.preventDefault(); first.focus(); }
      return;
    }
    if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && el.querySelector(':scope > .p-head').contains(document.activeElement)) {
      var fn = e.key === 'ArrowUp' ? st.onPrev : st.onNext;
      if (fn) { e.preventDefault(); navGo(st, fn); }
    }
  });
  document.addEventListener('click', function (e) {
    var tg = e.target && e.target.closest ? e.target : null;
    if (!tg) return;
    var op = tg.closest('[data-panel-open]');
    if (op) { e.preventDefault(); panelToggle(op.getAttribute('data-panel-open'), { opener: op }); return; }
    var cl = tg.closest('[data-panel-close]');
    if (cl && cl.closest('.ui-panel')) { e.preventDefault(); panelClose(cl.closest('.ui-panel')._moriPanel ? cl.closest('.ui-panel')._moriPanel.name : null); }
  });
  window.addEventListener('resize', function () { if (openName) applyWidth(PANELS[openName]); });
  document.addEventListener('mori:langchange', function () { Object.keys(PANELS).forEach(function (k) { panelLabels(PANELS[k]); }); dockRender(); });
  function setNav(name, prev, next) { var st = getPanel(name); if (!st) return; st.onPrev = prev || null; st.onNext = next || null; navButtons(st); }
  function markPanel(name, on) {
    var st = getPanel(name); if (!st) return;
    st.marked = !!on;
    document.querySelectorAll('[data-panel-open="' + name + '"], .ui-dock [data-dock-panel="' + name + '"]').forEach(function (b) { b.toggleAttribute('data-marked', !!on); });
  }
  var panel = {
    open: panelOpen, close: panelClose, toggle: panelToggle,
    isOpen: function (name) { return name ? openName === name : !!openName; },
    current: function () { return openName; },
    title: function (name, text) { var st = getPanel(name); if (!st) return; st.customTitle = text == null ? null : String(text); panelLabels(st); },
    setNav: setNav, nav: setNav,
    guard: function (name, fn) { var st = getPanel(name); if (st) st.guard = fn || null; },
    on: function (name, evt, fn) {
      if (typeof evt === 'function') { fn = evt; evt = 'open'; }
      var st = getPanel(name); if (!st || !st.hooks[evt]) return function () {};
      st.hooks[evt].push(fn);
      return function () { var i = st.hooks[evt].indexOf(fn); if (i >= 0) st.hooks[evt].splice(i, 1); };
    },
    mark: function (name) { markPanel(name, true); }, unmark: function (name) { markPanel(name, false); },
    element: function (name) { var st = getPanel(name); return st ? st.el : null; },
    body: function (name) { var st = getPanel(name); return st ? st.el.querySelector(':scope > .p-body') : null; },
    define: define,
    setup: function (root) { (root || document).querySelectorAll('aside[data-panel]:not(.is-ready), div[data-panel]:not(.is-ready):not(.ui-dock-btn)').forEach(function (el) { setupPanel(el); }); },
    beforeLeave: beforeLeave,
  };

  // ── 독 막대 (오른쪽 가운데 · 좁은 화면은 오른쪽 아래 가로) — 탭마다 다시 그림 ────────────────
  // 순서(위 → 아래): 이 탭의 독 패널 → 구분선 → 자리(setSlot — NLQ 등) → 도움말(<template data-help> 가 있을 때)
  var dockEl = null, SLOTS = {};
  function currentTab() {
    var b = document.querySelector('#shell_side .tabs-nav button.active');
    return b ? (b.getAttribute('data-tab') || b.getAttribute('data-atab') || '') : (document.body.getAttribute('data-dock-tab') || '');
  }
  function helpTemplate(tab) {
    var list = document.querySelectorAll('template[data-help]');
    for (var i = 0; i < list.length; i++) { var k = list[i].getAttribute('data-help'); if (k === tab || k === '*' || (!tab && !k)) return list[i]; }
    return null;
  }
  function dockBtn(attr, val, ic, label, pressed) {
    return '<button type="button" class="ui-dock-btn" ' + attr + '="' + esc(val) + '"' + (pressed != null ? ' aria-pressed="' + (pressed ? 'true' : 'false') + '"' : '') +
      '>' + icon(ic) + '<span>' + esc(label) + '</span></button>';
  }
  function dockRender(tab) {
    if (!document.body) return;
    if (tab == null) tab = currentTab();
    var list = Object.keys(PANELS).map(function (k) { return PANELS[k]; }).filter(function (st) { return st.dock && (!st.tab || !tab || st.tab === tab); });
    var slots = Object.keys(SLOTS).map(function (k) { return SLOTS[k]; }).filter(function (s) { return !s.tabs || s.tabs.indexOf(tab) >= 0; })
      .sort(function (a, b) { return (a.order || 50) - (b.order || 50); });
    var hasHelp = !!helpTemplate(tab);
    if (!list.length && !slots.length && !hasHelp) {
      if (dockEl) dockEl.hidden = true;
      document.body.classList.remove('has-dock');
      return;
    }
    if (!dockEl) {
      dockEl = document.createElement('nav');
      dockEl.className = 'ui-dock'; dockEl.id = 'ui_dock';
      dockEl.addEventListener('click', function (e) {
        var b = e.target.closest('.ui-dock-btn'); if (!b) return;
        if (b.hasAttribute('data-dock-panel')) panelToggle(b.getAttribute('data-dock-panel'), { opener: b });
        else if (b.hasAttribute('data-dock-help')) help.toggle(undefined, b);
        else { var s = SLOTS[b.getAttribute('data-dock-slot')]; if (s && s.onClick) s.onClick(b); }
      });
      document.body.appendChild(dockEl);
    }
    dockEl.setAttribute('aria-label', t('ui.dock.aria', '보조 패널'));
    var html = list.map(function (st) {
      return dockBtn('data-dock-panel', st.name, st.dock.icon, st.dock.labelKey ? t(st.dock.labelKey, st.dock.label) : st.dock.label, openName === st.name);
    }).join('');
    var tail = slots.map(function (s) {
      return dockBtn('data-dock-slot', s.key, s.icon || 'nav_list', s.labelKey ? t(s.labelKey, s.label) : (s.label || s.key), s.panel ? openName === s.panel : null);
    }).join('') + (hasHelp ? dockBtn('data-dock-help', tab || '*', 'nav_help', t('ui.help', '도움말'), openName === 'help') : '');
    dockEl.innerHTML = html + (html && tail ? '<span class="ui-dock-sep" aria-hidden="true"></span>' : '') + tail;
    list.forEach(function (st) {
      var b = dockEl.querySelector('[data-dock-panel="' + st.name + '"]');
      if (b) { b.setAttribute('aria-controls', st.el.id); if (st.marked) b.setAttribute('data-marked', ''); }
    });
    dockEl.hidden = false;
    document.body.classList.add('has-dock');
    dockAway();
  }
  // 독에 단추가 없는 패널(행 상세 · 경보 처리 …)이 열려 있으면 독을 숨긴다 — 패널 왼쪽에 붙은 독이 뒤 목록 표(좁은 화면은 패널 바닥 단추)를 가렸다(N10).
  // 독에서 연 패널(질의 · 도움말 · 진단 …)은 눌린 단추가 있으므로 그대로 — 그 단추로 닫고 서로 바꾼다
  function dockAway() { if (dockEl) dockEl.classList.toggle('is-away', !!openName && !dockEl.querySelector('[aria-pressed="true"]')); }
  function dockPressed() {
    if (!dockEl) return;
    dockEl.querySelectorAll('[data-dock-panel]').forEach(function (b) { b.setAttribute('aria-pressed', openName === b.getAttribute('data-dock-panel') ? 'true' : 'false'); });
    dockEl.querySelectorAll('[data-dock-help]').forEach(function (b) { b.setAttribute('aria-pressed', openName === 'help' ? 'true' : 'false'); });
    dockEl.querySelectorAll('[data-dock-slot]').forEach(function (b) { var s = SLOTS[b.getAttribute('data-dock-slot')]; if (s && s.panel) b.setAttribute('aria-pressed', openName === s.panel ? 'true' : 'false'); });
    dockAway();
  }
  var dock = {
    render: dockRender, currentTab: currentTab,
    /** 자리 하나 (NLQ 등). o: {label, labelKey, icon, onClick(btn), order(작을수록 위, 기본 50), tabs([탭 이름] — 없으면 모든 탭), panel(누르면 여는 패널 이름 → aria-pressed)} */
    setSlot: function (key, o) { o = o || {}; o.key = key; SLOTS[key] = o; dockRender(); },
    removeSlot: function (key) { delete SLOTS[key]; dockRender(); },
    element: function () { return dockEl; },
  };

  // ── 도움말 서랍 — 탭마다 <template data-help="tab"> (복제해 넣음) · [data-help-move="tab"] (노드를 옮겼다가 닫으면 제자리) ──
  var helpMoved = [];
  function helpRestore() {
    helpMoved.forEach(function (m) { if (m.ph.parentNode) { m.ph.parentNode.insertBefore(m.node, m.ph); m.ph.parentNode.removeChild(m.ph); } });
    helpMoved = [];
  }
  var help = {
    has: function (tab) { return !!helpTemplate(tab == null ? currentTab() : tab); },
    open: function (tab, opener) {
      if (tab == null) tab = currentTab();
      var tpl = helpTemplate(tab);
      if (!tpl) return Promise.resolve(false);
      var st = PANELS.help || define('help', { titleKey: 'ui.help', title: '도움말', width: '480', dock: false, tab: '' });
      if (!st._helpHooked) { st._helpHooked = true; st.hooks.close.push(helpRestore); }
      var body = st.el.querySelector(':scope > .p-body');
      helpRestore(); body.innerHTML = '';
      body.appendChild(tpl.content.cloneNode(true));
      document.querySelectorAll('[data-help-move="' + tab + '"]').forEach(function (node) {
        var ph = document.createComment('help-move'); node.parentNode.insertBefore(ph, node); body.appendChild(node); helpMoved.push({ node: node, ph: ph });
      });
      body.classList.add('ui-prose');
      body.tabIndex = 0;   // 글만 있는 서랍도 키보드로 스크롤 (axe scrollable-region-focusable)
      if (window.applyI18n) window.applyI18n(body);
      var page = tpl.getAttribute('data-title') || ((document.getElementById('shell_title') || {}).textContent || '').trim();
      return panelOpen('help', { title: page ? t('ui.help.title', '도움말 · {page}', { page: page }) : t('ui.help', '도움말'), opener: opener });
    },
    close: function () { return openName === 'help' ? panelClose('help') : Promise.resolve(true); },
    toggle: function (tab, opener) { return openName === 'help' ? panelClose('help') : help.open(tab, opener); },
  };
  // 마크업 패널은 바로(뒤 페이지 스크립트가 곧장 열 수 있게) + DOMContentLoaded 에 한 번 더(뒤에 놓인 것)
  function bootPanels() { panel.setup(document); dockRender(); }
  if (document.body) bootPanels();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bootPanels);

  window.MoriUI = {
    esc: esc, t: t, icon: icon,
    statusMeta: statusMeta, statusLabel: statusLabel, statusBadge: statusBadge, chip: chip,
    kpi: kpi, kpis: kpis, stepper: stepper, progress: progress, empty: empty, loading: loading, alert: alert, errorInto: errorInto,
    table: table, modal: modal, confirm: confirmDialog, backdropClose: backdropClose,
    ring: ring, code: code,
    safeHref: safeHref, fmtTime: fmtTime, fmtTimeCell: fmtTimeCell, today: today, note: note, respDetail: respDetail, httpError: httpError,
    day: day, REM_ORDER: REM_ORDER, impLabel: impLabel, tabs: tabs, showDialog: showDialog, closeDialog: closeDialog,
    range: range, menu: menu, panel: panel, dock: dock, help: help,
  };
})();
