"""어드민 콘솔 탭 패널 HTML (P7-3) — console.py에서 분리.
#redesign-georu 4 · 7단계에서 탭마다 공용 부품(.ui-*) 마크업으로 바꿨다(옛 소스와 바이트동일하지 않다).
__PAYLOAD_JSON__·__DOCS_PORTAL_URL__ placeholder는 console.py 치환 체인에서 해소된다.
"""
_ATAB_OVERVIEW_HTML = """    <!-- ── Tab: 현황 ── #redesign-georu 7단계: 온보딩(stepper + 커넥터 표) → KPI → 표 2 · 타임라인 / Phase B: 진단은 오른쪽 패널(diag) + 독 단추 -->
    <div class="atab-panel active" id="atab_overview">
      <div id="overview_notice"></div>
      <section class="card onb" id="onboarding_card" hidden>
        <div class="row-between onb-head">
          <h2 data-i18n="onboarding.title">도입 체크리스트 (한 번 해보기)</h2>
          <span class="onb-meta"><span id="onb_progress"></span> <span id="onb_posture"></span>
            <button type="button" class="ui-btn ghost sm" id="onb_toggle" aria-expanded="true" aria-controls="onb_body" data-i18n="admin.onb.collapse">접기</button></span>
        </div>
        <!-- 접힌 동안 "다음 할 일 1개" 띠 (Phase B — 접힘은 localStorage 에 기억) -->
        <div id="onb_next" class="onb-next" hidden></div>
        <div id="onb_body">
          <div id="onb_steps"></div>
          <div id="onb_alerts"></div>
          <h3 id="onboarding_connectors_h" data-i18n="onboarding.connectors">커넥터 연결 상태</h3>
          <div id="onb_connectors"></div>
          <div id="onb_more" class="onb-more ui-folds"></div>
          <!-- 버전은 LNB 바닥 한 곳만 (LNB 점검 "버전 이중 표기") — 여기는 업데이트 안내 + 용어 도움말 -->
          <div class="onb-ver"><span id="onb_version"></span>
            <button type="button" class="ui-btn subtle sm" id="onb_gloss_btn" data-i18n="admin.onb.gloss_btn">용어 · 배지 뜻</button></div>
        </div>
      </section>
      <section class="ui-kpis" id="overview_cards" aria-label="요약" data-i18n-aria="admin.ov.kpis_aria"></section>
      <div class="stack">
        <div class="ov-cols">
          <section class="card">
            <h2 data-i18n="admin.h.latest_status">호스트 최신 상태</h2>
            <div class="subtext" data-i18n="admin.s.sub.latest_status">오프라인 · 알 수 없음 호스트가 위에 와요.</div>
            <div id="latest_status"></div>
          </section>
          <section class="card">
            <h2 data-i18n="admin.h.risk_summary">호스트별 위험 요약</h2>
            <div class="subtext" data-i18n="admin.s.sub.risk_summary">24시간 경보와 누적 취약점 기준 상위 호스트예요.</div>
            <div id="risk_summary"></div>
          </section>
        </div>
        <section class="card">
          <h2 data-i18n="admin.h.recent_activity">최근 활동</h2>
          <div class="subtext" data-i18n="admin.s.sub.recent_activity">최근 경보 · 관측 · Fleet 질의 결과를 시간순으로 보여 줘요.</div>
          <div id="recent_activity"></div>
        </section>
        <div class="ov-foot">
          <span class="status-line" id="dashboard_status" aria-live="polite"></span>
          <button type="button" class="ui-btn sm" data-panel-open="diag" id="ov_diag_open"><span class="ov-diag-ic" aria-hidden="true"></span><span data-i18n="admin.diag.open">시스템 진단 · 수집기 상태</span></button>
        </div>
      </div>
      <!-- 시스템 진단 — 오른쪽 패널(Phase B). ui-kit 이 div 로 바꿔 body 아래로 옮긴다(id · 안쪽 id 유지). 수집기 이상이면 독 단추에 점(mark) -->
      <aside data-panel="diag" id="ov_diag" class="ov-diag" data-panel-tab="overview" data-width="62%"
             data-title-key="admin.h.diagnostics" data-title="시스템 진단 · 데이터 현황 · 수집기 상태"
             data-dock-label-key="admin.diag.dock" data-dock-label="진단" data-dock-icon="status_activity">
        <div class="ov-diag-body">
          <section>
            <h3 data-i18n="admin.h.phase2_health">데이터 현황</h3>
            <div class="subtext" data-i18n="admin.s.sub.phase2_health">통제 점검 · 미조치 · 인시던트가 지금 몇 건 들어와 있는지 보여 줘요. 점검이 0건이면 시드나 스키마를 확인하세요.</div>
            <div id="phase2_health"></div>
          </section>
          <section>
            <div class="row-between">
              <h3 data-i18n="admin.h.collector_health">수집기 상태</h3>
              <button id="admin_reload_freshness" type="button" class="ui-btn ghost sm" data-i18n="admin.s.btn.refresh">새로고침</button>
            </div>
            <div class="subtext" data-i18n="admin.s.sub.collector_health">수집기마다 마지막 성공 시각과 기준(SLA) 대비 지연을 보여 줘요. 기준을 넘으면 "오래됨"이 붙어요.</div>
            <div id="admin_source_freshness"></div>
          </section>
        </div>
        <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
      </aside>
    </div>

"""

_ATAB_REMEDIATION_HTML = """    <!-- ── Tab: Remediation (vuln_actions + action_plans) ────────────────── -->
    <!-- #redesign-georu 4단계 — /assets 한 번으로 두 표. KPI 를 눌러 거른다(심각도 select 없음). -->
    <div class="atab-panel" id="atab_remediation">
      <div class="stack">
        <section class="card">
          <h2 data-i18n="admin.h.trivy_remediation">Trivy 취약점 조치 상태</h2>
          <div class="subtext" data-i18n-html="admin.s.sub.trivy">Critical / High 취약점의 조치 계획 · 예외 현황이에요(읽기 전용). 편집은 <a href="/ui#assets">사용자 대시보드 › 자산 현황 › 취약점 카드</a>에서 해요.</div>
          <div class="ui-kpis" id="admin_rem_kpis"></div>
          <div class="ui-toolbar">
            <label class="search grow"><span id="rem_search_icon" aria-hidden="true"></span>
              <span class="ui-sr-only" data-i18n="ui.search">검색</span>
              <input id="rem_search" type="search" placeholder="호스트 · CVE · 패키지 검색" data-i18n-placeholder="admin.rem.search_ph" /></label>
            <span class="count" id="rem_count" aria-live="polite"></span>
            <button id="admin_reload_vulns" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.refresh">새로고침</button>
            <a href="/trivy/vulnerabilities?format=csv&amp;severity=critical" class="ui-btn" id="rem_csv" data-i18n="admin.s.btn.critical_csv">Critical CSV</a>
          </div>
          <div id="admin_vuln_actions"></div>
        </section>
        <section class="card">
          <h2 data-i18n="admin.h.action_plans">호스트별 조치 계획</h2>
          <div class="subtext" data-i18n="admin.s.sub.action_plans">호스트마다 등록한 조치 계획과 목표일이에요.</div>
          <div id="admin_action_plans"></div>
        </section>
      </div>
    </div>

"""

_ATAB_ASSETS_HTML = """    <!-- ── Tab: 자산 관리 ────────────────────────────────────────────────── -->
    <!-- #redesign-georu 4단계 — 공용 표 + 정적 <dialog> 폼(인시던트 생성 모달과 같은 방식) -->
    <div class="atab-panel" id="atab_assets">
      <section class="card">
        <h2 data-i18n="admin.h.asset_owners">자산 담당자 관리</h2>
        <div class="subtext" data-i18n="admin.s.sub.asset_owners">서버·PC 자산의 담당자와 팀을 등록합니다. 호스트명과 정확히 일치해야 합니다.</div>
        <div id="scope_cov_box"></div>
        <div class="ui-toolbar">
          <label class="search grow"><span id="own_search_icon" aria-hidden="true"></span>
            <span class="ui-sr-only" data-i18n="ui.search">검색</span>
            <input id="own_search" type="search" placeholder="호스트 · 담당자 · 팀 검색" data-i18n-placeholder="admin.own.search_ph" /></label>
          <span class="count" id="own_count" aria-live="polite"></span>
          <button id="reload_owners" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.reload_list">목록 새로고침</button>
          <button id="own_new_btn" type="button" class="ui-btn primary" data-i18n="admin.own.new_btn">+ 새 자산</button>
        </div>
        <div id="own_notice"></div>
        <div id="owners_list"></div>
      </section>
    </div>

    <!-- 자산 등록 · 수정 모달 (atab_assets 밖 — 인시던트 모달과 같은 자리) -->
    <dialog id="owner_edit_modal" class="ui-modal" aria-labelledby="owner_form_title">
      <div class="m-head">
        <h2 id="owner_form_title" data-i18n="admin.dyn.new_asset">새 자산 등록</h2>
        <button type="button" class="x" id="owner_modal_x" aria-label="닫기" data-i18n-aria="ui.close" data-i18n-title="ui.close" title="닫기"></button>
      </div>
      <div class="m-body">
        <div class="m-cols">
          <div class="field"><label for="own_hostname" data-i18n="admin.s.lbl.hostname">호스트명</label><input id="own_hostname" placeholder="예: db-prod-01" data-i18n-placeholder="admin.s.ph.hostname" /></div>
          <div class="field"><label for="own_owner" data-i18n="admin.s.lbl.owner">담당자</label><input id="own_owner" placeholder="예: 홍길동" data-i18n-placeholder="admin.s.ph.owner" /></div>
          <div class="field"><label for="own_email" data-i18n="admin.s.lbl.email">이메일</label><input id="own_email" type="email" placeholder="예: hong@company.com" data-i18n-placeholder="admin.s.ph.email" /></div>
          <div class="field"><label for="own_team" data-i18n="admin.s.lbl.team">팀</label><input id="own_team" placeholder="예: 인프라팀" data-i18n-placeholder="admin.s.ph.team" /></div>
          <div class="field"><label for="own_category" data-i18n="admin.s.lbl.category">분류 (카테고리)</label><input id="own_category" placeholder="예: DB서버, 웹서버, AP서버" data-i18n-placeholder="admin.s.ph.category" /></div>
          <div class="field"><label for="own_importance" data-i18n="admin.s.lbl.importance">중요도</label><select id="own_importance"><option value="" data-i18n="admin.s.opt.auto">자동 (기본)</option><option value="상" data-i18n="admin.s.opt.high">상</option><option value="중" data-i18n="admin.s.opt.mid">중</option><option value="하" data-i18n="admin.s.opt.low">하</option></select></div>
        </div>
        <div id="owner_status" aria-live="polite"></div>
      </div>
      <div class="m-foot">
        <button id="cancel_edit_owner" type="button" class="ui-btn ghost" data-i18n="admin.dyn.cancel">취소</button>
        <button id="add_owner" type="button" class="ui-btn primary" data-i18n="admin.own.btn_add">등록</button>
      </div>
    </dialog>

"""

_ATAB_SETTINGS_HTML = """    <!-- ── Tab: 설정 ── #redesign-georu 7단계: 하위 탭 4개(.ui-tabs) — 대시보드 기본값 · 알림 연동 · 가이드 편집 · 개발 도구 -->
    <div class="atab-panel" id="atab_settings">
      <div class="ui-tabs" id="set_tabs" role="tablist" aria-label="설정" data-i18n-aria="admin.tab.settings">
        <button type="button" role="tab" id="set_tab_prefs" aria-controls="set_panel_prefs" aria-selected="true" data-set-tab="prefs" data-i18n="admin.set.tab.prefs">대시보드 기본값</button>
        <button type="button" role="tab" id="set_tab_notify" aria-controls="set_panel_notify" aria-selected="false" tabindex="-1" data-set-tab="notify" data-i18n="admin.set.tab.notify">알림 연동</button>
        <button type="button" role="tab" id="set_tab_guides" aria-controls="set_panel_guides" aria-selected="false" tabindex="-1" data-set-tab="guides" data-i18n="admin.set.tab.guides">가이드 편집</button>
        <button type="button" role="tab" id="set_tab_dev" aria-controls="set_panel_dev" aria-selected="false" tabindex="-1" data-set-tab="dev" data-i18n="admin.set.tab.dev">개발 도구</button>
      </div>

      <!-- (1) 대시보드 기본값 — /admin/dashboard/preferences (서버 메모리) -->
      <section class="card subpanel" id="set_panel_prefs" role="tabpanel" aria-labelledby="set_tab_prefs">
        <h2 data-i18n="admin.h.dashboard_prefs">사용자 대시보드 설정</h2>
        <div class="subtext" data-i18n-html="admin.s.sub.dashboard_prefs"><code>/ui</code> 에서 사용자에게 보이는 카드와 섹션의 기본값이에요.</div>
        <div id="set_prefs_note"></div>
        <div class="field"><label for="docs_portal_url" data-i18n="admin.s.lbl.docs_url">문서 / 포털 URL</label><input id="docs_portal_url" type="url" value="__DOCS_PORTAL_URL__" /></div>
        <fieldset class="set-group"><legend data-i18n="admin.s.lbl.user_cards">사용자 요약 카드</legend><div id="user_dashboard_cards"></div></fieldset>
        <fieldset class="set-group"><legend data-i18n="admin.s.lbl.user_sections">사용자 섹션</legend><div id="user_dashboard_sections"></div></fieldset>
        <fieldset class="set-group"><legend data-i18n="admin.s.lbl.asset_columns">자빅스 자산 테이블 컬럼 표시</legend><div id="user_dashboard_asset_columns"></div></fieldset>
        <fieldset class="set-group"><legend data-i18n="admin.s.lbl.guide_tabs">가이드 탭 노출 설정</legend><div id="user_dashboard_guides"></div></fieldset>
        <div class="set-foot">
          <span id="set_prefs_dirty" class="acc-dirty" aria-live="polite"></span>
          <a href="/ui" class="ui-btn ghost" data-i18n="admin.s.btn.open_user_ui">사용자 화면 열기</a>
          <button id="save_dashboard_preferences" type="button" class="ui-btn primary" data-i18n="admin.s.btn.save">저장</button>
        </div>
        <div id="dashboard_preferences_status" aria-live="polite"></div>
      </section>

      <!-- (2) 알림 연동 — Webhook 목록(공용 표 · 주소 가림) + 추가 -->
      <section class="card subpanel" id="set_panel_notify" role="tabpanel" aria-labelledby="set_tab_notify" hidden>
        <h2 data-i18n="admin.h.slack">Slack Webhook 관리</h2>
        <div class="subtext" data-i18n="admin.s.sub.slack">Critical 경보 발생 시 자동으로 알림을 전송할 Slack Incoming Webhook을 등록합니다.</div>
        <div class="set-grid wh-form">
          <div class="field"><label for="wh_name" data-i18n="admin.s.lbl.channel_name">채널 이름 (식별용)</label>
            <input id="wh_name" placeholder="예: #soc-alerts" data-i18n-placeholder="admin.s.ph.channel" /></div>
          <div class="field"><label for="wh_url" data-i18n="admin.set.wh.url_label">Webhook 주소</label>
            <input id="wh_url" type="url" placeholder="https://hooks.slack.com/services/..." /></div>
        </div>
        <div class="set-foot wh-foot">
          <button id="reload_webhooks" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.refresh">새로고침</button>
          <button id="add_webhook" type="button" class="ui-btn primary" data-i18n="admin.s.btn.add">추가</button>
        </div>
        <div id="webhook_status" aria-live="polite"></div>
        <div id="webhooks_list"></div>
      </section>

      <!-- (3) 가이드 편집 — 선택 목록은 JS 가 userDashboardGuideLabels(8종)로 채운다(B8), 늘 한국어 원문을 고친다(B7) -->
      <section class="card subpanel" id="set_panel_guides" role="tabpanel" aria-labelledby="set_tab_guides" hidden>
        <h2 data-i18n="admin.h.guides_editor">가이드 &amp; 메뉴얼 편집</h2>
        <div class="subtext" data-i18n="admin.s.sub.guides_editor">사용자 UI에 표시되는 가이드 내용을 수정합니다. 마크다운 형식을 지원합니다.</div>
        <div id="guide_lang_note"></div>
        <div class="set-grid">
          <div class="field"><label for="guide_edit_select" data-i18n="admin.s.lbl.guide_select">가이드 선택</label><select id="guide_edit_select"></select></div>
          <div class="field"><label for="guide_edit_title" data-i18n="admin.s.lbl.title">제목</label><input id="guide_edit_title" placeholder="가이드 제목" data-i18n-placeholder="admin.s.ph.guide_title" /></div>
        </div>
        <div class="field"><label for="guide_edit_content" data-i18n="admin.s.lbl.content_md">내용 (마크다운)</label><textarea id="guide_edit_content" class="set-md" spellcheck="false"></textarea></div>
        <div class="set-foot">
          <button type="button" class="ui-btn ghost" data-panel-open="preview" id="guide_preview_open" data-i18n="admin.set.guide.preview_btn">미리보기</button>
          <button id="guide_edit_load" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.load">불러오기</button>
          <button id="guide_edit_save" type="button" class="ui-btn primary" data-i18n="admin.s.btn.save">저장</button>
        </div>
        <div id="guide_edit_status" aria-live="polite"></div>
        <!-- 마크다운 미리보기 — 오른쪽 패널(Phase B). 사용자 가이드 화면과 같은 렌더러(MoriMarkdown) · .ui-prose -->
        <aside data-panel="preview" id="guide_preview_panel" data-panel-tab="settings" data-width="50%" data-dock="none"
               data-title-key="admin.set.guide.preview_title" data-title="미리보기">
          <p class="hint" data-i18n="admin.set.guide.preview_hint">저장하기 전 모습이에요. 고치는 동안 바로 바뀌어요.</p>
          <article id="guide_preview" class="ui-prose"></article>
          <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
        </aside>
      </section>

      <!-- (4) 개발 도구 — 자연어 / 구조화 질의 시험 (관리자용) -->
      <section class="card subpanel" id="set_panel_dev" role="tabpanel" aria-labelledby="set_tab_dev" hidden>
        <h2 data-i18n="admin.set.tab.dev">개발 도구</h2>   <!-- axe heading-order — 소제목(h3) 앞에 구획 제목 -->
        <div class="subtext" data-i18n-html="admin.s.sub.devtools">관리자가 직접 백엔드 질의를 시험하기 위한 도구입니다. 일반 사용자 화면은 <a href="/ui">/ui</a> 를 참고하세요.</div>
        <h3 class="set-h" data-i18n="admin.h.quick_actions">빠른 질의</h3>
        <div class="set-btns" id="quick_queries"></div>
        <h3 class="set-h" data-i18n="admin.h.nlq">자연어 질의</h3>
        <div class="subtext"><span data-i18n="admin.s.sub.nlq">자연스럽게 질문하면 의도를 해석해 실행합니다.</span> <a href="#" id="query_guide_link" data-i18n="admin.s.link.query_guide">질의 가이드</a></div>
        <div class="field">
          <label for="nlp_text" data-i18n="admin.s.lbl.question">질문</label>
          <textarea id="nlp_text" data-i18n="admin.s.nlq_default">오프라인 호스트 보여줘</textarea>
        </div>
        <div class="set-btns" id="guide_examples"></div>
        <div class="set-foot tool">
          <button id="interpret" type="button" class="ui-btn" data-i18n="admin.set.dev.btn.interpret">해석만</button>
          <button id="run" type="button" class="ui-btn primary" data-i18n="admin.set.dev.btn.run">질의 실행</button>
          <button id="download_csv" type="button" class="ui-btn ghost" data-i18n="admin.set.dev.btn.csv">CSV 내려받기</button>
        </div>
        <div id="interpretation_hint"></div>
        <div class="status-line" id="query_status" aria-live="polite"></div>
        <h3 class="set-h" data-i18n="admin.h.query_builder">구조화 질의</h3>
        <div class="set-grid">
          <div class="field"><label for="intent" data-i18n="admin.set.dev.lbl.intent">의도(intent)</label><select id="intent"></select></div>
          <div class="field"><label for="time_range">time_range</label><input id="time_range" value="24h" /></div>
          <div class="field"><label for="host_id">host_id</label><input id="host_id" placeholder="예: host-1" data-i18n-placeholder="admin.s.ph.host_id" /></div>
          <div class="field"><label for="hostname">hostname</label><input id="hostname" placeholder="예: mbp-01" data-i18n-placeholder="admin.s.ph.dev_hostname" /></div>
          <div class="field"><label for="severity">severity</label><input id="severity" placeholder="예: high,critical" data-i18n-placeholder="admin.s.ph.severity" /></div>
          <div class="field"><label for="source">source</label><input id="source" placeholder="예: wazuh" data-i18n-placeholder="admin.s.ph.source" /></div>
        </div>
        <div class="field"><label for="filters">filters (JSON)</label><textarea id="filters" spellcheck="false">{}</textarea></div>
        <div class="set-foot tool">
          <button id="reset" type="button" class="ui-btn ghost" data-i18n="admin.set.dev.btn.reset">초기화</button>
          <button id="copy_payload" type="button" class="ui-btn ghost" data-i18n="admin.set.dev.btn.copy">요청 복사</button>
        </div>
        <div class="set-foot tool">
          <button type="button" class="ui-btn" data-panel-open="request" id="dev_request_open" data-i18n="admin.set.dev.btn.request_panel">요청 · 응답 보기</button>
        </div>
        <!-- 요청 본문 · 응답 — 오른쪽 패널(Phase B). 질의를 실행하면 열린다. id 그대로 -->
        <aside data-panel="request" id="dev_request_panel" data-panel-tab="settings" data-width="560" data-dock="none"
               data-title-key="admin.h.request_response" data-title="요청 / 응답">
          <div class="field"><label for="payload" data-i18n="admin.set.dev.lbl.request">요청 본문</label><textarea id="payload" spellcheck="false">__PAYLOAD_JSON__</textarea></div>
          <div class="field"><span class="set-lbl" data-i18n="admin.set.dev.lbl.response">응답</span><div id="result" class="query-result-area"><span class="result-placeholder" data-i18n="admin.dyn.not_run_yet">아직 실행 전입니다.</span></div></div>
          <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
        </aside>
      </section>
    </div>

"""

_ATAB_ACCESS_HTML = """    <!-- ── Tab: 권한 관리 ── #redesign-georu 7단계: 하위 탭 4개. 저장은 전부 "바뀐 것 확인 → 저장"(잠김 방지, 명세 §3-8) -->
    <div class="atab-panel" id="atab_access">
      <div class="ui-tabs" id="acc_tabs" role="tablist" aria-label="권한 관리" data-i18n-aria="admin.tab.access">
        <button type="button" role="tab" id="acc_tab_signup" aria-controls="acc_panel_signup" aria-selected="true" data-acc-tab="signup"><span data-i18n="admin.acc.tab.signup">가입 요청</span> <span class="cnt" id="acc_signup_cnt" hidden></span></button>
        <button type="button" role="tab" id="acc_tab_users" aria-controls="acc_panel_users" aria-selected="false" tabindex="-1" data-acc-tab="users" data-i18n="admin.acc.tab.users">사용자 (LDAP)</button>
        <button type="button" role="tab" id="acc_tab_tabs" aria-controls="acc_panel_tabs" aria-selected="false" tabindex="-1" data-acc-tab="tabs" data-i18n="admin.acc.tab.tabs">탭 권한</button>
        <button type="button" role="tab" id="acc_tab_policy" aria-controls="acc_panel_policy" aria-selected="false" tabindex="-1" data-acc-tab="policy" data-i18n="admin.acc.tab.policy">계정 정책</button>
      </div>

      <!-- (1) 가입 요청 — 행 버튼은 목록 위임(data-su), 승인 · 결과는 MoriUI.modal (S1 · S2b) -->
      <section class="card subpanel" id="acc_panel_signup" role="tabpanel" aria-labelledby="acc_tab_signup">
        <div class="row-between"><h2 data-i18n="admin.h.signup_requests">가입 요청 관리</h2>
          <button id="reload_signup_requests" type="button" class="ui-btn ghost sm" data-i18n="admin.s.btn.refresh">새로고침</button></div>
        <div class="subtext" data-i18n="admin.s.sub.signup_requests">사용자가 제출한 가입 요청 목록입니다. 역할·초기 비밀번호를 정해 승인하면 계정이 자동 생성됩니다(LDAP 활성 시 디렉터리, 아니면 로컬). 초기 비밀번호는 1회 표시됩니다.</div>
        <div id="signup_requests_status" aria-live="polite"></div>
        <div id="signup_requests_list"></div>
      </section>

      <!-- (2) LDAP 사용자 — admin 전용(B12: admin 이 아니면 탭 · 패널 hidden, 로더도 안 부름) -->
      <section class="card subpanel" id="acc_panel_users" role="tabpanel" aria-labelledby="acc_tab_users" hidden>
        <div class="acc-title"><h2 data-i18n="admin.h.ldap">LDAP 사용자 관리</h2><span id="ldap_status_badge"></span></div>
        <div class="subtext" data-i18n="admin.s.sub.ldap">디렉터리에 사용자를 직접 추가·삭제하고 비밀번호·역할을 바꿉니다. 여기서 만든 계정은 같은 LDAP을 보는 Grafana/Zabbix/Fleet 에서도 로그인됩니다. (LDAP 비활성 시 .env의 MORI_LDAP_ENABLED=true 필요)</div>
        <div class="ui-toolbar" id="ldap_add_form" hidden>
          <label class="search grow"><span id="ldap_search_icon" aria-hidden="true"></span><span class="ui-sr-only" data-i18n="ui.search">검색</span>
            <input id="ldap_search" type="search" placeholder="아이디 · 이름 · 메일 검색" data-i18n-placeholder="admin.acc.ldap.search_ph" /></label>
          <span class="count" id="ldap_count" aria-live="polite"></span>
          <button id="reload_ldap_users" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.refresh">새로고침</button>
          <button id="ldap_new_btn" type="button" class="ui-btn primary" data-i18n="admin.s.btn.ldap_add">+ 추가</button>
        </div>
        <div id="ldap_users_status" aria-live="polite"></div>
        <div id="ldap_users_list"></div>
      </section>

      <!-- (3) 탭 권한 — 역할 × 탭 행렬(admin 행 잠금) + 사용자별 탭(편집 모달) -->
      <section class="card subpanel" id="acc_panel_tabs" role="tabpanel" aria-labelledby="acc_tab_tabs" hidden>
        <h2 data-i18n="admin.h.role_perms">역할별 탭 권한 관리</h2>
        <div class="subtext" data-i18n="admin.s.sub.role_perms">각 계정 역할에서 보이는 사용자 대시보드 탭을 정합니다. 저장하면 다음에 화면을 열 때부터 적용됩니다. admin 은 항상 전체 탭을 봅니다.</div>
        <div id="roleperm_list"></div>
        <div class="acc-foot">
          <div id="roleperm_dirty" class="acc-dirty" aria-live="polite"></div>
          <button id="reload_roleperm" type="button" class="ui-btn ghost" disabled data-i18n="admin.acc.revert">되돌리기</button>
          <button id="save_roleperm" type="button" class="ui-btn primary" disabled data-i18n="admin.s.btn.save">저장</button>
        </div>
        <div id="roleperm_status" aria-live="polite"></div>
        <hr class="acc-sep" />
        <div class="row-between"><h2 data-i18n="admin.h.user_tabs">유저별 대시보드 탭 관리</h2>
          <button id="reload_usertab" type="button" class="ui-btn ghost sm" data-i18n="admin.s.btn.refresh">새로고침</button></div>
        <div class="subtext"><span data-i18n="admin.s.sub.user_tabs">개별 유저에게 역할 기본값과 다른 탭을 지정합니다. 유저별 설정이 있으면 역할 기본값보다 우선 적용됩니다.</span> <span data-i18n="admin.acc.ut.scope_note">로컬 계정과 지금 로그인한 사용자만 보여요.</span></div>
        <div id="usertab_status" aria-live="polite"></div>
        <div id="usertab_list"></div>
      </section>

      <!-- (4) 계정 정책 — admin 전용(B12). 열람 역할 · 계정 수집 — Phase B: 카드 둘(저장이 어느 절 것인지 분명하게), [되돌리기] · [저장] 은 같은 조건(바뀐 것이 있을 때만)으로 켜짐 -->
      <div class="subpanel acc-cards" id="acc_panel_policy" role="tabpanel" aria-labelledby="acc_tab_policy" hidden>
        <section class="card">
          <h2 data-i18n="admin.h.acct_roles">계정 거버넌스 열람 역할</h2>
          <div class="subtext" data-i18n="admin.s.sub.acct_roles">계정 탭·호스트 상세 계정 섹션·/accounts API를 볼 수 있는 역할을 지정합니다. admin은 항상 포함됩니다. 저장 후 다음 로그인부터 적용됩니다.</div>
          <div id="acctrole_list" class="ui-checks"></div>
          <div class="acc-foot">
            <button id="reload_acctrole" type="button" class="ui-btn ghost" disabled data-i18n="admin.acc.revert">되돌리기</button>
            <button id="save_acctrole" type="button" class="ui-btn primary" disabled data-i18n="admin.s.btn.save">저장</button>
          </div>
          <div id="acctrole_status" aria-live="polite"></div>
        </section>
        <section class="card">
          <h2 data-i18n="admin.h.acct_collect">계정 수집</h2>
          <div class="subtext" data-i18n="admin.s.sub.acct_collect">서버·PC의 로컬 계정 인벤토리를 수집할지 정합니다. 민감정보라 끄면 MORI가 계정 데이터를 아예 받지 않습니다(/ingest/accounts 403). 기본 수집 경로는 Fleet(osquery)이며, Fleet이 없는 호스트는 스크립트로 push합니다.</div>
          <div class="acc-collect">
            <label class="ui-check"><input type="checkbox" id="acctcol_enabled" /><span data-i18n="admin.s.lbl.acct_collect_on">계정 수집 사용</span></label>
            <div class="acc-src"><span class="set-lbl" id="acctcol_source_lbl" data-i18n="admin.s.lbl.acct_collect_src">수집 경로</span>
              <!-- 옛 <select> → 세그먼트(.ui-seg). 값은 고른 단추의 data-value (console.js _acctColSrc) -->
              <div class="ui-seg" id="acctcol_source" role="group" aria-labelledby="acctcol_source_lbl">
                <button type="button" data-value="fleet" aria-pressed="true" data-i18n="admin.s.opt.acct_src_fleet">Fleet (osquery) — 기본</button>
                <button type="button" data-value="script" aria-pressed="false" data-i18n="admin.s.opt.acct_src_script">스크립트 push (Fleet 없는 호스트)</button>
              </div></div>
          </div>
          <div id="acctcol_hint" hidden>
            <div id="acctcol_hint_text"><p class="hint" data-i18n="admin.s.acct_collect_script_hint">Fleet이 없는 서버에서는 아래 스크립트를 실행하면 로컬 계정이 수집됩니다(cron 등록 포함). 토큰은 서버의 환경변수로 넘기세요 — 화면에 노출하지 않습니다.</p></div>
            <pre id="acctcol_cmd" class="ui-code"></pre>
          </div>
          <div class="acc-foot">
            <button id="reload_acctcol" type="button" class="ui-btn ghost" disabled data-i18n="admin.acc.revert">되돌리기</button>
            <button id="save_acctcol" type="button" class="ui-btn primary" disabled data-i18n="admin.s.btn.save">저장</button>
          </div>
          <div id="acctcol_status" aria-live="polite"></div>
        </section>
      </div>
    </div>

    <!-- LDAP 사용자 추가 모달 (atab_access 밖 — 자산 모달과 같은 자리). 역할 옵션은 JS 가 /admin/ldap/status.roles 로 채운다 -->
    <dialog id="ldap_add_modal" class="ui-modal" aria-labelledby="ldap_add_title">
      <div class="m-head"><h2 id="ldap_add_title" data-i18n="admin.acc.ldap.add_title">LDAP 사용자 추가</h2>
        <button type="button" class="x" id="ldap_add_x" aria-label="닫기" data-i18n-aria="ui.close" data-i18n-title="ui.close" title="닫기"></button></div>
      <div class="m-body">
        <div class="m-cols">
          <div class="field"><label for="ldap_new_uid" data-i18n="admin.acc.ldap.uid">아이디 (uid)</label><input id="ldap_new_uid" autocomplete="off" /></div>
          <div class="field"><label for="ldap_new_cn" data-i18n="admin.acc.ldap.cn">이름 (cn)</label><input id="ldap_new_cn" autocomplete="off" /></div>
          <div class="field"><label for="ldap_new_mail" data-i18n="admin.s.lbl.email">이메일</label><input id="ldap_new_mail" type="email" autocomplete="off" /></div>
          <div class="field"><label for="ldap_new_role" data-i18n="admin.dyn.ldap.role">MORI 역할</label><select id="ldap_new_role"></select></div>
        </div>
        <div class="field"><label for="ldap_new_pw" data-i18n="admin.dyn.signup.initpw">초기 비밀번호</label><input id="ldap_new_pw" type="password" autocomplete="new-password" /></div>
        <div id="ldap_add_status" aria-live="polite"></div>
      </div>
      <div class="m-foot">
        <button id="ldap_add_cancel" type="button" class="ui-btn ghost" data-i18n="ui.cancel">취소</button>
        <button id="ldap_add_submit" type="button" class="ui-btn primary" data-i18n="admin.s.btn.ldap_add">+ 추가</button>
      </div>
    </dialog>

"""

_ATAB_LOGS_HTML = """    <!-- ── Tab: Audit·Logs (자산 변경 이력 + 사용자 행동 로그 통합) ─── -->
    <!-- #redesign-georu 4단계 — 공용 툴바 + 공용 표(행을 누르면 상세 모달) -->
    <div class="atab-panel" id="atab_logs">
      <div class="stack">
        <section class="card">
          <h2 data-i18n="admin.h.unified_log">통합 이력 로그</h2>
          <div class="subtext" data-i18n="admin.s.sub.unified_log">로그인·자산·취약점·트리아지·인시던트·증적·계정·통제 등 모든 변경 이력을 한곳에서 검색합니다.</div>
          <div class="ui-toolbar">
            <label class="search grow"><span id="ulog_search_icon" aria-hidden="true"></span>
              <span class="ui-sr-only" data-i18n="ui.search">검색</span>
              <input id="ulog_q" type="search" placeholder="행위자·대상·내용 검색" data-i18n-placeholder="admin.s.ph.ulog_q" /></label>
            <span class="count" id="ulog_status" aria-live="polite"></span>
            <label for="ulog_category" class="ui-sr-only" data-i18n="admin.dyn.col.category">분류</label>
            <select id="ulog_category">
              <option value="" data-i18n="admin.s.opt.all_cat">전체 분류</option>
              <option value="login" data-i18n="admin.s.opt.cat_login">로그인</option>
              <option value="action" data-i18n="admin.s.opt.cat_action">사용자 행동</option>
              <option value="asset" data-i18n="admin.s.opt.cat_asset">자산 변경</option>
              <option value="vuln" data-i18n="admin.s.opt.cat_vuln">취약점 조치</option>
              <option value="triage" data-i18n="admin.s.opt.cat_triage">트리아지</option>
              <option value="incident" data-i18n="admin.s.opt.cat_incident">인시던트</option>
              <option value="evidence" data-i18n="admin.s.opt.cat_evidence">증적</option>
              <option value="account" data-i18n="admin.s.opt.cat_account">계정 승인</option>
              <option value="control_evidence" data-i18n="admin.s.opt.cat_control_evidence">통제 증적</option>
            </select>
            <!-- 기간 — 공용 .ui-range 한 패턴 (대시보드 '탐지일: ~' 와 같음). 이름표는 낭독 글자 + 보이는 '기간' -->
            <div class="ui-range" role="group" aria-label="기간" data-i18n-aria="admin.log.period">
              <span class="r-lbl" aria-hidden="true" data-i18n="admin.log.period">기간</span>
              <span class="r-fields"><input id="ulog_from" type="date" aria-label="시작일" data-i18n-aria="admin.s.ph.ulog_from" /><span class="r-sep" aria-hidden="true">~</span><input id="ulog_to" type="date" aria-label="종료일" data-i18n-aria="admin.s.ph.ulog_to" /></span>
            </div>
            <button id="ulog_reload" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.refresh">새로고침</button>
          </div>
          <div id="ulog_chain"></div>
          <div id="ulog_notice"></div>
          <div id="ulog_list"></div>
        </section>
      </div>
      <!-- 이력 상세 — 오른쪽 패널(Phase B, 후보 "상"). 행을 누르면 열리고 ↑/↓ · 이전/다음으로 목록을 차례로(쪽 끝에서는 다음 쪽) -->
      <aside data-panel="log" id="ulog_panel" data-panel-tab="logs" data-width="560" data-dock="none"
             data-title-key="admin.log.detail_title" data-title="이력 상세">
        <div id="ulog_detail"></div>
        <div data-panel-foot><button type="button" class="ui-btn" data-panel-close data-i18n="ui.close">닫기</button></div>
      </aside>
    </div>
"""

ADMIN_TABS_HTML = _ATAB_OVERVIEW_HTML + _ATAB_REMEDIATION_HTML + _ATAB_ASSETS_HTML + _ATAB_SETTINGS_HTML + _ATAB_ACCESS_HTML + _ATAB_LOGS_HTML
