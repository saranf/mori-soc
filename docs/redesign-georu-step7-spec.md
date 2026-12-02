# georu 개편 7단계 구현 명세 — 콘솔 현황 · 설정 · 권한 관리

> 작성 2026-11-28 · 브랜치 `feature/design-system` · 상위: [redesign-georu-plan.md](redesign-georu-plan.md) "다음 계획" #7, [redesign-georu-pages.md](redesign-georu-pages.md) §1-B · §3-1 · §3-4 · §3-6 · §3-7 · §6 · §7 · §8
> 형식 기준: [redesign-georu-step4-spec.md](redesign-georu-step4-spec.md) · [redesign-georu-step6-spec.md](redesign-georu-step6-spec.md)
> 줄 번호는 **작성 시점 작업 트리** 기준이다(console.js 2,310줄 · console_tabs.py 378줄 · console.py 147줄). console.js · console_tabs.py 는 지금 다른 작업이 없어 안정적이지만, dashboard.js · ui-kit.js · components.css · `_ui_kit.py` 는 6단계가 고치는 중이다. **함수 이름으로 다시 찾을 것.**
> 경로 줄임: `js/` = `src/mori_soc/api/static/js/`, `css/` = `…/static/css/`, `tpl/` = `src/mori_soc/api/templates/`, `kit` = `src/mori_soc/api/_ui_kit.py`, `routes/` = `src/mori_soc/api/routes/`.
> 기준 패턴: 콘솔 감사 로그 · 조치 · 자산·담당자("#redesign-georu 4단계" — console.js 약 :1115-1340 · :1649-1750 · :2123-2238, `tpl/console_tabs.py` `_ATAB_LOGS_HTML` 등).
> 실측: `http://localhost:18000` 데모, admin 로그인, **GET 만** 호출. 저장 · 승인 · 삭제 동작과 다른 역할의 화면은 코드로 확인했다(호출 · 로그인하지 않음).

---

## 0. 먼저 알아야 할 것

### 0-1. 범위

| 넣는 것 | 넣지 않는 것 |
|---|---|
| `tpl/console_tabs.py` 의 `_ATAB_OVERVIEW_HTML`(:5-58) · `_ATAB_SETTINGS_HTML`(:133-241) · `_ATAB_ACCESS_HTML`(:243-337) | 이미 끝난 조치 · 자산·담당자 · 감사 로그 조각과 그 JS |
| `tpl/console.py` 의 `dialog#query_guide_modal`(:83-92) · `dialog#overview_modal`(:94-103) · `#admin_user_badge`(:36) | 계정 메뉴(`#account_menu`, console.py:39-55 — hex 9 · style 11 · on* 1). `tpl/dashboard.py:51-53` 과 같은 마크업 두 벌이라 **마무리 단계에서 셸과 같이** 정리한다(메모만) |
| console.js 의 현황 · 설정 · 권한 함수 전부(§0-2) + `_pgApply` 삭제 + `_ADMIN_TAB_BY_ROLE` 정리 | 하단 탭 바의 `onclick="switchAdminTab('…')"` 6개(console.py:63-80) — 앱 셸 `_own_buttons` 와 같은 방식(고정 탭 id)이라 그대로 둔다 |
| `kit` 상태 kind 5종, `css/console.css` 정리, i18n | 응답 모양. **서버는 §0-5 의 권한 구멍 수정만**(따로 커밋) |

### 0-2. 지금 구조 한눈에 (console.js)

| 묶음 | 함수 (약 줄) | hex | `style=` | `on*=` | `.style.x=` |
|---|---|---|---|---|---|
| 공용 페이저 | `_pg` · `_pgApply` · `_pgSize` · `_pgGo` (:70-106) | 4 | 3 | 3 | 2 |
| 설정 — 대시보드 기본값 | `renderPreferenceGroup` · `renderDashboardPreferences` · `readPreferenceGroup` · `loadDashboardPreferences` · `saveDashboardPreferences` (:125-193) | 0 | 0 | 0 | 0 |
| 설정 — 질의 폼 · 가이드 모달 | `compactScope` · `setQueryMode` · `populateFormFromPayload` · `syncPayload` · `normalizeGuideExamples` · `renderGuideButtons` · `renderInterpretationHint` · `openGuideModal` (:195-287) | 0 | 0 | 0 | 0 |
| 현황 — 상세 모달 | `openOverviewModal` · `renderDetailTable` · `renderHostCell` · `renderStatusDetailTable` · `UI_TRIAGE_COLORS` · `loadUiTriageData` · `renderAlertDetailTable` · `renderVulnerabilityDetailTable` · `renderSourceDetailTable` · `renderIngestedDetailTable` · `showOverviewDetail` (:289-427) | 13 | 10 | 0 | 0 |
| 현황 — 요약 | `renderOverview` (:429-477) | 0 | 0 | 0 | 1 |
| 현황 — 온보딩 | `window.onbStepGo` · `renderOnboarding` (:479-700, 한 함수 206줄) | 13 | 34 | 2 | 9 |
| 현황 — 아래 표 | `renderSourceCoverage` · `renderLatestStatus` · `renderRiskSummary` · `renderRecentActivity` (:702-787) | 3 | 2 | 0 | 0 |
| 설정 — 개발 도구 | `renderQuickQueries` · `loadCatalog` (:789-818) · `interpretNaturalText` · `resolvePayloadForRun` · `extractFilename` · `queryResultCount` · `hasQueryResults` · `showNoResultsAlert` · `downloadTextFile` · `setResultText` · `setResultError` · `renderQueryResult` · `runQuery` · `downloadCsv` · `interpretText` · `resetForm` · `copyPayload` + 리스너 (:843-1113) | 1 | 2 | 0 | 0 |
| 현황 — 받아오기 | `loadDashboard` (:820-841) | 0 | 0 | 0 | 0 |
| 설정 — Webhook | `loadWebhooks` · `testWebhook` · `deleteWebhook` + 추가 리스너 (:1341-1390) | 2 | 4 | 2 | 0 |
| 설정 — 가이드 편집 | `loadGuideForEdit` + 리스너 3 (:1392-1430) | 0 | 0 | 0 | 0 |
| 셸 | `switchAdminTab` · `onLangChange` · `toggleAccountMenu` (:1432-1470) | 0 | 0 | 0 | 4 |
| 권한 — 가입 요청 | `loadSignupRequests` · `handleSignupRequest` (:1472-1548) | 8 | 14 | 2 | 0 |
| 권한 — LDAP | `loadLdapUsers` · `ldapAddUser` · `ldapDeleteUser` · `ldapResetPw` · `ldapSetRole` (:1550-1646) | 13 | 8 | 3 | 12 |
| 권한 — 역할별 탭 | `ROLE_PERM_TABS` · `ROLE_PERM_ROLES` · `loadRolePermissions` + 저장 리스너 (:1751-1824) | 6 | 6 | 0 | 2 |
| 권한 — 계정 열람 역할 | `loadAccountViewRoles` + 저장 리스너 (:1826-1870) | 5 | 4 | 0 | 2 |
| 권한 — 계정 수집 | `_acctColRenderHint` · `loadAccountCollection` + 저장 리스너 (:1872-1928) | 2 | 0 | 0 | 3 |
| 권한 — 사용자별 탭 | `loadUserTabPermissions` · `_onUserTabChange` · `_resetUserTabs` (:1930-2015) | 17 | 12 | 2 | 5 |
| 현황 — 진단 | `STATUS_BADGE` · `_statusBadge` · `_sourceBadge` · `loadAdminPhase2Health` · `_humanizeLag` · `loadAdminSourceFreshness` (:2018-2121) | 25 (+rgba 7) | 21 | 0 | 0 |
| 셸 — 역할 | `_adminRoleLabel` · `_ADMIN_TAB_BY_ROLE` · `applyAdminRoleTabs` · `_adminGoHash` · `initialize` (:2240-2310) | 1 | 2 | 0 | 2 |

템플릿: 현황 hex 0 · style 6 · on* 0 / 설정 hex 6 · style 18 · on* 0 / 권한 hex 7 · style 19 · on* 1(`ldapAddUser()` :269) / console.py 모달 2개 hex 0 · style 0.

**합계(이번 단계가 없애는 것)**: JS hex 113 · `style=` 122 · `on*=` 14 · `el.style.x=` 42 · rgba 7, 템플릿 hex 13 · style 43 · on* 1.
`alert()` 1(`showNoResultsAlert` :916, 두 곳에서 부름) · `confirm()` 3(:1370 webhook 삭제 · :1616 LDAP 삭제 · :2000 사용자 탭 초기화) · `prompt()` 1(:1627 LDAP 비밀번호).

### 0-3. 실측 응답 (데모, admin)

| API | 누가 | 응답 (실제 필드) |
|---|---|---|
| `GET /auth/me` | 공개(세션 없으면 anonymous/user) | `{username, role, allowed_tabs[6], account_view_roles[], display_name, department, assigned_servers[]}` |
| `GET /dashboard/summary` | 로그인 | `{generated_at, overview{total_hosts 10, online_hosts 9, offline_hosts 1, unknown_hosts 0, alerts_24h 4, alerts_12h, critical_vulns 3, high_vulns 3, sources_reporting 3, sources_healthy 0, ingested_records 33}, overview_details{카드 키 7 → 행[]}, source_coverage[5], latest_status[8], risk_summary[8], recent_activity[10], recommended_queries[4]}` |
| ↳ `source_coverage[]` | | `{source, host_count, scan_artifacts, status(success·running·error·unknown), is_stale, stale_threshold_seconds, last_sync_at, last_success_at, last_error_at, message, records_collected, envelopes_normalized, entities_saved}`. 데모: fleet running · wazuh success+stale · zabbix error+stale · trivy error · host_log unknown+stale |
| ↳ `latest_status[]` | | `{host_id, hostname, status, risk_score, last_seen_at, last_alert_at, last_observation_at, source_url}` |
| ↳ `risk_summary[]` | | `{host_id, hostname, risk_score, alert_count_24h, critical_alert_count_24h, high_alert_count_24h, vuln_count, critical_vuln_count, high_vuln_count}` |
| ↳ `recent_activity[]` | | `{entity_type, record_id, host_id, source, summary, severity, observed_at, grafana_url}` |
| ↳ `recommended_queries[]` | | `{label, text, payload{intent, scope, filters}}` — `label` · `text` 는 **한국어만** |
| `GET /dashboard` | — | **404** (`{"detail":"Not Found"}`) — B1 |
| `GET /onboarding/status` | admin · security | `{checklist{steps[5]{id, label_ko, label_en, action, done}, done_count 2, total 5, complete, next_step}, security_posture("insecure"), insecure_defaults[], production_mode, https_ok, deployment_warnings[]{var, issue}, version "0.6.0", connectors_connected 4, connectors_total 5}` |
| `GET /onboarding/connectors` | admin · security | `{connectors[5]{id, label_ko, label_en, kind(pull·push), maturity(verified·partial·scaffold), testable, configured, missing_env[], state(connected·configured·waiting·not_configured), ingest_path, last_success_at, last_error_at, last_sync_at, is_stale, records_collected, message}, count}` |
| `GET /onboarding/control-todo` | admin · security | `{todos[5]{id, title_ko, title_en, framework, maturity, mapped}, remaining 187, done 7, total 194, percent 3.6}` |
| `GET /onboarding/go-live` | admin · security | `{steps[5]{id, ko, en, done}, done_count 1, total 5, ready, clear_demo_hint_ko, clear_demo_hint_en}` |
| `GET /onboarding/scan-setup` | admin · security | `{free, default_scanner, workflow_filename, workflow_content, ingest_url, audience, github_secrets[]{name, required, note_ko}, steps[3]{id, ko, en}, mori_settings[]{name, set, note_ko}, ingest_token_configured, paid_upgrade{id, ko, en}, ready}` — `note_ko` 는 **영어판이 없다** |
| `GET /compliance/pdca` | 로그인 | `{generated_at, total_checks 26, status_counts{pass 12, fail 7, warning 6, not_applicable 1, not_checked 0}, pass_rate, pdca{}, categories[], pending_remediations[], pending_count 20, overdue_count 3, pending_sources{}}` — **`summary` 키는 없다**(B2) |
| `GET /incidents` | 로그인 | `{incidents[5]{incident_id, title, status, …}}` — **`total` 키는 없다** |
| `GET /catalog` | 로그인 | `{queries[14]{query_id, intent, name, default_window, required_filters[], evidence_sources[]}}` — `name` 은 한국어만 |
| `GET /admin/dashboard/preferences` | **로그인만**(§0-5) | `{docs_url, user_dashboard{cards{7}, sections{9}, asset_columns{3}, guides{8}}, card_labels, section_labels, asset_column_labels, guide_labels}` |
| `GET /webhooks` | **로그인만** | `{webhooks[]{id, name, url, created_at}}` (데모 0건) |
| `GET /guides/{id}` | 로그인 | `{id, title, content, title_en, content_en, updated_at}`. `lang` 을 안 주면 **쿠키 `mori_lang`** 을 따른다(B7). 가이드는 8종(`risk_methodology` 포함) |
| `GET /auth/signup-requests` | **로그인만** | `{requests[]{id, username, name, email, department, reason, status, created_at, reviewed_at}, total}` (데모 0건). 승인 응답(코드): 요청 필드 + `{backend(ldap·local), username, role, initial_password}` |
| `GET /admin/ldap/status` | admin | `{enabled false, url, base_dn, bind_dn, user_attr, roles[6]}` |
| `GET /admin/ldap/users` | admin | LDAP 꺼짐이면 **409** `{"detail":"LDAP이 비활성 상태입니다…"}`. 켜지면 `{users[]{uid, cn, mail, role}, total}` |
| `GET /admin/role-permissions` | **로그인만** | `{permissions{admin[6], security[6], monitor[5], auditor[3], helpdesk[3], user[3]}}` — 탭 id 는 `dashboard · triage · incidents · assets · compliance · guides` |
| `GET /admin/user-tab-permissions` | **로그인만** | `{users[]{username, role, role_default_tabs[], user_tabs(null 이면 역할 기본값), has_override}}` — 데모 5명(admin · auditor · helpdesk · monitor · security). 목록 = 로컬 계정 + 지금 세션이 있는 계정 |
| `GET /accounts/view-roles` | admin | `{roles["admin","security"], all_roles[6], locked["admin"]}` |
| `GET /accounts/collection` | admin | `{enabled true, source "fleet", sources["fleet","script"]}` |

### 0-4. 실측해서 찾은 버그 (개편과 같이 고치거나 먼저 정한다)

| # | 화면 | 버그 | 근거 |
|---|---|---|---|
| **B1** | 현황 | **수집기 신선도 표가 늘 "로드 실패: HTTP 404" 다.** `loadAdminSourceFreshness` 가 `GET /dashboard` 를 부르는데 그런 라우트가 없다(`/dashboard/summary` 만 있다). 필요한 `source_coverage` 는 `loadDashboard` 가 이미 받아 온다 | console.js:2080, 실측 404 |
| **B2** | 현황 | "Phase 2 데이터 헬스"의 Control Checks 가 **늘 0** 이다. `data.summary` 를 더하는데 응답에는 `total_checks` · `status_counts` 만 있다(실제 26) | console.js:2040-2043 |
| **B3** | 현황 | 같은 카드의 숫자 색이 **거꾸로**다. `value>0 ? 초록 : 빨강` 이라 미조치 20 · 기한 초과 3 이 초록, 0 이면 빨강으로 보인다 | console.js:2052 |
| **B4** | 현황 | 언어를 바꿔도 온보딩 · 요약 카드 · 아래 표가 다시 그려지지 않는다. `onLangChange` → `switchAdminTab('overview')` 는 헬스 · 신선도만 다시 받는다 | console.js:1445 · :1450-1459 |
| **B5** | 현황 | 영어 화면에 한국어가 남는다(JS 문자열이라 EN 가드에 안 걸림): 커넥터 이름 `c.label_ko` 만 씀(:562, `label_en` 이 응답에 있음), 통제 `t.title_ko \|\| t.title_en`(:618), 시크릿 설명 `sec.note_ko`(:578, 영어판 없음), 전환 안내는 키가 있어도 fallback 이 `clear_demo_hint_ko`. 반대로 한국어 화면에 영어가 남는다: 표 머리 `Host · Status · Risk …`(:334-409 · :730 · :755 · :2112), 카드 이름 7개 · 설명 3개(:452-458), `last sync:` · `records … / entities …`(:559 · :715-716), `PASS/FAIL/STALE`, 상태 줄 `dashboard loading...` 등 | 해당 줄 |
| **B6** | 현황 | 연결 테스트 실패 글자가 두 번 escape 된다(`escapeHtml(d.error)` 를 `textContent` 에 넣음 → `&lt;` 가 그대로 보임) | console.js:691 |
| **B7** | 설정 | **영어 화면에서 가이드를 불러와 저장하면 한국어 본문이 영어로 덮인다.** `loadGuideForEdit` 가 `lang` 없이 `/guides/{id}` 를 불러 쿠키 언어(en)의 `title_en/content_en` 이 편집칸에 들어오고, 저장하면 그 글이 `title/content` 가 되며 `updated_at` 이 찍혀 모든 사용자에게 영어로 보인다 | console.js:1401, `routes/guides.py:19-37 · 55-68` |
| **B8** | 설정 | 가이드 선택 목록에 **8번째 가이드 `risk_methodology`(위험성 평가 기준)가 없다**(7개만 박혀 있음). 노출 토글에는 있는데 번역 키 `admin.dyn.pref.user_guide.risk_methodology` 도 없다 | console_tabs.py:169-177, `_common.py` `USER_DASHBOARD_GUIDE_LABELS` |
| **B9** | 설정 | 카드 · 섹션 토글 이름이 한국어 화면에서 영어다(`Total Hosts` · `Security Overview` …). `admin.dyn.pref.user_card.*` · `user_section.*` 키가 사전에 없어 fallback(영어 라벨)이 나온다. 상태 줄도 영어 고정(`user dashboard settings loaded`) | console.js:128 · :146-191 |
| **B10** | 설정 | 대시보드 설정 저장 실패 내용이 **접혀 있는 Dev Tools 의 `#result`** 에 찍힌다(`setResultError`) — 보이지 않는다 | console.js:183 |
| **B11** | 설정 | 질의 결과가 0건이면 `window.alert()` 가 뜬다. 같은 글자가 결과 칸에도 이미 나온다 | console.js:912-917 · :1009 · :1039 |
| **B12** | 권한 | security 역할은 권한 탭이 보이지만 LDAP · 계정 열람 역할 · 계정 수집 API 는 admin 전용이다. 그래서 LDAP 카드에는 **"세션이 만료됐습니다"**(403 을 재로그인으로 처리 :1561), 열람 역할에는 "로드 실패: 403", 계정 수집에는 **기본값(켜짐 · Fleet)이 실제 값처럼** 보이고(:1901 catch 무시) 저장하면 JSON 원문 오류가 나온다 | console.js:1561 · :1833 · :1901, `routes/ldap_admin.py:33` · `accounts_gov.py:44` |
| **B13** | 권한 | 사용자별 탭이 **체크박스를 누르는 즉시 저장**된다(`onchange` → POST). 실수로 한 번 눌러도 "개별 설정"이 생기고, 되돌려 놓아도 역할 기본값과 같은 개별 설정이 남는다. 0.5초 뒤 목록 전체를 다시 그려 초점도 잃는다 | console.js:1953 · :1978-1996 |
| **B14** | 권한 | 감사 로그의 행위자가 늘 `"admin"` 이다(`_log_action("admin", "USER_TAB_PERM_SET", …)`). 역할별 탭 저장은 **기록이 아예 없다** | `routes/rbac.py:33-41 · 75 · 82` |
| **B15** | 셸 | `_ADMIN_TAB_BY_ROLE` · `allTabs` 에 없는 탭 `compliance` · `triage` 가 남아 있다(4단계 §8 에서 미룸). 사전에도 `admin.tab.compliance` · `admin.tab.triage` · `admin.s.bn.compliance` · `admin.s.bn.triage` 가 남아 있다 | console.js:2244-2261 |
| **B16** | 셸 | `/auth/me` 가 실패하면 탭을 하나도 숨기지 않는다(전부 보임). 서버가 API 를 막으므로 데이터는 새지 않지만 화면이 어긋난다 → 실패 때는 `user` 로 본다 | console.js:2256 |
| **B17** | 셸 | `initialize` 가 역할과 상관없이 담당자 · webhook · 가이드 · 가입 요청 · 역할 권한 · 사용자 탭을 **차례로(await) 다 받는다.** `user` 역할도 권한 데이터를 받아 간다(§0-5 S3 과 같은 뿌리). 현황이 뜨기까지 요청 9개를 기다린다 | console.js:2290-2305 |

### 0-5. 보안 — 화면 작업과 **따로, 먼저** 커밋할 것

| # | 무엇 | 근거 | 처리 |
|---|---|---|---|
| **S1** | **저장형 XSS(로그인 없이 심을 수 있음).** 가입 요청 목록이 `r.name` · `r.email` · `r.username` · `r.department` · `r.reason` · `r.created_at` 을 **escape 없이** `innerHTML` 에 넣는다. `/auth/signup-request` 는 공개 경로라 누구나 `<img onerror=…>` 를 이름에 넣어 낼 수 있고, admin · security 가 권한 탭을 여는 순간 그 세션으로 실행된다(§S3 과 묶이면 스스로 admin 승인까지 가능) | console.js:1493-1498, `routes/auth.py:171-197`, `auth.py:369-372`(공개 경로) | 새 코드는 전부 `escapeHtml` + `data-` 속성(§3-3). **명세 전체 구현을 기다리지 말고 한 줄 수정부터 넣는다** |
| S2 | `applyAdminRoleTabs` 가 `me.username` 을 escape 없이 `innerHTML` 에 넣는다. 사용자명은 가입 요청 · LDAP uid 에서 온다 | console.js:2276 | `textContent` + `MoriUI.chip`(§4-6) |
| S2b | 승인 결과 줄이 `data.username` · `data.role` · `data.backend` · `data.initial_password` 를 escape 없이 넣는다 | console.js:1536 | 결과 모달(§3-3) |
| S2c | 4단계 B7 과 같은 꼴: `onclick="ldapSetRole('${escapeHtml(u.uid)}', …)"` · `ldapResetPw` · `ldapDeleteUser`(:1586-1588), `onchange="_onUserTabChange('${escapeHtml(u.username)}')"` · `_resetUserTabs`(:1953 · :1958). `'` 가 든 uid · 사용자명에서 JS 문자열이 끊긴다. `querySelectorAll(\`input[data-user="${username}"]\`)`(:1979) · `getElementById('usertab_status_' + username)` 도 따옴표 · 공백에서 깨진다 | 해당 줄 | 인라인 처리기 삭제, 행 객체를 클로저로 잡는다(§3-4 · §3-6) |
| S2d | 그 밖(서버 고정값이라 지금은 안전, 같이 정리): `intentEl` 옵션 `value="${query.intent}"`(:812), LDAP 역할 `<option value="${r}">`(:1578), webhook `onclick="testWebhook('${escapeHtml(w.id)}', this)"`(:1354-1355), 온보딩 `onclick="onbStepGo('…')"`(:524), `querySelector(\`[data-conn-result="${id}"]\`)`(:682) | 해당 줄 | 새 코드에서 사라진다 |
| **S3** | **서버에 역할 확인이 없는 관리 API**(로그인만 하면 `user` 역할도 호출 가능 — 콘솔의 탭 숨김은 화면일 뿐이다): `GET·PATCH /auth/signup-requests[/{id}]`(→ **누구나 `role=admin` 으로 승인 가능 = 권한 상승**), `GET·POST /admin/role-permissions`, `GET·POST·DELETE /admin/user-tab-permissions[/{u}]`, `GET·POST·DELETE /webhooks[…]`(+ `/test` — 주소가 `http` 로 시작하기만 하면 서버가 그 주소로 POST 한다), `GET·POST /admin/dashboard/preferences`, `GET·DELETE /admin/dashboard/user-preferences[…]` | `routes/auth.py:199-271` · `rbac.py` 전체 · `webhooks.py` 전체 · `dashboard_prefs.py:55-83` — `require_role` 호출이 없다. 4단계에서 `PUT /guides` 만 막았다(`guides.py:59`) | §5 서버 수정(따로 커밋). **지금 화면이 허용하는 범위와 같게** 막는다 → 화면 동작은 바뀌지 않는다 |

> S3 은 "UI 개편" 범위를 넘지만 권한 관리 화면을 고치면서 그대로 둘 수 없다. 사용자 결정이 필요하면 D1 로 올린다(§0-8).

### 0-6. 공용 부품을 쓸 때의 함정 (콘솔)

- `css/console.css:46` `input, select, textarea, button { width:100%; padding:10px 12px; border-radius:12px … }` 이 모든 입력칸 · 버튼에 걸린다. `.ui-btn` · `.ui-pager` 는 이미 `width:auto`(components.css :182). **`.ui-check input` · `.ui-seg button` · `.ui-stepper button.step` · `.ui-tabs [role=tab]` 는 `all: unset` 이거나 width 를 스스로 정해 괜찮다.** 표 안의 `<select>`(LDAP 역할)와 행렬 체크박스는 `width:auto` 를 따로 줘야 한다(§6 CSS).
- `console.css:94` `dialog { border-radius:22px; width:min(760px, …) }` 가 `.ui-modal` 에도 걸린다. 4단계 모달이 이미 그 위에서 돌고 있으니 그대로 따른다.
- 콘솔에는 `.hidden` 클래스가 없다. 숨길 때는 `hidden` 속성을 쓰되, `.ui-btn` · `.ui-toolbar` 처럼 `display` 를 정한 부품은 속성이 먹지 않는다 → §6 CSS 에 `.app-admin [hidden] { display: none !important; }` 한 줄을 둔다.
- `_adminGoHash`(약 :2282)는 `btn.style.display !== 'none'` 으로 "역할로 숨긴 탭"을 가린다. 탭 숨김을 `hidden` 속성으로 바꾸면 **같이 고쳐야 한다**(§4-6). `scripts/ui_scenarios_check.py` 7번(딥링크)이 이 경로를 본다.
- 콘솔의 `tt(k, f)` 는 `{변수}` 치환을 하지 않는다 → 변수가 있으면 `MoriUI.t(key, fb, {n})`.
- 표 머리는 `label: tt('키','한국어')`(리터럴)로 쓴다. 합성 키(`'admin.ov.card.' + key` 등)는 `tests/test_i18n_keys.py` 에 검사를 더한다(§7).
- 헤드리스 검사(`scripts/console_headless_check.py`)는 백엔드 없이 돈다 → **모든 로더에 `if (!window.MoriUI)` 대체 경로와 fetch 실패 경로**를 둔다. `typeof onbStepGo==='function' && onbStepGo('connectors')` · `typeof renderOnboarding==='function'` 두 식(:69-70)은 함수가 없어져도 통과하지만(값만 false), 스크립트도 새 이름에 맞춰 고친다(§7).
- `renderOnboarding` 처럼 문자열을 이어 붙여 한 번에 `innerHTML` 로 넣으면 연결 테스트 결과 · 열어 둔 `<details>` 가 새로 고칠 때마다 사라진다 → 온보딩은 조각별 컨테이너를 두고 조각만 다시 그린다(§1-4).

### 0-7. 상태표(`kit` STATUS)에 더할 것

```python
    "connector": {  # 커넥터 연결 상태 — 콘솔 현황 온보딩 (/onboarding/connectors[].state)
        "connected": ("success", None, "연결됨", "Connected"),
        "configured": ("info", "status_clock", "설정됨 · 수집 대기", "Configured · awaiting data"),
        "waiting": ("neutral", None, "수신 대기", "Waiting for data"),
        "not_configured": ("warning", None, "미설정", "Not configured"),
    },
    "posture": {  # 보안 태세 — 콘솔 현황 온보딩 (/onboarding/status.security_posture)
        "hardened": ("success", None, "보안 강화됨", "Hardened"),
        "insecure": ("danger", None, "기본값 점검 필요", "Insecure defaults"),
        "unknown": ("neutral", None, "확인 안 됨", "Unknown"),
    },
    "readiness": {  # 준비 여부 — 코드 스캔 붙이기 · 실전 전환 (scan.ready · golive.ready)
        "ready": ("success", None, "준비됨", "Ready"),
        "not_ready": ("warning", None, "준비 중", "Not ready"),
    },
    "service": {  # 연동 사용 여부 — LDAP (/admin/ldap/status.enabled)
        "enabled": ("success", None, "사용 중", "Enabled"),
        "disabled": ("neutral", None, "꺼짐", "Disabled"),
    },
    "tab_override": {  # 사용자별 탭 — 개별 설정 여부 (has_override)
        "custom": ("info", None, "개별 설정", "Custom"),
        "default": ("neutral", None, "역할 기본값", "Role default"),
    },
```

| 화면의 값 | 쓰는 것 |
|---|---|
| 수집기 `success · running · error · unknown` + `is_stale` | 기존 kind **`collector`**(6단계가 이미 넣음, `kit` 약 :147). `STALE` 은 상태 옆 배지 하나 더, 정상(FRESH)은 표시하지 않는다 |
| 호스트 `online · offline · unknown` · 심각도 · 알림 분류 | 기존 `host` · `severity` · `triage` |
| 가입 요청 `pending · approved · rejected` | 기존 kind **`signup`**(`kit` 약 :154 — 이미 있음) |
| 커넥터 `state` · 보안 태세 · `ready` · LDAP 사용 여부 · 개별 설정 | **새 kind 5종**(위) |
| 커넥터 성숙도 `verified · partial · scaffold` | **칩**(`MoriUI.chip`, 색 없음). 상태가 아니라 "이 커넥터를 얼마나 검증했나"라는 분류다. 지금 partial 이 노랑인데 사람이 조치할 일이 아니다. 글자는 기존 `onboarding.mat.*` |
| 시크릿 `필수 · 선택`, 통제 프레임워크, 소스 이름, 역할 이름, 탭 이름 | 칩 |
| 온보딩 단계 `완료 · 지금 · 대기`, 실전 전환 항목 | `MoriUI.stepper`(6단계) — 배지가 아니다 |
| 통제 점검 `pass · fail · warning …` | 기존 kind `check`. **단, 콘솔의 `STATUS_BADGE` · `_statusBadge` · `_sourceBadge`(:2019-2031)는 쓰는 곳이 한 군데도 없다**(정의만 남음) → `check` 로 옮기지 않고 **지운다**(§8). 4단계 §8 의 "`check` kind 로" 메모는 이것으로 끝낸다 |

- `test_unified_rules`(`tests/test_ui_kit.py:59`)에 더할 줄: `tone("connector","not_configured") == tone("triage","pending")`(사람이 봐야 함 = 주의), `tone("posture","insecure") == tone("host","offline")`, `tone("connector","configured") == tone("remediation","planned")`(진행 중 = 안내).
- `kit` `UI_TEXT` 에: `"ui.copy": ("복사", "Copy")`, `"ui.copied": ("복사됨", "Copied")`, `"ui.save": ("저장", "Save")`, `"ui.saved": ("저장했습니다", "Saved")`, `"ui.saving": ("저장 중…", "Saving…")`. (4단계의 `dash.guide.copy` 는 그대로 둔다 — 6단계와 겹치지 않게 지금은 손대지 않음.)
- `kit` `ICONS` 에(선택): `action_copy`(Tabler `copy`), `action_key`(Tabler `key`). 없으면 글자 버튼으로 둔다.

### 0-8. 정할 것 (컨펌 때 함께)

| # | 결정 | 권장 |
|---|---|---|
| **D1** | S3 서버 권한 확인을 이번에 넣는가 | **예**(따로 커밋, §5). 범위: 권한 관리 API = admin · security(지금 화면과 같음), 설정 API = admin |
| **D2** | security 가 가입 요청을 **admin 역할로** 승인할 수 있는가(지금은 가능) | **아니오** — admin 역할 부여 · LDAP 관리 · 열람 역할 · 계정 수집은 admin 만. security 는 admin 이 아닌 역할로만 승인. 화면은 역할 select 에서 admin 을 빼고, 서버도 막는다. *지금 동작이 바뀌는 유일한 곳*이라 컨펌 필요 |
| D3 | 현황의 "Source Coverage" 타일과 "Collector freshness" 표는 **같은 `source_coverage` 를 두 번** 그린다 | 표 하나로 합친다(§1-6). B1 의 404 요청이 사라진다 |
| D4 | 요약 띠(`#admin_state_strip`)와 요약 카드 7개 | 띠를 없애고 KPI 한 줄로(띠의 3개 값은 카드에 다 있다) |
| D5 | 사용자별 탭: 즉시 저장 → **[편집] 모달 + [저장]** | 예(B13) |
| D6 | 역할별 탭: 카드 5장 → **행렬 표**(행 = 역할, 열 = 탭) + admin 행은 잠금 표시 | 예(pages §3-4) |
| D7 | 권한 탭 · 설정 탭을 하위 탭(`.ui-tabs`)으로 나눔 | 예. 권한: 가입 요청(n) · 사용자(LDAP) · 탭 권한 · 계정 정책. 설정: 대시보드 기본값 · 알림 연동 · 가이드 편집 · 개발 도구 |
| D8 | Webhook 주소 표시 | 가운데를 가린다(`https://hooks.slack.com/services/T0…/…a1B2`). 주소 자체가 비밀이다. 전체는 `title` 에도 넣지 않는다 |
| D9 | 개발 도구의 영어 상태 글자(`query running...` 등 23종) | 번역 키로(§2-5). 버튼 5개(`Interpret Text` …)에도 키를 단다 |
| D10 | 대시보드 렌더러를 콘솔과 **한 파일로 합칠지** | 지금은 **따라 쓰기**(§1-7), 6단계가 합쳐진 뒤 공용 파일로 뽑는다(후속) |

---

## 1. 현황 (`atab_overview`)

### 1-1. 지울 색 · 인라인

- 템플릿(style 6): `#onboarding_card` · `#admin_state_strip` 의 `style="display:none;padding:…"`(:8 · :10), `details` `style="padding:0"`(:16), `summary` 인라인(:17), 안쪽 grid(:18), `.actions` `margin-bottom`(:33).
- JS: §0-2 표의 현황 줄 전부(hex 58 · style 70 · on* 5 · rgba 7 · `.style.` 12). 눈에 띄는 것 — `.badge` 에 `background:#9A6700;color:#000`(:546 · :606 · :709), `background:var(--gr-primary);color:#fff`(:522), `out.style.color = '#1A7F37'|'#D1242F'` 6곳(:671-694), `rgba(var(--gr-primary-rgb),.08)` 바탕에 상태색 글자(:2103), 담당자 초록 글자(:355 · :378).

### 1-2. 목표 마크업 (`_ATAB_OVERVIEW_HTML` 전체 교체)

```html
    <!-- ── Tab: 현황 ── #redesign-georu 7단계: 온보딩(stepper + 커넥터 표) → KPI → 표 2 · 타임라인 → 진단(접이식) -->
    <div class="atab-panel active" id="atab_overview">
      <div id="overview_notice"></div>
      <section class="card onb" id="onboarding_card" hidden>
        <header class="row-between">
          <h2 data-i18n="onboarding.title">실사용 시작 · 온보딩</h2>
          <span class="onb-meta"><span id="onb_progress"></span> <span id="onb_posture"></span></span>
        </header>
        <div id="onb_steps"></div>
        <div id="onb_alerts"></div>
        <h3 id="onboarding_connectors_h" data-i18n="onboarding.connectors">커넥터 연결 상태</h3>
        <div id="onb_connectors"></div>
        <div id="onb_more" class="onb-more"></div>
        <p class="onb-ver" id="onb_version"></p>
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
        <details class="card ov-diag" id="ov_diag">
          <summary data-i18n="admin.h.diagnostics">시스템 진단 · 데이터 현황 · 수집기 상태</summary>
          <div class="ov-diag-body">
            <section>
              <h3 data-i18n="admin.h.phase2_health">데이터 현황</h3>
              <div class="subtext" data-i18n="admin.s.sub.phase2_health">통제 점검 · 미조치 · 인시던트가 지금 몇 건 들어와 있는지 보여 줘요. 점검이 0건이면 시드나 스키마를 확인하세요.</div>
              <div id="phase2_health"></div>
            </section>
            <section>
              <header class="row-between">
                <h3 data-i18n="admin.h.collector_health">수집기 상태</h3>
                <button id="admin_reload_freshness" type="button" class="ui-btn ghost sm" data-i18n="admin.s.btn.refresh">새로고침</button>
              </header>
              <div class="subtext" data-i18n="admin.s.sub.collector_health">수집기마다 마지막 성공 시각과 기준(SLA) 대비 지연을 보여 줘요. 기준을 넘으면 "오래됨"이 붙어요.</div>
              <div id="admin_source_freshness"></div>
            </section>
          </div>
        </details>
        <div class="status-line" id="dashboard_status" aria-live="polite"></div>
      </div>
    </div>
```

- **유지 id**: `atab_overview` · `onboarding_card` · `onboarding_connectors_h` · `overview_cards` · `latest_status` · `risk_summary` · `recent_activity` · `phase2_health` · `admin_source_freshness` · `admin_reload_freshness` · `dashboard_status`.
- **새 id**: `overview_notice` · `onb_progress` · `onb_posture` · `onb_steps` · `onb_alerts` · `onb_connectors` · `onb_more` · `onb_version` · `ov_diag`.
- **없어지는 id**: `admin_state_strip` · `admin_state_strip_body`(D4) · `source_coverage`(D3 — console.js:6 의 `sourceCoverageEl` 상수와 `renderSourceCoverage` 도 같이 지운다). `.table-wrap` · `.list` · `.coverage` 래퍼 클래스는 뗀다(공용 표가 스스로 감싼다).
- `data-i18n-aria` 를 `_i18n_script` 가 처리하지 않으면 `aria-label` 은 JS 에서 `tt()` 로 넣는다(`applyI18n` 구현을 먼저 확인).
- 값만 바꾸는 사전 키(§1-9): `admin.h.diagnostics` · `phase2_health` · `collector_health` · `latest_status` · `risk_summary` · `recent_activity`, `admin.s.sub.*` 4개. `admin.h.source_coverage` · `admin.s.sub.source_coverage` 는 쓰는 곳이 없어진다.

### 1-3. 받아오기 — `loadDashboard` · `loadOverviewTab`

```js
    // #redesign-georu 7단계 — 현황: /dashboard/summary 한 번으로 KPI · 표 3 · 수집기 표. 온보딩 · 데이터 현황은 따로(권한 · 실패가 서로 막지 않게)
    let _ovData = null;                        // 마지막 /dashboard/summary (언어 전환 때 다시 그림 — B4)
    async function loadDashboard() {
      const U = window.MoriUI, noticeEl = document.getElementById('overview_notice');
      dashboardStatusEl.textContent = tt('admin.ov.loading', '현황을 불러오는 중…');
      const fail = (detail) => {
        dashboardStatusEl.textContent = `${tt('admin.ov.load_fail', '현황을 불러오지 못했습니다')}: ${detail}`;
        if (U && noticeEl) U.errorInto(noticeEl, detail, loadDashboard);
      };
      try {
        const response = await fetch('/dashboard/summary');
        if (!response.ok) { let d = `HTTP ${response.status}`; try { d = (await response.json()).detail || d; } catch (_) {} fail(d); return; }
        _ovData = await response.json();
        if (noticeEl) noticeEl.innerHTML = '';
        dashboardDetails = _ovData.overview_details || {};
        _renderOverviewAll();
        renderQuickQueries(_ovData.recommended_queries || []);          // 설정 › 개발 도구 (그대로)
        dashboardStatusEl.textContent = U ? U.t('admin.ov.updated_at', '업데이트: {t}', { t: formatTime(_ovData.generated_at) }) : formatTime(_ovData.generated_at);
      } catch (error) { fail(error.message); }
    }
    function _renderOverviewAll() {
      const d = _ovData || {};
      renderOverview(d.overview || {});
      renderLatestStatus(d.latest_status || []);
      renderRiskSummary(d.risk_summary || []);
      renderRecentActivity(d.recent_activity || []);
      renderCollectors(d.source_coverage || []);
    }
```

- `renderOnboarding()` 을 `loadDashboard` 안에서 부르지 않는다(지금 :830). `switchAdminTab('overview')` 와 `initialize` 가 `loadOnboarding()` · `loadAdminPhase2Health()` 를 따로 부른다(§4-6).
- `#refresh_dashboard`(상단 바) · `#admin_reload_freshness` 둘 다 `loadDashboard` 를 부른다. `loadAdminSourceFreshness` 는 **지운다**(B1).
- `onLangChange` 의 overview 분기: `_renderOverviewAll(); _renderOnboarding(); _renderHealth();` — **다시 받지 않고** 들고 있는 데이터로 다시 그린다(B4).

### 1-4. 온보딩 (`renderOnboarding` → `loadOnboarding` + 조각 렌더)

지금: 206줄 한 함수가 5개 API 를 받아 문자열 하나로 그린다. 단계는 `.coverage-item[role=button][onclick][onkeydown]` + `.badge`, 커넥터는 `.coverage-item` 타일, 접이식 4개(통제 · 스캔 · 전환 · 용어).

목표 구조(계산 · API · 403 이면 숨김은 **그대로**):

```js
    let _onb = null;                            // {status, connectors, scan, golive, ctodo}
    const _L = (o, base) => (window.lang === 'en' ? (o[base + '_en'] || o[base + '_ko']) : (o[base + '_ko'] || o[base + '_en'])) || '';   // B5
    const _ONB_GOTO = { triage: '/ui#triage', controls: '/ui#compliance', privacy: '/ui#compliance', evidence: '/ui#compliance' };
    function _onbGo(action) {                   // window.onbStepGo 를 대신한다 (인라인 onclick 없음)
      if (action === 'connectors') { document.getElementById('onboarding_connectors_h')?.scrollIntoView({ behavior: 'smooth', block: 'center' }); return; }
      if (_ONB_GOTO[action]) window.location.href = _ONB_GOTO[action];
    }
    async function loadOnboarding() {
      const card = document.getElementById('onboarding_card'); if (!card) return;
      try {
        const [sr, cr, xr, gr, tr] = await Promise.all(['status', 'connectors', 'scan-setup', 'go-live', 'control-todo'].map((p) => fetch('/onboarding/' + p)));
        if (!sr.ok || !cr.ok) { card.hidden = true; return; }       // admin · security 가 아니면 403 → 조용히 숨김 (지금과 같음)
        _onb = { status: await sr.json(), connectors: (await cr.json()).connectors || [],
                 scan: xr.ok ? await xr.json() : null, golive: gr.ok ? await gr.json() : null, ctodo: tr.ok ? await tr.json() : null };
      } catch (e) { card.hidden = true; return; }
      _renderOnboarding();
    }
```

`_renderOnboarding()` 이 채우는 조각:

| 조각 | 내용 |
|---|---|
| `#onb_progress` | `U.t('admin.onb.progress', '진행 {done}/{total}', {done, total})`(textContent) |
| `#onb_posture` | `U.statusBadge('posture', status.security_posture \|\| 'unknown')`. `insecure_defaults` 가 있으면 `title` = 변수 이름 목록 |
| `#onb_steps` | `U.stepper(steps.map((s) => ({ title: tt('onboarding.step.' + s.id, s.label_ko), state: s.done ? 'done' : (cl.next_step === s.id ? 'now' : 'todo'), attrs: 'data-onb-go="' + escapeHtml(s.action \|\| '') + '"' })), { label: tt('onboarding.title', …) })`. 5/5 면 `U.alert('success', tt('admin.onb.all_done', '온보딩을 마쳤어요.'))` 한 줄로 바꾼다(pages §3-1 배치 제안) |
| `#onb_alerts` | HTTPS 미구성 → `U.alert('danger', tt('onboarding.https_hint', …))`. 배포 점검 → `U.alert('warning', …, {html:true})`(변수 이름은 `<code>` + escape, `unset` 은 `onboarding.deploy_unset`) |
| `#onb_connectors` | **공용 표** `U.table`: 커넥터 `_L(c,'label')` + `.sub`(방식 칩 `pull`/`push` → `admin.onb.kind.*`) · 성숙도 칩(`onboarding.mat.*`) · 상태 `U.statusBadge('connector', c.state)` + `c.is_stale ? collector:stale` · 마지막 동기화 `formatTime(c.last_success_at)` + `.sub` `레코드 n` · 빠진 설정(`missing_env` 를 `<code>` 로, 없으면 `-`) · 동작 `[연결 테스트]`(`testable` 일 때만, `data-conn-test`) + 결과 `<span data-conn-result aria-live="polite">` |
| `#onb_more` | `<details class="onb-fold">` 4개(통제 · 스캔 · 전환 · 용어). **다시 그릴 때 열림 상태를 보존**한다(`open` 인 id 를 기억했다가 되돌림). 머리줄 배지: 통제 `U.progress(ctodo.percent, {small:true})` + `done/total`, 스캔 `statusBadge('readiness', scan.ready ? 'ready' : 'not_ready')`(준비 안 됨이면 `.sub` 로 `onboarding.scan.set_public`), 전환 `statusBadge('readiness', …)` + `done_count/total` |
| ↳ 통제 | `<ul class="onb-list">` — `<code>id</code>` + `_L(t,'title')` + `U.chip(t.framework)` |
| ↳ 스캔 | `<ol>` 단계(`onboarding.scan.step.*`) · 시크릿 `<code>` + 칩(필수/선택) + 설명 `tt('admin.onb.secret.' + sec.name, sec.note_ko)` · `[워크플로 복사]`(`data-scan-copy`) + 파일 이름 `<code>` + 결과 `<span aria-live>` |
| ↳ 전환 | `U.stepper` 가 아니라 체크 목록: `U.icon(s.done ? 'status_success' : 'status_neutral')` + `tt('onboarding.golive.step.' + s.id, s.ko)` + 낭독용 `ui.step.done/todo`. 안내 = `_L(golive, 'clear_demo_hint')` |
| ↳ 용어 | 기존 `onboarding.gloss.*` 4줄을 `<ul>` 로 |
| `#onb_version` | `MORI v{version} · ` + `onboarding.update_hint`(textContent) |

- 클릭은 카드에 **위임 리스너 하나**: `[data-onb-go]` → `_onbGo`, `[data-conn-test]` → `_testConnector(id, btn)`, `[data-scan-copy]` → 복사. 결과 글자는 색 대신 `MoriUI.alert` 조각이나 `.ui-badge` 를 쓰지 말고 **글자 + 아이콘**으로: 성공 `U.icon('status_success')` + 글자, 실패 `U.icon('status_error')` + 글자(클래스 `.onb-result.ok|.err`, 색은 CSS 토큰). B6: 실패 글자는 `textContent` 로 넣고 escape 하지 않는다.
- `_testConnector` 는 지금 동작 그대로(`POST /onboarding/connectors/{id}/test`, 버튼 잠금, `ok/sample_count/elapsed_ms` · `error/detail`, 200자 자르기). **표를 다시 그리지 않는다**(결과가 사라지므로).
- `window.onbStepGo` 는 지운다. 헤드리스 스크립트의 식도 바꾼다(§7 H1).
- 온보딩 문구 키(`onboarding.*` 58개)는 그대로 다시 쓴다. `onboarding.step.go`("클릭하면 이동")는 `title` 로 남긴다.

### 1-5. 요약 KPI (`renderOverview`) · 상세 모달

```js
    const _ovCardLabel = (key) => tt('admin.ov.card.' + key, userDashboardCardLabels[key] || key);
    function renderOverview(overview) {
      const U = window.MoriUI; if (!U || !overviewCardsEl) return;
      const n = (k) => (overview && overview[k]) ?? 0;
      const srcTone = n('sources_reporting') > 0 && n('sources_healthy') < n('sources_reporting') ? 'warning' : '';
      overviewCardsEl.innerHTML = [
        ['total_hosts', n('total_hosts'), U.t('admin.ov.card_sub.total_hosts', '온라인 {on} · 알 수 없음 {unk}', { on: n('online_hosts'), unk: n('unknown_hosts') }), '', 'infra_server'],
        ['offline_hosts', n('offline_hosts'), tt('admin.dyn.sub.offline', '즉시 확인 대상'), n('offline_hosts') ? 'danger' : '', 'status_error'],
        ['alerts_24h', n('alerts_24h'), tt('admin.ov.card_sub.alerts_24h', '높음 + 치명'), n('alerts_24h') ? 'danger' : '', 'status_bell'],
        ['critical_vulns', n('critical_vulns'), U.t('admin.ov.card_sub.critical_vulns', '높음 {n}', { n: n('high_vulns') }), n('critical_vulns') ? 'danger' : '', 'status_warning'],
        ['sources_reporting', n('sources_reporting'), 'fleet / wazuh / zabbix / trivy / host_log', '', 'status_activity'],
        ['sources_healthy', n('sources_healthy'), U.t('admin.ov.card_sub.sources_healthy', '보고 중 {n}개 가운데', { n: n('sources_reporting') }), srcTone, 'status_success'],
        ['ingested_records', n('ingested_records'), tt('admin.ov.card_sub.ingested_records', '경보 + 취약점 + 질의 + 관측'), '', 'nav_list'],
      ].map(([key, value, sub, tone, icon]) => U.kpi({ label: _ovCardLabel(key), value, sub, tone, icon, attrs: `data-overview-key="${escapeHtml(key)}"` })).join('');
    }
    overviewCardsEl?.addEventListener('click', (e) => { const b = e.target.closest('[data-overview-key]'); if (b) showOverviewDetail(b.dataset.overviewKey); });
```

- 6단계 `_renderOverviewCards`(dashboard.js 약 :660)와 **같은 순서 · 같은 톤 규칙 · 같은 아이콘**이다. 다른 점은 ① 콘솔은 사용자 설정(`userPreferences.cards`)으로 가리지 않고 7개를 다 보인다 ② 요약 띠가 없어지므로 "정상 수집기"에 `warning` 톤을 하나 더 준다(띠의 초록/빨강 대신 — 데모: 0/3 → 주의). 아이콘 이름은 `tests/test_ui_kit.py` `test_kpi_icons_exist` 가 확인하는 목록과 맞춘다.
- `<button class="ui-kpi">` 라 `role=button` · `tabindex` · keydown 처리기(:467-476)가 필요 없다.
- 모달 마크업(`tpl/console.py:94-103`)을 대시보드(`tpl/dashboard.py` 약 :70-79)와 **같은 꼴**로 바꾼다:

```html
  <dialog id="overview_modal" class="ui-modal lg" aria-labelledby="overview_modal_title">
    <div class="m-head">
      <h2 id="overview_modal_title"></h2>
      <form method="dialog"><button class="x" type="submit" id="overview_modal_x" aria-label="닫기" data-i18n-title="ui.close" title="닫기"></button></form>
    </div>
    <div class="m-body">
      <p class="hint" id="overview_modal_copy" data-i18n="admin.s.dlg.overview_copy">선택한 카드의 상세 목록입니다.</p>
      <div id="overview_modal_body"></div>
    </div>
  </dialog>
```

- `openOverviewModal(title, description, columns, rows, emptyText)` · `showOverviewDetail(key)` 는 dashboard.js 약 :245-358 의 것을 **그대로 옮겨 온다**(서명 포함). `renderDetailTable` · `renderHostCell` · `renderStatusDetailTable` · `renderAlertDetailTable` · `renderVulnerabilityDetailTable` · `renderSourceDetailTable` · `renderIngestedDetailTable` · `UI_TRIAGE_COLORS` · `uiTriageData` · `loadUiTriageData` 는 지운다.
- 지금 콘솔만 있는 것 두 가지의 처리: ① 경보 상세의 **Triage 열**(`/alerts` 를 한 번 더 받아 붙임, :344-346 · :360-366) — 대시보드는 6단계에서 이 열을 뺐다. 콘솔도 **뺀다**(알림 분류 화면이 따로 있고, 모달 하나 때문에 `/alerts` 전체를 받는다). ② 호스트 상세의 **Last Alert 열** — 콘솔은 유지한다(`_ovHostCols()` 에 `last_alert_at` 열 하나 추가, 대시보드와 다른 유일한 열).

### 1-6. 데이터 현황 (`loadAdminPhase2Health`) · 수집기 상태 (`renderCollectors`)

```js
    let _health = null;                         // {pdca, incidents}
    async function loadAdminPhase2Health() {
      const el = document.getElementById('phase2_health'); if (!el) return;
      const U = window.MoriUI; if (U) el.innerHTML = U.loading(2);
      try {
        const [pr, ir] = await Promise.all([fetch('/compliance/pdca'), fetch('/incidents')]);
        _health = { pdca: pr.ok ? await pr.json() : null, incidents: ir.ok ? await ir.json() : null };   // 권한이 없으면 그 칸만 '-'
        _renderHealth();
      } catch (e) { if (U) U.errorInto(el, e.message, loadAdminPhase2Health); }
    }
    function _renderHealth() {
      const el = document.getElementById('phase2_health'), U = window.MoriUI; if (!el || !U || !_health) return;
      const p = _health.pdca, inc = _health.incidents;
      const sc = (p && p.status_counts) || {};
      el.innerHTML = '<div class="ui-kpis sm">' + [
        { label: tt('admin.dyn.metric.total_checks', '전체 점검'), value: p ? (p.total_checks ?? 0) : '-',                       // B2
          sub: p ? U.t('admin.ov.health.checks_sub', '통과 {pass} · 실패 {fail} · 경고 {warn}', { pass: sc.pass ?? 0, fail: sc.fail ?? 0, warn: sc.warning ?? 0 }) : '',
          tone: p && !p.total_checks ? 'warning' : '' },                                                                         // 0건 = 시드 누락 의심
        { label: tt('admin.dyn.metric.pending', '미조치'), value: p ? (p.pending_count ?? 0) : '-', tone: p && p.pending_count ? 'warning' : '' },   // B3
        { label: tt('admin.dyn.metric.overdue', '기한 초과'), value: p ? (p.overdue_count ?? 0) : '-', tone: p && p.overdue_count ? 'danger' : '' },
        { label: tt('admin.ov.health.incidents', '인시던트'), value: inc ? (inc.incidents || []).length : '-' },
      ].map(U.kpi).join('') + '</div>';
    }
```

- 영어 고정 힌트(`control_check_results` · `incident_store` · `fail + warning + Trivy + Alert`)는 뺀다. 미조치의 출처별 수(`pending_sources`)를 보이고 싶으면 `sub` 에 `admin.ov.health.pending_sub`("통제 {c} · 취약점 {t} · 경보 {a}")로(선택).

수집기 표(D3 — Source Coverage 타일 + freshness 표를 하나로):

```js
    function renderCollectors(items) {          // /dashboard/summary 의 source_coverage (다시 받지 않는다 — B1)
      const el = document.getElementById('admin_source_freshness'), U = window.MoriUI; if (!el || !U) return;
      const now = Date.now();
      const lag = (s) => (s.last_success_at ? (now - new Date(s.last_success_at).getTime()) / 1000 : null);
      U.table(el, [
        { key: 'source', label: tt('admin.ov.col.source', '소스'), sortable: true, render: (s) => U.chip(s.source || '-') },
        { key: 'status', label: tt('admin.dyn.col.status', '상태'), render: _collectorBadges },
        { key: 'host_count', label: tt('admin.ov.col.hosts', '호스트 수'), num: true, sortable: true,
          render: (s) => escapeHtml(s.host_count ?? 0) + (s.scan_artifacts ? `<span class="sub">${escapeHtml(U.t('admin.ov.scan_artifacts', '이미지 대상 {n}', { n: s.scan_artifacts }))}</span>` : '') },
        { key: 'lag', label: tt('admin.ov.col.lag', '마지막 성공'), sortable: true, value: (s) => lag(s) ?? Infinity, cls: 'nowrap',
          render: (s) => (lag(s) == null ? '-' : escapeHtml(_humanizeLag(lag(s)) + tt('admin.dyn.ago_suffix', ' 전'))) + `<span class="sub">${escapeHtml(formatTime(s.last_success_at))}</span>` },
        { key: 'stale_threshold_seconds', label: tt('admin.ov.col.sla', '기준(SLA)'), cls: 'muted nowrap', render: (s) => escapeHtml(s.stale_threshold_seconds ? _humanizeLag(s.stale_threshold_seconds) : '-') },
        { key: 'records_collected', label: tt('admin.dyn.col.collected', '수집'), num: true,
          render: (s) => escapeHtml(s.records_collected ?? 0) + `<span class="sub">${escapeHtml(U.t('admin.ov.saved_sub', '정규화 {env} · 저장 {save}', { env: s.envelopes_normalized ?? 0, save: s.entities_saved ?? 0 }))}</span>` },
        { key: 'message', label: tt('admin.dyn.col.message', '메시지'), render: (s) => `<span class="clip wide" title="${escapeHtml(s.message || '')}">${escapeHtml(s.message || '-')}</span>`
            + (s.last_error_at ? `<span class="sub">${escapeHtml(tt('admin.dyn.recent_error_prefix', '최근 에러: ') + formatTime(s.last_error_at))}</span>` : '') },
      ], { rows: items, empty: tt('admin.dyn.none_source_syncs', 'source_syncs 기록 없음'), caption: tt('admin.h.collector_health', '수집기 상태') });
    }
```

- 데모에서 보이는 것: fleet `수집 중` · wazuh `정상`+`오래됨` · zabbix `오류`+`오래됨` · trivy `오류` · host_log `알 수 없음`+`오래됨`. 지금은 오류가 아닌데 오래된 것만 `STALE` 로 바뀌어 **오류이면서 오래된 것(zabbix)은 오류만** 보인다 → 둘 다 보이게 된다.
- `_humanizeLag`(약 :2061)는 그대로 둔다. `_pgApply(el)`(:2114) 호출이 없어진다 → **`_pg` · `_pgApply` · `window._pgApply` · `_pgSize` · `_pgGo`(:70-106)를 지운다**(4단계 §8 에서 미룬 것. 다른 호출부가 없는지 grep 으로 확인 — 작성 시점에는 :2114 한 곳).

### 1-7. 호스트 최신 상태 · 위험 요약 · 최근 활동 — 6단계 것을 **따라 쓴다**

대시보드에는 6단계 구현이 이미 들어와 있다(dashboard.js: `_hostCell` 약 :269 · `_collectorBadges` :274 · `_HOST_STATUS_ORDER` · `_SEVERITY_ORDER` · `_sevRank` :278-280 · `_ovHostCols` :282 · `_ovAlertCols` :293 · `_ovVulnCols` :306 · `_ovSourceCols` :328 · `_ovIngestedCols` :338 · `showOverviewDetail` :345 · `renderLatestStatus` :790 · `renderRiskSummary` :795 · `renderRecentActivity` :809).

**방법(D10): 같은 이름 · 같은 열 순서 · 같은 상태 kind 로 console.js 에 옮겨 적고, 키 접두사만 바꾼다.**

| 대시보드 | 콘솔 | 다른 점 |
|---|---|---|
| `tt('dash.home.col.*', …)` | `tt('admin.ov.col.*', …)` | 사전이 다르다(`_DASHBOARD_I18N` 대 `_ADMIN_I18N`). 한국어 · 영어 값은 **같게** 둔다 |
| `tt('dash.dyn.col.owner' …)` 등 | 콘솔에 이미 있는 `admin.dyn.col.owner` · `action_plan` · `exception` · `unset` · `none_word` | |
| `tt('dash.home.entity.' + type …)` | `tt('admin.ov.entity.' + type …)` | 합성 키 → §7 I1 |
| 빈 글자 `dash.dyn.empty.*` | 기존 `admin.dyn.none_hosts` · `none_risk` · `none_recent` · `none_show_hosts` · `none_alert_24h` · `none_critical_vuln2` · `none_show_source` · `none_records` | 다시 씀 |
| 설명 `dash.dyn.desc.*` | 기존 `admin.dyn.desc.*` 8개 | 다시 씀 |
| `_cardLabel(key)` | `_ovCardLabel(key)`(§1-5) | |
| Grafana 링크 3단계(`_canViewGrafanaFull` · `_canViewGrafanaLimited`) | **콘솔은 링크를 그리지 않는다**(지금도 없음, :784). 그대로 둔다 | 권한 규칙을 새로 만들지 않기 위해 |
| `_ovHostCols()` 4열 | 5열(`last_alert_at` 추가, §1-5) | |

- 왜 합치지 않나: ① 6단계가 dashboard.js 를 고치는 중이라 지금 공용 파일로 뽑으면 충돌한다 ② 두 화면의 번역 사전이 달라, 합치려면 열 이름 키를 `kit` `UI_TEXT`(`ui.col.*`)로 옮겨야 하고 그건 6단계 키를 바꾸는 일이다.
- **어긋남 방지 테스트**(§7 P1): 두 JS 에서 `function _ov(Host|Alert|Vuln|Source|Ingested)Cols` 본문의 `key: '…'` 목록을 뽑아 비교한다(콘솔 호스트 표의 `last_alert_at` 만 예외). 상태 kind(`host` · `severity` · `collector`)도 같아야 한다.
- **후속(6 · 7단계가 다 합쳐진 뒤)**: `js/overview-shared.js` 에 `window.MoriOverview = { hostCols(tt, p), alertCols, vulnCols, sourceCols, ingestedCols, collectorBadges, hostCell }`(p = 키 접두사)로 뽑고 두 파일이 부른다. `with_asset_versions` · 헤드리스 2종의 인라인 목록 · `test_pages_load_ui_kit` 을 같이 고친다. 이번 단계에서는 하지 않는다.
- 최근 활동: `<ol class="ui-timeline">`, 줄마다 `formatTime · chip(종류) chip(소스) [severity 배지] · host_id` + `.text` 요약. 6단계 코드에서 `link` 부분만 뺀 것.

### 1-8. 역할별 동작 (바뀌면 안 됨)

| 역할 | 현황 탭에서 보이는 것 |
|---|---|
| admin · security | 전부(온보딩 포함) |
| monitor · auditor · helpdesk · user | 온보딩 **숨김**(`/onboarding/*` 403 → `card.hidden = true`), KPI · 표 · 진단은 보임(`/dashboard/summary` · `/compliance/pdca` · `/incidents` 는 로그인만 요구) |

### 1-9. i18n (`_ADMIN_I18N`, 사전 끝에 "7단계 — 현황" 블록)

새 키:

| 키 | ko | en |
|---|---|---|
| `admin.ov.loading` | 현황을 불러오는 중… | Loading overview… |
| `admin.ov.load_fail` | 현황을 불러오지 못했습니다 | Couldn't load the overview |
| `admin.ov.updated_at` | 업데이트: {t} | Updated: {t} |
| `admin.ov.kpis_aria` | 요약 | Summary |
| `admin.ov.card.total_hosts` / `offline_hosts` / `alerts_24h` / `critical_vulns` / `sources_reporting` / `sources_healthy` / `ingested_records` | 전체 호스트 / 오프라인 호스트 / 높음 이상 경보 (24h) / 치명 취약점 / 보고 중인 소스 / 정상 수집기 / 수집 레코드 | Total hosts / Offline hosts / High+ alerts (24h) / Critical vulns / Sources reporting / Healthy collectors / Ingested records |
| `admin.ov.card_sub.total_hosts` | 온라인 {on} · 알 수 없음 {unk} | {on} online · {unk} unknown |
| `admin.ov.card_sub.alerts_24h` | 높음 + 치명 | High + critical |
| `admin.ov.card_sub.critical_vulns` | 높음 {n} | {n} high |
| `admin.ov.card_sub.sources_healthy` | 보고 중 {n}개 가운데 | of {n} reporting |
| `admin.ov.card_sub.ingested_records` | 경보 + 취약점 + 질의 + 관측 | Alerts + vulns + queries + observations |
| `admin.ov.col.host` / `status`(기존 `admin.dyn.col.status`) / `risk_score` / `last_seen` / `last_alert` | 호스트 / — / 위험점수 / 마지막 확인 / 마지막 경보 | Host / — / Risk score / Last seen / Last alert |
| `admin.ov.col.alerts_24h` / `crit_alerts` / `high_alerts` / `vulns` | 경보 24h / 치명 경보 / 높음 경보 / 취약점 | Alerts 24h / Critical alerts / High alerts / Vulns |
| `admin.ov.col.time` / `source` / `severity` / `message` / `detected` / `package` / `hosts` / `last_sync` / `entity` / `count` | 시각 / 소스 / 심각도 / 메시지 / 탐지일 / 패키지 / 호스트 수 / 마지막 동기화 / 종류 / 건수 | Time / Source / Severity / Message / Detected / Package / Hosts / Last sync / Type / Count |
| `admin.ov.col.lag` / `sla` | 마지막 성공 / 기준(SLA) | Last success / SLA |
| `admin.ov.scan_artifacts` | 이미지 대상 {n} | {n} image targets |
| `admin.ov.saved_sub` | 정규화 {env} · 저장 {save} | {env} normalized · {save} saved |
| `admin.ov.entity.alert` / `vulnerability` / `query_result` / `observation` / `host` | 경보 / 취약점 / 질의 결과 / 관측 / 호스트 | Alert / Vulnerability / Query result / Observation / Host |
| `admin.ov.health.checks_sub` | 통과 {pass} · 실패 {fail} · 경고 {warn} | {pass} pass · {fail} fail · {warn} warning |
| `admin.ov.health.incidents` | 인시던트 | Incidents |
| `admin.onb.progress` | 진행 {done}/{total} | {done}/{total} done |
| `admin.onb.all_done` | 온보딩을 마쳤어요. | Onboarding complete. |
| `admin.onb.kind.pull` / `push` | 가져오기 / 받기 | Pull / Push |
| `admin.onb.col.connector` / `maturity` / `last_sync` / `missing` / `actions` | 커넥터 / 성숙도 / 마지막 동기화 / 빠진 설정 / 동작 | Connector / Maturity / Last sync / Missing settings / Actions |
| `admin.onb.records` | 레코드 {n} | {n} records |
| `admin.onb.secret.MORI_INGEST_URL` | MORI 공개 주소(결과를 보낼 곳). 없으면 워크플로가 전송을 건너뛰어요. | Public MORI URL (where results are sent). Without it the workflow skips the upload. |
| `admin.onb.secret.MORI_INGEST_TOKEN` | 정적 토큰 인증을 쓸 때만. OIDC(권장)만 쓰면 생략할 수 있어요. | Only for static-token auth. Skip it if you use OIDC (recommended). |

- `admin.ov.entity.*` 의 값 목록은 `recent_activity[].entity_type` · `overview_details.ingested_records[].entity_type` 의 실제 값으로 확정한다(데모에서 본 것: `query_result`; 나머지는 `payloads.py` 에서 확인). 모르는 값은 원문이 나온다.
- 한국어 값만 바꾸는 키(**기존 줄을 고친다**): `admin.h.diagnostics` → "시스템 진단 · 데이터 현황 · 수집기 상태", `admin.h.phase2_health` → "데이터 현황", `admin.h.collector_health` → "수집기 상태"(ko 값이 영어), `admin.h.latest_status` → "호스트 최신 상태"(영어), `admin.h.risk_summary` → "호스트별 위험 요약"(영어), `admin.h.recent_activity` → "최근 활동"(영어), `admin.actions.refresh` → "새로고침"(영어 `Refresh Dashboard`), `admin.s.bn.overview` → "현황"(영어 `Overview`). 6단계 D8 의 제목과 같은 말이다.
- **지금 ko 값이 영어인 키 16개**(전수): `admin.actions.query_guide` · `admin.actions.refresh` · `admin.h.source_coverage` · `admin.h.collector_health` · `admin.h.latest_status` · `admin.h.risk_summary` · `admin.h.recent_activity` · `admin.h.quick_actions` · `admin.h.nlq` · `admin.h.query_builder` · `admin.h.request_response` · `admin.s.btn.critical_csv`(조치 탭 — 그대로) · `admin.s.bn.overview` · `admin.s.bn.compliance` · `admin.s.bn.triage` · `admin.s.dlg.nlq_guide_title`. 설정 쪽은 §2-5.
- 쓰지 않게 되는 키(grep 후 ko · en 같이 삭제): `admin.h.source_coverage` · `admin.s.sub.source_coverage` · `admin.strip.sources` · `admin.strip.ok` · `admin.strip.hosts` · `admin.strip.offline` · `admin.dyn.sub.healthy` · `admin.dyn.host_word` · `admin.dyn.scan_artifacts` · `admin.dyn.no_sync_record` · `admin.dyn.none_source_alias` · `admin.dyn.elapsed` · `admin.dyn.metric.pending_icon` · `admin.dyn.metric.not_checked` · `admin.dyn.col.not_checked` · `onboarding.progress` · `onboarding.done` · `onboarding.pending` · `onboarding.next`(stepper 가 `ui.step.*` 를 쓴다 — 전환 목록에서 쓰면 남긴다) · `onboarding.state.*`(→ `ui.status.connector.*`; **`tests/test_i18n_keys.py:39` 가 이 키를 검사하므로 테스트도 같이 고친다**) · `onboarding.posture.*` · `onboarding.scan.ready`.

---

## 2. 설정 (`atab_settings`) — admin 만

### 2-1. 지울 색 · 인라인

- 템플릿(hex 6 · style 18): Webhook 목록 `margin-bottom`(:154) · 2열 grid(:155) · 가이드 `textarea` `min-height:280px;font-family:monospace`(:180) · `details` · `summary` 인라인(:189-191, hex 2) · 안쪽 padding(:193) · 링크 색(:194 · :201) · `h3 style=…color:#1F2328` **4번**(:196 · :200 · :216 · :232) · `section style="margin-bottom:18px"` 3번 · 질의 2열 grid(:217).
- JS(hex 3 · style 6 · on* 2): `loadWebhooks` 의 버튼 2개(:1354-1355) · `word-break`(:1352), `renderQueryResult` 의 `mono` 인라인(:975) · 상태 줄 `margin-top`(:980).

### 2-2. 목표 마크업 (`_ATAB_SETTINGS_HTML` 뼈대)

```html
    <!-- ── Tab: 설정 ── #redesign-georu 7단계: 하위 탭 4개(.ui-tabs) — 대시보드 기본값 · 알림 연동 · 가이드 편집 · 개발 도구 -->
    <div class="atab-panel" id="atab_settings">
      <div class="ui-tabs" id="set_tabs" role="tablist" aria-label="설정" data-i18n-aria="admin.tab.settings">
        <button type="button" role="tab" id="set_tab_prefs" aria-controls="set_panel_prefs" aria-selected="true" data-set-tab="prefs" data-i18n="admin.set.tab.prefs">대시보드 기본값</button>
        <button type="button" role="tab" id="set_tab_notify" aria-controls="set_panel_notify" aria-selected="false" tabindex="-1" data-set-tab="notify" data-i18n="admin.set.tab.notify">알림 연동</button>
        <button type="button" role="tab" id="set_tab_guides" aria-controls="set_panel_guides" aria-selected="false" tabindex="-1" data-set-tab="guides" data-i18n="admin.set.tab.guides">가이드 편집</button>
        <button type="button" role="tab" id="set_tab_dev" aria-controls="set_panel_dev" aria-selected="false" tabindex="-1" data-set-tab="dev" data-i18n="admin.set.tab.dev">개발 도구</button>
      </div>
      <section class="card subpanel" id="set_panel_prefs" role="tabpanel" aria-labelledby="set_tab_prefs"> … </section>
      <section class="card subpanel" id="set_panel_notify" role="tabpanel" aria-labelledby="set_tab_notify" hidden> … </section>
      <section class="card subpanel" id="set_panel_guides" role="tabpanel" aria-labelledby="set_tab_guides" hidden> … </section>
      <section class="card subpanel" id="set_panel_dev" role="tabpanel" aria-labelledby="set_tab_dev" hidden> … </section>
    </div>
```

하위 탭 공용 함수(권한 탭도 같이 쓴다, console.js "7단계 — 하위 탭" 블록):

```js
    function _bindSubTabs(navId, attr, onShow) {        // WAI-ARIA tabs: 클릭 · ←→ · Home · End, 로빙 tabindex
      const nav = document.getElementById(navId); if (!nav) return () => {};
      const tabs = () => Array.from(nav.querySelectorAll('[role="tab"]')).filter((t) => !t.hidden);
      const show = (name) => {
        tabs().forEach((t) => { const on = t.getAttribute(attr) === name; t.setAttribute('aria-selected', on ? 'true' : 'false'); t.tabIndex = on ? 0 : -1;
          const p = document.getElementById(t.getAttribute('aria-controls')); if (p) p.hidden = !on; });
        if (onShow) onShow(name);
      };
      nav.addEventListener('click', (e) => { const t = e.target.closest('[role="tab"]'); if (t) show(t.getAttribute(attr)); });
      nav.addEventListener('keydown', (e) => { const l = tabs(), i = l.indexOf(document.activeElement);
        const n = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: l.length - 1 }[e.key]; if (n === undefined || i < 0) return;
        e.preventDefault(); const t = l[(n + l.length) % l.length]; show(t.getAttribute(attr)); t.focus(); });
      return show;
    }
```

**유지 id(전부)**: `docs_portal_url` · `user_dashboard_cards` · `user_dashboard_sections` · `user_dashboard_asset_columns` · `user_dashboard_guides` · `save_dashboard_preferences` · `dashboard_preferences_status` · `webhooks_list` · `wh_name` · `wh_url` · `add_webhook` · `reload_webhooks` · `webhook_status` · `guide_edit_select` · `guide_edit_title` · `guide_edit_content` · `guide_edit_load` · `guide_edit_save` · `guide_edit_status` · `quick_queries` · `query_guide_link` · `nlp_text` · `guide_examples` · `interpret` · `run` · `download_csv` · `interpretation_hint` · `query_status` · `intent` · `time_range` · `host_id` · `hostname` · `severity` · `source` · `filters` · `reset` · `copy_payload` · `payload` · `result`. (console.js:10-42 가 모듈 맨 위에서 `getElementById` 로 잡고 리스너를 건다 — 하나라도 빠지면 `nlpTextEl.addEventListener`(:1091)에서 **스크립트 전체가 멈춘다**.)
**새 id**: `set_tabs` · `set_tab_*` · `set_panel_*` 각 4개, `wh_search_icon`(선택).

### 2-3. 조각별 목표

**(1) 대시보드 기본값** — `renderPreferenceGroup`:

```js
    function renderPreferenceGroup(container, labels, values, prefix) {     // 서명 · data-pref-key · id 규칙 유지 (readPreferenceGroup 그대로)
      container.className = 'ui-checks';
      container.innerHTML = Object.entries(labels).map(([key, label]) =>
        `<label class="ui-check" for="${prefix}_${escapeHtml(key)}"><input type="checkbox" id="${prefix}_${escapeHtml(key)}" data-pref-key="${escapeHtml(key)}"${values[key] !== false ? ' checked' : ''} />`
        + `<span>${escapeHtml(tt('admin.dyn.pref.' + prefix + '.' + key, label))}</span></label>`).join('');
    }
```
- 묶음 4개는 `<fieldset class="set-group"><legend data-i18n="admin.s.lbl.user_cards">…</legend><div id="user_dashboard_cards"></div></fieldset>`. `.row` · `.toggle-grid` · `.toggle-item` 은 뗀다.
- 문서 주소 `<div class="field"><label for="docs_portal_url" …>` + `<input id="docs_portal_url" type="url">`.
- 발: `<button id="save_dashboard_preferences" type="button" class="ui-btn primary">` + `<a href="/ui" class="ui-btn ghost">`. 결과는 `#dashboard_preferences_status`(`aria-live="polite"`)에 `_ownLine` 방식(4단계 `_ownLine`, 약 :1133 — `MoriUI.alert` 조각. 이름을 `_noteLine` 으로 바꿔 공용으로 쓴다).
- B9: 상태 글자를 키로(§2-5), B10: 저장 실패는 `_noteLine(dashboardPreferencesStatusEl, 'danger', detail)` 로 — `setResultError` 를 부르지 않는다.
- 부제에 "재시작하면 초깃값으로 돌아갑니다"가 이미 있다(서버 메모리에만 저장, `server.py:447`). `MoriUI.alert('info', …)` 로 눈에 띄게 한다.
- 사용자가 개인 설정을 저장했으면 이 기본값보다 그쪽이 우선한다(`routes/dashboard_prefs.py:29-35`) — 안내 한 줄(`admin.set.prefs.note`).

**(2) 알림 연동(Webhook)** — 목록을 공용 표로:

| 열 | 내용 |
|---|---|
| `admin.set.wh.col.name` 채널 | `escapeHtml(w.name)` |
| `admin.set.wh.col.url` 주소 | `<span class="mono">` + `_maskWebhook(w.url)`(D8: 앞 `scheme://host/` + 첫 경로 조각 4자 + `…` + 끝 4자) |
| `admin.dyn.col.created` 등록일 | `formatTime(w.created_at)` |
| 동작 | `<button class="ui-btn sm" data-wh-test>` 테스트 · `<button class="ui-btn sm ghost" data-wh-del>` 삭제 |

- `U.table(webhooksListEl, cols, { rows, empty: tt('admin.dyn.none_webhooks', …) })`. 행 버튼은 표 컨테이너 위임 + `tr[data-i]` 로 행을 찾는 4단계 방식(`_remVulnGrid` 참고)이나, `render` 안에서 `data-wh-id="${escapeHtml(w.id)}"` 를 쓴다. **`onclick="testWebhook('…', this)"` 는 없앤다.** `window.testWebhook` · `window.deleteWebhook`(:57-58)도 지운다.
- 삭제: `confirm()` → `await MoriUI.confirm({ title: tt('admin.set.wh.del_title', 'Webhook 삭제'), body: U.t('admin.set.wh.del_body', '"{name}" 로 더는 알림을 보내지 않아요.', {name: w.name}), danger: true, okLabel: tt('admin.dyn.delete', '삭제') })`.
- 테스트: 지금은 버튼 글자를 2초 바꾼다. → 버튼 잠금 + `#webhook_status` 에 `_noteLine`(성공 `success` / 실패 `danger` + 서버 `detail`). 실패 사유(`slack delivery failed: …`)가 지금은 버려진다(:1365).
- 추가 폼: `.ui-toolbar` 안에 `#wh_name` · `#wh_url`(`type="url"`, `.grow`) · `#add_webhook`(`.ui-btn.primary`) · `#reload_webhooks`(`.ui-btn.ghost`). `wh_url` 라벨 "Webhook URL" 은 키가 없다 → `admin.set.wh.url_label`.

**(3) 가이드 편집**:
- `#guide_edit_select` 의 `<option>` 을 템플릿에 박지 않고 JS 가 `userDashboardGuideLabels`(8종)로 채운다 — B8:
  `guideEditSelectEl.innerHTML = Object.entries(userDashboardGuideLabels).map(([id, ko]) => `<option value="${escapeHtml(id)}">${escapeHtml(tt('admin.dyn.pref.user_guide.' + id, ko))}</option>`).join('')`. 언어 전환 때 고른 값을 지키며 다시 채운다. `admin.s.gopt.*` 7개는 쓰는 곳이 없어진다.
- **B7**: `fetch('/guides/' + encodeURIComponent(id) + '?lang=ko')` — 편집 대상은 늘 한국어 원문이다. 영어판(`title_en/content_en`)은 이 화면에서 고칠 수 없음을 알린다: `MoriUI.alert('info', tt('admin.set.guide.lang_note', '여기서는 한국어 본문을 고쳐요. 저장하면 영어 화면에도 이 글이 그대로 보여요.'))`(`routes/guides.py:30` — `updated_at` 이 있으면 영어판으로 바꾸지 않는다).
- `<textarea id="guide_edit_content" class="set-md" spellcheck="false">`(높이 · 고정폭은 CSS).
- 저장 전 확인: 기본 내용(`updated_at` 이 null)을 처음 덮을 때만 `MoriUI.confirm`(위 안내 + "되돌리는 기능은 없어요"). 이미 고친 글은 바로 저장.
- 고친 뒤 저장하지 않고 다른 가이드를 고르면 내용이 사라진다 → 바뀐 상태(`_guideDirty`)면 `MoriUI.confirm`.
- 미리보기(pages §3-6 의 2열)는 **이번에 하지 않는다.** `renderMarkdownLite` 가 dashboard.js 안에 있어(약 :3233) 콘솔에서 못 쓴다. §1-7 후속(공용 파일)과 같이 `MoriUI.markdown` 으로 옮길 때 붙인다.

**(4) 개발 도구** — `<details>` 를 풀어 하위 탭 패널로:
- 소제목 4개는 `<h3 class="set-h" data-i18n="…">`. 2열 폼은 `<div class="set-grid">` + `.field`.
- 버튼: `#interpret` `.ui-btn` · `#run` `.ui-btn.primary` · `#download_csv` `.ui-btn.ghost` · `#reset` `.ui-btn.ghost` · `#copy_payload` `.ui-btn.ghost` — `data-i18n` 을 단다(D9).
- 빠른 질의 `#quick_queries` · 예시 `#guide_examples` · `#query_guide_list`: `<button class="ui-btn sm">`(`.ghost.chip` 대신). `renderQuickQueries` 의 `item.label` 은 서버가 한국어로만 준다 → 그대로(메모 — 영어 화면에 한국어가 남는다. `recommended_queries` 에 `label_en` 을 더하는 것은 서버 일).
- `loadCatalog`: `<option value="${escapeHtml(query.intent)}">`(S2d).
- `renderInterpretationHint`: `.guide-banner` → `MoriUI.alert(recognized === false ? 'warning' : 'info', warnings.map(escapeHtml).join('<br>'), { title, html: true })`.
- `renderQueryResult`: 요약은 `MoriUI.alert('info', summary)`, 결과는 `U.table(tableBox, [#, 소스(chip), 요약, 레코드 ID(mono)], { rows: evidence })` + `.count` "총 n건". `badgeClass` · `.result-badge.*` 색 구분은 없앤다(소스는 칩).
- B11: `showNoResultsAlert` 삭제. 0건이면 `setResultText` 대신 `resultEl.innerHTML = U.alert('info', summary || tt('admin.dyn.none_query_result', …))`.
- `setResultError`: `<pre class="ui-code">` + escape(JSON 원문이라 줄바꿈 유지).
- `#query_guide_modal`(console.py:83-92) → `.ui-modal`:

```html
  <dialog id="query_guide_modal" class="ui-modal" aria-labelledby="query_guide_title">
    <div class="m-head">
      <h2 id="query_guide_title" data-i18n="admin.s.dlg.nlq_guide_title">자연어 질의 가이드</h2>
      <form method="dialog"><button class="x" type="submit" id="query_guide_x" aria-label="닫기" data-i18n-title="ui.close" title="닫기"></button></form>
    </div>
    <div class="m-body">
      <p class="hint" id="query_guide_message" data-i18n="admin.dyn.guide_default_msg">…</p>
      <div class="guide-list" id="query_guide_list"></div>
    </div>
  </dialog>
```
  `openGuideModal` 은 처음 열 때 ✕ 아이콘(`U.icon('nav_close')`) · `U.backdropClose` 를 한 번 붙인다(대시보드 `openOverviewModal` 과 같은 방식). `#query_guide_message` 는 `data-i18n` 을 떼고 쓴다(언어 전환 때 기본 글자로 되돌아가지 않게).
- 계정 메뉴의 `#query_guide` 버튼(console.py:42) — 누르면 모달만 뜬다. 예시를 누르면 `nlpTextEl` 에 넣고 닫는데, 그때 설정 탭이 아니면 아무 일도 안 일어난 것처럼 보인다 → 예시를 고르면 `switchAdminTab('settings')` + `_setShow('dev')` 로 옮긴다. **admin 이 아니면 `#query_guide` 를 숨긴다**(설정 탭을 못 보는 역할).

### 2-4. 역할별 동작 (바뀌면 안 됨)

- 설정 탭은 admin 에게만 보인다(`_ADMIN_TAB_BY_ROLE`). `PUT /guides/{id}` 는 서버가 admin 만 허용(4단계). 나머지 저장 API 는 §5 로 막는다.
- **`initialize` 가 모든 역할에 대해 `loadDashboardPreferences` · `loadCatalog` · `loadWebhooks` · `loadGuideForEdit` 를 부른다**(B17). → 설정 탭 로더는 `switchAdminTab('settings')` 때 처음 한 번만(`_settingsLoaded`). `loadCatalog` 는 `populateFormFromPayload` 로 질의 폼을 채우므로 같이 옮긴다.

### 2-5. i18n ("7단계 — 설정" 블록)

| 키 | ko | en |
|---|---|---|
| `admin.set.tab.prefs` / `notify` / `guides` / `dev` | 대시보드 기본값 / 알림 연동 / 가이드 편집 / 개발 도구 | Dashboard defaults / Notifications / Guide editor / Developer tools |
| `admin.dyn.pref.user_card.<7>` | §1-9 `admin.ov.card.*` 와 같은 말 | 같은 말 |
| `admin.dyn.pref.user_section.security_hero` / `infra_status` / `fleet_status` / `zabbix_status` / `trivy_status` / `source_coverage` / `latest_status` / `risk_summary` / `recent_activity` | 보안 요약 / 인프라 현황 (24h/12h) / PC 자산 (Fleet) / 서버 자산 현황 / 취약점 현황 / 수집 소스 현황 / 호스트 최신 상태 / 호스트별 위험 요약 / 최근 활동 | Security overview / Infra status (24h/12h) / PC assets (Fleet) / Server assets / Vulnerabilities / Source coverage / Latest host status / Risk summary / Recent activity |
| `admin.dyn.pref.user_guide.risk_methodology` | 위험성 평가 기준 | Risk assessment method |
| `admin.set.prefs.loading` / `loaded` / `saving` / `saved` / `load_fail` / `save_fail` | 설정을 불러오는 중… / (비움 — 성공은 조용히) / 저장 중… / 저장했습니다. 새 기본값은 개인 설정이 없는 사용자에게 적용돼요. / 설정을 불러오지 못했습니다 / 저장하지 못했습니다 | Loading settings… / — / Saving… / Saved. New defaults apply to users without personal settings. / Couldn't load settings / Couldn't save |
| `admin.set.prefs.note` | 서버를 다시 시작하면 초깃값으로 돌아가요. | These reset to defaults when the server restarts. |
| `admin.set.wh.col.name` / `col.url` / `url_label` | 채널 / 주소 / Webhook 주소 | Channel / URL / Webhook URL |
| `admin.set.wh.del_title` / `del_body` | Webhook 삭제 / "{name}" 로 더는 알림을 보내지 않아요. | Delete webhook / Alerts will no longer be sent to "{name}". |
| `admin.set.wh.test_ok` / `test_fail` | 테스트 메시지를 보냈습니다. / 보내지 못했습니다 | Test message sent. / Couldn't send |
| `admin.set.guide.lang_note` | 여기서는 한국어 본문을 고쳐요. 저장하면 영어 화면에도 이 글이 그대로 보여요. | You are editing the Korean text. Once saved, English users see this text too. |
| `admin.set.guide.overwrite_title` / `overwrite_body` | 기본 내용 덮어쓰기 / 기본 가이드를 이 내용으로 바꿔요. 되돌리는 기능은 없어요. | Overwrite the default guide / This replaces the built-in guide. There is no undo. |
| `admin.set.guide.discard_title` / `discard_body` | 저장하지 않은 내용 / 고친 내용이 사라져요. 계속할까요? | Unsaved changes / Your edits will be lost. Continue? |
| `admin.set.dev.btn.interpret` / `run` / `csv` / `reset` / `copy` | 해석만 / 질의 실행 / CSV 내려받기 / 초기화 / 요청 복사 | Interpret / Run query / Download CSV / Reset / Copy payload |
| `admin.set.dev.lbl.intent` / `request` / `response` | 의도(intent) / 요청 본문 / 응답 | Intent / Request payload / Response |
| `admin.set.dev.st.*` (23종) | `catalog_loaded`("질의 {n}종을 불러왔습니다") · `catalog_fail` · `payload_ready` · `guide_loaded` · `quick_loaded` · `interpreting` · `interpreting_before` · `interpret_fail` · `interpret_guide` · `interpret_hints` · `interpret_done` · `running` · `query_fail` · `no_results` · `done` · `csv_checking` · `csv_skipped` · `csv_fail` · `csv_started`("{file} 내려받기를 시작했습니다") · `reset` · `copied` · `copy_fail` | 지금 박혀 있는 영어 글자를 문장으로 다듬어 en 값으로 |
| `admin.set.dev.col.no` / `record_id` | # / 레코드 ID | # / Record ID |

- 값만 바꾸는 키(ko 가 영어): `admin.actions.query_guide` → "질의 가이드", `admin.h.quick_actions` → "빠른 질의", `admin.h.nlq` → "자연어 질의", `admin.h.query_builder` → "구조화 질의", `admin.h.request_response` → "요청 / 응답", `admin.s.dlg.nlq_guide_title` → "자연어 질의 가이드".
- `admin.dyn.pref.user_card.*` · `user_section.*` · `user_guide.*` · `user_asset_col.*` 는 합성 키다 → §7 I1 이 `_common.py` 의 라벨 dict 4개로 검사한다.
- 쓰지 않게 되는 키: `admin.s.gopt.*` 7개, `admin.s.devtools_tag` · `admin.s.sub.devtools`(하위 탭이 되면서 문장을 줄인다 — 남겨도 됨), `admin.dyn.success_check` · `fail_check` · `error_check` · `sending`(테스트 버튼 글자), `admin.dyn.confirm_delete_webhook`, `admin.dyn.default_content`(가이드 상태 → `MoriUI.chip`).

---

## 3. 권한 관리 (`atab_access`) — **단독 작업**

### 3-1. 지울 색 · 인라인

- 템플릿(hex 7 · style 19 · on* 1): `.actions margin-bottom` 2(:249 · :328), LDAP 머리 `h2 style` · 배지 색(:259-260), 추가 폼 `display:none;gap…` + 입력칸 `width:130/120/160/140px` 4 + 버튼 인라인 2 + `onclick="ldapAddUser()"`(:263-270), 목록 grid/flex 3(:279 · :290 · :331), 계정 수집 flex · label 2 · 안내 띠(`border-left:3px` + hex 3) · `pre`(hex 3)(:301-316).
- JS: §0-2 권한 줄 전부(hex 51 · style 44 · on* 7 · `.style.` 24).

### 3-2. 목표 마크업 (`_ATAB_ACCESS_HTML` 뼈대)

```html
    <!-- ── Tab: 권한 관리 ── #redesign-georu 7단계: 하위 탭 4개. 저장은 전부 "바뀐 것 확인 → 저장"(잠김 방지, §3-8) -->
    <div class="atab-panel" id="atab_access">
      <div class="ui-tabs" id="acc_tabs" role="tablist" aria-label="권한 관리" data-i18n-aria="admin.tab.access">
        <button type="button" role="tab" id="acc_tab_signup" aria-controls="acc_panel_signup" aria-selected="true" data-acc-tab="signup"><span data-i18n="admin.acc.tab.signup">가입 요청</span> <span class="cnt" id="acc_signup_cnt" hidden></span></button>
        <button type="button" role="tab" id="acc_tab_users" aria-controls="acc_panel_users" aria-selected="false" tabindex="-1" data-acc-tab="users" data-i18n="admin.acc.tab.users">사용자 (LDAP)</button>
        <button type="button" role="tab" id="acc_tab_tabs" aria-controls="acc_panel_tabs" aria-selected="false" tabindex="-1" data-acc-tab="tabs" data-i18n="admin.acc.tab.tabs">탭 권한</button>
        <button type="button" role="tab" id="acc_tab_policy" aria-controls="acc_panel_policy" aria-selected="false" tabindex="-1" data-acc-tab="policy" data-i18n="admin.acc.tab.policy">계정 정책</button>
      </div>

      <section class="card subpanel" id="acc_panel_signup" role="tabpanel" aria-labelledby="acc_tab_signup">
        <header class="row-between"><h2 data-i18n="admin.h.signup_requests">가입 요청 관리</h2>
          <button id="reload_signup_requests" type="button" class="ui-btn ghost sm" data-i18n="admin.s.btn.refresh">새로고침</button></header>
        <div class="subtext" data-i18n="admin.s.sub.signup_requests">…</div>
        <div id="signup_requests_status" aria-live="polite"></div>
        <div id="signup_requests_list"></div>
      </section>

      <section class="card subpanel" id="acc_panel_users" role="tabpanel" aria-labelledby="acc_tab_users" hidden>
        <header class="row-between"><h2 data-i18n="admin.h.ldap">LDAP 사용자 관리</h2><span id="ldap_status_badge"></span></header>
        <div class="subtext" data-i18n="admin.s.sub.ldap">…</div>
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

      <section class="card subpanel" id="acc_panel_tabs" role="tabpanel" aria-labelledby="acc_tab_tabs" hidden>
        <h2 data-i18n="admin.h.role_perms">역할별 탭 권한 관리</h2>
        <div class="subtext" data-i18n="admin.s.sub.role_perms">…</div>
        <div id="roleperm_list"></div>
        <div class="acc-foot">
          <span id="roleperm_dirty" class="acc-dirty" aria-live="polite"></span>
          <button id="reload_roleperm" type="button" class="ui-btn ghost" data-i18n="admin.acc.revert">되돌리기</button>
          <button id="save_roleperm" type="button" class="ui-btn primary" disabled data-i18n="admin.s.btn.save">저장</button>
        </div>
        <div id="roleperm_status" aria-live="polite"></div>
        <hr class="acc-sep" />
        <header class="row-between"><h2 data-i18n="admin.h.user_tabs">유저별 대시보드 탭 관리</h2>
          <button id="reload_usertab" type="button" class="ui-btn ghost sm" data-i18n="admin.s.btn.refresh">새로고침</button></header>
        <div class="subtext" data-i18n="admin.s.sub.user_tabs">…</div>
        <div id="usertab_status" aria-live="polite"></div>
        <div id="usertab_list"></div>
      </section>

      <section class="card subpanel" id="acc_panel_policy" role="tabpanel" aria-labelledby="acc_tab_policy" hidden>
        <h2 data-i18n="admin.h.acct_roles">계정 거버넌스 열람 역할</h2>
        <div class="subtext" data-i18n="admin.s.sub.acct_roles">…</div>
        <div id="acctrole_list" class="ui-checks"></div>
        <div class="acc-foot">
          <button id="reload_acctrole" type="button" class="ui-btn ghost" data-i18n="admin.acc.revert">되돌리기</button>
          <button id="save_acctrole" type="button" class="ui-btn primary" disabled data-i18n="admin.s.btn.save">저장</button>
        </div>
        <div id="acctrole_status" aria-live="polite"></div>
        <hr class="acc-sep" />
        <h2 data-i18n="admin.h.acct_collect">계정 수집</h2>
        <div class="subtext" data-i18n="admin.s.sub.acct_collect">…</div>
        <div class="acc-collect">
          <label class="ui-check"><input type="checkbox" id="acctcol_enabled" /><span data-i18n="admin.s.lbl.acct_collect_on">계정 수집 사용</span></label>
          <div class="field inline"><label for="acctcol_source" data-i18n="admin.s.lbl.acct_collect_src">수집 경로</label>
            <select id="acctcol_source"> …옵션 2개 그대로… </select></div>
        </div>
        <div id="acctcol_hint" hidden>
          <div id="acctcol_hint_text"></div>
          <pre id="acctcol_cmd" class="ui-code"></pre>
        </div>
        <div class="acc-foot">
          <button id="reload_acctcol" type="button" class="ui-btn ghost" data-i18n="admin.acc.revert">되돌리기</button>
          <button id="save_acctcol" type="button" class="ui-btn primary" disabled data-i18n="admin.s.btn.save">저장</button>
        </div>
        <div id="acctcol_status" aria-live="polite"></div>
      </section>
    </div>

    <!-- LDAP 사용자 추가 모달 (atab_access 밖 — 자산 모달과 같은 자리) -->
    <dialog id="ldap_add_modal" class="ui-modal" aria-labelledby="ldap_add_title">
      <div class="m-head"><h2 id="ldap_add_title" data-i18n="admin.acc.ldap.add_title">LDAP 사용자 추가</h2>
        <button type="button" class="x" id="ldap_add_x" aria-label="닫기" data-i18n-title="ui.close" title="닫기"></button></div>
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
```

- **유지 id**: `atab_access` · `signup_requests_list` · `signup_requests_status` · `reload_signup_requests` · `ldap_status_badge` · `ldap_add_form` · `ldap_new_uid` · `ldap_new_cn` · `ldap_new_mail` · `ldap_new_pw` · `ldap_new_role` · `reload_ldap_users` · `ldap_users_list` · `ldap_users_status` · `roleperm_list` · `save_roleperm` · `reload_roleperm` · `roleperm_status` · `acctrole_list` · `save_acctrole` · `reload_acctrole` · `acctrole_status` · `acctcol_enabled` · `acctcol_source` · `acctcol_hint` · `acctcol_cmd` · `save_acctcol` · `reload_acctcol` · `acctcol_status` · `usertab_list` · `reload_usertab` · `usertab_status`. 체크박스 속성 `data-role` · `data-tab` · `data-acctrole` 도 그대로(저장 리스너가 읽는다).
- **새 id**: `acc_tabs` · `acc_tab_*` · `acc_panel_*` 각 4 · `acc_signup_cnt` · `ldap_search` · `ldap_search_icon` · `ldap_count` · `ldap_new_btn` · `ldap_add_modal` · `ldap_add_title` · `ldap_add_x` · `ldap_add_cancel` · `ldap_add_submit` · `ldap_add_status` · `roleperm_dirty` · `acctcol_hint_text`.
- **없어지는 id**: 가입 요청 행의 `surole_<id>` · `supw_<id>`(→ 승인 모달), 사용자 탭의 `usertab_row_<name>` · `usertab_status_<name>`(→ 편집 모달). 초기 비밀번호 칸이 `type="text"` 였던 것을 `password` 로 바꾼다(어깨너머 노출).
- `<span class="cnt">` 용 CSS(`.ui-tabs .cnt`)가 components.css 에 없으면 §6 에 더한다.
- **admin 전용 표시(B12)**: `#acc_tab_users` · `#acc_tab_policy` 와 그 패널은 `_adminCurrentRole !== 'admin'` 이면 `hidden`(탭 버튼도). 로더도 부르지 않는다. security 는 "가입 요청 · 탭 권한" 두 탭만 본다 — 지금도 그 둘만 실제로 동작한다.

### 3-3. 가입 요청 (`loadSignupRequests` · 승인 모달) — **S1 수정**

```js
    let _signupGrid = null;
    async function loadSignupRequests() {
      const U = window.MoriUI; if (!signupListEl) return;
      if (U && !_signupGrid) signupListEl.innerHTML = U.loading(2);
      try {
        const res = await fetch('/auth/signup-requests');
        if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'HTTP ' + res.status);
        const reqs = ((await res.json()).requests || []).filter((r) => r.status === 'pending');    // 대기만 (지금과 같음)
        const cnt = document.getElementById('acc_signup_cnt'); if (cnt) { cnt.textContent = reqs.length; cnt.hidden = !reqs.length; }
        if (!U) { signupListEl.textContent = String(reqs.length); return; }
        const opts = { rows: reqs, empty: tt('admin.dyn.none_signup_pending', '처리할 가입 요청이 없습니다.'), caption: tt('admin.h.signup_requests', '가입 요청 관리') };
        _signupGrid = U.table(signupListEl, [
          { key: 'name', label: tt('admin.acc.su.col.applicant', '신청자'), sortable: true,
            render: (r) => `<strong>${escapeHtml(r.name)}</strong><span class="sub mono">@${escapeHtml(r.username || '-')}</span>` },
          { key: 'email', label: tt('admin.s.lbl.email', '이메일'), render: (r) => escapeHtml(r.email) },
          { key: 'department', label: tt('admin.acc.su.col.dept', '부서'), render: (r) => escapeHtml(r.department || '-') },
          { key: 'reason', label: tt('admin.acc.su.col.reason', '사유'), render: (r) => `<span class="clip wide" title="${escapeHtml(r.reason || '')}">${escapeHtml(r.reason || tt('admin.dyn.no_reason', '(사유 없음)'))}</span>` },
          { key: 'created_at', label: tt('admin.dyn.col.created', '요청일'), sortable: true, cls: 'muted nowrap', render: (r) => escapeHtml(formatTime(r.created_at)) },
          { key: '_act', label: tt('admin.onb.col.actions', '동작'), cls: 'nowrap',
            render: () => `<button type="button" class="ui-btn sm primary" data-su="approve">${escapeHtml(tt('admin.dyn.approve', '승인'))}</button> <button type="button" class="ui-btn sm ghost" data-su="reject">${escapeHtml(tt('admin.dyn.reject', '거절'))}</button>` },
        ], opts);
      } catch (e) { if (U) U.errorInto(signupListEl, e.message, loadSignupRequests); else signupListEl.textContent = e.message; }
    }
```

- 행 버튼은 `signupListEl` 위임: `e.target.closest('[data-su]')` → `tr[data-i]` 로 행 객체를 찾는다(4단계 `_ownerGrid` 방식 — `U.table` 이 `tr` 에 넣는 `data-i` 를 쓴다). **id 를 HTML 속성에 넣어 JS 문자열로 되읽지 않는다.**
- **승인** `_approveSignup(r)`: `MoriUI.modal({ title: tt('admin.acc.su.approve_title', '가입 승인'), body: <폼 Node>, actions: [취소(ghost), 승인(primary, value: (dlg) => …)] })`.
  - 본문: `dl.ui-desc`(신청자 · 아이디 · 이메일 · 부서 · 사유 — 전부 `textContent`) + `.field` 역할 `<select>`(기본 `user`) + `.field` 초기 비밀번호(`type="password"`, placeholder `admin.dyn.signup.pw_ph`) + 안내 칸.
  - 역할 목록: `_adminCurrentRole === 'admin' ? 6종 : admin 을 뺀 5종`(D2).
  - **역할이 `admin` · `security` 면** 폼 안에 `MoriUI.alert('warning', tt('admin.acc.su.priv_warn', '이 역할은 권한 관리 화면을 쓸 수 있어요. 신청자를 확인했나요?'))` 를 보이고, 승인 버튼 글자를 `admin.acc.su.approve_as`("{role} 로 승인")로 바꾼다.
  - 승인 버튼의 `value` 함수는 `PATCH` 를 직접 보내지 않고 `{role, password}` 를 돌려준다. 모달이 닫힌 뒤 `handleSignupRequest(r, 'approved', {role, password})`.
- **결과(1회 표시 비밀번호)**: 성공하면 `MoriUI.modal({ title: tt('admin.dyn.approve_done', '승인 완료'), dismissible: false, body: Node, actions: [{ label: tt('admin.acc.su.pw_done', '전달했어요'), kind: 'primary', value: true }] })`. 본문은 `dl.ui-desc`(아이디 · 역할 칩 · 계정 위치 `backend` → `admin.acc.su.backend.ldap|local`) + `<pre class="ui-code">` 초기 비밀번호 + `[복사]`(`ui.copy` → `ui.copied`) + `MoriUI.alert('warning', tt('admin.dyn.signup.copy_note', …))`. **모든 값은 `textContent`**(S2b). `dismissible: false` 인 이유: 바깥을 잘못 눌러 닫으면 비밀번호를 다시 볼 방법이 없다.
- **거절** `_rejectSignup(r)`: `MoriUI.confirm({ title: tt('admin.acc.su.reject_title', '가입 요청 거절'), body: U.t('admin.acc.su.reject_body', '{name}({email}) 님의 요청을 거절해요. 신청자에게 따로 알리지 않아요.', r), danger: true, okLabel: tt('admin.dyn.reject', '거절') })`.
- `handleSignupRequest(r, status, extra)` — 서명이 바뀐다(`id` → 행 객체). `window.handleSignupRequest`(:59)는 지운다. 진행 · 실패는 `_noteLine(signupStatusEl, …)`. 409("이미 존재하는 계정") · 502("LDAP 계정 생성 실패") 의 `detail` 을 그대로 보인다.
- 로컬 계정으로 만들어지면(LDAP 꺼짐) **서버를 다시 시작하면 계정이 사라진다**(`local_users` 는 메모리, `routes/auth.py:259`). 결과 모달에 `backend === 'local'` 일 때 `MoriUI.alert('info', tt('admin.acc.su.local_note', '로컬 계정이라 서버를 다시 시작하면 사라져요. 계속 쓰려면 LDAP 을 켜세요.'))`.

### 3-4. LDAP 사용자 (`loadLdapUsers` · 추가 · 삭제 · 비밀번호 · 역할)

- 상태: `#ldap_status_badge.innerHTML = U.statusBadge('service', st.enabled ? 'enabled' : 'disabled')` + 켜졌으면 `<span class="sub mono">` `url · base_dn`(textContent).
- 꺼짐: 툴바 `hidden`, 목록 = `U.empty(tt('admin.dyn.ldap.off_note', …))`. `/admin/ldap/users` 를 **부르지 않는다**(지금도 안 부른다 — 409 를 피함).
- 403(admin 아님): 탭 자체를 숨기므로(§3-2) 오지 않는다. 그래도 오면 `U.alert('warning', tt('admin.acc.admin_only', 'admin 만 볼 수 있어요.'))` — **"세션 만료" 글자를 쓰지 않는다**(B12). 401 만 `admin.dyn.ldap.reauth`.
- 표 `U.table(ldapListEl, …)`: 아이디 `<span class="mono">uid</span>` + 본인이면 `U.chip(tt('admin.acc.me', '나'))` · 이름 `cn` · 메일 · **MORI 역할** `<select class="acc-role" data-ldap-role aria-label="…">`(옵션은 `_ldapRoles`, escape) · 동작 `[비밀번호 재설정]`(`data-ldap="pw"`) `[삭제]`(`data-ldap="del"`, ghost). 검색 `#ldap_search` 는 uid · cn · mail 을 걸러 `setRows`.
- **추가**: `#ldap_new_btn` → `#ldap_add_modal.showModal()`. `#ldap_add_submit` 이 기존 `ldapAddUser()`(본문 그대로, 상태는 `#ldap_add_status` 에 `_noteLine`). 성공하면 닫고 `loadLdapUsers()` + `_noteLine(ldapStatusMsgEl, 'success', …)`. `#ldap_new_role` 옵션은 JS 가 `_ldapRoles` 로 채운다(템플릿에 박힌 6개 삭제). `window.ldapAddUser` 삭제.
- **삭제** `ldapDeleteUser(u)`: `MoriUI.confirm({ danger: true, title: tt('admin.acc.ldap.del_title', 'LDAP 사용자 삭제'), body: U.t('admin.acc.ldap.del_body', '{uid} 계정을 디렉터리에서 지워요. 같은 LDAP 을 쓰는 Grafana · Zabbix · Fleet 로그인도 같이 막혀요. 되돌릴 수 없어요.', u), okLabel: tt('admin.dyn.delete', '삭제') })`.
- **비밀번호 재설정** `ldapResetPw(u)`: `prompt()` → `MoriUI.modal` 폼(새 비밀번호 `type="password"` + 다시 입력, 둘이 다르거나 비면 저장 버튼의 `value` 함수가 `undefined` 를 돌려 모달을 닫지 않고 `.field` 아래 오류 글자를 보인다 — 4단계 `editScopeTags` 모달과 같은 방식).
- **역할 변경** `ldapSetRole(u, role, selectEl)`: `change` 때 바로 보내지 않는다. `MoriUI.confirm({ title: tt('admin.acc.ldap.role_title', '역할 변경'), body: U.t('admin.acc.ldap.role_body', '{uid}: {from} → {to}. 다음 로그인부터 적용돼요.', …), danger: <admin 을 떼거나 admin 을 줄 때> })`. 취소하면 `selectEl.value = u.role` 로 되돌린다. 실패해도 되돌린다(지금은 실패해도 select 가 바뀐 채 남는다).
- **잠김 방지 가드**(§3-8 L3 · L4): 본인 행은 역할 select · 삭제 버튼을 `disabled` + `title`. uid 가 로컬 내장 계정 이름(`admin` 포함 — `/admin/user-tab-permissions` 의 사용자 중 LDAP 목록에 없는 이름)과 같으면 추가 · 역할 변경 · 삭제를 막는다.
- `window.loadLdapUsers` · `ldapDeleteUser` · `ldapResetPw` · `ldapSetRole`(:1596-1644) 전역 노출 삭제.

### 3-5. 역할별 탭 권한 (`loadRolePermissions` + 저장) — 행렬 표

```js
    let _rolePermSaved = {};                    // 서버에서 받은 값 (바뀐 것 비교 · 되돌리기)
    function _rolePermRead() {                  // 화면 → {role: [tab…]} (admin 은 보내지 않는다)
      const out = {}; ROLE_PERM_ROLES.forEach((r) => { out[r.key] = []; });
      document.querySelectorAll('#roleperm_list input[type=checkbox][data-role]:not(:disabled)').forEach((cb) => { if (cb.checked) out[cb.dataset.role].push(cb.dataset.tab); });
      return out;
    }
    function _rolePermDiff() {                  // [{role, added[], removed[]}]
      const cur = _rolePermRead();
      return ROLE_PERM_ROLES.map((r) => { const a = _rolePermSaved[r.key] || [], b = cur[r.key];
        return { role: r.key, added: b.filter((t) => !a.includes(t)), removed: a.filter((t) => !b.includes(t)), empty: !b.length }; })
        .filter((d) => d.added.length || d.removed.length);
    }
```

표(직접 그린다 — 정렬 · 쪽 나눔이 필요 없고, `U.table` 은 다시 그릴 때 체크 상태를 잃는다):

```html
<div class="ui-table-wrap"><table class="ui-table acc-matrix">
  <caption class="ui-sr-only">역할별 탭 권한</caption>
  <thead><tr><th scope="col">역할</th><th scope="col">대시보드</th> … 탭 6개 … </tr></thead>
  <tbody>
    <tr class="locked"><th scope="row">관리자 (admin) <span class="ui-chip"><b>항상 전체</b></span></th>
      <td><input type="checkbox" checked disabled aria-label="관리자 · 대시보드" /></td> …</tr>
    <tr><th scope="row">보안담당자 (security)</th>
      <td><input type="checkbox" data-role="security" data-tab="dashboard" checked aria-label="보안담당자 · 대시보드" /></td> …</tr>
  </tbody></table></div>
```

- admin 행은 **보여 주되 잠근다**(`disabled`, `data-role` 없음 → `_rolePermRead` 에 안 잡힘). 지금은 admin 행이 아예 없어서 "admin 은 어떻게 되나"를 알 수 없다. 서버 응답에는 `admin` 이 있다.
- `change` 마다 `_rolePermDiff()` 로 `#save_roleperm.disabled = !diff.length`, `#roleperm_dirty` 에 `U.t('admin.acc.dirty', '바뀐 칸 {n}개 — 아직 저장하지 않았어요', {n})`. 바뀐 칸에는 `td.changed`(왼쪽 포인트 선).
- **저장**: ① 탭이 0개가 된 역할이 있으면 **막는다** — `_noteLine(…, 'danger', U.t('admin.acc.role_empty', '{role} 역할에 탭이 하나도 없어요. 하나 이상 남겨 주세요.'))`(§3-8 L1) ② `MoriUI.confirm({ title: tt('admin.acc.role_confirm_title', '탭 권한 저장'), html: true, body: <바뀐 것 목록>, danger: diff.some((d) => d.removed.length) })` — 목록은 `<ul>` 에 역할마다 `＋ 알림 분류 · － 인시던트`(탭 이름은 `tt(tab.labelKey, tab.label)`, 전부 escape) + `admin.dyn.roleperm_saved` 의 "다시 로그인하면 적용" 안내 ③ `POST /admin/role-permissions`(본문 = `_rolePermRead()` — 지금과 **같은 모양**: admin 을 뺀 5개 역할 전부) ④ 성공하면 `_rolePermSaved = 응답.permissions`, 버튼 잠금, `_noteLine('success', …)`.
- `#reload_roleperm`("되돌리기"): 바뀐 것이 있으면 확인 없이 서버 값으로 다시 그린다(지금의 "새로고침"과 같은 동작, 글자만 바뀜).
- 저장하지 않고 다른 콘솔 탭 · 하위 탭으로 가면: 바뀐 것은 DOM 에 남는다(`loadRolePermissions` 를 **탭에 들어올 때마다 다시 부르지 않는다** — 지금은 `switchAdminTab('access')` 마다 다시 받아 고치던 것이 사라진다). 처음 한 번 + 되돌리기 + 언어 전환(이때는 `_rolePermRead()` 값을 지켜서 다시 그림).
- 실제 적용 시점(안내 문구가 틀리지 않게): `/auth/me` 가 요청마다 `role_permissions` 를 읽으므로(`routes/auth.py:299-302`) **재로그인이 아니라 `/ui` 를 새로 고치면 바로** 바뀐다. 문구를 "다음에 화면을 열 때부터"로 고친다(`admin.dyn.roleperm_saved` · `admin.dyn.saved_relogin` · `admin.s.sub.role_perms` 값 수정). 역할(role) 자체의 변경(LDAP)은 세션에 박혀 있어 재로그인이 맞다(`routes/auth.py:134-137`).

### 3-6. 사용자별 탭 (`loadUserTabPermissions`) — 표 + 편집 모달 (B13)

- 표 `U.table(usertab_list, …)`: 사용자 `<strong>` + 본인 칩 · 역할 `U.chip(_adminRoleLabel(u.role))` · 설정 `U.statusBadge('tab_override', u.has_override ? 'custom' : 'default', {small:true})` · 보이는 탭(지금 적용되는 목록을 칩으로 — `has_override ? u.user_tabs : u.role_default_tabs`) · 동작 `[편집]`(`data-ut="edit"`).
- **편집 모달** `_editUserTabs(u)`: `MoriUI.modal`, 본문 = `.ui-checks`(탭 6개, `data-utab`) + 역할 기본값과 다른 칸 표시 + 안내. 버튼: `[취소]` · `[역할 기본값으로]`(`has_override` 일 때만, ghost) · `[저장]`(primary).
  - 저장 `value` 함수: 0개면 닫지 않고 오류(§3-8 L1). 고른 목록이 **역할 기본값과 같으면** "개별 설정을 만들지 않고 역할 기본값을 따른다"로 처리한다 — `has_override` 면 `DELETE`, 아니면 아무것도 보내지 않는다(B13 의 "같은 값의 개별 설정" 방지).
  - 본인(`u.username === _adminMe`)을 고치면 `MoriUI.alert('warning', tt('admin.acc.ut.self_warn', '내 계정이에요. 뺀 탭은 사용자 대시보드에서 바로 안 보여요(관리 콘솔은 그대로 쓸 수 있어요).'))`.
- `POST /admin/user-tab-permissions/{username}` `{tabs}` · `DELETE …` 는 그대로. `encodeURIComponent(username)` 유지. `_onUserTabChange` · `_resetUserTabs` 는 `_saveUserTabs(u, tabs)` · `_resetUserTabsFor(u)` 로 바꾸고 `window.*` 노출(:1997 · :2011) 삭제. `setTimeout(…, 500)` 대신 `await loadUserTabPermissions()`.
- 초기화 `confirm()` → `MoriUI.confirm({ title: tt('admin.acc.ut.reset_title', '개별 설정 초기화'), body: U.t('admin.acc.ut.reset_body', '{user} 님은 역할({role}) 기본 탭을 따르게 돼요.', …) })`.
- 목록에 나오는 사람 = 로컬 계정 + **지금 로그인해 있는** 계정(`routes/rbac.py:46-53`). LDAP 사용자는 한 번 로그인했고 세션이 살아 있어야 보인다 → 부제에 한 줄(`admin.acc.ut.scope_note`: "로컬 계정과 지금 로그인한 사용자만 보여요."). `user` 역할 계정은 데모에 없다(목록 5명).

### 3-7. 계정 열람 역할 · 계정 수집

- **열람 역할** `loadAccountViewRoles`: `listEl.innerHTML = all.map((r) => `<label class="ui-check${locked ? ' locked' : ''}"><input type="checkbox" data-acctrole="${escapeHtml(r)}"${checked}${dis} /><span>…이름…</span>${locked ? U.chip(tt('admin.dyn.locked_short', '항상 포함')) : ''}</label>`)`. 저장 리스너는 지금처럼 `:checked` 를 모은다 — **`disabled` 인 admin 도 `:checked` 에 잡히므로 본문에 들어간다**(지금과 같음). 서버는 어차피 admin 을 앞에 붙인다.
  - 저장: 바뀐 것이 있을 때만 켜짐. **역할을 빼면** `MoriUI.confirm({ danger: true, body: U.t('admin.acc.vr.remove_body', '{roles} 역할은 계정 탭 · 호스트 상세의 계정 정보 · /accounts API 를 더는 볼 수 없어요.') })`, 더하기만 하면 일반 확인(`admin.acc.vr.add_body`: "{roles} 역할이 로컬 계정 목록(민감정보)을 볼 수 있게 돼요.").
- **계정 수집**:
  - `loadAccountCollection` 실패를 삼키지 않는다(B12): `_noteLine(statusEl, 'danger', …)` + 입력칸 `disabled`. 받은 값을 `_acctColSaved` 에 둔다.
  - 저장: **켜짐 → 꺼짐** 이면 `MoriUI.confirm({ danger: true, title: tt('admin.acc.col.off_title', '계정 수집 끄기'), body: tt('admin.acc.col.off_body', 'MORI 가 계정 데이터를 받지 않아요(/ingest/accounts 403). 이미 받은 데이터는 그대로 남아요. 계정 탭의 검토 결과가 더는 갱신되지 않아요.') })`. 그 밖은 바로 저장.
  - `_acctColRenderHint`: `hint.hidden = !show`. 명령 글자의 한국어 주석 두 줄을 키로(`admin.acc.col.cmd_comment` · `cmd_token_ph`). `#acctcol_hint_text` = `MoriUI.alert('info', tt('admin.s.acct_collect_script_hint', …))`. `[복사]` 버튼(선택).
- `window.loadAccountViewRoles` · `window.loadAccountCollection`(:1853 · :1904) 노출 삭제.

### 3-8. 잠김 방지 — 서버가 지키는 것 · 화면이 지킬 것

**서버가 이미 지키는 것**

| 무엇 | 어디 |
|---|---|
| 계정 열람 역할에 admin 은 **늘 포함**(저장 때 앞에 붙이고, 읽을 때도 한 번 더 붙임) | `accounts_gov.py:369`, `auth.py:120-129` `parse_account_view_roles` |
| LDAP 관리 · 열람 역할 · 계정 수집 저장은 admin 만 | `ldap_admin.py:33-36`, `accounts_gov.py:44-45` |
| 탭 id 는 허용 목록(6개)만 저장 | `rbac.py:36-40 · 70-74` |
| 가입 승인 역할은 6종만, 이미 있는 계정 이름은 409 | `routes/auth.py:233-240` |
| **관리 콘솔의 탭은 `role_permissions` 와 무관**하다(`_ADMIN_TAB_BY_ROLE`, 화면 고정값) → `/ui` 탭을 어떻게 저장해도 admin 은 `/admin#access` 로 들어와 고칠 수 있다. 왼쪽 메뉴의 '관리 콘솔' 묶음도 역할(admin)로만 정한다(`pages.py:59`) | console.js:2244, `_shell.py` |
| 역할별 · 사용자별 탭 권한은 **메모리에만** 있다 → 서버를 다시 시작하면 기본값(`DEFAULT_ROLE_PERMISSIONS`)으로 돌아온다(최후의 복구 수단이자, 저장한 값이 사라지는 문제) | `server.py:509-512` |
| 세션의 역할은 로그인 때 정해진다 → LDAP 역할을 바꿔도 **지금 로그인한 세션은 그대로** | `routes/auth.py:134-137` |

**서버가 지키지 않는 것 → 화면이 막고, §5 로 서버도 막는다**

| # | 위험 | 지금 | 화면 가드(이번 단계) | 서버 가드(§5) |
|---|---|---|---|---|
| **L1** | 역할 · 사용자의 탭을 **0개**로 저장 → 그 사람들의 `/ui` 왼쪽 메뉴가 전부 사라진다(`applyRoleBasedTabs` dashboard.js 약 :5441-5455 — 빈 목록이면 탭 6개를 다 숨기고, 홈 패널만 남는다) | 막지 않음 | 0개 저장을 막는다(§3-5 ① · §3-6) | 빈 목록이면 400 |
| **L2** | `POST /admin/role-permissions` 에 `admin` 키를 넣으면 admin 의 `/ui` 탭도 줄일 수 있다. 모르는 역할 이름도 그대로 저장된다 | 화면은 admin 을 안 보내지만 서버는 받는다 | admin 행 잠금(§3-5), 본문에 admin 없음 | `admin` 키 · 모르는 역할은 400 |
| **L3** | admin 이 LDAP 에서 **자기 역할을 낮추거나 자기 계정을 지운다** | 막지 않음 | 본인 행의 역할 select · 삭제 `disabled`(§3-4) | `uid == 본인` 이면 400 |
| **L4** | LDAP 사용자 추가 · 역할 변경 · 삭제가 `local_users[uid]` 를 **덮어쓰거나 지운다**(`{"password": "", …}` · `pop`). uid 가 내장 admin 계정 이름과 같으면 **내장 admin 의 비밀번호가 비워지거나 계정이 사라진다** → LDAP 장애 때 들어올 길이 없어진다 | 막지 않음 | 내장 계정 이름과 같은 uid 는 추가 · 변경 · 삭제를 막는다 | 내장 계정 이름이면 409 |
| **L5** | 마지막 admin 의 역할을 낮춘다 | 막지 않음 | LDAP 표에서 admin 이 한 명이면 그 행의 역할을 못 낮춘다(안내 `admin.acc.ldap.last_admin`). 내장 admin 이 있으므로 완전 잠김은 아니지만 L4 와 겹치면 위험 | (선택) |
| L6 | 가입 승인으로 admin 을 만든다 | security 도 가능, 서버는 역할 확인 자체가 없음(S3) | 경고 + 버튼 글자(§3-3), security 는 admin 을 못 고름(D2) | admin 부여는 admin 만 |
| L7 | 계정 수집을 끈다 → 수집 중단(잠김은 아니지만 되돌리기 전까지 데이터 공백) | 확인 없음 | 위험 확인(§3-7) | — |
| L8 | 열람 역할에서 security 를 뺀다 → 보안담당자가 계정 탭을 잃는다 | 확인 없음 | 위험 확인(§3-7) | — |

- 공통 원칙: **권한을 줄이는 저장은 `MoriUI.confirm({danger:true})`, 늘리는 저장은 일반 확인, 아무것도 안 바뀌었으면 저장 버튼이 꺼져 있다.** 확인 창에는 "무엇이 바뀌는지"를 목록으로 적는다(막연한 "저장할까요?" 금지).
- `danger` 확인은 기본 초점이 [취소]다(`MoriUI.confirm` 구현, ui-kit.js 약 :267) — Enter 연타로 저장되지 않는다.

### 3-9. 역할별 동작 (바뀌면 안 됨 — D2 만 예외)

| | admin | security | 그 밖 |
|---|---|---|---|
| 권한 탭 보임 | ○ | ○ | ✕ (`_ADMIN_TAB_BY_ROLE`) |
| 가입 요청 보기 · 승인 · 거절 | ○ | ○ (D2: admin 역할 부여만 ✕) | 화면 ✕ |
| 역할별 탭 · 사용자별 탭 보기 · 저장 | ○ | ○ | 화면 ✕ |
| LDAP 사용자 | ○ | ✕ (서버 403 — 지금은 "세션 만료"로 보임 → 탭 숨김) | ✕ |
| 계정 열람 역할 · 계정 수집 | ○ | ✕ (서버 403 → 탭 숨김) | ✕ |

### 3-10. i18n ("7단계 — 권한" 블록, 주요 키)

| 키 | ko | en |
|---|---|---|
| `admin.acc.tab.signup` / `users` / `tabs` / `policy` | 가입 요청 / 사용자 (LDAP) / 탭 권한 / 계정 정책 | Sign-up requests / Users (LDAP) / Tab access / Account policy |
| `admin.acc.me` / `admin.acc.admin_only` / `admin.acc.revert` | 나 / admin 만 볼 수 있어요. / 되돌리기 | You / Only admins can see this. / Revert |
| `admin.acc.dirty` | 바뀐 칸 {n}개 — 아직 저장하지 않았어요 | {n} unsaved changes |
| `admin.acc.role_empty` | {role} 역할에 탭이 하나도 없어요. 하나 이상 남겨 주세요. | {role} has no tabs. Keep at least one. |
| `admin.acc.role_confirm_title` / `role_always_all` / `role_col` | 탭 권한 저장 / 항상 전체 / 역할 | Save tab access / Always all / Role |
| `admin.acc.su.col.applicant` / `dept` / `reason` | 신청자 / 부서 / 사유 | Applicant / Department / Reason |
| `admin.acc.su.approve_title` / `approve_as` / `reject_title` / `reject_body` | 가입 승인 / {role} 로 승인 / 가입 요청 거절 / {name}({email}) 님의 요청을 거절해요. 신청자에게 따로 알리지 않아요. | Approve sign-up / Approve as {role} / Reject sign-up request / Reject the request from {name} ({email}). The applicant is not notified. |
| `admin.acc.su.priv_warn` | 이 역할은 권한 관리 화면을 쓸 수 있어요. 신청자를 확인했나요? | This role can use Access control. Have you verified the applicant? |
| `admin.acc.su.backend.ldap` / `local` / `local_note` / `pw_done` | LDAP 디렉터리 / 로컬 계정 / 로컬 계정이라 서버를 다시 시작하면 사라져요. 계속 쓰려면 LDAP 을 켜세요. / 전달했어요 | LDAP directory / Local account / Local accounts are lost when the server restarts. Enable LDAP to keep them. / I've passed it on |
| `admin.acc.ldap.search_ph` / `add_title` / `uid` / `cn` | 아이디 · 이름 · 메일 검색 / LDAP 사용자 추가 / 아이디 (uid) / 이름 (cn) | Search id, name, email / Add LDAP user / User id (uid) / Name (cn) |
| `admin.acc.ldap.del_title` / `del_body` | LDAP 사용자 삭제 / {uid} 계정을 디렉터리에서 지워요. 같은 LDAP 을 쓰는 Grafana · Zabbix · Fleet 로그인도 같이 막혀요. 되돌릴 수 없어요. | Delete LDAP user / This removes {uid} from the directory. Sign-in to Grafana, Zabbix and Fleet on the same LDAP stops too. This can't be undone. |
| `admin.acc.ldap.role_title` / `role_body` | 역할 변경 / {uid}: {from} → {to}. 다음 로그인부터 적용돼요. | Change role / {uid}: {from} → {to}. Applies from the next sign-in. |
| `admin.acc.ldap.pw_title` / `pw_new` / `pw_again` / `pw_mismatch` | 비밀번호 재설정 / 새 비밀번호 / 한 번 더 / 두 칸이 달라요. | Reset password / New password / Repeat / The two entries differ. |
| `admin.acc.ldap.self_locked` / `builtin_locked` / `last_admin` | 내 계정의 역할 · 삭제는 여기서 바꿀 수 없어요. / 내장 계정과 같은 이름이라 바꿀 수 없어요. / admin 이 한 명뿐이라 역할을 낮출 수 없어요. | You can't change or delete your own account here. / Same name as a built-in account — can't be changed. / This is the only admin; the role can't be lowered. |
| `admin.acc.ut.col.user` / `col.setting` / `col.tabs` / `edit` / `edit_title` | 사용자 / 설정 / 보이는 탭 / 편집 / {user} 님의 탭 | User / Setting / Visible tabs / Edit / Tabs for {user} |
| `admin.acc.ut.use_default` / `self_warn` / `scope_note` | 역할 기본값으로 / 내 계정이에요. 뺀 탭은 사용자 대시보드에서 바로 안 보여요(관리 콘솔은 그대로 쓸 수 있어요). / 로컬 계정과 지금 로그인한 사용자만 보여요. | Use role default / This is your account. Removed tabs disappear from your dashboard right away (the admin console stays). / Only local accounts and users signed in right now are listed. |
| `admin.acc.ut.reset_title` / `reset_body` | 개별 설정 초기화 / {user} 님은 역할({role}) 기본 탭을 따르게 돼요. | Reset custom tabs / {user} will follow the default tabs of the {role} role. |
| `admin.acc.vr.remove_body` / `add_body` | {roles} 역할은 계정 탭 · 호스트 상세의 계정 정보 · /accounts API 를 더는 볼 수 없어요. / {roles} 역할이 로컬 계정 목록(민감정보)을 볼 수 있게 돼요. | {roles} will lose the Accounts tab, account details on hosts and the /accounts API. / {roles} will be able to see local account inventories (sensitive). |
| `admin.acc.col.off_title` / `off_body` | 계정 수집 끄기 / MORI 가 계정 데이터를 받지 않아요(/ingest/accounts 403). 이미 받은 데이터는 그대로 남아요. 계정 탭의 검토 결과가 더는 갱신되지 않아요. | Turn off account collection / MORI stops accepting account data (/ingest/accounts returns 403). Existing data stays. Review findings on the Accounts tab stop updating. |
| `admin.acc.col.cmd_comment` / `cmd_token_ph` | 대상 서버에서 실행 (토큰은 환경변수로 넣으세요 — 화면 · 스크린샷에 남기지 마세요) / <서버 .env 의 MORI_INGEST_TOKEN> | Run on the target server (pass the token via env — keep it off screens and screenshots) / <MORI_INGEST_TOKEN from the server .env> |
| `admin.dyn.locked_short` | 항상 포함 | Always included |

- 값만 바꾸는 키: `admin.dyn.roleperm_saved` · `admin.dyn.saved_relogin` · `admin.s.sub.role_perms`(§3-5 "다음에 화면을 열 때부터"), `admin.dyn.ldap.reauth`(401 전용으로), `admin.dyn.tab.triage`/`compliance` 의 **en 값**("Alert Triage" → "Alert triage", "Compliance PDCA" → "Audit readiness" — 셸 메뉴 `shell.nav.ui.*` 와 맞춤), `admin.dyn.ldap.resetpw`("비번 재설정" → "비밀번호 재설정").
- 다시 쓰는 키: `admin.dyn.tab.*` 6 · `admin.dyn.role.*` 6 · `admin.dyn.rolename.*` 6 · `admin.dyn.ldap.*` 대부분 · `admin.dyn.signup.initpw` · `pw_ph` · `copy_note` · `admin.dyn.approve` · `reject` · `approve_done` · `reject_done` · `admin.dyn.acctrole_saved` · `acctcol_on` · `acctcol_off` · `reset_done`.
- 쓰지 않게 되는 키: `admin.dyn.signup.pending` · `approved` · `rejected` · `role` · `provisioned`(→ `ui.status.signup.*`, 결과 모달), `admin.dyn.col.reviewed`, `admin.dyn.ldap.enabled` · `disabled`(→ `ui.status.service.*`) · `confirm_del` · `newpw_prompt`, `admin.dyn.override_custom` · `override_default`(→ `ui.status.tab_override.*`), `admin.dyn.confirm_reset_usertabs`, `admin.dyn.locked`, `admin.s.ph.ldap_uid` · `ldap_cn` · `ldap_pw`, `admin.s.btn.refresh_icon`.
- `ROLE_PERM_TABS` · `ROLE_PERM_ROLES` 는 `tt(x.labelKey, x.label)` 꼴이라 `test_i18n_parity` 정규식에 안 잡힌다 → §7 I1 에 `admin.dyn.tab.<6>` · `admin.dyn.role.<6>` · `admin.dyn.rolename.<6>` 검사를 더한다. `ROLE_PERM_TABS` 의 fallback 글자(`Alert Triage` · `Compliance PDCA`)도 한국어로 고친다.

---

## 4. 셸 — 탭 전환 · 역할 · 초기화 (console.js)

### 4-1 ~ 4-5. (요약) 지울 것

`_pgApply` 일가(§1-6), `STATUS_BADGE` · `_statusBadge` · `_sourceBadge`(쓰는 곳 없음), `window.*` 노출 13개(`testWebhook` · `deleteWebhook` · `handleSignupRequest` · `onbStepGo` · `_pgApply` · `_pgSize` · `_pgGo` · `loadLdapUsers` · `ldapAddUser` · `ldapDeleteUser` · `ldapResetPw` · `ldapSetRole` · `loadAccountViewRoles` · `loadAccountCollection` · `_onUserTabChange` · `_resetUserTabs`). **`window.switchAdminTab` · `window.onLangChange` · `window.toggleAccountMenu` 는 남긴다**(셸 버튼 · 하단 탭 · i18n 스크립트 · 헤드리스가 부른다).

### 4-6. 목표

```js
    /* ── 관리자 콘솔 역할별 탭 ── #redesign-georu 7단계: 없는 탭(compliance · triage) 삭제 */
    const _ADMIN_TABS = ['overview', 'remediation', 'assets', 'access', 'logs', 'settings'];
    const _ADMIN_TAB_BY_ROLE = {                 // 화면에 있는 탭만 — 보이는 결과는 지금과 같다
      admin:    ['overview', 'remediation', 'assets', 'access', 'logs', 'settings'],
      security: ['overview', 'remediation', 'assets', 'access', 'logs'],
      monitor:  ['overview', 'assets'],
      auditor:  ['overview', 'logs'],
      helpdesk: ['overview', 'assets'],
      user:     ['overview'],
    };
    let _adminCurrentRole = 'user', _adminMe = '';
    async function applyAdminRoleTabs() {
      let me = null;
      try { const res = await fetch('/auth/me'); if (res.ok) me = await res.json(); } catch (e) { /* 아래에서 user 로 */ }
      const role = (me && me.role) || 'user';                                   // B16: 실패하면 가장 좁게
      _adminCurrentRole = role; _adminMe = (me && me.username) || '';
      const allowed = _ADMIN_TAB_BY_ROLE[role] || _ADMIN_TAB_BY_ROLE.user;
      _ADMIN_TABS.forEach((tab) => document.querySelectorAll('[data-atab="' + tab + '"]').forEach((btn) => { btn.hidden = !allowed.includes(tab); }));
      const active = document.querySelector('.atab-panel.active');
      if (!allowed.includes(active ? active.id.replace('atab_', '') : 'overview')) switchAdminTab(allowed[0]);
      const badge = document.getElementById('admin_user_badge');
      if (badge && _adminMe && _adminMe !== 'anonymous') {                      // S2: innerHTML 에 사용자명을 넣지 않는다
        badge.textContent = '';
        const name = document.createElement('strong'); name.textContent = _adminMe; badge.appendChild(name);
        if (window.MoriUI) badge.insertAdjacentHTML('beforeend', ' ' + window.MoriUI.chip(_adminRoleLabel(role)));
      }
      const admin = role === 'admin';                                           // B12: admin 전용 하위 탭 · 버튼
      ['acc_tab_users', 'acc_panel_users', 'acc_tab_policy', 'acc_panel_policy', 'query_guide'].forEach((id) => { const el = document.getElementById(id); if (el && !admin) el.hidden = true; });
    }
    function _adminGoHash() {
      const h = (location.hash || '').replace('#', '').trim().replace(/[^a-z_]/g, '');
      if (!h) return;
      const btn = document.querySelector('#admin_tabs_nav [data-atab="' + h + '"]');
      if (btn && !btn.hidden) switchAdminTab(h);                                // style.display → hidden 속성 (§0-6)
    }
```

- **확인할 것**: 셸 CSS(`css/shell.css`)의 `.shell-nav button { display:flex … }` 가 `hidden` 속성을 이기지 않는지. 이기면 §6 의 `.app-admin [hidden]` 규칙이 막아 준다. 하단 탭(`.admin-bottom-nav button`)도 같다. 대시보드는 `style.display` 를 계속 쓰므로(dashboard.js :5446) 콘솔만 바뀐다 — 싫으면 `style.display` 를 그대로 두고 `_adminGoHash` 도 그대로 둔다(안전한 선택. `tpl/console.py:36` 의 배지 인라인 style 만 뗀다).
- `#admin_user_badge` 의 `style="font-size:13px;color:#1F2328"`(console.py:36)는 class `top-user` 로.
- `switchAdminTab(tab)`: 탭별 로더를 "처음 한 번 + 명시적 새로고침"으로 바꾼다.

```js
    const _tabLoaded = {};
    function switchAdminTab(tab) {
      … (패널 · 버튼 active 동기화, scrollTo 는 그대로) …
      if (tab === 'logs') loadUnifiedLog();
      if (tab === 'remediation') loadAdminRemediation();
      if (tab === 'assets') { _ownerGrid = null; loadOwners(); }
      if (tab === 'overview' && !_tabLoaded.overview) { _tabLoaded.overview = true; loadDashboard(); loadOnboarding(); loadAdminPhase2Health(); }
      if (tab === 'settings' && !_tabLoaded.settings) { _tabLoaded.settings = true; loadDashboardPreferences(); loadCatalog(); loadWebhooks(); loadGuideForEdit(guideEditSelectEl.value); }
      if (tab === 'access' && !_tabLoaded.access) { _tabLoaded.access = true; _loadAccessTab(); }
    }
    function _loadAccessTab() {                  // 역할에 맞는 것만
      loadSignupRequests(); loadRolePermissions(); loadUserTabPermissions();
      if (_adminCurrentRole === 'admin') { loadLdapUsers(); loadAccountViewRoles(); loadAccountCollection(); }
    }
    async function initialize() {                // B17: 차례로 9개를 기다리지 않는다
      await applyAdminRoleTabs();
      _adminGoHash();                            // 해시가 있으면 그 탭이 열리며 그 탭 로더가 돈다
      if (!_tabLoaded.overview && document.getElementById('atab_overview')?.classList.contains('active')) switchAdminTab('overview');
      else if (!_tabLoaded.overview) { _tabLoaded.overview = true; loadDashboard(); }   // 다른 탭으로 들어와도 빠른 질의(설정) · 상태 줄을 위해 한 번은 받는다
    }
```

- `onLangChange`: `switchAdminTab(tab)` 을 부르지 않고(그러면 스크롤이 맨 위로 튄다 — 지금 동작) 탭별 "다시 그리기"만:
  - overview: `_renderOverviewAll(); _renderOnboarding(); _renderHealth();`
  - settings: `renderDashboardPreferences(); renderGuideButtons(guideExamplesEl, guideExamples);` + 가이드 select 다시 채움 + webhook 표 `setColumns`
  - access: 표 4개 `setColumns`(4단계 `_ulogGrid` 방식) + 행렬 다시 그림(체크 상태 유지)
  - logs · remediation · assets: 지금처럼 `switchAdminTab(tab)`(4단계 동작 유지).
- 주의: `_tabLoaded` 를 쓰면 **권한 탭을 다시 눌러도 가입 요청이 새로 안 온다.** 가입 요청만은 탭에 들어올 때마다 다시 받는다(`loadSignupRequests()` 를 `_tabLoaded` 밖에) — 대기 건수가 바뀌는 유일한 데이터다.

---

## 5. 서버 수정 (S3 · L1~L4 · B14) — **따로 커밋, D1 · D2 컨펌 뒤**

응답 모양 · 경로는 바꾸지 않는다. `ctx.require_role`(`routes/context.py:150`)을 쓴다 — auth 가 꺼져 있으면(데모 무인증) 통과한다.

| 파일 | 수정 |
|---|---|
| `routes/rbac.py` | 5개 핸들러에 `request: Request` + `ctx.require_role(request, {"admin","security"}, detail="권한 관리는 admin·security 전용입니다.")`. `update_role_permissions_api`: `role_key == "admin"` 또는 `role_key not in DEFAULT_ROLE_PERMISSIONS` → 400, 거른 뒤 빈 목록 → 400(L1 · L2), `_log_action(actor, "ROLE_PERM_SET", …)` 추가. `set_user_tab_permissions_api`: 빈 목록 → 400, `_log_action` 의 행위자를 `ctx.session_username(request) or "admin"` 으로(B14). `reset_…` 도 같게 |
| `routes/auth.py` | `list_signup_requests` · `update_signup_request` 에 `ctx.require_role(request, {"admin","security"}, …)`. 승인 때 `role == "admin"` 이면 `ctx.require_role(request, {"admin"}, detail="admin 역할은 admin 만 줄 수 있습니다.")`(D2). `status == "pending"` 으로 되돌리는 요청은 이미 승인된 건이면 400(계정은 남는데 요청만 대기로 돌아간다) |
| `routes/webhooks.py` | 4개 핸들러에 `{"admin"}`. `webhooks_add` 의 주소 검사 `not startswith("https://hooks.slack.com/") and not startswith("http")` 는 사실상 "http 로 시작하면 통과"다 → `https://` 만 허용(Slack 고정은 사용자 결정 — 사내 Mattermost 등) |
| `routes/dashboard_prefs.py` | `/admin/dashboard/preferences` GET · POST, `/admin/dashboard/user-preferences` GET · DELETE 에 `{"admin"}` |
| `routes/ldap_admin.py` | `ldap_user_add` · `ldap_user_set_role` · `ldap_user_delete`: `uid == actor` → 400(L3), uid 가 내장 로컬 계정(비밀번호가 있는 `local_users` 항목 — `default_local_users` 의 5개)이면 409(L4) |
| `tpl/console.py` · `routes/pages.py` | (선택) `/admin` 도 `show_admin=(role == "admin")` 을 넘긴다 — 지금은 기본값 `True`. 콘솔의 왼쪽 메뉴는 자기 탭 버튼이라 영향이 없다(`sidebar_html("admin", …)` 은 `show_admin` 을 쓰지 않음) → 손대지 않아도 된다 |

- 기존 테스트 영향: `tests/test_api_server.py:512-544`(가입 요청 목록 · 승인 · 거절)이 **세션 없이** 호출한다 — 그 테스트의 앱이 auth 를 켜고 만드는지 먼저 확인한다(꺼져 있으면 `require_role` 이 통과하므로 그대로 초록).
- `scripts/ui_scenarios_check.py` 는 admin 으로만 로그인한다 → 영향 없음.

---

## 6. CSS

**`css/console.css`** (끝에 "7단계" 블록, 토큰만):

```css
    /* ── 7단계: 현황 · 설정 · 권한 (docs/redesign-georu-step7-spec.md §6) ── */
    .app-admin [hidden] { display: none !important; }                 /* .ui-btn · .ui-toolbar · 셸 버튼은 display 를 정해 hidden 속성이 안 먹는다 */
    .row-between > h2, .row-between > h3 { margin: 0; }
    .top-user { font-size: 13px; color: var(--gr-heading); display: inline-flex; align-items: center; gap: 6px; }
    .subpanel { margin-top: 16px; }
    /* 현황 */
    .onb { padding: 20px 22px; margin-bottom: 16px; }
    .onb h3 { margin: 16px 0 8px; font-size: 15px; font-weight: 700; }
    .onb-meta { display: inline-flex; align-items: center; gap: 10px; font-size: 13px; color: var(--gr-body); }
    .onb-more { display: grid; gap: 8px; margin-top: 14px; }
    .onb-fold { border: 1px solid var(--gr-line); border-radius: var(--gr-r-card); background: var(--gr-card); }
    .onb-fold > summary { display: flex; align-items: center; gap: 8px; padding: 12px 14px; font-size: 14px; font-weight: 700; cursor: pointer; }
    .onb-fold > .body { padding: 0 14px 14px; font-size: 13px; color: var(--gr-body); }
    .onb-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
    .onb-result { display: inline-flex; align-items: center; gap: 4px; font-size: 12.5px; margin-left: 8px; }
    .onb-result svg { width: 14px; height: 14px; }
    .onb-result.ok { color: var(--gr-success); } .onb-result.err { color: var(--gr-danger); }
    .onb-ver { margin: 12px 0 0; padding-top: 8px; border-top: 1px solid var(--gr-line); font-size: 12.5px; color: var(--gr-muted); }
    .ov-cols { display: grid; gap: 20px; } @media (min-width: 1200px) { .ov-cols { grid-template-columns: 1fr 1fr; } }
    #overview_cards { margin-bottom: 16px; }
    .ov-diag { padding: 0; } .ov-diag > summary { padding: 16px 18px; font-size: 15px; font-weight: 700; cursor: pointer; }
    .ov-diag-body { display: grid; gap: 18px; padding: 0 18px 18px; }
    .ov-diag-body h3 { margin: 0 0 6px; font-size: 14px; font-weight: 700; }
    /* 설정 */
    .set-group { margin: 0 0 16px; padding: 0; border: 0; }
    .set-group > legend { padding: 0; margin-bottom: 8px; font-size: 13px; font-weight: 700; color: var(--gr-heading); }
    .set-grid { display: grid; gap: 0 14px; } @media (min-width: 720px) { .set-grid { grid-template-columns: 1fr 1fr; } }
    .set-h { margin: 20px 0 8px; font-size: 15px; font-weight: 700; color: var(--gr-heading); }
    .set-md { min-height: 280px; font-family: var(--gr-font-mono); font-size: 12.5px; }
    .field { margin-bottom: 12px; } .field > label { display: block; margin-bottom: 4px; }
    .field.inline { display: inline-flex; align-items: center; gap: 8px; margin: 0; } .field.inline > label { margin: 0; } .field.inline select { width: auto; }
    /* 권한 */
    .acc-foot { display: flex; align-items: center; justify-content: flex-end; gap: 8px; margin: 12px 0 4px; }
    .acc-dirty { margin-right: auto; font-size: 12.5px; color: var(--gr-warning); }
    .acc-sep { margin: 24px 0; border: 0; border-top: 1px solid var(--gr-line); }
    .acc-collect { display: flex; flex-wrap: wrap; align-items: center; gap: 18px; margin: 12px 0; }
    .acc-matrix th[scope="row"] { text-align: left; white-space: nowrap; font-weight: 600; }
    .acc-matrix td { text-align: center; }
    .acc-matrix input[type="checkbox"], .ui-table select.acc-role { width: auto; margin: 0; }
    .acc-matrix input[type="checkbox"] { width: 16px; height: 16px; padding: 0; accent-color: var(--gr-primary); }
    .acc-matrix td.changed { box-shadow: inset 2px 0 0 var(--gr-primary); background: var(--gr-primary-10); }
    .acc-matrix tr.locked td, .ui-check.locked { opacity: .65; }
    .ui-table select.acc-role { height: 30px; padding: 0 8px; border-radius: var(--gr-r-field); font-size: 13px; }
```

- `.ui-modal .field` 는 components.css 에 있지만 모달 밖 `.field` 는 없다 → 위에 최소 규칙. 6단계가 `.field` 를 공용으로 올리면 지운다(겹치는지 확인).
- **지울 수 있는 console.css 규칙**(세 탭이 끝난 뒤, 다른 탭에서 안 쓰는지 grep): `.metrics` · `.metric-card*` · `.metric-label` · `.metric-value` · `.metric-sub`(:16-23 · :131 · :141 · :180-181) · `.badge*`(:32-35) · `.coverage*`(:36-38 · :142) · `.list-item*`(:40-42) · `.inp-sm*`(:49-50) · `.quick-actions`(:65) · `.result-table*` · `.result-badge*` · `.result-summary`(:71-83) · `.chip`(:86) · `.toggle-grid` · `.toggle-item*`(:87-89) · `.guide-banner*`(:90-93) · `.guide-dialog*` · `.dialog-body`(:96-100) · `.mori-strip*`(:185-194) · `.owner-row`. `rgba(…)` 6개가 같이 사라진다. `.actions`(:62-64) · `.row`(:44) · `.empty`(:43) · `.table-wrap` · `.status-line` 은 쓰는 곳이 남는지 확인 후.
- **`css/components.css`**(6단계와 겹치므로 **끝에 블록 하나만**, 6단계 블록 뒤): `.ui-tabs .cnt { margin-left: 6px; padding: 0 6px; border-radius: 999px; background: var(--gr-primary-10); color: var(--gr-primary); font-size: 11.5px; font-weight: 700; }` — 이미 있으면 건너뛴다.
- 새 hex 는 없다(`tests/test_georu_palette.py`).

---

## 7. 테스트

| # | 파일 | 내용 |
|---|---|---|
| C1 | `tests/test_console_render.py` `test_redesign_step7_tabs` | ① §1-2 · §2-2 · §3-2 의 **유지 id + 새 id** 가 렌더 HTML 에 있다 ② `_ATAB_OVERVIEW_HTML` · `_ATAB_SETTINGS_HTML` · `_ATAB_ACCESS_HTML` 에 `style="…#hex` 0 · `onclick=` 0 · `style=` 0 ③ `<dialog id="overview_modal" class="ui-modal lg"` · `<dialog id="query_guide_modal" class="ui-modal"` · `<dialog id="ldap_add_modal" class="ui-modal"` ④ `#guide_edit_select` 안에 `<option` 이 없다(JS 가 채움) |
| C2 | 같은 파일 `test_step7_js_guards` (console.js 를 읽어 정규식) | `fetch('/dashboard')` 없음(B1) · `window.alert(` · `confirm(` · `prompt(` 없음(`MoriUI.confirm` 은 허용 — `(?<![.\w])confirm\(`) · `function _pgApply` 없음 · `STATUS_BADGE` 없음 · `onclick="` · `onchange="` 없음 · `${r.name}` `${r.email}` `${r.reason}` `${data.username}` `${data.initial_password}` 같은 맨 삽입 없음(S1) · `'compliance','triage'` 가 `_ADMIN_TAB_BY_ROLE` 에 없음 · `me.username +` 없음(S2) · `function switchAdminTab` · `function applyAdminRoleTabs` 는 **있음**(기존 단언 유지) |
| K1 | `tests/test_ui_kit.py` | 새 kind 5종 톤 · 아이콘 · 영어에 한글 없음(자동) + `test_unified_rules` 3줄(§0-7) + `UI_TEXT` 5개 |
| I1 | `tests/test_i18n_keys.py` | 합성 키: `admin.ov.card.<7>` · `admin.dyn.pref.user_card.<7>` · `user_section.<9>` · `user_guide.<8>` · `user_asset_col.<3>`(값 목록은 `templates/_common.py` 의 라벨 dict 에서) · `admin.dyn.tab.<6>` · `admin.dyn.role.<6>` · `admin.dyn.rolename.<6>` · `admin.ov.entity.<…>` · `admin.onb.kind.<2>` · `admin.onb.secret.<name>`(`/onboarding/scan-setup` 의 `github_secrets[].name`) · `ui.status.connector.<4>`. **기존 `onboarding.state.` 검사(:39)는 `ui.status.connector.` 로 바꾼다** |
| P1 | `tests/test_console_render.py` `test_overview_columns_match_dashboard` | §1-7: dashboard.js · console.js 의 `_ov*Cols` 5개에서 `key: '…'` 목록을 뽑아 같은지(콘솔 `_ovHostCols` 의 `last_alert_at` 만 예외). 6단계가 함수 이름을 바꾸면 이 테스트가 알려 준다 |
| R1 | `tests/test_admin_rbac_routes.py` (새 파일, §5 와 같은 커밋) | auth 를 켠 TestClient 로 역할별 세션을 만들어(`tests/test_login_security.py` 방식): `user` · `monitor` 가 `/admin/role-permissions` · `/admin/user-tab-permissions` · `/auth/signup-requests` · `/webhooks` · `/admin/dashboard/preferences` 를 부르면 403, security 는 앞의 셋만 200. `POST /admin/role-permissions {"admin": []}` → 400, `{"user": []}` → 400. security 가 `role=admin` 승인 → 403. LDAP 본인 · 내장 계정 가드. 열람 역할에서 admin 을 빼고 저장해도 응답에 admin 이 있다(기존 보장 고정) |
| H1 | `scripts/console_headless_check.py` | ① 식 두 개(:69-70)를 `typeof loadOnboarding==='function'` 로 ② 하위 탭 클릭: `document.querySelector('[data-set-tab=dev]').click()` · `[data-acc-tab=tabs]` ③ `overview` 를 두 번 전환해도 예외 0(`_tabLoaded`) ④ EN 잔존 0 유지 — 새 정적 문구는 모두 `data-i18n` |
| S1 | `scripts/ui_scenarios_check.py` 새 시나리오 3개(**GET 만 — `_ALLOWED_POST` 를 늘리지 않는다**) | **16 콘솔 현황**: `#overview_cards button.ui-kpi` 7개 → 첫 KPI 클릭 → `dialog#overview_modal[open]` 안 `.ui-table` → Esc. `#onb_steps .ui-stepper li` 5개 · `li.now` 1개. `#admin_source_freshness .ui-table tbody tr` 5행 · `[data-status="collector:stale"]` ≥1. **`/dashboard` 로 가는 요청 0번**(B1). `#phase2_health .ui-kpi` 첫 값 ≠ "0"(B2). **17 콘솔 설정**: 하위 탭 4개 전환(`aria-selected` · 패널 `hidden`), `#guide_edit_select option` 8개(B8), `/guides/…` 요청에 `lang=ko`(B7), `#user_dashboard_cards .ui-check` 7개 · 한국어 화면에서 글자에 한글 포함(B9). **18 콘솔 권한**: 하위 탭 4개, `.acc-matrix tbody tr` 6행 · admin 행 체크박스 전부 `disabled`, `#save_roleperm[disabled]` → 칸 하나 클릭 → 켜짐 · `#roleperm_dirty` 글자 → 저장 클릭 → `dialog.ui-modal[open]` 에 바뀐 탭 이름 → **취소**(POST 0번 확인) → `#reload_roleperm` → 다시 꺼짐. `#usertab_list` 행 5 → [편집] → 모달 → Esc. `#acctrole_list input[data-acctrole=admin]` `disabled` + `checked`. **19 영어**: `mori_lang=en` 에서 세 탭의 `th` · `.ui-kpi .k` · `[role=tab]` 에 한글 없음(가입 요청 본문 · 커넥터 메시지는 제외) |
| S2 | 같은 스크립트(선택, 데모 계정 `security/1234`) | security 로 `/admin#access`: `#acc_tab_users` · `#acc_tab_policy` 가 안 보이고, `/admin/ldap/*` · `/accounts/view-roles` · `/accounts/collection` 요청 0번(B12). `/admin#settings` 는 현황으로 남는다 |
| X1 | `tests/test_console_render.py` 또는 JS 단위(가능하면) | 가입 요청 행 렌더 함수에 `<img src=x onerror=…>` 이름을 넣어도 결과 HTML 에 `<img` 가 없다 — JS 를 못 돌리면 C2 의 정규식 가드로 갈음 |

합치기 전: `bash scripts/check.sh` · `python -m unittest tests.test_console_render tests.test_ui_kit tests.test_i18n_keys tests.test_i18n_parity tests.test_georu_palette tests.test_onboarding_routes tests.test_route_context_rbac tests.test_login_security tests.test_api_server` · 헤드리스 2종 · `scripts/ui_scenarios_check.py`.

---

## 8. 죽은 코드 · 정리 대상

| 무엇 | 위치(약) | 처리 |
|---|---|---|
| `STATUS_BADGE` · `_statusBadge` · `_sourceBadge` — **부르는 곳 0** | console.js:2019-2031 | 삭제(hex 9 · rgba 6) |
| `_pg` · `_pgApply` · `_pgSize` · `_pgGo` + `window.*` 3 | :70-106 | 삭제(§1-6). `tpl/design_preview.py:122` 와 ui-kit.js:113 의 설명 글자에 `_pgApply` 가 남는다 — 글자만이라 그대로 두거나 "옛 페이저"로 고친다 |
| `loadAdminSourceFreshness` (늘 404) | :2075-2121 | 삭제 → `renderCollectors` |
| `renderSourceCoverage` · `sourceCoverageEl` | :6 · :702-720 | 삭제(D3) |
| `renderDetailTable` · `renderHostCell` · `render*DetailTable` 5개 · `UI_TRIAGE_COLORS` · `uiTriageData` · `loadUiTriageData` | :303-411 | 삭제 → `_ov*Cols` |
| `renderOverview` 의 요약 띠 블록 · `try { … } catch (e) {}` | :438-450 | 삭제(D4) |
| `window.onbStepGo` · `renderOnboarding` | :483-700 | → `_onbGo` · `loadOnboarding` · `_renderOnboarding` |
| `showNoResultsAlert` · `interpretText`(한 줄 래퍼) · `setQueryMode`(한 줄) | :912 · :1070 · :206 | 앞의 것 삭제, 나머지는 그대로 둬도 됨 |
| `if (document.getElementById('x')) { document.getElementById('x')?.addEventListener … }` 겹친 확인 | :1546 · :1797 · :1800 · :2013 · :2119 | `?.` 한 번으로 |
| `loadRolePermissions` 의 안 쓰는 `statusEl` | :1770 | 삭제 |
| `initialize` 끝의 `.catch(() => {})` 두 줄, 차례로 `await` 9개 | :2293-2304 | §4-6 |
| `_ADMIN_TAB_BY_ROLE` · `allTabs` 의 `compliance` · `triage` | :2245-2261 | 삭제(B15) |
| 주석 "── 전역 함수 노출 (onclick 속성에서 직접 호출 …)" | :55 | 남는 것(`switchAdminTab`)에 맞게 고침 |
| 템플릿 머리 주석 "각 상수는 원본 소스 텍스트를 그대로 옮겨 담아 렌더 결과가 바이트동일하다" | console_tabs.py:2 | 더는 사실이 아님 → 고침. `<!-- ── Tab: 쿼리 ── -->`(:133) 빈 머리 삭제 |
| 사전 키 | §1-9 · §2-5 · §3-10 "쓰지 않게 되는 키" + `admin.tab.compliance` · `admin.tab.triage` · `admin.s.bn.compliance` · `admin.s.bn.triage` | grep 후 ko · en 같이 삭제 |
| console.css 옛 규칙 | §6 목록 | 세 탭이 끝난 뒤 |

---

## 9. 위험 (중요한 순서)

| # | 위험 | 막는 법 |
|---|---|---|
| R1 | **권한 저장 화면을 고치다 저장 본문 모양이 바뀐다**(예: 행렬에서 admin 행까지 읽어 보냄, `disabled` 체크박스 처리, 사용자별 탭이 빈 목록을 보냄) → 실제 사용자가 메뉴를 잃는다 | `_rolePermRead` 는 `data-role` 이 있고 `disabled` 가 아닌 칸만. S1 18번이 "취소하면 POST 0번"을 본다. 저장 본문은 R1 테스트의 서버 가드가 한 번 더 막는다. **권한 탭은 다른 탭과 따로 합치고, 합친 직후 데모에서 역할 5종으로 로그인해 `/ui` 메뉴를 눈으로 확인** |
| R2 | S1(XSS)을 "개편과 같이"로 미뤄 그 사이 노출이 남는다 | §10 의 0번 — escape 한 줄 수정을 **오늘** 넣는다 |
| R3 | console.js 맨 위 `getElementById` 상수(:5-42)가 가리키는 id 를 템플릿에서 빼면 **스크립트 전체가 멈춘다**(`nlpTextEl.addEventListener` 등은 `?.` 가 없다) | §2-2 유지 id 전부 C1 에 넣는다. 지우는 id(`source_coverage` · `admin_state_strip*`)는 상수 · 사용처를 같은 커밋에서 지운다 |
| R4 | `_tabLoaded` 로 "처음 한 번만" 받게 바꾸면 오래된 데이터를 보게 된다 | 조각마다 [새로고침] 버튼을 남긴다(기존 id). 가입 요청은 들어올 때마다 다시 받는다 |
| R5 | §5 서버 가드가 기존 흐름을 막는다(예: auth 를 끈 데모, 세션 없는 테스트) | `require_role` 은 auth 가 꺼지면 통과. `test_api_server` 를 먼저 돌려 본다. D2 는 컨펌 뒤에만 |
| R6 | 6단계와 같은 파일을 건드린다: `_ui_kit.py`(STATUS · UI_TEXT) · `components.css` · `i18n.py` · `tests/test_ui_kit.py` · `tests/test_i18n_keys.py` | 전부 **끝에 블록을 더하는** 방식(가운데 줄을 고치지 않는다). `i18n.py` 는 `_ADMIN_I18N` 만 건드린다(6단계는 `_DASHBOARD_I18N`). ui-kit.js 는 **고치지 않는다** |
| R7 | 온보딩을 조각으로 나누다 403 처리(다른 역할에게 카드 숨김)를 빠뜨린다 | §1-8 표 + S2(security 는 보임) · 코드 리뷰에서 `card.hidden = true` 두 경로 확인. monitor 로 한 번 눈으로 확인 |
| R8 | 두 화면의 표가 다시 어긋난다(§1-7 따라 쓰기) | P1 테스트. 후속으로 공용 파일 |
| R9 | 하위 탭으로 나누면 `/admin#access` 딥링크는 늘 첫 하위 탭(가입 요청)으로 간다 | 지금 딥링크를 쓰는 곳은 셸 메뉴뿐(`/admin#<tab>`) → 문제없음. 하위 탭 해시는 만들지 않는다 |
| R10 | `btn.hidden` 으로 바꿨는데 셸 CSS 가 `display` 로 덮어 **숨긴 탭이 보인다** | §6 첫 규칙 + S2. 자신 없으면 `style.display` 유지(§4-6) |

---

## 10. 작업 순서 · 나누기

**0. 먼저(오늘, 한 사람)** — S1 · S2 · S2b 의 escape 만 고치는 작은 커밋(console.js :1493-1498 · :1536 · :2276). 화면은 그대로.

### 묶음 ① 현황 + 설정 (두 사람)

| | **구현자 A — 틀 · 부품 · 번역 · 테스트 + 설정 동작** | **구현자 B — 현황 동작** |
|---|---|---|
| 파일 전담 | `kit` · `tpl/console_tabs.py`(`_ATAB_OVERVIEW_HTML` · `_ATAB_SETTINGS_HTML`) · `tpl/console.py`(모달 2 · 배지 class) · `css/console.css` · `css/components.css`(`.cnt`) · `i18n.py`(§1-9 · §2-5) · `tests/*` · `scripts/*` | (없음 — console.js 만) |
| console.js 함수 | 설정: `renderPreferenceGroup` ~ `saveDashboardPreferences`(:125-193) · 질의 폼 · 가이드 모달(:195-287) · `renderQuickQueries` · `loadCatalog`(:789-818) · 개발 도구(:843-1113) · Webhook(:1341-1390) · 가이드 편집(:1392-1430) · `_bindSubTabs`(새) · `_noteLine`(= `_ownLine` 이름 바꿈) | 현황: 상세 모달(:289-427) · `renderOverview`(:429-477) · 온보딩(:479-700) · 아래 표(:702-787) · `loadDashboard`(:820-841) · 진단(:2018-2121) · `_pgApply` 삭제(:70-106) · `switchAdminTab` · `onLangChange` · `initialize`(§4-6 중 overview · settings 분기와 `_tabLoaded`) |
| 서로 기대는 것 | B 에게 주는 것: 새 id(§1-2) · kind 5종 · i18n 키 · `_noteLine` | A 에게 주는 것: `_tabLoaded.settings` 분기에서 부를 로더 이름(지금 이름 그대로) |

순서: (A) kit · CSS · 테스트 K1 · I1 먼저 → (A) 현황 템플릿 ‖ (B) 현황 JS — **같이 합친다**(id 가 바뀌므로) → ✋ 현황 컨펌(D3 · D4) → (A) 설정 템플릿 + JS → ✋ 설정 컨펌(D7 · D8 · D9) → (둘 다) 죽은 코드 · console.css 정리 · S1 16 · 17번.

### 묶음 ② 권한 관리 (**따로, ①이 합쳐진 뒤** — 두 사람)

| | **구현자 C — 서버 가드 · 틀 · 번역 · 테스트 + 가입 요청 · LDAP** | **구현자 D — 탭 권한 · 계정 정책 · 역할 셸** |
|---|---|---|
| 파일 전담 | `routes/rbac.py` · `routes/auth.py` · `routes/webhooks.py` · `routes/dashboard_prefs.py` · `routes/ldap_admin.py`(§5, **첫 커밋**) · `tests/test_admin_rbac_routes.py` · `tpl/console_tabs.py`(`_ATAB_ACCESS_HTML`) · `i18n.py`(§3-10) · `css/console.css`(권한 블록) · `tests/test_console_render.py` · `scripts/ui_scenarios_check.py`(18 · S2) | (없음 — console.js 만) |
| console.js 함수 | 가입 요청(:1472-1548) · LDAP(:1550-1646) | 역할별 탭(:1751-1824) · 열람 역할(:1826-1870) · 계정 수집(:1872-1928) · 사용자별 탭(:1930-2015) · `_ADMIN_TAB_BY_ROLE` · `applyAdminRoleTabs` · `_adminGoHash`(:2240-2288) · `_loadAccessTab` |
| 서로 기대는 것 | D 에게: 새 id(§3-2) · kind `tab_override` · `service` · 서버 가드가 돌려주는 400 `detail` 글자 | C 에게: `_adminCurrentRole` · `_adminMe`(본인 행 · 역할 select 에서 씀) |

순서: (C) §5 서버 가드 + R1 테스트(따로 커밋, D1 · D2 컨펌 뒤) → (C) 템플릿 + i18n ‖ (D) 역할 셸 → (C) 가입 요청 · LDAP ‖ (D) 탭 권한 · 계정 정책 — **한 번에 합친다** → S1 18번 · S2 → ✋ 컨펌: 데모에서 admin · security · monitor · auditor · helpdesk 로 차례로 로그인해 ① `/admin` 에 보이는 탭 ② 권한 탭의 하위 탭 ③ `/ui` 메뉴가 저장 전후로 맞는지 나란히 보여 준다(D5 · D6 · L1~L8).

> LDAP 화면(§3-4)은 데모에서 LDAP 이 꺼져 있어 **빈 상태만 실측했다.** 표 · 추가 · 삭제 · 역할 변경은 `MORI_LDAP_ENABLED=true` 환경(openldap 컨테이너)에서 따로 확인해야 한다.
