// 색상 테마 고르기 (docs/redesign-georu-plan.md Phase 1B).
// 서버가 첫 HTML 의 <html data-theme> 를 쿠키값으로 넣어 두고, 여기서는 고르기만 처리한다.
// 고르면 ① <html data-theme> 를 바꿔 즉시 반영 ② 쿠키 mori_theme 에 1년 저장 (새로고침 · 서버 왕복 없음).
(function () {
  'use strict';
  var COOKIE = 'mori_theme';
  var ALLOWED = ['blue', 'teal', 'purple', 'ink'];   // templates/_theme.py THEMES 와 같게

  function saveTheme(value) {
    var secure = location.protocol === 'https:' ? '; secure' : '';
    document.cookie = COOKIE + '=' + value + '; path=/; max-age=' + (60 * 60 * 24 * 365) + '; samesite=lax' + secure;
  }

  function setTheme(value) {
    if (ALLOWED.indexOf(value) < 0) return;
    document.documentElement.setAttribute('data-theme', value);
    saveTheme(value);
    document.querySelectorAll('[data-theme-value]').forEach(function (el) {
      el.setAttribute('aria-checked', el.getAttribute('data-theme-value') === value ? 'true' : 'false');
    });
    if (typeof window.onThemeChange === 'function') { try { window.onThemeChange(value); } catch (e) { /* 무시 */ } }
  }
  window.setTheme = setTheme;

  function init() {
    var root = document.getElementById('theme_picker');
    if (!root) return;
    var btn = document.getElementById('theme_btn');
    var pop = document.getElementById('theme_pop');
    // 공용 팝오버(MoriUI.menu — 계정 메뉴와 같은 동작: aria-expanded · ↑↓ · Esc · 바깥 누름 · 초점 이탈)
    if (window.MoriUI && window.MoriUI.menu) {
      var m = window.MoriUI.menu(btn, pop, { items: '.tp-opt' });
      pop.addEventListener('click', function (e) {
        var opt = e.target.closest('[data-theme-value]');
        if (!opt) return;
        setTheme(opt.getAttribute('data-theme-value'));
        m.close(true);
      });
      return;
    }
    // ui-kit.js 가 없는 쪽(예비) — 같은 동작을 여기서
    function close() { pop.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
    function open() {
      pop.hidden = false; btn.setAttribute('aria-expanded', 'true');
      var cur = pop.querySelector('[aria-checked="true"]') || pop.querySelector('.tp-opt');
      if (cur) cur.focus();
    }
    btn.addEventListener('click', function (e) { e.stopPropagation(); if (pop.hidden) open(); else close(); });
    pop.addEventListener('click', function (e) {
      var opt = e.target.closest('[data-theme-value]');
      if (!opt) return;
      setTheme(opt.getAttribute('data-theme-value'));
      close(); btn.focus();
    });
    pop.addEventListener('keydown', function (e) {
      var opts = Array.prototype.slice.call(pop.querySelectorAll('.tp-opt'));
      var i = opts.indexOf(document.activeElement);
      if (e.key === 'ArrowDown') { e.preventDefault(); opts[(i + 1) % opts.length].focus(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); opts[(i - 1 + opts.length) % opts.length].focus(); }
      else if (e.key === 'Escape') { e.preventDefault(); close(); btn.focus(); }
    });
    document.addEventListener('click', function (e) { if (!root.contains(e.target)) close(); });
    root.addEventListener('focusout', function (e) { if (!pop.hidden && e.relatedTarget && !root.contains(e.relatedTarget)) close(); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
