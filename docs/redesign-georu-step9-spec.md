# georu 개편 9단계 구현 명세 — 심사 준비 (`tab_compliance`)

> 작성 2026-11-29 · 브랜치 `feature/design-system` · 상위: [redesign-georu-plan.md](redesign-georu-plan.md) "다음 계획" #9, [redesign-georu-pages.md](redesign-georu-pages.md) §2-5 · §6 · §7 · §8
> 형식 기준: [step4](redesign-georu-step4-spec.md) · [step6](redesign-georu-step6-spec.md). 8단계(자산) 뒤에 구현한다.
> 줄 번호는 **작성 시점 작업 트리**(dashboard.js 5,588줄 → 마지막 확인 때 5,586줄) 기준이고, 다른 작업이 같은 파일을 고치는 중이라 작성 도중에도 2줄 밀렸다. **함수 이름으로 다시 찾을 것.**
> 경로 줄임: `js/` = `src/mori_soc/api/static/js/`, `css/` = `…/static/css/`, `tpl/` = `src/mori_soc/api/templates/`, `kit` = `src/mori_soc/api/_ui_kit.py`, `routes/` = `src/mori_soc/api/routes/`.
> 실측: `http://localhost:18000` 데모, admin 로그인, **GET 만** 호출(POST 인 감사 표본 · 내보내기 · 저장은 부르지 않았다). 다른 역할은 코드로 확인했다.
> 사용자 방침: 구현은 묻지 않고 진행해도 된다 → §0-8 의 각 결정에 **권장안**을 적었다. 숫자가 바뀌는 항목만 컨펌 화면에서 따로 알린다.

---

## 0. 먼저 알아야 할 것

### 0-1. 범위

| 넣는 것 | 넣지 않는 것 |
|---|---|
| `tpl/screens/compliance.py` 전체 (134줄) | `src/mori_soc/services/*` 의 PDF · CSV · SVG 생성기(`pdf.py` · `soa.py` · `data_flow.py` · `reports.py` · `evidence_bundle.py`) — **고정 팔레트, 테마와 무관, 손대지 않는다** |
| `tpl/dashboard.py` 의 `evidence_modal`(약 :102-110) · `pdca_do_modal`(약 :302-311) · `report_preview_modal`(약 :314-328) | 서버 계산식 · 응답 모양 · 권한 판정 (§0-5 · §9) |
| dashboard.js: `loadSoaSummary` ~ `_metricCard`(약 :2786-3167), `_CTL_SOURCE_COLOR` ~ `saveClaudeKey`(약 :3502-4694), `provenanceBadges` · `showScanDiff`(약 :5315-5351), `openControlCatalog`(약 :604), `openPdcaDoModal` · `closePdcaDoModal`(약 :2090-2140) | 홈의 "심사 준비 %" 타일(`renderMoriHeader`, 6단계 — 글자만 §0-8 D1 에 맞춰 한 줄), 위험 평가(`_riskBadge` · `openRiskModal` — 8단계), `_canViewEvidence` · `_EVIDENCE_ROLES` 의 값 |
| 공용 부품 더하기: 도넛(`.ui-ring`) · 접이 목록 · 코드 블록 복사 · 상태 kind 5개 | `openCsvPreview` · `_renderCsvPreviewBody` · `_ensureCsvImportModal` · `openCsvImport` 의 **본체**(§0-9 — 8단계 소유) |

### 0-2. 지금 구조 한눈에

| 블록 (위→아래) | 템플릿 줄 | 그리는 함수 (dashboard.js 약 줄) | API | 누가 보나 |
|---|---|---|---|---|
| 히어로 `#pdca_hero` — 링 `#pdca_readiness_ring`(`.mori-ring`, 인라인 `--p`) · `#pdca_readiness_pct` · `#pdca_readiness_label` · `#pdca_hero_headline` · 집계 기준 `<details>` · `#pdca_hero_counts`(`.mori-strip .ms-metric` 3개) | :9-25 | `loadCompliance` :2801 (히어로 :2819-2860) | `GET /compliance/pdca` (역할 제한 없음) | 탭을 여는 모든 역할 |
| KPI 3장 `#pdca_cards` (미조치 합계 · 기한초과 · 취약률) | :28-30 | `loadCompliance` :2862-2880 → `_metricCard` :3159 | 〃 | 〃 |
| 미조치 / 기한 초과 표 `#pdca_pending_table` + CSV `#pdca_pending_csv_btn` | :33-40 | `loadCompliance` :3001-3049 → `_pgApply` | 〃 · `GET /compliance/pdca/pending.csv` | 〃 |
| SoA `#soa_card` · `#soa_summary` · CSV · PDF 링크 | :43-53 | `loadSoaSummary` :2786 | `GET /compliance/soa` · `/compliance/soa.csv` · `/compliance/soa.pdf` (**admin · security 만**, `_require_ev`) | 카드는 모두에게 보임 → **B1** |
| `<details>` "상세 분석" › 통제 카탈로그 `#control_tree_card` · `#control_tree_coverage` · 단추 4 + ZIP | :56-75 | `loadControlTree` :3646 | `GET /controls/tree` (admin · security) | `_applyEvidenceGating` → admin · security |
| 〃 보조 상자 4개 `#evidence_freshness_box` · `#audit_sample_box` · `#gap_deadlines_box` · `#change_report_box` | :71-74 | `loadEvidenceFreshness` :3519 · `loadAuditSample` :3553 (+`_samplePopulation` · `downloadAuditSampleZip`) · `loadGapDeadlines` :3594 · `loadChangeReport` :3620 | `GET /controls/evidence-freshness` · `GET /assets/owners` + `POST /controls/audit-sample`(계산만, 저장 없음) · `POST /controls/audit-sample.zip` · `GET /gaps/deadlines` · `GET /controls/change-report?month=` | admin · security |
| 〃 관리 바 `#ctl_admin_bar` — 단추 5 · `#ctl_key_status` · `#snap_schedule` · `#snap_scope` · `#snap_msg` | :76-97 | `loadSnapshotConfig` :3916 · `saveSnapshotConfig` · `runBulkSnapshot` · `loadClaudeKeyStatus` :4642 | `GET/POST /controls/evidence-snapshot/config` · `POST …/run` · `GET /controls/claude-key` | **admin 만** (`data.can_edit`) |
| 〃 자리 2개 `#ctl_editor` · `#ctl_nlp` (5가지 패널이 번갈아 씀) | :98-99 | `openControlEditor` :3971 · `saveControlEdit` · `deleteControl` · `openNlpImport` :4028 · `runNlpImport` · `openCodeReviewScan` :4065 · `openPrivacyFlow` :4192 · `openClaudeKey` :4657 · `saveClaudeKey` | `POST /controls` · `DELETE /controls/{id}` · `POST /controls/import-nlp` · `PUT /controls/claude-key` | admin 만 (단추가 관리 바 안) |
| 〃 트리 `#control_tree_box` → 행 펼침 `.ctl-detail` | :100 | `toggleControlDetail` :3700 · `_ctlStatusForm` :3755 · `saveControlStatus` :3779 · `_ctlStatusBadge` :3506 | `GET /controls/detail/{id}` · `PUT /controls/status/{id}` · `…/evidence.csv` · `…/evidence.pdf?lang=` | admin · security (상태 저장도 둘 다) |
| 〃 수기 증적 모달 `evidence_modal` | `tpl/dashboard.py` :102 | `openEvidenceModal` :3875 · `_evRecordsHtml` :3801 · `addEvidenceRecord` · `autoEvidence` · `deleteEvidenceRecord` · `_toggleEvMore` · `_evSummary` · `_toggleBody` · `_refreshControlDetail` :3959 | `POST …/evidence-records` · `POST …/evidence-records/auto` · `DELETE …/evidence-records/{eid}` | admin · security |
| 〃 통제 항목 상태 `#pdca_status_chart` · 카테고리 `#pdca_category_table` · PDCA Cycle `#pdca_cycle_chart` | :102-119 | `loadCompliance` :2881-2999 → `openPdcaDoModal` :2090 (`pdca_do_modal`) | `/compliance/pdca` | 모두 |
| 코드 리뷰 스캔 (패널, `#ctl_nlp` 안) — `#scan_url` · `#scan_ref` · `scan_mode` · `#scan_token` · `#scan_msg` · `#scan_tpl` · `#scan_fs` · `#scan_recent` | (JS) | `openCodeReviewScan` · `runCodeReviewScan` :4491 · `showCodeReviewTemplate` · `showFullscanWorkflow` · `loadRecentCodeReviewScans` :4540 · `deleteCodeReviewScan` · `backfillCodeReviewEvidence` · `provenanceBadges` :5315 · `showScanDiff` :5326 | `POST /controls/code-review/scan` · `GET …/workflow-template` · `GET /evidence?delta=code_review_scan&limit=10` · `GET …/findings.csv` · `GET …/scan-diff?repo=` · `DELETE …/scan/{id}` · `POST …/backfill-evidence` (`routes/sources.py`) | 서버는 admin · security, 화면 진입은 admin 만 |
| 개인정보 흐름 (패널, `#ctl_nlp` 안) — `#pf_msg` · `#pf_criteria` · `#pf_diagram_view` · `#pf_diagram` · `#pf_rows` | (JS) | `openPrivacyFlow` · `loadPrivacyFlow` :4228 · `reviewFlow` · `loadProcessingTasks` · `loadExternalRecipients` · `renderPolicyDiff` · `loadPolicyCompare` · `savePolicyCompare` · `loadIsms3xPackage` · `seedPrivacyFlow` · `promotePrivacyFlow` · `resetPrivacyFlow` · `togglePiiCriteria` · `saveFlowOpts` · `savePiiCriteria` | `/privacy/*` 13종 (`routes/privacy.py`, 모두 admin · security) | 서버는 admin · security, 화면 진입은 admin 만 → **B2** |
| `<details>` 리포트 `#report_download_area` → `report_preview_modal` | :123-130 | `loadReportCards` :3056 · `openReportPreview` :3103 · `_parseSimpleCsv` · `closeReportPreview` | `GET /compliance/reports` · `GET /compliance/reports/{type}?format=csv\|pdf` (역할 제한 없음) | 모두 |

부르는 순서: `switchTab('compliance')`(약 :141) → `loadCompliance` → 안에서 `loadSoaSummary()` 와 끝에서 `loadReportCards()`. 통제 트리는 **탭과 무관하게** `applyRoleBasedTabs` → `_applyEvidenceGating`(약 :3476) 에서 한 번, `saveControlStatus` · `saveControlEdit` · `deleteControl` · `runNlpImport` 뒤, 그리고 **언어를 바꿀 때마다 어느 탭에 있든**(`onLangChange` 끝, 약 :172) 다시 받는다.

### 0-3. 실측 응답 (데모, admin)

| API | 필드 (실제 값) |
|---|---|
| `GET /compliance/pdca` (11KB) | `generated_at` · `total_checks: 26` · `status_counts{pass:12, fail:7, warning:6, not_applicable:1, not_checked:0}` · `pass_rate: 48.0` · `pdca{plan:0, do:20, check:25, act:12}` · `categories[25]{category, framework:"isms-p"\|"iso27001", domain, pass, fail, warning, not_applicable, not_checked, total}` (total 합 **194** = 카탈로그 통제 수, pass 합 **5**) · `pending_remediations[20]{check_id, control_id, entity_type, entity_id, status:"fail"\|"warning", checked_at, owner, note, remediation_due_at, overdue, source:"control_check"\|"trivy"\|"alert"\|"code_review"}` · `pending_count: 20` · `overdue_count: 3` · `pending_sources{control_check:13, trivy:4, alert:3, code_review:0}` |
| `GET /compliance/soa` (20KB) | `summary{total:93, applicable:93, excluded:0, implemented:0, evidence_wired:31}` · `rows[93]{id, title, applicable, impl_status:"Planned"…, justification, owner, evidence_sources[], reviewed}` — 화면은 `summary` 만 쓴다. 31건 중 **reviewed 29 · draft 2** |
| `GET /controls/tree` (32KB) | `meta` · `coverage{lite{total:194, covered:47, pct:24.2}, full{total:194, covered:58, pct:29.9}, review{reviewed:58, draft:136, total:194, pct:29.9}}` · `tree[2]{framework, domains[]{domain, sections[]{section, controls[]{id, title_ko, title_en, evidence_sources[], status:"draft"\|"reviewed", mapped}}}}` · `status_map{}`(데모는 비어 있음) · `can_edit:true`. 통제 194 = reviewed+mapped 58 · draft+mapped **7** · draft 129. 소스: mori 29 · zabbix 13 · wazuh 13 · fleet 7 · trivy 6 · code_review 4 · loki 3 · privacy_flow 3 |
| `GET /controls/detail/{id}` (코드로 확인) | `control{…}` · `evidence_live[]{source, tab, label_ko/en, summary_ko/en, breakdown[]{label, value}, more}` · `mapped_to[]{id, title_ko/en, relation}` · `defects[]{title_ko/en, gap_count}` · `evidence_records[]{id, title, body, source:"auto"\|…, collected_at, collected_by, reference}` · `runtime_status{status, owner, due_date, improvement_plan, exception_reason, updated_at, updated_by}` · `can_edit` |
| `GET /controls/evidence-freshness` | `{generated_at, controls: []}` (데모 0건). 행: `control_id, status, age_days, review_age_days, missing, …` |
| `GET /gaps/deadlines` | `{overdue:[], expired_exception:[], expiring_soon:[], counts{…}, generated_at}`. 행: `control_id, title, assignee, due_date, days_left` |
| `GET /controls/change-report` | `{period_start, period_end, month:"2026-11", new_evidence_count:0, new_evidence_by_control{}, approvals_by_status{}, new_gap_count:0, new_gaps[], gap_transitions{}, resolved_gaps[], new_exceptions[]}` — `approvals_by_status` · `gap_transitions` 의 키는 **영문 상태 코드**(`approved` · `superseded` · `candidate→remediation` …) |
| `GET /compliance/reports` | `report_types[6]{id, label(한국어 고정), url_json, url_csv, url_pdf}` — `asset_inspection` · `account_privilege` · `log_collection_status` · `vulnerability_assessment` · `risk_register` · `monthly_operations` |
| `GET /privacy/data-flow` | `{rows:[], stages[4], fields[14], meta{}}`. 행: `id, item, category:"일반"\|"고유식별"\|"비밀"\|"금융", source:"pii_scan"\|"ai_flow"\|"manual", collection_source, storage_location, storage_table, purpose, destruction, third_party, overseas, assignee, review_status:"confirmed"\|"pending", reviewed_by, reviewed_at` · `meta.summary{items, tables, encryption}` · `meta.gaps[]` |
| `GET /privacy/processing-tasks` · `/external-recipients` | `{tasks:[]}` (`confirm_status` = `"담당자 승인"` \| `"자동 후보(검토 필요)"`) · `{recipients:[]}` (`candidate_types` = `" · "` 로 이은 글자, `confirm` = `"담당자 확인 필요"`) |
| `GET /privacy/policy-compare` | `policy{items[], retention, policy_version, effective_from, effective_to, source_hash}` · `diff{only_in_code[], only_in_policy[], retention_mismatch[]}` · `comparison_basis{…}` · `legal_note` |
| `GET /privacy/isms-3x-package` | `domain` · `controls[5]{control_id, name, evidence_rows, has_evidence}` · `artifacts[4]{name, file, rows}` · `review_summary{total, confirmed, pending}` · `policy_summary{declared_items, only_in_code, only_in_policy, retention_mismatch}` · `note` |
| `GET /privacy/pii-criteria` · `/flow-opts` | `{defaults[10]{pattern, item}, custom[]}` · `{route_match:false, orm_extra:false}` |
| `GET /controls/claude-key` (admin) | `{configured:false, source:"none", masked:"", env_locked:false}` |
| `GET /controls/evidence-snapshot/config` (admin) | `{schedule:"off", scope:"mapped", last_run:"", schedules[4], due:false}` |
| `GET /evidence?delta=code_review_scan&limit=10` | `{source, count:0, events:[]}`. 행: `id, host_id, summary, received_at, findings_count, provenance[], envelope{repo, commit, tool, verified, run_url, scan_time, scanner, model, input_signature, findings_hash}` |
| `GET /controls/code-review/workflow-template` (23KB) | `filename, content, fullscan_filename, fullscan_content, script_filename, script_content, audience, public_url` |

**데모에는 흐름표 · 스캔 이력 · 신선도 · Gap 이 모두 0건이다.** 성공 경로를 보려면 `page.route` 로 가짜 응답을 넣는다(§10 — 5단계 `_acc_fake_*` 방식).

### 0-4. 실측해서 찾은 버그 (개편과 같이 고치거나 먼저 정한다)

| # | 버그 | 근거 | 처리 |
|---|---|---|---|
| **B1** | **monitor · auditor 에게 SoA 카드가 "오류: HTTP 403" 으로 보인다.** 카드(`#soa_card`)와 CSV · PDF 링크는 템플릿에 늘 보이는데 `/compliance/soa*` 는 admin · security 전용이다. | `loadSoaSummary` 가 `loadCompliance` 에서 조건 없이 불림. `routes/compliance.py` 약 :1512-1530 `_require_ev` | `_canViewEvidence()` 가 아니면 `#soa_card` 를 `.hidden`, 요청도 하지 않는다(§3). **서버 권한은 그대로** |
| **B2** | **security 는 개인정보 흐름 · 코드 리뷰 스캔을 화면에서 열 수 없다.** 서버는 admin · security 를 허용하는데(`_require_privacy_role`, `_require_ev`) 단추가 admin 전용 `#ctl_admin_bar` 안에 있다. `dash.pf.denied` 글자도 "admin·security" 라고 말한다. | 템플릿 :76-81, `loadControlTree` 의 `abar.style.display = _ctlCanEdit ? …` | **D4** — 권장: 단추 위치를 권한에 맞춘다(개인정보 · 스캔 = `_canViewEvidence()`, 통제 추가 · NLP · Claude 키 · 스냅샷 = `can_edit`). 서버가 이미 허용한 것을 화면이 따라가는 것이라 권한 규칙 변경이 아니다. 그래도 화면에 새로 보이는 것이므로 컨펌 때 알린다 |
| **B3** | **보이지 않는 단추 3종.** 이모지를 뺀 뒤 내용이 빈 요소만 남았다: ① 트리 행의 증적 팩 PDF 링크 `<a …></a>` ② 통제 수정 · 삭제 `<span onclick=…></span>` 2개 ③ 수기 증적의 참조 링크 `<a href=…></a>`. 마우스로는 찾을 수 없고 키보드로도 못 간다(span). **admin 이 카탈로그를 수정 · 삭제할 길이 사실상 없다.** | `loadControlTree` 약 :3676-3677, `_evRecordsHtml` 약 :3810. `git show HEAD` 도 같다(이전부터) | 아이콘 + 글자가 있는 `.ui-btn.sm.ghost` 로(§4 · §5) |
| **B4** | **기한 지난 행이 표시되지 않는다.** 설명은 "기한이 지난 항목은 빨간색으로 보여요" 인데 코드는 `overdueFlag = i.overdue ? ' ' : ''`(빈칸). 실측 20행 중 `overdue:true` 3행이 다른 행과 똑같이 보인다. `pdca_do_modal` 도 같다. | `loadCompliance` 약 :3033, `openPdcaDoModal` 약 :2124 | 기한 칸에 `MoriUI.statusBadge('remediation','overdue',{small:true})`(§2-3). 설명 글자도 "빨간색" → "'기한 지남' 표시"로 |
| **B5** | **히어로 문장이 분모를 잘못 부른다.** "통제 26개 중 12개 Pass" — 26 은 통제가 아니라 **점검 건수**다(카탈로그 통제는 194개, 통제 기준 통과는 5개 — 아래 카테고리 표). 홈은 이미 "점검 26개 중 통과 12개" 라고 쓴다. | `dash.pdca.hero_headline`, `/compliance/pdca` `total_checks:26` 대 `categories` 합 194 | 글자만 고친다: "점검 {t}건 중 통과 {p}건". 숫자는 그대로(D1) |
| **B6** | **트리 머리의 (n/전체) 가 커버리지 규칙과 다르다.** 프레임워크 · 도메인 머리의 숫자는 `c.mapped` 만 센다(초안 포함): ISMS-P **34**/101 · ISO **31**/93 = 65. 위쪽 커버리지는 58(full)이고, 검토 완료 + 증적 연결은 29 · 29 다. 초안 7개(`2.8.1` · `2.8.5` · `3.1.1` · `3.2.1` · `3.4.1` · `A.8.25` · `A.8.28`, 소스 `code_review` · `privacy_flow`)가 머리 숫자에만 들어간다. | `loadControlTree` 약 :3682 · :3685 | **D2** — 권장: 머리를 "검토 완료 + 증적 {r} · 초안 증적 {d} / 전체 {t}" 로 나눠 쓴다. 합쳐서 한 숫자로 보이지 않게 |
| **B7** | (서버, 메모) 커버리지의 "검토 완료만" 규칙이 **코드에는 없다.** `_coverage()` 는 소스 교집합만 본다. 지금은 lite/full 소스에 걸린 통제가 우연히 모두 reviewed 라 58 로 맞을 뿐이다. 초안 통제에 zabbix 같은 소스를 달면 화면 설명(`dash.ctl.review_tip`)과 숫자가 어긋난다. | `services/control_catalog.py` 약 :79-83 · :180-181 주석 | **이번 단계에서 서버를 바꾸지 않는다.** 회귀 테스트로 지금 상태를 박는다(§10 T6): 패키지 카탈로그에서 "full 소스가 걸린 초안 통제 0개". 깨지면 그때 서버 규칙을 정한다 |
| **B8** | SoA "증적연결 31" 은 초안 2건을 포함한다(reviewed 29). 준비율이 아니라 단순 건수라 규칙 위반은 아니지만 이름이 커버리지처럼 읽힌다. | `/compliance/soa` 행 실측, `services/soa.py:65` | 숫자 그대로 + 아래 글자 "그중 검토 완료 {r}"(화면 계산, 표시만). PDF 는 그대로 |
| **B9** | 미조치 출처 줄이 합계와 안 맞을 수 있다. `pending_sources.code_review` 를 화면이 쓰지 않는다(통제 · Trivy · Alert 만). code_review 행의 배지는 "통제" 로 나온다. PDCA `do` 는 code_review 를 더한다. | `loadCompliance` 약 :2869 · :3004-3015, `payloads.py` 약 :305 · :324 | 출처 4종을 모두 칩으로(§2-3) |
| **B10** | **저장된 XSS 2곳.** ① 수기 증적 참조 `href="${escapeHtml(r.reference)}"` — `javascript:` 주소를 막지 않는다(admin · security 가 입력, 다른 관리자가 누름). ② 스캔 이력의 `onclick="…showScanDiff('${escapeHtml(env.repo)}')"` — 속성 안에서 `&#39;` 가 `'` 로 풀려 JS 문자열이 끊긴다. `env.repo` 는 **미검증(정적 토큰) 인제스트**로도 들어온다. 같은 꼴: `deleteCodeReviewScan('${escapeHtml(e.id)}')` · `openReportPreview('${rt.id}','${escapeHtml(rt.label)}')` · `reviewFlow('${r.id}',…)` · `deleteEvidenceRecord('${enc}','${escapeHtml(r.id)}')`. | 왼쪽 위치 | 인라인 처리기를 모두 없애고 `data-*` + 위임 리스너로(§1-4). 참조 링크는 `^https?://` 일 때만 `<a rel="noopener noreferrer">`, 아니면 글자로 |
| **B11** | 영어 화면에 한국어가 남는다: `'PII 시드'` · `'제3자: '` · `'국외: '` · `'(미기재)'` · `'(불러오기 실패)'` · `item:'개인정보'`(저장값 — 그대로 둔다) · `fwLabel.custom = 'Custom / 법령'`(`loadControlTree`) · 리포트 이름(`rt.label`, 서버 한국어) · 날짜 `toLocaleDateString('ko-KR')` · `_toggleBody` 의 `'상세'` · 자리표시 `"ID (예: PIPA-5)"` · `"ID 접두어(예: PIPA)"` · 변경 리포트의 영문 상태 코드(반대 방향). 한국어 화면에는 영어가 남는다: `Pass` · `Fail` · `Warning` · `N/A` · `PDCA Cycle`(템플릿 `<h2>` 에 `data-i18n` 없음) · `framework` 자리표시. | 왼쪽 위치 | `tt()` 키 + 상태 배지(§7) |
| **B12** | `_refreshControlDetail` 이 `[onclick*="toggleControlDetail('…'"]` 선택자로 행을 찾는다. 인라인 처리기를 없애면 **조용히 동작을 멈춘다**(증적 기록 뒤 건수 갱신 안 됨). | 약 :3965 | `[data-ctl="…"]` 로 찾는다(§4-3). 이 단계에서 가장 놓치기 쉬운 곳 |
| **B13** | 실패가 모두 같은 글자다. `/privacy/*` 는 500 · 네트워크 오류도 "권한이 없어요 (admin·security)" 로 나온다. `saveControlStatus` 등은 서버 `detail` 을 버리고 "저장 실패" 만 쓴다. `deleteControl` · `deleteEvidenceRecord` · `downloadAuditSampleZip` 은 실패해도 아무 표시가 없다. | `loadPrivacyFlow` catch 등 | 403 만 권한 글자, 그 밖은 `MoriUI.errorInto(…, 다시 시도)`. 저장 실패는 `detail` 을 보인다(§1-5 `_cmpFail`) |
| **B14** | `loadCompliance` 가 실패하면 `#pdca_cards` 만 빨간 글자로 바뀌고 링 · 표 · 차트는 **옛 값 그대로** 남는다. 히어로 블록은 `try { … } catch (e) {}` 로 오류를 삼킨다. | 약 :2819 · :3051 | 실패하면 KPI 자리에 `errorInto`, 링은 `–`, 표 · 차트는 비운다 |
| **B15** | 같은 것을 여러 번 받는다: `/controls/tree`(32KB)를 첫 로드 · 저장 뒤 · **언어 전환 때마다 어느 탭이든**. `/controls/claude-key` 를 트리를 받을 때마다 + 키 패널을 열 때 또. `/controls/detail/{id}` 를 행 펼침 · 증적 모달 · 편집기가 따로. `/compliance/pdca` 를 홈과 탭이 따로. | 약 :172 · :3662 · :3877 · :3979 | 트리는 응답을 `_ctlTree` 에 두고 언어 전환 때는 **다시 그리기만**. 상세는 `_ctlDetailCache[id]`(저장 · 기록 뒤 지움). pdca 공유는 하지 않는다(6단계 소유 함수) |
| **B16** | `#ctl_nlp` 한 자리를 4개 패널(NLP · 스캔 · 개인정보 · Claude 키)이 번갈아 쓴다. 스캔 토큰을 넣다가 [Claude 키] 를 누르면 **입력이 사라진다.** `saveClaudeKey` 는 0.8초 뒤 `#ctl_nlp` 를 닫는데, 그 사이 다른 패널을 열었으면 그 패널이 닫힌다. | `openClaudeKey` · `saveClaudeKey` 약 :4691 | 패널마다 자기 자리(탭 패널 또는 모달)를 준다(§1-2) |
| **B17** | 감사 표본의 위험 판정이 화면 정규식이다(`/상\|admin\|관리자\|critical\|high\|퇴사/i`) — 서버 `high_count` 와 다른 기준일 수 있고, "상" 은 "상품서버" 같은 값에도 맞는다. | `loadAuditSample` 약 :3566 | 색 구분을 없애고 값을 칩으로만 보인다. 고위험 수는 서버 `high_count` 만 쓴다 |
| **B18** | `showScanDiff` 가 CSV 가져오기 모달(`_ensureCsvImportModal`)의 칸 4개를 숨겨 빌려 쓴다(되돌리는 일은 `openCsvImport` 가 한다). | 약 :5327-5331 | `MoriUI.modal` 로 옮겨 빌려 쓰기를 끊는다. `openCsvImport` 의 "복원" 줄은 8단계가 지운다(§0-9) |

> 참고(바꾸지 않음): PDCA Cycle 의 네 숫자는 분모가 섞여 있다 — `plan` · `check` · `act` 는 통제 점검만, `do` 는 통제 점검 + Trivy + Alert + code_review(20). 서버 값이라 그대로 두고, `do` 타일 아래에 "통제 13 · Trivy 4 · Alert 3" 을 적어 섞였음을 보인다. `/compliance/reports*` · `/compliance/pdca*` 는 서버가 역할을 가리지 않는다(로그인만 하면 받음) — 7단계 권한 관리 메모로 넘긴다.

### 0-5. 지킬 것 — 정직한 지표 (계산 목록)

**아래 계산은 한 줄도 바꾸지 않는다. 바꿔도 되는 것은 모양(배지 · 타일 · 막대 · 글자)과, 같은 숫자에 붙이는 분모 설명뿐이다.**

| # | 숫자 | 계산 (지금 그대로) | 어디서 |
|---|---|---|---|
| C1 | 준비율 링 % | `Math.round(pass / total_checks × 100)` — 12/26 = **46** | 화면 (`loadCompliance`) · 홈과 같음 |
| C2 | 서버 `pass_rate` | `round(pass / (total − not_checked − not_applicable) × 100, 1)` — 12/25 = **48.0**. 지금 화면에 안 쓴다 | 서버 (`payloads.py` 약 :154-155) |
| C3 | 취약률 | `Math.round((fail + warning) / total_checks × 100)` — 13/26 = **50%**. ≥30% 면 위험 톤, 아니면 주의 | 화면 |
| C4 | 미조치 합계 · 기한초과 | 서버 `pending_count`(20) · `overdue_count`(3) | 서버 |
| C5 | 상태 막대 % | `count / (total_checks \|\| 1) × 100`, 소수 1자리 | 화면 |
| C6 | PDCA Cycle | 서버 `pdca{plan, do, check, act}` | 서버 |
| C7 | 카테고리 표 | 서버 `categories[]`(통제 1개 = 대표 상태 1건, 실패 > 경고 > 통과 > 미적용 > 미점검). 도메인 합계는 화면이 섹션을 더함 | 서버 + 화면 합 |
| C8 | 커버리지 lite · full · 검토 완료 | 서버 `coverage.lite/full/review` 의 `covered` · `total` · `pct` | 서버 |
| C9 | 트리 머리 (n/전체) | 화면이 `c.mapped` 를 셈 → **B6 · D2** (유일하게 표시 방법을 정해야 하는 곳) | 화면 |
| C10 | SoA 요약 | 서버 `summary` 5개 | 서버 |
| C11 | 감사 표본 | 서버 `population` · `sample_count` · `coverage_pct` · `high_count` · `method`. 요청 값 `high_cap:20` · `sample_rate:0.1` · `order_field:'id'` · `risk_field:'risk'` 는 **결정적 표본의 조건이라 바꾸면 안 된다** | 서버 |
| C12 | 스캔 이력 비결정 표기 | 같은 `input_signature` 에 findings 수가 2가지 이상 → "결과 변동(AI)". 묶음 키 `repo\|commit\|sig` | 화면 (`loadRecentCodeReviewScans`) |
| C13 | 개인정보 요약 카드 · 패키지 | 서버 `meta.summary` · `gaps.length` · `review_summary` · `policy_summary` | 서버 |

지킬 표기:
- **초안(draft) 꼬리표는 남는다.** 지금처럼 reviewed 가 아닌 모든 통제 행에 붙는다(136개). 상태 kind 로 옮기되 없애거나 접지 않는다.
- 커버리지 옆 "검토 완료 58/194 (29.9%)" 와 그 설명(`dash.ctl.review_tip`)은 **늘 보이게**(지금은 `title` 툴팁 → 보이는 글자로 올린다).
- "증적 있음(검토 전)" 과 "담당자 검증" 을 한 색으로 합치지 않는다(신선도 5단계 그대로). 초록 하나로 뭉치지 않는다는 도움말도 남긴다.
- 자동 후보 · "법적 확정이 아니라 검토 대상" · "기술 증적 후보 패키지" 같은 서버 글자(`legal_note` · `note` · `confirm_status`)는 줄이지 않고 그대로 보인다.
- 데이터가 없으면 `–` · 빈 상태. 0% 를 초록으로 칠하지 않는다. 준비율 링 · 막대는 **포인트 색**(계획 Phase 0-2 — 진행 표시는 상태색이 아님).
- 미평가 · 미점검을 통과처럼 보이게 하는 기본값 금지: `total_checks === 0` 이면 링 `–` + "데이터 없음"(지금 동작 유지).

### 0-6. 증적 산출물 — 범위 밖

`/compliance/soa.pdf` · `soa.csv` · `/compliance/reports/*?format=pdf|csv` · `/controls/detail/*/evidence.pdf|csv` · `/controls/evidence-bundle.zip` · `/privacy/data-flow.pdf|csv|svg` · `data-flow-overview.svg` · `isms-3x-package.zip` · `audit-sample.zip` 은 `services/` 가 **고정 팔레트**로 만든다(파 `#0969DA` · 초 `#1A7F37` · 노 `#9A6700` · 빨 `#D1242F`). 문서는 사람 · 테마마다 달라지면 안 된다(계획 §1B).
- 화면에 끼워 넣는 흐름도 SVG(`#pf_diagram`)도 **그 색 그대로** 둔다. 감싸는 상자만 `.ui-table-wrap` 모양으로 바꾼다. SVG 안 글자는 서버가 `html.escape` 한다(`data_flow.py` `_esc`) — `innerHTML` 삽입은 유지해도 된다.
- 링크 주소 · 파일 이름 · `?lang=` 인자 · `download` 속성은 그대로. 단추 모양만 `.ui-btn.sm` 로.
- `tests/test_georu_palette.py` 는 `services/pdf.py` · `data_flow.py` · `soa.py` 의 색이 **고정 팔레트 안**인지 이미 검사한다(약 :98-100). 이 세 파일을 건드리지 않으면 그대로 통과한다 — 9단계 PR 의 diff 에 `services/` 가 있으면 잘못된 것이다.

### 0-7. 상태표(`kit` STATUS)에 더할 것

```python
    "catalog": {  # 통제 카탈로그 검토 상태 — 초안 꼬리표는 늘 보인다 (정직한 지표)
        "draft": ("warning", None, "초안", "Draft"),
        "reviewed": ("success", None, "검토 완료", "Reviewed"),
    },
    "flowreview": {  # 개인정보 흐름 · 처리업무 담당자 확인 (review_status · confirm_status)
        "confirmed": ("success", None, "담당자 확인", "Confirmed"),
        "pending": ("warning", None, "확인 전", "Unconfirmed"),
    },
    "scan": {  # 코드 리뷰 스캔 출처 · 결과 일관성
        "verified": ("success", None, "검증됨 (OIDC)", "Verified (OIDC)"),
        "unverified": ("neutral", None, "미검증", "Unverified"),
        "varies": ("warning", None, "결과 변동 (AI)", "Result varies (AI)"),
    },
    "apikey": {  # Claude 키 연결
        "on": ("success", None, "연결됨", "Connected"),
        "off": ("neutral", None, "키 없음 · 휴리스틱", "No key · heuristic"),
    },
```
기존 kind 에 한 줄씩:
```python
    # "remediation" 에
        "exception_soon": ("warning", "status_clock", "예외 만료 임박", "Exception expiring"),
    # "freshness" 는 그대로 — 패키지의 근거 없음(○)은 freshness:no_evidence, 있음(●)은 freshness:evidence_available 을 쓴다
```

| 화면의 값 | 쓰는 것 |
|---|---|
| 점검 결과 `pass` · `fail` · `warning` · `not_applicable` · `not_checked` (미조치 표 · 상태 차트 · 범례 · 히어로 숫자) | 기존 **`check`** |
| 이행 상태 `이행` · `부분이행` · `미이행` · `해당없음` · `미정` | 기존 **`control`** (`_ctlStatusBadge` · `_CTL_STATUS_COLOR` · 여기서의 `_locImpl` 대신). '해당없음'과 '미정'이 같은 색인 문제는 글자 + 아이콘으로 구분된다 |
| 신선도 5종 | 기존 **`freshness`** (`_FRESH_META` 삭제) |
| 통제 `status` `draft` · `reviewed` | 새 **`catalog`** — 행에는 `draft` 만 붙인다(지금과 같음) |
| 기한 지남 (`overdue:true`, Gap 기한 초과) | 기존 `remediation:overdue` |
| 예외 만료 · 임박 | 기존 `remediation:exception_expired` · 새 `remediation:exception_soon` |
| 흐름 `review_status` · 처리업무 `confirm_status` | 새 **`flowreview`** — `confirm_status` 는 서버가 한국어 글자를 주므로 `=== '담당자 승인' ? 'confirmed' : 'pending'` 으로 바꾸고 `{label: 서버 글자}` 는 **쓰지 않는다**(번역되게). 원문은 `title` 로 |
| 스캔 `envelope.verified` · 비결정 | 새 **`scan`** |
| Claude 키 | 새 **`apikey`** |
| 패키지 `has_evidence` | `freshness:evidence_available` / `freshness:no_evidence` |
| 소스(`zabbix` · `trivy` · `wazuh` · `fleet` · `loki` · `mori` · `code_review` · `privacy_flow`) · 미조치 출처 4종 · PII 분류(일반 · 고유식별 · 비밀 · 금융) · "PII 시드" · "자동" · 출처 태그(CODE · API · POLICY · RULE · AI · HUMAN) · 외부 수신자 구분(위탁 · 제3자 · 국외) · 도구 이름 · 프레임워크 | **칩** `MoriUI.chip` — 색 없음. `_CTL_SOURCE_COLOR` · `catColor` · `provenanceBadges` 의 색표 삭제 (loki 빨강 · trivy 노랑 · fleet 초록이 상태색과 겹치던 문제 해결) |
| 처리방침 불일치 후보(코드에만 · 방침에만) | 칩 묶음 + 구획 제목 앞 `MoriUI.icon('status_warning')`. 후보이므로 위험 배지를 쓰지 않는다 |
| PDCA 단계 Plan · Do · Check · Act | 상태가 아니다 → KPI 타일(톤: `do` > 0 일 때만 `warning`) |

`test_unified_rules` 에: `tone("catalog","draft") == tone("flowreview","pending") == tone("triage","pending")`(사람이 봐야 함 = 주의), `tone("scan","verified") == tone("flowreview","confirmed")`.

### 0-8. 정할 것 — 권장안 (묻지 않고 적용, 컨펌 때 알림)

| # | 결정 | 선택지 | **권장** |
|---|---|---|---|
| **D1** | **준비율의 기준 숫자** | (가) 지금대로 `pass / total_checks` = 46% (홈과 같음) · (나) 서버 `pass_rate` = 48.0% 로 통일(해당 없음 · 미점검 제외) · (다) 통제 기준 5/194 = 2.6% (카테고리 표와 같은 분모) | **(가)를 기준으로 유지하고, (나)를 이름 붙은 보조 숫자로 함께 보인다.** 이유: ① 미점검을 분모에서 빼면 점검을 안 할수록 %가 오른다 — 정직한 지표 원칙에 어긋난다 ② 홈과 이미 같은 값이라 **숫자가 하나도 바뀌지 않는다** ③ 해당 없음 제외는 정당하므로 숨기지 않는다. 표기: 링 46% "점검 26건 중 통과 12건", 그 아래 작은 글자 "점검한 항목만 보면 48.0% (해당 없음 1 · 미점검 0 제외)". (다)는 카테고리 표 머리에 "통제 194개 중 점검 연결 17개" 로 분모를 밝히는 데만 쓴다. 홈 타일은 손대지 않는다 |
| **D2** | B6 — 트리 머리 숫자 | (가) 그대로 `mapped` (나) `reviewed && mapped` 로 바꿈(34 → 29) (다) 둘로 나눠 표기 | **(다)** "검토 완료 + 증적 29 · 초안 증적 5 / 101". 합계는 그대로이고 초안이 커버리지처럼 읽히지 않는다 |
| **D3** | 화면 배치 | (가) 지금 순서 + `<details>` 2개 (나) pages §2-5 제안 — 히어로 아래 `.ui-tabs` 6개 | **(나)**: `[할 일] [통제 카탈로그] [증적 점검] [개인정보] [코드 리뷰] [리포트]`. 권한 없는 탭은 만들지 않는다. `openControlCatalog()` 는 "통제 카탈로그" 탭을 고르고 스크롤한다(헤드리스가 부름) |
| **D4** | B2 — 개인정보 · 스캔을 security 에게 | 예 / 아니오(지금대로 admin 만) | **예**(서버가 이미 허용). 쓰기 단추도 서버 권한 그대로: 흐름 확인 · 시드 · 승격 · 리셋 · 기준 저장 · 스캔 요청 · 이력 삭제 · 소급 반영 = admin · security |
| **D5** | 링 부품 | (가) `.mori-ring` 유지 (나) 공용 `.ui-ring`(SVG 원 2개, 인라인 style 없음) | **(나)** — 쓰는 곳이 여기뿐이지만 `conic-gradient` + 인라인 `--p` 는 "인라인 0" 검사에 걸리고 낭독기가 값을 못 읽는다. `role="img"` + `aria-label` |
| **D6** | 수기 증적 삭제 · 통제 삭제 · 흐름표 리셋 확인 | `confirm()` → `MoriUI.confirm({danger:true})` | 예. 리셋은 지워질 행 수를 문장에 넣는다 |
| **D7** | 폼 5종(통제 편집 · NLP · Claude 키 · PII 기준 · 처리방침 대조)의 자리 | 인라인 상자 / 모달 | 통제 편집 · NLP · Claude 키 = `<dialog class="ui-modal">`. PII 기준 · 처리방침 대조 = 개인정보 탭 안 구획(길고 결과를 같이 봄) |
| **D8** | 코드 리뷰 도움말 5덩이(셋업 · 시크릿 · 토큰 · 결과 확인 · 읽는 법, i18n 키 약 45개) | 화면에 둠 / 가이드로 옮김 | **화면에 두되 `<details class="ui-fold">` 로 접는다.** 가이드로 옮기는 일은 글 이동이라 이번 범위 밖(메모) |
| **D9** | 리포트 이름 번역(B11) | 서버 `label` / 화면 키 `dash.report.name.<id>` | 화면 키(없으면 서버 `label`). 서버 응답은 그대로 — PDF · CSV 제목도 그대로 |

### 0-9. 8단계(자산)와 겹치는 것 — 누가 가지나

| 함수 · 요소 | 지금 위치 | 쓰는 곳 | 소유 |
|---|---|---|---|
| `openCsvPreview` · `_renderCsvPreviewBody` (약 :5161-5215) · `report_preview_modal` 마크업 | 계정 블록 뒤 | 자산(`downloadAssetsCSV` 계열) · 인시던트 · 계정(IP) · **심사 준비 6곳**(미조치 CSV · 흐름표 · 처리업무 · 외부 수신자 · findings · `openPdcaDoModal`) | **8단계**가 `<dialog class="ui-modal lg">` 로 옮긴다. 9단계는 **부르기만** 한다 — 서명 `openCsvPreview({title, subtitle, filename, url\|text})` 를 바꾸지 않는 것이 계약. 8단계가 끝나기 전에는 9단계가 이 모달을 건드리지 않는다 |
| `openReportPreview` · `_parseSimpleCsv` · `closeReportPreview` (약 :3081-3145) | 심사 블록 | 리포트 카드만. 같은 모달을 직접 만짐 | **9단계 ③**: `openReportPreview` 를 `openCsvPreview({…, pdfUrl})` 한 줄로 줄인다. → 8단계에 **선택 인자 `pdfUrl`** 하나를 부탁한다(없으면 PDF 단추 숨김 — 지금 `#report_preview_download_pdf` 동작). `_parseSimpleCsv` 는 8단계가 `_renderCsvPreviewBody` 에서 쓰면 남기고, 아니면 9단계가 지운다 |
| `_ensureCsvImportModal` · `openCsvImport` (약 :5231-5301) | 〃 | 자산 담당자 가져오기 · `showScanDiff`(빌려 씀) | **8단계**. 9단계 ③이 `showScanDiff` 를 `MoriUI.modal` 로 옮긴 뒤, 8단계의 "showScanDiff 복원" 줄(약 :5267-5270)을 지워도 된다고 알린다 |
| `_pgApply` (약 :180) | 공용 | 자산 표 여러 개 · 미조치 표 | 9단계 ①이 미조치 표를 `MoriUI.table` 로 옮기면 심사 쪽 호출이 0 이 된다. 함수 삭제는 마지막 호출자를 없앤 단계가 한다(8단계일 가능성이 높다) |
| `_IMPL_EN` · `_locImpl` (약 :2198-2201, 위험 평가 블록 안) | 자산 블록 | 심사 준비만(`_ctlStatusBadge` · `_ctlStatusForm`) | **9단계 ②가 삭제**(`control` kind 가 대신). 8단계는 `_RISK_LV_EN` · `_AXIS_EN` 만 다룬다 — 같은 줄 묶음이라 **8단계가 먼저 합친 뒤** 지운다 |
| `openPdcaDoModal` · `closePdcaDoModal` · `pdca_do_modal` (약 :2090-2140) | 자산 블록 한가운데 | 심사 준비 PDCA Cycle 만 | **9단계 ①**. 8단계 명세가 이 함수를 "자산" 으로 세지 않게 알린다 |
| `/assets/owners` | 자산 API | `_samplePopulation`(감사 표본 모집단) | 응답 모양(`owners[]{hostname, owner, team, category, importance, scope_tags}`)에 기댄다. 8단계가 이 응답을 캐시하면 9단계가 그 캐시를 쓴다(없으면 지금처럼 따로 받음) |
| `window.__pdcaPending` · `__pdcaPendingSources` | 전역 | `loadCompliance` → `openPdcaDoModal` | 9단계 ① — 모듈 변수 `_cmpPdca` 로 바꾼다 |
| 위험 매트릭스 · `_riskBadge` · `risk_modal` | 자산 | 심사 준비에서는 **쓰지 않는다** | 8단계. 리포트 `risk_register` 는 서버가 만든다 |

---

## 1. 화면 틀 — 템플릿 (`tpl/screens/compliance.py`)

### 1-1. 지울 색 · 인라인 (실측)

| 곳 | hex | `style=` | `on*=` | `alert/confirm` | `.style.x =` |
|---|---|---|---|---|---|
| `tpl/screens/compliance.py` | 27 | 56 | 13 | – | – |
| `pdca_do_modal` · `report_preview_modal` · `evidence_modal` | 10 | 12 | 2 | – | – |
| dashboard.js 심사 함수 전체 | **451** | **525** | **57** | **9** (confirm 5 · alert 4) | 106 |
| 그중 큰 것 | `loadCompliance` 57/64 · `openCodeReviewScan` 50/69 · `loadPrivacyFlow` 25/23 · `openPdcaDoModal` 23/29 · `loadEvidenceFreshness` 19/24 · `renderPolicyDiff` 19/20 · `_evRecordsHtml` 16/24 | | `openPrivacyFlow` 11 · `openCodeReviewScan` 6 · `_evRecordsHtml` 5 | | |

같은 입력칸 문자열 `const inp = 'background:…'` 이 6곳(`_ctlStatusForm` · `_evRecordsHtml` · `openControlEditor` · `openNlpImport` · `openCodeReviewScan` · `openClaudeKey`), 결과 글자 색을 `msg.style.color = '#D1242F'` 로 바꾸는 줄이 약 60곳이다. **목표: 세 곳 모두 hex 0 · `style=` 0 · `on*=` 0 · 네이티브 대화상자 0.**

### 1-2. 목표 마크업 (`_TAB_COMPLIANCE_HTML` 전체 교체 — 뼈대)

```html
<div class="tab-panel" id="tab_compliance">
  <section class="card cmp-hero" id="pdca_hero">
    <div id="pdca_readiness_ring" class="ui-ring lg" role="img" aria-label=""><!-- JS: MoriUI.ring --></div>
    <div class="cmp-hero-text">
      <h2 data-i18n="dash.card.compliance">심사 준비</h2>
      <p class="lead" id="pdca_hero_headline"></p>
      <p class="hint" id="pdca_hero_checked"></p>            <!-- D1: 점검한 항목만 보면 48.0% … -->
      <p class="hint" data-i18n="dash.compliance.sub_short">…</p>
      <details class="ui-fold"><summary data-i18n="dash.pdca.criteria">집계 기준 자세히</summary>
        <div class="hint" data-i18n-html="dash.compliance.sub">…</div></details>
    </div>
    <div class="ui-kpis sm" id="pdca_hero_counts"></div>     <!-- 통과 · 경고 · 실패 -->
  </section>
  <div id="cmp_notice" aria-live="polite"></div>              <!-- B14: 실패 띠 -->
  <section class="ui-kpis" id="pdca_cards" aria-live="polite"></section>

  <div class="ui-tabs" id="cmp_tabs" role="tablist" data-i18n-aria-label="dash.cmp.tabs_label"></div>  <!-- JS 가 권한에 맞춰 채움 -->

  <div role="tabpanel" id="cmp_p_todo">
    <section class="card">
      <div class="row-between"><h2 data-i18n="dash.pdca.pending_title">미조치 / 기한 초과 항목</h2>
        <button type="button" class="ui-btn sm" id="pdca_pending_csv_btn" data-cmp="pending-csv">CSV</button></div>
      <p class="hint" data-i18n="dash.pdca.pending_sub">…</p>
      <div id="pdca_pending_sources" class="ui-chips"></div>
      <div id="pdca_pending_table"></div>
    </section>
    <section class="card hidden" id="soa_card">              <!-- B1: 기본 숨김 -->
      <div class="row-between"><h2 data-i18n="dash.soa.title">…</h2>
        <span><a class="ui-btn sm" href="/compliance/soa.csv" download>CSV</a>
              <a class="ui-btn sm" href="/compliance/soa.pdf" target="_blank" rel="noopener">PDF</a></span></div>
      <p class="hint" data-i18n="dash.soa.sub">…</p>
      <div id="soa_summary" class="ui-kpis sm"></div>
    </section>
    <div class="cmp-cols">
      <section class="card"><h2 data-i18n="dash.pdca.status_title">통제 항목 상태</h2><div id="pdca_status_chart"></div></section>
      <section class="card"><h2 data-i18n="dash.pdca.cycle_title">PDCA 순환</h2><div id="pdca_cycle_chart" class="ui-kpis sm"></div></section>
    </div>
    <section class="card"><h2 data-i18n="dash.pdca.category_title">카테고리별 현황</h2>
      <p class="hint" id="pdca_category_basis"></p><div id="pdca_category_table"></div></section>
  </div>

  <div role="tabpanel" id="cmp_p_catalog" hidden>
    <section class="card hidden" id="control_tree_card">
      <div class="row-between"><h2 data-i18n="dash.ctl.title">…</h2>
        <a class="ui-btn sm" href="/controls/evidence-bundle.zip" download data-i18n="dash.ctl.zip">전체 증적 ZIP</a></div>
      <div id="control_tree_coverage" class="ui-kpis sm"></div>
      <p class="hint" id="control_tree_rule" data-i18n="dash.ctl.review_tip">…</p>   <!-- 늘 보임 -->
      <p class="hint" data-i18n="dash.ctl.sub_compliance">…</p>
      <div id="ctl_admin_bar" class="ui-toolbar hidden"> … 통제 추가 · 법령 임포트 · Claude 키 + #ctl_key_status
        · <label for="snap_schedule">…</label><select id="snap_schedule">…</select><select id="snap_scope">…</select>
        · <button id="snap_run" data-cmp="snap-run">…</button><span id="snap_msg" role="status"></span></div>
      <div id="control_tree_box"></div>
    </section>
  </div>
  <div role="tabpanel" id="cmp_p_evidence" hidden>            <!-- 증적 점검: 하위 세그먼트 4개 -->
    <div class="ui-seg" id="cmp_ev_seg">…신선도 · 감사 표본 · Gap 기한·예외 · 월별 변경…</div>
    <div id="evidence_freshness_box"></div><div id="audit_sample_box" hidden></div>
    <div id="gap_deadlines_box" hidden></div><div id="change_report_box" hidden></div>
  </div>
  <div role="tabpanel" id="cmp_p_privacy" hidden><div id="cmp_privacy"></div></div>
  <div role="tabpanel" id="cmp_p_scan" hidden><div id="cmp_scan"></div></div>
  <div role="tabpanel" id="cmp_p_reports" hidden>
    <section class="card"><h2 data-i18n="dash.card.reports">…</h2><p class="hint" data-i18n="dash.card.reports.sub">…</p>
      <div id="report_download_area" class="cmp-tiles"></div></section>
  </div>
</div>
```

`tpl/dashboard.py`: `evidence_modal` → `<dialog id="evidence_modal" class="ui-modal lg" aria-labelledby="evidence_modal_title">`(머리 `.m-head` · `#evidence_modal_title` · 닫기 `.x`, 본문 `#evidence_modal_body.m-body`). `pdca_do_modal` → `<dialog class="ui-modal lg">`(`#pdca_do_modal_subtitle` · `#pdca_do_modal_body` 유지). `report_preview_modal` 은 **8단계 소유**(§0-9). 새 모달 `ctl_edit_modal`(통제 편집 폼 — `ce_*` id 유지)은 템플릿에 두고, NLP · Claude 키는 `MoriUI.modal({body: 폼 Node})` 로 띄운다.

### 1-3. 유지 · 새 · 없어지는 id

- **그대로 둔다** (테스트 · 헤드리스 · 다른 함수가 찾음): `tab_compliance` · `soa_card`(`test_dashboard_render` :34 · :133) · `pdca_hero` · `pdca_readiness_ring` · `pdca_readiness_pct` · `pdca_readiness_label`(→ `MoriUI.ring` 이 안에 같은 id 로 그림) · `pdca_hero_headline` · `pdca_hero_counts` · `pdca_cards` · `pdca_pending_table` · `pdca_pending_csv_btn` · `soa_summary` · `control_tree_card`(`openControlCatalog` · `_applyEvidenceGating`) · `control_tree_coverage` · `control_tree_box` · `ctl_admin_bar` · `ctl_key_status` · `snap_schedule` · `snap_scope` · `snap_msg` · `evidence_freshness_box` · `audit_sample_box` · `gap_deadlines_box` · `change_report_box` · `pdca_status_chart` · `pdca_category_table` · `pdca_cycle_chart` · `report_download_area` · `evidence_modal*` · `pdca_do_modal*` · 폼 입력 id 전부(`cst_*_<enc>` · `evr_*_<enc>` · `ce_*` · `nlp_*` · `scan_*` · `pf_*` · `pol_*` · `claude_key_input` · `chg_month`).
- **함수 이름 유지** (테스트가 글자로 찾음): `loadCompliance` · `loadSoaSummary`(`test_dashboard_render` :122) · `openControlCatalog`(`scripts/dashboard_headless_check.py` :121 이 부름) · `loadControlTree` · `_applyEvidenceGating`.
- **새로**: `cmp_notice` · `cmp_tabs` · `cmp_p_{todo,catalog,evidence,privacy,scan,reports}` · `cmp_ev_seg` · `cmp_privacy` · `cmp_scan` · `pdca_hero_checked` · `pdca_pending_sources` · `pdca_category_basis` · `control_tree_rule` · `snap_run` · `ctl_edit_modal`.
- **없어진다**: `ctl_editor` · `ctl_nlp`(B16 — grep 으로 남은 참조 0 확인) · `evbody_*` · `evmore_*` · `evmoretog_*`(→ `<details>`). `tests/` · `scripts/` 에 참조 없음(실측 grep).

### 1-4. 이벤트 — `data-cmp` 하나로 (심사 블록 맨 위, 한 번만 붙임)

6단계의 `data-goto` 위임과 같은 방식. `#tab_compliance` · `#evidence_modal` · `#pdca_do_modal` · `#ctl_edit_modal` 에 `click` · `change` 리스너를 하나씩 붙이고 `e.target.closest('[data-cmp]')` 로 가른다. 값은 **`dataset` 에서 읽는다**(문자열을 JS 로 끼워 넣지 않음 — B10).

| `data-cmp` | 인자 (`data-*`) | 부르는 함수 |
|---|---|---|
| `pending-csv` | – | `openCsvPreview({…'/compliance/pdca/pending.csv'})` |
| `pdca-do` | – | `openPdcaDoModal()` |
| `goto-catalog` | – | `openControlCatalog()` |
| `ctl-toggle` | `data-ctl="<id>"` (encode 하지 않은 원래 id) | `toggleControlDetail(id, rowEl)` |
| `ctl-edit` · `ctl-del` · `ctl-add` · `ctl-nlp` · `ctl-key` | `data-ctl` | `openControlEditor(id)` · `deleteControl(id)` · … |
| `ctl-save` | `data-ctl` | `saveControlStatus(id)` |
| `ev-open` · `ev-add` · `ev-auto` · `ev-del` | `data-ctl` · `data-ev` | `openEvidenceModal` · `addEvidenceRecord` · `autoEvidence` · `deleteEvidenceRecord` |
| `goto-tab` | `data-tab` | `switchTab(tab)` (실증적 줄 — `_canOpenTab(tab)` 일 때만 단추로) |
| `snap-run` / `change` on `#snap_schedule` · `#snap_scope` | – | `runBulkSnapshot()` / `saveSnapshotConfig()` |
| `ev-seg` | `data-view` | 증적 점검 세그먼트 → `loadEvidenceFreshness` 등 |
| `sample-zip` · `chg-month`(change) | – | `downloadAuditSampleZip()` · `loadChangeReport(value)` |
| `pf-*` (seed · csv · tasks · ext · policy · pkg · promote · criteria · reload · reset · review · policy-save · criteria-save · opts-save) | `data-id` · `data-act` | 개인정보 함수들 |
| `scan-*` (run · tpl · fs · reload · backfill · del · diff · csv) | `data-id` · `data-repo` · `data-commit` | 스캔 함수들 |
| `report-preview` | `data-id` | `openReportPreview(id)` (이름은 `_reportLabel(id)` 로 다시 찾음) |

함수 서명이 **인코딩된 `enc` → 원래 id** 로 바뀐다. URL 을 만들 때만 `encodeURIComponent(id)`. DOM id 접미사(`cst_status_<enc>`)는 `_ctlKey(id) = encodeURIComponent(id)` 로 지금과 같게 만든다. `window.*` 노출 30여 개는 인라인 처리기가 없어지면 필요 없다 — `window.loadControlTree` · `window.loadSoaSummary` · `window.openControlCatalog` · `window._applyEvidenceGating` · `window.provenanceBadges` 만 남긴다.

### 1-5. 블록 공용 헬퍼 (구현자 A 가 먼저 넣는다)

```js
const _cmpEl = (id) => document.getElementById(id);
const _cmpDate = (v) => v ? new Date(v).toLocaleDateString(window.lang === 'en' ? 'en-CA' : 'ko-KR') : '–';
async function _cmpFail(res) {            // 서버 detail 을 살린 오류 (5단계 _accFail 과 같은 모양)
  const d = await res.json().catch(() => ({}));
  const e = new Error((d && typeof d.detail === 'string' && d.detail) || ('HTTP ' + res.status)); e.status = res.status; return e;
}
function _cmpLoadInto(el, url, render, retry) { /* loading → fetch → 403 이면 권한 띠, 그 밖은 errorInto(el, msg, retry) */ }
function _cmpMsg(el, tone, text) { /* el.className = 'ui-msg t-' + tone; el.textContent = text — msg.style.color 60곳 대체 */ }
function _safeHref(u) { return /^https?:\/\//i.test(String(u || '')) ? String(u) : ''; }   // B10
```
모든 로더 맨 위에 `if (!window.MoriUI) { …글자 한 줄; return; }` — 헤드리스는 백엔드가 없다(6단계 §0-6).

---

## 2. 작업 단위 ① — 히어로 · KPI · 점검 표 (`loadCompliance` 쪼개기)

### 2-1. 구조

`loadCompliance()` 는 **받기 + 나눠 부르기**만 한다(이름 유지):
```js
let _cmpPdca = null, _cmpSeq = 0;
async function loadCompliance() {
  const seq = ++_cmpSeq;
  _cmpInitTabs();                                   // §2-6 — 권한에 맞춰 탭을 만든다(한 번)
  if (_canViewEvidence()) loadSoaSummary();         // B1
  loadReportCards();
  try {
    const res = await fetch('/compliance/pdca'); if (!res.ok) throw await _cmpFail(res);
    const data = await res.json(); if (seq !== _cmpSeq) return;
    _cmpPdca = data; _renderCmpAll(data);
  } catch (e) { if (seq === _cmpSeq) _renderCmpError(e); }      // B14
}
function _renderCmpAll(d) { _renderCmpHero(d); _renderCmpKpis(d); _renderCmpPending(d); _renderCmpStatus(d); _renderCmpCycle(d); _renderCmpCategories(d); }
```
언어 전환(`onLangChange` 의 compliance 분기): 받은 값이 있으면 `_renderCmpAll(_cmpPdca)` 만(다시 받지 않음), 없으면 `loadCompliance()`.

### 2-2. 히어로 (`_renderCmpHero`) · KPI (`_renderCmpKpis`)

- 링: `ring.outerHTML` 을 바꾸지 않고 `ring.innerHTML = MoriUI.ring(rp, {id:'pdca_readiness_pct', label: tt('dash.pdca.ready_label','준비됨'), labelId:'pdca_readiness_label'})`, `ring.setAttribute('aria-label', …)`. `total_checks === 0` → `MoriUI.ring(null, {label: tt('dash.pdca.ready_empty','데이터 없음')})`(값 `–`, 호 없음).
- 머리 문장: `tt('dash.pdca.hero_headline')` **값만 바꾼다**(B5): ko "점검 {t}건 중 통과 {p}건 · 준비율 {r}%", en "{p} of {t} checks passed · {r}% ready".
- `#pdca_hero_checked`(D1): `checked = total − not_checked − not_applicable`. `checked > 0` 이면 `U.t('dash.pdca.checked_rate','점검한 항목만 보면 {r}% (해당 없음 {na} · 미점검 {nc} 제외)', {r: data.pass_rate, na, nc})`. **`pass_rate` 는 서버 값을 그대로 쓴다 — 화면에서 다시 계산하지 않는다.**
- 빈 상태 CTA: `<button type="button" class="ui-link" data-cmp="goto-catalog">` — `_canViewEvidence()` 일 때만(그 밖의 역할에게는 카탈로그가 없다).
- `#pdca_hero_counts`: `MoriUI.kpi` 3개 — 통과(`action_check`, 톤 없음) · 경고(`> 0` 이면 `warning`) · 실패(`> 0` 이면 `danger`). 이름은 `MoriUI.statusLabel('check', …)`. **통과를 초록으로 칠하지 않는다**(6단계 B4 와 같은 규칙).
- `#pdca_cards`: `MoriUI.kpi` 3개.

| 타일 | value | tone | sub | icon | 누르면 |
|---|---|---|---|---|---|
| 미조치 합계 | `pending_count` | `> 0` → `warning` | "통제 13 · Trivy 4 · Alert 3 · 코드 리뷰 0" (B9: 0 이 아닌 것만이 아니라 4종 모두) | `data_checklist` | `data-cmp="pdca-do"` |
| 기한 초과 | `overdue_count` | `> 0` → `danger` | `dash.dyn.pdca.combined_sources` | `status_clock` | 〃 |
| 취약률 | `weakRate%` (없으면 `–`) | `≥ 30` → `danger`, 그 밖 `warning`, 데이터 없으면 없음 | "실패 7 · 경고 6 / 점검 26 (통과 12)" — 지금은 `7 · 6 / 26 (12)` 로 이름이 없다 | `status_activity` | – |

### 2-3. 미조치 표 (`_renderCmpPending`) → `MoriUI.table`

출처 줄 `#pdca_pending_sources`: `MoriUI.chip(n, {label})` 4개.
```js
const _pendCols = () => [
  { key: 'source', label: tt('dash.dyn.pdca.source','출처'), render: (r) => MoriUI.chip(tt('dash.cmp.src.' + r.source, r.source)) },
  { key: 'control_id', label: tt('dash.dyn.pdca.control_id','통제 ID'), cls: 'mono nowrap' },
  { key: 'target', label: tt('dash.dyn.pdca.target','대상'), value: (r) => r.entity_type + ':' + r.entity_id,
    render: (r) => `<span class="clip">${escapeHtml(r.entity_type)}:${escapeHtml(r.entity_id)}</span>` },
  { key: 'status', label: tt('dash.dyn.lbl.status','상태'), render: (r) => MoriUI.statusBadge('check', r.status, {small:true}) },
  { key: 'owner', label: tt('dash.dyn.lbl.owner','담당자') },
  { key: 'remediation_due_at', label: tt('dash.dyn.pdca.due','조치 기한'),
    render: (r) => escapeHtml(_cmpDate(r.remediation_due_at)) + (r.overdue ? ' ' + MoriUI.statusBadge('remediation','overdue',{small:true}) : '') },   // B4
  { key: 'note', label: tt('dash.dyn.pdca.note','비고'), sortable: false, render: (r) => `<span class="clip wide">${escapeHtml(r.note || '')}</span>` },
];
```
`MoriUI.table(el, _pendCols(), {rows, pageSize:10, empty: tt('dash.dyn.pdca.no_pending',…), caption: tt('dash.pdca.pending_title',…)})` — 핸들을 `_cmpGrids.pending` 에 두고 다시 그릴 때 `setRows(rows, true)` · 언어 전환 때 `setColumns`. **기본 정렬은 서버 순서 그대로**(바꾸지 않는다). `openPdcaDoModal` 은 같은 `_pendCols()` 를 `#pdca_do_modal_body` 에 쓰고 `showModal()` — 표 코드 두 벌이 하나가 된다.

### 2-4. 상태 차트 · PDCA Cycle · 카테고리

- `#pdca_status_chart`: 5줄 `dl.cmp-bars` — 줄마다 `MoriUI.statusBadge('check', s)` + `MoriUI.progress(pct, {label, small:true})` + "{cnt} ({pct}%)". 막대 색은 **모두 포인트 색**(상태는 배지가 말한다). 계산 C5 그대로(소수 1자리 글자, 막대 값은 반올림).
- `#pdca_cycle_chart`: `MoriUI.kpi` 4개 — label `Plan`/`Do`/`Check`/`Act`(고유명, 번역 안 함), sub = 기존 `dash.dyn.pdca.*_desc`. `do > 0` 이면 `tone:'warning'` + `attrs:'data-cmp="pdca-do"'`, sub 뒤에 출처 내역(§0-4 참고). "▸ 클릭" 글자(`dash.dyn.pdca.click_hint`) 삭제 — 단추라서 필요 없다.
- `#pdca_category_table`: 프레임워크마다 `<h3>` + 도메인마다 `<details class="ui-fold">`(섹션이 하나뿐이면 접지 않는 지금 규칙 유지) 안에 `<table class="ui-table">`(머리: 섹션 · 통과 · 실패 · 경고 · 미점검 · 합계, `.num`). 숫자에 색을 쓰지 않는다 — 0 이 아닌 실패 · 경고만 `<b>`. `not_applicable` 열이 지금 빠져 있어 **가로 합이 total 과 안 맞을 수 있다**(A.8: 0+3+0+30 = 33 ≠ 34) → "해당 없음" 열을 더한다(표시 추가, 계산 없음). `_DOMAIN_EN` 24줄은 `i18n.py` 로 옮기지 않고 그대로 둔다(카탈로그 번역이 생기면 지움 — 메모).
- `#pdca_category_basis`(D1 다): "통제 {total}개 기준 — 점검이 연결된 통제 {n}개, 나머지는 미점검" (`n` = Σ(total − not_checked), 화면 합).

### 2-5. SoA (`loadSoaSummary`) · 리포트는 ③

`_canViewEvidence()` 가 아니면 `#soa_card.hidden` 유지 + return(B1). `#soa_summary` → `MoriUI.kpi` 5개(`.ui-kpis.sm`): 통제 · 적용 · 제외 · 이행 · 증적 연결. 톤 없음. "증적 연결" 의 sub 는 B8 — `rows.filter(r => r.reviewed && r.evidence_sources.length).length` 로 "그중 검토 완료 {r}". 실패는 `MoriUI.errorInto`.

### 2-6. 탭 (`_cmpInitTabs` · `_cmpSwitch`)

4단계 가이드의 `.ui-tabs`(`role=tablist` · 로빙 tabindex · 화살표 키 — `_syncGuideTabs` 방식)를 따른다. 탭 목록:

| 키 | 이름 (ko / en) | 보이는 조건 | 처음 열 때 |
|---|---|---|---|
| `todo` | 할 일 / To do | 모두 | (늘 그려짐) |
| `catalog` | 통제 카탈로그 / Control catalogue | `_canViewEvidence()` | 트리가 아직 없으면 `loadControlTree()` |
| `evidence` | 증적 점검 / Evidence checks | 〃 | `loadEvidenceFreshness()` |
| `privacy` | 개인정보 흐름 / Personal data flow | 〃 (D4) | `openPrivacyFlow()` |
| `scan` | 코드 리뷰 / Code review | 〃 (D4) | `openCodeReviewScan()` |
| `reports` | 리포트 / Reports | 모두 | (이미 받음) |

고른 탭은 `sessionStorage['mori_cmp_tab']`(try/catch). `openControlCatalog()` = `switchTab('compliance')` → `_cmpSwitch('catalog')` → `#control_tree_card.scrollIntoView`. 역할이 바뀌어 `_applyEvidenceGating` 이 다시 돌면 `_cmpInitTabs(true)` 로 탭을 다시 만든다. **`_applyEvidenceGating` 은 `control_tree_card` 의 `.hidden` 토글과 `loadControlTree()` 호출을 그대로 한다**(인라인 `style.display` 줄만 지움 — 6단계가 이미 `.hidden` 을 같이 건다).

---

## 3. 작업 단위 ② — 통제 카탈로그 · 증적 · 신선도

### 3-1. 커버리지 · 트리 (`loadControlTree` → 받기 `loadControlTree` + 그리기 `_renderControlTree`)

- 받은 응답을 `_ctlTree` 에 둔다. 언어 전환은 `_renderControlTree()` 만(B15). `onLangChange` 끝의 `loadControlTree()` 한 줄을 `if (_ctlTree) _renderControlTree(); else if (…) loadControlTree();` 로.
- `#control_tree_coverage`: `MoriUI.kpi` 3개 — `lite`(value `pct`, unit `%`, sub "{covered}/{total}", `progress: pct`) · `full` · 검토 완료(`review.pct`, sub "{reviewed}/{total} · 초안 {draft}", `progress`). 톤 없음. **값은 서버 것 그대로.** 바로 아래 `#control_tree_rule` 에 규칙 문장이 늘 보인다.
- `_ctlCanEdit = !!data.can_edit` → `#ctl_admin_bar.hidden` 토글(통제 추가 · NLP · Claude 키 · 스냅샷). `loadSnapshotConfig()` · `loadClaudeKeyStatus()` 는 **카탈로그 탭을 처음 열 때 한 번**만.
- 트리: 프레임워크 `<h3>` + 머리 숫자(D2) → 도메인 `<details class="ui-fold">`(열림 상태를 `_ctlOpen` Set 에 기억 — 다시 그려도 유지) → 섹션 `<h4>` → `<ul class="cmp-ctl-list">`.
- 행:
```html
<li class="cmp-ctl" data-ctl="2.5.1" data-mapped="0|1">
  <button type="button" class="cmp-ctl-head" data-cmp="ctl-toggle" data-ctl="2.5.1" aria-expanded="false" aria-controls="ctld_…">
    <span class="mono">2.5.1</span><span class="t">사용자 계정 관리</span>
    <!-- catalog:draft 배지(초안일 때 늘) · control:<상태> 배지(미정이 아닐 때) · 소스 칩들 -->
  </button>
  <span class="cmp-ctl-acts">  <!-- B3: 보이는 단추 -->
    <a class="ui-btn sm ghost" href="/controls/detail/2.5.1/evidence.pdf?lang=ko" target="_blank" rel="noopener">PDF</a>   <!-- mapped 일 때 -->
    <button class="ui-btn sm ghost" data-cmp="ctl-edit" data-ctl="2.5.1">수정</button>                                   <!-- can_edit -->
    <button class="ui-btn sm ghost danger-text" data-cmp="ctl-del" data-ctl="2.5.1">삭제</button>
  </span>
  <div class="cmp-ctl-detail" id="ctld_…" hidden></div>
</li>
```
  증적이 없는 통제를 흐리게 하던 `opacity:0.5` 는 **글자 대비를 깨므로** 없애고 `data-mapped="0"` 에 `.t { color: var(--gr-body) }` 만 준다(구분은 소스 칩 유무로).
- 194행을 한 번에 그린다(지금과 같음, 32KB). 느려지면 도메인이 열릴 때 그리도록 바꿀 수 있게 `_ctlRowsHtml(section)` 을 따로 둔다.

### 3-2. 행 상세 (`toggleControlDetail`) · 상태 폼 (`_ctlStatusForm` · `saveControlStatus`)

- 구획 4개를 `.ui-desc` · 목록으로: 실증적(현재) — 줄마다 이름 + 요약, `e.tab` 이 `_canOpenTab` 이면 `data-cmp="goto-tab"` 단추, `breakdown` 은 `<ul>` · `more` 는 "… +n". 매핑 — `id 제목 (relation)`. 관련 결함 — 제목 + "현재 공백 n". 수기 증적 — [증적 누적 보기 · 기록 (n)] `data-cmp="ev-open"`. 증적 팩 — CSV · PDF `.ui-btn.sm`.
- 상태 폼(**admin · security** — `_canViewEvidence()`, 지금과 같음. 그 밖은 `MoriUI.statusBadge('control', rs.status || '미정')` 읽기 전용): `.field` 5개에 **보이는 `<label for>`**(지금은 placeholder 뿐) — 이행 상태 `<select id="cst_status_…">`(옵션 글자 `MoriUI.statusLabel('control', s)`, **value 는 한국어 원문 그대로** — 서버가 그 값으로 저장) · 담당자 · 조치 기한 · 개선계획 · 예외 사유 + [저장] `data-cmp="ctl-save"` + `<span id="cst_msg_…" role="status">`.
- `saveControlStatus(id)`: 본문 5필드 · `PUT /controls/status/{id}` 그대로. 성공 뒤 **트리 전체를 다시 받지 않고** `_ctlTree.status_map[id] = 응답` 으로 고쳐 그 행의 배지만 바꾼다(열린 상세 · 스크롤 유지). 실패는 `_cmpFail` 의 `detail` 을 `_cmpMsg(…,'danger')`.
- `deleteControl(id)`: `MoriUI.confirm({title: tt('dash.ctl.del_title','통제 삭제'), body: tt('dash.ctl.del_confirm',…) + ' — ' + id, danger:true, okLabel: tt('dash.ctl.del','삭제')})`. 실패를 알린다(B13).

### 3-3. 수기 증적 모달 (`openEvidenceModal` · `_evRecordsHtml` → `_evRecordsInto`)

- 목록 → `<ul class="ui-timeline">`: `.meta` = 수집일 · 수집자 + "자동" 칩(`source === 'auto'`), `.text` = 제목(굵게) + 본문. 자동 스냅샷은 한 줄 요약(`_evSummary` — **`escapeHtml` 을 부르는 쪽으로 옮긴다**) + `<details class="ui-fold"><summary>상세</summary><pre class="ui-code">본문</pre></details>`. 4건째부터는 `<details>` "더보기 (n)" 하나로(`_toggleEvMore` · `_toggleBody` 삭제).
- 참조: `_safeHref(r.reference)` 가 있으면 `<a class="ui-link" target="_blank" rel="noopener noreferrer">` + `MoriUI.icon('nav_external')` + 주소 글자, 없으면 `<span class="mono">` 글자(B3 · B10).
- 삭제: `<button class="ui-btn sm ghost danger-text" data-cmp="ev-del" data-ctl data-ev aria-label="삭제: {제목}">` → `MoriUI.confirm({danger:true})`(D6).
- 기록 폼(admin · security): `.m-section` — 제목 · 날짜 · 참조 · 내용(`.field` + label) + [기록] · [실증적 자동 기록] + `role="status"` 메시지. id `evr_*_<enc>` 유지.
- `_refreshControlDetail(id)`: 모달이 열려 있고 `modal.dataset.ctl === id` 면 `openEvidenceModal(id)`; `document.querySelector('.cmp-ctl[data-ctl="' + CSS.escape(id) + '"]')` 의 상세가 열려 있으면 `_ctlDetailCache` 를 지우고 다시 그린다(**B12**).

### 3-4. 증적 점검 4종 (`cmp_p_evidence`)

세그먼트 `.ui-seg`(`aria-pressed`) 로 상자 4개 중 하나만 보인다. 각 상자 머리의 [닫기] 단추는 없앤다. 도움말(`dash.fresh.help` 등 4개)은 `data-i18n-html` 값에 박힌 `<span style="color:#…">` 를 **값에서 빼고**(ko · en 8줄 수정) `MoriUI.alert('info', …, {html:true})` 로 — 색 낱말 대신 굵은 글자.

| 상자 | 목표 |
|---|---|
| 신선도 `loadEvidenceFreshness` | `MoriUI.table`: 통제(mono) · 상태 `statusBadge('freshness', r.status, {small:true})` · 수집("n일 전" — `r.age_days == null` → `–`) · 검토 · 미수집(`r.missing` 이 있으면 숫자, 색 없음 굵게). **정렬은 서버 순서**(검토 · 갱신 필요 순)를 기본으로 두고 사용자가 누르면 바뀐다. 빈 상태 `dash.fresh.empty` |
| 감사 표본 `loadAuditSample` | [표본 뽑기] 단추를 눌러야 받는다(지금은 단추 한 번 = POST. 세그먼트 전환만으로 POST 가 나가지 않게). 요약 `.ui-desc`: 선정 기준 · 모집단 · 표본(%) · 고위험 — 서버 값. `population_warning` → `MoriUI.alert('warning', …)`. 표: 자산 · 위험(칩, B17) · 담당자 · 범위. [표본 패키지 ZIP] 실패 시 `_cmpMsg`. **요청 본문은 한 글자도 바꾸지 않는다**(C11) |
| Gap 기한 · 예외 `loadGapDeadlines` | 구획 3개(제목 + 건수) 각각 `ui-table`: 통제 · 담당 · 기한 · 남은 날 — `days_left < 0` → `remediation:overdue` 배지 + "n일 초과", 그 밖 "n일 남음". 구획 배지: 기한 초과 = `remediation:overdue`, 예외 만료 = `remediation:exception_expired`, 임박 = `remediation:exception_soon`. 0건 줄은 초록 글자 대신 회색 "없음" |
| 월별 변경 `loadChangeReport` | `<label for="chg_month">` + `<input type="month" id="chg_month">`(change 위임). `.ui-desc` 5줄. `approvals_by_status` · `gap_transitions` 의 키는 `tt('dash.chg.st.' + k, k)` 로 번역(B11). 0건은 `–` |

---

## 4. 작업 단위 ③ — 통제 편집 · NLP · Claude 키 · 스냅샷 · 개인정보 · 스캔 · 리포트

### 4-1. 관리 도구 (admin — `can_edit`)

- **통제 편집** `openControlEditor(id?)`: `<dialog id="ctl_edit_modal" class="ui-modal">` — `.m-cols` 에 ID(`readonly` 수정 시) · framework · 도메인 · 섹션, 아래 제목(한) · 제목(영) · 취지(`textarea`) · 증적 힌트 · 증적 소스. 모두 보이는 label. `saveControlEdit` 본문 9필드 · `POST /controls` 그대로. 필수 확인(`ID와 제목은 필수`)은 `aria-invalid` + `#ce_msg[role=alert]`. 성공 → 닫고 `loadControlTree()`(구조가 바뀌므로 여기서는 다시 받는다).
- **NLP 임포트** `openNlpImport` · `runNlpImport`: `MoriUI.modal({title, size:'lg', body: 폼, actions:[취소, 변환·저장]})` — 실행 중 단추 `disabled` + "변환 중…". 결과 "{n}건 저장됨 (Claude API | 휴리스틱)" 은 닫지 않고 모달 안 `MoriUI.alert('success', …)` 로. **만들어진 통제는 초안(draft)** 임을 결과 띠에 적는다(정직한 지표 — 새 키 `dash.ctl.nlp_draft_note`).
- **Claude 키** `openClaudeKey` · `saveClaudeKey` · `loadClaudeKeyStatus`: `#ctl_key_status` = `MoriUI.statusBadge('apikey', configured ? 'on' : 'off', {small:true, title: 출처 + 마스킹})`. 모달: 현재 상태 `.ui-desc`(상태 · 출처 `env`/`db` · 마스킹 값) · `<input type="password" id="claude_key_input" autocomplete="off">` · `env_locked` 면 `disabled` + `MoriUI.alert('warning', dash.ctl.key_envlock)` · [저장] · [삭제](`MoriUI.confirm({danger:true})` — 지금은 확인 없이 지운다). 0.8초 `setTimeout` 닫기 삭제(B16) — 성공하면 바로 닫는다. **키 값을 화면 · 콘솔 · 오류 글자에 남기지 않는다.**
- **스냅샷** `loadSnapshotConfig` · `saveSnapshotConfig` · `runBulkSnapshot`: `<select>` 2개에 `<label>`(`.tb-lbl`), `#snap_msg[role=status]` → `_cmpMsg`. [지금 일괄 스냅샷] → `MoriUI.confirm`(위험 아님 — 증적이 **더해지는** 동작. 본문에 범위 글자 `증적 있는 통제만`/`전 통제` 를 넣는다).

### 4-2. 개인정보 흐름 (`#cmp_privacy`, admin · security)

`openPrivacyFlow()` 가 틀을 한 번 그리고 `loadPrivacyFlow()`:
```
[툴바 .ui-toolbar]  PII 스캔으로 시드 · 3.x 통제 증적 승격 · 새로고침 │ CSV · PDF │ [리셋(danger-text)]   #pf_msg(role=status)
[하위 탭 .ui-tabs]  흐름표 · 처리업무 · 외부 수신자 · 처리방침 대조 · 3.x 증적 패키지 · PII 기준
[패널] #pf_view_flow: 요약 KPI(.ui-kpis.sm) → 흐름도 머리(label + <select id="pf_diagram_view">) → #pf_diagram(.ui-table-wrap) → 읽는 법(.ui-fold) → #pf_rows
```
- 지금은 처리업무 · 외부 수신자 · 대조 · 패키지가 **모두 `#pf_rows` 를 덮어써서** 흐름표로 돌아가려면 [새로고침] 을 눌러야 한다 → 하위 탭 패널 6개(`pf_view_{flow,tasks,ext,policy,pkg,criteria}`)로 나눈다. `#pf_rows` 는 흐름표 패널 안에 남긴다. `#pf_criteria` 는 패널 id 로 남긴다.
- 흐름표: `MoriUI.table` — 항목(굵게 + 분류 칩 + "PII 시드" 칩) · 수집 · 저장(위치 + 표, `.sub`) · 이용 · 파기 · 제3자/국외 · 담당자 확인. 마지막 칸: `<input aria-label="담당자: {항목}" data-cmp="pf-review" data-id>`(change → `reviewFlow(id, '', value)`) + `statusBadge('flowreview', r.review_status === 'confirmed' ? 'confirmed' : 'pending', {small:true, title: 확인자 + 날짜})` + [확인]/[재검토] `data-cmp="pf-review" data-act`. 줄바꿈이 있는 칸은 `.pre`(white-space: pre-line).
- `reviewFlow`: 실패를 403/그 밖으로 가른다(B13). 담당자만 바꾼 경우에도 "저장됨" 을 보인다(지금은 아무 표시가 없다).
- 처리업무 · 외부 수신자: `MoriUI.table`, CSV 단추는 `openCsvPreview`. `confirm_status` → `flowreview`(§0-7), 후보 구분 → 칩. 도움말은 `.ui-fold`.
- 처리방침 대조(`loadPolicyCompare` · `savePolicyCompare` · `renderPolicyDiff`): 폼 `.field` 4개(`pol_items` · `pol_ret` · `pol_ver` · `pol_eff`) + [저장·대조] + `legal_note` 를 `MoriUI.alert('info', …)` 로 **늘 보이게**. 결과 `#pol_diff`: 구획 3개 — 칩 묶음 2 + 보유기간 표. "불일치 없음" 은 회색 글자(초록 아님 — 대조할 처리방침을 입력하지 않았을 때도 같은 글자가 나오므로, `policy.items` 가 비면 "처리방침을 먼저 입력하세요" 로 가른다. **빈 입력을 '일치'로 보이지 않게**).
- 3.x 패키지(`loadIsms3xPackage`): 표 — 통제(id + 이름) · 근거(`freshness:evidence_available`/`no_evidence` 배지) · 근거 건수. 산출물 목록 · 담당자 확인 `confirmed/total` · 처리방침 불일치 3수 · `note`(늘 보임) · [증적 패키지 ZIP] `.ui-btn`.
- PII 기준(`togglePiiCriteria` → `loadPiiCriteria`): 기본 탐지 항목 칩 묶음 · `<textarea id="pf_criteria_txt" class="mono">` + label · [기준 저장] · 옵션 체크 2개(`.ui-checks` — `pf_opt_route` · `pf_opt_orm`) · [옵션 저장]. `savePiiCriteria` 의 `item:'개인정보'` 기본값은 **저장 데이터라 그대로**.
- `resetPrivacyFlow`: `MoriUI.confirm({danger:true, body: 지금 행 수 포함})`. `seedPrivacyFlow` · `promotePrivacyFlow`: 결과를 `_cmpMsg(#pf_msg)`. 승격 뒤에는 `_ctlDetailCache` 의 `3.1.1` · `3.2.1` · `3.4.1` 을 지운다.

### 4-3. 코드 리뷰 스캔 (`#cmp_scan`, admin · security)

```
[카드: 스캔 요청]  설명(hint) · 폼(.field): 레포 URL #scan_url · 브랜치 #scan_ref · 방식(fieldset + legend, radio scan_mode 2개) · 토큰 #scan_token(type=password, autocomplete=off)
                  [스캔 요청] #scan_msg(role=status)
[접이 .ui-fold ×5] 셋업 방법(+ 시크릿 등록 · 파일 위치 · [워크플로 보기·복사] → pre#scan_tpl.ui-code) · 유료 심층(+ pre#scan_fs) · 토큰 발급 · 결과 확인 · 읽는 법
[카드: 최근 스캔 이력]  [새로고침] [과거 스캔 증적 반영]  #scan_recent
```
- 도움말 5덩이는 글자(i18n 키 약 45개)를 **그대로** 옮긴다 — `<ol>`/`<ul>` 은 `.ui-prose` 안에. 어두운 `<pre>`(`#1F2328` 바탕)는 `.ui-code` 로. [복사] 는 `.ui-code` 의 복사 단추(새 부품 §8) — 클립보드 실패 시 글자를 골라 준다.
- `runCodeReviewScan`: 본문 `{repo_url, github_token, ref, workflow}` · 성공 뒤 **토큰 칸 비우기** 그대로. 실패는 서버 `detail`. `d.owner`/`d.repo` 는 `textContent` 로.
- 이력(`loadRecentCodeReviewScans`): 묶음 · 비결정 계산(C12) 그대로, 그리는 부분만. 묶음마다 `<article class="cmp-scan">`: 머리 = `repo@commit`(mono) + `statusBadge('scan', verified ? 'verified' : 'unverified', {small:true})` + 도구 칩 + 비결정이면 `statusBadge('scan','varies',{small:true, title})` + 출처 태그 칩(`provenanceBadges` → 칩, `title` = `dash.prov.<TAG>`); 본문 = 요약 · 시각; 재현성 줄(scanner · model · sig · 결과해시)은 `.sub.mono`; 동작 = [GitHub](`_safeHref(env.run_url)` 일 때만) · [결과 CSV] · [변경 비교] · [삭제]. 이전 실행은 `<details class="ui-fold">`("이전 n회 · findings 변동: 3 → 5" — 변동이면 `status_warning` 아이콘). 앞의 `✓` 글자는 뺀다(검증됨과 헷갈림).
- `deleteCodeReviewScan`: `MoriUI.confirm({danger:true})`, 실패 `alert()` → `_cmpMsg`. `backfillCodeReviewEvidence`: `alert()` 3개 → 이력 카드 위 `MoriUI.alert('success'|'danger', …)`. 문장을 세 조각 키(`scan_backfill_done` + `done2` + `done3`)로 잇던 것을 한 키 `dash.ctl.scan_backfill_result` = "과거 스캔 {s}건 → 통제 증적 {e}건 반영됨. 통제 상세에서 확인하세요." 로(영어 어순).
- `showScanDiff(repo)`: `MoriUI.modal({title: … + ' — ' + repo, body})`(B18) — `.ui-desc`: 이전 → 현재(commit 8자 + 도구) · 신규 / 제거 / 유지 / Δ · 변경 원인. `nondeterministic` → `MoriUI.alert('danger', dash.ctl.diff_nondet)`. 신규 · 제거 숫자에 색을 쓰지 않는다(굵게만).

### 4-4. 리포트 (`loadReportCards` · `openReportPreview`)

`#report_download_area.cmp-tiles`: 카드마다 `<article class="cmp-tile">` — 이름(`_reportLabel(id)` = `tt('dash.report.name.' + id, rt.label)`, D9) + [미리보기] `data-cmp="report-preview" data-id` + `<a class="ui-btn sm" href="{url_csv}" download>CSV</a>` + `<a class="ui-btn sm" href="{url_pdf}" download>PDF</a>`. 주소는 서버 값이지만 `escapeHtml` 을 건다(지금은 안 건다). 빈 `icons` 표 삭제. PDF 단추의 노란 바탕(주의색) → 중립. `openReportPreview(id)` 는 §0-9 대로 `openCsvPreview({title, subtitle, filename, url, pdfUrl})` 한 줄.

---

## 5. i18n (`_DASHBOARD_I18N`, ko + en — 사전 끝에 "9단계" 블록)

### 5-1. 새 키 (요지 — 구현 때 이 표를 그대로 넣는다)

| 키 | ko | en |
|---|---|---|
| `dash.cmp.tabs_label` | 심사 준비 구획 | Audit readiness sections |
| `dash.cmp.tab.todo` / `.catalog` / `.evidence` / `.privacy` / `.scan` / `.reports` | 할 일 / 통제 카탈로그 / 증적 점검 / 개인정보 흐름 / 코드 리뷰 / 리포트 | To do / Control catalogue / Evidence checks / Personal data flow / Code review / Reports |
| `dash.cmp.src.control_check` / `.trivy` / `.alert` / `.code_review` | 통제 점검 / Trivy 취약점 / 경보 / 코드 리뷰 | Control check / Trivy vulnerability / Alert / Code review |
| `dash.pdca.checked_rate` | 점검한 항목만 보면 {r}% (해당 없음 {na} · 미점검 {nc} 제외) | {r}% of checked items (excluding {na} N/A · {nc} not checked) |
| `dash.pdca.weak_sub` | 실패 {f} · 경고 {w} / 점검 {t} (통과 {p}) | {f} failed · {w} warnings / {t} checks ({p} passed) |
| `dash.pdca.pending_srcs` | 통제 {c} · Trivy {t} · 경보 {a} · 코드 리뷰 {r} | Controls {c} · Trivy {t} · Alerts {a} · Code review {r} |
| `dash.pdca.cycle_title` | PDCA 순환 | PDCA cycle |
| `dash.pdca.category_basis` | 통제 {t}개 기준 — 점검이 연결된 통제 {n}개, 나머지는 미점검이에요. | Out of {t} controls — {n} have checks; the rest are not checked. |
| `dash.pdca.col.section` / `.na` | 섹션 / 해당 없음 | Section / N/A |
| `dash.soa.reviewed_sub` | 그중 검토 완료 {r} | {r} of them reviewed |
| `dash.ctl.head_counts` | 검토 완료 + 증적 {r} · 초안 증적 {d} / 전체 {t} | Reviewed with evidence {r} · draft with evidence {d} / {t} total |
| `dash.ctl.cov.lite` / `.full` / `.review` | lite 커버리지 / full 커버리지 / 카탈로그 검토 | Lite coverage / Full coverage / Catalogue review |
| `dash.ctl.cov.review_sub` | {r}/{t} · 초안 {d} | {r}/{t} · {d} drafts |
| `dash.ctl.fw.custom` | Custom / 법령 | Custom / Regulation |
| `dash.ctl.del_title` / `dash.ctl.ev_del_title` / `dash.pf.reset_title` / `dash.ctl.scan_del_title` / `dash.ctl.key_clear_title` | 통제 삭제 / 수기 증적 삭제 / 흐름표 리셋 / 스캔 이력 삭제 / Claude 키 삭제 | Delete control / Delete evidence record / Reset flow table / Delete scan record / Remove Claude key |
| `dash.ctl.key_clear_confirm` | 저장된 Claude 키를 지울까요? 법령 변환이 휴리스틱으로 돌아가요. | Remove the saved Claude key? Regulation import falls back to the heuristic. |
| `dash.ctl.nlp_draft_note` | 새로 만든 통제는 모두 초안이에요. 검토를 마치기 전에는 커버리지에 들어가지 않아요. | New controls are drafts. They don't count toward coverage until reviewed. |
| `dash.ctl.f_id` / `.f_framework` / `.nlp_prefix` | ID (예: PIPA-5) / 프레임워크 / ID 접두어 (예: PIPA) | ID (e.g. PIPA-5) / Framework / ID prefix (e.g. PIPA) |
| `dash.ctl.ev_ref_open` | 참조 열기 | Open reference |
| `dash.ctl.scan_backfill_result` | 과거 스캔 {s}건 → 통제 증적 {e}건 반영됨. 통제 상세에서 확인하세요. | Backfilled {e} evidence records from {s} past scans. Check the control details. |
| `dash.ctl.copy` / `.copied` / `.load_fail` | 복사 / 복사됨 / 불러오지 못했어요 | Copy / Copied / Couldn't load |
| `dash.ev.seg.fresh` / `.sample` / `.gap` / `.change` | 신선도 / 감사 표본 / Gap 기한·예외 / 월별 변경 | Freshness / Audit sample / Gap deadlines / Monthly changes |
| `dash.sample.run` | 표본 뽑기 | Draw sample |
| `dash.chg.st.<코드>` (approved · reviewed · superseded · revoked · draft · candidate · confirmed · policy_review · remediation · false_positive · accepted_exception · resolved) | 승인 · 검토 · 대체 · 폐기 · 초안 · 후보 · 확정 · 정책 검토 · 조치 중 · 오탐 · 예외 수용 · 해결 | Approved · Reviewed · Superseded · Revoked · Draft · Candidate · Confirmed · Policy review · Remediation · False positive · Accepted exception · Resolved |
| `dash.pf.tab.flow` / `.tasks` / `.ext` / `.policy` / `.pkg` / `.criteria` | 흐름표 / 처리업무 / 외부 수신자 / 처리방침 대조 / 3.x 증적 패키지 / PII 기준 | Flow table / Processing tasks / External recipients / Policy comparison / 3.x evidence package / PII criteria |
| `dash.pf.seed_chip` / `.third` / `.overseas` / `.no_item` | PII 시드 / 제3자 / 국외 / (미기재) | PII seed / Third party / Overseas / (not specified) |
| `dash.pf.assignee_for` / `.r_saved` | 담당자: {item} / 담당자 저장됨 | Assignee: {item} / Assignee saved |
| `dash.pf.reset_confirm_n` | 흐름표 {n}행을 모두 비웁니다. 재스캔하면 다시 채워져요. 계속할까요? | This clears all {n} rows. A rescan fills them again. Continue? |
| `dash.pf.p_need_policy` | 처리방침 항목을 먼저 입력하세요. 입력 전에는 대조 결과가 없어요. | Enter the policy items first — there's nothing to compare yet. |
| `dash.pf.cat.일반` / `.고유식별` / `.비밀` / `.금융` | 일반 / 고유식별 / 비밀 / 금융 | General / Unique identifier / Secret / Financial |
| `dash.report.name.<id>` ×6 | 자산 점검 리포트 · 계정/권한 점검 리포트 · 로그 수집 상태 리포트 · 취약점 점검 리포트 · 위험성 평가 대장 · 월간 운영 리포트 | Asset inspection report · Account & privilege report · Log collection status report · Vulnerability assessment report · Risk register · Monthly operations report |
| `dash.cmp.denied` | 이 내용은 admin · security 만 볼 수 있어요. | Only admin and security can view this. |

상태 글자(초안 · 확인 전 · 검증됨 …)는 `kit` STATUS 가 `ui.status.<kind>.<value>` 로 자동으로 만든다 — 사전에 따로 넣지 않는다.

### 5-2. 값만 바꾸는 키 (**기존 줄을 고친다** — 새 줄을 더하면 중복 키 검사에 걸린다)

- `dash.pdca.hero_headline` (B5) · `dash.pdca.pending_sub`("빨간색으로 보여요" → "'기한 지남' 표시가 붙어요" / en 같이).
- 색 `<span style=…>` 이 박힌 도움말 6개: `dash.fresh.help` · `dash.gapdl.help` · `dash.pf.tasks_help` · `dash.pf.ext_help` · `dash.pf.policy_help` · (`dash.sample.help` · `dash.chg.help` · `dash.pf.pkg_help` 는 `<b>` 만 — 그대로). **ko · en 사전 값과 JS 폴백 글자를 같이** 고친다(`<span style>` → `<b>`).
- `dash.ctl.draft` en `draft` → `Draft`, `dash.ctl.reviewed` en `reviewed` → `Reviewed`(배지는 kind 가 대신하지만 KPI 이름에 남는다).

### 5-3. 쓰지 않게 되는 키 (grep 으로 다른 곳 확인 뒤 ko · en 같이 삭제)

`dash.pdca.cnt_pass` · `cnt_warn` · `cnt_fail`(→ `ui.status.check.*`) · `dash.dyn.pdca.click_hint` · `dash.dyn.pdca.control_badge` · `dash.dyn.pdca.by_source` · `dash.dyn.pdca.control_checks` · `dash.dyn.pdca.vulns` · `dash.fresh.stale` · `.review` · `.avail` · `.verified` · `.none`(→ `ui.status.freshness.*`) · `dash.ctl.scan_backfill_done` · `done2` · `done3` · `dash.ctl.scan_hist_verified`/`unverified` · `dash.ctl.scan_nondet_row` · `dash.pf.r_ok` · `r_pending` · `dash.ctl.ev_less` · `dash.pdca.detail_toggle`(D3 로 `<details>` 가 없어짐) · `dash.ctl.status_undecided`. `openPdcaDoModal` 의 `dash.dyn.pdca.do_subtitle` 은 `{n}` · `{o}` 를 `<strong style>` 로 바꿔 넣던 것을 글자로만 쓴다(값 유지).

합성 키 5종(`dash.cmp.tab.` · `dash.cmp.src.` · `dash.chg.st.` · `dash.pf.cat.` · `dash.report.name.` · `dash.prov.` 기존)은 `tests/test_i18n_keys.py` 에 검사를 더한다(§10 T2).

---

## 6. 공용 부품 더하기

### 6-1. `js/ui-kit.js`

```js
  // ── 도넛 (9단계) — SVG 원 2개, 인라인 style 없음. pct 가 null 이면 값 '–' · 호 없음. opts: {id, label, labelId}
  function ring(pct, opts) {
    opts = opts || {};
    var has = pct != null && !isNaN(pct), v = has ? Math.max(0, Math.min(100, Math.round(Number(pct)))) : 0;
    return '<svg viewBox="0 0 36 36" aria-hidden="true"><circle class="track" cx="18" cy="18" r="15.9155" pathLength="100"></circle>' +
      (has ? '<circle class="bar" cx="18" cy="18" r="15.9155" pathLength="100" stroke-dasharray="' + v + ' 100"></circle>' : '') + '</svg>' +
      '<span class="in"><b' + (opts.id ? ' id="' + esc(opts.id) + '"' : '') + '>' + (has ? v + '%' : '–') + '</b>' +
      (opts.label ? '<span' + (opts.labelId ? ' id="' + esc(opts.labelId) + '"' : '') + '>' + esc(opts.label) + '</span>' : '') + '</span>';
  }
  /** 코드 블록 + [복사]. 본문은 escape 됨. opts: {id, label} — 복사는 위임 리스너(document, [data-ui-copy]) 하나 */
  function code(text, opts) { … '<div class="ui-code-wrap"><button type="button" class="ui-btn sm ghost" data-ui-copy>…</button><pre class="ui-code" id=…><code>…</code></pre></div>' }
```
`window.MoriUI` 에 `ring: ring, code: code`. `stroke-dasharray` 는 **표현 속성**이라 `style=` 검사에 걸리지 않는다(테스트 T1 의 정규식이 `style=` 과 hex 만 본다 — 구현 뒤 확인). `kpi` · `table` · `modal` · `confirm` · `progress` · `stepper` · `chip` · `statusBadge` 의 서명은 **바꾸지 않는다**(§11 에 작성 시점 서명).

### 6-2. `css/components.css` (끝에 "9단계 공용 더하기" 블록 — 토큰만)

- `.ui-ring`(100px) · `.ui-ring.lg`(120px) — `position:relative`, `svg { transform: rotate(-90deg) }`, `.track { stroke: var(--gr-gray-10) }`, `.bar { stroke: var(--gr-primary); stroke-linecap: round }`, `fill:none; stroke-width:3.2`, `.in` 가운데 겹침(`b` 22px/800 · `span` 11px `--gr-muted`). **막대는 포인트 색 하나** — 톤 변형을 만들지 않는다.
- `details.ui-fold` — `summary`(커서 · `--gr-primary` · 13px · `:focus-visible` 링 · 왼쪽 `nav_chevron-right` 를 CSS 로 돌림), 열린 본문 여백. 트리 도메인 · 도움말 · 이전 실행 · 더보기에 공용.
- `.ui-msg`(인라인 결과 글자) `.t-success { color: var(--gr-success-text) }` · `.t-danger { color: var(--gr-danger) }` · 기본 `--gr-muted`. **노랑 · 초록 글자는 `*-text` 토큰**(계획 리스크: 4.5:1).
- `.ui-code-wrap`(복사 단추 오른쪽 위) · `.ui-table .pre { white-space: pre-line }` · `.ui-link`(**작성 시점에 없다 — 새로 만든다**: `all: unset` + `--gr-primary` + 밑줄 hover + `:focus-visible` 링. `<button>` · `<a>` 공용).

### 6-3. `css/dashboard.css` (심사 전용, `.row-between` 규칙 뒤)

`.cmp-hero`(flex · gap 24 · wrap) · `.cmp-hero-text .lead`(600 · `--gr-heading`) · `.cmp-cols`(2열, ≤900px 1열) · `.cmp-bars`(grid: 배지 / 막대 / 숫자) · `.cmp-ctl-list` · `.cmp-ctl` · `.cmp-ctl-head`(`all: unset` 으로 시작 — 전역 `button` 규칙, 6단계 §0-6) · `.cmp-ctl-acts` · `.cmp-ctl-detail`(`--gr-surface` 바탕 · `--gr-line` 테두리) · `.cmp-tiles`(grid auto-fill 280px) · `.cmp-tile` · `.cmp-scan`. 삭제: `.mori-ring*`(약 :242-246) · `.mori-strip*`(약 :175-184 · :191-192 — 6단계가 홈에서 이미 안 쓰면) · `.metric-card` · `.metrics`(grep 뒤 — 계정 요약 `#acc_finding_cards` 가 `.metrics` 격자를 쓴다는 주석이 :264 에 있다. **남은 사용처가 있으면 두고 메모**) · `.dl-pill`(8단계가 자산 쪽을 옮긴 뒤 0 이면).

---

## 7. XSS · 접근성 점검표

| 곳 | 지금 | 목표 |
|---|---|---|
| 인라인 처리기에 끼운 값 (B10) — `env.repo` · `e.id` · `rt.id` · `rt.label` · `r.id` · `enc` | `onclick="f('${escapeHtml(x)}')"` | `data-*` + 위임. **이 단계의 필수 항목** |
| `href` — `r.reference` · `env.run_url` · `rt.url_csv` · `rt.url_pdf` | escape 만(또는 안 함) | `_safeHref`(외부) · `escapeHtml`(내부 상대 경로) + `rel="noopener noreferrer"` |
| `title="${tt(…)}"` 여러 곳 | 번역 값을 escape 하지 않음 | `escapeHtml(tt(…))` (사전 값에 `"` 가 들어가면 깨짐) |
| `covEl.innerHTML` · `kv()` 의 `<b>${v}</b>` · `d.population` 등 숫자 | 서버 숫자를 그대로 | `Number()` 로 바꾼 뒤 넣거나 `escapeHtml(String(v))` |
| `subtitleEl.innerHTML = tt(…).replace('{n}', '<strong…')` | 번역 값이 HTML 로 들어감 | `textContent` + `U.t(key, fallback, vars)` |
| `data-i18n-html` 도움말 | 사전 값 = 신뢰하는 HTML | 유지(값에서 `style` 만 뺌). 서버 · 사용자 글자를 여기에 섞지 않는다 |
| `#pf_diagram.innerHTML = svg` | 서버가 escape 한 SVG | 유지(§0-6). `Content-Type` 이 `image/svg+xml` 이 아닐 때는 넣지 않는다 |
| `escapeHtml(d.prev.commit).slice(0,8)` (`showScanDiff`) | escape 뒤에 자름 → 엔터티가 잘릴 수 있음 | 자른 뒤 escape |
| 접근성 | placeholder 만 있는 입력 약 30개 · `span onclick` 8곳 · 색으로만 구분한 숫자 | `<label for>` · `<button>` · 배지/굵기. 탭 · 세그먼트 · 접이는 키보드로. 메시지는 `role="status"`/`alert` |

---

## 8. 죽은 코드 · 정리 대상

| 무엇 | 위치 (약) | 처리 |
|---|---|---|
| `_metricCard` | :3159 | 삭제(`MoriUI.kpi`). `tpl/design_preview.py` 설명 글자에 이름이 남아 있으면 고침 |
| `_ctlStatusBadge` · `_CTL_STATUS_COLOR` · `_CTL_SOURCE_COLOR` · `_FRESH_META` · `provenanceBadges` 의 색표 · `catColor` | :3502-3518 · :5315 · :4254 | 삭제 / 칩으로. `_CTL_STATUSES` 는 폼 옵션 순서로 **남긴다** |
| `_locImpl` · `_IMPL_EN` | :2198-2201 | 삭제(§0-9 — 8단계 뒤) |
| `const inp = '…'` 6곳 · `msg.style.color = …` 약 60곳 | 여러 곳 | 클래스로 |
| `_toggleEvMore` · `_toggleBody` · `closeReportPreview` · `closePdcaDoModal` | :3891 · :3907 · :3145 · :2140 | 삭제(`<details>` · `<dialog>`). 템플릿의 `onclick="closePdcaDoModal()"` 도 같이 |
| `loadReportCards` 의 `icons`(값이 모두 빈 글자 · `risk_register` 없음) · PDCA `steps[].icon`(빈 글자) · `overdueFlag`(빈칸) · `clickable = 'cursor:pointer'` · `'<span class="empty"></span>'` | 여러 곳 | 삭제 |
| `window.__pdcaPending` · `window.__pdcaPendingSources` | :2817 | `_cmpPdca` 로 |
| `window.*` 노출 30여 개 | 각 함수 아래 | §1-4 의 5개만 남김 |
| `loadIsms3xPackage` — `window.` 노출이 혼자 빠져 있다(전역 함수 선언이라 동작은 함) | :4391 | 위임으로 가면 무의미 — 메모만 |
| `try { … } catch (e) {}` 로 히어로 오류를 삼키는 블록 | :2819-2860 | 삭제(B14) |
| `fwLabel` 이 두 벌(`loadCompliance` 의 `_fwLabel` · `loadControlTree` 의 `fwLabel` — 뒤쪽은 영어 처리 없음) | :2957 · :3657 | `_cmpFwLabel(fw)` 하나로 |
| 템플릿 주석 "토스 IA" · "토스식 링" | 템플릿 :122, JS :2844 | 문구 정리 |
| CSS `.mori-ring*` · `.mori-strip*` · `.metric-card` · `.metrics` · `.dl-pill` | `css/dashboard.css` | §6-3 |
| `/controls/maturity` · `/controls/evidence/{id}/approvals` · `/gaps` · `/compliance/log-review` · `/compliance/crosscheck` · `/governance/*` 30여 개 | 서버 | **화면에서 부르는 곳이 없다**(grep 0). 이번 범위 아님 — 메모만. 새 화면을 만들지 않는다 |

---

## 9. 역할별 동작 — 바뀌면 안 되는 것

| 블록 | admin | security | monitor | auditor | helpdesk · user | 판정 |
|---|---|---|---|---|---|---|
| 탭 자체 | ● | ● | ● | ● | – (메뉴에 없음) | `allowed_tabs`(`auth.py` `DEFAULT_ROLE_PERMISSIONS`) — **건드리지 않는다** |
| 히어로 · KPI · 미조치 표 · 상태 · 카테고리 · PDCA · 미조치 CSV | ● | ● | ● | ● | | `/compliance/pdca*` 는 서버가 역할을 가리지 않음 |
| 리포트 6종 (미리보기 · CSV · PDF) | ● | ● | ● | ● | | 〃 `/compliance/reports*` |
| SoA 카드 · CSV · PDF | ● | ● | – (**지금은 403 글자 — B1**) | – | | `_canViewEvidence()` · 서버 `_require_ev` |
| 통제 카탈로그 · 증적 점검 4종 · 증적 ZIP · 통제 증적 PDF/CSV | ● | ● | – | – | | 〃 |
| 이행 상태 저장 · 수기 증적 기록/자동/삭제 | ● | ● | – | – | | 〃 (`PUT /controls/status` · `evidence-records*`) |
| 통제 추가/수정/삭제 · NLP 임포트 · Claude 키 · 스냅샷 설정/실행 | ● | – | – | – | | 서버 `can_edit`(= admin) · `_require_catalog_admin`. **화면은 `data.can_edit` 만 본다 — 역할 이름으로 판정하지 않는다** |
| 개인정보 흐름 전체 (읽기 + 확인 · 시드 · 승격 · 리셋 · 기준 · 대조 저장) | ● | ● (**지금은 진입 단추 없음 — B2 · D4**) | – | – | | 서버 `_require_privacy_role` |
| 코드 리뷰 스캔 (요청 · 이력 · CSV · 비교 · 삭제 · 소급 반영) | ● | ● (〃) | – | – | | 서버 `_require_ev` |

- **monitor · auditor 는 `/compliance/soa` · `/controls/*` · `/privacy/*` · `/gaps/*` · `/evidence` 를 한 번도 부르지 않아야 한다**(지금은 `/compliance/soa` 1번 → 403). §10 S2 가 요청 0번을 확인한다.
- 편집 가능 여부는 서버 응답(`can_edit`)과 `_canViewEvidence()` 두 가지뿐이다. 새 판정 함수를 만들지 않는다. `_EVIDENCE_ROLES` 값 · `_canViewEvidence` 이름은 그대로.
- `/auth/me` 실패 → 역할 `'user'` → 증적 탭 4개가 만들어지지 않고 `#soa_card` · `#control_tree_card` 는 `hidden` 그대로(템플릿 기본을 숨김으로 — 6단계 B16 과 같은 이유).
- 감사 로그: 통제 상태 · 카탈로그 · 증적 · 흐름 확인은 서버가 audit-log 에 남긴다. 화면이 요청 본문 · 경로 · 메서드를 바꾸지 않으면 그대로다 — **요청을 합치거나 순서를 바꾸지 않는다.**

---

## 10. 테스트 — **화면 작업보다 먼저 넣는 것부터**

| # | 무엇 | 어디 | 언제 |
|---|---|---|---|
| **T6** | (서버 회귀 고정) ① `build_pdca_payload`: `pass_rate == round(pass / (total − not_checked − not_applicable) × 100, 1)`, `pdca.do == warning + fail + trivy + alert + code_review`, `Σ categories.total == 카탈로그 통제 수` ② `build_tree`: `coverage.review.reviewed + draft == total`, **패키지 카탈로그에서 full 소스가 걸린 초안 통제 0개**(B7) ③ `soa_summary.evidence_wired` 정의 | `tests/test_api_server.py`(기존 `pdca_endpoint_pass_rate` 옆) · `tests/test_control_maturity.py` 또는 새 `tests/test_honest_metrics.py` | **먼저** — 지금 코드로 통과 |
| **S0** | 실서버 시나리오 `scenario_compliance_baseline`(admin, **지금 화면에서 통과**): 탭을 열고 ① 링 글자 == `round(pass/total_checks×100)%` ② KPI 의 미조치 · 기한초과 == API 값 ③ 미조치 표 전체 행 수 == `pending_count` ④ 커버리지 글자에 `lite {pct}%` · `full {pct}%` · `{reviewed}/{total}` 이 API 값 그대로 ⑤ 초안 꼬리표 수 == `status != 'reviewed'` 통제 수(트리를 모두 펼친 뒤). 선택자는 id · `data-status` 처럼 **개편 뒤에도 남는 것**으로 쓰고, 개편 PR 에서 선택자만 고친다 | `scripts/ui_scenarios_check.py` | **먼저** — 숫자가 안 바뀐다는 증거 |
| **H1** | 헤드리스(백엔드 없음): `loadCompliance()` · `loadSoaSummary()` · `loadControlTree()` · `loadEvidenceFreshness()` · `openPrivacyFlow()` · `openCodeReviewScan()` · `openControlCatalog()` 를 역할 `admin` · `auditor` 로 불러 예외 0(실패 경로). `MoriUI` 를 지운 채 한 번 더 | `scripts/dashboard_headless_check.py`(기존 `for expr in (…)` 에 더함 — :121 에 `openControlCatalog` 가 이미 있다) | 먼저 |
| T1 | 조각이 깨끗한지: `_TAB_COMPLIANCE_HTML` 에 hex 0 · `style=` 0 · `\son[a-z]+=` 0, §1-3 "그대로 둔다" id 전부 + 새 id. `evidence_modal` · `pdca_do_modal` 에 `class="ui-modal`. JS 에 `function loadCompliance` · `loadSoaSummary` · `loadControlTree` · `openControlCatalog` · `_applyEvidenceGating` 이 있고 `_metricCard` · `_FRESH_META` · `_CTL_SOURCE_COLOR` · `_ctlStatusBadge` · `mori-ring` 이 없는지 | `tests/test_dashboard_render.py` — `test_compliance_fragment_clean_and_ids_kept` | 단위마다 넓힘 |
| T1b | JS 심사 블록(주석 표지 `// #redesign-georu 9단계` ~ 다음 `// ──` 구획)에 hex 0 · `style="` 0 · `onclick=` 0 · `alert(`/`confirm(`/`prompt(` 0 | 〃 (블록을 정규식으로 잘라 검사) | 단위마다 |
| T2 | 합성 키: `dash.cmp.tab.` ×6 · `dash.cmp.src.` ×4 · `dash.chg.st.` × (`evidence_approval.STATUSES` + `gap_workflow.STATUSES` 를 **import** — 서버가 상태를 더하면 테스트가 먼저 깨진다) · `dash.pf.cat.` ×4 · `dash.report.name.` × `REPORT_TYPES`(import) · `dash.prov.` ×6 | `tests/test_i18n_keys.py` | ③ |
| T3 | 상태표: 새 kind 4개 + `remediation.exception_soon` 이 두 사전에 들어감(자동). 통일 규칙 2줄(§0-7). `ICONS` 에 심사 KPI 가 쓰는 이름이 있는지 | `tests/test_ui_kit.py` | ① 앞 |
| T4 | CSS: `components.css` 에 `.ui-ring` · `.ui-fold` · `.ui-msg` · `.ui-code-wrap`. 미리보기 쪽(`/design/components`)에 도넛 0% · 46% · 100% · 값 없음 견본 | `tests/test_ui_kit.py` | ① 앞 |
| S1 | `scenario_compliance_todo`(admin, 실서버): 탭 6개 · `aria-selected` 1개 · 화살표 키 이동. 미조치 표 정렬 · 쪽 넘김 · `[data-status="remediation:overdue"]` 수 == `overdue_count`(B4). "미조치 합계" 타일 클릭 → `#pdca_do_modal[open]` → Esc. CSV 단추 → 미리보기 열림(**미리보기는 GET** — 내려받기 단추는 누르지 않는다). `#tab_compliance [style]` 0 · `[onclick]` 0. `/compliance/pdca` 요청 1번 | `scripts/ui_scenarios_check.py` | ① |
| S2 | `scenario_compliance_roles`: `_fake_me(role, tabs)`(기존 헬퍼)로 monitor · auditor → 탭 2개(할 일 · 리포트), `#soa_card.hidden`, **`/compliance/soa` · `/controls/` · `/privacy/` · `/gaps/` · `/evidence` 요청 0번**. security → 탭 6개 · `#ctl_admin_bar.hidden` · 수정/삭제 단추 0개 (`page.route('**/controls/tree')` 로 `can_edit:false` 를 돌려줌) · 상태 폼은 보임. admin → 수정/삭제 단추 보임 | 〃 | ① · ② |
| S3 | `scenario_compliance_catalog`(admin, **쓰기는 모두 `page.route` 로 가로채 200 을 돌려준다 — 서버에 닿지 않게**): 도메인 펼침 → 행 클릭 → 상세 `aria-expanded=true` → 상태 `<select>` 바꾸고 저장 → `PUT /controls/status/…` 1번 · 본문 5필드 · 행에 `control:` 배지 · **`/controls/tree` 를 다시 받지 않음**. [증적 누적 보기] → `#evidence_modal[open]` → 가짜 레코드(제목에 `<img onerror>` · 참조 `javascript:alert(1)`)가 글자로만 보이고 `a[href^="javascript"]` 0개(B10) → [삭제] → 확인 모달(`.ui-modal.danger`) → 취소 시 요청 0. 통제 [삭제] 도 같음. `window.alert/confirm/prompt` 호출 0(5단계 `_acc_native_calls` 재사용) | 〃 | ② |
| S4 | `scenario_compliance_evidence`(가짜 응답): 신선도 5상태 행 → 배지 `data-status="freshness:…"` 5종. 감사 표본은 **세그먼트만 눌러서는 POST 0번**, [표본 뽑기] 뒤 1번이고 본문이 `high_cap:20 · sample_rate:0.1 · order_field:'id' · risk_field:'risk'`(C11). Gap 3구획 · 월별 변경 달 바꿈 → `?month=` | 〃 | ② |
| S5 | `scenario_compliance_privacy_scan`(가짜 응답): 흐름표 2행(confirmed · pending) → 배지 · [확인] → `POST …/review` 본문 `{action:'confirm'}`(가로챔). 하위 탭 6개를 오가도 흐름표가 남음. [리셋] → 위험 확인 → 취소 시 요청 0. 스캔 이력: 같은 `input_signature` · 다른 findings 2건 → `scan:varies` 배지 1개 + "이전 1회" 접이(C12). `env.repo = "a'b\"><img src=x onerror=…>"` → 글자로만 보이고 [변경 비교] 가 그 repo 로 `scan-diff?repo=` 를 정확히 부름(B10). 토큰 칸 `type=password`, 요청 성공 뒤 값이 빔 | 〃 | ③ |
| S6 | 영어: `lang=en` 으로 탭 6개를 돌며 `.ui-kpi .k` · `th` · `.ui-badge` · `[role=tab]` · `.ui-btn` · `summary` · `label` 에 한글 0자(통제 제목 · 도메인 같은 **데이터 값**은 뺀다 — ISMS-P 카탈로그는 `title_en` 이 있으면 영어, 섹션 이름은 한국어 그대로일 수 있음 → 선택자에서 뺀다) | 〃 (`scenario_step4_english` 방식) | ③ |
| — | i18n parity · tt 키 존재 · EN 값에 한글 없음 · 중복 키 없음 · 팔레트 · `tests/test_privacy_data_flow.py` · `test_soa.py` · `test_evidence_freshness.py` · `test_catalog_edits.py` — 자동 · 서버 테스트는 **고치지 않고 통과해야** 한다 | | 늘 |

`tests/test_dashboard_render.py:79` 의 `data-i18n` ≥ 200: 조각의 `data-i18n` 이 36 → 약 25 로 줄어도 넉넉하다(구현 뒤 한 번 확인).

---

## 11. 위험 (중요한 순서)

| # | 위험 | 대응 |
|---|---|---|
| R1 | **숫자가 조용히 바뀐다.** 준비율 · 커버리지 · 미조치는 심사에서 그대로 인용된다 | T6 · S0 를 먼저 넣는다. §0-5 표의 계산을 PR 설명에 붙이고 리뷰어가 줄마다 확인. D1 은 **숫자를 바꾸지 않는 안**이다. 바뀌는 글자(B5 "통제 26개" → "점검 26건", D2 머리 표기)는 컨펌 화면에 전후를 나란히 |
| R2 | **`_refreshControlDetail` · `openControlCatalog` 처럼 마크업에 기댄 코드**(B12, `card.closest('details')`)가 조용히 멈춘다 | S3 가 "기록 뒤 건수 갱신" 을, H1 이 `openControlCatalog()` 를 확인. `grep -n "onclick\*=\|closest('details')" js/dashboard.js` 로 남은 곳 0 |
| R3 | **쓰기 동작이 13종 이상**(상태 · 증적 · 카탈로그 · NLP · 키 · 스냅샷 · 흐름 확인 · 시드 · 승격 · 리셋 · 기준 · 대조 · 스캔 요청 · 삭제 · 소급). 본문 필드 하나만 빠져도 증적이 틀어진다 | 요청 본문 · 경로 · 메서드를 **옮겨 적기만** 한다. S3 ~ S5 가 가로챈 요청의 본문을 필드까지 비교. 실서버에 쓰는 시나리오는 만들지 않는다 |
| R4 | 권한이 새는 것(D4) — security 에게 새 화면이 보이고, admin 전용 단추가 따라 나올 수 있다 | 판정은 `can_edit` 과 `_canViewEvidence()` 둘뿐(§9). S2 가 security 화면의 수정/삭제 · 관리 바 0개를 확인. 서버는 원래 막는다(이중) |
| R5 | 8단계와 같은 파일 · 같은 모달(§0-9). `openCsvPreview` 서명이 바뀌면 심사 6곳이 깨진다 | 8단계 명세에 계약 한 줄("서명 유지 + 선택 인자 `pdfUrl`")을 넣어 달라고 알린다. 9단계는 8단계가 합쳐진 뒤 시작. `_locImpl` · `openPdcaDoModal` 소유를 서로 확인 |
| R6 | 데모에 흐름표 · 스캔 · 신선도 · Gap 데이터가 **0건**이라 성공 경로를 눈으로 못 본다 | 가짜 응답 시나리오(S4 · S5)가 맡는다. 컨펌 캡처도 같은 가짜 응답으로 찍는다고 밝힌다 |
| R7 | 인라인 처리기 57개 → 위임. 다시 그릴 때마다 리스너를 또 붙이면 저장이 두 번 나간다(쓰기라 위험) | 리스너는 블록에서 **한 번만**(컨테이너에). S3 가 `PUT` 1번을 센다 |
| R8 | 트리를 다시 받지 않게 바꾸면(§3-2) 다른 사람이 고친 상태가 안 보인다 | 탭을 다시 열 때 · [새로고침] 단추(카탈로그 머리에 `action_refresh` 하나 추가)로 받는다. 저장 실패 시에는 캐시를 고치지 않는다 |
| R9 | `<select>` 옵션 value(한국어 `이행` …)를 번역 글자로 바꾸면 서버 저장값이 바뀐다 | value 는 원문, 글자만 `statusLabel`. S3 가 본문 `status` 가 한국어 원문인지 확인 |
| R10 | 도움말 `data-i18n-html` 값에서 `style` 을 빼다가 ko · en · JS 폴백 세 곳이 어긋난다 | `test_i18n_parity` 가 키 존재는 본다. 값은 T1b 의 "JS 블록 hex 0" 과 `test_georu_palette`(i18n.py 포함 여부 확인)로 잡는다 |
| R11 | 전역 `button` 규칙 · `.card h2` 여백 · `<details class="card">` 중첩 카드가 사라지며 여백이 달라진다 | 6단계 §0-6 그대로. 테마 4색 × 6탭을 눈으로 |
| R12 | 탭 구조(D3)로 `Ctrl+F` 한 번에 찾던 내용이 숨는다 · 딥링크가 없다 | 고른 탭을 `sessionStorage` 에. 주소 해시(`#compliance:catalog`)는 `_gotoTab` 이 `tab:sub` 꼴을 이미 지원하므로 `switchTab` 뒤 `_cmpSwitch(sub)` 한 줄을 더한다(홈 "증적 공백" CTA 가 `compliance` 로 온다 — 그대로 `todo`) |
| R13 | `MoriUI.table` 의 기본 정렬 · 10행 쪽 넘김이 "기한 초과가 위" 인 서버 순서를 흐트러뜨릴 수 있다 | 정렬 키를 주지 않으면 서버 순서 그대로(§2-3). S1 이 첫 행 == API 첫 행을 확인 |

---

## 12. 작업 순서 — 3 단위 × 구현자 2명

단위는 **차례로**(① → ② → ③) 합친다. 단위 안에서 A · B 는 **파일 · 함수가 겹치지 않는다**: A = dashboard.js 밖의 파일 전부 + 자기 함수, B = dashboard.js 의 지정 함수만. 단위마다 ✋ 컨펌.

### 단위 0 (A 혼자, 화면 변화 없음) — 안전망 · 부품

`kit`(kind 4 + 1줄) · `ui-kit.js`(`ring` · `code`) · `components.css` §6-2 · 미리보기 쪽 견본 · **T3 · T4 · T6 · S0 · H1**. → ✋ 미리보기 쪽에서 도넛 · 접이 · 새 배지 컨펌.

### 단위 ① — 히어로 · KPI · 점검 표 · SoA · 탭 틀

| | **A** | **B** |
|---|---|---|
| 파일 | `tpl/screens/compliance.py` 전체(§1-2 — ② · ③ 패널은 빈 자리만) · `tpl/dashboard.py` 의 `pdca_do_modal` · `css/dashboard.css` §6-3 · `i18n.py`(① 키) · T1 · S1 · S2(탭 · SoA 부분) | (dashboard.js 만) |
| dashboard.js | `loadSoaSummary` · `openPdcaDoModal`/`closePdcaDoModal` · `openControlCatalog` · `_applyEvidenceGating` 의 한 줄 | 블록 머리(§1-4 위임 리스너 · §1-5 헬퍼 · `_cmpInitTabs` · `_cmpSwitch`) · `loadCompliance` → `_renderCmp{Hero,Kpis,Pending,Status,Cycle,Categories,Error}` · `_pendCols` · `_metricCard` 삭제 · `onLangChange` 의 compliance 분기 한 줄 |
| 같이 합칠 것 | 템플릿의 인라인 처리기가 사라지는 순간 B 의 위임 리스너가 있어야 한다. **② · ③ 의 기존 함수는 이 단위에서 옛 마크업 그대로 새 패널 자리(`#cmp_privacy` · `#cmp_scan` · 보조 상자)에 그려지게만 연결한다**(`#ctl_nlp` → 임시로 `#cmp_scan`/`#cmp_privacy` 를 가리키는 2줄) — 화면이 반쯤 깨진 채로 합쳐지지 않게 |

### 단위 ② — 통제 카탈로그 · 수기 증적 · 증적 점검

| | **A** | **B** |
|---|---|---|
| 파일 | `tpl/dashboard.py` 의 `evidence_modal` · `ctl_edit_modal`(틀만) · `i18n.py`(② 키 + 도움말 값 수정) · S3 · S4 · T1 넓힘 | (dashboard.js 만) |
| dashboard.js | 증적 점검: `loadEvidenceFreshness` · `_samplePopulation` · `loadAuditSample` · `downloadAuditSampleZip` · `loadGapDeadlines` · `loadChangeReport` · `_FRESH_META` 삭제 · 수기 증적: `_evRecordsHtml` → `_evRecordsInto` · `openEvidenceModal` · `addEvidenceRecord` · `autoEvidence` · `deleteEvidenceRecord` · `_evSummary` · `_toggleEvMore`/`_toggleBody` 삭제 | 트리: `loadControlTree` · `_renderControlTree` · `_ctlRowsHtml` · `toggleControlDetail` · `_ctlStatusForm` · `saveControlStatus` · `deleteControl` · `_refreshControlDetail` · `_ctlDetailCache` · `_CTL_*` · `_ctlStatusBadge` · `_locImpl`/`_IMPL_EN` 삭제 · `onLangChange` 끝의 트리 한 줄 |
| 계약 | A 가 B 에게: `_evRecordsInto(el, id, records)` · 모달 `dataset.ctl`. B 가 A 에게: `_refreshControlDetail(id)` · `_ctlDetailCache` · 행 선택자 `.cmp-ctl[data-ctl]` |

### 단위 ③ — 관리 도구 · 개인정보 · 스캔 · 리포트 · 정리

| | **A** | **B** |
|---|---|---|
| 파일 | `i18n.py`(③ 키 · §5-3 삭제) · `tests/test_i18n_keys.py`(T2) · S5 · S6 · T1b · `css/dashboard.css` 삭제분(§6-3) | (dashboard.js 만) |
| dashboard.js | 개인정보 15개: `openPrivacyFlow` ~ `savePiiCriteria`(`loadPrivacyFlow` · `reviewFlow` · `loadProcessingTasks` · `loadExternalRecipients` · `renderPolicyDiff` · `loadPolicyCompare` · `savePolicyCompare` · `loadIsms3xPackage` · `seedPrivacyFlow` · `promotePrivacyFlow` · `resetPrivacyFlow` · `togglePiiCriteria` · `saveFlowOpts` · `savePiiCriteria`) · 리포트: `loadReportCards` · `openReportPreview` · `_parseSimpleCsv` · `closeReportPreview` | 관리 도구: `openControlEditor` · `saveControlEdit` · `openNlpImport` · `runNlpImport` · `loadClaudeKeyStatus` · `openClaudeKey` · `saveClaudeKey` · `loadSnapshotConfig` · `saveSnapshotConfig` · `runBulkSnapshot` · 스캔: `openCodeReviewScan` · `runCodeReviewScan` · `showCodeReviewTemplate` · `showFullscanWorkflow` · `loadRecentCodeReviewScans` · `deleteCodeReviewScan` · `backfillCodeReviewEvidence` · `provenanceBadges` · `showScanDiff` |
| 마지막 (둘 다) | `window.*` 노출 정리 · 죽은 코드(§8) · `#ctl_editor`/`#ctl_nlp` 참조 0 확인 · 8단계에 "`showScanDiff` 복원 줄 삭제 가능" 알림 |

✋ 최종 컨펌에서 보일 것: D1 ~ D9 적용 결과, 숫자 전후 표(R1), 역할 4종(admin · security · monitor · auditor) 화면, 가짜 응답으로 찍은 개인정보 · 스캔 화면.

합치기 전 확인(단위마다): `bash scripts/check.sh` · `python -m unittest tests.test_dashboard_render tests.test_ui_kit tests.test_i18n_keys tests.test_i18n_parity tests.test_georu_palette tests.test_api_server tests.test_soa tests.test_privacy_data_flow tests.test_evidence_freshness tests.test_catalog_edits` · 헤드리스 2종 · `scripts/ui_scenarios_check.py`.

### 부록 — 작성 시점 공용 부품 서명 (구현 직전에 다시 확인)

`js/ui-kit.js`(283줄, 마지막 확인 때도 같음) `window.MoriUI` = `esc · t(key, fallback, vars) · icon(name, cls) · statusMeta · statusLabel(kind, value) · statusBadge(kind, value, {small, label, title}) · chip(text, {label}) · kpi({label, value, unit, sub, tone, icon, attrs, progress}) · kpis(list) · stepper(steps, {label}) · progress(pct, {label, tone, small}) · empty(text) · loading(lines) · alert(tone, body, {title, html}) · errorInto(container, message, retry) · table(container, columns[{key, label, labelKey, render, value, num, sortable, cls}], {rows, pageSize, sizes, empty, onRowClick, caption}) → {setRows(rows, keepPage, o), setPage, setColumns(cols, o)} · modal({title, body, size, danger, actions, dismissible}) → Promise · confirm({title, body, html, danger, okLabel, cancelLabel}) → Promise<boolean> · backdropClose`. **`ring` · `code` 는 아직 없다**(단위 0 이 더한다). `statusBadge` 는 `data-status="kind:value"` 를 붙인다(시나리오가 이것으로 센다). `kpi` 는 `attrs` 가 있으면 `<button>`.
`kit` STATUS kind(마지막 확인 시점 **21개** — 명세를 쓰는 동안 7단계가 5개를 더했다): `triage · incident · risk · control · freshness · check · host · account · severity · remediation · coverage · auth · access · approval · collector · signup · connector · posture · readiness · service · tab_override`. **`readiness` 는 이미 있는 kind 다**(코드 스캔 붙이기 · 실전 전환의 준비 여부 `ready`/`not_ready`) — 심사 준비율과 무관하므로 준비율 표시에 쓰지 않는다. §0-7 의 새 kind 이름 `catalog · flowreview · scan · apikey` 는 겹치지 않는다(구현 직전에 한 번 더 grep). `UI_TEXT` 에 `ui.step.*` · `ui.pager.*` · `ui.empty` · `ui.loading` · `ui.error` · `ui.retry` · `ui.close` · `ui.cancel` · `ui.confirm`. `ICONS` 에 `nav_external` · `status_clock` · `status_activity` · `data_checklist` · `action_check` · `action_refresh` · `nav_chevron-right` 있음.
`components.css`(283줄): `.ui-badge · .ui-chip · .ui-kpis(.sm) · .ui-kpi · .ui-table(-wrap) · .ui-pager · .ui-empty · .ui-skeleton · .ui-alert · .ui-btn(.primary .danger .ghost .sm .danger-text) · .ui-toolbar · .ui-modal(.lg .danger, .m-head .m-body .m-foot .m-section .m-cols .field .hint .check) · .ui-desc · .ui-timeline · .ui-suggest · .ui-tabs · .ui-prose · .ui-code · .ui-chips · .ui-sr-only · .ui-stepper · .ui-progress · .ui-seg · .ui-checks · .ui-check`. 홈 블록(dashboard.js 약 :363-384): `_canOpenTab(tab)` · `_gotoTab('tab:sub')` · `_gotoAttr(spec)` · `[data-goto]` 위임.
