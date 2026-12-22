"""사용자 대시보드 페이지 (render_user_dashboard_html)."""
from html import escape as _html_escape

from mori_soc.api._ui_kit import icon_svg
from mori_soc.api.templates._common import *  # noqa: F401,F403
from mori_soc.api.templates._common import cached_i18n_script, cached_ui_kit_script_tag
from mori_soc.api.templates._shell import (
    account_html,
    bottom_nav_html,
    docs_link_html,
    menu_item,
    refresh_button_html,
    sidebar_html,
    topbar_lead_html,
)
from mori_soc.api.templates.dashboard_tabs import (
    _TAB_ACCOUNTS_HTML,
    _TAB_ASSETS_HTML,
    _TAB_COMPLIANCE_HTML,
    _TAB_DASHBOARD_HTML,
    _TAB_GUIDES_HTML,
    _TAB_INCIDENTS_HTML,
    _TAB_TRIAGE_HTML,
)
from mori_soc.api.templates.screens.help import help_templates_html

# 계정 메뉴 항목 (/ui) — 문서 링크는 좁은 화면에서만(데스크톱은 상단 바에 있음), 관리 콘솔은 왼쪽 메뉴가 맡는다(중복 삭제)
_UI_DOCS_ITEM = menu_item("dash.links.docs", "운영 문서 / 포털", icon="nav_external", href="__DOCS_PORTAL_URL__",
                          attrs=' target="_blank" rel="noreferrer"', cls="menu-docs-link")
_UI_ACCOUNT_ITEMS = (
    _UI_DOCS_ITEM
    + menu_item("dash.account.edit_profile", "프로필 편집", icon="people_user", attrs=' onclick="openProfileModal()"')
    + menu_item("dash.account.my_servers", "내 서버", icon="infra_server", attrs=' onclick="shortcutMyServers()"')
)


# 홈 갱신 상태('업데이트: …') — 상단 바 제목 옆 보조 글자. 홈에서만 보임(data-tab-scope, shell.js)
_DASH_STATUS_HTML = ('<span class="shell-meta" id="dashboard_status" data-tab-scope="dashboard" role="status" aria-live="polite" '
                     'data-i18n="dash.status.initializing">초기화 중…</span>')


def render_user_dashboard_html(
    docs_url: str = DOCS_PORTAL_URL,
    fleet_ui_url: str = FLEET_UI_URL,
    zabbix_ui_url: str = ZABBIX_UI_URL,
    wazuh_ui_url: str = WAZUH_UI_URL,
    grafana_ui_url: str = GRAFANA_UI_URL,
    theme: str = DEFAULT_THEME,
    show_admin: bool = False,
    show_accounts: bool = False,
    nlq_examples: list | None = None,
) -> str:
    default_preferences_json = json.dumps(DEFAULT_USER_DASHBOARD_PREFERENCES, ensure_ascii=False)
    card_labels_json = json.dumps(USER_DASHBOARD_CARD_LABELS, ensure_ascii=False)
    section_labels_json = json.dumps(USER_DASHBOARD_SECTION_LABELS, ensure_ascii=False)
    guide_labels_json = json.dumps(USER_DASHBOARD_GUIDE_LABELS, ensure_ascii=False)
    # 질의 예시 — [{id, params, text}] (이 환경의 실제 호스트 · 소스로 채운 것). 못 받으면 이름이 필요 없는 기본 예시
    from mori_soc.services.intent_parser import guide_example_items
    nlq_guide_examples_json = json.dumps(nlq_examples if nlq_examples is not None else guide_example_items(None),
                                         ensure_ascii=False).replace("</", "<\\/")
    html = """<!doctype html>
<html lang=\"ko\" data-theme=\"__THEME__\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title data-i18n-doctitle=\"dash.doctitle\">MORI Security Dashboard</title>
  <link rel="stylesheet" href="/static/css/tokens.css" />
  <link rel="stylesheet" href="/static/css/components.css" />
  <link rel="stylesheet" href="/static/css/dashboard.css" />
  <link rel="stylesheet" href="/static/css/shell.css" />
</head>
<body class=\"has-shell app-ui\">
  __SHELL_SIDE__
  <div class=\"wrap\">
    <header class=\"topbar\">
      __SHELL_LEAD__
      <!-- 상단 바 한 벌(LNB · GNB 점검): 제목 옆 새로고침 아이콘 · 오른쪽 [문서 링크(옅게)][테마 색 점][계정 ▾]. 계정 단추 · 메뉴는 두 앱 같은 마크업(_shell.account_html) -->
      <div class=\"top-actions\">
        <button id="panel_edit_toggle" type="button" class="ui-btn" data-tab-scope="dashboard" aria-expanded="false" aria-controls="panel_edit_box" data-i18n="dash.panel.edit">패널 편집</button>
        __DOCS_LINK__
        __THEME_PICKER__
        __ACCOUNT__
      </div>
    </header>

    <main id=\"main_content\" class=\"shell-main\">
__TAB_DASHBOARD____TAB_TRIAGE____TAB_INCIDENTS____TAB_ASSETS____TAB_COMPLIANCE____TAB_ACCOUNTS____TAB_GUIDES__    </main>
  </div>

  <!-- 요약 카드 상세 (overview.js 공용 — /ui 는 슬라이드 패널, 콘솔은 아직 <dialog>. 같은 id 를 쓰므로 overview.js 가 둘 다 연다) -->
  <aside data-panel="overview" id="overview_modal" data-title-key="dash.modal.overview_title" data-title="카드 상세" data-width="60%" data-dock="none">
    <p class="hint" id="overview_modal_copy" data-i18n="dash.modal.overview_copy">선택한 카드의 상세 목록입니다.</p>
    <div id="overview_modal_body"></div>
    <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
  </aside>


  <!-- 통제 수기 증적 (심사 준비 — 슬라이드 패널 `evidence`). 기록 폼이 있어 딤을 눌러도 고친 내용이 있으면 확인한다. 내용은 _evRecordsInto 가 채움.
       주 행동 [기록]은 바닥 줄(data-ctl 은 openEvidenceModal 이 넣음) -->
  <aside data-panel="evidence" id="evidence_modal" data-title-key="dash.ctl.ev_title" data-title="수기 증적" data-width="560" data-dock="none">
    <div id="evidence_modal_body"></div>
    <div data-panel-foot>
      <button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button>
      <button type="button" class="ui-btn primary hidden" id="evidence_modal_add" data-cmp="ev-add" data-ctl="" hidden data-i18n="dash.ctl.ev_add">기록</button>
    </div>
  </aside>

  <!-- 경보 처리 (알림 분류 — 슬라이드 패널 `alert`). ↑/↓ 로 목록의 이전/다음 경보, [저장 후 다음], 고친 내용이 있으면 닫기 · 넘기기 전에 확인 -->
  <aside data-panel="alert" id="triage_modal" data-title-key="dash.triage.modal_title" data-title="경보 처리" data-width="520" data-dock="none">
    <div id="triage_modal_alert_info" class="triage-info"></div>
    <div class="field"><label for="triage_modal_status" data-i18n="dash.f.status">상태</label>
      <select id="triage_modal_status">
        <option value="pending" data-i18n="ui.status.triage.pending">미확인</option>
        <option value="reviewing" data-i18n="ui.status.triage.reviewing">검토 중</option>
        <option value="resolved" data-i18n="ui.status.triage.resolved">조치 완료</option>
      </select>
      <p class="hint" data-i18n="dash.triage.status_hint">[저장]을 눌러야 반영돼요 — 상태 · 담당자 · 메모가 한 번에 저장됩니다.</p>
    </div>
    <div class="field"><label for="triage_modal_analyst" data-i18n="dash.f.analyst">담당자</label><input id="triage_modal_analyst" placeholder="예: alice" data-i18n-placeholder="dash.ph.alice" />
      <p class="hint" data-i18n="dash.modal.analyst_default_hint2">비워 두면 서버 담당자가 기본이에요.</p></div>
    <div class="field"><label for="triage_modal_actor" data-i18n="dash.f.changed_by">기록자</label><input id="triage_modal_actor" readonly />
      <p class="hint" data-i18n="dash.ph.alice_login_hint">로그인한 계정으로 기록돼요. 바꿀 수 없어요.</p></div>
    <div class="field"><label for="triage_modal_note" data-i18n="dash.f.note">메모</label><textarea id="triage_modal_note" rows="3"></textarea></div>
    <div class="triage-history" id="triage_modal_history"></div>
    <div id="triage_modal_status_line" aria-live="polite"></div>
    <div data-panel-foot>
      <button type="button" class="ui-btn ghost" data-panel-close data-i18n="ui.close">닫기</button>
      <button id="triage_modal_save" type="button" class="ui-btn" data-i18n="dash.f.save">저장</button>
      <button id="triage_modal_save_next" type="button" class="ui-btn primary" data-i18n="dash.triage.save_next">저장 후 다음</button>
    </div>
  </aside>

  <!-- 인시던트 상세 (슬라이드 패널 `incident`, 60%). ↑/↓ 로 목록의 이전/다음, 고친 내용이 있으면 닫기 · 넘기기 전에 확인 -->
  <aside data-panel="incident" id="incident_modal" data-title-key="dash.dyn.incident_detail_title" data-title="인시던트 상세" data-width="60%" data-dock="none">
    <div class="inc-head"><span id="incident_modal_badge"></span></div>
    <div id="incident_modal_info"></div>
    <div class="m-section">
      <h3 data-i18n="dash.inc.section_change">상태 · 담당 변경</h3>
      <div class="m-cols">
        <div class="field"><label for="incident_modal_status" data-i18n="dash.f.status_change">상태 변경</label>
          <select id="incident_modal_status">
            <option value="open" data-i18n="ui.status.incident.open">열림</option>
            <option value="investigating" data-i18n="ui.status.incident.investigating">조사 중</option>
            <option value="resolved" data-i18n="ui.status.incident.resolved">해결</option>
            <option value="closed" data-i18n="ui.status.incident.closed">종결</option>
          </select>
        </div>
        <div class="field"><label for="incident_modal_status_analyst" data-i18n="dash.f.changed_by">기록자</label><input id="incident_modal_status_analyst" readonly />
          <p class="hint" data-i18n="dash.ph.alice_login_hint">로그인한 계정으로 기록돼요. 바꿀 수 없어요.</p></div>
        <div class="field"><label for="incident_modal_edit_analyst" data-i18n="dash.modal.analyst_label">담당자(분석)</label><input id="incident_modal_edit_analyst" />
          <p class="hint" data-i18n="dash.ph.no_change_hint">비워 두면 바꾸지 않아요.</p></div>
        <div class="field"><label for="incident_modal_edit_handler" data-i18n="dash.f.handler">조치자</label><input id="incident_modal_edit_handler" />
          <p class="hint" data-i18n="dash.ph.no_change_hint">비워 두면 바꾸지 않아요.</p></div>
      </div>
      <div class="field"><label><input id="incident_modal_is_test" type="checkbox" /> <span data-i18n="dash.inc.is_test">테스트 인시던트로 표시</span></label>
        <p class="hint" data-i18n="dash.inc.is_test_hint">연습 · 점검용이면 표시하세요. 기록은 남고, 사고 대응 통제의 증적과 위 집계 숫자에서만 빠져요.</p></div>
    </div>
    <div class="m-section">
      <h3 data-i18n="dash.modal.notes_title">조사 노트</h3>
      <div id="incident_modal_notes" class="inc-notes"></div>
      <div class="field"><label for="incident_modal_note_text" data-i18n="dash.f.note_content">노트 내용</label><textarea id="incident_modal_note_text" rows="3"></textarea></div>
      <div class="m-cols">
        <div class="field"><label for="incident_modal_analyst" data-i18n="dash.f.author">작성자</label><input id="incident_modal_analyst" readonly /></div>
        <div class="m-inline-actions inc-note-act"><button id="incident_modal_add_note" type="button" class="ui-btn" data-i18n="dash.modal.add_note">노트 추가</button></div>
      </div>
    </div>
    <div id="incident_modal_status_line" aria-live="polite"></div>
    <!-- 폴리시 ④ — [변경 저장](상태 · 담당)은 다른 패널처럼 바닥 줄 주 단추. [노트 추가]는 노트 구획 안 보조 단추로 둔다 -->
    <div data-panel-foot>
      <button type="button" class="ui-btn ghost" data-panel-close data-i18n="ui.close">닫기</button>
      <button id="incident_modal_update_status" type="button" class="ui-btn primary" data-i18n="dash.f.save_change">변경 저장</button>
    </div>
  </aside>

  <!-- 프로필 편집 모달 — 폼 모달이라 바깥 클릭으로 닫지 않는다 (simplify 2차: div.modal-overlay → <dialog class="ui-modal">) -->
  <dialog id=\"profile_modal\" class=\"ui-modal\" aria-labelledby=\"profile_modal_title\">
    <div class=\"m-head\">
      <h2 id=\"profile_modal_title\" data-i18n=\"dash.profile.title\">내 프로필 편집</h2>
      <button type=\"button\" class=\"x\" data-close title=\"닫기\" data-i18n-title=\"ui.close\"></button>
    </div>
    <div class=\"m-body\">
      <div class=\"field\"><label for=\"profile_display_name\" data-i18n=\"dash.profile.display_name\">이름</label>
        <input id=\"profile_display_name\" placeholder=\"예: 홍길동\" data-i18n-placeholder=\"dash.profile.display_name_ph\" /></div>
      <div class=\"field\"><label for=\"profile_department\" data-i18n=\"dash.profile.department\">부서</label>
        <input id=\"profile_department\" placeholder=\"예: 인프라팀\" data-i18n-placeholder=\"dash.profile.department_ph\" /></div>
      <div class=\"field\"><label for=\"profile_assigned_servers\" data-i18n=\"dash.profile.assigned_servers\">담당 서버 (호스트명)</label>
        <textarea id=\"profile_assigned_servers\" rows=\"4\" placeholder=\"한 줄에 하나씩 또는 쉼표로 구분\" data-i18n-placeholder=\"dash.profile.assigned_servers_ph\"></textarea>
        <span class=\"hint\" data-i18n=\"dash.profile.assigned_servers_hint\">내 서버 탭에서 이 호스트만 모아 볼 수 있습니다.</span></div>
      <div id=\"profile_modal_status\" aria-live=\"polite\"></div>
    </div>
    <div class=\"m-foot\">
      <button type=\"button\" class=\"ui-btn\" data-close data-i18n=\"dash.profile.cancel\">취소</button>
      <button type=\"button\" class=\"ui-btn primary\" id=\"profile_modal_save\" data-i18n=\"dash.profile.save\">저장</button>
    </div>
  </dialog>

  <!-- 담당자 편집 모달 (사용자용, M3) — #redesign-georu 8단계: 정적 <dialog class="ui-modal">. 폼 모달이라 바깥 클릭으로 닫지 않는다 -->
  <dialog id=\"owner_modal\" class=\"ui-modal\" aria-labelledby=\"owner_modal_title\">
    <div class=\"m-head\">
      <h2 id=\"owner_modal_title\" data-i18n=\"dash.modal.edit_owner_title\">담당자/카테고리 수정</h2>
      <button type=\"button\" class=\"x\" data-close title=\"닫기\" data-i18n-title=\"ui.close\"></button>
    </div>
    <div class=\"m-body\">
      <div class=\"field\"><label for=\"owner_modal_hostname\" data-i18n=\"dash.f.hostname\">호스트명</label><input id=\"owner_modal_hostname\" readonly /></div>
      <div class=\"field\"><label for=\"owner_modal_owner\" data-i18n=\"dash.f.analyst\">담당자</label><input id=\"owner_modal_owner\" placeholder=\"예: 홍길동\" data-i18n-placeholder=\"dash.ph.owner_example\" /></div>
      <div class=\"field\" id=\"owner_modal_category_row\"><label for=\"owner_modal_category\" data-i18n=\"dash.f.category\">카테고리 (서버 분류)</label>
        <input id=\"owner_modal_category\" placeholder=\"예: 웹 서버\" data-i18n-placeholder=\"dash.ph.category_example\" /></div>
      <div class=\"field\" id=\"owner_modal_importance_row\"><label for=\"owner_modal_importance\"><span data-i18n=\"dash.f.importance\">중요도</span> <span class=\"hint\" data-i18n=\"dash.modal.importance_hint\">(자동 분류 재정의)</span></label>
        <select id=\"owner_modal_importance\">
          <option value=\"\" data-i18n=\"dash.opt.auto\">자동 (기본)</option>
          <option value=\"상\" data-i18n=\"dash.opt.high\">상</option>
          <option value=\"중\" data-i18n=\"dash.opt.mid\">중</option>
          <option value=\"하\" data-i18n=\"dash.opt.low\">하</option>
        </select></div>
      <div id=\"owner_modal_exception_row\" class=\"field-group\" hidden>
        <div class=\"field\"><label for=\"owner_modal_exception_until\" data-i18n=\"dash.f.exception_until\">처리 예외 기한</label><input type=\"date\" id=\"owner_modal_exception_until\" />
          <p class=\"hint\" data-i18n=\"dash.modal.exception_hint\">이 날짜까지 점검/알림 예외 처리됩니다</p></div>
        <div class=\"field\"><label for=\"owner_modal_exception_reason\" data-i18n=\"dash.f.exception_reason\">예외 사유</label>
          <textarea id=\"owner_modal_exception_reason\" rows=\"2\" placeholder=\"예: 레거시 시스템으로 패치 불가, 2분기 교체 예정\" data-i18n-placeholder=\"dash.ph.exception_reason_example\"></textarea></div>
      </div>
      <div class=\"field\"><label for=\"owner_modal_team\" data-i18n=\"dash.f.team\">팀</label><input id=\"owner_modal_team\" placeholder=\"예: 인프라팀\" data-i18n-placeholder=\"dash.ph.team_example\" /></div>
      <div id=\"owner_modal_status\" aria-live=\"polite\"></div>
    </div>
    <div class=\"m-foot\">
      <button type=\"button\" class=\"ui-btn\" data-close data-i18n=\"dash.f.cancel\">취소</button>
      <button type=\"button\" class=\"ui-btn primary\" id=\"owner_modal_save\" data-i18n=\"dash.f.save\">저장</button>
    </div>
  </dialog>

  <!-- Trivy 호스트별 취약점 목록 (슬라이드 패널 `vulns`, 70%) — ↑/↓ 로 호스트 사이. 안의 M6 · M7 은 패널 위 모달 한 층 -->
  <aside data-panel="vulns" id="vuln_list_modal" class="vuln-list" data-title-key="dash.modal.vuln_detail_title" data-title="취약점 상세" data-width="80%" data-dock="none">
    <div id="vuln_list_modal_subtitle" class="m-sub"></div>
    <div id="vuln_list_modal_body"></div>
    <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
  </aside>

  <!-- PDCA Do(조치) 항목 (슬라이드 패널 `todo`, 70%) — 읽기 목록. 표는 미조치 표와 같은 열(_pendCols) -->
  <aside data-panel="todo" id="pdca_do_modal" data-title-key="dash.modal.pdca_do_title" data-title="Do 조치가 필요한 항목" data-width="70%" data-dock="none">
    <p id="pdca_do_modal_subtitle" class="m-sub"></p>
    <div id="pdca_do_modal_body"></div>
    <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
  </aside>

  <!-- CSV · 감사 증적 리포트 미리보기 (공용 슬라이드 패널 `export`, 70%) — 자산 · 계정 · IP · 인시던트 · 심사 준비가 같이 쓴다. 받기 단추는 바닥 줄 -->
  <aside data-panel="export" id="report_preview_modal" class="csv-preview" data-title-key="dash.modal.report_preview_title" data-title="리포트 미리보기" data-width="70%" data-dock="none">
    <p id="report_preview_subtitle" class="hint" data-i18n="dash.modal.report_preview_sub">CSV 파일이 아래와 같은 형태로 생성됩니다. (상위 50행만 표시)</p>
    <div id="report_preview_body"></div>
    <div data-panel-foot>
      <button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button>
      <a id="report_preview_download_pdf" href="#" download class="ui-btn hidden" hidden data-i18n="dash.modal.pdf_download">PDF 다운로드</a>
      <a id="report_preview_download" href="#" download class="ui-btn primary" data-i18n="dash.modal.csv_download">CSV 다운로드</a>
    </div>
  </aside>

  <!-- 취약점별 조치 계획 / 조치 예외 (M6) — 폼 모달. 취약점 패널(vulns) 위 한 층. 예외 해제 확인은 이 모달을 닫지 않고 MoriUI.confirm 이 그 위에 -->
  <dialog id=\"vuln_action_modal\" class=\"ui-modal\" aria-labelledby=\"vuln_action_modal_title\">
    <div class=\"m-head\">
      <h2 id=\"vuln_action_modal_title\" data-i18n=\"dash.modal.vuln_action_title\">취약점 조치</h2>
      <button type=\"button\" class=\"x\" data-close title=\"닫기\" data-i18n-title=\"ui.close\"></button>
    </div>
    <div class=\"m-body\">
      <div id=\"vuln_action_modal_meta\" class=\"m-meta\"></div>
      <!-- 조치 계획 영역 -->
      <div id=\"vuln_plan_section\" class=\"field-group\" hidden>
        <div class=\"field\"><label for=\"vuln_plan_text\" data-i18n=\"dash.f.plan_content\">조치 계획 내용</label>
          <textarea id=\"vuln_plan_text\" rows=\"4\" placeholder=\"예: 다음 정기 패치 일정에 openssh 9.3p2로 업그레이드\" data-i18n-placeholder=\"dash.ph.vuln_plan_example\"></textarea></div>
        <div class=\"m-cols\">
          <div class=\"field\"><label for=\"vuln_plan_target_date\" data-i18n=\"dash.f.target_date\">목표 완료일</label><input type=\"date\" id=\"vuln_plan_target_date\" /></div>
          <div class=\"field\"><label for=\"vuln_plan_updated_by\" data-i18n=\"dash.f.author\">작성자</label><input id=\"vuln_plan_updated_by\" readonly /></div>
        </div>
      </div>
      <!-- 조치 예외 영역 -->
      <div id=\"vuln_exception_section\" class=\"field-group\" hidden>
        <div class=\"field\"><label for=\"vuln_exception_until\" data-i18n=\"dash.modal.exception_period\">예외 처리 기한</label><input type=\"date\" id=\"vuln_exception_until\" />
          <p class=\"hint\" data-i18n=\"dash.modal.vuln_exception_hint\">이 날짜까지 해당 취약점 점검/알림에서 제외됩니다</p></div>
        <div class=\"field\"><label for=\"vuln_exception_reason\" data-i18n=\"dash.f.exception_reason\">예외 사유</label>
          <textarea id=\"vuln_exception_reason\" rows=\"3\" placeholder=\"예: 종속 라이브러리 호환성 이슈로 차분기 교체 예정\" data-i18n-placeholder=\"dash.ph.vuln_exception_reason_example\"></textarea></div>
        <div class=\"field\"><label for=\"vuln_exception_updated_by\" data-i18n=\"dash.f.author\">작성자</label><input id=\"vuln_exception_updated_by\" readonly /></div>
      </div>
      <div id=\"vuln_action_modal_status\" aria-live=\"polite\"></div>
    </div>
    <div class=\"m-foot\">
      <button type=\"button\" class=\"ui-btn danger-text hidden\" id=\"vuln_action_modal_clear\" data-i18n=\"dash.modal.clear_exception\">예외 해제</button>
      <button type=\"button\" class=\"ui-btn\" data-close data-i18n=\"dash.f.cancel\">취소</button>
      <button type=\"button\" class=\"ui-btn primary\" id=\"vuln_action_modal_save\" data-i18n=\"dash.f.save\">저장</button>
    </div>
  </dialog>

  <!-- 위험성 평가 (R-4, M7) — 폼 모달. 취약점 · 위험 패널(vulns · risk) 또는 홈 위 한 층 -->
  <dialog id=\"risk_modal\" class=\"ui-modal\" aria-labelledby=\"risk_modal_title\">
    <div class=\"m-head\">
      <h2 id=\"risk_modal_title\" data-i18n=\"dash.risk.modal_title\">위험성 평가</h2>
      <button type=\"button\" class=\"x\" data-close title=\"닫기\" data-i18n-title=\"ui.close\"></button>
    </div>
    <div class=\"m-body\">
      <div id=\"risk_modal_meta\" class=\"m-meta\"></div>
      <!-- 현재 등급 배지 + 자동 제안 -->
      <div id=\"risk_modal_grade\" class=\"risk-grade\"></div>
      <p class=\"hint\" data-i18n=\"dash.risk.basis_note\">산정 기준: 영향도(자산 중요도 상/중/하) × 발생가능성(취약점 심각도·Trivy CVSS 기반). ISMS-P 위험관리 / ISO 27001 6.1.2·8.8 방법론. 조직 DoA(수용가능 위험수준)에 맞춰 등급 조정 가능.</p>
      <div class=\"m-cols\">
        <div class=\"field\"><label for=\"risk_impact\" data-i18n=\"dash.risk.f.impact\">영향도 (자산 중요도)</label>
          <select id=\"risk_impact\"><option value=\"3\" data-i18n=\"dash.acc.impf.high\">상 (3)</option><option value=\"2\" data-i18n=\"dash.acc.impf.mid\">중 (2)</option><option value=\"1\" data-i18n=\"dash.acc.impf.low\">하 (1)</option></select></div>
        <div class=\"field\"><label for=\"risk_likelihood\" data-i18n=\"dash.risk.f.likelihood\">발생가능성 (심각도 기반)</label>
          <select id=\"risk_likelihood\"><option value=\"3\" data-i18n=\"dash.acc.impf.high\">상 (3)</option><option value=\"2\" data-i18n=\"dash.acc.impf.mid\">중 (2)</option><option value=\"1\" data-i18n=\"dash.acc.impf.low\">하 (1)</option></select></div>
      </div>
      <div class=\"field\"><label for=\"risk_treatment\" data-i18n=\"dash.risk.f.treatment\">위험 처리 결정</label>
        <select id=\"risk_treatment\">
          <option value=\"\" data-i18n=\"dash.risk.t.none\">미정</option>
          <option value=\"mitigate\" data-i18n=\"dash.risk.t.mitigate\">조치(경감)</option>
          <option value=\"accept\" data-i18n=\"dash.risk.t.accept\">수용</option>
          <option value=\"transfer\" data-i18n=\"dash.risk.t.transfer\">이관</option>
          <option value=\"avoid\" data-i18n=\"dash.risk.t.avoid\">회피</option>
        </select></div>
      <div class=\"m-cols\">
        <div class=\"field\"><label for=\"risk_accept_approver\" data-i18n=\"dash.risk.f.accept_approver\">승인자</label><input id=\"risk_accept_approver\" /></div>
        <div class=\"field\"><label for=\"risk_review_due\" data-i18n=\"dash.risk.f.review_due\">재평가 예정일</label><input type=\"date\" id=\"risk_review_due\" /></div>
      </div>
      <div class=\"field\"><label for=\"risk_accept_reason\" data-i18n=\"dash.risk.f.accept_reason\">수용 사유</label><textarea id=\"risk_accept_reason\" rows=\"2\"></textarea></div>
      <div class=\"m-cols\">
        <div class=\"field\"><label for=\"risk_residual\" data-i18n=\"dash.risk.f.residual\">잔여 위험</label><input id=\"risk_residual\" data-i18n-placeholder=\"dash.risk.f.residual_ph\" placeholder=\"예: 중간 / 낮음\" /></div>
        <div class=\"field\"><label for=\"risk_assessed_by\" data-i18n=\"dash.risk.f.assessed_by\">평가자</label><input id=\"risk_assessed_by\" readonly /></div>
      </div>
      <!-- 산정 근거 (관리자 전용 — _currentUserRole === 'admin') -->
      <div id=\"risk_provenance\" class=\"m-section\" hidden></div>
      <div id=\"risk_modal_status\" aria-live=\"polite\"></div>
    </div>
    <div class=\"m-foot\">
      <button type=\"button\" class=\"ui-btn\" data-close data-i18n=\"dash.f.cancel\">취소</button>
      <button type=\"button\" class=\"ui-btn primary\" id=\"risk_modal_save\" data-i18n=\"dash.f.save\">저장</button>
    </div>
  </dialog>

  <!-- 위험 구간 (매트릭스 칸 · 등급 칩 — 슬라이드 패널 `risk`, 60%). [평가] 는 패널 위에 M7 모달 한 층 -->
  <aside data-panel="risk" id="risk_bucket_modal" data-title-key="dash.risk.bucket_title" data-title="위험 상세" data-width="60%" data-dock="none">
    <div id="risk_bucket_modal_body"></div>
    <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
  </aside>

  <!-- 호스트 상세 (PC · 서버 · 내 서버 표의 행 — 슬라이드 패널 `host`, 62%). ↑/↓ 로 표의 이전/다음 호스트. 안의 M3 · 승인 요청은 패널 위 모달 한 층 -->
  <aside data-panel="host" id="host_detail_modal" data-title-key="dash.host.detail_title" data-title="호스트 상세" data-width="62%" data-dock="none">
    <div id="host_detail_body"></div>
    <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
  </aside>

  <!-- 자연어 질의 (슬라이드 패널 `nlq`, 640) — 여는 곳은 독의 [질의] 자리(dashboard.js MoriUI.dock.setSlot). 결과 표를 뒤 화면과 같이 본다.
       예시는 [예시 ▾] 팝오버(MoriUI.menu) — 고르면 입력칸에 채우고 닫힘. id 는 dashboard.js 가 그대로 쓴다 -->
  <aside data-panel="nlq" id="nlq_fab_dialog" class="nlq-panel" data-title-key="dash.nlq.dialog_title" data-title="자연어 질의 (NLQ)" data-width="640" data-dock="none">
    <div class="nlq-intro">
      <p class="hint" data-i18n="dash.nlq.dialog_desc">자연스럽게 질문하거나 예시 형식으로 입력하면 해석합니다.</p>
      <div class="nlq-ex">
        <button type="button" id="nlq_guide_link" class="ui-btn sm" aria-haspopup="true" aria-controls="nlq_guide_list"><span data-i18n="dash.nlq.examples">예시</span> __NLQ_CHEVRON__</button>
        <div id="nlq_guide_list" class="ui-menu nlq-ex-menu" role="menu" hidden aria-labelledby="nlq_guide_link"></div>
      </div>
    </div>
    <div class="field">
      <label for="nlq_textarea" class="ui-sr-only" data-i18n="dash.nlq.textarea_label">질문</label>
      <textarea id="nlq_textarea" rows="3" placeholder="예: 오프라인 호스트 보여줘 / 최근 24시간 wazuh high alert 요약" data-i18n-placeholder="dash.nlq.textarea_ph"></textarea>
    </div>
    <div id="nlq_interpret_result" class="ui-msg t-info" aria-live="polite"></div>
    <div id="nlq_result_area"></div>
    <div data-panel-foot>
      <button type="button" id="nlq_csv_btn" class="ui-btn ghost hidden" hidden data-i18n="dash.nlq.csv">CSV 내려받기</button>
      <button type="button" id="nlq_interpret_btn" class="ui-btn" data-i18n="dash.nlq.interpret">해석만</button>
      <button type="button" id="nlq_run_btn" class="ui-btn primary" data-i18n="dash.nlq.run">질의 실행</button>
    </div>
  </aside>

  <!-- 화면 구성 (홈 [패널 편집] — 슬라이드 패널 `layout`, 420). 체크를 바꾸면 뒤 홈 화면에 바로 반영되는 것을 보면서 고른다 -->
  <aside data-panel="layout" id="panel_edit_box" data-title-key="dash.panel.edit_title" data-title="표시할 패널 선택" data-width="420" data-dock="none" data-panel-tab="dashboard">
    <p class="hint" data-i18n="dash.panel.edit_sub">보고 싶은 것만 켜세요. 자동 저장돼서 다음에도 그대로예요.</p>
    <h3 id="panel_edit_cards_lbl" class="layout-h" data-i18n="dash.panel.group.cards">요약 카드</h3>
    <div id="panel_edit_cards" class="ui-checks" role="group" aria-labelledby="panel_edit_cards_lbl"></div>
    <h3 id="panel_edit_sections_lbl" class="layout-h" data-i18n="dash.panel.group.sections">패널</h3>
    <div id="panel_edit_sections" class="ui-checks" role="group" aria-labelledby="panel_edit_sections_lbl"></div>
    <p class="hint" data-i18n="dash.panel.resize_hint">패널 오른쪽-아래 모서리를 드래그해 크기를 조절할 수 있어요 (브라우저에 저장)</p>
    <div data-panel-foot>
      <button id="panel_layout_reset" type="button" class="ui-btn ghost" data-i18n="dash.panel.reset_layout">크기 초기화</button>
      <button type="button" class="ui-btn primary" data-panel-close data-i18n="dash.panel.done">완료</button>
    </div>
  </aside>

  <!-- 도움말 서랍 — 탭마다 <template data-help> (screens/help.py). 독에 [도움말]이 생긴다 -->
__HELP_TEMPLATES__
  <!-- ── 하단 탭 바 (모바일 전용) — 왼쪽 메뉴와 같은 순서 · 아이콘 (_shell.bottom_nav_html) ── -->
  __BOTTOM_NAV__

  <script>
    window.__MORI__ = {
      defaultPreferences: __USER_DASHBOARD_PREFS_JSON__,
      cardLabels: __CARD_LABELS_JSON__,
      sectionLabels: __SECTION_LABELS_JSON__,
      nlqGuideExamples: __NLQ_GUIDE_EXAMPLES__,
      guideLabels: __GUIDE_LABELS_JSON__,
      fleetUrl: "__FLEET_UI_URL__",
      zabbixUrl: "__ZABBIX_UI_URL__",
      wazuhUrl: "__WAZUH_UI_URL__",
      grafanaUrl: "__GRAFANA_UI_URL__"
    };
  </script>
  __UI_KIT__
  <!-- i18n 런타임은 페이지 스크립트보다 먼저 — window.t · window.lang 을 모듈 맨 위에서 바로 쓴다 (applyI18n 은 DOMContentLoaded 까지 미룸) -->
  __I18N_SCRIPT__
  <script src="/static/js/theme.js"></script>
  <script src="/static/js/ui-kit.js"></script>
  <script src="/static/js/overview.js"></script>
  <script src="/static/js/markdown.js"></script>
  <script src="/static/js/dashboard.js"></script>
  <script src="/static/js/shell.js"></script>

</body>
</html>"""
    return with_asset_versions(
        html.replace("__TAB_DASHBOARD__", _TAB_DASHBOARD_HTML)
        .replace("__THEME__", normalize_theme(theme))
        .replace("__THEME_PICKER__", theme_picker_html(theme))
        .replace("__NLQ_CHEVRON__", icon_svg("nav_chevron-down"))
        .replace("__UI_KIT__", cached_ui_kit_script_tag())
        .replace("__SHELL_SIDE__", sidebar_html("ui", show_admin=show_admin, show_accounts=show_accounts))
        .replace("__SHELL_LEAD__", topbar_lead_html("dash.tab.dashboard", "대시보드", refresh_button_html("dash.actions.refresh") + _DASH_STATUS_HTML))
        # 문서 포털 URL 이 비면(운영 미설정) 링크를 숨긴다(B15)
        .replace("__DOCS_LINK__", docs_link_html("__DOCS_PORTAL_URL__", "dash.links.docs") if docs_url else "")
        .replace("__ACCOUNT__", account_html("ui", _UI_ACCOUNT_ITEMS if docs_url else _UI_ACCOUNT_ITEMS.replace(_UI_DOCS_ITEM, ""), "__I18N_TOGGLE__"))
        .replace("__BOTTOM_NAV__", bottom_nav_html("ui"))
        .replace("__HELP_TEMPLATES__", help_templates_html())
        .replace("__TAB_TRIAGE__", _TAB_TRIAGE_HTML)
        .replace("__TAB_INCIDENTS__", _TAB_INCIDENTS_HTML)
        .replace("__TAB_ASSETS__", _TAB_ASSETS_HTML)
        .replace("__TAB_COMPLIANCE__", _TAB_COMPLIANCE_HTML)
        .replace("__TAB_ACCOUNTS__", _TAB_ACCOUNTS_HTML)
        .replace("__TAB_GUIDES__", _TAB_GUIDES_HTML)
        .replace("__DOCS_PORTAL_URL__", _html_escape(docs_url, quote=True))   # 관리자가 저장하는 값 — href 속성 자리
        .replace("__USER_DASHBOARD_PREFS_JSON__", default_preferences_json)
        .replace("__CARD_LABELS_JSON__", card_labels_json)
        .replace("__SECTION_LABELS_JSON__", section_labels_json)
        .replace("__NLQ_GUIDE_EXAMPLES__", nlq_guide_examples_json)
        .replace("__FLEET_UI_URL__", fleet_ui_url)
        .replace("__ZABBIX_UI_URL__", zabbix_ui_url)
        .replace("__WAZUH_UI_URL__", wazuh_ui_url)
        .replace("__GRAFANA_UI_URL__", grafana_ui_url)
        .replace("__GUIDE_LABELS_JSON__", guide_labels_json)
        .replace("__I18N_TOGGLE__", _i18n_toggle_html(fixed=False))
        .replace("__I18N_SCRIPT__", cached_i18n_script("dashboard"))
    )


