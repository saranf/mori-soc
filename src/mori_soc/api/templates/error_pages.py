"""오류 쪽 (render_error_html) — 403 · 404 · 500 과 그 밖의 4xx/5xx.

georu-design "공용 화면 › 오류 쪽 › 새 버전" 기준: 종류별 아이콘 · 코드 · 제목 · 다음에 할 일 · 버튼.
브라우저로 주소를 직접 연 요청에만 쓰인다 (fetch/XHR 은 errors.error_body 의 JSON 그대로).
스타일은 static/css/tokens.css + auth.css + error.css, 색상 테마는 쿠키 mori_theme, KO/EN 토글 지원.

보안: path · detail 은 사용자가 조작할 수 있으므로 반드시 escape 해서 넣는다.
5xx 는 예외 내용을 보이지 않는다 (일반 문구만). 요청 번호는 앱에 아직 없어 보이지 않는다.
"""
from __future__ import annotations

import html as _html
from functools import lru_cache
from http import HTTPStatus
from typing import Any
from urllib.parse import quote as _quote

from mori_soc.api._ui_kit import icon_svg
from mori_soc.api.errors import safe_next_path
from mori_soc.api.templates._common import (
    DEFAULT_THEME,
    _i18n_script,
    _i18n_toggle_html,
    page_foot,
    page_head,
)

# 문구 사전 — 이 파일 안에서만 쓴다 (i18n.py 와 분리). en 값에는 한글이 없어야 한다.
ERROR_I18N: dict[str, dict[str, str]] = {
    "ko": {
        "err.doctitle": "MORI SOC — 오류",
        "err.401.code": "로그인 필요",
        "err.401.title": "로그인이 필요합니다",
        "err.401.text": "로그인한 뒤에 볼 수 있는 화면입니다. 로그인하면 이 화면으로 돌아옵니다.",
        "err.403.code": "권한 없음",
        "err.403.title": "이 화면을 볼 권한이 없습니다",
        "err.403.text": "지금 계정으로는 열 수 없는 화면입니다. 필요하면 관리자에게 권한을 요청하세요.",
        "err.404.code": "찾을 수 없음",
        "err.404.title": "찾는 화면이 없습니다",
        "err.404.text": "주소가 바뀌었거나 지워진 화면입니다. 주소를 다시 확인하거나 대시보드에서 찾아보세요.",
        "err.500.code": "서버 오류",
        "err.500.title": "화면을 열지 못했습니다",
        "err.500.text": "일시적인 문제일 수 있습니다. 잠시 후 다시 시도하세요. 계속되면 운영팀에 알려 주세요.",
        "err.4xx.code": "요청 오류",
        "err.4xx.title": "요청을 처리하지 못했습니다",
        "err.4xx.text": "주소나 입력값을 다시 확인하세요. 계속되면 운영팀에 알려 주세요.",
        "err.5xx.code": "일시적 오류",
        "err.5xx.title": "지금은 화면을 열 수 없습니다",
        "err.5xx.text": "서버나 연결된 시스템이 잠시 응답하지 않습니다. 잠시 후 다시 시도하세요.",
        "err.act.home": "대시보드로",
        "err.act.back": "이전으로",
        "err.act.login": "로그인",
        "err.act.retry": "다시 시도",
        "err.row.path": "요청한 주소",
        "err.row.reason": "사유",
    },
    "en": {
        "err.doctitle": "MORI SOC — Error",
        "err.401.code": "Sign-in required",
        "err.401.title": "Please sign in",
        "err.401.text": "This screen is available after you sign in. You will return here once signed in.",
        "err.403.code": "Forbidden",
        "err.403.title": "You do not have permission to view this screen",
        "err.403.text": "Your account cannot open this screen. Ask an administrator for access if you need it.",
        "err.404.code": "Not found",
        "err.404.title": "This screen does not exist",
        "err.404.text": "The address has changed or the screen was removed. Check the address or find it from the dashboard.",
        "err.500.code": "Server error",
        "err.500.title": "The screen could not be opened",
        "err.500.text": "This may be temporary. Try again shortly. If it keeps happening, tell the operations team.",
        "err.4xx.code": "Request error",
        "err.4xx.title": "The request could not be processed",
        "err.4xx.text": "Check the address or the values you entered. If it keeps happening, tell the operations team.",
        "err.5xx.code": "Temporary error",
        "err.5xx.title": "The screen is unavailable right now",
        "err.5xx.text": "The server or a connected system is not responding. Try again shortly.",
        "err.act.home": "Dashboard",
        "err.act.back": "Go back",
        "err.act.login": "Sign in",
        "err.act.retry": "Try again",
        "err.row.path": "Requested address",
        "err.row.reason": "Reason",
    },
}

_PATH_MAX = 200
_DETAIL_MAX = 300


@lru_cache(maxsize=1)
def _error_i18n_script() -> str:
    return _i18n_script(ERROR_I18N)


def _kind(status: int) -> tuple[str, str, str]:
    """status → (문구 키 묶음, 카드 색 클래스, 아이콘 이름)."""
    if status == 401:
        return "401", "k-lock", "people_lock"
    if status == 403:
        return "403", "k-lock", "people_lock"
    if status == 404:
        return "404", "k-find", "action_search"
    if status == 500:
        return "500", "k-fail", "status_error"
    if 500 <= status < 600:
        return "5xx", "k-fail", "status_error"
    return "4xx", "k-warn", "status_warning"


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _reason(status: int, detail: Any) -> str:
    """화면에 보일 사유 — 4xx 에서 핸들러가 직접 적은 문장만. 5xx 는 내부 정보가 샐 수 있어 안 보인다."""
    if status >= 500:
        return ""
    if isinstance(detail, dict):
        detail = detail.get("detail")
    if not isinstance(detail, str):
        return ""
    text = detail.strip()
    try:
        if text == HTTPStatus(status).phrase:  # "Not Found" 같은 기본 문구는 정보가 없다
            return ""
    except ValueError:
        pass
    return _clip(text, _DETAIL_MAX)


def render_error_html(status: int, *, theme: str = DEFAULT_THEME, detail: Any = None, path: str | None = None) -> str:
    """오류 쪽 HTML (화면 전체: 로고 + 가운데 카드)."""
    try:
        status = int(status)
    except (TypeError, ValueError):
        status = 500
    if not 400 <= status < 600:
        status = 500
    key, cls, icon = _kind(status)
    ko = ERROR_I18N["ko"]

    def _t(k: str) -> str:
        return f'<span data-i18n="{k}">{_html.escape(ko[k])}</span>'

    def _btn(k: str, href: str, primary: bool = False) -> str:
        return (f'<a class="btn{" primary" if primary else ""}" href="{_html.escape(href, quote=True)}" '
                f'data-i18n="{k}">{_html.escape(ko[k])}</a>')

    back = f'<button class="btn" type="button" id="err_back" hidden data-i18n="err.act.back">{ko["err.act.back"]}</button>'
    if status == 401:
        # 로그인하면 원래 보려던 화면으로 (같은 사이트 경로만)
        login_href = "/login?next=" + _quote(safe_next_path(path), safe="")
        acts = _btn("err.act.login", login_href, primary=True) + back
    elif status >= 500:
        acts = (_btn("err.act.home", "/ui", primary=True)
                + f'<button class="btn" type="button" id="err_retry" data-i18n="err.act.retry">{ko["err.act.retry"]}</button>')
    else:
        acts = _btn("err.act.home", "/ui", primary=True) + back

    rows = ""
    if path and status < 500:
        rows += (f'<dt data-i18n="err.row.path">{ko["err.row.path"]}</dt>'
                 f'<dd><span class="mono">{_html.escape(_clip(str(path), _PATH_MAX))}</span></dd>')
    reason = _reason(status, detail)
    if reason:
        rows += f'<dt data-i18n="err.row.reason">{ko["err.row.reason"]}</dt><dd>{_html.escape(reason)}</dd>'
    rows_html = f'<dl class="e-rows">{rows}</dl>' if rows else ""

    head = page_head("err.doctitle", ko["err.doctitle"], theme, css=("tokens.css", "components.css", "auth.css", "error.css"),
                     extra='  <meta name="robots" content="noindex" />\n')
    return head + f"""
<body class="err-body">
  {_i18n_toggle_html()}
  <div class="err-full">
    <header class="ef-top"><a class="ef-brand" href="/ui"><span class="ui-logo-mark md" aria-hidden="true">M</span><span class="ef-name">MORI SOC</span></a></header>
    <main class="ef-main">
      <div class="err-card {cls}" role="{"alert" if status >= 500 else "status"}" data-status="{status}">
        <span class="e-ico">{icon_svg(icon)}</span>
        <div class="e-code">{status} · {_t(f"err.{key}.code")}</div>
        <h1 data-i18n="err.{key}.title">{ko[f"err.{key}.title"]}</h1>
        <p class="e-text" data-i18n="err.{key}.text">{ko[f"err.{key}.text"]}</p>
        <div class="e-acts">{acts}</div>
        {rows_html}
      </div>
    </main>
    {page_foot("ef-foot", tag="footer", api_link=False)}
  </div>
  {_error_i18n_script()}
  <script>
    (function () {{
      var back = document.getElementById('err_back');
      if (back && window.history.length > 1) {{ back.hidden = false; back.addEventListener('click', function () {{ window.history.back(); }}); }}
      var retry = document.getElementById('err_retry');
      if (retry) retry.addEventListener('click', function () {{ window.location.reload(); }});
    }})();
  </script>
</body>
</html>"""
