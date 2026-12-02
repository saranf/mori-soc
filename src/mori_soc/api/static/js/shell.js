// 앱 셸 동작 (#redesign-georu 3.5단계 · LNB·GNB 점검) — 좁은 화면 서랍 · 상단 바 화면 이름 동기화 · 계정 메뉴 · 접힌 메뉴 이름표.
// 탭 전환 자체는 기존 switchTab(대시보드) / switchAdminTab(콘솔) 이 한다. 여기서는 그 앞뒤로 이름 · 서랍 · 패널 · 독만 맞춘다.
//   - 탭이 바뀌기 전: 열린 슬라이드 패널을 닫는다(고친 것이 있으면 MoriUI.panel 의 확인 → 확인되면 그때 전환)
//   - 탭이 바뀐 뒤: 상단 바 제목 · aria-current(메뉴 + 하단 탭) · 독 막대(MoriUI.dock.render) 다시 그림
// 공개: window.MoriShell = {setAccount, syncTitle, closeAccountMenu}, window.toggleAccountMenu (옛 이름 — 계정 메뉴 여닫기)
(function () {
  'use strict';
  var body = document.body;
  var side = document.getElementById('shell_side');
  if (!side) return;
  body.classList.add('has-shell');   // 서버가 이미 넣지만(첫 화면 깜빡임 방지) 혹시 몰라 한 번 더
  var tt = function (k, f) { return window.t ? window.t(k, f) : f; };
  var burger = document.getElementById('shell_burger');
  var backdrop = document.getElementById('shell_backdrop');
  var titleEl = document.getElementById('shell_title');
  var closeBtn = document.getElementById('shell_close');
  var tip = document.getElementById('shell_tip');

  function isDrawer() { return window.matchMedia('(max-width: 900px)').matches; }
  function isMini() { return !isDrawer() && document.documentElement.classList.contains('shell-mini'); }
  // 서랍 모드: 닫힌 메뉴는 Tab 으로 못 들어가게(inert), 열린 동안은 뒤 화면을 inert — 초점이 메뉴 안에 머문다
  function applyInert() {
    var drawer = isDrawer(), open = body.classList.contains('shell-open');
    side.inert = drawer && !open;
    document.querySelectorAll('.wrap, .bottom-nav, .admin-bottom-nav, .nlq-fab, .ui-dock').forEach(function (el) { el.inert = drawer && open; });
  }
  function applyLabels() {
    side.setAttribute('aria-label', tt('shell.nav_aria', '메뉴'));
    // 접은 메뉴에서는 글자가 안 보이므로 항목 이름을 aria-label 로 (보이는 이름표는 아래 showTip — title 툴팁은 늦고 키보드로 안 보였다)
    side.querySelectorAll('.shell-nav button, .shell-nav a').forEach(function (el) {
      var l = el.querySelector('.sn-label'); if (l) { el.setAttribute('aria-label', l.textContent); el.removeAttribute('title'); }
    });
    var mb = document.getElementById('shell_mini_btn');
    if (mb) {
      var mini = document.documentElement.classList.contains('shell-mini');
      var ml = mini ? tt('shell.expand', '메뉴 펼치기') : tt('shell.collapse', '메뉴 접기');
      mb.setAttribute('aria-pressed', mini ? 'true' : 'false'); mb.setAttribute('aria-label', ml); mb.removeAttribute('title');
      var lb = mb.querySelector('.sn-label'); if (lb) { lb.textContent = ml; lb.setAttribute('data-i18n', mini ? 'shell.expand' : 'shell.collapse'); }
    }
    if (!burger) return;
    var open = body.classList.contains('shell-open');
    var label = open ? tt('shell.menu_close', '메뉴 닫기') : tt('shell.menu', '메뉴 열기');
    burger.setAttribute('aria-label', label); burger.setAttribute('title', label);
  }
  function setOpen(open) {
    body.classList.toggle('shell-open', open);
    if (backdrop) backdrop.hidden = !open;
    if (burger) burger.setAttribute('aria-expanded', open ? 'true' : 'false');
    applyInert(); applyLabels();
    if (open) { var a = side.querySelector('.shell-nav .active') || side.querySelector('.shell-nav button, .shell-nav a'); if (a) a.focus(); }
  }
  // 메뉴 접기/펼치기 — 쿠키 mori_nav(mini|full, 1년)로 유지. 서버 렌더의 첫 줄 스크립트가 같은 쿠키를 읽는다
  var miniBtn = document.getElementById('shell_mini_btn');
  if (miniBtn) miniBtn.addEventListener('click', function () {
    var mini = document.documentElement.classList.toggle('shell-mini');
    var secure = location.protocol === 'https:' ? '; secure' : '';
    document.cookie = 'mori_nav=' + (mini ? 'mini' : 'full') + '; path=/; max-age=' + (60 * 60 * 24 * 365) + '; samesite=lax' + secure;
    applyLabels(); hideTip();
    if (miniBtn.matches(':focus-visible')) showTip(miniBtn);
  });
  if (burger) burger.addEventListener('click', function () { setOpen(!body.classList.contains('shell-open')); });
  if (backdrop) backdrop.addEventListener('click', function () { setOpen(false); if (burger) burger.focus(); });
  if (closeBtn) closeBtn.addEventListener('click', function () { setOpen(false); if (burger) burger.focus(); });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && body.classList.contains('shell-open') && !e.defaultPrevented) { setOpen(false); if (burger) burger.focus(); }
  });
  window.addEventListener('resize', function () { if (!isDrawer() && body.classList.contains('shell-open')) setOpen(false); else applyInert(); hideTip(); });
  applyInert(); applyLabels();

  // ── 접힌 메뉴 이름표 — :hover · :focus-visible 에 오른쪽 8px (position:fixed 라 메뉴 스크롤 상자에 잘리지 않음) ──
  function tipText(el) {
    var l = el.querySelector('.sn-label');
    return (l && l.textContent.trim()) || el.getAttribute('aria-label') || '';
  }
  function showTip(el) {
    if (!tip || !isMini()) return;
    var txt = tipText(el); if (!txt) return;
    var r = el.getBoundingClientRect();
    tip.textContent = txt;
    tip.style.left = Math.round(r.right + 8) + 'px';
    tip.style.top = Math.round(r.top + r.height / 2) + 'px';
    tip.hidden = false;
  }
  function hideTip() { if (tip) tip.hidden = true; }
  var TIP_SEL = '.shell-nav button, .shell-nav a, #shell_mini_btn, .shell-foot a';
  side.addEventListener('mouseover', function (e) { var el = e.target.closest(TIP_SEL); if (el) showTip(el); });
  side.addEventListener('mouseout', function (e) { var el = e.target.closest(TIP_SEL); if (el && !el.contains(e.relatedTarget)) hideTip(); });
  side.addEventListener('focusin', function (e) { var el = e.target.closest(TIP_SEL); if (el && el.matches(':focus-visible')) showTip(el); });
  side.addEventListener('focusout', hideTip);
  var scrollBox = document.getElementById('shell_scroll');
  if (scrollBox) scrollBox.addEventListener('scroll', hideTip, { passive: true });

  // ── 상단 바 그림자 — 스크롤 뒤에만 (띠가 분명하게) ──
  function onScroll() { body.classList.toggle('shell-scrolled', window.scrollY > 0); }
  window.addEventListener('scroll', onScroll, { passive: true }); onScroll();

  // ── 계정 메뉴 — 두 앱 공용 (MoriUI.menu: aria-expanded · Esc 로 닫고 단추로 초점 · ↑↓ · 바깥 누름 · 항목 누르면 닫힘) ──
  var acctBtn = document.getElementById('account_btn');
  var acctMenu = document.getElementById('account_menu');
  var acct = (acctBtn && acctMenu && window.MoriUI && window.MoriUI.menu)
    ? window.MoriUI.menu(acctBtn, acctMenu, { items: '.ui-menu-item, .lang-toggle button' }) : null;
  window.toggleAccountMenu = function () { if (acct) acct.toggle(); };   // 옛 이름 (인라인 onclick 이 남아 있어도 동작)
  function closeAccountMenu() { if (acct) acct.close(false); }

  /** 계정 단추 · 메뉴 머리 채우기 — me: {username, role, displayName|display_name, department}. 사용자 글자는 textContent 만 */
  var lastMe = null;
  function setAccount(me) {
    if (!me) return;
    lastMe = me;
    var uname = me.username && me.username !== 'anonymous' ? String(me.username) : '';
    var shown = String(me.displayName || me.display_name || '') || uname;
    var nameEl = acctBtn && acctBtn.querySelector('.acct-name');
    if (nameEl && uname) { nameEl.removeAttribute('data-i18n'); nameEl.textContent = uname; }
    var initial = (shown || uname).trim().charAt(0);
    ['acct_avatar', 'acct_menu_avatar'].forEach(function (id) { var a = document.getElementById(id); if (a && initial) a.textContent = initial; });
    var mn = document.getElementById('acct_menu_name');
    if (mn && shown) { mn.removeAttribute('data-i18n'); mn.textContent = shown; mn.title = uname && shown !== uname ? uname : ''; }
    var roleEl = document.getElementById('acct_menu_role');
    if (roleEl) {
      roleEl.hidden = !me.role;
      if (me.role) { roleEl.setAttribute('data-role', me.role); roleEl.textContent = tt('shell.role.' + me.role, me.role); }
    }
    var dept = document.getElementById('acct_menu_dept');
    if (dept) dept.textContent = me.department ? String(me.department) : '';
  }

  // 상단 바 화면 이름 = 지금 활성 메뉴의 글자 (i18n 키도 옮겨 언어 전환 때 같이 바뀜)
  function syncTitle() {
    var active = side.querySelector('.tabs-nav button.active .sn-label');
    if (!active || !titleEl) return;
    var key = active.getAttribute('data-i18n');
    if (key) titleEl.setAttribute('data-i18n', key);
    titleEl.textContent = active.textContent;
    // 지금 화면에서만 뜻이 있는 상단 바 동작(data-tab-scope="overview" 등)은 그 화면에서만 보인다 — 제목 쪽에 두어 숨겨도 오른쪽이 밀리지 않음
    var btn = active.closest('button');
    var cur = btn ? (btn.getAttribute('data-tab') || btn.getAttribute('data-atab') || '') : '';
    document.querySelectorAll('.topbar [data-tab-scope]').forEach(function (el) {
      el.hidden = (' ' + el.getAttribute('data-tab-scope') + ' ').indexOf(' ' + cur + ' ') < 0;
    });
    applyLabels();   // 언어 전환 뒤에도 메뉴 이름표를 새 언어로
    document.querySelectorAll('#shell_side .tabs-nav button, .bottom-nav button, .admin-bottom-nav button').forEach(function (b) {
      if (b.classList.contains('active')) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
    if (lastMe) setAccount(lastMe);   // 역할 칩 글자를 새 언어로
  }
  function curTab() {
    var b = side.querySelector('.tabs-nav button.active');
    return b ? (b.getAttribute('data-tab') || b.getAttribute('data-atab') || '') : '';
  }
  function wrap(name) {
    var orig = window[name];
    if (typeof orig !== 'function' || orig._shellWrapped) return;
    var w = function () {
      var self = this, args = arguments, tab = args[0];
      // 다른 탭으로 갈 때만 열린 패널을 닫는다(같은 탭 다시 그리기 — 언어 전환 등 — 는 그대로). 고친 것이 있으면 확인 뒤 다시 부름
      var U = window.MoriUI;
      if (U && U.panel && typeof tab === 'string' && tab !== curTab() && !U.panel.beforeLeave(function () { w.apply(self, args); })) return undefined;
      closeAccountMenu();
      var r = orig.apply(this, args);
      syncTitle();
      // 주소에 지금 탭을 남긴다 → 새로고침 · 뒤로 가기 · 링크 공유 때 같은 화면 (hashchange 는 안 일으킴)
      if (typeof tab === 'string' && /^[a-z_]+$/.test(tab) && location.hash !== '#' + tab) {
        try { history.replaceState(null, '', location.pathname + location.search + '#' + tab); } catch (e) { /* 무시 */ }
      }
      if (isDrawer()) setOpen(false);
      if (U && U.dock) U.dock.render();
      return r;
    };
    w._shellWrapped = true;
    window[name] = w;
  }
  // 다른 앱으로 넘어가도 메뉴 스크롤 위치 유지 (두 화면의 메뉴 구성이 같으므로)
  if (scrollBox) {
    try { var y = sessionStorage.getItem('mori_shell_scroll'); if (y) scrollBox.scrollTop = Number(y) || 0; } catch (e) { /* 무시 */ }
    window.addEventListener('pagehide', function () { try { sessionStorage.setItem('mori_shell_scroll', String(scrollBox.scrollTop)); } catch (e) { /* 무시 */ } });
  }
  wrap('switchTab');
  wrap('switchAdminTab');
  function afterLoad() { syncTitle(); if (window.MoriUI && window.MoriUI.dock) window.MoriUI.dock.render(); }
  // 역할에 따라 첫 탭이 바뀌거나(applyAdminRoleTabs) 해시로 들어온 경우를 위해 한 번 더
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', afterLoad); else afterLoad();
  window.addEventListener('load', function () {
    afterLoad();
    // 언어 전환 뒤 메뉴 · ☰ 이름표도 새 언어로 (setLang 은 i18n 런타임이 이 파일보다 늦게 정의)
    var origLang = window.setLang;
    if (typeof origLang === 'function' && !origLang._shellWrapped) {
      var wl = function () { var r = origLang.apply(this, arguments); applyLabels(); if (lastMe) setAccount(lastMe); return r; };
      wl._shellWrapped = true;
      window.setLang = wl;
    }
  });
  window.shellSyncTitle = syncTitle;
  window.MoriShell = { setAccount: setAccount, syncTitle: syncTitle, closeAccountMenu: closeAccountMenu };
})();
