# georu 개편 6단계 구현 명세 — 사용자 대시보드 홈 (`tab_dashboard`)

> 작성 2026-11-28 · 브랜치 `feature/design-system` · 상위: [redesign-georu-plan.md](redesign-georu-plan.md) "다음 계획" #6, [redesign-georu-pages.md](redesign-georu-pages.md) §1-A · §2-1 · §6 · §7 · §8
> 형식 기준: [redesign-georu-step4-spec.md](redesign-georu-step4-spec.md)
> 줄 번호는 **작성 시점 작업 트리**(dashboard.js 5,542줄) 기준이다. 5단계(계정)가 같은 파일을 고치는 중이라 작성 도중에도 +12줄 밀렸다. **함수 이름으로 다시 찾을 것.**
> 경로 줄임: `js/` = `src/mori_soc/api/static/js/`, `css/` = `…/static/css/`, `tpl/` = `src/mori_soc/api/templates/`, `kit` = `src/mori_soc/api/_ui_kit.py`.
> 기준 패턴: 알림 분류("#redesign-georu 2단계") · 인시던트("3단계") · 가이드("4단계") · 계정("5단계", 진행 중).
> 실측: `http://localhost:18000` 데모, admin 로그인, **GET 만** 호출. 다른 역할은 코드로 확인했다(로그인하지 않음).

---

## 0. 먼저 알아야 할 것

### 0-1. 범위

| 넣는 것 | 넣지 않는 것 |
|---|---|
| `tpl/screens/dashboard.py` 조각 전체 | 계정 탭과 `_renderAccKpis` · `_accKpiItems` (5단계 담당 — 홈의 `#acc_finding_cards` 타일은 5단계가 이미 `MoriUI.kpi` 로 그린다) |
| dashboard.js 의 홈 함수(§0-2 표) | `_riskBadge` · `RISK_LEVEL_COLORS` · `openRiskModal` · `openVulnListModal` (8단계 자산) |
| `overview_modal` (`tpl/dashboard.py` 약 :70-79) | `.mori-ring` · `pdca_hero_counts` 의 `.ms-metric` (9단계 심사 준비), 콘솔 현황의 같은 이름 함수(7단계) |
| 공용 부품 더하기: 단계 표시 · 진행 막대 · 세그먼트 · 체크 묶음 | 서버 계산식 · 응답 모양 (바꾸지 않는다) |

### 0-2. 지금 구조 한눈에

| 블록 (위→아래) | 템플릿 줄 | 그리는 함수 (dashboard.js 약 줄) | API | 누가 보나 |
|---|---|---|---|---|
| 패널 편집 버튼 · 상자 | :9-23 | `togglePanelEdit` :618 · `renderPanelEditor` :661 · `onPanelToggle` :681 · `savePanelPreferences` :696 · 크기 `_applyPanelWidths` :631 · `_savePanelWidths` :638 · `resetPanelLayout` :646 | `GET/POST /dashboard/preferences` | 모두 |
| 상태 띠 `#mori_state_strip` | :25-27 | `renderMoriHeader` :461 | `/dashboard/evidence-gaps` · `/compliance/pdca` | `_canAssessRisk()` = admin · security |
| 셋업 레일 `#mori_setup_rail` | :29-36 | 〃 | 〃 | 〃 |
| 첫 실행 안내 `#mori_first_run` | :38-46 | `renderFirstRunGuide` :447 | (summary) | 모두 |
| 요약 카드 `#overview_cards` (기본 꺼짐) | :48 | `renderOverview` :568 → `showOverviewDetail` :331 → `openOverviewModal` :240 · 표 5종 :252-329 | `/dashboard/summary` | 모두 |
| 보안 히어로 `#security_hero_section` | :50-56 | `renderSecurityHero` :380 · `_heroKpi` :349 · `_computeMyVulnSummary` :353 | `/vulnerabilities/risk-summary?source=trivy` (위험 역할) · `/assets` (그 밖) | 모두 — **내용이 역할별** |
| `#dash_grid` › 작업 큐 `#evidence_gap_card` | :60-67 | `loadEvidenceGaps` 약 :5305 | `/dashboard/evidence-gaps` | `_canViewEvidence()` = admin · security |
| 〃 인프라 `#infra_status_section` | :69-78 | `setInfraWindow` :539 · `renderInfraStatus` :547 | summary | 모두 (기본 꺼짐) |
| 〃 계정 거버넌스 `#acc_gov_dash_section` | :80-91 | `_renderAccKpis` (5단계, 약 :4737) | `/accounts/overview` | `_canViewAccounts()` (서버가 주는 `account_view_roles`) |
| 〃 PC · 서버 · 취약점 미니 | :92-127 | `loadFleetStatus` 약 :945 | `/assets` | 모두 (기본 꺼짐) |
| 〃 Source Coverage · Latest Host Status · Risk Summary · Recent Activity | :128-150 | `renderSourceCoverage` :714 · `renderLatestStatus` :743 · `renderRiskSummary` :762 · `renderRecentActivity` :783 | summary | 모두 (기본 꺼짐) |
| 상태 줄 `#dashboard_status` | :154 | `loadDashboard` 약 :964 등 | | 모두 |

부르는 순서: `initialize`(끝) → `loadPreferences` → `applyRoleBasedTabs`(`/auth/me`, 게이팅 3종, **여기서 `renderSecurityHero()` 한 번**) → `loadDashboard` → `renderOverview` → `renderSecurityHero()` **또 한 번** · `renderFirstRunGuide` · `renderMoriHeader` · `renderInfraStatus` → 표 4종 → `applyUserPreferences` → `loadFleetStatus`.
언어 전환(`window.onLangChange` 약 :150)은 `loadDashboard` + `renderSecurityHero` + `renderInfraStatus` + (권한 있으면) `loadEvidenceGaps` · `loadAccountsGov` 를 다시 부른다.

### 0-3. 실측 응답 (데모, admin)

| API | 필드 (실제 값) |
|---|---|
| `GET /auth/me` | `{username:"admin", role:"admin", allowed_tabs:[6개], account_view_roles:["admin","security"], display_name, department, assigned_servers:[3]}` |
| `GET /dashboard/summary` | `generated_at` · `overview{total_hosts:10, online_hosts:9, offline_hosts:1, unknown_hosts:0, alerts_24h:4, alerts_12h:4, critical_vulns:3, high_vulns:3, sources_reporting:3, sources_healthy:0, ingested_records:33}` · `overview_details{같은 7키 → 행 목록}` · `source_coverage[5]{source, host_count, scan_artifacts, status, is_stale, stale_threshold_seconds, last_sync_at, last_success_at, last_error_at, message, records_collected, envelopes_normalized, entities_saved}` · `latest_status[8]{host_id, hostname, status, risk_score, last_seen_at, last_alert_at, last_observation_at, source_url}` · `risk_summary[8]{host_id, hostname, risk_score, alert_count_24h, critical_alert_count_24h, high_alert_count_24h, vuln_count, critical_vuln_count, high_vuln_count}` · `recent_activity[10]{entity_type, record_id, host_id, source, summary, severity, observed_at, grafana_url}` · `recommended_queries`(홈은 쓰지 않음) |
| 〃 `overview_details` 행 | 호스트: `latest_status` 와 같음 · 경보: `{alert_id, host_id, hostname, owner, source, severity, message, observed_at, resolved_at, …}` · 취약점: `{vuln_id, host_id, hostname, owner, source, cve, package_name, detected_at, plan_text, plan_target_date, plan_updated_by, exception_until, exception_reason, …}` · 소스: `source_coverage` 와 같음 · 수집: `{entity_type:"alerts"\|"vulnerabilities"\|"query_results"\|"observations", count}` |
| `GET /dashboard/evidence-gaps` (admin · security, 그 밖 403) | `{generated_at, gaps:{vuln_pending:4, exceptions_expiring:0, untriaged_alerts:3, code_review_pending:0, overdue:3, control_pending:13, unmapped_assets:0, access_uncovered:7}, total:27}` |
| `GET /compliance/pdca` (역할 제한 없음) | `{total_checks:26, status_counts:{pass:12, fail:7, warning:6, not_applicable:1, not_checked:0}, pass_rate:48.0, pending_count:20, overdue_count:3, pending_sources:{…}, …}` |
| `GET /vulnerabilities/risk-summary?source=trivy` (역할 제한 없음) | `{matrix[3][3], by_level:{매우높음:4, 높음:2, 중간:0, 낮음:0}, items[6]{vuln_id, cve, hostname, source, severity:"high"\|"critical", impact, likelihood, score, level, treatment, assessed:false, doa_accept}, total:6, assessed:0, doa:4, accepted:0}` |
| `GET /assets` | `fleet{hosts[], total:3, online:2, offline:1}` · `zabbix{hosts[], total:7, online:7, offline:0}` · `trivy{rows[]{host_id, hostname, critical, high, medium, low, info, total, vuln_plans_count, vuln_exceptions_count, vulns[], …}, total_vulns:6, critical:2, high:2, affected_hosts:5}` |
| `GET /accounts/overview` (계정 열람 역할) | `counts{leaver:0, orphan_priv:0, unapproved_sudo:0, dormant:0}` · `summary{hosts:0, servers:0, pcs:0, accounts:0, privileged:0, directory:7, flagged:0}` · … |
| `GET /dashboard/preferences` | `user_dashboard{cards{7:false}, sections{security_hero:true, 나머지 8:false}, asset_columns, guides}` · `card_labels` · `section_labels` |

실제로 나오는 상태값: 호스트 `online`(7) · `offline`(1) · (`unknown`) / 수집기 `running` · `success` · `error`(2) · `unknown` + `is_stale`(3개 true) / 활동 `entity_type` = `observation` · `query_result` · (`alert`), `severity` 는 대부분 `null` / 위험도 `매우높음` · `높음` / 심각도 `critical` · `high`.

### 0-4. 실측해서 찾은 버그 (개편과 같이 고치거나 먼저 정한다)

| # | 버그 | 근거 | 처리 |
|---|---|---|---|
| **B1** | **상태 띠의 "증적 공백" 숫자가 서버 합계와 다르다.** 화면은 8개 키를 모두 더한다(4+0+3+0+3+0+7+13 = **30**). 서버 `total` 은 `overdue`(미조치 건의 부분집합 — 두 번 셈)와 `exceptions_expiring`(공백이 아님)을 빼고 6개만 더한다(**27**). 셋업 4단계 "30건 남음"과 CTA "증적 공백 30건 보러 가기"도 같은 값이다. | `renderMoriHeader` 의 `GAP_KEYS`(약 :476-477) 대 `routes/compliance.py:271-273`. 실측 `total: 27` | **서버 `total` 을 쓴다**(§2-3). 화면 숫자가 30 → 27 로 바뀌므로 **✋ 컨펌 때 알린다.** 서버 계산은 건드리지 않는다 |
| **B2** | **인프라 24h/12h 버튼: 고른 쪽 글자가 보이지 않는다.** 바탕과 글자가 같은 색(`#D8DEE4`)이다. | `setInfraWindow` 약 :542-543 `b24.style.color = w==='24h'?'#D8DEE4':'#1F2328'` | `.ui-seg` + `aria-pressed` 로 교체(§5-2) |
| **B3** | 작업 큐 타일의 **0건 숫자가 거의 안 보인다** — `#D8DEE4` 글자를 `#F6F8FA` 바탕에 쓴다(대비 약 1.3:1). | `loadEvidenceGaps` 의 `color:${n>0?t.color:'#D8DEE4'}` | `MoriUI.kpi` (0건은 톤 없음 = 제목색) |
| **B4** | **"심사 준비 n%" 가 늘 초록이다.** 46% 여도 초록 → 색이 "양호"를 뜻하게 된다. "증적 공백 0건"만 초록이어야 한다. | `renderMoriHeader` 약 :490 `metric(…, 'green')` | 톤 없음 + 진행 막대(포인트 색) + 분모 글자(§2-3). 계산식은 그대로 |
| **B5** | **한국어가 박혀 영어 화면에 남는다**: ① 상태 띠 `'<small>건</small>'`(약 :489 — 영어 사전의 `dash.dyn.unit_count` 는 빈 글자다) ② `.mori-step.now .t::after { content: "지금" }`(`css/dashboard.css` 약 :214) ③ 패널 편집의 `sectionLabels` "서버 자산 현황" · "취약점 현황"(`tpl/_common.py:50-51`, 번역 키 없음). | 왼쪽 위치 | ① 키 사용 ② `ui.step.now` ③ 합성 키(§7) |
| **B6** | **영어가 박혀 한국어 화면에 남는다**: 표 머리 `Host · Status · Risk · Last Seen · Alerts 24h · Critical · High · Vulns`(약 :750 · :769) · 상세 모달 표 머리 15종(약 :275-327) · 요약 카드 이름 `Total Hosts` 등 7개와 아래 글자 `high + critical` · `online / unknown` · `alerts + vulns + queries + observations`(약 :583-589) · 섹션 제목 `Source Coverage` · `Latest Host Status` · `Risk Summary` · `Recent Activity`(ko 사전 값이 영어, `i18n.py` 약 :859-865) · 상태 줄 `dashboard updated at …` · `preferences load failed: …` · 수집기 `last success:` · `last error:` · `records:` · `STALE` · `FRESH` · 상태 원문(`online` · `error` …). | 왼쪽 위치 | 전부 `tt()` 키 + 상태 배지(§6 · §7) |
| **B7** | **히어로 링크가 역할이 못 보는 탭을 연다.** "24h 경보" KPI 는 `switchTab('triage')` — helpdesk · user · auditor 에게는 메뉴에 없는 탭이다. "내 서버" KPI 와 [위험 매트릭스 →] 버튼(`switchTab('assets')`)은 auditor 에게 없는 탭이다. [위험 매트릭스 →] 는 위험 매트릭스를 볼 수 없는 역할(admin · security 외)에게도 늘 보인다. `switchTab` 은 허용 탭을 확인하지 않고, `/alerts` 는 서버에서도 역할을 가리지 않는다(`routes/alerts.py:44`). | `renderSecurityHero` 약 :393 · :423-425, 템플릿 :53, `auth.py:103-110` | 홈의 이동 링크만 `_canOpenTab()` 으로 가린다(§1-3). **서버 권한 · `allowed_tabs` 규칙은 그대로.** 메뉴에 없는 탭이 주소 해시(`#triage`, 약 :2459)로 열리는 것은 기존 동작이라 이번에 건드리지 않고 메모만 남긴다(7단계 권한 관리) |
| **B8** | **조치율이 "대상 없음"일 때 100% 초록으로 나온다.** 담당 서버가 하나도 없는 사용자(auditor 등)도 "내 서버 조치율 100%"를 본다. | `_computeMyVulnSummary` 약 :366 `pct: total ? … : 100`, `renderSecurityHero` 약 :424 | 계산 함수는 그대로 두고, **표시만** `total === 0` 이면 `–`(톤 없음)로. 심사 준비 링의 빈 상태(`'–'`, 약 :2800)와 같은 규칙. **✋ 컨펌** |
| **B9** | `renderSecurityHero` 가 처음에 두 번 돌고 서로 덮어쓸 수 있다. `applyRoleBasedTabs`(약 :5432)가 summary 를 받기 **전에** 한 번 부르고(경보 · Critical 이 0 으로 잠깐 보임), `renderOverview` 가 또 부른다. 둘 다 `await fetch` 뒤에 `innerHTML` 을 쓰는데 `o` 는 await **앞**에서 읽으므로, 먼저 시작한 쪽이 늦게 끝나면 0 이 남는다. `/vulnerabilities/risk-summary` 도 두 번 받는다. | 약 :383 · :571 · :5432 | 순번 가드 + `o` 를 await 뒤에 읽기 + 첫 호출 제거(§3-4) |
| **B10** | 같은 API 를 겹쳐 받는다: `/dashboard/evidence-gaps` 를 상태 띠와 작업 큐가 따로(2번), `/assets` 를 미니 카드 3개가 **꺼져 있어도**(기본값) 매번 받는다(약 9KB). 패널 편집에서 **요약 카드 체크 하나를 바꿀 때마다** `renderOverview` 전체가 돌아 risk-summary · evidence-gaps · pdca 를 다시 받는다(약 :686). | 약 :475 · :5309 · :945 · :686 | `_fetchGaps()` 공유, 미니 카드가 보일 때만 `/assets`, `_renderOverviewCards()` 분리(§4 · §5) |
| **B11** | [새로고침](`#refresh_dashboard`)은 `loadDashboard` 만 부른다. 상태 띠는 공백 수를 새로 받지만 작업 큐 카드는 옛 숫자로 남아 **둘이 어긋날 수 있다.** | 약 :992, `loadEvidenceGaps` 는 게이팅 · 언어 전환 때만 | `loadDashboard` 끝에서 `_fetchGaps(true)` 뒤 둘 다 다시 그림 |
| **B12** | summary 실패 글자를 `#overview_cards` 에 쓰는데, 이 칸은 요약 카드가 모두 꺼져 있으면(기본값) `display:none` 이다. **두 번째부터의 실패는 화면에 보이지 않는다**(상태 줄 한 줄만 바뀜). | `loadDashboard` 약 :972 · :988, `renderOverview` 약 :593 | 새 `#dash_notice` 에 `MoriUI.errorInto` |
| **B13** | 첫 실행 안내의 [Zabbix 연결 가이드 →] 와 [Fleet 연결 가이드 →] 가 **같은 곳**(`switchTab('guides')` — 마지막으로 본 가이드)으로 간다. | 템플릿 :43-44 | `data-goto="guides:zabbix_setup"` / `guides:fleet_install` |
| **B14** | "Critical 취약점" KPI 는 모든 소스 합(**3**: fleet 1 + trivy 2)인데, 누르면 Trivy 탭(Critical **2**)으로 간다. 숫자가 맞지 않아 보인다. | `overview.critical_vulns`(`payloads.py:88`) 대 `/assets` `trivy.critical` | 이번 단계는 **알리기만** 한다(계산 변경 금지). 대안: KPI 아래 글자에 "모든 소스" 표기(§3-3) |
| **B15** | 위험 TOP 의 등급은 **사람이 평가하지 않은 자동 제안값**일 수 있는데(`assessed:false` — 데모는 6건 모두, `assessed: 0`) 화면은 구분하지 않는다. | risk-summary 실측 | 목록 머리에 "평가 완료 {a} / {t}" + 평가 전 행에 "자동 제안" 칩(§3-3). 정직한 지표 원칙에 맞춘 **표시 추가**이고 계산은 그대로 |
| **B16** | `/auth/me` 가 실패하면 게이팅이 돌지 않아, admin · security 전용인 `#evidence_gap_card` 가 "로딩 중…" 인 채로 **모든 사용자에게 계속 보인다**(템플릿 기본값이 보임). `#acc_gov_dash_section` 은 기본이 숨김이라 괜찮다. | 템플릿 :60, `_applyEvidenceGating` 약 :3436 | 템플릿 기본을 `hidden` 으로(§4-2) |

> 참고(바꾸지 않음): 홈과 심사 준비 탭의 "준비율"은 둘 다 `pass / total_checks`(12/26 = **46%**)이고, 서버 `pass_rate` 는 해당 없음을 뺀 `pass / checked`(12/25 = **48.0**)다. 두 화면이 서로는 일치하므로 이번 단계에서는 손대지 않는다. 어느 쪽이 기준인지는 9단계(심사 준비)에서 정한다.

### 0-5. 지킬 것 — 정직한 지표 · 권한

- **계산식을 바꾸지 않는다.** `readiness = round(pass / total_checks × 100)`, 셋업 5단계의 완료 판정 5개, `_computeMyVulnSummary`(조치 = 계획 + 예외, 건수 상한 = 전체), `gapTotal > 0` 판정은 그대로다. B1 만 "서버 합계를 쓴다"로 바뀐다.
- 통제 커버리지 %는 **검토 완료(reviewed) + 증적이 연결된 통제만** 센다(`loadControlTree` 약 :3601 의 `cov.review`). 이 값은 심사 준비 탭의 것이고 홈에는 없다. **홈의 "심사 준비 %"는 PDCA 통과율이며 커버리지가 아니다** — 두 숫자를 합치거나 이름을 바꾸지 않는다. 대신 아래 글자로 분모를 보인다("점검 26개 중 통과 12개").
- 가짜 숫자 금지: 데이터가 없으면 `–` 또는 빈 상태를 쓴다(B8).
- 역할별 동작은 §9 표 그대로 유지한다. 게이팅 함수 이름(`_canAssessRisk` · `_canViewEvidence` · `_canViewAccounts` · `_applyRiskGating` · `_applyEvidenceGating` · `_applyAccountGating`)과 역할 목록은 바꾸지 않는다.

### 0-6. 공용 부품을 쓸 때의 함정

- `css/dashboard.css:57` 의 전역 `button { padding:10px 16px; border-radius:12px; background:var(--c-blue); color:#fff }` 가 모든 버튼에 걸린다. `.ui-btn` · `button.ui-kpi` 는 클래스가 이겨서 괜찮다. **새 부품의 버튼은 `all: unset` 으로 시작한다**(§8 CSS).
- `.card h2 { margin: 0 0 14px }`(:24)가 머리줄 안 제목에도 걸린다 → `.row-between > h2 { margin: 0 }` 을 **그 뒤에** 둔다.
- 표시 토글이 두 가지다: 설정(패널 편집)은 `.hidden` 클래스(`setSectionVisible` — id 가 `<key>_section`), 권한은 인라인 `style.display`. 템플릿에서 인라인 style 을 없애려면 **권한 쪽도 `.hidden` 클래스로** 바꾼다. 두 토글이 같은 요소에 걸리는 곳은 없다(`evidence_gap_card` · `acc_gov_dash_section` · `mori_state_strip` · `mori_setup_rail` 은 설정 키가 아니다).
- `.ui-btn` 은 `display:inline-flex` 라 `hidden` 속성이 먹지 않는다 → 숨길 때는 `.hidden` 클래스를 쓴다.
- 헤드리스 검사(`scripts/dashboard_headless_check.py`)는 4단계에서 ui-kit.js 를 싣게 고쳐졌다. 그래도 백엔드가 없으므로 **모든 로더에 `if (!window.MoriUI)` 대체 경로와 fetch 실패 경로**를 둔다.
- 표 머리는 `label: tt('키','한국어')` 로 쓴다(`tests/test_i18n_parity.py` 의 `_TT` 정규식이 리터럴만 찾는다). 합성 키(`'dash.home.card.' + key`)는 `tests/test_i18n_keys.py` 에 검사를 더한다(§10).
- `#dash_grid > section` 은 `resize: horizontal; overflow: auto; width: 460px`. 저장 키는 `localStorage['mori_panel_widths']` = `{<section id>: px}` → **섹션 id 를 바꾸면 저장한 크기가 사라진다.**

### 0-7. 상태표(`kit` STATUS)에 더할 것

```python
    "collector": {  # 수집기(소스) 동기화 상태 — 대시보드 Source Coverage (source_coverage[].status + is_stale)
        "success": ("success", None, "정상", "Healthy"),
        "running": ("info", "status_clock", "수집 중", "Syncing"),
        "error": ("danger", None, "오류", "Error"),
        "unknown": ("neutral", None, "알 수 없음", "Unknown"),
        "stale": ("warning", None, "오래됨", "Stale"),   # is_stale=true 일 때 상태 옆에 하나 더
    },
```

`kit` 의 `UI_TEXT` 에 (단계 표시 낭독 · "지금" 꼬리표):

```python
    "ui.step.done": ("완료", "Done"),
    "ui.step.now": ("지금", "Now"),
    "ui.step.todo": ("대기", "To do"),
```

`kit` 의 `ICONS` 에 (선택 — 원본 도구 링크용, Tabler `external-link`):

```python
    "nav_external": "<path d=\"M12 6h-6a2 2 0 0 0 -2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-6\"></path><path d=\"M11 13l9 -9\"></path><path d=\"M15 4h5v5\"></path>",
```

| 화면의 값 | 쓰는 것 |
|---|---|
| 위험도 `매우높음` · `높음` · `중간` · `낮음` | 기존 kind **`risk`** (`_riskBadge` 대신 `MoriUI.statusBadge('risk', level, {small:true})`) |
| 심각도 `critical` · `high` … (취약점 · 경보 · 활동) | 기존 kind **`severity`** (소문자는 ui-kit.js 가 대문자로 찾는다) |
| 호스트 `online` · `offline` · `unknown` | 기존 kind `host` |
| 수집기 `success` · `running` · `error` · `unknown` + `is_stale` | **새 kind `collector`** |
| 계정 이상 4종 | 기존 kind `account` (5단계가 씀) |
| 소스(`zabbix` · `fleet` · `trivy` · `wazuh` · `host_log`) · 엔터티 종류 · "자동 제안" · "모든 소스" | **칩** `MoriUI.chip` (상태 아님, 색 없음) |
| 셋업 단계 완료 · 지금 · 대기 | 상태 배지가 아니다 → `.ui-stepper`(지금 = 포인트 색, 완료 = 체크 아이콘 + 글자) |
| "FRESH" | **보이지 않는다** — 정상은 색을 쓰지 않는다. 오래된 것만 `collector:stale` 로 보인다(결정 D4) |

`test_unified_rules` 에 한 줄: `tone("collector","error") == tone("host","offline")`, `tone("collector","stale") == tone("triage","pending")`(사람이 봐야 함 = 주의).

### 0-8. 정할 것 (컨펌 때 함께)

| # | 결정 | 권장 |
|---|---|---|
| D1 | B1 — 증적 공백 합계를 서버 `total`(27)로 | 예 |
| D2 | 셋업 레일 위치 | **지금 자리 유지**(상태 띠 바로 아래). 5/5 가 되면 머리줄 한 줄만 남기고 단계 목록을 접는다(`hidden`). pages §2-1 의 "아래로 옮김"은 하지 않는다 — 진행 중인 사용자에게는 맨 위가 맞다 |
| D3 | 조치율 막대 색 | 막대는 **포인트 색 고정**(계획 Phase 0-2: 진행 표시는 포인트 색). 80/50 기준의 초록 · 노랑 · 빨강은 **KPI 타일의 톤(아이콘 + 숫자)** 에만 남긴다 |
| D4 | "FRESH" 배지 없애기 | 예 |
| D5 | B7 — 못 보는 탭으로 가는 홈 링크를 눌러지지 않게 | 예 (서버 · 메뉴 규칙은 그대로) |
| D6 | B8 — 대상 0건이면 조치율 `–` | 예 |
| D7 | 작업 큐 카드의 기본 너비 | `#evidence_gap_card { width: 100% }` (타일 8개가 한두 줄에). 사용자가 끌어서 바꾼 크기는 그대로 우선한다 |
| D8 | 섹션 제목 4개의 한국어 값 | "수집 소스 현황" · "호스트 최신 상태" · "호스트별 위험 요약" · "최근 활동" (영어 값은 그대로) |

---

## 1. 화면 틀 — 템플릿 (`tpl/screens/dashboard.py`)

### 1-1. 지울 색 · 인라인 (실측: hex 32 · `style=` 66 · `on*=` 12)

| 구역 | hex | style | on* |
|---|---|---|---|
| 패널 편집 (:9-23) | 4 | 11 | 2 |
| 상태 띠 · 셋업 (:25-36) | 1 | 4 | 0 |
| 첫 실행 (:38-46) | 1 | 6 | 2 |
| 요약 카드 자리 (:48) | 1 | 1 | 0 |
| 히어로 (:50-56) | 2 | 4 | 1 |
| 작업 큐 (:60-67) | 1 | 3 | 0 |
| 인프라 (:69-78) | 5 | 5 | 2 |
| 계정 거버넌스 (:80-91) | 1 | 6 | 2 |
| PC · 서버 · 취약점 미니 (:92-127) | 16 | 26 | 3 |
| 아래 4개 (:128-150) | 0 | 0 | 0 |

목표: **조각 안에 hex 0 · `style=` 0 · `on*=` 0** (5단계 계정 조각과 같은 기준 — §10 T1).

### 1-2. 목표 마크업 (`_TAB_DASHBOARD_HTML` 전체 교체)

```html
    <!-- ── Tab: Dashboard ── #redesign-georu 6단계: 공용 부품(.ui-kpi · .ui-stepper · .ui-seg · 공용 표). 이동은 data-goto, 처리기는 dashboard.js 위임 -->
    <div class="tab-panel active" id="tab_dashboard">
      <div class="dash-tools">
        <button id="panel_edit_toggle" type="button" class="ui-btn sm" aria-expanded="false" aria-controls="panel_edit_box" data-i18n="dash.panel.edit">패널 편집</button>
      </div>
      <section id="panel_edit_box" class="card dash-edit hidden" aria-labelledby="panel_edit_title">
        <h2 id="panel_edit_title" data-i18n="dash.panel.edit_title">표시할 패널 선택</h2>
        <div class="subtext" data-i18n="dash.panel.edit_sub">보고 싶은 것만 켜세요. 자동 저장돼서 다음에도 그대로예요.</div>
        <h3 id="panel_edit_cards_lbl" data-i18n="dash.panel.group.cards">요약 카드</h3>
        <div id="panel_edit_cards" class="ui-checks" role="group" aria-labelledby="panel_edit_cards_lbl"></div>
        <h3 id="panel_edit_sections_lbl" data-i18n="dash.panel.group.sections">패널</h3>
        <div id="panel_edit_sections" class="ui-checks" role="group" aria-labelledby="panel_edit_sections_lbl"></div>
        <div class="dash-edit-foot">
          <span class="hint" data-i18n="dash.panel.resize_hint">패널 오른쪽-아래 모서리를 드래그해 크기를 조절할 수 있어요 (브라우저에 저장)</span>
          <button id="panel_layout_reset" type="button" class="ui-btn sm" data-i18n="dash.panel.reset_layout">크기 초기화</button>
        </div>
      </section>
      <div id="dash_notice"></div>
      <!-- 상태 요약: admin · security (renderMoriHeader). 전부 실데이터 -->
      <section id="mori_state_strip" class="dash-strip hidden" aria-labelledby="mori_state_lbl">
        <h2 id="mori_state_lbl" class="ui-sr-only" data-i18n="dash.home.state_aria">현재 상태 요약</h2>
        <div class="ui-kpis" id="mori_state_strip_body"></div>
        <div class="dash-strip-cta" id="mori_state_cta"></div>
      </section>
      <!-- 셋업 진행: 5단계 완료 · 지금을 실데이터로 판정 -->
      <section class="card hidden" id="mori_setup_rail">
        <div class="mori-setup-head">
          <h2 id="mori_setup_title" data-i18n="dash.setup.title">셋업 진행</h2>
          <span class="note" id="mori_setup_note"></span>
          <span class="pct" id="mori_setup_pct"></span>
        </div>
        <div id="mori_setup_rail_body"></div>
      </section>
      <!-- 첫 방문 안내: 연결된 소스가 없을 때만 (renderFirstRunGuide) -->
      <section class="card dash-firstrun hidden" id="mori_first_run">
        <div class="eyebrow" data-i18n="dash.firstrun.step">지금 할 일 · 1단계</div>
        <h2 data-i18n="dash.firstrun.title">아직 연결된 데이터 소스가 없어요</h2>
        <div class="subtext" data-i18n="dash.firstrun.body">MORI는 Zabbix·Fleet 같은 도구가 모은 정보로 증적을 만듭니다. 가이드를 따라 하나만 연결해도 이 화면이 채워지기 시작해요.</div>
        <div class="acts">
          <button type="button" class="ui-btn primary" data-goto="guides:zabbix_setup" data-i18n="dash.firstrun.zabbix">Zabbix 연결 가이드 →</button>
          <button type="button" class="ui-btn" data-goto="guides:fleet_install" data-i18n="dash.firstrun.fleet">Fleet 연결 가이드 →</button>
        </div>
      </section>
      <!-- 요약 카드 (패널 편집으로 켬, 기본 꺼짐) -->
      <section class="ui-kpis dash-overview hidden" id="overview_cards" aria-labelledby="panel_edit_cards_lbl"></section>
      <!-- 보안 히어로: 역할별 (renderSecurityHero) -->
      <section class="card" id="security_hero_section">
        <div class="row-between">
          <h2 data-i18n="dash.hero.section">지금 봐야 할 보안 현황</h2>
          <button type="button" id="hero_goto_risk" class="ui-btn sm ghost hidden" data-goto="assets:trivy" data-i18n="dash.hero.goto_risk">위험 매트릭스 →</button>
        </div>
        <div id="security_hero_body" class="dash-body"><span class="empty" data-i18n="dash.dyn.loading">로딩 중…</span></div>
      </section>
      <div id="dash_grid">
          <!-- 오늘의 작업 큐 (admin · security — _applyEvidenceGating 가 켠다) -->
          <section class="card hidden" id="evidence_gap_card">
            <div class="row-between">
              <h2 data-i18n="dash.gap.title">오늘의 작업 큐 (증적 공백)</h2>
              <span id="evidence_gap_ts" class="dash-meta"></span>
            </div>
            <div class="subtext" data-i18n="dash.gap.sub">아직 증적이 안 남은 미조치 항목이에요. 카드를 누르면 해당 탭으로 가요.</div>
            <div id="evidence_gap_box"></div>
          </section>
          <section class="card" id="infra_status_section">
            <div class="row-between">
              <h2 id="infra_title" data-i18n="dash.infra.title">인프라 현황</h2>
              <div class="ui-seg" role="group" aria-labelledby="infra_title">
                <button type="button" id="infra_win_24" data-infra-win="24h" aria-pressed="true">24h</button>
                <button type="button" id="infra_win_12" data-infra-win="12h" aria-pressed="false">12h</button>
              </div>
            </div>
            <div id="infra_status_body" class="dash-body"></div>
          </section>
          <!-- 계정 거버넌스 요약 (계정 열람 역할 — _applyAccountGating 가 켠다). 타일은 5단계 _renderAccKpis 가 그린다 -->
          <section class="card hidden" id="acc_gov_dash_section">
            <div class="row-between">
              <h2 data-i18n="dash.acc.title">계정 거버넌스 (접근권한 검토)</h2>
              <div class="dash-acts">
                <span id="acc_summary" class="dash-meta"></span>
                <button type="button" id="acc_dash_csv_btn" class="ui-btn sm" data-i18n="dash.acc.csv">CSV</button>
                <button type="button" class="ui-btn sm ghost" data-goto="accounts" data-i18n="dash.acc.detail">계정 탭에서 상세 →</button>
              </div>
            </div>
            <div class="subtext" data-i18n="dash.acc.sub">서버·PC의 로컬 계정을 LDAP·승인 대장과 대조해 이상 계정을 찾아요. ISMS-P 2.5.1·2.5.5·2.5.6 접근권한 검토 증적이에요.</div>
            <div class="ui-kpis sm" id="acc_finding_cards"></div>
          </section>
          <section class="card" id="fleet_status_section">
            <div class="row-between">
              <h2 data-i18n="dash.fleet.title">PC 자산 현황</h2>
              <button type="button" class="ui-btn sm ghost" data-goto="assets" data-i18n="dash.fleet.detail">자산 현황에서 상세 →</button>
            </div>
            <div id="fleet_status_body" class="dash-body"></div>
          </section>
          <section class="card" id="zabbix_status_section">
            <div class="row-between">
              <h2 data-i18n="dash.zabbix.title">서버 자산 현황</h2>
              <button type="button" class="ui-btn sm ghost" data-goto="assets:zabbix" data-i18n="dash.fleet.detail">자산 현황에서 상세 →</button>
            </div>
            <div id="zabbix_status_body" class="dash-body"></div>
          </section>
          <section class="card" id="trivy_status_section">
            <div class="row-between">
              <h2 data-i18n="dash.vuln.title">취약점 현황</h2>
              <button type="button" class="ui-btn sm ghost" data-goto="assets:trivy" data-i18n="dash.fleet.detail">자산 현황에서 상세 →</button>
            </div>
            <div id="trivy_status_body" class="dash-body"></div>
          </section>
          <section class="card" id="source_coverage_section">
            <h2 data-i18n="dash.card.source_coverage">수집 소스 현황</h2>
            <div class="subtext" data-i18n="dash.card.source_coverage.sub">운영자가 노출을 허용한 경우에만 source 상태를 표시합니다.</div>
            <div id="source_coverage"></div>
          </section>
          <section class="card" id="latest_status_section">
            <h2 data-i18n="dash.card.latest_status">호스트 최신 상태</h2>
            <div class="subtext" data-i18n="dash.card.latest_status.sub">조치가 필요한 offline / unknown 호스트를 우선 확인합니다.</div>
            <div id="latest_status"></div>
          </section>
          <section class="card" id="risk_summary_section">
            <h2 data-i18n="dash.card.risk_summary">호스트별 위험 요약</h2>
            <div class="subtext" data-i18n="dash.card.risk_summary.sub">alert, 취약점, 상태를 기준으로 우선 대응 대상을 확인합니다.</div>
            <div id="risk_summary"></div>
          </section>
          <section class="card" id="recent_activity_section">
            <h2 data-i18n="dash.card.recent_activity">최근 활동</h2>
            <div class="subtext" data-i18n="dash.card.recent_activity.sub">운영자가 허용한 범위에서 최근 이벤트와 관측값을 보여줍니다.</div>
            <div id="recent_activity"></div>
          </section>
      </div>
      <div class="status-line" id="dashboard_status" role="status" aria-live="polite" data-i18n="dash.status.initializing">초기화 중…</div>
    </div>
```

### 1-3. 유지 · 새 · 없어지는 id

- **그대로 둔다** (JS · 설정 키 · 저장된 크기와 묶여 있음): `tab_dashboard` · `panel_edit_toggle` · `panel_edit_box` · `panel_edit_cards` · `panel_edit_sections` · `panel_layout_reset` · `mori_state_strip` · `mori_state_strip_body` · `mori_setup_rail` · `mori_setup_note` · `mori_setup_pct` · `mori_setup_rail_body` · `mori_first_run` · `overview_cards` · `security_hero_section` · `security_hero_body` · `dash_grid` · `evidence_gap_card` · `evidence_gap_ts` · `evidence_gap_box` · `infra_status_section` · `infra_win_24` · `infra_win_12` · `infra_status_body` · `acc_gov_dash_section` · `acc_summary` · `acc_finding_cards` · `fleet_status_section` · `zabbix_status_section` · `trivy_status_section` · `source_coverage_section` · `source_coverage` · `latest_status_section` · `latest_status` · `risk_summary_section` · `risk_summary` · `recent_activity_section` · `recent_activity` · `dashboard_status`.
- 모달: `overview_modal` · `overview_modal_title` · `overview_modal_copy` · `overview_modal_body` (`tests/test_api_server.py:90 · :122` 가 `overview_modal` 을 확인).
- **새 id**: `panel_edit_title` · `panel_edit_cards_lbl` · `panel_edit_sections_lbl` · `dash_notice` · `mori_state_lbl` · `mori_state_cta` · `mori_setup_title` · `hero_goto_risk` · `infra_title` · `acc_dash_csv_btn` · `fleet_status_body` · `zabbix_status_body` · `trivy_status_body` · `overview_modal_x`.
- **없어지는 id** (10개, `loadFleetStatus` 만 씀 — tests · scripts 에서 쓰지 않음을 grep 으로 확인): `fleet_total` · `fleet_online` · `fleet_offline` · `zabbix_total` · `zabbix_online` · `zabbix_offline` · `trivy_affected_hosts` · `trivy_total_vulns` · `trivy_critical` · `trivy_high`.
- tests · scripts 가 실제로 붙잡는 것(작성 시점 grep): `overview_modal`(test_api_server) · JS 안의 글자 `access_uncovered`(`test_dashboard_render.py:73`) · `typeof renderMoriHeader==='function'`(`scripts/dashboard_headless_check.py:70`) · `source_coverage` / `latest_status` / `recent_activity` 는 **API 응답 키**(test_api_server:234-249, 화면과 무관) · 설정 키 `sections.source_coverage`(:328). `scripts/ui_scenarios_check.py` 는 홈의 id 를 쓰지 않는다(`#shell_other` 만 — 셸). **`access_uncovered` 글자와 `renderMoriHeader` 함수 이름은 꼭 남긴다.**

### 1-4. 이동 처리 — `data-goto` 하나로 (dashboard.js, 홈 블록 맨 위)

```js
    // #redesign-georu 6단계 — 대시보드 홈: 공용 부품(MoriUI)으로 다시 짬. 계산식 · 역할 규칙은 그대로.
    let _allowedTabs = [];                    // /auth/me allowed_tabs — applyRoleBasedTabs 가 채운다. 비어 있으면(받기 전 · 실패) 막지 않는다
    function _canOpenTab(tab) {               // B7: 메뉴에 없는 탭으로 가는 링크를 만들지 않는다 (서버 권한과 무관, 보이는 것만 맞춤)
      if (tab === 'accounts') return _canViewAccounts();
      return !_allowedTabs.length || _allowedTabs.includes(tab);
    }
    function _gotoTab(spec) {                 // 'assets:trivy' · 'guides:zabbix_setup' · 'compliance'
      const [tab, sub] = String(spec || '').split(':');
      if (!tab || !_canOpenTab(tab)) return;
      switchTab(tab);
      if (tab === 'assets' && sub) switchAssetTab(sub);
      if (tab === 'guides' && sub && guideSubBtns[sub]) switchGuideTab(sub);
    }
    const _gotoAttr = (spec) => (_canOpenTab(String(spec).split(':')[0]) ? `data-goto="${spec}"` : '');   // '' → MoriUI.kpi 가 <div> 로 그림
    function _syncDashLinks() {               // 템플릿에 박힌 [data-goto] 버튼을 역할에 맞춰 숨김. applyRoleBasedTabs 끝에서 부른다
      document.querySelectorAll('#tab_dashboard button.ui-btn[data-goto]').forEach((b) => {
        if (b.id === 'hero_goto_risk') return;                       // 이 버튼은 renderSecurityHero 가 정한다
        b.classList.toggle('hidden', !_canOpenTab(b.getAttribute('data-goto').split(':')[0]));
      });
    }
    document.getElementById('tab_dashboard')?.addEventListener('click', (e) => {
      const t = e.target;
      const g = t.closest('[data-goto]'); if (g) { _gotoTab(g.getAttribute('data-goto')); return; }
      const lv = t.closest('[data-risk-level]'); if (lv) { openRiskLevelModal(lv.getAttribute('data-risk-level')); return; }
      const ov = t.closest('[data-overview-key]'); if (ov) { showOverviewDetail(ov.getAttribute('data-overview-key')); return; }
      const w = t.closest('[data-infra-win]'); if (w) { setInfraWindow(w.getAttribute('data-infra-win')); return; }
      if (t.closest('#panel_edit_toggle')) { togglePanelEdit(); return; }
      if (t.closest('#panel_layout_reset')) { resetPanelLayout(); return; }
      if (t.closest('#acc_dash_csv_btn')) openCsvPreview({ title: tt('dash.acc.csv_preview_title', '계정 거버넌스 CSV 미리보기'), filename: 'mori-accounts-overview.csv', url: '/accounts/overview.csv' });
    });
    document.getElementById('panel_edit_box')?.addEventListener('change', (e) => {
      const i = e.target.closest('input[data-panel-kind]'); if (i) onPanelToggle(i.getAttribute('data-panel-kind'), i);
    });
```

- `guideSubBtns` 는 가이드 블록의 전역이다(약 :3125). `switchTab('guides')` 가 `buildGuideSubTabs()` 를 먼저 부르므로 그 뒤에 `switchGuideTab(sub)` 가 안전하다.
- `#acc_finding_cards` 의 클릭은 5단계의 `on('acc_finding_cards','click', …)`(약 :5092)가 맡는다. 타일에 `data-goto` 가 없으므로 위 리스너와 겹치지 않는다.
- `applyRoleBasedTabs` 에 **두 줄만** 더한다: `const allowed = me.allowed_tabs || [];` 바로 아래 `_allowedTabs = allowed;`, 그리고 게이팅 3종 뒤에 `_syncDashLinks();`.
- 인라인 처리기가 없어지면 `window.togglePanelEdit` · `window.resetPanelLayout` · `window.onPanelToggle` · `window.setInfraWindow` 노출은 필요 없다(템플릿 · console.js · shell.js 에서 쓰지 않음을 grep 으로 확인). 남겨도 무방하다.

---

## 2. 상태 요약 띠 + 셋업 진행 (`renderMoriHeader`)

### 2-1. 지금

- 띠: `.mori-strip` 안에 `.ms-metric` 3개(호스트 · 증적 공백 · 심사 준비) + `.ms-div` + `.ms-cta` 버튼. 숫자 색 `.ms-v.red/.green`.
- 레일: `.mori-rail` > `.mori-step.done/.now/.todo` 5개 — `div role="button" tabindex="0"` + 인라인 `onclick` · `onkeydown` · `style="cursor:pointer"`, 완료 표시는 글자 `✓`.
- 인라인: style 3 · `.style.display` 4 · on* 4 · hex 0. CSS 쪽 문제: `content:"지금"`(B5), `.mori-step.todo { opacity:.62 }`(흐린 글자가 더 흐려져 대비 미달).
- 보이는 조건: `_canAssessRisk()` 이고, `hosts === 0 && sources_reporting === 0 && ingested_records === 0` 이 **아닐** 때. 아니면 둘 다 숨김(첫 실행 안내가 대신 뜸).

### 2-2. 상태값

| 값 | 표시 |
|---|---|
| 증적 공백 > 0 / = 0 | KPI 톤 `danger` / `success` (아이콘 `data_checklist`) |
| 심사 준비 % | **톤 없음**(B4) + 진행 막대 |
| 단계 완료 · 지금 · 대기 | `.ui-stepper` 의 `done` · `now` · `todo` (`ui.step.*`) |

### 2-3. 목표 JS (계산은 그대로, 그리는 부분만)

```js
    const _GAP_TOTAL_KEYS = ['vuln_pending', 'untriaged_alerts', 'code_review_pending', 'control_pending', 'unmapped_assets', 'access_uncovered'];  // 서버 total 과 같은 6개 (routes/compliance.py) — overdue 는 부분집합, exceptions_expiring 은 공백 아님
    function _gapTotal(data) {                // B1: 서버 합계를 쓴다. 옛 서버(필드 없음)면 같은 6개를 더한다
      if (data && typeof data.total === 'number') return data.total;
      const g = (data && data.gaps) || {};
      return _GAP_TOTAL_KEYS.reduce((s, k) => s + Number(g[k] || 0), 0);
    }
    let _gapsPromise = null;
    function _fetchGaps(force) {              // B10: 상태 띠 · 작업 큐가 같은 응답을 쓴다
      if (!_canViewEvidence()) return Promise.resolve(null);         // 서버가 403 을 주는 역할은 부르지 않는다
      if (!_gapsPromise || force) _gapsPromise = fetch('/dashboard/evidence-gaps').then((r) => (r.ok ? r.json() : null)).catch(() => null);
      return _gapsPromise;
    }
```

`renderMoriHeader()` 순서:
1. `stripSec` · `railSec` 가 없으면 끝. `hide()` 는 `classList.add('hidden')` 둘 다(인라인 `style.display` 를 쓰지 않는다).
2. `!_canAssessRisk()` → `hide()`. `!window.MoriUI` → `hide()`(헤드리스 대체 경로).
3. `o = _lastOverviewData`, 첫 실행 조건이면 `hide()`. (지금과 같음)
4. `const gapData = await _fetchGaps(); const gaps = (gapData && gapData.gaps) || {}; const gapTotal = _gapTotal(gapData); const unmapped = Number(gaps.unmapped_assets || 0);`
5. `/compliance/pdca` → `totalChecks` · `weak` · `readiness` · `pass`. **식은 지금 그대로**(약 :483).
6. 띠:
```js
      const U = window.MoriUI;
      const tiles = [
        { label: tt('dash.stat.hosts', '호스트'), value: hosts, icon: 'infra_server',
          sub: U.t('dash.stat.host_sub', '온라인 {on} · 오프라인 {off}', { on: online, off: offline }) },
        { label: tt('dash.stat.gap', '증적 공백'), value: gapTotal, unit: tt('dash.dyn.unit_count', '건'), icon: 'data_checklist',
          tone: gapTotal > 0 ? 'danger' : 'success', attrs: _gotoAttr('compliance') },
      ];
      if (readiness !== null) tiles.push({ label: tt('dash.stat.ready', '심사 준비'), value: readiness, unit: '%', icon: 'people_shield',
        sub: U.t('dash.home.ready_sub', '점검 {t}개 중 통과 {p}개', { t: totalChecks, p: pass }), progress: readiness, attrs: _gotoAttr('compliance') });
      document.getElementById('mori_state_strip_body').innerHTML = tiles.map(U.kpi).join('');
      document.getElementById('mori_state_cta').innerHTML = _canOpenTab('compliance')
        ? `<button type="button" class="ui-btn primary" data-goto="compliance">${escapeHtml(gapTotal > 0
            ? U.t('dash.stat.cta_gap', '증적 공백 {n}건 보러 가기 →', { n: gapTotal }) : tt('dash.stat.cta_ready', '심사 준비 현황 →'))}</button>` : '';
      stripSec.classList.remove('hidden');
```
7. 레일: `steps` 배열(약 :498-504)은 **그대로** 두고 그리기만 바꾼다.
```js
      let nowSet = false;
      const goHint = tt('dash.setup.go', '클릭하면 이동');
      document.getElementById('mori_setup_rail_body').innerHTML = U.stepper(steps.map((st) => {
        let state = 'todo';
        if (st.done) state = 'done'; else if (!nowSet) { state = 'now'; nowSet = true; }
        const go = _gotoAttr(st.tab);
        return { title: st.t, sub: st.s, state, attrs: go ? `${go} title="${escapeHtml(st.t + ' — ' + goHint)}"` : '' };
      }), { label: tt('dash.setup.title', '셋업 진행') });
      document.getElementById('mori_setup_rail_body').classList.toggle('hidden', doneCount === steps.length);   // D2: 다 끝나면 머리줄만
      railSec.classList.remove('hidden');
```
`mori_setup_pct` · `mori_setup_note` 글자는 지금 그대로다(`{doneCount} / 5 · n%`, `— 다음: {t}`).

- `MoriUI.kpi` 에 `progress` 옵션을 더한다(§8 JS). 그 밖의 값은 지금 있는 옵션으로 된다.
- `U.t(key, fb, vars)` 는 `{n}` 치환을 해 준다. 지금의 `.replace('{n}', …)` 는 그대로 둬도 된다.

### 2-4. 다시 쓰는 키 · 새 키

다시 씀: `dash.stat.{hosts,host_sub,gap,ready,cta_gap,cta_ready}` · `dash.setup.*` 19개 전부 · `dash.dyn.unit_count`. 새 키: `dash.home.state_aria` · `dash.home.ready_sub` · `ui.step.*`(§7).

---

## 3. 보안 히어로 (`renderSecurityHero`) — 역할별

### 3-1. 지금

| 역할 | 그리는 것 | API |
|---|---|---|
| `_canAssessRisk()` = **admin · security** | KPI 4개(매우높음 위험 · 높음 위험 · 24h 경보 · Critical 취약점, `_heroKpi` + 인라인 `onclick`) + "위험 TOP · 위험점수순" 목록 6줄(순위 숫자 · `_riskBadge` · CVE · 호스트 · 심각도 글자 · 위험점수) + [전체 보기 →] | `/vulnerabilities/risk-summary?source=trivy` — 결과를 전역 `_riskSummary`(+ `.map`)에 넣는다. **`openRiskModal` · `openRiskLevelModal` 이 이 전역을 읽으므로 이 대입은 꼭 남긴다** |
| 그 밖 = **monitor · auditor · helpdesk · user** | KPI 3개(내 서버 취약점 · 내 서버 조치율 · 24h 경보) + "내 담당 서버 조치 현황" 6줄(호스트 · `C n` · `H n` · 막대 · `done/total (n%)`) — **위험 등급 · 위험점수는 보이지 않는다** | `_assetCache.trivy` (없으면 `/assets`) → `_computeMyVulnSummary` |

"내 서버" = `me.assigned_servers`(호스트명, 대소문자 무시)에 있거나 `owner` 가 `me.display_name` 과 같은 trivy 행.

### 3-2. 지울 색 · 인라인 (hex 40 · style 30 · on* 4 — `_heroKpi` 포함)

- `_heroKpi`(약 :349-351) 통째로: `#ffffff` · `#D8DEE4` · `#1F2328`, `onclick="${onclick}"`.
- KPI 숫자 색: `#D1242F` ×5 · `#9A6700` ×2 · `#1A7F37` ×2 (색만으로 상태를 전함).
- `rankColor`(약 :397) — 1 · 2 · 3위 숫자 색. 의미 없는 장식색이라 없앤다.
- JS 안의 `<style>.hero-rank-row{…}</style>`(약 :400) — JS 전체에서 이곳 하나.
- 심각도 글자 색 `it.severity==='critical'?'#D1242F':'#9A6700'`(약 :409), 위험점수 색 `RISK_LEVEL_COLORS[it.level]`(약 :412).
- "내 서버" 줄: `C n` 빨강 · `H n` 노랑(약 :433), 막대 색 3단(약 :435), 줄마다 인라인 `onclick`.
- `_riskBadge(it.level, true)` — '높음'과 '중간'이 같은 색(`RISK_LEVEL_COLORS`, 약 :2148). 홈에서는 공용 배지로 바꾼다. 함수 자체는 자산 탭이 쓰므로 그대로 둔다(8단계).

### 3-3. 목표 — 위험 역할 (admin · security)

```js
      const bl = risk.by_level || {};
      const vh = bl['매우높음'] || 0, hi = bl['높음'] || 0, al = o.alerts_24h ?? 0, cv = o.critical_vulns ?? 0;
      const kpis = U.kpis([
        { label: tt('dash.hero.critical_risk', '매우높음 위험'), value: vh, tone: vh ? 'critical' : '', icon: 'status_error', attrs: 'data-risk-level="매우높음"' },
        { label: tt('dash.hero.high_risk', '높음 위험'), value: hi, tone: hi ? 'danger' : '', icon: 'status_error', attrs: 'data-risk-level="높음"' },
        { label: tt('dash.hero.alerts', '24h 경보'), value: al, tone: al ? 'danger' : '', icon: 'status_bell', attrs: _gotoAttr('triage') },
        { label: tt('dash.hero.crit_vulns', 'Critical 취약점'), value: cv, tone: cv ? 'danger' : '', icon: 'status_warning',
          sub: tt('dash.home.all_sources', '모든 소스'), attrs: _gotoAttr('assets:trivy') },          // B14
      ]);
```
- 톤은 kind `risk` 표를 따른다(매우높음 = critical, 높음 = danger). **'높음'이 노랑 → 빨강으로 바뀐다**(1단계에서 컨펌한 통일 표). 0건이면 톤 없음.
- 위험 TOP: `MoriUI.table(listEl, cols, { rows: top, caption: tt('dash.hero.top_title','위험 TOP'), empty: tt('dash.hero.no_risk','평가 대상 취약점이 없습니다.'), onRowClick: (it) => openRiskModal(it.vuln_id) })`. 6줄이라 페이지 바는 숨는다(10행 이하). 행은 `tabindex=0` + Enter/Space 로 열린다.
```js
      const top = (risk.items || []).slice(0, 6).map((it, i) => ({ ...it, _rank: i + 1 }));
      const cols = [
        { key: '_rank', label: tt('dash.home.col.rank', '순위'), num: true },
        { key: 'level', label: tt('dash.home.col.level', '위험도'),
          render: (it) => U.statusBadge('risk', it.level, { small: true }) + (it.assessed ? '' : ' ' + U.chip(tt('dash.home.auto_level', '자동 제안'))) },   // B15
        { key: 'cve', label: tt('dash.home.col.vuln', '취약점'), render: (it) => `<strong>${escapeHtml(it.cve)}</strong><span class="sub">${escapeHtml(it.hostname)}</span>` },
        { key: 'severity', label: tt('dash.home.col.severity', '심각도'), render: (it) => U.statusBadge('severity', it.severity, { small: true }) },
        { key: 'score', label: tt('dash.hero.score', '위험점수'), num: true },
      ];
```
- 목록 머리(표 위):
```html
      <div class="dash-list-head">
        <span>위험 TOP <small>· 위험점수순 · 평가 완료 0 / 6</small></span>          ← dash.hero.top_title · dash.hero.by_score · dash.home.risk_assessed {a}/{t}
        <button type="button" class="ui-btn sm ghost" data-goto="assets:trivy">전체 보기 →</button>   ← dash.hero.view_all (_canOpenTab('assets') 일 때만)
      </div>
      <div id="hero_top_list"></div>
```
- `#hero_goto_risk`: `classList.toggle('hidden', !(_canAssessRisk() && _canOpenTab('assets')))`.

### 3-4. 목표 — 그 밖의 역할 + 공통 뼈대

```js
    let _heroSeq = 0;
    async function renderSecurityHero() {
      const el = document.getElementById('security_hero_body');
      if (!el) return;
      const U = window.MoriUI;
      if (!U) { el.textContent = tt('dash.dyn.loading', '로딩 중…'); return; }       // 헤드리스 대체 경로
      const seq = ++_heroSeq;                                                         // B9: 늦게 끝난 옛 호출이 덮어쓰지 않게
      document.getElementById('hero_goto_risk')?.classList.toggle('hidden', !(_canAssessRisk() && _canOpenTab('assets')));
      if (_canAssessRisk()) {
        let risk = { by_level: {}, items: [], total: 0, assessed: 0 };
        try { const r = await fetch('/vulnerabilities/risk-summary?source=trivy'); if (r.ok) risk = await r.json(); } catch (e) {}
        if (seq !== _heroSeq) return;
        _riskSummary = risk; _riskSummary.map = {};                                   // openRiskModal · openRiskLevelModal 이 읽는다 — 유지
        (risk.items || []).forEach((it) => { _riskSummary.map[it.vuln_id] = it; });
        const o = _lastOverviewData || {};                                            // await 뒤에 읽는다
        /* §3-3 */
      } else {
        let rows = _assetCache.trivy;
        if (!rows || !rows.length) { /* 지금 그대로: /assets → trivy.rows → _assetCache.trivy */ }
        if (seq !== _heroSeq) return;
        const o = _lastOverviewData || {};
        const s = _computeMyVulnSummary(rows);                                        // 계산 그대로
        const none = s.total === 0;                                                   // B8
        const pctTone = none ? '' : (s.pct >= 80 ? 'success' : (s.pct >= 50 ? 'warning' : 'danger'));   // 기준 80 · 50 은 그대로
        el.innerHTML = U.kpis([
          { label: tt('dash.hero.my_vulns', '내 서버 취약점'), value: s.total, tone: s.total ? 'danger' : '', icon: 'infra_server', attrs: _gotoAttr('assets:mine') },
          { label: tt('dash.hero.my_remediation', '내 서버 조치율'), value: none ? '–' : s.pct, unit: none ? '' : '%', tone: pctTone, icon: 'action_tool',
            sub: none ? '' : `${s.done} / ${s.total}`, progress: none ? null : s.pct, attrs: _gotoAttr('assets:mine') },
          { label: tt('dash.hero.alerts', '24h 경보'), value: o.alerts_24h ?? 0, tone: (o.alerts_24h ?? 0) ? 'danger' : '', icon: 'status_bell', attrs: _gotoAttr('triage') },
        ]) + `<div class="dash-list-head"><span>${escapeHtml(tt('dash.hero.my_servers_title', '내 담당 서버 조치 현황'))}</span></div><div id="hero_my_list"></div>`;
        U.table(document.getElementById('hero_my_list'), [
          { key: 'hostname', label: tt('dash.home.col.host', '호스트'), render: (h) => `<strong>${escapeHtml(h.hostname)}</strong>` },
          { key: 'critical', label: U.statusLabel('severity', 'CRITICAL'), num: true },
          { key: 'high', label: U.statusLabel('severity', 'HIGH'), num: true },
          { key: 'pct', label: tt('dash.home.col.progress', '조치 진행'), value: (h) => (h.total ? h.done / h.total : 1),
            render: (h) => { const p = h.total ? Math.round(h.done / h.total * 100) : 100;                // 식 그대로
              return U.progress(p, { small: true, label: h.hostname }) + `<span class="nowrap">${h.done}/${h.total} (${p}%)</span>`; } },
        ], { rows: s.hosts.slice(0, 6), empty: tt('dash.mine.no_vulns', '취약점 없음'), caption: tt('dash.hero.my_servers_title', '내 담당 서버 조치 현황'),
             onRowClick: (h) => openVulnListModal(h.host_id) });
      }
    }
```

- `'assets:mine'` 은 지금의 `shortcutMyServers()`(= `switchTab('assets'); switchAssetTab('mine')` + 계정 메뉴 닫기)와 같은 곳이다.
- `applyRoleBasedTabs` 의 `if (document.getElementById('security_hero_body')) renderSecurityHero();`(약 :5432)는 **지운다.** 바로 뒤의 `loadDashboard` → `renderOverview` 가 역할이 정해진 뒤에 부른다(B9). `renderSecurityHero()` 를 부르는 곳은 이 줄 · `renderOverview` · `onLangChange` 셋뿐이다(grep).
- `_computeMyVulnSummary` · `_myServersVulnBanner`(자산 탭 '내 서버'가 씀)는 **건드리지 않는다.** 배너의 색 · 인라인은 8단계 몫이다.

### 3-5. 다시 쓰는 키 · 새 키

다시 씀: `dash.hero.{section,goto_risk,critical_risk,high_risk,alerts,crit_vulns,top_title,by_score,view_all,score,no_risk,my_vulns,my_remediation,my_servers_title}` · `dash.mine.no_vulns` · `ui.status.risk.*` · `ui.status.severity.*`. 새 키: `dash.home.col.{rank,level,vuln,severity,host,progress}` · `dash.home.auto_level` · `dash.home.risk_assessed` · `dash.home.all_sources`.

---

## 4. 오늘의 작업 큐 (`loadEvidenceGaps`) · 계정 거버넌스 요약

### 4-1. 지금

- 타일 8개(인라인 격자 `repeat(auto-fit,minmax(150px,1fr))`). 타일마다 `div role="button" tabindex="0"` + 인라인 `onclick="switchTab('…')"` — **키보드 처리기가 없어서 Enter 로 열리지 않는다.** hex 10 · style 4 · on* 1. `icon:''` 빈 값 8개(죽은 필드).
- 색: `vuln_pending` · `overdue` · `access_uncovered` 빨강, `exceptions_expiring` · `untriaged_alerts` · `code_review_pending` 노랑, `unmapped_assets` · `control_pending` **포인트 색**(상태가 아닌 색을 상태 자리에 씀), 0건은 `#D8DEE4`(B3).
- 실패: `.empty` 한 줄(다시 시도 없음).
- API 는 **건수만** 준다 → pages §2-1 의 "표: 통제 · 공백 사유 · 기한 · [채우기]"는 지금 API 로는 만들 수 없다. 타일을 유지한다.

### 4-2. 목표

```js
    const _GAP_TILES = [   // [키, i18n 키, 한국어, 이동, 톤(건수 > 0 일 때)]
      ['vuln_pending', 'dash.gap.vuln', '조치 안 된 Critical/High', 'compliance', 'danger'],
      ['exceptions_expiring', 'dash.gap.exc', '예외 만료 D-7 이내', 'assets', 'warning'],
      ['untriaged_alerts', 'dash.gap.alert', '미트리아지 alert', 'triage', 'warning'],
      ['code_review_pending', 'dash.gap.code_review', '미조치 코드 보안 리뷰', 'triage', 'warning'],
      ['overdue', 'dash.gap.overdue', '조치 기한 초과', 'compliance', 'danger'],
      ['unmapped_assets', 'dash.gap.unmapped', '미매핑 자산 (자산 대사)', 'assets', 'warning'],
      ['access_uncovered', 'dash.gap.access', '접속기록 미수집 서버', 'accounts', 'danger'],
      ['control_pending', 'dash.gap.control', '미조치 통제', 'compliance', 'warning'],
    ];
    async function loadEvidenceGaps(force) {
      const box = document.getElementById('evidence_gap_box');
      if (!box) return;
      const U = window.MoriUI;
      if (!U) { box.textContent = tt('dash.dyn.loading', '로딩 중…'); return; }
      if (!box.firstChild) box.innerHTML = U.loading(2);
      const data = await _fetchGaps(force);
      if (!data) { U.errorInto(box, tt('dash.gap.err', '증적 공백을 불러오지 못했습니다.'), () => loadEvidenceGaps(true)); return; }
      const g = data.gaps || {};
      const tsEl = document.getElementById('evidence_gap_ts');
      if (tsEl && data.generated_at) tsEl.textContent = tt('dash.gap.updated', '기준 ') + formatTime(data.generated_at);
      box.innerHTML = '<div class="ui-kpis sm">' + _GAP_TILES.map(([k, key, ko, tab, tone]) => {
        const n = Number(g[k] || 0);
        return U.kpi({ label: tt(key, ko), value: n, tone: n > 0 ? tone : '', icon: n > 0 ? (tone === 'danger' ? 'status_error' : 'status_warning') : '', attrs: _gotoAttr(tab) });
      }).join('') + '</div>';
    }
```

- 표 형태의 `tt(key, ko)` 는 `_TT` 정규식에 잡히지 않는다. 8개 키는 이미 사전에 있다. `tests/test_dashboard_render.py:73` 이 JS 안에서 `access_uncovered` 글자를 찾으므로 **키 이름을 그대로 둔다.**
- 시각: `String(generated_at).slice(0,16)`(UTC 그대로) → `formatTime()`(브라우저 현지 시각, 다른 화면과 같은 형식).
- 톤 변경: `unmapped_assets` · `control_pending` 포인트 색 → `warning`(사람이 봐야 함). 0건은 톤 · 아이콘 없음.
- `access_uncovered` → 계정 탭: admin 이 `account_view_roles` 에서 security 를 빼면 security 는 이 탭을 볼 수 없다 → `_gotoAttr('accounts')` 가 빈 값을 줘서 타일이 눌러지지 않는 `<div>` 로 나온다.
- `_applyEvidenceGating`(약 :3436): 지금 줄은 두고 **한 줄 더한다** — `if (el) el.classList.toggle('hidden', !show);` (템플릿 기본이 `hidden` — B16). `control_tree_card`(심사 준비)에도 같이 걸리지만 그 카드는 `.hidden` 을 쓰지 않으므로 영향이 없다.
- `_applyAccountGating`(약 :3448): 같은 식으로 `dash.classList.toggle('hidden', !show)` 한 줄을 더한다. **5단계 담당과 조율** — 이 함수는 계정 블록 밖(역할 블록)에 있다.
- `loadDashboard` 성공 끝에: `if (_canViewEvidence()) loadEvidenceGaps(true);`(B11). `renderMoriHeader` 는 같은 `_fetchGaps()` 약속을 기다리므로 요청은 한 번이다. **순서**: `loadDashboard` 가 `renderOverview` 를 부르기 **전에** `_gapsPromise = null` 로 비워 둔다.
- 계정 거버넌스 요약: 템플릿 틀만 바꾼다(§1-2). `#acc_summary` 글자와 `#acc_finding_cards` 타일은 5단계의 `_renderAccKpis` 가 채운다 — **이번 단계에서 그 함수를 고치지 않는다.** `.metrics` → `.ui-kpis sm` 으로 바뀌는 것만 5단계 담당에게 알린다(타일 4개가 한 줄에 들어간다).

---

## 5. 요약 카드 · 상세 모달 · 인프라 · 미니 카드 · 패널 편집

### 5-1. 요약 카드 (`renderOverview` → `_renderOverviewCards`)

지금: `section.card.metric-card[role=button][tabindex=0]` + 클릭 · keydown 리스너를 카드마다 붙인다. 이름은 `cardLabels`(영어 고정), 아래 글자 4종이 영어 고정(B6). 카드가 모두 꺼져 있으면 `overviewCardsEl.style.display = 'none'`.

목표:
```js
    function renderOverview(overview) {           // 이름 · 호출부 유지
      if (!overview || typeof overview !== 'object') overview = {};
      _lastOverviewData = overview;
      renderSecurityHero();
      try { renderFirstRunGuide(); } catch (e) {}
      try { renderMoriHeader().catch(function () {}); } catch (e) {}
      renderInfraStatus();
      _renderOverviewCards();
    }
    const _cardLabel = (key) => tt('dash.home.card.' + key, cardLabels[key] || key);
    function _renderOverviewCards() {             // B10: 패널 편집의 카드 체크는 이것만 부른다
      const U = window.MoriUI, ov = _lastOverviewData || {};
      const n = (k) => ov[k] ?? 0;
      const cards = [
        ['total_hosts', n('total_hosts'), U ? U.t('dash.home.card_sub.total_hosts', '온라인 {on} · 알 수 없음 {unk}', { on: n('online_hosts'), unk: n('unknown_hosts') }) : '', '', 'infra_server'],
        ['offline_hosts', n('offline_hosts'), tt('dash.dyn.sub.offline', '즉시 확인 대상'), n('offline_hosts') ? 'danger' : '', 'status_error'],
        ['alerts_24h', n('alerts_24h'), tt('dash.home.card_sub.alerts_24h', '높음 + 치명'), n('alerts_24h') ? 'danger' : '', 'status_bell'],
        ['critical_vulns', n('critical_vulns'), U ? U.t('dash.home.card_sub.critical_vulns', '높음 {n}', { n: n('high_vulns') }) : '', n('critical_vulns') ? 'danger' : '', 'status_warning'],
        ['sources_reporting', n('sources_reporting'), 'fleet / wazuh / zabbix / trivy / host_log', '', 'status_activity'],
        ['sources_healthy', n('sources_healthy'), tt('dash.dyn.sub.sources_healthy', '최근 sync success 기준'), '', 'status_success'],
        ['ingested_records', n('ingested_records'), tt('dash.home.card_sub.ingested_records', '경보 + 취약점 + 질의 + 관측'), '', 'nav_list'],
      ].filter(([key]) => (userPreferences.cards || {})[key] !== false);
      overviewCardsEl.classList.toggle('hidden', !cards.length || !U);
      overviewCardsEl.innerHTML = U ? cards.map(([key, value, sub, tone, icon]) =>
        U.kpi({ label: _cardLabel(key), value, sub, tone, icon, attrs: `data-overview-key="${escapeHtml(key)}"` })).join('') : '';
    }
```
- `<button>` 이라 keydown 처리기가 필요 없다. 클릭은 §1-4 위임.
- `onPanelToggle('card', …)` 의 `renderOverview(_lastOverviewData)` → `_renderOverviewCards()`.
- 숫자 톤: 지금은 색이 없다. 오프라인 · 경보 · 치명 취약점이 0 보다 클 때만 `danger` 를 준다(인프라 타일과 같은 규칙).

### 5-2. 상세 모달 (`overview_modal`, `tpl/dashboard.py` 약 :70-79)

지금: `<dialog id="overview_modal">` + `.guide-dialog` 머리 + 인라인으로 칠한 [닫기](hex 2 · style 1). 본문은 `renderDetailTable`(전역 `table` 규칙, 쪽 나눔 없음 — 호스트가 많으면 끝없이 길어진다), 표 머리 영어 15종, 담당자 초록 글자 · 계획 초록 · 예외 노랑(의미 없는 색), 상태는 `.badge.<status>` + 원문(hex 9 · style 9).

목표 마크업(인시던트 모달과 같은 틀, `tpl/dashboard.py` :138 참고):
```html
  <dialog id="overview_modal" class="ui-modal lg" aria-labelledby="overview_modal_title">
    <div class="m-head">
      <h2 id="overview_modal_title"></h2>
      <form method="dialog"><button class="x" type="submit" id="overview_modal_x" aria-label="닫기" data-i18n-title="ui.close" title="닫기"></button></form>
    </div>
    <div class="m-body">
      <p class="hint" id="overview_modal_copy" data-i18n="dash.modal.overview_copy">선택한 카드의 상세 목록입니다.</p>
      <div id="overview_modal_body"></div>
    </div>
  </dialog>
```
JS:
- `openOverviewModal(title, description, columns, rows, emptyText)`: `#overview_modal_x` 가 비어 있으면 `MoriUI.icon('nav_close')` 를 넣고 `MoriUI.backdropClose(overviewModalEl, () => overviewModalEl.close())` 를 **한 번만** 붙인다. 제목 · 설명은 `textContent`, 본문은 `MoriUI.table(overviewModalBodyEl, columns, { rows, empty: emptyText, caption: title })`.
- `renderDetailTable` · `renderStatusDetailTable` 등 5개는 **열 정의를 돌려주는 함수**로 바꾼다(`_ovHostCols()` · `_ovAlertCols()` · `_ovVulnCols()` · `_ovSourceCols()` · `_ovIngestedCols()`). `showOverviewDetail(key)` 의 `renderers` 표는 `[열 함수, 설명, 빈 글자]` 로.

| 표 | 열 (label 키 → 렌더) |
|---|---|
| 호스트 (`total_hosts` · `offline_hosts`) | `dash.home.col.host` → `_hostCell` · `dash.home.col.status` → `statusBadge('host', status, {small})` · `dash.home.col.risk_score`(num, sortable) · `dash.home.col.last_seen` → `formatTime` |
| 경보 (`alerts_24h`) | `dash.home.col.time` · `dash.home.col.host` · `dash.dyn.col.owner`(색 없음) · `dash.home.col.source` → `chip` · `dash.home.col.severity` → `statusBadge('severity')` · `dash.home.col.message`(`.clip.wide`) |
| 취약점 (`critical_vulns`) | `dash.home.col.detected` · `dash.home.col.host` · `dash.dyn.col.owner` · `dash.home.col.source` → `chip` · `CVE`(`.mono`) · `dash.home.col.package` · `dash.dyn.col.plan` → 글자 + `.sub`(목표일 · 작성자), 없으면 `dash.dyn.plan.unset` 을 `.muted` 로 · `dash.dyn.col.exception` → `~날짜` + `.sub`(사유), 없으면 `dash.dyn.exception.none` |
| 소스 (`sources_reporting` · `sources_healthy`) | `dash.home.col.source` → `chip` · `dash.home.col.hosts`(num) · `dash.home.col.status` → `_collectorBadges` · `dash.home.col.last_sync` |
| 수집 (`ingested_records`) | `dash.home.col.entity` → `tt('dash.home.entity.' + entity_type, entity_type)` · `dash.home.col.count`(num) |

```js
    function _hostCell(item) {      // renderHostCell 대체 — 색 없음, 두 번째 줄은 .sub
      const name = `<strong>${escapeHtml(item.hostname || item.host_id || '-')}</strong>`;
      const head = item.source_url ? `<a href="${escapeHtml(item.source_url)}" target="_blank" rel="noopener noreferrer">${name}</a>` : name;
      return head + `<span class="sub">${escapeHtml(item.host_id || '-')}</span>`;
    }
    function _collectorBadges(item) {   // 수집기 상태 + (오래됐으면) 하나 더
      const U = window.MoriUI;
      return U.statusBadge('collector', item.status || 'unknown', { small: true }) + (item.is_stale ? ' ' + U.statusBadge('collector', 'stale', { small: true }) : '');
    }
```
- `plan_text` · `exception_reason` 의 30자 자르기는 CSS `.clip` 으로 바꾸고 `title` 에 전체 글자를 둔다(모두 escape).
- 모달 제목은 `_cardLabel(key)`.

### 5-3. 인프라 현황 (`setInfraWindow` · `renderInfraStatus`)

지금: 버튼 2개에 인라인 색을 토글(B2 — 고른 쪽 글자가 사라짐). 타일 4개는 인라인(hex 14 · style 8 · `.style.` 4). 온라인 숫자는 늘 초록, 오프라인 · 경보는 0 이어도 빨강. 타일 안에 Zabbix · Wazuh 링크(11px).

목표:
```js
    function setInfraWindow(w) {
      _infraWindow = w === '12h' ? '12h' : '24h';
      document.getElementById('infra_win_24')?.setAttribute('aria-pressed', String(_infraWindow === '24h'));
      document.getElementById('infra_win_12')?.setAttribute('aria-pressed', String(_infraWindow === '12h'));
      renderInfraStatus();
    }
    function renderInfraStatus() {
      const el = document.getElementById('infra_status_body');
      if (!el) return;
      const U = window.MoriUI; if (!U) return;
      const o = _lastOverviewData || {};
      const off = o.offline_hosts ?? 0, unk = o.unknown_hosts ?? 0;
      const alertsWin = _infraWindow === '12h' ? (o.alerts_12h ?? 0) : (o.alerts_24h ?? 0);
      const ext = (url, name) => (url ? `<a class="ui-btn sm ghost" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${U.icon('nav_external')}${escapeHtml(name)}</a>` : '');
      const links = ext(ZABBIX_URL, 'Zabbix') + ext(WAZUH_URL, 'Wazuh');
      el.innerHTML = '<div class="ui-kpis sm">' + [
        { label: tt('dash.infra.online', '온라인'), value: o.online_hosts ?? 0, icon: 'status_success' },
        { label: tt('dash.infra.offline', '오프라인'), value: off, tone: off ? 'danger' : '', icon: 'status_error' },
        { label: tt('dash.infra.unknown', '미상'), value: unk, tone: unk ? 'warning' : '', icon: 'status_warning' },
        { label: _infraWindow === '12h' ? tt('dash.infra.alerts_12', '경보 12h') : tt('dash.infra.alerts_24', '경보 24h'), value: alertsWin, tone: alertsWin ? 'danger' : '', icon: 'status_bell' },
      ].map(U.kpi).join('') + '</div>'
        + (links ? `<div class="dash-links"><span>${escapeHtml(tt('dash.home.links', '원본 도구에서 보기'))}</span>${links}</div>` : '');
    }
```
- 타일 안 링크는 타일 아래 한 줄로 옮긴다(타일이 버튼이 되어도 링크가 겹치지 않게). `dash.infra.hint` 는 쓰지 않게 된다.
- 미상(unknown) 톤: kind `host` 표의 `unknown = warning` 을 따른다.

### 5-4. PC · 서버 · 취약점 미니 카드 (`loadFleetStatus`)

지금: 템플릿에 `.stat-mini` 10개가 박혀 있고(hex 16 · style 26) `Critical` · `High` 는 `data-i18n` 없이 영어다. 온라인은 늘 초록, 오프라인 · Critical 은 0 이어도 빨강, High 는 노랑. `/assets` 를 늘 받는다(B10).

목표: 본문 3칸(`#fleet_status_body` · `#zabbix_status_body` · `#trivy_status_body`)을 JS 가 `MoriUI.kpis` 로 채운다.
```js
    const _FLEET_SECTIONS = ['fleet_status', 'zabbix_status', 'trivy_status'];
    async function loadFleetStatus() {
      const U = window.MoriUI; if (!U) return;
      if (!_FLEET_SECTIONS.some((k) => (userPreferences.sections || {})[k] !== false)) return;   // B10: 셋 다 꺼져 있으면 받지 않는다
      const put = (id, items) => { const el = document.getElementById(id); if (el) el.innerHTML = '<div class="ui-kpis sm">' + items.map(U.kpi).join('') + '</div>'; };
      try {
        const res = await fetch('/assets');
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const d = await res.json(), f = d.fleet || {}, z = d.zabbix || {}, t = d.trivy || {};
        const num = (v) => (v == null ? '-' : v);
        const hostTiles = (x, totalKey, totalKo) => [
          { label: tt(totalKey, totalKo), value: num(x.total) },
          { label: tt('dash.assets.online', '온라인'), value: num(x.online) },
          { label: tt('dash.assets.offline', '오프라인'), value: num(x.offline), tone: x.offline ? 'danger' : '' },
        ];
        put('fleet_status_body', hostTiles(f, 'dash.assets.fleet_total', '전체 PC'));
        put('zabbix_status_body', hostTiles(z, 'dash.assets.zabbix_total', '전체 서버'));
        put('trivy_status_body', [
          { label: tt('dash.assets.trivy_affected', '영향받는 호스트'), value: num(t.affected_hosts) },
          { label: tt('dash.assets.trivy_total', '전체 취약점'), value: num(t.total_vulns) },
          { label: U.statusLabel('severity', 'CRITICAL'), value: num(t.critical), tone: t.critical ? 'critical' : '' },
          { label: U.statusLabel('severity', 'HIGH'), value: num(t.high), tone: t.high ? 'danger' : '' },
        ]);
      } catch (e) {
        _FLEET_SECTIONS.forEach((k) => { const el = document.getElementById(k + '_body'); if (el) U.errorInto(el, e.message, loadFleetStatus); });
      }
    }
```
- `hostTiles(x, totalKey, totalKo)` 의 `tt(totalKey, totalKo)` 는 리터럴이 아니다. 두 키(`dash.assets.fleet_total` · `dash.assets.zabbix_total`)는 이미 사전에 있다.
- `onPanelToggle('section', …)` 에서 세 섹션 중 하나를 **켰을 때** `loadFleetStatus()` 를 한 번 부른다(꺼져 있어서 받지 않았을 수 있다).
- High 톤: 노랑 → `danger`(kind `severity` 표). Critical 은 `critical`(같은 빨강).

### 5-5. 패널 편집 (`togglePanelEdit` · `renderPanelEditor` · `onPanelToggle` · `savePanelPreferences` · 크기)

지금: 체크 묶음이 인라인 style + `onchange="onPanelToggle('card', this)"`(hex 1 · style 1 · on* 1 · `.style.` 4). 이름은 `cardLabels` · `sectionLabels` 원문(영어 · 한국어 섞임, B5 · B6). 버튼에 `aria-expanded` 가 없다. `savePanelPreferences` 는 `POST /dashboard/preferences` `{user_dashboard:{cards, sections}}`(400ms 디바운스). 작업 큐 · 계정 거버넌스 · 상태 띠 · 셋업 레일은 목록에 **없다**(권한으로만 정해짐 — 그대로 둔다).

목표:
```js
    const _sectionLabel = (key) => tt('dash.home.section.' + key, sectionLabels[key] || key);
    function togglePanelEdit() {
      _panelEditOpen = !_panelEditOpen;
      const box = document.getElementById('panel_edit_box'), btn = document.getElementById('panel_edit_toggle');
      if (box) box.classList.toggle('hidden', !_panelEditOpen);
      if (btn) { btn.textContent = _panelEditOpen ? tt('dash.panel.done', '완료') : tt('dash.panel.edit', '패널 편집'); btn.setAttribute('aria-expanded', String(_panelEditOpen)); }
      if (_panelEditOpen) renderPanelEditor();
    }
    function renderPanelEditor() {
      const mk = (key, label, kind, on) => `<label class="ui-check"><input type="checkbox" data-panel-kind="${kind}" data-panel-key="${escapeHtml(key)}"${on ? ' checked' : ''} /><span>${escapeHtml(label)}</span></label>`;
      /* cardsEl ← Object.keys(cardLabels).map((k) => mk(k, _cardLabel(k), 'card', …)),  sectionsEl ← Object.keys(sectionLabels).map((k) => mk(k, _sectionLabel(k), 'section', …)) */
    }
    function onPanelToggle(kind, input) {
      const checked = !!input.checked, key = input.getAttribute('data-panel-key');
      if (kind === 'card') { (userPreferences.cards = userPreferences.cards || {})[key] = checked; _renderOverviewCards(); }
      else { (userPreferences.sections = userPreferences.sections || {})[key] = checked; setSectionVisible(key, checked);
             if (checked && _FLEET_SECTIONS.includes(key)) loadFleetStatus(); }
      savePanelPreferences();
    }
```
- `btn.textContent` 대입은 `data-i18n` 과 부딪힌다 — 언어 전환 때 `applyI18n` 이 `dash.panel.edit` 로 되돌린다. `onLangChange` 의 dashboard 분기에서 **열려 있으면 글자를 다시 맞추고 `renderPanelEditor()` 를 부른다**(체크 이름도 새 언어로).
- `savePanelPreferences` 의 요청 본문 · 디바운스는 그대로. 결과 글자(`dash.panel.saved` · `dash.panel.save_fail`)는 `#dashboard_status` 에 그대로 쓴다.
- 크기: `_applyPanelWidths` · `_savePanelWidths` · `resetPanelLayout` 은 **건드리지 않는다**(인라인 `style.width` 는 사용자가 끈 값이라 남는 것이 맞다). `css/dashboard.css` 의 `#dash_grid` 규칙(약 :175-184)도 유지한다. 메모: `document` 전체의 `mouseup` 마다 저장 타이머가 돈다(다른 탭에서도) — 동작에 문제는 없어 그대로 둔다.
- `loadPreferences` 실패 글자 `preferences load failed: …`(약 :939) → `tt('dash.home.prefs_fail', '화면 설정을 불러오지 못했습니다')`.

---

## 6. 아래 4개 섹션 · 상태 줄 · `loadDashboard`

### 6-1. 수집 소스 현황 (`renderSourceCoverage`)

지금: `.coverage-item` 타일 — 소스 이름 대문자, 호스트 수, `.badge.<online|offline|unknown>` + 상태 원문, `STALE`(노랑 바탕 + **흰 글자** — 대비 미달) / `FRESH`(초록 바탕 + 흰 글자), `last success:` · `last error:`(빨강) · `records:` 영어 고정. hex 7 · style 3.

목표: 공용 표.
```js
    function renderSourceCoverage(items) {
      const U = window.MoriUI; if (!U || !sourceCoverageEl) return;
      U.table(sourceCoverageEl, [
        { key: 'source', label: tt('dash.home.col.source', '소스'), sortable: true, render: (s) => U.chip(s.source) },
        { key: 'host_count', label: tt('dash.home.col.hosts', '호스트 수'), num: true, sortable: true },
        { key: 'status', label: tt('dash.home.col.status', '상태'), render: _collectorBadges },
        { key: 'last_success_at', label: tt('dash.home.col.last_success', '마지막 성공'), cls: 'muted nowrap', render: (s) => escapeHtml(formatTime(s.last_success_at)) },
        { key: 'last_error_at', label: tt('dash.home.col.last_error', '마지막 오류'), cls: 'muted nowrap', render: (s) => (s.last_error_at ? escapeHtml(formatTime(s.last_error_at)) : '-') },
        { key: 'records_collected', label: tt('dash.home.col.records', '레코드'), num: true },
      ], { rows: items || [], empty: tt('dash.dyn.empty.source_alias', '아직 연결된 source alias가 없습니다.'), caption: tt('dash.card.source_coverage', '수집 소스 현황') });
    }
```
데모에서 보이는 것: fleet `수집 중` · wazuh `정상` + `오래됨` · zabbix `오류` + `오래됨` · trivy `오류` · host_log `알 수 없음` + `오래됨`.

### 6-2. 호스트 최신 상태 (`renderLatestStatus`) · 호스트별 위험 요약 (`renderRiskSummary`)

지금: 전역 `<table>` + `_pgApply`, 머리 영어 고정, 상태는 `.badge.<status>` + 원문.

| 표 | 열 |
|---|---|
| 최신 상태 | `dash.home.col.host` → `_hostCell` · `dash.home.col.status` → `statusBadge('host', status, {small})`(sortable, `value: status`) · `dash.home.col.risk_score`(num, sortable) · `dash.home.col.last_seen` → `formatTime`(`.muted.nowrap`) |
| 위험 요약 | `dash.home.col.host` → `_hostCell` · `dash.home.col.risk_score`(num, sortable) · `dash.home.col.alerts_24h`(num, sortable) · `dash.home.col.crit_alerts`(num) · `dash.home.col.high_alerts`(num) · `dash.home.col.vulns`(num) → `vuln_count` + `<span class="sub">` `치명 n · 높음 n`(`statusLabel('severity', …)`) |

- 둘 다 `MoriUI.table(el, cols, { rows, empty, caption })`. 빈 글자는 지금 키(`dash.dyn.empty.host_data` · `dash.dyn.empty.risk_summary`)를 다시 쓴다.
- `_pgApply` 호출 2곳이 없어진다. 함수 자체(약 :177)는 자산 · 심사 준비가 아직 쓰므로 둔다.
- 언어 전환 · 새로고침 때마다 새 표를 만든다(정렬 · 쪽 상태 초기화). 2 · 3단계처럼 표 객체를 들고 `setRows(rows, true)` 로 유지해도 된다(선택 — 기본 꺼진 보조 패널이라 우선순위 낮음).

### 6-3. 최근 활동 (`renderRecentActivity`)

지금: `.list-item` 카드 목록 — 요약 + 시각, `entity_type · source · host_id`(원문) + Grafana 링크(인라인 색). hex 2 · style 3.

**Grafana 링크 3단계는 그대로 유지한다**: `_canViewGrafanaFull()`(admin · monitor) → 링크 "Grafana 상세 로그", `_canViewGrafanaLimited()`(security) → 링크 "Grafana 제한 보기", 그 밖 → 링크 없이 "요약" 글자(`title` = 접근 권한 없음).

목표: 공용 `.ui-timeline`(components.css 에 이미 있음, 인시던트 노트가 씀).
```js
    function renderRecentActivity(items) {
      const U = window.MoriUI; if (!U || !recentActivityEl) return;
      if (!items || !items.length) { recentActivityEl.innerHTML = U.empty(tt('dash.dyn.empty.recent_activity', '아직 최근 활동 데이터가 없습니다.')); return; }
      recentActivityEl.innerHTML = '<ol class="ui-timeline">' + items.map((item) => {
        let link = '';
        if (item.grafana_url) {
          if (_canViewGrafanaFull()) link = `<a href="${escapeHtml(item.grafana_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(tt('dash.dyn.grafana_full', 'Grafana 상세 로그'))}</a>`;
          else if (_canViewGrafanaLimited()) link = `<a href="${escapeHtml(item.grafana_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(tt('dash.dyn.grafana_limited', 'Grafana 제한 보기'))}</a>`;
          else link = `<span title="${escapeHtml(tt('dash.dyn.grafana_no_access', '상세 로그 접근 권한 없음'))}">${escapeHtml(tt('dash.dyn.grafana_summary', '요약'))}</span>`;
        }
        return `<li><div class="meta">${escapeHtml(formatTime(item.observed_at))} · ${U.chip(tt('dash.home.entity.' + item.entity_type, item.entity_type))} ${U.chip(item.source)}`
          + (item.severity ? ' ' + U.statusBadge('severity', item.severity, { small: true }) : '') + ` · ${escapeHtml(item.host_id || '-')}${link ? ' · ' + link : ''}</div>`
          + `<div class="text">${escapeHtml(item.summary)}</div></li>`;
      }).join('') + '</ol>';
    }
```
- 지금 코드는 `title="${tt(…)}"` 를 escape 하지 않는다 → 위처럼 escape 한다.
- 링크 색은 CSS 로: `.ui-timeline .meta a { color: var(--gr-primary); }`(§8).

### 6-4. `loadDashboard` · 상태 줄

```js
    async function loadDashboard() {
      const U = window.MoriUI, noticeEl = document.getElementById('dash_notice');
      dashboardStatusEl.textContent = tt('dash.dyn.dash_requesting', '대시보드 데이터 요청 중…');
      const fail = (detail) => {                                   // B12: 숨은 #overview_cards 가 아니라 늘 보이는 자리에
        dashboardStatusEl.textContent = `${tt('dash.dyn.dash_load_fail', '대시보드 로드 실패')}: ${detail}`;
        if (U && noticeEl) U.errorInto(noticeEl, detail, loadDashboard);
      };
      try {
        const response = await fetch('/dashboard/summary');
        if (!response.ok) { let detail = `HTTP ${response.status}`; try { const e = await response.json(); detail = e.detail || detail; } catch (_) {} fail(detail); return; }
        const data = await response.json();
        if (noticeEl) noticeEl.innerHTML = '';
        _gapsPromise = null;                                       // B11: 새로고침이면 공백 수도 새로
        dashboardDetails = data.overview_details || {};
        renderOverview(data.overview || {});
        renderSourceCoverage(data.source_coverage || []);
        renderLatestStatus(data.latest_status || []);
        renderRiskSummary(data.risk_summary || []);
        renderRecentActivity(data.recent_activity || []);
        applyUserPreferences();
        loadFleetStatus();
        if (_canViewEvidence()) loadEvidenceGaps();
        dashboardStatusEl.textContent = U ? U.t('dash.home.updated_at', '업데이트: {t}', { t: formatTime(data.generated_at) }) : formatTime(data.generated_at);
      } catch (error) { console.error('[MORI] loadDashboard fetch error:', error); fail(error.message); }
    }
```
- `initialize`(끝)의 `loadDashboard` catch 블록 — `loadDashboard` 는 스스로 다 잡으므로 **실행되지 않는 코드**다(§11). 지우고, 실패 때 아래 4개 섹션의 "로딩 중…" 자리표시는 템플릿에서 이미 없앴으므로(§1-2) 따로 채울 것이 없다. 빈 칸으로 남는 것이 싫으면 `fail()` 에서 네 칸에 `U.empty()` 를 넣는다(선택).
- `dashboardStatusEl.removeAttribute('data-i18n')` 를 처음 쓸 때 한 번 한다 — 그러지 않으면 언어 전환 때 `applyI18n` 이 "초기화 중…" 으로 되돌린다(기존 동작도 같은 문제가 있다. 바로 뒤 `loadDashboard` 가 다시 덮어 가려져 있을 뿐이다).
- `onLangChange` 의 dashboard 분기(약 :153-160): `loadDashboard()` 가 히어로 · 인프라 · 작업 큐를 모두 다시 그리므로 `renderSecurityHero()` · `renderInfraStatus()` · `loadEvidenceGaps()` 줄은 **지운다**(겹쳐 받기 방지). `loadAccountsGov()` 줄은 5단계 것이라 그대로 둔다. 패널 편집이 열려 있으면 §5-5 처리를 더한다.

---

## 7. i18n (`_DASHBOARD_I18N`, ko + en — 사전 끝에 "6단계" 블록으로 모아 더한다)

### 7-1. 새 키

| 키 | ko | en |
|---|---|---|
| `dash.home.state_aria` | 현재 상태 요약 | Status summary |
| `dash.home.ready_sub` | 점검 {t}개 중 통과 {p}개 | {p} of {t} checks passed |
| `dash.home.updated_at` | 업데이트: {t} | Updated {t} |
| `dash.home.prefs_fail` | 화면 설정을 불러오지 못했습니다 | Couldn't load your panel settings |
| `dash.home.risk_assessed` | 평가 완료 {a} / {t} | {a} of {t} assessed |
| `dash.home.auto_level` | 자동 제안 | Auto-suggested |
| `dash.home.all_sources` | 모든 소스 | All sources |
| `dash.home.links` | 원본 도구에서 보기 | Open in source tool |
| `dash.home.col.rank` | 순위 | Rank |
| `dash.home.col.level` | 위험도 | Risk level |
| `dash.home.col.vuln` | 취약점 | Vulnerability |
| `dash.home.col.severity` | 심각도 | Severity |
| `dash.home.col.progress` | 조치 진행 | Remediation |
| `dash.home.col.host` | 호스트 | Host |
| `dash.home.col.status` | 상태 | Status |
| `dash.home.col.risk_score` | 위험점수 | Risk score |
| `dash.home.col.last_seen` | 마지막 확인 | Last seen |
| `dash.home.col.time` | 시각 | Time |
| `dash.home.col.source` | 소스 | Source |
| `dash.home.col.message` | 메시지 | Message |
| `dash.home.col.detected` | 탐지일 | Detected |
| `dash.home.col.package` | 패키지 | Package |
| `dash.home.col.hosts` | 호스트 수 | Hosts |
| `dash.home.col.last_sync` | 마지막 동기화 | Last sync |
| `dash.home.col.last_success` | 마지막 성공 | Last success |
| `dash.home.col.last_error` | 마지막 오류 | Last error |
| `dash.home.col.records` | 레코드 | Records |
| `dash.home.col.entity` | 종류 | Type |
| `dash.home.col.count` | 건수 | Count |
| `dash.home.col.alerts_24h` | 경보 24h | Alerts 24h |
| `dash.home.col.crit_alerts` | 치명 경보 | Critical alerts |
| `dash.home.col.high_alerts` | 높음 경보 | High alerts |
| `dash.home.col.vulns` | 취약점 | Vulns |
| `dash.home.card_sub.total_hosts` | 온라인 {on} · 알 수 없음 {unk} | {on} online · {unk} unknown |
| `dash.home.card_sub.alerts_24h` | 높음 + 치명 | high + critical |
| `dash.home.card_sub.critical_vulns` | 높음 {n} | high {n} |
| `dash.home.card_sub.ingested_records` | 경보 + 취약점 + 질의 + 관측 | alerts + vulns + queries + observations |

합성 키 (폴백이 변수라 `_TT` 검사에 잡히지 않는다 → §10 T2 로 막는다):

| 키 | ko | en |
|---|---|---|
| `dash.home.card.total_hosts` | 전체 호스트 | Total hosts |
| `dash.home.card.offline_hosts` | 오프라인 호스트 | Offline hosts |
| `dash.home.card.alerts_24h` | 높음 이상 경보 (24h) | High alerts (24h) |
| `dash.home.card.critical_vulns` | 치명 취약점 | Critical vulns |
| `dash.home.card.sources_reporting` | 보고 중인 소스 | Sources reporting |
| `dash.home.card.sources_healthy` | 정상 수집기 | Healthy collectors |
| `dash.home.card.ingested_records` | 수집 레코드 | Ingested records |
| `dash.home.section.security_hero` | 보안 현황 | Security overview |
| `dash.home.section.infra_status` | 인프라 현황 (24h/12h) | Infra status (24h/12h) |
| `dash.home.section.fleet_status` | PC 자산 현황 | PC assets (Fleet) |
| `dash.home.section.zabbix_status` | 서버 자산 현황 | Server assets (Zabbix) |
| `dash.home.section.trivy_status` | 취약점 현황 | Vulnerabilities (Trivy) |
| `dash.home.section.source_coverage` | 수집 소스 현황 | Source coverage |
| `dash.home.section.latest_status` | 호스트 최신 상태 | Latest host status |
| `dash.home.section.risk_summary` | 호스트별 위험 요약 | Risk summary |
| `dash.home.section.recent_activity` | 최근 활동 | Recent activity |
| `dash.home.entity.alert` | 경보 | Alert |
| `dash.home.entity.query_result` | 질의 결과 | Query result |
| `dash.home.entity.observation` | 관측 | Observation |
| `dash.home.entity.alerts` | 경보 | Alerts |
| `dash.home.entity.vulnerabilities` | 취약점 | Vulnerabilities |
| `dash.home.entity.query_results` | 질의 결과 | Query results |
| `dash.home.entity.observations` | 관측값 | Observations |

`kit` 이 만들어 주는 것(§0-7): `ui.status.collector.{success,running,error,unknown,stale}` · `ui.step.{done,now,todo}`.

작성 시점에 `dash.home.` · `ui.step.` 로 시작하는 키는 사전에 **없다**(grep 0건) → 중복 키 검사에 걸리지 않는다.

### 7-2. 값만 바꾸는 키 (D8 — **기존 줄을 고친다**, 새 줄을 더하면 중복 키 검사에 걸린다)

| 키 | 지금 ko | 새 ko | en |
|---|---|---|---|
| `dash.card.source_coverage` | Source Coverage | 수집 소스 현황 | 그대로 |
| `dash.card.latest_status` | Latest Host Status | 호스트 최신 상태 | 그대로 |
| `dash.card.risk_summary` | Risk Summary | 호스트별 위험 요약 | 그대로 |
| `dash.card.recent_activity` | Recent Activity | 최근 활동 | 그대로 |

### 7-3. 쓰지 않게 되는 키 (grep 으로 다른 곳에서 쓰는지 확인한 뒤 ko · en 같이 지운다)

`dash.infra.hint` · `dash.status.overview_loading` · `dash.status.loading`(템플릿 다른 탭이 쓰면 둔다) · `dash.dyn.empty.cards` · `dash.dyn.dash_no_data` · `dash.dyn.network_err` · `dash.dyn.dash_load_fail_full` · `dash.dyn.empty.{no_source_connected,no_host_api,no_risk_summary,no_recent_activity}`(initialize 의 죽은 catch 블록만 씀) · `dash.dyn.unit.hosts` · `dash.infra.total`.

---

## 8. 공용 부품 더하기

### 8-1. `js/ui-kit.js`

```js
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
```
- `kpi(o)`: `.s` 뒤에 `(o.progress != null ? progress(o.progress, { label: o.label }) : '')` 를 더한다.
- `window.MoriUI` 에 `stepper: stepper, progress: progress` 를 더한다.
- `.ui-ring`(도넛)은 **이번 단계에서 만들지 않는다.** 홈의 준비율은 KPI 타일 + 막대로 충분하고, 도넛은 심사 준비 탭의 `.mori-ring`(`conic-gradient` + 인라인 `--p`) 하나뿐이라 9단계에서 그 화면과 같이 정한다.

### 8-2. `css/components.css` (끝에 "6단계 공용 더하기" 블록 — **토큰만 쓴다**)

```css
/* ── 6단계 공용 더하기 (docs/redesign-georu-step6-spec.md §8) ── */
/* ① 단계 표시 — <ol class="ui-stepper"> > li.done|now|todo > .step (button 또는 div) */
.ui-stepper { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
.ui-stepper > li { min-width: 0; }
.ui-stepper .step { all: unset; box-sizing: border-box; display: grid; grid-template-columns: 24px minmax(0, 1fr); column-gap: 10px; row-gap: 2px; align-content: start;
  width: 100%; height: 100%; padding: 12px 14px; border: 1px solid var(--gr-line); border-radius: var(--gr-r-card); background: var(--gr-card); }
.ui-stepper button.step { cursor: pointer; transition: border-color .12s, box-shadow .12s; }
.ui-stepper button.step:hover { border-color: var(--gr-primary); box-shadow: var(--gr-shadow); }
.ui-stepper button.step:focus-visible { outline: 2px solid var(--gr-primary); outline-offset: 2px; }
.ui-stepper .n { grid-row: span 2; display: grid; place-items: center; width: 24px; height: 24px; border-radius: 50%;
  background: var(--gr-gray-10); color: var(--gr-body); font-size: 12px; font-weight: 700; font-variant-numeric: tabular-nums; }
.ui-stepper .n svg { width: 14px; height: 14px; stroke-width: 3; }
.ui-stepper .t { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; line-height: 24px; color: var(--gr-heading); }
.ui-stepper .s { grid-column: 2; font-size: 12px; line-height: 1.4; color: var(--gr-muted); }
.ui-stepper .tag { padding: 0 6px; border-radius: var(--gr-r-badge); background: var(--gr-primary); color: var(--gr-on-primary); font-size: 11px; font-weight: 600; line-height: 16px; }
.ui-stepper li.done .n { background: var(--gr-success-10); color: var(--gr-success); }
.ui-stepper li.done .s { color: var(--gr-success); }
.ui-stepper li.now .step { border-color: var(--gr-primary); box-shadow: 0 0 0 3px var(--gr-primary-10); }
.ui-stepper li.now .n { background: var(--gr-primary); color: var(--gr-on-primary); }
.ui-stepper li.todo .t { color: var(--gr-body); }
/* ② 진행 막대 — 네이티브 <progress>. 기본은 포인트 색(진행 표시는 상태색이 아님) */
.ui-progress { -webkit-appearance: none; appearance: none; display: block; width: 100%; height: 8px; border: 0; border-radius: 999px; overflow: hidden;
  background: var(--gr-gray-10); color: var(--gr-primary); }
.ui-progress::-webkit-progress-bar { background: var(--gr-gray-10); border-radius: 999px; }
.ui-progress::-webkit-progress-value { background: currentColor; border-radius: 999px; }
.ui-progress::-moz-progress-bar { background: currentColor; border-radius: 999px; }
.ui-progress.sm { height: 6px; }
.ui-progress.t-success { color: var(--gr-success); }
.ui-progress.t-warning { color: var(--gr-warning); }
.ui-progress.t-danger { color: var(--gr-danger); }
.ui-kpi .ui-progress { margin-top: 2px; }
.ui-table .ui-progress { display: inline-block; width: 96px; margin-right: 8px; vertical-align: middle; }
/* ③ 세그먼트 — 둘 중 하나 고르기 (aria-pressed) */
.ui-seg { display: inline-flex; gap: 2px; padding: 2px; border: 1px solid var(--gr-line); border-radius: var(--gr-r-btn); background: var(--gr-surface); }
.ui-seg button { all: unset; box-sizing: border-box; padding: 3px 12px; border-radius: var(--gr-r-badge); font-size: 12.5px; font-weight: 600; color: var(--gr-body); cursor: pointer; }
.ui-seg button:hover { color: var(--gr-heading); }
.ui-seg button[aria-pressed="true"] { background: var(--gr-card); color: var(--gr-primary); box-shadow: var(--gr-shadow); }
.ui-seg button:focus-visible { outline: 2px solid var(--gr-primary); outline-offset: 1px; }
/* ④ 체크 묶음 */
.ui-checks { display: flex; flex-wrap: wrap; gap: 8px 16px; }
.ui-check { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 500; color: var(--gr-heading); cursor: pointer; }
.ui-check input { width: 16px; height: 16px; margin: 0; padding: 0; flex: none; accent-color: var(--gr-primary); }
/* ⑤ 작은 KPI — 카드 안에 넣는 타일 */
.ui-kpis.sm { gap: 8px; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); }
.ui-kpis.sm .ui-kpi { padding: 12px 14px; gap: 4px; }
.ui-kpis.sm .ui-kpi .v { font-size: 22px; }
/* ⑥ 타임라인 안 링크 */
.ui-timeline .meta a { color: var(--gr-primary); }
```

- `--gr-success` · `--gr-warning` 은 tokens.css 에서 글자로 써도 4.5:1 이 되는 값이다(`#1A7F37` · `#9A6700`). 새 hex 는 없다(`tests/test_georu_palette.py` 허용 팔레트).
- `/design/components` 미리보기(`tpl/design_preview.py`)에 단계 표시 · 진행 막대 · 세그먼트 · 체크 묶음 · 작은 KPI 견본을 더한다(테마 4색 컨펌용). :104 의 설명 글자(옛 KPI 5종 이름)도 고친다.

### 8-3. `css/dashboard.css` (홈 전용 — `.row-between` 규칙 **뒤에** 둔다)

```css
    /* 대시보드 홈 (#redesign-georu 6단계) */
    .row-between > h2 { margin: 0; }
    .dash-tools { display: flex; justify-content: flex-end; margin-bottom: 10px; }
    .dash-body { margin-top: 12px; }
    .dash-meta { font-size: 12px; color: var(--gr-muted); }
    .dash-acts { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    .dash-edit { margin-bottom: 12px; }
    .dash-edit h2 { margin-bottom: 4px; }
    .dash-edit h3 { margin: 12px 0 6px; font-size: 12.5px; font-weight: 600; color: var(--gr-body); }
    .dash-edit-foot { display: flex; align-items: center; gap: 8px; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--gr-line); }
    .dash-edit-foot .hint { margin-right: auto; font-size: 12px; color: var(--gr-muted); }
    .dash-strip { margin-bottom: 16px; }
    .dash-strip-cta { display: flex; justify-content: flex-end; margin-top: 10px; }
    .dash-strip-cta:empty { display: none; }
    .dash-overview { margin-bottom: 16px; }
    .mori-setup-head h2 { margin: 0; font-size: 15px; }
    .mori-setup-head .note { font-size: 12.5px; color: var(--gr-body); }
    .dash-firstrun { border-style: dashed; }
    .dash-firstrun h2 { margin-bottom: 4px; }
    .dash-firstrun .eyebrow { margin-bottom: 6px; font-size: 11px; font-weight: 700; letter-spacing: .06em; color: var(--gr-primary); }
    .dash-firstrun .acts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
    .dash-list-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 16px 0 8px; font-size: 13px; font-weight: 600; color: var(--gr-heading); }
    .dash-list-head small { font-size: 12px; font-weight: 400; color: var(--gr-muted); }
    .dash-links { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 10px; font-size: 12px; color: var(--gr-muted); }
    #evidence_gap_card { width: 100%; }      /* D7 — 끌어서 바꾼 크기(인라인 px)가 우선한다 */
```

지울 것(§11): `.mori-rail` · `.mori-step*`(B5 의 `content:"지금"` 포함) · `.mori-strip .ms-cta` · `.stat-mini` · `.detail-link` · 좁은 화면 규칙의 `.mori-rail` 줄(약 :219). `.mori-setup-head`(약 :202-203)는 유지하고 `.pct` 색만 `var(--gr-primary)` 로.
**지우면 안 되는 것**: `.mori-strip` · `.ms-metric` · `.ms-k` · `.ms-v` · `.ms-div`(심사 준비 `pdca_hero_counts` · 콘솔이 씀) · `.mori-ring`(심사 준비) · `.metric-card` · `.metrics`(심사 준비 `_metricCard` — 쓰는 곳을 grep 한 뒤 판단) · `.badge.online/offline/unknown`(자산) · `.coverage*` · `.list-item*`(dashboard.js 에서는 이번에 쓰는 곳이 없어지지만 `tpl/` 과 console 쪽을 grep 한 뒤 지운다 — console.css 에 같은 이름의 사본이 따로 있다) · `#dash_grid` 규칙.

---

## 9. 역할별 동작 — 바뀌면 안 되는 것

| 블록 | admin | security | monitor | auditor | helpdesk · user | 판정 |
|---|---|---|---|---|---|---|
| 상태 띠 · 셋업 레일 | ● | ● | – | – | – | `_canAssessRisk()` (`_RISK_ROLES`) |
| 히어로 종류 | 위험 KPI + 위험 TOP | 〃 | 내 서버 | 내 서버 | 내 서버 | 〃 |
| [위험 매트릭스 →] | ● | ● | – (지금은 보임 — B7) | – | – | `_canAssessRisk() && _canOpenTab('assets')` |
| 작업 큐 | ● | ● | – | – | – | `_canViewEvidence()` (`_EVIDENCE_ROLES`). 서버도 403 |
| 계정 거버넌스 요약 | ● | ● (기본) | – | – | – | `_canViewAccounts()` — `/auth/me` 의 `account_view_roles`(admin 이 조정) |
| 요약 카드 · 인프라 · 미니 · 아래 4개 | 설정대로 | 〃 | 〃 | 〃 | 〃 | `userPreferences`(개인별) |
| Grafana 링크 (최근 활동) | 상세 | 제한 | 상세 | 요약 글자 | 요약 글자 | `_canViewGrafanaFull` · `_canViewGrafanaLimited` |
| "24h 경보" 타일 이동 | triage | triage | triage | 눌러지지 않음 (B7) | 눌러지지 않음 (B7) | `_canOpenTab('triage')` |
| "내 서버" 타일 이동 | (해당 없음) | (해당 없음) | assets › mine | 눌러지지 않음 (B7) | assets › mine | `_canOpenTab('assets')` |
| '관리 콘솔' 메뉴 · 링크 | ● | – | – | – | – | `applyRoleBasedTabs` — **건드리지 않는다** |

- 위험 등급 · 위험점수 · `risk:` 배지는 admin · security 화면에만 나온다. 그 밖의 역할 화면에 `data-status="risk:…"` 가 하나도 없어야 한다(§10 S2).
- 권한이 없는 역할은 `/dashboard/evidence-gaps` · `/vulnerabilities/risk-summary` · `/accounts/overview` 를 **부르지 않는다**(지금도 그렇다 — `_fetchGaps` 의 역할 확인을 빼먹지 말 것).
- 개인 사용자별 탭 덮어쓰기(`user_tab_permissions` → `allowed_tabs`)도 `_canOpenTab` 에 그대로 반영된다.
- `/auth/me` 가 실패하면 역할은 `'user'` 로 남는다 → "내 서버" 히어로, 띠 · 레일 · 작업 큐 · 계정 요약 숨김(B16 을 고친 뒤).

---

## 10. 테스트

| # | 무엇 | 어디 |
|---|---|---|
| T1 | 홈 조각이 깨끗한지: `_TAB_DASHBOARD_HTML` 에 hex(`#[0-9A-Fa-f]{3,8}\b`) 0 · `style=` 0 · `\son[a-z]+=` 0. §1-3 "그대로 둔다" id 전부 + 새 id 가 렌더된 HTML 에 있는지. `overview_modal` 에 `class="ui-modal lg"`. JS 에 `function renderSecurityHero` · `function renderMoriHeader` · `function loadEvidenceGaps` · `function _canOpenTab` 이 있고 `_heroKpi` · `hero-rank-row` · `<style>` 가 없는지 | `tests/test_dashboard_render.py` — 5단계의 `test_accounts_fragment_clean_and_ids_kept` 와 같은 모양으로 `test_dashboard_fragment_clean_and_ids_kept` |
| T2 | 합성 키: `dash.home.card.` + `USER_DASHBOARD_CARD_LABELS` 키 7개 · `dash.home.section.` + `USER_DASHBOARD_SECTION_LABELS` 키 9개(`tpl/_common.py` 에서 import — 서버가 패널을 더하면 테스트가 먼저 깨진다) · `dash.home.entity.` + [alert, query_result, observation, alerts, vulnerabilities, query_results, observations] · 작업 큐 8개(`dash.gap.{vuln,exc,alert,code_review,overdue,unmapped,access,control}`) | `tests/test_i18n_keys.py` (`_assert_keys` 재사용) |
| T3 | 상태표: `collector` 5값이 두 사전에 들어감(자동 — `test_every_status_translated_on_both_pages`). 통일 규칙 두 줄(§0-7). `UI_TEXT` 에 `ui.step.*` 3개. `ICONS` 에 홈 KPI 가 쓰는 이름(`infra_server` · `data_checklist` · `people_shield` · `status_bell` · `status_activity` · `action_tool` · `action_check` · `nav_list` · `nav_external`)이 있는지 | `tests/test_ui_kit.py` (`test_kpi_icons_exist` 확장) |
| T4 | CSS: `components.css` 에 `.ui-stepper` · `.ui-progress` · `.ui-seg` · `.ui-checks` 가 있고, `dashboard.css` · `components.css` 의 `content:` 값에 한글이 없는지(`content:\s*"[^"]*[가-힣]`) | `tests/test_georu_palette.py` 옆에 한 메서드, 또는 `test_ui_kit.py` |
| T5 | 미리보기 쪽에 `ui-stepper` · `ui-progress` · `ui-seg` 견본이 있는지 | `tests/test_ui_kit.py` (미리보기 테스트 옆) |
| T6 | (서버, 회귀 고정) `/dashboard/evidence-gaps` 의 `total` 이 6개 키의 합이고 `overdue` · `exceptions_expiring` 을 넣지 않는지 — B1 의 근거를 테스트로 박아 둔다 | `tests/test_api_server.py` (작성 시점에 이 엔드포인트를 검사하는 테스트는 없다) |
| H1 | 헤드리스: 역할 6종을 돌려 예외 0. dashboard.js 는 일반 스크립트라 최상위 `let` 을 `page.evaluate("_currentUserRole='helpdesk'; renderSecurityHero()")` 로 바꿀 수 있다. 역할마다 `renderMoriHeader()` · `renderInfraStatus()` · `togglePanelEdit()` ×2 · `setInfraWindow('12h')` 도 부른다(백엔드가 없으므로 fetch 실패 경로). 확인: admin · security 는 `#security_hero_body .ui-kpi` 4개, 그 밖은 3개 | `scripts/dashboard_headless_check.py` (기존 `for expr in (…)` 묶음에 더함) |
| S1 | 실서버 시나리오 `scenario_dashboard_home`(admin): ① 띠 KPI 3개, "증적 공백" 숫자 == `GET /dashboard/evidence-gaps` 의 `total` ② `.ui-stepper li` 5개, `aria-current="step"` 는 미완료가 있으면 정확히 1개 ③ 히어로 KPI 4개가 모두 `<button>`, 위험 TOP 행 수 == `min(6, items.length)`, 행 클릭 → 위험 평가 모달 열림 → 닫기 ④ "매우높음 위험" 클릭 → 위험 구간 모달 ⑤ [패널 편집] → `aria-expanded="true"` · 체크 16개(카드 7 + 패널 9) · 한 번 누르면 `POST /dashboard/preferences` 1번 — **`page.route` 로 가로채 200 을 돌려주고 실제 저장은 하지 않는다** ⑥ 인프라를 켠 상태에서 12h 클릭 → `#infra_win_12[aria-pressed=true]`, 글자가 보이는지(계산된 `color` ≠ `background-color`) ⑦ `#tab_dashboard [style*="#"]` 0개 · `#tab_dashboard [onclick]` 0개 ⑧ `/dashboard/evidence-gaps` 요청이 첫 로드에 **1번**(B10) · `/vulnerabilities/risk-summary` 1번(B9) | `scripts/ui_scenarios_check.py` |
| S2 | 역할 시나리오 `scenario_dashboard_roles`: `page.route('**/auth/me')` 로 admin 응답의 `role` · `allowed_tabs`(`auth.py` `DEFAULT_ROLE_PERMISSIONS`)만 바꿔 돌려준다(계정을 만들지 않음 — **서버 세션은 admin 그대로라 클라이언트 게이팅만 검증한다**). security: admin 과 같음 + `#shell_other` 숨김. monitor · auditor · helpdesk · user: 띠 · 레일 · 작업 큐 · 계정 요약 `.hidden`, 히어로 KPI 3개, `[data-status^="risk:"]` 0개, `#hero_goto_risk.hidden`, **`/dashboard/evidence-gaps` · `/vulnerabilities/risk-summary` · `/accounts/overview` 요청 0번**. auditor: "내 서버" · "24h 경보" 타일이 `<div>`(버튼 아님). helpdesk · user: "24h 경보" 만 `<div>` | 〃 |
| S3 | 영어: `lang=en` 으로 홈을 열고 `.ui-kpi .k` · `th` · `.ui-stepper .t,.s` · `.ui-check` · `.ui-badge` · `#dashboard_status` · 섹션 `h2` 에 한글 0자. (호스트명 · 담당자 같은 데이터 값은 빼고 본다) | 〃 (`scenario_step4_english` 와 같은 방식) |
| — | i18n parity · tt 키 존재 · EN 값에 한글 없음 · 중복 키 없음 · 팔레트 — 자동 | `tests/test_i18n_parity.py` · `tests/test_georu_palette.py` |

`tests/test_dashboard_render.py:73` 의 `access_uncovered`(JS 글자)와 `:79` 의 `data-i18n` ≥ 200 은 그대로 통과한다(조각의 `data-i18n` 수는 53 → 40 으로 줄지만 전체는 200 을 넉넉히 넘는다 — 구현 뒤 숫자를 한 번 확인할 것).

---

## 11. 죽은 코드 · 정리 대상

| 무엇 | 위치 (약) | 처리 |
|---|---|---|
| `.hero p` 환영 배지 — 템플릿에 `.hero` 가 없어 늘 `null`. 인라인 hex 1 | `applyRoleBasedTabs` :5416-5420 | 삭제 (`roleLabel` 변수도 같이. 그러면 `ROLE_LABELS`(약 :3403)도 쓰는 곳이 없어진다 — grep 2건이 정의와 이 줄뿐이다) |
| `initialize` 의 `loadDashboard` catch 블록 — `loadDashboard` 가 스스로 다 잡아 실행되지 않는다. 자리표시 5줄 + i18n 키 5개 | 끝 :5527-5539 | 삭제 |
| `_heroKpi` | :349-351 | 삭제 (`tpl/design_preview.py:104` 의 설명 글자도 고침) |
| JS 안 `<style>.hero-rank-row…` · `rankColor` | `renderSecurityHero` | 새로 쓰면서 사라짐 |
| `renderDetailTable` · `renderHostCell` · `renderStatusDetailTable` 등 5개 | :252-329 | 열 정의 함수로 교체. **console.js 에 같은 이름의 사본이 있다 — 그쪽은 7단계, 건드리지 않는다** |
| `statusToBadge` | `renderSourceCoverage` | 삭제 (`collector` kind 가 대신) |
| `loadEvidenceGaps` 의 `icon:''` 8개 · `color` 8개 | :5317-5326 | `_GAP_TILES` 로 교체 |
| `renderMoriHeader` 의 `GAP_KEYS`(8개) | :476 | `_gapTotal` 로 교체(B1) |
| `_canViewGrafana()` — 정의만 있고 부르는 곳이 없다(grep 1건) | :3423 | 삭제 |
| `TRIAGE_STATUS_LABELS` · `triageLabel` — 부르는 곳이 없어 보인다(grep 은 정의 2줄뿐) | :50-51 | 이번 범위가 아님 — 메모만 |
| `window.togglePanelEdit` · `window.resetPanelLayout` · `window.onPanelToggle` · `window.setInfraWindow` · `window.renderFirstRunGuide` · `window.renderSecurityHero` · `window.renderInfraStatus` 노출 | 각 함수 아래 | 인라인 처리기가 없어지면 필요 없다. `window.renderMoriHeader` 는 헤드리스가 함수 이름으로 확인하므로(선언만 있어도 통과) 지워도 되지만 남겨 둔다 |
| CSS `.mori-rail` · `.mori-step*` · `.ms-cta` · `.stat-mini` · `.detail-link` | `css/dashboard.css` :199 · :204-219 · :226-229 | 삭제 |
| CSS `.coverage*` · `.list-item*` · `.metric-card` · `.metrics` | `css/dashboard.css` :14-23 · :36-42 + 좁은 화면 규칙 | grep 뒤 판단(§8-3) |
| `.guide-dialog*` · `.dialog-body` | `css/dashboard.css` :47-51 | `overview_modal` 이 빠져도 `info_modal` · `nlq_guide_modal` 이 쓴다 — 둔다 |
| `USER_DASHBOARD_CARD_LABELS` · `USER_DASHBOARD_SECTION_LABELS` 의 섞인 언어 값 | `tpl/_common.py:38-56` | 번역 키가 없을 때의 폴백으로 남긴다(콘솔 설정 탭도 `/dashboard/preferences` 의 `card_labels` 를 쓴다 — 7단계) |
| `recommended_queries` (summary 응답) | — | 홈은 쓰지 않는다. 메모만 |
| i18n 정리 후보 | §7-3 | grep 뒤 ko · en 같이 삭제 |

---

## 12. 위험 (중요한 순서)

| # | 위험 | 대응 |
|---|---|---|
| R1 | **5단계(계정)가 같은 파일을 고치는 중이다.** dashboard.js 줄이 계속 밀리고, `_applyAccountGating` · `onLangChange` · `applyRoleBasedTabs` · `#acc_gov_dash_section` 틀은 두 단계가 모두 건드린다 | 함수 이름으로 찾고 **함수 단위로** 바꾼다. 겹치는 네 곳은 한 줄씩만 고친다(§1-4 · §4-2 · §6-4). `_renderAccKpis` · `_accKpiItems` 는 손대지 않는다. `.metrics` → `.ui-kpis sm` 변경은 5단계 담당에게 알린다 |
| R2 | **화면 숫자가 바뀐다**: 증적 공백 30 → 27(B1), 조치율 100% → `–`(B8), '높음' 위험 · High 취약점이 노랑 → 빨강(통일 표) | 컨펌 때 "디자인이 아니라 버그 수정"이라고 따로 알린다. D1 · D6 을 먼저 정한다. 계산식 자체는 한 줄도 바꾸지 않는다 |
| R3 | 역할별 히어로를 검사하는 테스트가 **지금은 하나도 없다**. 개편하다가 권한 없는 역할에 위험 등급이 새거나, 403 이 나는 API 를 부를 수 있다 | H1 · S2 를 **화면 작업보다 먼저** 넣는다(지금 코드에서도 통과하는 부분부터). `_fetchGaps` 의 역할 확인 · `seq` 가드 위치를 리뷰에서 확인 |
| R4 | B7 대응(`_canOpenTab`)이 "권한 동작 변경"으로 읽힐 수 있다 | 서버 권한 · 메뉴 표시 · `allowed_tabs` 는 그대로이고, **홈 안의 이동 링크만** 메뉴와 맞춘다는 점을 D5 로 컨펌받는다. `_allowedTabs` 가 비어 있으면(받기 전 · 실패) 막지 않는다 |
| R5 | `renderSecurityHero` 의 첫 호출을 지우면(B9), 역할이 정해진 뒤 summary 가 실패할 때 히어로가 "로딩 중…" 으로 남는다 | `loadDashboard` 의 `fail()` 에서 `renderSecurityHero()` 를 한 번 부른다(경보 · Critical 은 0 대신 `_lastOverviewData` 가 비었으면 `–` 로) |
| R6 | 전역 `button` 규칙 · `.card h2` 여백이 새 부품에 샌다 | §0-6. `.ui-stepper .step` · `.ui-seg button` 은 `all: unset` 으로 시작. 테마 4색 × 미리보기 쪽에서 눈으로 확인 |
| R7 | `#dash_grid` 의 `overflow:auto` 카드 안에 `.ui-table-wrap`(이것도 `overflow:auto`) → 스크롤이 겹친다. 표 머리 `position: sticky` 가 카드 스크롤에 붙을 수 있다 | 460px 폭 · 620px 폭에서 표 4개를 확인. 문제가 있으면 `#dash_grid .ui-table th { position: static; }` 한 줄 |
| R8 | `#evidence_gap_card { width:100% }`(D7)가 이미 크기를 저장해 둔 사용자에게는 적용되지 않는다(인라인 px 가 우선) | 의도한 동작. [크기 초기화]로 돌아간다고 컨펌 때 안내 |
| R9 | `<progress>` 의 모양이 브라우저마다 다르다(Safari 의 기본 모양, Firefox 의 `::-moz-progress-bar`) | §8-2 의 세 가지 선택자를 모두 넣는다. Chrome · Safari · Firefox 에서 한 번씩 확인. 헤드리스는 Chromium 만 본다 |
| R10 | `data-i18n` 이 달린 요소의 글자를 JS 가 바꾸면 언어 전환 때 되돌아간다(`#panel_edit_toggle` · `#dashboard_status`) | §5-5 · §6-4 의 처리. S3 에서 EN 전환 뒤 글자를 확인 |
| R11 | i18n 값을 바꿀 때(D8) 새 줄을 더하면 중복 키 검사에 걸린다 | 기존 줄을 고친다. ko 만 바뀌므로 parity 는 그대로 |
| R12 | `overview_modal` 을 `.ui-modal` 로 바꾸면 콘솔의 같은 id 모달(`tpl/console.py` 약 :94)과 모양이 달라진다 | 콘솔은 7단계. `test_api_server.py:90 · :122` 는 id 글자만 보므로 통과한다 |
| R13 | 헤드리스는 백엔드가 없어 **성공 경로**(표 · 타일이 실제로 그려지는 쪽)를 타지 않는다 | S1~S3(실서버 시나리오)이 성공 경로를 맡는다. 헤드리스는 예외 0 과 실패 경로만 |

---

## 13. 작업 순서 · 두 사람으로 나누기

파일 · 함수가 겹치지 않게 나눈다. **A 는 dashboard.js 의 위쪽 홈 블록을 건드리지 않고, B 는 dashboard.js 밖의 파일을 건드리지 않는다.**

| | **구현자 A — 틀 · 부품 · 번역 · 테스트 + 보조 패널** | **구현자 B — 홈 동작 (dashboard.js 위쪽)** |
|---|---|---|
| 파일 전담 | `kit`(`_ui_kit.py`) · `js/ui-kit.js` · `css/components.css` · `css/dashboard.css` · `tpl/screens/dashboard.py` · `tpl/dashboard.py`(`overview_modal` 만) · `tpl/design_preview.py` · `i18n.py`(§7 전부, "6단계" 블록 하나) · `tests/*` · `scripts/*` | (없음 — dashboard.js 만) |
| dashboard.js 함수 | 상세 모달 · 보조 표: `openOverviewModal` · `renderDetailTable` ~ `showOverviewDetail`(약 :240-347) → `_ov*Cols` · `_hostCell` · `_collectorBadges`, `renderSourceCoverage` · `renderLatestStatus` · `renderRiskSummary` · `renderRecentActivity`(약 :714-805) | 홈 블록 머리(§1-4 `_allowedTabs` · `_canOpenTab` · `_gotoTab` · `_gotoAttr` · `_syncDashLinks` · 위임 리스너 2개) · `_heroKpi` 삭제 · `renderSecurityHero` · `renderFirstRunGuide` · `renderMoriHeader`(+ `_gapTotal` · `_fetchGaps`) · `setInfraWindow` · `renderInfraStatus` · `renderOverview` · `_renderOverviewCards` · `_cardLabel` · `_sectionLabel` · `togglePanelEdit` · `renderPanelEditor` · `onPanelToggle`(약 :349-712) · `loadPreferences` 실패 글자 · `loadFleetStatus` · `loadDashboard`(약 :923-992) · `loadEvidenceGaps`(약 :5305) · 한 줄 수정 네 곳: `onLangChange` dashboard 분기 · `_applyEvidenceGating` · `_applyAccountGating` · `applyRoleBasedTabs`(+ `.hero p` 삭제) · `initialize` 의 죽은 catch |
| 서로 기대는 것 | B 에게 주는 것: `MoriUI.stepper` · `MoriUI.progress` · `kpi({progress})` · kind `collector` · 새 id(§1-3) · `data-goto` / `data-infra-win` 속성 · i18n 키. A 의 보조 표는 B 의 `_cardLabel`(모달 제목)을 쓴다 → 없으면 `cardLabels[key]` 로 폴백 | A 에게 기대는 것: 위 계약. A 의 1번이 끝나기 전에도 `if (!U.stepper)` 폴백 없이 **명세의 서명대로** 짠다(같은 날 합친다) |

순서:

1. **(A) 공용 부품** — `kit`(collector · `ui.step.*` · `nav_external`) · ui-kit.js(`stepper` · `progress` · `kpi.progress`) · components.css §8-2 · 미리보기 쪽 견본 · 테스트 T3 · T4 · T5. 화면 변화 없음 → ✋ 미리보기 쪽에서 부품 모양 컨펌(테마 4색).
2. **(A) 테스트 먼저** — H1(역할 6종 헤드리스) · S2 의 "요청 0번" 부분 · T6. 지금 코드로 통과하는 것부터 넣어 안전망을 만든다(R3).
3. **(A) 템플릿 + i18n + dashboard.css** (§1-2 · §7 · §8-3) ‖ **(B) 홈 블록 머리 + 상태 띠 · 셋업 + 히어로** (§1-4 · §2 · §3). **두 변경은 같이 합쳐야 한다** — 템플릿의 인라인 처리기가 사라지는 순간 B 의 위임 리스너가 있어야 버튼이 동작한다.
4. **(B) 작업 큐 · 요약 카드 · 인프라 · 미니 카드 · 패널 편집 · `loadDashboard`** (§4 · §5-1 · §5-3 ~ §5-5 · §6-4) ‖ **(A) 상세 모달 · 보조 표 4개** (§5-2 · §6-1 ~ §6-3).
5. **(A) 테스트 마무리** T1 · T2 · S1 · S3 → **(둘 다) 죽은 코드 · CSS · i18n 정리**(§11 · §7-3).
6. ✋ 사용자 컨펌 — D1 ~ D8 과 R2 의 숫자 변화를 함께 보여 준다. 역할 5종(admin · security · monitor · auditor · helpdesk) 화면을 나란히.

합치기 전 확인: `bash scripts/check.sh`(ruff · JS 문법 · 팔레트) · `python -m unittest tests.test_dashboard_render tests.test_ui_kit tests.test_i18n_keys tests.test_i18n_parity tests.test_georu_palette` · 헤드리스 2종 · `scripts/ui_scenarios_check.py`.
