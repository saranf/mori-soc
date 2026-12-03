"""로그인/가입 요청 페이지 (render_login_html, render_signup_request_html).

georu-design "공용 화면 › 로그인 › 새 버전 A 나눔형" 기준 (#redesign-georu Phase 2):
왼쪽 제품 소개(로고 · 한 줄 메시지 · 믿을 점 3가지 · 그림) + 오른쪽 폼. 900px 이하는 폼 위에 로고만.
스타일은 static/css/tokens.css + components.css(앱과 같은 .ui-alert · .ui-logo-mark — R8) + auth.css,
색상 테마는 쿠키 mori_theme (templates/_theme.py).
기존 동작(id · POST /auth/login · next_url · 가입 요청 API)은 그대로.
"""
import html as _html

from mori_soc.api._ui_kit import icon_svg
from mori_soc.api.templates._common import *  # noqa: F401,F403
from mori_soc.api.templates._login_art import LOGIN_ART_SVG


def _is_demo_mode() -> bool:
    """데모 모드면 로그인 화면에 '데모 환경' 띠를 보인다 (계정 · 비밀번호는 보이지 않음).

    데모 계정이 실제로 만들어지는 조건과 같다(_env.production_mode 의 반대).
    """
    from mori_soc._env import production_mode
    return not production_mode()


_AUTH_CSS = ("tokens.css", "components.css", "auth.css")


def _logo(cls: str = "") -> str:
    """로고 마크(lg) + 제품 이름 — 왼쪽 패널과 좁은 화면 폼 위가 같은 마크업."""
    return (f'<div class="ls-logo{(" " + cls) if cls else ""}"><span class="ui-logo-mark lg" aria-hidden="true">M</span>'
            '<div class="ls-name"><b>MORI SOC</b><span data-i18n="auth.brand_sub">Audit-Ready Security Operations</span></div></div>')


def _error_alert(el_id: str, text: str = "", hidden: bool = True) -> str:
    """오류 띠 = 앱과 같은 .ui-alert(아이콘 + 글자). 글자는 안쪽 .body 에 (JS 는 #<id>_text 의 textContent 만 바꿈)."""
    return (f'<div class="ui-alert t-danger" id="{el_id}" role="alert"{" hidden" if hidden else ""}>{icon_svg("status_error")}'
            f'<div class="body" id="{el_id}_text">{_html.escape(text)}</div></div>')


def _brand_panel() -> str:
    points = "".join(
        f'<li>{icon_svg("action_check")}<span data-i18n="auth.panel.point{i}">{text}</span></li>'
        for i, text in enumerate((
            "기존 보안 도구(Zabbix · Wazuh · Fleet) 위에 얹어 씁니다",
            "모든 조치 · 열람 이력을 감사 증적으로 남깁니다",
            "역할별로 메뉴와 권한을 나눕니다",
        ), start=1)
    )
    return f"""<section class="ls-brand" aria-labelledby="ls_headline">
    {_logo()}
    <h2 id="ls_headline" data-i18n-html="auth.panel.headline">보안 운영 기록이<br>그대로 심사 증적이 됩니다</h2>
    <p class="ls-lead" data-i18n="auth.panel.lead">알림 분류 · 인시던트 · 자산 · 계정 검토를 한곳에서 처리하고, 처리한 내용은 ISMS-P · ISO 27001 증적으로 바로 내보냅니다.</p>
    <ul class="ls-points">{points}</ul>
    {LOGIN_ART_SVG}
  </section>"""


def render_login_html(error: str = "", next_url: str = "/ui", theme: str = DEFAULT_THEME) -> str:
    """로그인 페이지 HTML 반환 (KO/EN 토글 · 색상 테마 지원)."""
    demo_band = ('<div class="env-band" data-i18n="auth.demo_band">데모 환경 — 실제 데이터를 넣지 마세요</div>'
                 if _is_demo_mode() else "")
    i18n_runtime = cached_i18n_script("login")
    toggle_widget = _i18n_toggle_html()
    return page_head("login.doctitle", "MORI SOC 로그인", theme, css=_AUTH_CSS) + f"""
<body>
  {toggle_widget}
  <div class="login-split">
  {_brand_panel()}
  <main class="ls-form">
    {_logo("ls-logo-m")}
    {demo_band}
    <h1 data-i18n="login.title">로그인</h1>
    <p class="sub" data-i18n="login.sub">관리자에게 받은 계정으로 들어갑니다</p>
    {_error_alert("login_error", error, hidden=not error)}
    <form id="login_form" novalidate>
      <div class="field"><label for="username" data-i18n="login.label.username">아이디</label>
        <input id="username" name="username" type="text" autocomplete="username" placeholder="예: hong.gildong" data-i18n-placeholder="login.placeholder.username" /></div>
      <div class="field"><label for="password" data-i18n="login.label.password">비밀번호</label>
        <input id="password" name="password" type="password" autocomplete="current-password" aria-describedby="caps_hint" />
        <span class="hint" id="caps_hint" hidden data-i18n="login.caps">⇪ Caps Lock 이 켜져 있습니다</span></div>
      <div class="ls-row"><label class="check"><input type="checkbox" id="remember_id" /> <span data-i18n="login.remember">아이디 저장</span></label></div>
      <button class="btn primary" id="login_btn" type="submit" data-i18n="login.button.login">로그인</button>
    </form>
    <div class="status-line" id="status" aria-live="polite"></div>
    <div class="ls-alt"><span data-i18n="login.footer.no_account">계정이 없으신가요?</span> <a href="/signup-request" data-i18n="login.footer.signup_link">가입 요청 →</a></div>
    {page_foot("ls-foot", sep=True)}
  </main>
  </div>
  {i18n_runtime}
  <script>
    // 돌아갈 주소는 같은 사이트 경로만 ("/" 한 개로 시작, "//" · "/\\" 거부) — 서버 검증과 이중 방어
    const rawNext = {json.dumps(next_url).replace("<", chr(92) + "u003c")};
    const nextUrl = (typeof rawNext === 'string' && /^\\/(?![\\/\\\\])/.test(rawNext)) ? rawNext : '/ui';
    const REMEMBER_KEY = 'mori_login_user';
    const userEl = document.getElementById('username');
    const pwEl = document.getElementById('password');
    const rememberEl = document.getElementById('remember_id');
    const errEl = document.getElementById('login_error');
    const errText = document.getElementById('login_error_text');
    const statusEl = document.getElementById('status');
    const btn = document.getElementById('login_btn');
    try {{ const saved = localStorage.getItem(REMEMBER_KEY); if (saved) {{ userEl.value = saved; rememberEl.checked = true; pwEl.focus(); }} else {{ userEl.focus(); }} }} catch (e) {{ userEl.focus(); }}
    function showError(msg) {{
      errText.textContent = msg; errEl.hidden = !msg;
      userEl.setAttribute('aria-invalid', msg ? 'true' : 'false'); pwEl.setAttribute('aria-invalid', msg ? 'true' : 'false');
    }}
    function caps(e) {{ if (e.getModifierState) document.getElementById('caps_hint').hidden = !e.getModifierState('CapsLock'); }}
    pwEl.addEventListener('keydown', caps); pwEl.addEventListener('keyup', caps);
    async function doLogin(ev) {{
      if (ev) ev.preventDefault();
      const username = userEl.value.trim();
      const password = pwEl.value;
      if (!username || !password) {{ showError(window.t('login.error.empty')); return; }}
      showError(''); statusEl.textContent = window.t('login.status.loading'); btn.disabled = true;
      try {{
        const res = await fetch('/auth/login', {{
          method: 'POST',
          headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{username, password}})
        }});
        if (res.ok) {{
          try {{ if (rememberEl.checked) localStorage.setItem(REMEMBER_KEY, username); else localStorage.removeItem(REMEMBER_KEY); }} catch (e) {{}}
          window.location.href = nextUrl || '/ui';
          return;
        }}
        const d = await res.json().catch(() => ({{}}));
        statusEl.textContent = '';
        if (res.status === 401) showError(window.t('login.error.invalid'));
        else if (res.status === 429) showError(window.lang === 'ko' && d.detail ? d.detail : window.t('login.error.locked'));
        else showError(d.detail || window.t('login.error.invalid'));
      }} catch (e) {{ statusEl.textContent = ''; showError(window.t('login.error.network') + e.message); }}
      finally {{ btn.disabled = false; }}
    }}
    document.getElementById('login_form').addEventListener('submit', doLogin);
  </script>
</body>
</html>"""


def render_signup_request_html(success: bool = False, theme: str = DEFAULT_THEME) -> str:
    """가입 요청 페이지 HTML 반환 (KO/EN 토글 · 색상 테마 지원)."""
    done_html = """<div class="done" role="status">
      <h2 data-i18n="signup.success.title">가입 요청 완료</h2>
      <p data-i18n-html="signup.success.body">운영자 승인 후 계정이 생성됩니다.<br>이메일로 안내드리겠습니다.</p>
      <div class="ls-alt"><a href="/login" data-i18n="signup.back">← 로그인으로 돌아가기</a></div>
    </div>"""
    req = ' <span class="req" data-i18n="signup.required">(필수)</span>'
    form_html = """<p class="sub" data-i18n="signup.intro">계정 사용을 원하시면 아래 정보를 입력하고 운영자에게 가입을 요청하세요.</p>
    """ + _error_alert("signup_error") + """
    <form id="signup_form" novalidate>
      <div class="field"><label for="req_name"><span data-i18n="signup.label.name">이름</span>""" + req + """</label><input id="req_name" autocomplete="name" required aria-required="true" placeholder="홍길동" data-i18n-placeholder="signup.placeholder.name" /></div>
      <div class="field"><label for="req_username" data-i18n="signup.label.username">로그인 아이디</label><input id="req_username" placeholder="hong" autocomplete="off" data-i18n-placeholder="signup.placeholder.username" /></div>
      <div class="field"><label for="req_email"><span data-i18n="signup.label.email">이메일</span>""" + req + """</label><input id="req_email" type="email" autocomplete="email" required aria-required="true" placeholder="hong@company.com" /></div>
      <div class="field"><label for="req_dept" data-i18n="signup.label.dept">부서</label><input id="req_dept" autocomplete="organization-title" placeholder="보안팀" data-i18n-placeholder="signup.placeholder.dept" /></div>
      <div class="field"><label for="req_reason" data-i18n="signup.label.reason">요청 사유</label><textarea id="req_reason" placeholder="업무 목적 및 필요 권한을 간략히 작성해주세요." data-i18n-placeholder="signup.placeholder.reason"></textarea></div>
      <button class="btn primary" id="submit_btn" type="submit" data-i18n="signup.button.submit">가입 요청 제출</button>
    </form>
    <div class="status-line" id="status" aria-live="polite"></div>
    <div class="ls-alt"><a href="/login" data-i18n="signup.back">← 로그인으로 돌아가기</a></div>
    <script>
      const DONE_HTML = """ + json.dumps(done_html) + """;
      const nameEl = document.getElementById('req_name');
      const emailEl = document.getElementById('req_email');
      const submitBtn = document.getElementById('submit_btn');
      // 고치기 시작하면 그 칸의 오류 표시를 지운다
      [nameEl, emailEl].forEach((el) => el.addEventListener('input', () => el.removeAttribute('aria-invalid')));
      document.getElementById('signup_form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        if (submitBtn.disabled) return;   // 제출 중 두 번 누름 방지
        const name = nameEl.value.trim();
        const username = document.getElementById('req_username').value.trim();
        const email = emailEl.value.trim();
        const department = document.getElementById('req_dept').value.trim();
        const reason = document.getElementById('req_reason').value.trim();
        const statusEl = document.getElementById('status');
        const errEl = document.getElementById('signup_error');
        const errText = document.getElementById('signup_error_text');
        const showError = (m) => { errText.textContent = m; errEl.hidden = !m; };
        // 필수 칸 검사 — 빈 칸 · 형식 오류는 aria-invalid, 첫 오류 칸에 초점
        const bad = [];
        nameEl.setAttribute('aria-invalid', name ? 'false' : 'true'); if (!name) bad.push(nameEl);
        const emailOk = !!email && emailEl.checkValidity();
        emailEl.setAttribute('aria-invalid', emailOk ? 'false' : 'true'); if (!emailOk) bad.push(emailEl);
        if (bad.length) {
          showError(window.t(!name || !email ? 'signup.error.required' : 'signup.error.email'));
          bad.forEach((el) => el.setAttribute('aria-describedby', 'signup_error'));
          bad[0].focus();
          return;
        }
        showError(''); statusEl.textContent = window.t('signup.status.submitting');
        submitBtn.disabled = true; submitBtn.setAttribute('aria-busy', 'true');
        try {
          const res = await fetch('/auth/signup-request', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({name, username, email, department, reason})
          });
          if (res.ok) {
            const box = document.getElementById('signup_body');
            box.innerHTML = DONE_HTML;
            window.applyI18n(box);
          } else {
            const d = await res.json().catch(() => ({}));
            statusEl.textContent = ''; showError(d.detail || window.t('signup.error.generic'));
          }
        } catch(e) { statusEl.textContent = ''; showError(window.t('signup.error.network') + e.message); }
        finally { submitBtn.disabled = false; submitBtn.removeAttribute('aria-busy'); }
      });
    </script>"""
    i18n_runtime = cached_i18n_script("signup")
    toggle_widget = _i18n_toggle_html()
    return page_head("signup.doctitle", "MORI SOC 가입 요청", theme, css=_AUTH_CSS) + f"""
<body>
  {toggle_widget}
  <div class="login-split">
  {_brand_panel()}
  <main class="ls-form">
    {_logo("ls-logo-m")}
    <h1 data-i18n="signup.brand_title">MORI SOC 가입 요청</h1>
    <div id="signup_body">
    {done_html if success else form_html}
    </div>
    {page_foot("ls-foot", sep=True)}
  </main>
  </div>
  {i18n_runtime}
</body>
</html>"""
