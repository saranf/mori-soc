"""도움말 서랍 템플릿 (사용자 대시보드 Phase B — MoriUI.help).

탭마다 <template data-help="<탭>"> 하나. 독의 [도움말] 이나 화면 안 [읽는 법] 단추(data-help-open)가 서랍을 연다.
카드 위에 늘 펼쳐져 있던 '읽는 법' 안내 띠(알림 분류 · 증적 점검 · 개인정보 흐름)를 여기로 모았다 — 본문은 짧게, 설명은 서랍에.
글자는 기존 사전 키를 그대로 쓴다(data-i18n-html, 언어 전환 때 서랍을 다시 열면 그 언어). 한국어 기본값은 사전에서 읽어 넣는다.
"""
from html import escape

from mori_soc.api.i18n import _DASHBOARD_I18N

_KO = _DASHBOARD_I18N["ko"]


def _sec(head_key: str, body_key: str, sec: str = "") -> str:
    """제목(h3) + 설명 한 절. 설명은 사전 값에 <b> 같은 표시가 있어 data-i18n-html 로 넣는다(사전은 서버 소유 — 사용자 글자 아님)."""
    attr = f' data-help-sec="{sec}"' if sec else ""
    return (f'<section class="help-sec"{attr}><h3 data-i18n="{head_key}">{escape(_KO.get(head_key, ""))}</h3>'
            f'<p data-i18n-html="{body_key}">{_KO.get(body_key, "")}</p></section>')


_NAV = _sec("dash.help.panel_nav_t", "dash.help.panel_nav")


def _tpl(tab: str, *secs: str) -> str:
    return f'  <template data-help="{tab}">\n    ' + "\n    ".join(secs) + "\n  </template>\n"


def help_templates_html() -> str:
    return (
        _tpl("dashboard", _sec("dash.help.this_screen", "dash.help.dashboard"), _sec("dash.gap.title", "dash.gap.sub"),
             _sec("dash.card.source_coverage", "dash.card.source_coverage.sub"))
        + _tpl("triage", _sec("dash.help.this_screen", "dash.card.triage.help"), _NAV)
        + _tpl("incidents", _sec("dash.help.this_screen", "dash.card.incidents.sub"), _NAV)
        + _tpl("assets", _sec("dash.help.this_screen", "dash.assets.row_hint"), _NAV,
               _sec("dash.host.status_help_t", "dash.host.status_help"),
               _sec("dash.help.risk_basis_t", "dash.risk.basis_note"), _sec("dash.host.remed_help_t", "dash.host.remed_help"))
        + _tpl("compliance", _sec("dash.pdca.criteria", "dash.compliance.sub", "criteria"),
               _sec("dash.fresh.btn", "dash.fresh.help", "fresh"), _sec("dash.sample.btn", "dash.sample.help", "sample"),
               _sec("dash.gapdl.btn", "dash.gapdl.help", "gapdl"), _sec("dash.chg.btn", "dash.chg.help", "chg"),
               _sec("dash.pf.tasks", "dash.pf.tasks_help", "tasks"), _sec("dash.pf.ext", "dash.pf.ext_help", "ext"),
               _sec("dash.help.sec.policy", "dash.pf.policy_help", "policy"), _sec("dash.help.sec.pkg", "dash.pf.pkg_help", "pkg"))
        + _tpl("accounts", _sec("dash.help.this_screen", "dash.acc.sub"))
    )
