"""공용 UI 부품 미리보기 쪽 — /design/components (데모 모드 전용).

상태색 통일표 · 칩 · KPI · 알림 띠 · 툴바 + 데이터 표 · 빈/불러오는 중/실패 · 모달 · 버튼 · 단계 표시 · 매트릭스 칸 · 도넛 ·
공용 부품 2차(슬라이드 패널 · 독 · 도움말 · 접이 · 빈 상태 4종 · 날짜 범위 · 표 카드 · 로고 마크)를 테마 4개 · 한영으로 한 화면에서 확인한다.

R10 — 미리보기가 '무균실'이 되지 않게: ``?ctx=ui`` · ``?ctx=admin`` 이면 실제 쪽 CSS(dashboard.css · console.css)를 함께 읽어
legacy 전역 규칙이 부품에 새어 드는지 그대로 보인다(헤드리스 비교는 scripts/ui_scenarios_check.py 의 미리보기 맥락 시나리오).
글자는 모두 i18n 키(design.* — 이 파일의 DESIGN_TEXT) · 인라인 style 없음(쪽 전용 클래스 dp-*).
"""
import functools

from mori_soc.api._ui_kit import STATUS, TONES
from mori_soc.api.templates._common import *  # noqa: F401,F403

# 맥락 — 값 → (실제 쪽 CSS, body 클래스). 허용 목록 밖 값은 무균실('')
CONTEXTS = {"": ((), ""), "ui": (("dashboard.css",), "app-ui"), "admin": (("console.css",), "app-admin")}

_TONE_TEXT = {
    "success": ("완료", "Done"), "warning": ("주의 — 사람이 봐야 함", "Warning — needs a person"), "danger": ("위험", "Danger"),
    "critical": ("매우 위험", "Critical"), "info": ("진행 중 · 안내", "In progress · info"),
    "neutral": ("해당 없음 · 종결 · 판단 전", "N/A · closed · not judged yet"),
}
_KIND_TEXT = {
    "triage": ("알림 분류", "Alert triage"), "incident": ("인시던트", "Incident"), "risk": ("위험도", "Risk level"),
    "control": ("통제 이행", "Control status"), "freshness": ("증적 신선도", "Evidence freshness"), "check": ("점검 결과", "Check result"),
    "host": ("호스트", "Host"), "account": ("계정 검토", "Account review"), "severity": ("취약점 심각도", "Vulnerability severity"),
    "signup": ("가입 요청", "Access request"), "collector": ("수집기 (소스 동기화)", "Collector (source sync)"),
    "risk_assess": ("위험 평가 상태", "Risk assessment"), "catalog": ("카탈로그 검토", "Catalog review"),
    "flowreview": ("개인정보 담당자 확인", "Privacy owner check"), "scan": ("코드 리뷰 스캔", "Code review scan"), "apikey": ("Claude 키", "Claude key"),
}
# 지금 화면마다 다른 색 → 새 통일 색 (컨펌 포인트)
_CHANGES = [
    (("알림 분류 · 미확인", "Triage · unreviewed"), ("요약 띠 파랑 / 상태 버튼 빨강", "Blue strip / red status button"), ("주의(노랑) + ⚠", "Warning (yellow) + ⚠")),
    (("알림 분류 · 검토 중", "Triage · reviewing"), ("노랑", "Yellow"), ("진행 중(안내색) + 시계", "In progress (info) + clock")),
    (("인시던트 · 열림", "Incident · open"), ("목록 빨강 / 안 쓰는 표 노랑", "Red list / yellow unused table"), ("주의(노랑) + ⚠", "Warning (yellow) + ⚠")),
    (("인시던트 · 조사 중", "Incident · investigating"), ("노랑 / 파랑", "Yellow / blue"), ("진행 중(안내색) + 시계", "In progress (info) + clock")),
    (("인시던트 · 종결", "Incident · closed"), ("검정 글자", "Black text"), ("해당 없음(회색)", "N/A (gray)")),
    (("위험도 · 높음 / 중간", "Risk · high / medium"), ("둘 다 같은 노랑", "Both the same yellow"), ("높음 = 위험(빨강) · 중간 = 주의(노랑)", "High = danger (red) · medium = warning (yellow)")),
    (("위험도 · 매우 높음", "Risk · very high"), ("빨강 테두리", "Red border"), ("매우 위험(빨강 바탕 · 흰 글자)", "Critical (red fill · white text)")),
    (("소스 (zabbix · loki · fleet …)", "Source (zabbix · loki · fleet …)"), ("상태색 재사용 (loki 빨강, fleet 초록)", "Status colors reused (loki red, fleet green)"), ("색 없는 칩", "Plain chip")),
    (("중요도 (상 · 중 · 하)", "Importance (high · mid · low)"), ("빨강 · 노랑 · 초록", "Red · yellow · green"), ("색 없는 칩", "Plain chip")),
]

# 쪽 글자 (key → (한국어, English)). 정적 HTML 은 data-i18n, JS 견본은 U.t('design.…')
DESIGN_TEXT: dict[str, tuple[str, str]] = {
    "design.doctitle": ("MORI 공용 부품 미리보기", "MORI component preview"),
    "design.title": ("공용 부품 미리보기", "Component preview"),
    "design.lead": ("테마 · 언어 · 맥락을 바꿔 가며 확인하세요. 맥락을 고르면 실제 쪽 CSS 를 함께 읽어 옛 규칙이 부품에 새어 드는지 보입니다.",
                    "Switch theme, language and context. A context also loads that page's real CSS, so leaks from old page rules show up here."),
    "design.ctx.label": ("맥락", "Context"),
    "design.ctx.none": ("부품만", "Components only"),
    "design.ctx.ui": ("/ui 맥락", "/ui context"),
    "design.ctx.admin": ("/admin 맥락", "/admin context"),
    "design.ctx.note": ("지금 맥락: 실제 쪽 CSS 포함 — 부품 모양이 '부품만'과 다르면 그 차이가 실제 화면의 어긋남입니다.",
                        "Context on: the page's real CSS is loaded — any difference from 'Components only' is a real-screen mismatch."),
    "design.sec.status": ("1. 상태색 통일표", "1. Unified status colors"),
    "design.sec.status.tag": ("컨펌 포인트", "Sign-off point"),
    "design.sec.status.desc": ("모든 화면의 상태 배지는 이 표 하나에서 나옵니다 (api/_ui_kit.py). 색 + 아이콘 + 글자를 함께 써서 색만으로 상태를 전하지 않습니다. 상태색은 테마와 무관하게 고정입니다.",
                               "Every status badge comes from this one table (api/_ui_kit.py). Color, icon and text always go together, never color alone. Status colors do not change with the theme."),
    "design.tones": ("톤 6가지", "Six tones"),
    "design.changes": ("지금 → 바뀌는 것", "Now → new rule"),
    "design.col.target": ("대상", "Target"),
    "design.col.now": ("지금", "Now"),
    "design.col.rule": ("새 규칙", "New rule"),
    "design.sec.chips": ("2. 칩 — 상태가 아닌 분류", "2. Chips — categories, not status"),
    "design.sec.chips.desc": ("소스 · 중요도 · 태그는 상태가 아니므로 색을 쓰지 않습니다.", "Sources, importance and tags are not status, so they have no color."),
    "design.sec.kpi": ("3. KPI 타일", "3. KPI tiles"),
    "design.sec.kpi.desc": ("요약 숫자는 MoriUI.kpi 하나로. 누르면 이동하는 타일은 테두리가 포인트 색으로 바뀝니다. progress 를 주면 아래에 진행 막대가 붙습니다.",
                            "Summary numbers use MoriUI.kpi. Clickable tiles get an accent border on hover. Pass progress to add a bar."),
    "design.sec.feedback": ("4. 알림 띠 · 실패 · 빈 상태 · 불러오는 중", "4. Alerts · error · empty · loading"),
    "design.box.error": ("실패 + 다시 시도", "Error + retry"),
    "design.box.empty": ("빈 상태 — 아이콘 4종 (MoriUI.empty(text, {icon}))", "Empty state — 4 icons (MoriUI.empty(text, {icon}))"),
    "design.box.loading": ("불러오는 중", "Loading"),
    "design.sec.table": ("5. 툴바 + 데이터 표 (+ 600px 이하 카드)", "5. Toolbar + data table (+ cards at 600px or less)"),
    "design.sec.table.desc": ("머리글을 누르면 정렬 · 10행이 넘으면 쪽 넘김 · 행을 누르면 상세 패널. {mobile:'cards'} 면 폭이 600px 이하일 때 카드 목록(주 열 · 둘째 줄 · 행 동작은 늘 보임)이 됩니다. 기간은 .ui-range 한 패턴.",
                              "Click a header to sort; more than 10 rows adds paging; click a row for the detail panel. With {mobile:'cards'} the table becomes a card list at 600px or less (primary, secondary line and the row action stay visible). Dates use the one .ui-range pattern."),
    "design.search": ("호스트 · 제목 검색", "Search host or title"),
    "design.status_all": ("상태 전체", "All statuses"),
    "design.status": ("상태", "Status"),
    "design.detected": ("탐지일", "Detected"),
    "design.sec.modal": ("6. 모달 (네이티브 <dialog> 하나)", "6. Modal (one native <dialog>)"),
    "design.sec.modal.desc": ("Esc · ✕ · 바깥 클릭으로 닫히고, 위험 확인은 기본 초점이 [취소]입니다. 좁은 화면에서는 아래에서 올라옵니다.",
                              "Closes with Esc, ✕ or a click outside; for dangerous actions the default focus is Cancel. On narrow screens it slides up from the bottom."),
    "design.m.info": ("알림", "Notice"),
    "design.m.confirm": ("확인", "Confirm"),
    "design.m.danger": ("위험 확인", "Danger confirm"),
    "design.m.form": ("폼", "Form"),
    "design.sec.buttons": ("7. 버튼 · 로고 마크", "7. Buttons · logo mark"),
    "design.btn.primary": ("주 버튼", "Primary"),
    "design.btn.secondary": ("보조", "Secondary"),
    "design.btn.ghost": ("고스트", "Ghost"),
    "design.btn.subtle": ("옅은 링크", "Subtle"),
    "design.btn.delete": ("삭제", "Delete"),
    "design.btn.small": ("작게", "Small"),
    "design.btn.disabled": ("사용 불가", "Disabled"),
    "design.btn.icon": ("아이콘 단추 (이름은 aria-label)", "Icon button (name in aria-label)"),
    "design.logo": ("로고 마크 .ui-logo-mark — sm 28 (셸) · md 32 (오류 쪽) · lg 44 (로그인)", "Logo mark .ui-logo-mark — sm 28 (shell) · md 32 (error page) · lg 44 (sign-in)"),
    "design.dims": ("컨트롤 높이 --ctl-h 40 · sm 32 (터치 44 · 36) · 반경 카드 8 · 버튼 6 · 입력 7 · 배지 4", "Control height --ctl-h 40 · sm 32 (touch 44 · 36) · radius card 8 · button 6 · field 7 · badge 4"),
    "design.sec.step6": ("8. 단계 표시 · 진행 막대 · 세그먼트 · 체크 묶음 · 작은 KPI", "8. Stepper · progress · segmented · checks · small KPI"),
    "design.sec.step6.desc": ("단계 표시는 상태 배지가 아닙니다 — 지금 = 포인트 색, 완료 = 체크 아이콘 + 글자. 진행 막대는 포인트 색 고정. 세그먼트는 aria-pressed.",
                              "A stepper is not a status badge — now = accent, done = check icon + text. Progress bars stay accent-colored. Segmented buttons use aria-pressed."),
    "design.box.stepper": ("단계 표시 MoriUI.stepper — 눌러지는 단계는 <button>", "Stepper MoriUI.stepper — clickable steps are <button>"),
    "design.box.progress": ("진행 막대 MoriUI.progress — 기본 · 작게 · 톤", "Progress MoriUI.progress — default · small · tones"),
    "design.box.seg": ("세그먼트 .ui-seg · 체크 묶음 .ui-checks", "Segmented .ui-seg · checks .ui-checks"),
    "design.box.kpism": ("작은 KPI .ui-kpis.sm — 카드 안에 넣는 타일 (0건은 톤 없음)", "Small KPI .ui-kpis.sm — tiles inside a card (zero has no tone)"),
    "design.seg.aria": ("기간", "Period"),
    "design.checks.aria": ("표시할 패널", "Panels to show"),
    "design.check.security": ("보안 현황", "Security"),
    "design.check.infra": ("인프라 현황", "Infrastructure"),
    "design.check.sources": ("수집 소스 현황", "Sources"),
    "design.sec.risk": ("9. 위험성 매트릭스 칸 · 위험 평가 상태", "9. Risk matrix cells · risk assessment"),
    "design.sec.risk.desc": ("칸 톤은 위험도(risk) 톤 그대로. DoA 이하 칸은 점선 테두리 + '기본 수용' 글자를 더합니다(색만으로 전달하지 않음). 0건 칸은 바탕 없음 · 눌러지지 않음.",
                             "Cell tone = risk tone. Cells at or below DoA get a dashed border plus an 'auto-accepted' label (never color alone). Empty cells have no fill and are not clickable."),
    "design.box.cells": ("매트릭스 칸 .risk-cell.t-* — 윗줄 보통 · 아랫줄 DoA 이하 · 끝은 0건", "Matrix cells .risk-cell.t-* — top normal · bottom at/below DoA · last empty"),
    "design.box.assess": ("위험 평가 상태 risk_assess", "Risk assessment risk_assess"),
    "design.risk.accept": ("기본 수용", "Auto-accepted"),
    "design.risk.vh": ("매우 높음", "Very high"), "design.risk.h": ("높음", "High"), "design.risk.m": ("중간", "Medium"), "design.risk.l": ("낮음", "Low"),
    "design.sec.step9": ("10. 도넛 · 코드 블록 · 결과 글자 · 링크 단추", "10. Ring · code block · result text · link button"),
    "design.sec.step9.desc": ("도넛 MoriUI.ring 은 SVG 원 2개 — 진행 표시라 포인트 색 하나, 값이 없으면 – · 호 없음. 코드 블록 복사는 클립보드가 막히면 글자를 골라 줍니다.",
                              "MoriUI.ring is two SVG circles — one accent color; with no value it shows – and no arc. Copy selects the text when the clipboard is blocked."),
    "design.box.rings": ("도넛 MoriUI.ring — 0% · 46% · 100% · 값 없음 · 크게(lg)", "Ring MoriUI.ring — 0% · 46% · 100% · no value · large (lg)"),
    "design.box.msgs": ("결과 글자 .ui-msg.t-* · 링크 단추 .ui-link", "Result text .ui-msg.t-* · link button .ui-link"),
    "design.box.code": ("코드 블록 + 복사 MoriUI.code", "Code block + copy MoriUI.code"),
    "design.sec.fold": ("11. 접이 .ui-fold — 한 벌 (셰브런 16px)", "11. Fold .ui-fold — one style (16px chevron)"),
    "design.sec.fold.desc": ("링크 모양(기본)과 카드 안 구획 줄(.block, 구분선 목록 .ui-folds) 두 가지. 콘솔 진단 · 온보딩 접이 · '읽는 법' 을 이것으로 바꿉니다.",
                             "Two looks: link style (default) and section rows inside a card (.block, stacked in .ui-folds). Replaces the console diagnostics, onboarding folds and 'how to read' boxes."),
    "design.fold.basis": ("집계 기준 자세히", "How it is counted"),
    "design.fold.basis.body": ("준비율은 점검 26건 중 통과 12건 — 미점검을 분모에서 빼지 않습니다.", "Readiness = 12 of 26 checks passed — unchecked items stay in the denominator."),
    "design.fold.prev": ("이전 3회 · findings 변동: 3 → 5", "Last 3 runs · findings: 3 → 5"),
    "design.fold.open": ("펼친 상태", "Expanded"),
    "design.fold.diag": ("수집기 진단", "Collector diagnostics"),
    "design.fold.diag.meta": ("정상 3 · 지연 1", "3 healthy · 1 delayed"),
    "design.fold.diag.body": ("마지막 동기화와 오류를 수집기마다 봅니다.", "Last sync and errors for each collector."),
    "design.fold.howto": ("배지 읽는 법", "How to read the badges"),
    "design.fold.howto.body": ("색 + 아이콘 + 글자가 늘 함께 나옵니다.", "Color, icon and text always appear together."),
    "design.sec.panel": ("12. 슬라이드 패널 · 독 · 도움말", "12. Slide panel · dock · help"),
    "design.sec.panel.desc": ("행 상세 · 읽기 전용 원문 · 내보내기 같은 보조 기능은 오른쪽 패널(MoriUI.panel). 딤은 LNB 오른쪽부터, 폭 손잡이는 쪽 · 패널마다 기억, ↑/↓ 는 머리에 초점이 있을 때 이전/다음, 고친 것이 있으면 닫기 전에 확인. 오른쪽 가운데 독은 이 탭의 패널 · 질의 · 도움말을 엽니다.",
                             "Row details, read-only sources and side tasks like export open in the right panel (MoriUI.panel). The dim starts right of the menu, the width grip is remembered per page and panel, ↑/↓ on the header move to the previous/next item, and unsaved edits ask before closing. The dock on the right opens this tab's panels, query and help."),
    "design.panel.open_detail": ("상세 패널 열기 (↑↓)", "Open detail panel (↑↓)"),
    "design.panel.open_edit": ("편집 패널 열기 (고친 것 확인)", "Open edit panel (unsaved check)"),
    "design.panel.open_help": ("도움말 서랍", "Help drawer"),
    "design.panel.detail": ("알림 상세", "Alert detail"),
    "design.panel.edit": ("담당자 편집", "Edit owner"),
    "design.panel.owner": ("담당자", "Owner"),
    "design.panel.note": ("메모", "Note"),
    "design.panel.edit.hint": ("칸을 고친 뒤 Esc · ✕ · 바깥을 누르면 확인창이 먼저 뜹니다.", "Change a field, then press Esc, ✕ or the dim — a confirm appears first."),
    "design.panel.save": ("저장", "Save"),
    "design.panel.dock_detail": ("상세", "Detail"),
    "design.panel.dock_edit": ("편집", "Edit"),
    "design.help.body": ("이 쪽은 공용 부품 견본입니다. 실제 화면에서는 탭마다 <template data-help=\"탭\"> 을 두면 독에 [도움말]이 생깁니다.",
                         "This page shows shared component samples. On real screens, add <template data-help=\"tab\"> per tab and the dock gets a Help button."),
    "design.help.points": ("Esc 로 닫기 · Tab 은 패널 안에서 돎 · 닫으면 연 단추로 초점이 돌아감", "Esc closes · Tab stays inside the panel · focus returns to the opener on close"),
    "design.result": ("결과", "Result"),
}


def _design_i18n() -> dict[str, dict[str, str]]:
    """대시보드 사전(부품 ui.* · 상태 · 테마 · 셸) + 이 쪽 글자. 새 사전을 만들어 원본은 건드리지 않는다."""
    out = {lang: dict(_DASHBOARD_I18N.get(lang, {})) for lang in ("ko", "en")}
    for key, (ko, en) in DESIGN_TEXT.items():
        out["ko"][key] = ko
        out["en"][key] = en
    for kind, (ko, en) in _KIND_TEXT.items():
        out["ko"][f"design.kind.{kind}"] = ko
        out["en"][f"design.kind.{kind}"] = en
    for tone, (ko, en) in _TONE_TEXT.items():
        out["ko"][f"design.tone.{tone}"] = ko
        out["en"][f"design.tone.{tone}"] = en
    for i, row in enumerate(_CHANGES):
        for j, (ko, en) in enumerate(row):
            out["ko"][f"design.change.{i}.{j}"] = ko
            out["en"][f"design.change.{i}.{j}"] = en
    return out


DESIGN_I18N = _design_i18n()


@functools.lru_cache(maxsize=1)
def _design_i18n_script() -> str:
    return _i18n_script(DESIGN_I18N)


def _x(key: str, tag: str = "span", attrs: str = "") -> str:
    """data-i18n 요소 하나 (한국어 기본 글자)."""
    return f'<{tag}{(" " + attrs) if attrs else ""} data-i18n="{key}">{DESIGN_I18N["ko"][key]}</{tag}>'


# 8단계 — 위험성 매트릭스 칸 견본: 위험도 4톤 × (보통 · DoA 이하 기본 수용). 칸 톤은 상태표 kind risk 의 톤.
_RISK_CELL_SAMPLES = [("critical", "9", "vh"), ("danger", "6", "h"), ("warning", "3", "m"), ("success", "2", "l")]


def _risk_cell_samples_html() -> str:
    cells = []
    for accepted in (False, True):
        for tone, pt, lv in _RISK_CELL_SAMPLES:
            acc = " accepted" if accepted else ""
            note = _x("design.risk.accept", attrs='class="acc"') if accepted else ""
            level = _x("design.risk." + lv, attrs='class="lv"')
            cells.append(f'<button type="button" class="risk-cell t-{tone}{acc}"><span class="pt">{pt}</span><b class="n">3</b>{level}{note}</button>')
    empty_level = _x("design.risk.m", attrs='class="lv"')
    cells.append(f'<button type="button" class="risk-cell t-warning" disabled><span class="pt">3</span><b class="n">0</b>{empty_level}</button>')
    return "".join(cells)


_PREVIEW_STYLE = """  <style>
    /* 미리보기 쪽 전용 (dp-*) — 실제 쪽 CSS(?ctx=ui|admin)의 .wrap · header · section 규칙과 부딪히지 않게 이름을 따로 둔다 */
    body.dp-body { margin: 0; font-family: var(--gr-font); background: var(--gr-bg); color: var(--gr-heading); -webkit-font-smoothing: antialiased; }
    .dp-wrap { box-sizing: border-box; max-width: 1200px; margin: 0 auto; padding: var(--sp-6) var(--sp-5) 64px; }
    .dp-head { display: flex; align-items: center; gap: var(--sp-3); flex-wrap: wrap; margin-bottom: var(--sp-5); }
    .dp-head h1 { margin: 0; font-size: var(--fs-xl); line-height: 28px; letter-spacing: -.02em; }
    .dp-head p { margin: 4px 0 0; max-width: 720px; color: var(--gr-body); font-size: var(--fs-sm); line-height: 1.55; }
    .dp-head .dp-right { margin-left: auto; display: flex; gap: var(--sp-2); align-items: center; flex-wrap: wrap; }
    .dp-ctx { display: flex; align-items: center; gap: var(--sp-2); flex-wrap: wrap; margin: 0 0 var(--stack-gap); font-size: var(--fs-sm); color: var(--gr-body); }
    .dp-ctx .ui-seg a { box-sizing: border-box; display: inline-flex; align-items: center; padding: 0 12px; border-radius: var(--gr-r-badge); color: var(--gr-body);
      font-size: var(--fs-sm); font-weight: 600; text-decoration: none; }
    .dp-ctx .ui-seg a[aria-current="page"] { background: var(--gr-card); color: var(--gr-primary-dark); box-shadow: var(--gr-shadow); }
    .dp-ctx .ui-alert { flex-basis: 100%; }
    /* 견본 칸 = 실제 화면 카드(.ui-card)와 같은 모양 · 제목 크기 */
    .dp-sec { box-sizing: border-box; background: var(--gr-card); border-radius: var(--gr-r-card); padding: var(--sp-6); box-shadow: var(--gr-shadow); margin-bottom: var(--stack-gap); }
    .dp-sec > h2 { margin: 0 0 4px; font-size: var(--fs-lg); font-weight: var(--fw-strong); line-height: 1.35; }
    .dp-sec > h2 .dp-tag { margin-left: 6px; font-size: var(--fs-sm); font-weight: 400; color: var(--gr-muted); }
    .dp-sec > .dp-desc { margin: 0 0 14px; color: var(--gr-body); font-size: var(--fs-sm); line-height: 1.55; }
    .dp-row { display: flex; flex-wrap: wrap; gap: var(--sp-2); align-items: center; }
    .dp-row + .dp-row { margin-top: var(--sp-3); }
    .dp-grid2 { display: grid; gap: var(--sp-3); grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); align-items: start; }
    .dp-grid2.dp-mb { margin-bottom: 14px; }
    .dp-stack { display: grid; gap: var(--sp-2); }
    .dp-full { grid-column: 1 / -1; }
    table.dp-plain { width: 100%; border-collapse: collapse; font-size: 13.5px; }
    table.dp-plain th, table.dp-plain td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--gr-line); vertical-align: middle;
      text-transform: none; letter-spacing: normal; font-size: 13.5px; color: var(--gr-heading); background: none; }
    table.dp-plain th[scope=row] { width: 160px; font-weight: 600; color: var(--gr-th); }
    table.dp-plain thead th { font-weight: 600; color: var(--gr-th); }
    table.dp-plain td .ui-badge { margin: 2px 4px 2px 0; }
    table.dp-plain code { font-size: 11.5px; color: var(--gr-muted); font-weight: 400; }
    .dp-muted { color: var(--gr-muted); }
    .dp-sep { margin: 0 8px; color: var(--gr-muted); }
    ul.dp-tones { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; font-size: 13.5px; }
    ul.dp-tones li { display: flex; gap: 10px; align-items: center; }
    .dp-box { border: 1px dashed var(--gr-line); border-radius: var(--gr-r-card); padding: var(--sp-3); }
    .dp-box h3 { margin: 0 0 6px; font-size: var(--fs-sm); color: var(--gr-muted); font-weight: 600; }
    .dp-box p { margin: 0; font-size: var(--fs-sm); color: var(--gr-muted); }
    .dp-empty4 { display: grid; gap: var(--sp-2); grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); }
    .dp-empty4 .ui-empty { padding: var(--sp-4) var(--sp-2); }
    .dp-result { font-size: var(--fs-sm); color: var(--gr-muted); }
    .dp-dims { margin: var(--sp-3) 0 0; font-size: var(--fs-sm); color: var(--gr-muted); }
    .dp-logos { display: flex; align-items: center; gap: var(--sp-4); }
    .dp-panel-list { margin: 0; padding-left: 18px; }
  </style>
"""


def _ctx_switch(ctx: str) -> str:
    def a(value: str, key: str) -> str:
        href = "/design/components" + (f"?ctx={value}" if value else "")
        cur = ' aria-current="page"' if value == ctx else ""
        return f'<a href="{href}"{cur} data-i18n="{key}">{DESIGN_I18N["ko"][key]}</a>'
    note = (f'<div class="ui-alert t-info" role="status"><div class="body">{_x("design.ctx.note")}</div></div>' if ctx else "")
    return (f'<nav class="dp-ctx" aria-labelledby="dp_ctx_lbl"><span id="dp_ctx_lbl">{_x("design.ctx.label")}</span>'
            f'<span class="ui-seg">{a("", "design.ctx.none")}{a("ui", "design.ctx.ui")}{a("admin", "design.ctx.admin")}</span>{note}</nav>')


def render_design_preview_html(theme: str = DEFAULT_THEME, ctx: str = "") -> str:
    ctx = ctx if ctx in CONTEXTS else ""
    page_css, body_cls = CONTEXTS[ctx]
    status_rows = "".join(
        f'<tr><th scope="row">{_x("design.kind." + kind) if kind in _KIND_TEXT else kind}<br><code>{kind}</code></th>'
        f'<td data-kind="{kind}" data-values="{",".join(values)}"></td></tr>'
        for kind, values in STATUS.items()
    )
    tone_rows = "".join(
        f'<li><span class="tone-sample" data-tone="{tone}"></span><b>{tone}</b> — {_x("design.tone." + tone)}</li>' for tone in TONES
    )
    change_rows = "".join(
        f'<tr><td>{_x(f"design.change.{i}.0")}</td><td class="dp-muted">{_x(f"design.change.{i}.1")}</td><td>{_x(f"design.change.{i}.2")}</td></tr>'
        for i in range(len(_CHANGES))
    )
    head = page_head("design.doctitle", DESIGN_I18N["ko"]["design.doctitle"], theme,
                     css=("tokens.css", "components.css") + page_css, extra=_PREVIEW_STYLE)
    body = f"""
<body class="dp-body{(' ' + body_cls) if body_cls else ''}">
<a class="ui-skip" href="#main_content" data-i18n="shell.skip">본문으로 건너뛰기</a>
<div class="dp-wrap">
  <header class="dp-head">
    <div><h1 data-i18n="design.title">공용 부품 미리보기</h1>
      <p data-i18n="design.lead">{DESIGN_I18N["ko"]["design.lead"]}</p></div>
    <div class="dp-right">{theme_picker_html(theme)}{_i18n_toggle_html(fixed=False)}</div>
  </header>
  {_ctx_switch(ctx)}
  <main id="main_content" tabindex="-1">

  <section class="dp-sec" aria-labelledby="dp_s1">
    <h2 id="dp_s1">{_x("design.sec.status")}<span class="dp-tag">— {_x("design.sec.status.tag")}</span></h2>
    <p class="dp-desc" data-i18n="design.sec.status.desc">{DESIGN_I18N["ko"]["design.sec.status.desc"]}</p>
    <div class="dp-grid2 dp-mb">
      <div class="dp-box"><h3 data-i18n="design.tones">톤 6가지</h3><ul class="dp-tones">{tone_rows}</ul></div>
      <div class="dp-box"><h3 data-i18n="design.changes">지금 → 바뀌는 것</h3>
        <table class="dp-plain"><thead><tr><th>{_x("design.col.target")}</th><th>{_x("design.col.now")}</th><th>{_x("design.col.rule")}</th></tr></thead><tbody>{change_rows}</tbody></table></div>
    </div>
    <table class="dp-plain"><tbody>{status_rows}</tbody></table>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s2">
    <h2 id="dp_s2" data-i18n="design.sec.chips">{DESIGN_I18N["ko"]["design.sec.chips"]}</h2>
    <p class="dp-desc" data-i18n="design.sec.chips.desc">{DESIGN_I18N["ko"]["design.sec.chips.desc"]}</p>
    <div class="dp-row" id="chips"></div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s3">
    <h2 id="dp_s3" data-i18n="design.sec.kpi">3. KPI 타일</h2>
    <p class="dp-desc" data-i18n="design.sec.kpi.desc">{DESIGN_I18N["ko"]["design.sec.kpi.desc"]}</p>
    <div id="kpis"></div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s4">
    <h2 id="dp_s4" data-i18n="design.sec.feedback">{DESIGN_I18N["ko"]["design.sec.feedback"]}</h2>
    <div class="dp-grid2">
      <div class="dp-stack" id="alerts"></div>
      <div class="dp-stack">
        <div class="dp-box"><h3 data-i18n="design.box.error">실패 + 다시 시도</h3><div id="err"></div></div>
        <div class="dp-box"><h3 data-i18n="design.box.loading">불러오는 중</h3><div id="loading"></div></div>
      </div>
      <div class="dp-box dp-full"><h3 data-i18n="design.box.empty">{DESIGN_I18N["ko"]["design.box.empty"]}</h3><div class="dp-empty4" id="empty"></div></div>
    </div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s5">
    <h2 id="dp_s5" data-i18n="design.sec.table">{DESIGN_I18N["ko"]["design.sec.table"]}</h2>
    <p class="dp-desc" data-i18n="design.sec.table.desc">{DESIGN_I18N["ko"]["design.sec.table.desc"]}</p>
    <div class="ui-toolbar">
      <label class="search grow"><span class="ui-sr-only" data-i18n="ui.search">검색</span><span id="search_icon"></span>
        <input id="q" type="search" placeholder="호스트 · 제목 검색" data-i18n-placeholder="design.search" /></label>
      <select id="f_status" aria-label="상태" data-i18n-aria="design.status"><option value="" data-i18n="design.status_all">상태 전체</option></select>
      <span id="range_slot"></span>
      <button type="button" class="ui-btn" id="reset" data-i18n="ui.reset">초기화</button>
      <span class="count" id="count"></span>
    </div>
    <div id="tbl"></div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s6">
    <h2 id="dp_s6" data-i18n="design.sec.modal">{_esc_html(DESIGN_I18N["ko"]["design.sec.modal"])}</h2>
    <p class="dp-desc" data-i18n="design.sec.modal.desc">{DESIGN_I18N["ko"]["design.sec.modal.desc"]}</p>
    <div class="dp-row">
      <button type="button" class="ui-btn" id="m_info" data-i18n="design.m.info">알림</button>
      <button type="button" class="ui-btn" id="m_confirm" data-i18n="design.m.confirm">확인</button>
      <button type="button" class="ui-btn" id="m_danger" data-i18n="design.m.danger">위험 확인</button>
      <button type="button" class="ui-btn" id="m_form" data-i18n="design.m.form">폼</button>
      <span class="dp-result" id="m_result"></span>
    </div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s7">
    <h2 id="dp_s7" data-i18n="design.sec.buttons">7. 버튼 · 로고 마크</h2>
    <div class="dp-row">
      <button type="button" class="ui-btn primary" data-i18n="design.btn.primary">주 버튼</button>
      <button type="button" class="ui-btn" data-i18n="design.btn.secondary">보조</button>
      <button type="button" class="ui-btn ghost" data-i18n="design.btn.ghost">고스트</button>
      <button type="button" class="ui-btn subtle" data-i18n="design.btn.subtle">옅은 링크</button>
      <button type="button" class="ui-btn danger" data-i18n="design.btn.delete">삭제</button>
      <button type="button" class="ui-btn sm" data-i18n="design.btn.small">작게</button>
      <button type="button" class="ui-btn" disabled data-i18n="design.btn.disabled">사용 불가</button>
      <button type="button" class="ui-btn icon ghost" id="icon_btn_sample" aria-label="새로고침" data-i18n-aria="dash.actions.refresh"></button>
      <span class="dp-muted" data-i18n="design.btn.icon">아이콘 단추 (이름은 aria-label)</span>
    </div>
    <div class="dp-row">
      <span class="dp-logos"><span class="ui-logo-mark sm" aria-hidden="true">M</span><span class="ui-logo-mark md" aria-hidden="true">M</span><span class="ui-logo-mark lg" aria-hidden="true">M</span></span>
      <span class="dp-muted" data-i18n="design.logo">{DESIGN_I18N["ko"]["design.logo"]}</span>
    </div>
    <p class="dp-dims" data-i18n="design.dims">{DESIGN_I18N["ko"]["design.dims"]}</p>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s8">
    <h2 id="dp_s8" data-i18n="design.sec.step6">{DESIGN_I18N["ko"]["design.sec.step6"]}</h2>
    <p class="dp-desc" data-i18n="design.sec.step6.desc">{DESIGN_I18N["ko"]["design.sec.step6.desc"]}</p>
    <div class="dp-grid2">
      <div class="dp-box dp-full"><h3 data-i18n="design.box.stepper">{_esc_html(DESIGN_I18N["ko"]["design.box.stepper"])}</h3><div id="stepper"></div></div>
      <div class="dp-box"><h3 data-i18n="design.box.progress">{DESIGN_I18N["ko"]["design.box.progress"]}</h3><div class="dp-stack" id="progress"></div></div>
      <div class="dp-box"><h3 data-i18n="design.box.seg">{DESIGN_I18N["ko"]["design.box.seg"]}</h3>
        <div class="dp-row">
          <div class="ui-seg" role="group" aria-label="기간" data-i18n-aria="design.seg.aria">
            <button type="button" aria-pressed="true">24h</button>
            <button type="button" aria-pressed="false">12h</button>
          </div>
        </div>
        <div class="dp-row">
          <div class="ui-checks" role="group" aria-label="표시할 패널" data-i18n-aria="design.checks.aria">
            <label class="ui-check"><input type="checkbox" checked />{_x("design.check.security")}</label>
            <label class="ui-check"><input type="checkbox" />{_x("design.check.infra")}</label>
            <label class="ui-check"><input type="checkbox" checked />{_x("design.check.sources")}</label>
          </div>
        </div>
      </div>
      <div class="dp-box dp-full"><h3 data-i18n="design.box.kpism">{DESIGN_I18N["ko"]["design.box.kpism"]}</h3><div id="kpis_sm"></div></div>
    </div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s9">
    <h2 id="dp_s9" data-i18n="design.sec.risk">{DESIGN_I18N["ko"]["design.sec.risk"]}</h2>
    <p class="dp-desc" data-i18n="design.sec.risk.desc">{DESIGN_I18N["ko"]["design.sec.risk.desc"]}</p>
    <div class="dp-grid2">
      <div class="dp-box dp-full"><h3 data-i18n="design.box.cells">{DESIGN_I18N["ko"]["design.box.cells"]}</h3>
        <div class="dp-row" id="risk_cells">{_risk_cell_samples_html()}</div></div>
      <div class="dp-box"><h3 data-i18n="design.box.assess">위험 평가 상태 risk_assess</h3><div class="dp-row" id="risk_assess_badges"></div></div>
    </div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s10">
    <h2 id="dp_s10" data-i18n="design.sec.step9">{DESIGN_I18N["ko"]["design.sec.step9"]}</h2>
    <p class="dp-desc" data-i18n="design.sec.step9.desc">{DESIGN_I18N["ko"]["design.sec.step9.desc"]}</p>
    <div class="dp-grid2">
      <div class="dp-box dp-full"><h3 data-i18n="design.box.rings">{DESIGN_I18N["ko"]["design.box.rings"]}</h3><div class="dp-row" id="rings"></div></div>
      <div class="dp-box"><h3 data-i18n="design.box.msgs">{DESIGN_I18N["ko"]["design.box.msgs"]}</h3><div class="dp-stack" id="msgs"></div></div>
      <div class="dp-box dp-full"><h3 data-i18n="design.box.code">{DESIGN_I18N["ko"]["design.box.code"]}</h3><div id="code_sample"></div></div>
    </div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s11">
    <h2 id="dp_s11" data-i18n="design.sec.fold">{DESIGN_I18N["ko"]["design.sec.fold"]}</h2>
    <p class="dp-desc" data-i18n="design.sec.fold.desc">{DESIGN_I18N["ko"]["design.sec.fold.desc"]}</p>
    <div class="dp-grid2">
      <div class="dp-box">
        <details class="ui-fold"><summary data-i18n="design.fold.basis">집계 기준 자세히</summary><p data-i18n="design.fold.basis.body">{DESIGN_I18N["ko"]["design.fold.basis.body"]}</p></details>
        <details class="ui-fold" open><summary data-i18n="design.fold.prev">{DESIGN_I18N["ko"]["design.fold.prev"]}</summary><p data-i18n="design.fold.open">펼친 상태</p></details>
      </div>
      <div class="dp-box"><div class="ui-folds">
        <details class="ui-fold block" open><summary>{_x("design.fold.diag")}<span class="meta" data-i18n="design.fold.diag.meta">정상 3 · 지연 1</span></summary><p data-i18n="design.fold.diag.body">{DESIGN_I18N["ko"]["design.fold.diag.body"]}</p></details>
        <details class="ui-fold block"><summary data-i18n="design.fold.howto">배지 읽는 법</summary><p data-i18n="design.fold.howto.body">{DESIGN_I18N["ko"]["design.fold.howto.body"]}</p></details>
      </div></div>
    </div>
  </section>

  <section class="dp-sec" aria-labelledby="dp_s12">
    <h2 id="dp_s12" data-i18n="design.sec.panel">{DESIGN_I18N["ko"]["design.sec.panel"]}</h2>
    <p class="dp-desc" data-i18n="design.sec.panel.desc">{DESIGN_I18N["ko"]["design.sec.panel.desc"]}</p>
    <div class="dp-row">
      <button type="button" class="ui-btn" id="p_detail" data-i18n="design.panel.open_detail">상세 패널 열기 (↑↓)</button>
      <button type="button" class="ui-btn" data-panel-open="demo_edit" id="p_edit" data-i18n="design.panel.open_edit">편집 패널 열기 (고친 것 확인)</button>
      <button type="button" class="ui-btn" id="p_help" data-i18n="design.panel.open_help">도움말 서랍</button>
      <span class="dp-result" id="p_result"></span>
    </div>
  </section>
  </main>
</div>

<!-- 슬라이드 패널 견본 (마크업 패널 — MoriUI.panel 이 꾸미고 body 아래로 옮긴다) -->
<aside data-panel="demo_detail" data-title-key="design.panel.detail" data-title="알림 상세" data-width="520"
       data-dock-label-key="design.panel.dock_detail" data-dock-icon="nav_list">
  <dl class="ui-desc" id="demo_detail_body"></dl>
</aside>
<aside data-panel="demo_edit" data-title-key="design.panel.edit" data-title="담당자 편집" data-width="44%"
       data-dock-label-key="design.panel.dock_edit" data-dock-icon="action_settings">
  <p class="hint" data-i18n="design.panel.edit.hint">{DESIGN_I18N["ko"]["design.panel.edit.hint"]}</p>
  <div class="field"><label for="demo_owner" data-i18n="design.panel.owner">담당자</label><input id="demo_owner" placeholder="kim.sec" /></div>
  <div class="field"><label for="demo_note" data-i18n="design.panel.note">메모</label><textarea id="demo_note" rows="3"></textarea></div>
  <div data-panel-foot>
    <button type="button" class="ui-btn ghost" data-panel-close data-i18n="ui.cancel">취소</button>
    <button type="button" class="ui-btn primary" id="demo_save" data-i18n="design.panel.save">저장</button>
  </div>
</aside>
<template data-help="*">
  <p data-i18n="design.help.body">{_esc_html(DESIGN_I18N["ko"]["design.help.body"])}</p>
  <ul class="dp-panel-list"><li data-i18n="design.help.points">{DESIGN_I18N["ko"]["design.help.points"]}</li></ul>
</template>
{cached_ui_kit_script_tag()}
{_design_i18n_script()}
<script src="/static/js/theme.js"></script>
<script src="/static/js/ui-kit.js"></script>
<script>
(function () {{
  const U = window.MoriUI;
  const T = (k, ko, v) => U.t('design.' + k, ko, v);
  // 견본 데이터 글자 — 데이터 값이라 사전 대신 언어별 짝으로 (EN 화면에 한글이 남지 않게)
  const tx = (ko, en) => (window.lang === 'en' ? en : ko);
  function renderAll() {{
    document.querySelectorAll('td[data-kind]').forEach((td) => {{
      const kind = td.dataset.kind;
      td.innerHTML = td.dataset.values.split(',').map((v) => U.statusBadge(kind, v)).join('')
        + '<span class="dp-sep" aria-hidden="true">·</span>'
        + td.dataset.values.split(',').slice(0, 3).map((v) => U.statusBadge(kind, v, {{ small: true }})).join('');
    }});
    document.querySelectorAll('.tone-sample').forEach((el) => {{
      const tone = el.dataset.tone;
      el.innerHTML = '<span class="ui-badge t-' + tone + '">' + U.icon({{success:'status_success',warning:'status_warning',danger:'status_error',critical:'status_error',info:'status_info',neutral:'status_neutral'}}[tone]) + '<span>' + tone + '</span></span>';
    }});
    document.getElementById('chips').innerHTML = ['zabbix', 'wazuh', 'trivy', 'fleet', 'loki'].map((s) => U.chip(s, {{ label: tx('소스', 'Source') }})).join('')
      + ['high', 'mid', 'low'].map((s) => U.chip(U.t('ui.importance.' + s), {{ label: tx('중요도', 'Importance') }})).join('') + U.chip('ISMS-P 2.9.4');
    document.getElementById('kpis').innerHTML = U.kpis([
      {{ label: tx('미확인 알림', 'Unreviewed alerts'), value: 6, unit: tx('건', ''), tone: 'warning', icon: 'status_warning', sub: tx('24시간 내 확인 필요', 'Review within 24h'), attrs: 'data-demo="1"' }},
      {{ label: tx('열린 인시던트', 'Open incidents'), value: 2, unit: tx('건', ''), tone: 'danger', icon: 'status_error', sub: tx('1건 SLA 초과', '1 past SLA') }},
      {{ label: tx('심사 준비', 'Audit readiness'), value: 46, unit: '%', icon: 'people_shield', sub: tx('점검 26개 중 통과 12개', '12 of 26 checks passed'), progress: 46 }},
      {{ label: tx('수집 소스', 'Sources'), value: '2 / 5', icon: 'status_info', sub: tx('정상 2 · 지연 2 · 오류 1', '2 healthy · 2 delayed · 1 error') }},
    ]);
    document.getElementById('stepper').innerHTML = U.stepper([
      {{ title: tx('데이터 소스 연결', 'Connect sources'), sub: tx('3개 연결됨', '3 connected'), state: 'done', attrs: 'data-demo="1"' }},
      {{ title: tx('자산 매핑', 'Map assets'), sub: tx('모두 매핑됨', 'All mapped'), state: 'done', attrs: 'data-demo="1"' }},
      {{ title: tx('통제 점검', 'Check controls'), sub: tx('7건 미흡', '7 failing'), state: 'now', attrs: 'data-demo="1"' }},
      {{ title: tx('증적 공백 메우기', 'Fill evidence gaps'), sub: tx('27건 남음', '27 left'), state: 'todo', attrs: 'data-demo="1"' }},
      {{ title: tx('심사 준비', 'Audit ready'), sub: tx('준비율 46%', '46% ready'), state: 'todo' }},
    ], {{ label: tx('셋업 진행', 'Setup progress') }});
    document.getElementById('progress').innerHTML = U.progress(46, {{ label: tx('심사 준비', 'Audit readiness') }}) + U.progress(80, {{ small: true, label: tx('조치 진행', 'Remediation') }})
      + U.progress(100, {{ tone: 'success', label: tx('완료', 'Done') }}) + U.progress(55, {{ tone: 'warning', label: tx('주의', 'Warning') }}) + U.progress(20, {{ tone: 'danger', label: tx('위험', 'Danger') }});
    document.getElementById('kpis_sm').innerHTML = '<div class="ui-kpis sm">' + [
      {{ label: tx('조치 안 된 Critical/High', 'Open critical/high'), value: 4, tone: 'danger', icon: 'status_error', attrs: 'data-demo="1"' }},
      {{ label: tx('미트리아지 alert', 'Untriaged alerts'), value: 3, tone: 'warning', icon: 'status_warning', attrs: 'data-demo="1"' }},
      {{ label: tx('예외 만료 D-7 이내', 'Exceptions expiring in 7d'), value: 0, attrs: 'data-demo="1"' }},
      {{ label: tx('온라인', 'Online'), value: 9, icon: 'status_success' }},
    ].map(U.kpi).join('') + '</div>';
    document.querySelectorAll('.ui-seg button').forEach((b) => {{ b.onclick = () => b.parentElement.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); }});
    document.getElementById('alerts').innerHTML =
      U.alert('info', tx('Zabbix 수집이 30초 뒤 다시 시도됩니다.', 'Zabbix collection retries in 30 seconds.'), {{ title: tx('안내', 'Info') }})
      + U.alert('success', tx('증적 12건을 내보냈습니다.', 'Exported 12 evidence items.'), {{ title: tx('완료', 'Done') }})
      + U.alert('warning', tx('데모 계정 비밀번호가 기본값입니다.', 'The demo account still uses the default password.'), {{ title: tx('주의', 'Warning') }})
      + U.alert('danger', tx('운영 DB 에 연결할 수 없습니다.', 'Cannot connect to the production DB.'), {{ title: tx('위험', 'Danger') }});
    U.errorInto(document.getElementById('err'), tx('네트워크 오류: 503', 'Network error: 503'), () => {{
      const el = document.getElementById('err'); el.innerHTML = U.loading(2); setTimeout(() => {{ el.innerHTML = U.alert('success', tx('다시 불러왔습니다.', 'Reloaded.')); }}, 900);
    }});
    document.getElementById('risk_assess_badges').innerHTML = ['assessed', 'suggested', 'doa_accept'].map((v) => U.statusBadge('risk_assess', v) + ' ' + U.statusBadge('risk_assess', v, {{ small: true }})).join('');
    const noData = tx('데이터 없음', 'No data'), ready = tx('준비됨', 'Ready');
    document.getElementById('rings').innerHTML = [0, 46, 100, null].map((p) => '<div class="ui-ring" role="img" aria-label="' + (p == null ? noData : p + '%') + '">'
      + U.ring(p, {{ label: p == null ? noData : ready }}) + '</div>').join('')
      + '<div class="ui-ring lg" role="img" aria-label="46%">' + U.ring(46, {{ label: ready }}) + '</div>';
    document.getElementById('msgs').innerHTML = ['', 'success', 'danger', 'warning', 'info'].map((tn) => '<span class="ui-msg' + (tn ? ' t-' + tn : '') + '">' + tx('결과 글자 ', 'Result text ') + (tn || tx('기본', 'default')) + '</span>').join('')
      + '<button type="button" class="ui-link">' + U.icon('nav_external') + tx('참조 열기', 'Open reference') + '</button>';
    document.getElementById('code_sample').innerHTML = U.code('name: code-review\\non: [push]\\njobs:\\n  scan:\\n    runs-on: ubuntu-latest', {{ label: tx('워크플로', 'Workflow') }});
    document.getElementById('empty').innerHTML = U.empty(tx('아직 수집된 데이터가 없어요', 'No data collected yet'), {{ icon: 'inbox' }})
      + U.empty(tx('LDAP 이 꺼져 있어요', 'LDAP is off'), {{ icon: 'plug' }})
      + U.empty(tx('처리할 가입 요청이 없어요', 'No requests to handle'), {{ icon: 'check' }})
      + U.empty(tx('검색 결과가 없어요', 'No matching results'), {{ icon: 'search' }});
    document.getElementById('loading').innerHTML = U.loading(3);
    document.getElementById('search_icon').innerHTML = U.icon('action_search');
    document.getElementById('icon_btn_sample').innerHTML = U.icon('action_refresh');
    document.getElementById('range_slot').innerHTML = U.range({{ label: T('detected', '탐지일'), from: {{ id: 'f_from' }}, to: {{ id: 'f_to' }} }});
    document.querySelectorAll('#range_slot input').forEach((i) => i.addEventListener('change', applyFilter));
  }}

  // 표 예시 데이터 (결정적)
  const HOSTS = ['web-server-01', 'db-primary', 'api-gateway', 'app-server-02', 'bastion', 'mail-relay'];
  const TITLES = [['SSH brute force', 'SSH brute force'], ['Rootkit 탐지', 'Rootkit detected'], ['디스크 사용량 95%', 'Disk usage 95%'],
    ['비정상 프로세스', 'Unusual process'], ['sudo 권한 상승', 'sudo privilege escalation'], ['방화벽 정책 변경', 'Firewall policy change']];
  const ST = ['pending', 'reviewing', 'resolved', 'pending', 'false_positive'];
  const SRC = ['zabbix', 'wazuh', 'trivy', 'fleet'];
  const SEV = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];
  const rows = Array.from({{ length: 37 }}, (_, i) => ({{
    id: 'al-' + String(i + 1).padStart(2, '0'), host: HOSTS[i % 6], t: TITLES[(i * 5) % 6],
    status: ST[i % 5], source: SRC[i % 4], severity: SEV[(i * 3) % 4], score: (i * 7) % 10 + 1,
    time: '2026-11-' + String(28 - (i % 9)).padStart(2, '0') + ' ' + String(9 + (i % 10)).padStart(2, '0') + ':' + String((i * 13) % 60).padStart(2, '0'),
  }}));
  const title = (r) => tx(r.t[0], r.t[1]);
  const sel = document.getElementById('f_status');
  function fillStatus() {{
    sel.querySelectorAll('option[value]:not([value=""])').forEach((o) => o.remove());
    ['pending', 'reviewing', 'resolved', 'false_positive'].forEach((s) => {{ const o = document.createElement('option'); o.value = s; o.textContent = U.statusLabel('triage', s); sel.appendChild(o); }});
  }}
  fillStatus();
  let view = rows, cur = 0;
  function cols() {{
    return [
      {{ key: 'time', label: tx('시각', 'Time'), sortable: true, cls: 'mono', secondary: true }},
      {{ key: 'host', label: tx('호스트', 'Host'), sortable: true, primary: true }},
      {{ key: 'title', label: tx('제목', 'Title'), value: title, render: (r) => U.esc(title(r)), secondary: true }},
      {{ key: 'source', label: tx('소스', 'Source'), render: (r) => U.chip(r.source), mobile: 'hide' }},
      {{ key: 'severity', label: tx('심각도', 'Severity'), sortable: true, value: (r) => SEV.indexOf(r.severity), render: (r) => U.statusBadge('severity', r.severity, {{ small: true }}) }},
      {{ key: 'score', label: tx('점수', 'Score'), num: true, sortable: true }},
      {{ key: 'status', label: tx('상태', 'Status'), sortable: true, action: true, render: (r) => U.statusBadge('triage', r.status, {{ small: true }}) }},
    ];
  }}
  // 상세 패널 — ↑/↓ (머리에 초점) · 이전/다음 단추로 목록을 차례로
  function showDetail(i) {{
    cur = (i + view.length) % view.length;
    const r = view[cur];
    document.getElementById('demo_detail_body').innerHTML =
      '<dt>' + U.esc(tx('호스트', 'Host')) + '</dt><dd>' + U.esc(r.host) + '</dd>'
      + '<dt>' + U.esc(tx('상태', 'Status')) + '</dt><dd>' + U.statusBadge('triage', r.status) + '</dd>'
      + '<dt>' + U.esc(tx('심각도', 'Severity')) + '</dt><dd>' + U.statusBadge('severity', r.severity) + '</dd>'
      + '<dt>' + U.esc(tx('소스', 'Source')) + '</dt><dd>' + U.chip(r.source) + '</dd>'
      + '<dt>ID</dt><dd class="mono">' + U.esc(r.id) + ' · ' + U.esc(r.time) + '</dd>';
    U.panel.title('demo_detail', title(r) + ' · ' + r.host);
  }}
  function openDetail(i) {{
    showDetail(i);
    return U.panel.open('demo_detail', {{ onPrev: () => showDetail(cur - 1), onNext: () => showDetail(cur + 1) }});
  }}
  const grid = U.table(document.getElementById('tbl'), cols(), {{
    rows, caption: tx('알림 예시', 'Sample alerts'), mobile: 'cards',
    onRowClick: (r) => openDetail(view.indexOf(r)),
  }});
  function applyFilter() {{
    const q = document.getElementById('q').value.trim().toLowerCase(), s = sel.value;
    const f = (document.getElementById('f_from') || {{}}).value || '', t = (document.getElementById('f_to') || {{}}).value || '';
    view = rows.filter((r) => (!s || r.status === s) && (!q || (r.host + ' ' + title(r)).toLowerCase().includes(q))
      && (!f || r.time.slice(0, 10) >= f) && (!t || r.time.slice(0, 10) <= t));
    sel.classList.toggle('on', !!s); grid.setRows(view, false, {{ empty: tx('검색 결과가 없어요', 'No matching results') }});
    document.getElementById('count').textContent = view.length + ' / ' + rows.length;
  }}
  document.getElementById('q').addEventListener('input', applyFilter);
  sel.addEventListener('change', applyFilter);
  document.getElementById('reset').addEventListener('click', () => {{
    document.getElementById('q').value = ''; sel.value = '';
    document.querySelectorAll('#range_slot input').forEach((i) => {{ i.value = ''; }}); applyFilter();
  }});

  // 패널 견본
  const pres = (v) => {{ document.getElementById('p_result').textContent = T('result', '결과') + ': ' + v; }};
  document.getElementById('p_detail').addEventListener('click', () => openDetail(0));
  document.getElementById('p_help').addEventListener('click', (e) => U.help.open(undefined, e.currentTarget));
  let editStart = '';
  const owner = document.getElementById('demo_owner');
  U.panel.on('demo_edit', 'open', () => {{ editStart = owner.value; }});
  U.panel.guard('demo_edit', () => owner.value !== editStart || !!document.getElementById('demo_note').value);
  U.panel.on('demo_edit', 'close', () => pres('close'));
  document.getElementById('demo_save').addEventListener('click', () => {{
    editStart = owner.value; document.getElementById('demo_note').value = ''; U.panel.close('demo_edit').then((ok) => pres('save ' + ok));
  }});
  // 독의 자리(NLQ 등) API 견본
  U.dock.setSlot('nlq', {{ labelKey: 'ui.nlq', label: '질의', icon: 'action_search', order: 90,
    onClick: () => U.modal({{ title: U.t('ui.nlq', '질의'), body: '<p class="m-text">' + U.esc(tx('NLQ 자리 견본 — 실제 대화상자는 대시보드가 setSlot 으로 넣습니다.', 'NLQ slot sample — the dashboard plugs in its dialog with setSlot.')) + '</p>' }}) }});

  const out = (v) => {{ document.getElementById('m_result').textContent = T('result', '결과') + ': ' + JSON.stringify(v); }};
  document.getElementById('m_info').onclick = () => U.modal({{ title: tx('내보내기 완료', 'Export complete'), body: '<p class="m-text">' + U.esc(tx('증적 CSV 를 내려받았습니다.', 'Downloaded the evidence CSV.')) + '</p>' }}).then(out);
  document.getElementById('m_confirm').onclick = () => U.confirm({{ title: tx('인시던트를 만들까요?', 'Create an incident?'), body: tx('선택한 알림 3건으로 인시던트를 만듭니다.', 'Creates an incident from the 3 selected alerts.') }}).then(out);
  document.getElementById('m_danger').onclick = () => U.confirm({{ title: tx('계정을 삭제할까요?', 'Delete this account?'), body: tx('kim.sec 계정을 지웁니다. 되돌릴 수 없습니다.', 'Deletes the kim.sec account. This cannot be undone.'), danger: true, okLabel: tx('삭제', 'Delete') }}).then(out);
  document.getElementById('m_form').onclick = () => U.modal({{
    title: tx('담당자 지정', 'Assign owner'),
    body: '<div class="field"><label for="mf_owner">' + U.esc(tx('담당자', 'Owner')) + '</label><input id="mf_owner" placeholder="kim.sec"></div>'
      + '<div class="field"><label for="mf_note">' + U.esc(tx('메모', 'Note')) + '</label><textarea id="mf_note" rows="3"></textarea></div>',
    actions: [{{ label: U.t('ui.cancel', '취소'), kind: 'ghost', value: null }},
      {{ label: U.t('ui.save', '저장'), kind: 'primary', value: (d) => {{ const v = d.querySelector('#mf_owner').value.trim(); if (!v) {{ d.querySelector('#mf_owner').focus(); return undefined; }} return {{ owner: v }}; }} }}],
  }}).then(out);

  renderAll(); applyFilter();
  window.onLangChange = () => {{
    renderAll(); fillStatus(); grid.setColumns(cols(), {{ caption: tx('알림 예시', 'Sample alerts') }}); applyFilter();
    if (U.panel.isOpen('demo_detail')) showDetail(cur);
  }};
}})();
</script>
</body>
</html>"""
    return head + with_asset_versions(body)


def _esc_html(s: str) -> str:
    """정적 글자 안의 < > 를 HTML 로 (사전 값은 data-i18n → textContent 라 원문 그대로)."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
