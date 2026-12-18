# georu 개편 8단계 구현 명세 — 자산 현황 (`tab_assets`)

> 작성 2026-11-29 · 브랜치 `feature/design-system` · 상위: [redesign-georu-plan.md](redesign-georu-plan.md) "다음 계획" #8, [redesign-georu-pages.md](redesign-georu-pages.md) §2-4 · §6 · §7 · §8
> 형식 기준: [redesign-georu-step4-spec.md](redesign-georu-step4-spec.md) · [redesign-georu-step6-spec.md](redesign-georu-step6-spec.md)
> 줄 번호는 **작성 시점 작업 트리**(dashboard.js 5,586줄 · `tpl/dashboard.py` 542줄) 기준이다. 6단계가 막 합쳐졌고 다른 작업이 같은 파일을 고치고 있다. **함수 이름으로 다시 찾을 것.**
> 경로 줄임: `js/` = `src/mori_soc/api/static/js/`, `css/` = `…/static/css/`, `tpl/` = `src/mori_soc/api/templates/`, `kit` = `src/mori_soc/api/_ui_kit.py`.
> 기준 패턴: 알림 분류("2단계") · 인시던트("3단계", 정적 `<dialog class="ui-modal">`) · 가이드("4단계") · 계정("5단계", 하위 탭 + KPI 거르기 + data- 위임 + `MoriUI.confirm`) · 홈("6단계", `data-goto` · `_canOpenTab`).
> 실측: `http://localhost:18000` 데모, admin 로그인, **GET 만** 호출. 데모 서버는 6단계 이전 빌드를 서빙하고 있었다(HTML 에 `#fleet_total` 이 있음) — 화면 동작은 작업 트리 코드로 확인했다. 다른 역할은 코드로 확인했다(로그인하지 않음).

---

## 0. 먼저 알아야 할 것

### 0-1. 범위

| 넣는 것 | 넣지 않는 것 |
|---|---|
| `tpl/screens/assets.py` 조각 전체 | `profile_modal`(셸 · 계정 메뉴 — "내 서버" 빈 상태가 `openProfileModal()` 을 부르기만 한다) |
| `tpl/dashboard.py` 의 자산 모달 8개(§0-3) + `report_preview_modal`(CSV 미리보기, 여러 탭이 같이 씀) | `pdca_do_modal` · `openPdcaDoModal`(약 :2090 — 자산 블록 안에 있지만 심사 준비가 부른다, 9단계). **이번에는 `<dialog>` 껍데기로만 바꾸지 않는다** — §6-5 의 쌓임 규칙만 지킨다 |
| dashboard.js "── Asset Collection Board"(약 :1563) ~ `onDemandRefresh`(약 :2783), `_myServersVulnBanner`(약 :417), CSV 미리보기 · 가져오기 · `showScanDiff`(약 :5159-5350) | `_computeMyVulnSummary`(6단계 홈 소유 — 계산 그대로 쓴다), `_loadHostPrivReq` · `requestAccApproval`(5단계에서 이미 옮김), `openReportPreview` 의 리포트 카드 쪽(9단계 — 단 본문 그리기는 §7-1 에서 한 함수로 합친다) |
| `_pgApply` 를 자산에서 쓰는 4곳 제거 | `_pgApply` 자체 삭제(심사 준비 미조치 표 약 :3046 이 아직 쓴다 → 9단계) |
| 상태표 kind 1개 더하기, 자산 전용 CSS, i18n, 헤드리스 시나리오 | 서버 계산식 · 응답 모양 · 권한 규칙 (바꾸지 않는다) |

### 0-2. 지금 구조 한눈에

| 블록 | 템플릿(assets.py 줄) | 그리는 함수 (dashboard.js 약 줄) | API | 누가 보나 |
|---|---|---|---|---|
| 하위 탭 `.asset-sub-nav` — `#asset_tab_{fleet,zabbix,trivy,mine}` | :9-14 | `switchAssetTab` :1566 (`currentAssetTab`) | — | 자산 탭을 여는 모든 역할 |
| PC `#assets_fleet_section` — 버튼 3 · 검색 바 · `#fleet_table` | :17-37 | `renderAssetTable('fleet')` :1834 · `_ASSET_TABLE_CFG` :1817 · `filterAssetTable` :2686 · `_populateTeams` :2662 · `_updateSearchCount` :2672 | `GET /assets` | 모두 |
| 서버 `#assets_zabbix_section` — 같은 구성 + 분류 선택 | :40-61 | 〃 + `_populateZabbixCategories` :2653 | 〃 | 모두 |
| 취약점 `#assets_trivy_section` › 위험성 매트릭스 카드 `#risk_matrix_card` + `#risk_matrix_modal` | :66-87 | `loadRiskMatrix` :2212 · `renderRiskMatrix` :2326 · `loadRiskDoa` :2230 · `_renderDoaCtl` :2241 · `saveRiskDoa` :2262 · `openRiskMatrixModal` :2282 | `GET /vulnerabilities/risk-summary?source=trivy` · `GET/PUT /settings/risk` | **admin · security** (`_applyRiskGating` 약 :3466). DoA 저장은 admin 만 |
| 〃 › 취약점 표 `#trivy_table` + 검색 바 | :88-104 | `renderTrivyTable` :1862 · `_hostRiskScore` :1804 · `_levelForScore` :2324 · `_riskBadge` :2203 | `GET /assets` (`trivy.rows`) | 모두 |
| 내 서버 `#assets_mine_section` — 묶음 기준 `#mine_group_by` · `#mine_table` | :108-127 | `renderMyServers` :1579 · `_mineRow` :1630 · `_renderMineTables` :1646 · `_myServersVulnBanner` :417 | (캐시) | 모두 |
| 상태 줄 `#assets_status` | :128 | `loadAssets` :2609 · `onDemandRefresh` :2756 | `POST /assets/refresh` | 모두 |
| 내보내기 · 가져오기 | 버튼 | `downloadAssetsCSV` :2726 → `openCsvPreview` :5182 · `importAssetOwnersCsv` :5301 → `openCsvImport` :5262 | `GET /assets?format=csv&source=` · `POST /assets/owners/import` · `GET /assets/owners/import-template.csv` | 가져오기는 서버가 admin · security 만 허용(버튼은 모두에게 보임 → B9) |

부르는 순서: `switchTab('assets')` → `loadAssets()` → `/assets` 한 번 → `_assetCache{fleet,zabbix,trivy}` → 표 3개 → `loadRiskDoa()` + `loadRiskMatrix()`(**역할과 상관없이** 둘 다 부름) → 내 서버(열려 있을 때). 언어 전환(`window.onLangChange` 약 :150)은 `loadAssets()` 를 통째로 다시 부른다. `switchAssetTab('trivy')` 는 `loadRiskMatrix()` 를 또 부른다.

전역 상태(이름 유지): `currentAssetTab` · `_assetCache` · `_trivyFiltered` · `_riskSummary`(+`.map`, **6단계 홈 히어로도 채운다** 약 :441) · `_riskDoa` · `_riskModalVulnId` · `_currentVulnListHostId` · `_vulnBulkIds` · `_vulnActionId` · `_vulnActionMode` · `_vulnActionHostId` · `_planHostId`.

### 0-3. 모달 목록 (12개 — 계획의 "9개"보다 많다)

| # | id | 어디 | 크기 | 여는 함수 → 여는 곳 | 안에서 여는 것 | z | 쓰기 |
|---|---|---|---|---|---|---|---|
| M1 | `risk_matrix_modal` | assets.py :79 | 1080 | `openRiskMatrixModal` ← 카드 더블클릭 · [매트릭스 열기] | M8 (칸 · 등급 칩) | 9998 | — |
| M2 | `plan_modal` | dashboard.py :177 | 500 | `openPlanModal` ← **부르는 곳 없음**(B5) | — | 9999 | `PUT /assets/plans/{host_id}` |
| M3 | `owner_modal` | :231 | 440 | `openOwnerModal` ← 호스트 상세의 [수정] | — | 9999 | `POST /assets/owners` |
| M4 | `vuln_list_modal` | :275 | 980 | `openVulnListModal` ← 취약점 표 행 더블클릭 · [n건] · 홈 히어로 "내 서버" 표(약 :494) | M6 · M7 | 9998 | — |
| M5 | `vuln_plans_notice_modal` | :287 | 480 | `showVulnPlansNotice` · `showVulnExceptionsNotice` ← **부르는 곳 없음**(B5) | M4 | 9998 | — |
| M6 | `vuln_action_modal` | :330 | 520 | `openVulnActionModal(id,'plan'\|'exception')` · `openVulnBulkAction(mode)` ← M4 | `confirm()` (예외 해제) | 9999 | `PUT /vulnerabilities/{id}/plan` · `…/exception` · `DELETE …/exception` (일괄은 건마다 차례로) |
| M7 | `risk_modal` | :375 | 560 | `openRiskModal` ← M4 [평가] · M8 [평가] · 홈 히어로 위험 TOP(약 :469) | — | 9999 | `PUT /vulnerabilities/{id}/risk` |
| M8 | `risk_bucket_modal` | :430 | 660 | `openRiskLevelModal` · `openRiskCellModal` ← M1 · 홈 히어로 등급 칩(약 :385) | M7 (자기를 닫고 연다) | 9998 | — |
| M9 | `host_detail_modal` | :441 | 640 | `openHostDetail` ← PC · 서버 · 내 서버 표 행 더블클릭 | M3 · 승인 요청(`MoriUI.modal`, 5단계) | 9998 | (승인 요청만) |
| M10 | `report_preview_modal` | :314 | 1080 | `openCsvPreview` ← 자산 CSV · 계정 CSV(약 :390) · IP CSV · 인시던트 CSV · PDCA 미조치 CSV, `openReportPreview` ← 심사 준비 리포트 카드 | — | 9998 | — (GET 만) |
| M11 | `csv_import_modal` | JS 가 만듦 `_ensureCsvImportModal` :5229 | 640 | `openCsvImport` ← [CSV 가져오기], **`showScanDiff`(심사 준비)가 같은 상자를 빌려 씀** | — | 9998 | `POST /assets/owners/import` |
| M12 | `pdca_do_modal` | :302 | 1080 | `openPdcaDoModal` ← 심사 준비(약 :2911) | M10 | 9998 | — (범위 밖) |

전부 `div.modal-overlay`(`css/dashboard.css` 약 :233, `display:none` ↔ `style.display='flex'`)다. **Esc 로 닫히지 않고, 바깥을 눌러도 닫히지 않고, 초점이 갇히지 않고, `role="dialog"` 가 없다.** 닫는 방법은 `×` 와 [취소] 뿐이다.

### 0-4. 실측 응답 (데모, admin)

| API | 필드 (실제 값) |
|---|---|
| `GET /assets` | `generated_at` · `fleet{hosts[3], total:3, online:2, offline:1}` · `zabbix{hosts[7], total:7, online:7, offline:0}` · `trivy{rows[5], total_vulns:6, critical:2, high:2, affected_hosts:5}` |
| 〃 `fleet.hosts[]` | `host_id · hostname · asset_type:"PC" · platform · primary_ip · status · risk_score(1~9 위험 매트릭스 최댓값 · 열린 취약점 없으면 0 · 위험 열람 권한 없으면 null) · risk_level · last_seen_at · query_result_count · owner · team · exception_until · exception_reason · action_plan · action_target_date` — **`importance` · `category` 없음** |
| 〃 `zabbix.hosts[]` | 위 + `category · importance("상"\|"중"\|없음) · isms_control · iso27001_control · latest_metric · latest_value · observation_count` (`query_result_count` 없음) |
| 〃 `trivy.rows[]` | `host_id · hostname · critical · high · medium · low · info · total · latest_cve · latest_detected_at · action_plan · action_target_date · action_updated_by · exception_until · vuln_plans_count · vuln_exceptions_count · has_vuln_plans · has_vuln_exceptions · vulns[]` — **`owner` · `team` · `importance` 없음** |
| 〃 `vulns[]` | `vuln_id · cve · severity("critical"\|"high"\|"medium"…) · package_name · installed_version · fixed_version · detected_at · plan_text · plan_target_date · plan_updated_by · exception_until · exception_reason · exception_updated_by · action_updated_at` |
| `GET /assets?format=csv&source=fleet\|zabbix` | 한국어 머리 CSV (`호스트ID,호스트명,…,담당자,팀`). `source=trivy` 도 서버가 받지만 화면은 쓰지 않고 브라우저에서 만든다 |
| `GET /vulnerabilities/risk-summary?source=trivy` (역할 제한 없음) | `matrix[3][3]`(행 = 영향도 상→하, 열 = 발생가능성 하→상) `[[0,0,4],[0,0,2],[0,0,0]]` · `by_level{매우높음:4, 높음:2, 중간:0, 낮음:0}` · `items[6]{vuln_id, cve, hostname, source, severity, impact, likelihood, score, level, treatment, assessed:false, doa_accept:false}` · `total:6` · `assessed:0` · `doa:4` · `accepted:0` |
| `GET /settings/risk` (로그인만) | `{doa:4, default:4, min:1, max:9}` |
| `GET /vulnerabilities/{id}/risk` | `vuln_id · impact · likelihood · score · level · treatment · accept_reason · accept_approver · residual_level · review_due · assessed_by · assessed_at · updated_at · suggested:true · suggestion{impact, likelihood, likelihood_base, score, level, level_en, impact_label, likelihood_label, inputs{importance, severity, fixed_available, exception_expired}, provenance{data_source, hostname, host_id, cve, package_name, installed_version, fixed_version, detected_at, importance, importance_source:"owner"\|…, raw_ref}}` · 없는 id 는 404 `{detail, code:"not_found", retryable:false}` |
| `GET /vulnerabilities/{id}/action` | `vuln_id · plan_text · plan_target_date · plan_updated_by · exception_until · exception_reason · exception_updated_by · updated_at` · 없는 id 는 404 |
| `GET /assets/plans/{host_id}` | `host_id · text · target_date · updated_by · updated_at` — **없는 host_id 도 200**(빈 값) |
| `GET /dashboard/host-remediation/{hostname}` | `hostname · total · buckets{exception_expired{count, items[]}, overdue{…}, other{…}}` · `items[]{kind:"vuln"\|"alert", id, label, severity, exception_until, plan_target_date}` · 없는 호스트 404 |
| `GET /accounts/host/{host}` (admin · security — `_require_gov`) | `{host_key, accounts[], count:0, flagged:0}` |
| `GET /accounts/host/{host}/privileged` (로그인만) | `{host_key, privileged[], count:0}` |
| `GET /assets/owners/import-template.csv` | BOM + `hostname,owner,team,email,category,importance,scope_tags` + 예시 1행 |
| `GET /controls/code-review/scan-diff?repo=x` | `{ok:false, reason, count:0}` (스캔 2개 미만) |
| `GET /auth/me` | `role:"admin"` · `allowed_tabs[6]` · `display_name:"시스템관리자"` · `assigned_servers:["web-server-01","db-primary","app-server-01"]` |

실제로 나오는 값: 호스트 상태 `online` 9 · `offline` 1 / 중요도 `상` 5 · `중` 2 · 없음 3(PC 전부) / 분류 5종 / 팀 3종 + 빈 값 6 / 심각도 `critical` · `high` · `medium` / 위험도 `매우높음` · `높음` / 계획 · 예외는 데모에 **0건**(`has_vuln_plans:false` 전부) → 조치 상태 배지 · 안내 문구는 가짜 응답으로 검사해야 한다(§10).

### 0-5. 실측해서 찾은 버그

| # | 버그 | 근거 | 처리 |
|---|---|---|---|
| **B1** 🔴 | **자산 탭이 통째로 그려지지 않는다(작업 트리).** `loadAssets` 가 `document.getElementById('fleet_total').textContent = …` 등 **10개 id**(`fleet_total/online/offline` · `zabbix_total/online/offline` · `trivy_affected_hosts/total_vulns/critical/high`)에 값을 쓰는데, 6단계가 홈 미니 카드를 `fleet_status_body` 등으로 바꾸면서 이 id 가 템플릿에서 사라졌다. 첫 줄에서 `TypeError` → `catch` → 상태 줄에 "오류: Cannot set properties of null…" 만 남고 **표 3개 · 팀/분류 선택 · 위험 매트릭스가 "로딩 중…" 그대로**다. `_assetCache` 는 그 앞에서 채워지므로 "내 서버"와 호스트 상세만 우연히 동작한다. | `loadAssets` 약 :2621-2639, `grep fleet_total src/…/templates` 0건. 헤드리스 검사는 백엔드가 없어 fetch 실패 경로로 빠지므로 못 잡는다 | **8단계를 기다리지 말고 먼저 고친다**(§11 순서 0). 10줄 삭제(홈 미니 카드는 `loadFleetStatus` 가 따로 그린다). 시나리오 S1 이 회귀를 막는다 |
| **B2** | **취약점 표의 "위험점수"가 위험 매트릭스와 다르다.** 표는 브라우저가 `중요도 × (최고 심각도)` 로 다시 계산한다(`_hostRiskScore`). 서버는 수정 버전이 있으면 발생가능성 +1, 예외 만료면 +1, **저장된 평가가 있으면 그 값**을 쓴다. 실측: `vpn-gateway` 표 6점 "높음" ↔ 매트릭스 9점 "매우높음", `web-server-02` 표 4점 "중간" ↔ 매트릭스 6점 "높음". 주석("위험성 평가 매트릭스와 동일 로직")이 틀렸다. 사람이 평가를 저장해도 표 점수는 바뀌지 않는다. | `_hostRiskScore` :1804, `services/risk_assessment.py:114-120`, risk-summary 실측 | 표는 **서버 값**을 쓴다: `_riskSummary.items` 중 그 호스트의 최고 `score`(§4-2). 브라우저 재계산 삭제. 계산식을 바꾸는 것이 아니라 두 벌 중 서버 것 하나만 남기는 것. 숫자가 바뀌므로 **✋ 컨펌 때 알린다** |
| **B3** | **위험도 색이 겹친다.** `RISK_LEVEL_COLORS` 의 `높음` 과 `중간` 이 둘 다 `#9A6700`. 매트릭스 칸 · 칩 · 배지에서 색으로 구분되지 않는다. 심각도 `sevColor` 의 `high`/`medium` 도 같은 색이다. | :2189, :1864, :1974 | 공용 상태표 kind `risk`(매우높음 critical · 높음 danger · 중간 warning · 낮음 success) · `severity` 로 교체. 색 + 아이콘 + 글자 |
| **B4** | **위험 평가를 저장해도 취약점 목록이 갱신되지 않는다.** `saveRiskAssessment` 가 목록을 다시 그릴 때 `_vulnActionHostId` 를 본다. 이 값은 조치 모달(M6)을 열 때만 채워진다. 목록 → [평가] → 저장이면 `null` 이라 건너뛴다. 전에 **다른 호스트**의 조치 모달을 열었다면 **그 호스트의 행으로 목록이 바뀐다.** | :2449-2452 | `_currentVulnListHostId` 를 쓴다(§5-3) |
| **B5** | **쓰이지 않는 모달 2개와 도달할 수 없는 폼.** `renderTrivyTable` 이 `planCell` · `exCell` 을 만들지만 행에 넣지 않는다(HEAD 에서도 같음). 그래서 `openPlanModal` → M2, `showVulnPlansNotice` · `showVulnExceptionsNotice` → M5, `openOwnerModal(…,'trivy',…)`(예외 기한 칸)에 **갈 길이 없다.** 호스트 단위 계획(`action_plan`)은 취약점 목록 위 안내 상자에만 보인다. | :1866-1892, `grep openPlanModal` = 선언과 `window.` 대입뿐 | D2 — 권장: M2 · M5 와 죽은 칸을 **지운다**(서버 API 는 그대로). 호스트 단위 계획을 되살릴지는 따로 정한다 |
| **B6** | **조치 계획 저장(M2)이 실패를 확인하지 않는다.** `await fetch(PUT)` 뒤 `res.ok` 를 보지 않고 닫는다. | :2543-2555 | B5 로 지우면 사라진다. 남기면 M6 과 같은 오류 처리 |
| **B7** | **영어 화면에 한국어가 남는다 / 한국어 화면에 영어가 남는다.** ① 위험 구간 모달 제목이 `· ${level}` 원문(`매우높음`) ② `_pgApply` 의 "이전 · 다음" ③ 호스트 상태 배지가 원문 `online` ④ 취약점 목록 부제 `Critical · High · Medium · Low` ⑤ 검색 바 `Critical > 0` ⑥ CSV 가져오기 `placeholder="hostname,owner,team,…"` 는 괜찮음 ⑦ 내 서버 묶음 키가 `status` 일 때 `online` 원문, `importance` 일 때 `상` ⑧ `_locLevel` · `_locAxis` 가 번역 사전 밖의 JS 표(`_RISK_LV_EN`)를 쓴다 → `kit` 의 `ui.status.risk.*` 와 글자가 다르다("Very High" ↔ "Very high") ⑨ 승인 근거의 `Y` / `N` ⑩ `new Date().toLocaleDateString('ko-KR')` 없음(자산 쪽은 `formatTime` 사용 — 괜찮음). | 왼쪽 위치 | 전부 `tt()` 키 · `U.statusLabel` (§8) |
| **B8** | **서버 status 를 보지 않고 JSON 을 읽는다.** `onDemandRefresh` 는 `res.ok` 를 보지 않아 400/503 이면 `data.status` 가 없어 "수집 오류: undefined" 가 된다. `openPlanModal` · `openVulnActionModal` 은 불러오기 실패를 `catch(()=>{})` 로 삼켜 **빈 폼**을 보인다(저장하면 기존 값을 덮어쓴다). | :2761-2776, :1929-1933, :2175-2183 | `res.ok` 확인 + 서버 `detail`. 불러오기 실패면 폼을 잠그고 `U.alert('danger')` + [저장] 비활성 (§5-2) |
| **B9** | **[CSV 가져오기] 가 모든 역할에게 보인다.** 서버는 admin · security 만 받는다(`routes/assets.py` `owners_import` → `require_admin_or_security`). 다른 역할은 눌러 보고 나서야 403 을 본다. | assets.py :24 · :47 | 버튼만 `_canAssessRisk()`(= admin · security, 같은 목록)일 때 보인다. **서버 규칙은 그대로** |
| **B10** | **권한 없는 요청을 계속 보낸다.** `loadAssets` 가 역할과 상관없이 `loadRiskDoa()` · `loadRiskMatrix()` 를 부른다(카드는 숨겨져 있음). 둘 다 서버가 막지 않아 200 이 오지만, 화면에 쓰지 않는 요청이다. 단 `_riskSummary.map` 은 취약점 목록의 위험등급 열(admin · security 만)과 B2 의 표 점수가 쓴다. | :2642-2643 | `loadRiskDoa` 는 `_canAssessRisk()` 일 때만. `loadRiskMatrix` 는 B2 때문에 모두 부른다(지금도 그렇다 — 요청 수 변화 없음) |
| **B11** | **`/assets` 를 겹쳐 받는다.** 탭 전환 `loadAssets` + 홈 `loadFleetStatus` + 홈 히어로(캐시가 비면, 약 :473) + 인시던트 호스트 찾기(약 :1497). `switchAssetTab('trivy')` 와 `loadAssets` 가 risk-summary 를 연달아 두 번 받는다(`_gotoTab('assets:trivy')` 는 `switchTab` → `switchAssetTab` 순서라 **2번**). | 왼쪽 위치 | `loadRiskMatrix` 에 진행 중 약속 재사용(`_riskLoading`) — 같은 틱의 두 번째 호출은 첫 응답을 기다린다. `/assets` 공유는 이번에 하지 않는다(홈 소유 코드) |
| **B12** | **내보낸 CSV 의 칸이 밀릴 수 있다.** `downloadAssetsCSV('trivy')` 가 `hostname` · `host_id` · `latest_cve` · 날짜 · `action_updated_by` 를 따옴표 없이 잇는다. 쉼표가 든 값이면 열이 밀리고, `=` 로 시작하면 엑셀 수식이 된다. | :2737-2739 | 모든 칸을 `exportIpCsv`(약 :5217)와 같은 `"…""…"` 규칙으로. 수식 접두(`= + - @`)는 앞에 `'` — 서버 CSV 가 어떻게 하는지 확인해 같은 규칙으로 |
| **B13** | **"내 자산" 판정이 취약점에는 반쪽이다.** `_computeMyVulnSummary` 는 `r.owner` 를 보지만 `trivy.rows[]` 에는 `owner` 가 없다 → 담당자 이름으로만 맡은(프로필 `assigned_servers` 에 없는) 서버의 취약점이 "내 서버 취약점 n건"에서 빠진다. PC · 서버 표의 `_isMyAsset` 은 이름도 본다. | 약 :400-407, `/assets` 실측 | 6단계 소유 함수라 **알리기만** 한다. 고친다면 `_ownerForHost(r.hostname)` 로 채워 비교(계산식이 아니라 입력 보정). ✋ |
| **B14** | 호스트 상세의 로컬 계정 줄에 뜻 없는 코드: `a.findings.map(_accFindBadge).join('')\|\|(a.in_directory?'':'')`. 특권 표시는 빨간 `●` 글자 하나(색만으로 전달). | :1750 | 칩 "특권"/"sudo" + `account` 배지 (§5-1) |
| **B15** | `closeHostDetail` 등 닫기 함수는 초점을 되돌리지 않는다. 모달을 연 행 · 버튼으로 초점이 돌아가지 않아 키보드 사용자가 처음부터 다시 간다. | 전부 | 네이티브 `<dialog>` 가 해결(§6) |
| **B17** 🔴 | **호스트 상세에서 담당자만 고쳐도 예외 기한 · 사유가 지워진다.** `openHostDetail` 이 `openOwnerModal(…, '', '', importance)` 로 예외 값을 빈 글자로 넘기고, 저장은 숨긴 줄의 값(`exception_until: ''` · `exception_reason: ''`)도 늘 보낸다. 서버 `_upsert_owner` 는 **키가 없을 때만** 옛 값을 지킨다(`payload.get(k, old)`) → 빈 글자로 덮고 감사 이력에 "값 삭제"가 남는다. | :1709, 저장 리스너 약 :2519-2528, `routes/assets.py:63-76`(코드로 확인 — 쓰기라 실측하지 않음) | 숨긴 줄의 키는 **본문에서 뺀다**(서버가 옛 값을 지킨다). §5-4 · S8 ⑤ |
| **B18** | **자동 분류된 중요도가 "담당자 지정"으로 굳는다.** 모달은 `/assets` 의 `importance`(자동 분류 값일 수 있다 — `db-replica` 는 담당자 대장에 없는데 `상`)를 선택 상자에 넣고, 저장하면 그 값이 재정의로 들어간다. 사용자는 담당자 이름만 고쳤는데 위험 평가 근거가 `importance_source: owner` 로 바뀐다. | `/assets` · `/assets/owners` 실측 대조, `owner_modal_importance` 의 "자동 (기본)" 옵션 | 모달을 열 때 `GET /assets/owners` 의 그 호스트 값(없으면 `''` = 자동)으로 채운다. 또는 값이 바뀌지 않았으면 키를 빼고 보낸다. ✋ |
| **B16** | `saveRiskDoa` 의 성공 글자색(`#1A7F37`)이 실패 뒤에도 남는다(색을 되돌리지 않음). 실패는 색 없이 글자만. | :2272-2277 | `U.alert` 로 (§4-3) |

> 보안 메모(이번 단계에서 **바꾸지 않는다**, 7단계 권한 관리 · 서버 작업으로 넘김): `POST /assets/owners` · `PUT /assets/plans/{id}` · `PUT/DELETE /vulnerabilities/{id}/plan|exception` · `PUT /vulnerabilities/{id}/risk` · `POST /assets/refresh` 는 **서버에 역할 검사가 없다**(로그인만). 위험 평가 [평가] 버튼은 화면에서만 admin · security 로 가린다. pages 문서 §2-4 의 "담당자 수정은 admin · security" 는 가져오기(`/assets/owners/import`)에만 맞다.

### 0-6. 지킬 것 — 정직한 지표 · 권한

- **계산식을 바꾸지 않는다.** `_computeMyVulnSummary`(조치 = 계획 + 예외, 건수 상한 = 전체, 대상 없음 = 6단계 규칙), `_levelForScore`(≥9 매우높음 · ≥5 높음 · ≥3 중간 — 서버 `RISK_LEVELS` 와 같은 결과), 검색 바의 걸러내기 조건, `_isMyAsset`. B2 만 "브라우저 재계산 → 서버 값"으로 바뀐다.
- **자동 제안과 사람 평가를 구분해 보인다.** `assessed:false` 는 "자동 제안" 칩, 머리에 "평가 완료 {a} / {t}". 6단계 홈 히어로(B15)와 같은 규칙.
- **새 숫자를 만들지 않는다.** KPI 는 서버가 준 `total` · `online` · `offline` · `affected_hosts` · `total_vulns` · `critical` · `high` 만. pages 문서 배치안의 "조치율 ◔"는 서버 값이 없어 **넣지 않는다**(D5).
- 0 이나 빈 값을 초록으로 칠하지 않는다. 톤은 0 보다 클 때만(6단계 `loadFleetStatus` 와 같게).
- **역할(§9 표)은 그대로.** 게이팅 함수 이름(`_canAssessRisk` · `_applyRiskGating` · `_canViewAccounts`)과 역할 목록을 바꾸지 않는다. 화면은 권한을 새로 판단하지 않는다 — B9 처럼 "서버가 막는 것을 미리 안 보이게" 하는 것만 한다.
- 증적이 되는 값(작성자 · 평가자 · 변경 이력)은 서버가 정한다. 화면이 `'운영자'`(`dash.dyn.operator`)를 넣어 보내는 지금 동작은 유지하되(서버는 `unknown` 이 아니면 그 값을 감사 이력에 쓴다), 비우면 로그인 사용자가 되도록 **빈 값으로 보내는 것**을 D6 으로 묻는다.

### 0-7. 공용 부품을 쓸 때의 함정

- `MoriUI.table` 의 `onRowClick` 은 **행 안 어디를 눌러도** 돈다(안의 링크 · 버튼 클릭도 `tr` 까지 올라온다). → **눌러지는 행 안에는 링크 · 버튼을 두지 않는다.** PC · 서버 표의 Fleet/Zabbix 링크는 호스트 상세(이미 `_hostDeepLinks` 가 있음)로만, 취약점 표의 [n건] 버튼은 숫자 글자로. 체크박스 · 버튼이 있는 취약점 목록 표는 `onRowClick` 을 쓰지 않고 `data-` 위임으로 받는다.
- `MoriUI.table` 은 다시 그릴 때 `innerHTML` 을 갈아 끼운다 → **체크박스 선택이 쪽 넘김 · 정렬 때 사라진다.** 일괄 선택은 DOM 이 아니라 `Set`(`_vulnSel`)에 둔다(§5-2). 지금 `_pgApply` 는 행을 숨기기만 해서 다른 쪽의 체크도 `:checked` 로 잡혔다 — 그 동작(쪽을 넘겨도 선택 유지)을 `Set` 으로 지킨다.
- 표 머리는 `label: tt('키','한국어')`(리터럴 — `tests/test_i18n_parity.py` 의 `_TT` 정규식). 합성 키는 `tests/test_i18n_keys.py` 에 검사를 더한다.
- 표 핸들은 계정 탭의 `_accTable` 처럼 재사용한다(`_assetGrids[name]` — 언어 전환 · 걸러내기 때 쪽 · 정렬 유지). 걸러내기는 `setRows(rows)`(1쪽으로), 자동 새로고침은 `setRows(rows, true)`.
- 정적 `<dialog>` 에 `showModal()` 을 **열린 채 또** 부르면 `InvalidStateError` 다. 지금 저장 뒤 `openVulnListModal(hostId)` 를 다시 부른다 → 여는 함수는 모두 `if (!el.open) el.showModal()` 을 거친다(§6-2 `_dlgOpen`).
- 최상위 층(top layer)의 `<dialog>` 는 `z-index` 와 상관없이 `div.modal-overlay` **위**에 뜬다. → **`<dialog>` 안에서 `div` 오버레이를 열면 가려져 보이지 않는다.** 옮기는 순서는 §6-5.
- `.ui-btn` 은 `display:inline-flex` 라 `hidden` 속성이 먹지 않는다 → `.hidden` 클래스.
- `css/dashboard.css` 약 :57 의 전역 `button{…}` 규칙이 새 버튼에 걸린다 → 새 단추는 `.ui-btn` 을 쓰거나 `all: unset` 으로 시작한다(매트릭스 칸 §4-3).
- 헤드리스 검사(`scripts/dashboard_headless_check.py`)에는 백엔드가 없다 → 모든 로더에 `if (!window.MoriUI)` 대체 경로와 fetch 실패 경로.
- `MoriUI.statusBadge(kind, value, {label})` 의 `label` 은 escape 된다 — HTML 을 넣지 않는다. 점수는 `label: \`${score}${tt('dash.risk.pt','점')} · ${U.statusLabel('risk', level)}\`` 처럼 글자로.

### 0-8. 상태표(`kit` STATUS)에 더할 것

```python
    "risk_assess": {  # 위험 평가 상태 — 자산 › 취약점 (risk-summary items[].assessed · doa_accept)
        "assessed": ("success", None, "평가 완료", "Assessed"),
        "suggested": ("neutral", None, "자동 제안", "Auto-suggested"),   # 사람이 아직 평가하지 않음
        "doa_accept": ("info", None, "기본 수용", "Auto-accepted"),      # 점수 ≤ DoA — 사람의 수용 결정이 아님
    },
```

`kit` 의 `ICONS` 에(선택): `action_download`(Tabler `download`) · `action_upload`(`upload`) — [CSV 내보내기] · [CSV 가져오기] 버튼용. 없으면 글자만.

| 화면의 값 | 쓰는 것 |
|---|---|
| 호스트 `online` · `offline` · `unknown`(+빈 값) | 기존 kind **`host`** — `.badge.online/offline/unknown` 대체. 빈 값은 `unknown` 으로 |
| 심각도 `critical` · `high` · `medium` · `low` · `info` | 기존 kind **`severity`** (소문자는 ui-kit.js 가 대문자로 찾는다) |
| 위험도 `매우높음` · `높음` · `중간` · `낮음` | 기존 kind **`risk`** — `_riskBadge` · `RISK_LEVEL_COLORS` · `_RISK_LV_EN` · `_locLevel` 대체 |
| 평가 여부 · DoA 기본 수용 | **새 kind `risk_assess`** |
| CVE 별 조치 상태(계획 없음 · 조치 예정 · 기한 지남 · 예외 승인 · 예외 만료) | 기존 kind **`remediation`** — 값은 화면이 계산. **4단계 `_remState`(console.js 약 :2127)와 같은 식을 그대로 옮긴다**(두 화면이 다르게 말하지 않게): 예외 기한 있으면 `exception`/`exception_expired`, 아니면 계획 글자 있으면 `planned`/`overdue`, 둘 다 없으면 `no_plan`. 호스트 단위 계획 · 예외만 있으면 그 값으로 같은 식 + 칩 "호스트 단위" |
| 호스트 조치현황 3묶음 | `remediation` 의 `exception_expired`(주의) · `overdue`(위험) + 톤 없는 "기타 위험". **지금은 예외 만료 = 빨강, 기한 초과 = 노랑으로 반대다** → 상태표를 따른다(✋ 알림) |
| 계정 이상 · 승인 상태 | 기존 `account` · `approval` (5단계) |
| 중요도 `상` · `중` · `하` | **칩**(상태 아님, 색 없음) — `_MINE_IMP_COLOR` 삭제. 글자는 `dash.opt.high/mid/low`(있음) |
| 유형 `PC` · `서버`, 분류, 팀, 위험 처리(`mitigate` …), "자동 제안", "호스트 단위", "특권" · `sudo` | 칩 |
| 수집 결과 `success` · `skipped` · `error` | 상태 배지가 아니다 → `U.alert('success' \| 'warning' \| 'danger')` |
| 출처 꼬리표 `CODE` · `API` · `POLICY` · `RULE` · `AI` · `HUMAN`(`provenanceBadges`) | 심사 준비(9단계) 것. 이번에는 **옮기지 않는다** — 함수 위치만 CSV 블록에서 분리해 둔다 |

`tests/test_ui_kit.py::test_unified_rules` 에 한 줄: `tone("risk_assess","suggested") == "neutral"`(판단 전은 색 없음), `tone("risk","높음") != tone("risk","중간")`(B3 회귀 방지).

### 0-9. 정할 것 (컨펌 때 함께)

| # | 결정 | 권장 |
|---|---|---|
| **D1** | 행을 여는 방법: 지금은 **더블클릭**(키보드로 못 엶, 모바일에서 안 됨) | **한 번 클릭 + Enter/Space**(`onRowClick`). 알림 분류 · 인시던트 · 계정과 같게. 안내 문구(`dash.mine.dblclick` · `dash.mine.hint` · `dash.dyn.dblclick_vuln` · `dash.risk.dblclick_hint`)도 바꾼다 |
| **D2** | 죽은 모달 M2 · M5 (B5) | **지운다.** 호스트 단위 계획 · 예외는 읽기 전용 안내로만 남는다(지금과 같음) |
| **D3** | 위험성 매트릭스 팝업(M1) | **팝업을 없애고 카드 안에 늘 펼쳐 보인다**(3×3 은 작다 — 1080px 팝업이 필요 없다). `openRiskMatrixModal` 은 "취약점 탭으로 가서 카드로 스크롤"하는 얇은 함수로 남긴다(부르는 곳 호환). 모달이 하나 줄고 M1→M8 연쇄가 사라진다 |
| **D4** | 위험 구간 → 평가(M8 → M7): 지금은 M8 을 닫고 M7 을 연다(저장 뒤 목록으로 못 돌아감) | **M8 위에 M7 을 쌓는다.** 저장하면 M8 의 행을 다시 그린다. 취약점 목록(M4)과 같은 방식 |
| **D5** | 취약점 탭 KPI 의 "조치율" | **넣지 않는다**(서버 값 없음, §0-6). 영향 호스트 · 전체 취약점 · 치명 · 높음 4개만 |
| **D6** | 작성자 · 평가자 빈 값 | 지금처럼 `'운영자'` 를 넣어 보낸다(동작 유지). 빈 값으로 보내 서버가 로그인 사용자를 쓰게 하는 것은 서버 동작 확인 뒤 따로 |
| **D7** | PC · 서버 KPI 를 거르기 단추로(전체 · 온라인 · 오프라인 → 상태 선택과 같은 값) | **한다**(계정 탭 5단계와 같은 패턴, `aria-pressed`). 숫자는 서버 `total/online/offline` 그대로 |
| **D8** | B2 — 표의 위험점수를 서버 값으로 | **한다.** 데모에서 2개 호스트의 등급이 올라간다(6→9, 4→6) |
| **D9** | CSV 미리보기 표 | 지금처럼 위 50행만(바꾸지 않음). 쪽 넘김 없음 — 미리보기라서 |

---

## 1. 화면 틀 — 템플릿 (`tpl/screens/assets.py`)

### 1-1. 지울 색 · 인라인 (실측: hex 18 · `style=` 38 · `on*=` 29)

| 곳 | 지금 | 바꿈 |
|---|---|---|
| 하위 탭 4개 `onclick="switchAssetTab(…)"` | `.asset-sub-nav` + `.active` | `.ui-tabs` `role="tablist"` + `data-asset-tab` + `aria-selected` (§1-2) |
| 버튼 7개 `class="secondary" style="width:auto;padding:6px 14px;font-size:13px"` + `onclick` | 인라인 | `.ui-btn sm` + `data-asset-act="refresh\|export\|import"` `data-source="fleet"` |
| 검색 바 3개 `.asset-search-bar` — `oninput` 3 · `onchange` 10 | 전용 클래스 | `.ui-toolbar`(검색 칸은 `.search.grow` + 아이콘), `id` 유지, 처리기는 위임 |
| "내 자산만" `<label style="…color:#1F2328…">` ×2 | 인라인 | `<label class="ui-check">` |
| 날짜 칸 2개 `style="background:#D8DEE4;…"`, "탐지일:" · `~` `<span style>` | 인라인 hex 6 | `.ui-toolbar` 의 입력 규칙 + `.tb-lbl` |
| 매트릭스 카드 `ondblclick` · `style="cursor:pointer"` · `event.stopPropagation()` ×2 | 인라인 | D3 — 카드 안에 펼침. 더블클릭 없음 |
| `#risk_matrix_modal` 통째(:79-87, hex 3 · style 4) | `div.modal-overlay` | **삭제**(D3) |
| 묶음 기준 `<select style="background:#F6F8FA;…">` · `<label style>` | 인라인 | `.ui-toolbar` |
| 제목 줄 `style="margin-bottom:10px"` · `<h2 style="margin:0">` ×4 | 인라인 | `.row-between`(6단계가 `> h2 { margin:0 }` 을 넣었다) |

끝나면 조각에 **hex 0 · `style=` 0 · `on*=` 0**.

### 1-2. 목표 마크업 (`_TAB_ASSETS_HTML` 전체 교체 — 뼈대)

```html
<div class="tab-panel" id="tab_assets">
  <span id="asset_tabs_lbl" class="ui-sr-only" data-i18n="dash.assets.tabs_aria">자산 화면 구분</span>
  <div class="ui-tabs asset-tabs" id="asset_sub_tabs" role="tablist" aria-labelledby="asset_tabs_lbl">
    <button type="button" role="tab" id="asset_tab_fleet"  data-asset-tab="fleet"  aria-controls="assets_fleet_section"  aria-selected="true"  tabindex="0"><span data-i18n="dash.assets.tab.fleet">PC 자산 (Fleet)</span> <span class="cnt" id="asset_cnt_fleet"></span></button>
    <button type="button" role="tab" id="asset_tab_zabbix" data-asset-tab="zabbix" aria-controls="assets_zabbix_section" aria-selected="false" tabindex="-1">… <span class="cnt" id="asset_cnt_zabbix"></span></button>
    <button type="button" role="tab" id="asset_tab_trivy"  data-asset-tab="trivy"  …>… <span class="cnt" id="asset_cnt_trivy"></span></button>
    <button type="button" role="tab" id="asset_tab_mine"   data-asset-tab="mine"   …>… <span class="cnt" id="asset_cnt_mine"></span></button>
  </div>
  <div id="assets_notice" aria-live="polite"></div>            <!-- 불러오기 실패 · 수집 결과 · "내보낼 데이터 없음" -->

  <div id="assets_fleet_section" class="asset-panel" role="tabpanel" aria-labelledby="asset_tab_fleet" tabindex="0">
    <section class="card">
      <div class="row-between">
        <h2 data-i18n="dash.card.assets.fleet">PC 자산 목록 (Fleet)</h2>
        <div class="asset-actions">
          <button type="button" class="ui-btn sm" data-asset-act="refresh" data-source="fleet" data-i18n="dash.assets.refresh">새로고침</button>
          <button type="button" class="ui-btn sm" data-asset-act="export"  data-source="fleet" data-i18n="dash.btn.csv">CSV 내보내기</button>
          <button type="button" class="ui-btn sm hidden" data-asset-act="import" data-i18n="dash.btn.csv_import">CSV 가져오기</button>
        </div>
      </div>
      <p class="subtext" data-i18n="dash.assets.fleet_sub">…</p>
      <div id="fleet_kpis"></div>                                <!-- MoriUI.kpis: 전체 · 온라인 · 오프라인 (D7: 거르기 단추) -->
      <div class="ui-toolbar" role="search" aria-labelledby="asset_tab_fleet">
        <label class="search grow"><span class="ui-sr-only" data-i18n="dash.assets.host_search_ph">호스트명 검색…</span><span id="fleet_search_icon"></span>
          <input type="search" id="fleet_search_hostname" data-i18n-placeholder="dash.assets.host_search_ph" placeholder="호스트명 검색…" /></label>
        <select id="fleet_search_status" data-i18n-aria-label="dash.assets.all_status">…option 4개(값 그대로, 글자 키는 ui.status.host.*)…</select>
        <select id="fleet_search_team" …><option value="" data-i18n="dash.assets.all_team">전체 팀</option></select>
        <label class="ui-check"><input type="checkbox" id="fleet_search_mine" /> <span data-i18n="dash.assets.only_mine">내 자산만</span></label>
        <span class="count" id="fleet_search_count" aria-live="polite"></span>
      </div>
      <div id="fleet_table"></div>
    </section>
  </div>

  <div id="assets_zabbix_section" class="asset-panel hidden" role="tabpanel" aria-labelledby="asset_tab_zabbix" tabindex="0">
    … 같은 구성: #zabbix_kpis · #zabbix_search_hostname · #zabbix_search_category · #zabbix_search_status · #zabbix_search_team · #zabbix_search_mine · #zabbix_search_count · #zabbix_table …
  </div>

  <div id="assets_trivy_section" class="asset-panel hidden" role="tabpanel" aria-labelledby="asset_tab_trivy" tabindex="0">
    <section class="card hidden" id="risk_matrix_card">          <!-- 기본 숨김: /auth/me 실패 때 모두에게 보이지 않게 (6단계 B16 과 같은 이유) -->
      <div class="row-between">
        <h2 data-i18n="dash.risk.matrix_title">위험성 평가 매트릭스</h2>
        <span id="risk_matrix_assessed" class="asset-meta"></span>
      </div>
      <p class="subtext" data-i18n="dash.risk.matrix_sub">…</p>
      <div id="risk_doa_ctl"></div>
      <div id="risk_matrix_box"></div>
    </section>
    <section class="card">
      <div class="row-between"><h2 data-i18n="dash.card.assets.trivy">취약점 현황 (Trivy)</h2>
        <div class="asset-actions"><button type="button" class="ui-btn sm" data-asset-act="export" data-source="trivy" data-i18n="dash.btn.csv">CSV 내보내기</button></div></div>
      <p class="subtext" data-i18n="dash.assets.trivy_sub">…</p>
      <div id="trivy_kpis"></div>                                <!-- 영향 호스트 · 전체 취약점 · 치명 · 높음 -->
      <div class="ui-toolbar" role="search" aria-labelledby="asset_tab_trivy">
        … #trivy_search_hostname · #trivy_search_severity(option 글자: dash.assets.sev_gt0 + ui.status.severity.*) ·
        <span class="tb-lbl" data-i18n="dash.assets.detected_date">탐지일:</span> #trivy_search_date_from <span class="tb-lbl" aria-hidden="true">~</span> #trivy_search_date_to · #trivy_search_count …
      </div>
      <div id="trivy_table"></div>
    </section>
  </div>

  <div id="assets_mine_section" class="asset-panel hidden" role="tabpanel" aria-labelledby="asset_tab_mine" tabindex="0">
    <section class="card">
      <div class="row-between"><h2 data-i18n="dash.card.assets.mine">내 담당 서버</h2>
        <div class="ui-toolbar asset-mine-tools"><label class="tb-lbl" for="mine_group_by" data-i18n="dash.assets.mine.groupby">그룹 기준</label>
          <select id="mine_group_by">…option 5개 그대로…</select><span class="count" id="mine_search_count"></span></div></div>
      <p class="subtext" data-i18n="dash.assets.mine.sub">…</p>
      <div id="mine_summary"></div>                              <!-- 내 서버 취약점 · 조치율 (MoriUI.progress) -->
      <div id="mine_table"></div>
    </section>
  </div>
  <div class="status-line" id="assets_status" aria-live="polite"></div>
</div>
```

숨김은 지금처럼 `.hidden` 클래스(`switchAssetTab` 의 `classList.toggle` 유지). `hidden` 속성으로 바꾸지 않는다 — `tests/test_api_server.py` 는 id 만 보지만, 다른 코드가 `.hidden` 을 전제로 한다.

### 1-3. 유지 · 새 · 없어지는 id

| | id |
|---|---|
| **유지** (JS · 테스트 · 저장 값과 묶임) | `tab_assets` · `asset_tab_{fleet,zabbix,trivy,mine}` · `assets_{fleet,zabbix,trivy,mine}_section`(**`assets_mine_section` 은 `tests/test_api_server.py:593`**) · `fleet_table` · `zabbix_table` · `trivy_table` · `mine_table` · `{fleet,zabbix,trivy}_search_hostname` · `{fleet,zabbix}_search_status` · `{fleet,zabbix}_search_team` · `{fleet,zabbix}_search_mine` · `zabbix_search_category` · `trivy_search_severity` · `trivy_search_date_from/to` · `{fleet,zabbix,trivy,mine}_search_count` · `mine_group_by` · `risk_matrix_card` · `risk_matrix_assessed` · `risk_doa_ctl` · `risk_matrix_box` · `doa_input` · `doa_status` · `assets_status` |
| **새로** | `asset_sub_tabs` · `asset_tabs_lbl` · `asset_cnt_{…}` · `assets_notice` · `{fleet,zabbix,trivy}_kpis` · `{fleet,zabbix,trivy}_search_icon` · `mine_summary` |
| **없어짐** | `risk_matrix_modal`(D3) — `grep` 으로 tests · scripts 에 없음을 확인했다 |

함수 이름 유지(다른 곳 · 테스트가 부른다): `switchAssetTab`(`_gotoTab` 약 :371, `shortcutMyServers`) · `loadAssets`(`switchTab` · `onLangChange` · `window.loadAssets`) · `renderMyServers`(**`tests/test_api_server.py:594` 가 글자를 찾는다**) · `filterAssetTable` · `downloadAssetsCSV` · `onDemandRefresh` · `openHostDetail` · `openVulnListModal`(홈 히어로) · `openRiskModal`(홈 히어로) · `openRiskLevelModal`(홈 위임 리스너) · `closeRiskModal` · `closeRiskBucketModal`(**`scripts/ui_scenarios_check.py` 약 :1383 · :1388**) · `openCsvPreview` · `openCsvImport` · `importAssetOwnersCsv` · `showScanDiff` · `provenanceBadges` · `_isMyAsset` · `_riskBadge`(`window._riskBadge` — 9단계가 아직 쓸 수 있다, §9-2).

### 1-4. 클릭 · 입력 받기 — 위임 하나 (dashboard.js, 자산 블록 맨 위)

```js
    // #redesign-georu 8단계 — 자산 현황: 템플릿 인라인 처리기 없음. 탭 안의 클릭 · 입력은 여기 하나로 받는다.
    const _ASSET_TABS = ['fleet', 'zabbix', 'trivy', 'mine'];
    const _assetRoot = document.getElementById('tab_assets');
    _assetRoot?.addEventListener('click', (e) => {
      const t = e.target;
      const tab = t.closest('[data-asset-tab]'); if (tab) { switchAssetTab(tab.getAttribute('data-asset-tab')); return; }
      const act = t.closest('[data-asset-act]');
      if (act) { const s = act.getAttribute('data-source'), a = act.getAttribute('data-asset-act');
        if (a === 'refresh') onDemandRefresh(s); else if (a === 'export') downloadAssetsCSV(s); else if (a === 'import') importAssetOwnersCsv(); return; }
      const f = t.closest('[data-asset-filter]'); if (f) { _assetKpiFilter(f.getAttribute('data-asset-kind'), f.getAttribute('data-asset-filter')); return; }   // D7
      const cell = t.closest('[data-risk-cell]'); if (cell) { const [i, l] = cell.getAttribute('data-risk-cell').split('x').map(Number); openRiskCellModal(i, l); return; }
      const lv = t.closest('[data-risk-level]'); if (lv) { openRiskLevelModal(lv.getAttribute('data-risk-level')); return; }
      if (t.closest('#doa_save')) { saveRiskDoa(); return; }
      if (t.closest('[data-open-profile]')) { e.preventDefault(); openProfileModal(); }
    });
    const _assetFilterOf = (el) => (el.id || '').match(/^(fleet|zabbix|trivy)_search_/)?.[1];
    _assetRoot?.addEventListener('input',  (e) => { const k = _assetFilterOf(e.target); if (k && e.target.type === 'search') filterAssetTable(k); });
    _assetRoot?.addEventListener('change', (e) => { const k = _assetFilterOf(e.target); if (k) filterAssetTable(k); else if (e.target.id === 'mine_group_by') renderMyServers(); });
    // 화살표 · Home · End 로 하위 탭 이동 (계정 탭 5단계와 같은 규칙)
    document.getElementById('asset_sub_tabs')?.addEventListener('keydown', (e) => { /* _ACC_SUB_TABS 리스너와 같은 본문, switchAssetTab + focus */ });
```

`window.switchAssetTab` · `window.filterAssetTable` · `window.downloadAssetsCSV` · `window.onDemandRefresh` 대입(약 :55-58)은 **남긴다** — 헤드리스 검사 · 시나리오가 `page.evaluate("switchAssetTab('trivy')")` 로 부른다. `window.openOwnerModal` · `window.openPlanModal` · `window.closePlanModal` · `window.closeOwnerModal`(:61-64)은 인라인 처리기가 사라지면 필요 없다 → §9-2.

---

## 2. 하위 탭 · 불러오기 · KPI · 걸러내기

### 2-1. `switchAssetTab(tab)`

지금 동작 + ARIA: `_ASSET_TABS` 가 아니면 무시, `currentAssetTab = tab`, 구역 `.hidden` 토글, 탭 `aria-selected` · `tabIndex`(로빙), `.active` 클래스는 **쓰지 않는다**(`.ui-tabs` 는 `aria-selected` 로 칠한다). `mine` → `renderMyServers()`, `trivy` → `loadRiskMatrix()`(B11 의 진행 중 약속 재사용으로 겹치지 않음).

### 2-2. `loadAssets()`

```js
    let _assetsLoadedOnce = false, _assetSeq = 0;
    async function loadAssets() {
      const U = window.MoriUI, statusEl = document.getElementById('assets_status'), noticeEl = document.getElementById('assets_notice');
      const seq = ++_assetSeq;
      if (statusEl) statusEl.textContent = tt('dash.dyn.assets_loading', '자산 데이터 로딩 중...');
      if (U && !_assetsLoadedOnce) ['fleet_table', 'zabbix_table', 'trivy_table'].forEach((id) => { const el = document.getElementById(id); if (el) el.innerHTML = U.loading(4); });
      try {
        const res = await fetch('/assets');
        if (!res.ok) { let d = 'HTTP ' + res.status; try { d = (await res.json()).detail || d; } catch (_) {} throw new Error(d); }
        const data = await res.json();
        if (seq !== _assetSeq) return;                              // 늦게 온 옛 응답은 버린다 (언어 전환 연타)
        _assetCache.fleet = data.fleet?.hosts || []; _assetCache.zabbix = data.zabbix?.hosts || []; _assetCache.trivy = data.trivy?.rows || [];
        _assetTotals = { fleet: data.fleet || {}, zabbix: data.zabbix || {}, trivy: data.trivy || {} };   // KPI 는 서버 합계 그대로
        if (noticeEl && noticeEl.dataset.kind === 'load') noticeEl.innerHTML = '';
        _populateZabbixCategories(_assetCache.zabbix); _populateTeams('zabbix_search_team', _assetCache.zabbix); _populateTeams('fleet_search_team', _assetCache.fleet);
        _renderAssetKpis(); _renderAssetCounts();
        ['fleet', 'zabbix', 'trivy'].forEach(filterAssetTable);     // 걸러내기 값을 지키며 그린다 (지금은 새로 받으면 걸러내기가 풀린 표가 나온다)
        if (_canAssessRisk()) loadRiskDoa();                        // B10
        loadRiskMatrix().then(() => filterAssetTable('trivy'));     // B2: 서버 위험점수가 오면 취약점 표를 한 번 더
        if (currentAssetTab === 'mine') renderMyServers();
        _assetsLoadedOnce = true;
        if (statusEl) statusEl.textContent = `${tt('dash.dyn.assets_updated', '자산 현황 업데이트: ')}${formatTime(data.generated_at)}`;
      } catch (err) {
        if (seq !== _assetSeq) return;
        if (statusEl) statusEl.textContent = `${tt('dash.dyn.assets_load_fail', '자산 데이터 로드 실패')}: ${err.message}`;
        if (U && noticeEl) { noticeEl.dataset.kind = 'load'; U.errorInto(noticeEl, err.message, () => loadAssets()); }
        if (!_assetsLoadedOnce) ['fleet_table', 'zabbix_table', 'trivy_table'].forEach((id) => { const el = document.getElementById(id); if (el) el.innerHTML = ''; });
      }
    }
```

- **`getElementById('fleet_total')` 등 10줄은 없다(B1).**
- 지금은 새로 받을 때마다 걸러내기를 무시하고 전체를 그린 뒤 개수만 "총 n건"으로 되돌린다(입력 칸의 값은 남아 화면과 어긋난다) → `filterAssetTable` 을 거쳐 그린다.
- 실패해도 앞서 그린 표는 지우지 않는다(옛 값 + 실패 띠).

### 2-3. KPI (`_renderAssetKpis`) — 서버 합계만

| 칸 | 타일 (label 키 · 값 · 톤 · 누르면) |
|---|---|
| `#fleet_kpis` | `dash.assets.fleet_total` `total` · `ui.status.host.online` `online` · `ui.status.host.offline` `offline`(>0 이면 `danger`). D7: `attrs: 'data-asset-kind="fleet" data-asset-filter=""\|"online"\|"offline" aria-pressed="…"'` |
| `#zabbix_kpis` | `dash.assets.zabbix_total` · 온라인 · 오프라인 — 같은 방식 |
| `#trivy_kpis` | `dash.assets.trivy_affected` `affected_hosts` · `dash.assets.trivy_total` `total_vulns` · `U.statusLabel('severity','CRITICAL')` `critical`(>0 `critical`) · `…'HIGH'` `high`(>0 `danger`) — 치명 · 높음은 `data-asset-kind="trivy" data-asset-filter="critical"\|"high"` 로 심각도 선택을 맞춘다 |

`_assetKpiFilter(kind, value)`: 해당 `<select>`(`{kind}_search_status` 또는 `trivy_search_severity`)의 값을 바꾸고 `filterAssetTable(kind)` → KPI 를 다시 그려 `aria-pressed` 를 맞춘다. **선택 상자와 KPI 는 같은 값 하나를 본다**(두 군데 상태를 두지 않는다). 홈 미니 카드(`loadFleetStatus`)와 같은 키 · 같은 톤 규칙이라 숫자가 어긋날 수 없다.

하위 탭 개수(`_renderAssetCounts`): `asset_cnt_fleet = fleet.total`, `zabbix.total`, `trivy.affected_hosts`, `mine` = 내 자산 수(`renderMyServers` 가 계산한 값, 0 이면 빈 글자). 숫자만, 낭독은 `aria-label` 없이 탭 글자 뒤에 이어 읽힌다.

### 2-4. `filterAssetTable(tab)` — 조건은 그대로

걸러내기 식(:2693-2719)은 **한 줄도 바꾸지 않는다.** 바뀌는 것: `renderAssetTable(tab, filtered, el)` 가 `_assetTable(...)` 을 부르고, 빈 결과 글자가 "걸러낸 결과 없음"(`dash.assets.empty_filtered`) / "수집된 자산 없음"(`dash.dyn.empty.fleet` 등)으로 갈린다(전체가 0 인지 걸러서 0 인지). `h.hostname.toLowerCase()` 는 `String(h.hostname || '')` 로 감싼다(값이 없으면 지금은 예외).

### 2-5. `onDemandRefresh(source)` (B8)

`res.ok` 확인 → 아니면 서버 `detail`. 결과는 `#assets_notice` 에 `U.alert`: `success` → `'success'`, `skipped` → `'warning'`(서버 `message` 는 **escape 해서** — 지금도 `textContent` 라 안전), 그 밖 → `'danger'`. 누른 버튼은 도는 동안 `disabled` + `aria-busy`. `statusEl.style.color = …` 5곳 삭제. `source` 글자는 `U.chip` 대신 그대로 글자(`fleet` · `zabbix`).

### 2-6. `downloadAssetsCSV(source)` (B12)

`alert('내보낼 데이터가 없습니다')` → `#assets_notice` 에 `U.alert('info', …)`. trivy CSV 의 칸 escape 통일. 머리 글자 · 열 순서 · 파일 이름 · "걸러낸 것이 있으면 그것, 없으면 전체" 규칙은 그대로.

> 참고(바꾸지 않음): `_trivyFiltered.length ? _trivyFiltered : _assetCache.trivy` — 걸러낸 결과가 **0건이면 전체를 내보낸다.** 의도인지 알 수 없어 그대로 두고 메모만 남긴다.

---

## 3. 표 — PC · 서버 · 내 서버

### 3-1. 공용 핸들

```js
    const _assetGrids = {};   // 이름 → { el, grid }  (fleet · zabbix · trivy · vulnlist · bucket)
    function _assetTable(name, el, columns, rows, opts) { /* 5단계 _accTable 과 같은 본문 — 있으면 setColumns + setRows, 없으면 U.table */ }
```

5단계 `_accTable` 을 그대로 부르지 않는 이유: `_accGrids` 가 계정 탭 것이다. 본문이 같으니 **`_gridInto(store, name, el, columns, rows, opts)` 로 뽑아 둘 다 쓰게** 하면 더 좋다(계정 블록을 건드리므로 구현자 A 가 5단계 담당과 맞춘 뒤).

### 3-2. `renderAssetTable(kind, hosts, containerEl)` → 열 정의

| 열 | PC (`fleet`) | 서버 (`zabbix`) |
|---|---|---|
| 호스트명 `hostname` (sortable) | `<strong>` + escape. **링크 없음**(§0-7) | 같음 |
| 둘째 열 | 플랫폼 `platform` — `U.chip` | 분류 `category` — 글자, 없으면 `-` |
| 중요도 `importance` | (없음 — 응답에 없다) | `U.chip(상\|중\|하 번역)` · 없으면 `-`. **새 열** — 지금은 내 서버 표에만 있다. 위험점수의 한 축이라 서버 표에도 보인다 |
| IP `primary_ip` | `<span class="mono">` | 같음 |
| 상태 `status` (sortable) | `U.statusBadge('host', h.status \|\| 'unknown', {small:true})` | 같음 |
| 담당자 / 팀 | `[owner, team].filter(Boolean).join(' / ') \|\| '-'` — 글자(초록 글자 `#1A7F37` 삭제) | 같음 |

`opts`: `{ rows, pageSize: 10, caption: tt('dash.card.assets.fleet', …), empty, onRowClick: (h) => openHostDetail(h.hostname) }`. `_pgApply(containerEl)` 삭제. `_ASSET_TABLE_CFG` 의 `headColor` · `link` 삭제(`empty` · 둘째 열 정의만 남김).

XSS: 지금 `ondblclick="openHostDetail('${escapeHtml(h.hostname)}')"` — `escapeHtml` 이 `'` 를 `&#39;` 로 바꾸지만 **HTML 속성을 푼 뒤 JS 문자열로 다시 읽히므로** 호스트명에 `'` 가 있으면 문자열이 끊긴다(`x');alert(1);//`). `onRowClick` 은 값을 객체로 넘기므로 사라진다.

### 3-3. 내 서버 (`renderMyServers` · `_mineRow` · `_renderMineTables`)

- 판정(`assigned_servers` 또는 담당자 이름)은 그대로. `_isMyAsset` 과 같은 식이 두 벌이다 → `renderMyServers` 가 `_isMyAsset` 을 부르게 합친다(결과 같음).
- 빈 상태: `<div class="ui-empty">` + 글자 + `<button type="button" class="ui-btn sm" data-open-profile>프로필 편집에서 담당 서버 등록</button>`(지금 `<a href="#" onclick=…>`).
- 요약(`#mine_summary`, `_myServersVulnBanner`): 계산은 `_computeMyVulnSummary` 그대로. 그리기만 `<p class="asset-mine-sum">` 글자(`dash.mine.remediation_summary`) + `U.progress(s.pct, {label, tone})`. 톤 규칙은 지금 그대로(≥80 success · ≥50 warning · 그 밖 danger) — 막대 `width:${pct}%` 인라인 삭제. `s.total === 0` 이면 그리지 않는다(지금과 같음).
- 묶음: `<details open class="asset-group"><summary>이름 <span class="cnt">(n)</span></summary><div>표</div></details>`. 묶음 키가 `status` 면 이름은 `U.statusLabel('host', k)`, `importance` 면 번역 글자(B7 ⑦). 정렬은 지금처럼 `localeCompare(…, 'ko')`.
- 묶음 안 표: `U.table(div, _mineColumns(), { rows, onRowClick: (h) => openHostDetail(h.hostname) })` — 묶음마다 새로 만든다(핸들 보관 안 함). 열: 호스트명 + `U.chip(PC\|서버)` · 중요도 칩 · 상태 배지 · IP. 행 = `{...h, _kind}`(서버 먼저, 그다음 PC — 지금 순서).
- 안내 줄 "행을 더블클릭하면…" → D1 에 맞춰 글자 바꿈(§8-2), 표마다가 아니라 구역에 한 번.

---

## 4. 취약점 탭 — 표 · 위험성 매트릭스 · DoA

### 4-1. `renderTrivyTable(rows, containerEl)`

지울 것: hex 40 · `style=` 28 · `on*=` 8, 죽은 `planCell` · `exCell`(:1866-1892, B5), 쓰지 않는 `sevColor`.

| 열 | 내용 |
|---|---|
| 호스트 `hostname` (sortable) | `<strong>` + 아래 줄 `<span class="mono muted">host_id</span>` |
| 위험점수 (sortable, `value: r => _hostRisk(r)?.score ?? -1`) | §4-2. 없으면 `-` |
| 심각도별 | `critical` · `high` · `medium` · `low` 중 0 보다 큰 것만 `U.statusBadge('severity', k, {small:true, label: \`${U.statusLabel('severity', k)} ${n}\`})`. **새 열** — 지금은 취약점 목록 모달의 부제에만 있다(걸러내기 조건 `Critical > 0` 의 근거가 표에 보이지 않았다) |
| 합계 `total` (num, sortable) | 숫자 글자. [n건] 버튼 삭제(행을 누르면 열린다) |
| 조치 | `계획 {p} · 예외 {e}`(`vuln_plans_count` · `vuln_exceptions_count` — 서버 값) + 호스트 단위 계획이 있으면 `U.chip(tt('dash.assets.host_level','호스트 단위'))`. 죽은 `planCell` 이 보이려던 정보를 읽기 전용으로 되살린다 |
| 담당자 | `_ownerForHost(r.hostname)` 글자 |
| 탐지일 `latest_detected_at` (sortable) | `formatTime` |

`onRowClick: (r) => openVulnListModal(r.host_id)` · `empty: tt('dash.dyn.trivy_empty', …)`.

### 4-2. 위험점수 — 서버 값 (B2 · D8)

```js
    // 호스트의 위험 = 그 호스트 취약점의 서버 산정 점수 중 최고 (저장된 평가가 있으면 그 값, 없으면 자동 제안 — 서버가 정한다)
    function _hostRisk(r) {
      const items = (_riskSummary.items || []).filter((it) => it.hostname === r.hostname);
      if (!items.length) return null;
      const top = items.reduce((a, b) => (b.score > a.score ? b : a));
      return { score: top.score, level: top.level, assessed: items.every((it) => it.assessed) };
    }
```
칸: `U.statusBadge('risk', x.level, {small:true, label: \`${x.score}${tt('dash.risk.pt','점')} · ${U.statusLabel('risk', x.level)}\`})` + `x.assessed ? '' : ' ' + U.chip(U.statusLabel('risk_assess','suggested'))`.
`_hostRiskScore` · `_importanceForHost` 는 부르는 곳이 없어지면 지운다(§9-2). risk-summary 가 아직 안 왔거나 실패하면 열은 `-`(가짜 점수 금지).

> `it.hostname` 으로 잇는다(risk-summary 항목에 `host_id` 가 없다). 호스트명이 겹치는 환경이면 섞일 수 있다 — 서버에 `host_id` 를 더하는 것은 이번 범위 밖, 메모만.

### 4-3. 위험성 매트릭스 카드 (`renderRiskMatrix` · `_renderDoaCtl` · `saveRiskDoa`)

- `#risk_matrix_assessed`: "평가 완료 {a} / {t}" + (`accepted != null`) " · 기본 수용 {n}" — 글자 그대로(키 유지).
- 격자: 지금 `<table>` + 칸 `div onclick` + `${col}33` 식 알파 접미(토큰에 붙이면 깨진다) → **실제 표**로:

```html
<div class="risk-matrix-wrap">
  <table class="risk-matrix" aria-label="위험성 평가 매트릭스 (영향도 × 발생가능성)">
    <thead><tr><td></td><th scope="col">하</th><th scope="col">중</th><th scope="col">상</th></tr></thead>
    <tbody><tr><th scope="row">상</th>
      <td><button type="button" class="risk-cell t-warning" data-risk-cell="3x1" aria-label="영향도 상 × 발생가능성 하, 3점 중간, 0건" disabled>
            <span class="pt">3점</span><b class="n">0</b><span class="lv">중간</span></button></td> … </tr> …</tbody>
  </table>
  <p class="risk-axis">발생가능성 → · ↑ 영향도</p>
  <div class="risk-legend">
    <button type="button" class="ui-chip" data-risk-level="매우높음">…statusBadge('risk','매우높음',{small:true}) <b>4</b></button> … (0건이면 <span>)
    <p class="hint">DoA 기준: 4점 이하는 기본 수용가능</p>
  </div>
</div>
```
  - 칸 톤은 `U.statusMeta('risk', lvl).tone`(`.risk-cell.t-critical|danger|warning|success` — CSS 는 `--gr-*` 상태 토큰의 10% 바탕 + 진한 글자, 0건은 바탕 없음 · `disabled`).
  - **DoA 이하 칸**(`cellScore <= _riskDoa`): 지금은 초록 안쪽 테두리 + 등급 글자를 "기본수용"으로 **바꿔치기**한다(등급이 안 보인다). → 등급 글자는 그대로 두고 `.accepted` 클래스(점선 테두리) + 아래 줄 `U.statusLabel('risk_assess','doa_accept')` 를 **더한다.** 색만으로 전달하지 않는다.
  - 축 이름(`상` · `중` · `하`)은 `tt('dash.opt.high'…)`. `_locAxis` · `_AXIS_EN` 삭제.
  - 칸 수 · 행렬 방향(`impactByRow = [3,2,1]`, `likeByCol = [1,2,3]`) · `m[r][c]` 읽는 법은 그대로.
- DoA (`#risk_doa_ctl`): admin → `<div class="ui-toolbar risk-doa"><label class="tb-lbl" for="doa_input">위험 수용 기준(DoA)</label><select id="doa_input">1~9</select><button type="button" class="ui-btn sm primary" id="doa_save">저장</button><span id="doa_status" aria-live="polite"></span><p class="hint">…</p></div>`. 그 밖(security) → 읽기 전용 글자 한 줄. **`canEdit = _currentUserRole === 'admin'` 그대로**(서버 `PUT /settings/risk` 도 admin 만).
- `saveRiskDoa`: 실패면 서버 `detail` 을 `#doa_status` 에 `U.alert('danger')`, 성공이면 `'success'` 뒤 `loadRiskMatrix()`. 색 대입 삭제(B16).
- `openRiskMatrixModal` · `closeRiskMatrixModal`(D3): `openRiskMatrixModal = () => { switchAssetTab('trivy'); document.getElementById('risk_matrix_card')?.scrollIntoView({ block: 'start' }); }`, `close…` 는 빈 함수로 한 단계 남기고 9단계 끝에 지운다.
- `_applyRiskGating`(약 :3466): `rc.style.display = …` → `rc.classList.toggle('hidden', !_canAssessRisk())` + 같은 자리에서 [CSV 가져오기] 버튼(B9) 토글. **역할 목록 · 함수 이름은 그대로.**
- `loadRiskMatrix`: 약속을 돌려준다(§2-2 가 `.then` 을 쓴다), 진행 중이면 같은 약속(B11), 실패는 `U.errorInto(box, msg, loadRiskMatrix)`. `box` 가 없어도(권한 없는 역할) `_riskSummary` 는 채운다 — 지금은 `if (!box) return` 이 맨 앞이라, 6단계에서 카드가 늘 DOM 에 있는 한 문제없지만 순서를 "받기 → 채우기 → (box 있으면) 그리기"로 바꿔 둔다.

---

## 5. 모달 안 내용

### 5-1. 호스트 상세 (M9 · `openHostDetail`)

지울 것: `_kv`(hex 3) · `_hostDeepLinks`(hex 3, `color-mix` 2) · 본문(hex 10 · style 15 · on 1) · `_remedBucket`(hex 5 · style 9) · `_renderRemediation`(hex 5).

```html
<dialog id="host_detail_modal" class="ui-modal lg" aria-labelledby="host_detail_title">
  <div class="m-head"><h2 id="host_detail_title">호스트 상세</h2><button type="button" class="x" data-close aria-label="닫기"></button></div>
  <div class="m-body" id="host_detail_body"></div>
  <div class="m-foot"><button type="button" class="ui-btn primary" data-close data-i18n="ui.close">닫기</button></div>
</dialog>
```
본문(`openHostDetail` 이 만든다):

1. 바로가기 `<div class="asset-links">` — `<a class="ui-btn sm" href target="_blank" rel="noopener">${U.icon('nav_external')}Zabbix</a>` 등. URL 만들기(`encodeURIComponent` · Grafana `panes`)는 그대로. 소스별 색 삭제. 없으면 `<p class="hint">` 안내.
2. `<dl class="ui-desc host-desc">` — 유형(칩) · 플랫폼 · 중요도(칩) · 분류 · ISMS-P 통제 · ISO 27001 · 최근 메트릭 · 상태(`host` 배지) · IP(`.mono`) · 담당자 / 팀 + `<button type="button" class="ui-btn sm" data-host-edit>수정</button>` · 리스크 · 예외 · 마지막 확인. **항목 · 순서 · 조건부 표시(`h.isms_control ?` …)는 지금 그대로.**
3. `<div id="host_detail_remed" class="m-section">` — 조치현황: `<h3>` + `U.kpis`(sm) 3칸(예외 만료 · 조치기한 초과 · 기타 위험, 건수 > 0 일 때만 톤: `warning` · `danger` · 없음) + 묶음마다 `<ul class="asset-remed">` 항목(`label` · `severity` 배지 · `~예외일` · `D:목표일`). 0건이면 `U.empty(tt('dash.host.remed_clear', …))`(초록 글자 삭제). 실패는 `U.errorInto(remedEl, msg, 다시)`.
4. `<div id="host_detail_privreq" class="m-section">`(서버만) — 5단계 것 그대로. 비어 있으면 `.m-section` 의 선이 보이지 않게 `:empty { display:none }`.
5. `<div id="host_detail_acct" class="m-section">`(`_canViewAccounts()` 만) — `<h3>로컬 계정 (n · 이상 m)</h3>` + `<ul class="acc-privreq">` 줄: `.mono` 계정 · `U.chip('sudo' | '특권')` · `_accFindBadge` 들(B14). 실패는 조용히 비움(지금처럼 best-effort).

[수정] 버튼: `onclick="openOwnerModal('…','…',…8개)"`(값 6개를 onclick 문자열에 끼움 — XSS 자리) → `bodyEl.onclick = (e) => { if (e.target.closest('[data-host-edit]')) openOwnerModal(h.hostname, h.owner, h.team, h.category, _at, '', '', h.importance); }`(모달을 열 때마다 대입 — 5단계 `_loadHostPrivReq` 와 같은 방식). 값은 객체에서 읽는다.

경합: `openHostDetail` 은 await 두 번 뒤에 `innerHTML` 을 쓴다. A 호스트를 열고 닫고 B 를 빨리 열면 A 의 응답이 B 의 칸에 그려질 수 있다 → `const seq = ++_hostDetailSeq` + await 뒤 `if (seq !== _hostDetailSeq) return`.

### 5-2. 취약점 목록 (M4) + 조치 계획 · 예외 (M6)

M4 뼈대: `<dialog id="vuln_list_modal" class="ui-modal lg vuln-list">` · `m-head`(`#vuln_list_modal_title`) · `m-body`(`#vuln_list_modal_subtitle` + `#vuln_list_modal_body`) · `m-foot` [닫기]. 폭은 `.ui-modal.lg` 의 880px 로는 열 9개가 좁다 → `dialog.ui-modal.vuln-list { width: min(1080px, calc(100vw - 32px)); }`(자산 전용 CSS).

`_renderVulnListBody(hostRow)`(hex 43 · style 50 · on 5 — 이 단계에서 가장 무겁다) → 세 조각:

1. 부제: `U.statusBadge('severity', k, {small:true, label})` 4개(0 은 생략) — B7 ④.
2. 호스트 단위 안내(`hasHostPlan || hasHostEx`): `U.alert('info', html, {html:true})` 안에 `<dl class="ui-desc">`(호스트 단위 조치 계획 · 목표일 · 작성자 · 호스트 단위 조치 예외) + 우선 적용 안내 글자. **값은 모두 `escapeHtml`** — `{html:true}` 라 직접 escape 해야 한다.
3. 일괄 바 + 표:

```html
<div class="ui-toolbar vuln-bulk" role="group" aria-label="일괄 조치">
  <span class="tb-lbl">선택 <b id="vuln_bulk_count">0</b>건</span>
  <button type="button" class="ui-btn sm" data-vuln-bulk="plan" disabled>일괄 조치 계획</button>
  <button type="button" class="ui-btn sm" data-vuln-bulk="exception" disabled>일괄 조치 예외</button>
  <span class="hint">체크한 CVE에 한 번에 적용</span>
</div>
<div id="vuln_list_table"></div>
```

| 열 | 내용 |
|---|---|
| ☐ (머리: `<input type="checkbox" id="vuln_bulk_all" aria-label="모두 선택">` — `label` 대신 열 정의에 `headHtml` 이 없으므로 **`label: ''` 로 두고 그린 뒤 `th` 에 넣는다**, §9-1 의 공용 더하기 참고) | `<input type="checkbox" class="vuln_bulk_cb" value="{vuln_id}" aria-label="{cve} 선택" ${_vulnSel.has(id) ? 'checked' : ''}>` |
| CVE (sortable) | `<strong>` |
| 심각도 (sortable, `value` = 순위) | `severity` 배지 |
| 위험등급 (**`_canAssessRisk()` 일 때만 열 자체를 넣는다** — 지금과 같음) | `risk` 배지 + 평가 전이면 `risk_assess:suggested` 칩 + `<button class="ui-btn sm" data-vuln-risk="{id}">평가</button>` |
| 패키지 | 글자 |
| 설치 → 권장 | `installed → fixed`(권장 버전 초록 글자 삭제, `→` 뒤 `<b>`) |
| 탐지일 (sortable) | `formatTime` |
| 조치 상태 (sortable) | `U.statusBadge('remediation', _remState(...), {small:true})` + (호스트 단위만 적용이면) 칩 |
| 조치 계획 | 계획 글자 앞 30자(`title` 에 전체) · `~목표일` + `<button class="ui-btn sm" data-vuln-act="plan" data-vuln-id="{id}">조치 계획</button>` |
| 조치 예외 | `~기한` · 사유 앞 24자 + `<button … data-vuln-act="exception">조치 예외</button>` |

- `_assetTable('vulnlist', el, cols, vulns, { pageSize: 10, caption, empty })`. `_pgApply` 2곳 삭제.
- 선택: `const _vulnSel = new Set()` — `openVulnListModal` 에서 비운다. 위임(`#vuln_list_modal` 의 `change`): `.vuln_bulk_cb` → Set 더하기/빼기, `#vuln_bulk_all` → **그 호스트의 모든 취약점**(보이는 쪽만이 아니라 — 지금 `_pgApply` 는 숨긴 행도 `querySelectorAll` 로 잡아 전체가 선택됐다. 그 동작 유지)을 넣거나 뺀 뒤 표 `render()`. `_updateVulnBulkCount` 는 Set 크기로 숫자 · 머리 체크(`checked` / `indeterminate`) · 일괄 버튼 `disabled` 를 맞춘다. 표가 다시 그려질 때마다(정렬 · 쪽 넘김) 머리 체크를 다시 넣어야 하므로 `_assetTable` 뒤 + `MutationObserver` 대신 **표 칸의 `click` 위임에서 `requestAnimationFrame(_updateVulnBulkCount)`** 로 맞춘다.
- `alert('CVE를 하나 이상 선택하세요')` → 일괄 버튼이 0건일 때 `disabled` 이므로 사라진다(함수 안 방어는 조용히 `return`).
- `alert('호스트 데이터를 찾을 수 없습니다…')`(`openVulnListModal`) → `MoriUI.modal({ title, body: U.alert('warning', …) })`(부르는 곳이 홈 히어로일 수 있어 자산 탭의 알림 칸을 쓸 수 없다).
- XSS: `onclick="openRiskModal('${escapeHtml(v.vuln_id)}')"` · `openVulnActionModal('…','plan')` — §3-2 와 같은 이유로 `data-` 속성 + 위임.

M6 (`vuln_action_modal`): 정적 `<dialog class="ui-modal">`, id 전부 유지(`vuln_action_modal_title` · `_meta` · `vuln_plan_section` · `vuln_exception_section` · `vuln_plan_text` · `vuln_plan_target_date` · `vuln_plan_updated_by` · `vuln_exception_until` · `vuln_exception_reason` · `vuln_exception_updated_by` · `vuln_action_modal_status` · `_clear` · `_save`).
- 두 구역 전환: `style.display = 'flex'|'none'` → `hidden` 속성(구역은 `<div class="field-group">`, `.field` 3개씩).
- 정보 상자 `_meta`: `<dl class="ui-desc">` CVE · 심각도 배지 · 패키지(버전 → 권장) · 호스트. 일괄이면 `U.alert('info', '선택한 n건의 CVE에 같은 내용이 적용됩니다.')`.
- 예외 구역 맨 위에 `U.alert('warning', tt('dash.modal.vuln_exception_hint', …))`(pages §2-4: 예외 기한은 `.alert.warn`).
- 불러오기(B8): `GET /vulnerabilities/{id}/action` 실패 → `_status` 에 `U.alert('danger')` + [저장] `disabled`. 성공 전까지 입력 칸 `disabled`(늦게 온 응답이 사용자가 친 글자를 덮지 않게 — 지금은 덮는다).
- 저장: 요청 · 본문 · 건마다 차례로 보내는 방식 · "n건 성공, m건 실패" 글자는 그대로. 도는 동안 [저장] `disabled` + `aria-busy`(지금은 연타하면 두 번 보낸다). 성공 → `_dlgClose(M6)` → `await loadAssets()` → **`_refreshVulnList()`**(M4 가 열려 있으면 본문만 다시 그림, 닫혀 있으면 아무것도 안 함). 지금의 `openVulnListModal(hostId)` 재호출은 `showModal` 중복 예외가 난다(§0-7).
- 일부 실패(`failc > 0`): 지금은 오류만 보이고 목록을 갱신하지 않는다(성공한 것도 옛 값으로 보임) → 오류 글자를 보인 채 `loadAssets()` + `_refreshVulnList()` 는 한다.
- 예외 해제: `confirm()` → `await U.confirm({ title: tt('dash.modal.clear_exception','예외 해제'), body: tt('dash.dyn.confirm_clear_exception', …), danger: true, okLabel: tt('dash.modal.clear_exception','예외 해제') })`. `MoriUI.confirm` 은 새 `<dialog>` 를 `showModal` 하므로 M6 위에 뜬다.
- `_clear` 버튼 표시: `style.display` → `.hidden` 클래스, 모양 `.ui-btn danger-text`.

### 5-3. 위험성 평가 (M7) · 위험 구간 (M8)

M7 (`risk_modal`): `<dialog class="ui-modal">`, id 유지(`risk_modal_title` · `_meta` · `_grade` · `risk_impact` · `risk_likelihood` · `risk_treatment` · `risk_accept_approver` · `risk_review_due` · `risk_accept_reason` · `risk_residual` · `risk_assessed_by` · `risk_provenance` · `risk_modal_status` · `risk_modal_save`). hex 20 · style 30 · on 5 → 0.
- 폼은 `.field` + `.m-cols`(두 칸 줄 3개). `onchange="_riskRecalc()"` ×2 · `onclick="saveRiskAssessment()"` → `#risk_modal` 의 `change` / `click` 위임.
- `_riskRecalc`: `U.statusBadge('risk', level, {label: \`${s}점 · …\`})` + "영향도 3 × 발생가능성 3 = 9" 글자 + `dataset.suggested === '1'` 이면 `U.chip(tt('dash.risk.suggested_note', …))`. 계산(`imp * lk` · `_levelForScore`)은 그대로.
- 산정 근거(`#risk_provenance`): **`_currentUserRole === 'admin'` 조건 그대로**(security 는 못 본다 — 지금 규칙). `<div class="m-section"><h3>산정 근거 (관리자 전용)</h3><dl class="ui-desc">…8줄…</dl></div>`. `Y`/`N` → `tt('dash.risk.prov.yes','있음')` / `…no`(B7 ⑨). `style.display` → `hidden`.
- `openRiskModal`: 열 때 **폼을 비우고**(지금은 앞 취약점의 값이 응답 올 때까지 보인다 — 그 사이 저장하면 다른 취약점의 값이 들어간다) [저장] `disabled` → 응답 뒤 채우고 켠다. 실패면 `_status` 에 `U.alert('danger')`, [저장] 은 꺼진 채. 순번 가드(`_riskModalSeq`).
- `saveRiskAssessment`: 본문 그대로. 실패 글자에 서버 `detail`(400 `treatment must be one of…` 등). 성공 → `await loadRiskMatrix()` → `_refreshVulnList()`(**B4: `_currentVulnListHostId`**) · `_refreshRiskBucket()`(D4) · 홈이 열려 있으면 `renderSecurityHero()`(위험 TOP 이 옛 값으로 남지 않게 — `try {}` 로 감쌈) → `setTimeout(closeRiskModal, 700)` 대신 **바로 닫고** 연 곳(M4 · M8 또는 자산 `#assets_notice`)에 "저장됨" 을 보인다. 700ms 동안 사용자가 한 번 더 누를 수 있었다.

M8 (`risk_bucket_modal`): `<dialog class="ui-modal lg">`, `#risk_bucket_modal_title` · `#risk_bucket_modal_body` 유지.
- `_riskBucketRows(items)` → `_assetTable('bucket', bodyEl, cols, items, {...})`. 열: 위험등급(`risk` 배지 + 점수) · CVE · 자산 · 심각도(`severity`) · 상태(`risk_assess`: `doa_accept` → `assessed` → `suggested` 순으로 하나) · (`_canAssessRisk()` 면) `<button class="ui-btn sm" data-vuln-risk="{id}">평가</button>`.
- 제목: `${tt('dash.risk.bucket_title')} · ${U.statusLabel('risk', level)} (${n})`(B7 ①).
- `_riskBucketPred` 를 모듈 변수로 기억해 `_refreshRiskBucket()` 이 다시 거른다(D4).
- [평가]: 지금 `closeRiskBucketModal();openRiskModal(…)` → **닫지 않고** `openRiskModal(id)`(D4).

### 5-4. 담당자 수정 (M3 · `openOwnerModal`)

정적 `<dialog class="ui-modal">`, id 유지(`owner_modal_title` · `_hostname` · `_owner` · `_team` · `_category` · `_category_row` · `_importance` · `_importance_row` · `_exception_until` · `_exception_reason` · `_exception_row` · `_status` · `_save`). hex 17 · style 18 · on 2 → 0.
- 줄 숨김 `style.display = '' | 'none'` → `hidden` 속성. **저장 리스너의 `impEl.closest('#owner_modal_importance_row').style.display !== 'none'`(약 :2522)을 같이 `!….hidden` 으로 바꿔야 한다** — 안 바꾸면 PC 자산에도 중요도가 실려 간다(지금은 PC 면 빈 값을 보낸다).
- 서명 `openOwnerModal(hostname, owner, team, category, assetType, exceptionUntil, exceptionReason, importance)` 은 그대로(부르는 곳 1개 + 콘솔은 따로 구현).
- `assetType === 'trivy'`(예외 기한 줄)로 부르는 곳이 없다(B5). D2 대로면 `#owner_modal_exception_row` 는 늘 숨김이다. **숨긴 줄의 키(`exception_until` · `exception_reason`, PC 면 `category` · `importance`)는 저장 본문에서 뺀다**(B17 — 서버는 키가 없으면 옛 값을 지킨다). 중요도는 B18 대로 담당자 대장의 값으로 채운다.
- 저장: 요청 주소 · 보이는 줄의 필드는 그대로. 실패 글자 `await res.text()`(JSON 원문이 보임) → `detail` 만. 성공 → 닫기 → `loadAssets()` → **M9 가 열려 있으면 `openHostDetail(hostname)` 로 본문 다시 그림**(지금은 옛 담당자가 그대로 보인다).

### 5-5. CSV 미리보기 (M10) · 가져오기 (M11) · 스캔 변경 비교

§7.

---

## 6. 모달 하나로 — `<dialog class="ui-modal">`

### 6-1. 무엇이 무엇이 되나

| 모달 | 바꿈 | 비고 |
|---|---|---|
| M1 `risk_matrix_modal` | **삭제** — 카드 안으로 (D3) | |
| M2 `plan_modal` · M5 `vuln_plans_notice_modal` | **삭제** (D2 · B5) | `openPlanModal` · `closePlanModal` · `showVulnPlansNotice` · `showVulnExceptionsNotice` · `closeVulnPlansNotice` · `plan_modal_save` 리스너 · `_planHostId` 같이 |
| M3 `owner_modal` | 정적 `<dialog class="ui-modal">` | id 유지 |
| M4 `vuln_list_modal` | 정적 `<dialog class="ui-modal lg vuln-list">` | |
| M6 `vuln_action_modal` | 정적 `<dialog class="ui-modal">` | |
| M7 `risk_modal` | 정적 `<dialog class="ui-modal">` | 시나리오 19 가 `getComputedStyle(…).display` 로 열림을 본다 — `<dialog>` 도 닫히면 `none`, 열리면 `block` 이라 **그대로 통과** |
| M8 `risk_bucket_modal` | 정적 `<dialog class="ui-modal lg">` | 〃 |
| M9 `host_detail_modal` | 정적 `<dialog class="ui-modal lg">` | |
| M10 `report_preview_modal` | 정적 `<dialog class="ui-modal lg csv-preview">` | id 5개 유지. `openReportPreview`(9단계)도 같이 동작해야 한다 |
| M11 `csv_import_modal` | **`MoriUI.modal` 로 그때그때 만든다** — `_ensureCsvImportModal` 삭제 | `showScanDiff` 는 따로 `MoriUI.modal`(상자 빌려 쓰기 끝) |
| M12 `pdca_do_modal` | 그대로(9단계) | 안에서 M10 을 연다 → M10 이 `<dialog>` 가 되어도 위에 뜬다(문제없음) |
| `alert()` 3 · `confirm()` 1 | `U.alert` 칸 · `MoriUI.modal` · `MoriUI.confirm` | `prompt()` 는 자산 블록에 없다 |

정적으로 두는 이유(그때그때 만드는 `MoriUI.modal` 대신): 폼의 `data-i18n` 이 서버 렌더 + `applyI18n` 으로 번역되고, id 를 다른 함수 · 시나리오가 잡고 있고, 3단계 인시던트 모달이 같은 방식이다.

### 6-2. 여닫기 도우미 (dashboard.js 자산 블록 머리)

```js
    function _dlgInit(id, onClose) {                       // 한 번만: ✕ · [data-close] · 바깥 클릭 · close 이벤트
      const el = document.getElementById(id); if (!el || el._inited) return el;
      el._inited = true;
      el.addEventListener('click', (e) => { if (e.target.closest('[data-close]')) el.close(); });
      if (window.MoriUI) { window.MoriUI.backdropClose(el, () => el.close()); const x = el.querySelector('.m-head .x'); if (x && !x.innerHTML) x.innerHTML = window.MoriUI.icon('nav_close'); }
      if (onClose) el.addEventListener('close', onClose);
      return el;
    }
    function _dlgOpen(id) { const el = _dlgInit(id); if (!el) return null; if (!el.open) { if (typeof el.showModal === 'function') el.showModal(); else el.setAttribute('open', 'open'); } return el; }
    function _dlgClose(id) { const el = document.getElementById(id); if (el && el.open) el.close(); }
```
- 닫기 함수(`closeHostDetail` · `closeOwnerModal` · `closeVulnListModal` · `closeVulnActionModal` · `closeRiskModal` · `closeRiskBucketModal` · `closeReportPreview`)는 **이름을 남기고** 본문만 `_dlgClose(id)`.
- 폼 모달(M3 · M6 · M7)은 `backdropClose` 를 걸지 않는다 — 바깥을 잘못 눌러 입력을 잃지 않게(Esc · ✕ · [취소] 만). 읽기 모달(M4 · M8 · M9 · M10)은 건다.
- `close` 이벤트에서 상태를 비운다: M4 → `_currentVulnListHostId = null; _vulnSel.clear()`, M6 → `_vulnActionId = null; _vulnBulkIds = []`, M7 → `_riskModalVulnId = null`, M9 → `++_hostDetailSeq`(늦은 응답 버림), M10 → `URL.revokeObjectURL`(§7-1).
- 초점: 네이티브 `<dialog>` 가 닫힐 때 연 요소로 되돌린다. 단 연 요소가 표 행이고 그 사이 표가 다시 그려졌으면(저장 → `loadAssets`) 사라진다 → 그때는 구역 `tabpanel` 로(`el.addEventListener('close', () => { if (!document.activeElement || document.activeElement === document.body) document.getElementById('assets_' + currentAssetTab + '_section')?.focus(); })`).

### 6-3. 쌓임 규칙 (하나가 다른 것을 열 때)

```
자산 탭 ─┬─ M9 호스트 상세 ─┬─ M3 담당자 수정          (2층)
         │                  └─ 승인 요청 (MoriUI.modal)  (2층)
         ├─ M4 취약점 목록 ─┬─ M6 조치 계획 · 예외 ── MoriUI.confirm(예외 해제)   (3층)
         │                  └─ M7 위험성 평가           (2층)
         ├─ M8 위험 구간 ──── M7 위험성 평가            (2층, D4)
         ├─ M10 CSV 미리보기                            (1층)
         └─ CSV 가져오기 (MoriUI.modal)                 (1층)
홈 히어로 ─ M4 · M7 · M8 (같은 정적 모달 — /ui 한 쪽에 있다)
심사 준비 ─ M12(div) ── M10
```
1. **쌓임은 `showModal()` 순서가 정한다**(최상위 층). `z-index: 9998/9999` 인라인은 모두 지운다.
2. **최대 3층.** 그 이상을 여는 길을 만들지 않는다(M7 안에서 M4 를 열지 않는다 등).
3. **Esc 는 맨 위 하나만 닫는다**(브라우저 기본). 아래 층은 `inert` 가 되어 눌리지 않는다.
4. **자식이 저장하면 자식만 닫고, 부모는 닫지 않고 본문만 다시 그린다**(`_refreshVulnList` · `_refreshRiskBucket` · `openHostDetail(hostname)` 다시). 부모의 `showModal()` 을 다시 부르지 않는다(`_dlgOpen` 이 `open` 을 본다).
5. **`<dialog>` 에서 `div.modal-overlay` 를 열지 않는다**(가려진다). 반대(div → dialog)는 된다.
6. 같은 정적 모달을 이미 열린 채 다른 대상으로 또 열면(M7: 취약점 A → B) 본문만 갈아 끼운다. 지금 코드에는 그런 길이 없다(M7 위에서 다른 [평가] 를 누를 수 없다 — `inert`).
7. 부모가 다시 그려져 자식을 연 버튼이 사라져도 자식은 영향 없다(자식은 `vuln_id` 만 기억한다).

### 6-4. 표 안 버튼 위임 (모달마다 한 번 — `_dlgInit` 뒤)

```js
    document.getElementById('vuln_list_modal')?.addEventListener('click', (e) => {
      const r = e.target.closest('[data-vuln-risk]'); if (r) { openRiskModal(r.getAttribute('data-vuln-risk')); return; }
      const a = e.target.closest('[data-vuln-act]'); if (a) { openVulnActionModal(a.getAttribute('data-vuln-id'), a.getAttribute('data-vuln-act')); return; }
      const b = e.target.closest('[data-vuln-bulk]'); if (b) openVulnBulkAction(b.getAttribute('data-vuln-bulk'));
    });
    document.getElementById('risk_bucket_modal')?.addEventListener('click', (e) => { const r = e.target.closest('[data-vuln-risk]'); if (r) openRiskModal(r.getAttribute('data-vuln-risk')); });
```
`window._updateVulnBulkCount` · `window._toggleVulnBulkAll` · `window.openVulnBulkAction` · `window._riskRecalc` · `window.saveRiskAssessment` · `window.saveRiskDoa` · `window.openRiskCellModal` · `window.openRiskMatrixModal` · `window.closeRiskMatrixModal` 대입은 인라인 처리기가 사라지면 필요 없다(§9-2 — 시나리오가 부르는 것만 남긴다).

### 6-5. 옮기는 순서 (단계로 합칠 때)

규칙 5 때문에 **자식 먼저**다. 부모를 먼저 `<dialog>` 로 바꾸면 그 안에서 여는 `div` 자식이 가려진다.

1. 잎: M3 · M6 · M7 · M10 + CSV 가져오기(`MoriUI.modal`) — 부모(M9 · M4 · M8 · M12 · 홈)가 아직 `div` 여도 위에 뜬다.
2. 부모: M4 · M8 · M9.
3. 삭제: M1 · M2 · M5.

1 과 2 사이에 합쳐도 화면이 깨지지 않는다(시나리오 S3 ~ S6 이 두 상태 모두에서 통과해야 한다 — §10-2 의 열림 판정을 `display` 계산값으로 쓰는 이유).

---

## 7. CSV 미리보기 · 가져오기 · 스캔 변경 비교 (dashboard.js 약 :5159-5350)

### 7-1. `_renderCsvPreviewBody` · `openCsvPreview` (M10)

- hex 11 · style 11(`_renderCsvPreviewBody`) + hex 2 · style 2(`openCsvPreview`) → 0. 표는 `<div class="ui-table-wrap csv-preview-wrap" tabindex="0"><table class="ui-table">` + `<th scope="col">` — `MoriUI.table` 을 쓰지 않는다(열이 그때그때 다르고 정렬 · 쪽 넘김이 필요 없다, D9). 칸은 전부 `escapeHtml`(지금도 그렇다 — 유지). 머리 고정(`position:sticky`) · 칸 말줄임(280px)은 자산 전용 CSS `.csv-preview-wrap`.
- 아래 줄: `tt('dash.dyn.report_overflow', …).replace('{n}', '<strong style=…>' + n + '</strong>')` — 번역 글자에 HTML 을 끼운다. → `<p class="hint">` + `U.t(key, fallback, {n, limit})`(글자만, 굵게는 뺀다).
- 불러오는 중 `U.loading(4)`, 실패 `U.errorInto(bodyEl, msg, () => openCsvPreview(opts))`, 빈 값 `U.empty(tt('dash.dyn.no_data', …))`.
- 다운로드 링크: `#report_preview_download` `.dl-pill` → `.ui-btn sm primary`, `#report_preview_download_pdf`(인라인 노랑) → `.ui-btn sm`, 표시 토글 `.hidden` 클래스. `URL.createObjectURL` 은 닫을 때 `revokeObjectURL`(지금은 열 때마다 샌다).
- `openReportPreview`(약 :3103, 9단계 소유)의 본문 그리기 30줄이 `_renderCsvPreviewBody` 와 **글자까지 같은 복사본**이다 → 8단계가 M10 껍데기를 바꾸면서 `openReportPreview` 의 그 부분을 `_renderCsvPreviewBody(bodyEl, text)` 호출 한 줄로 바꾼다(동작 같음, hex 13 · style 13 이 같이 사라진다). `modal.style.display = 'flex'` → `_dlgOpen('report_preview_modal')`. **9단계 담당과 미리 맞춘다** — 이 함수의 나머지(제목 · PDF 링크)는 손대지 않는다.
- 부르는 곳 5개(자산 · 계정 약 :390 · IP · 인시던트 · PDCA) 의 `opts` 서명 `{title, subtitle, filename, url | text}` 은 그대로.

### 7-2. `openCsvImport(opts)` · `importAssetOwnersCsv` (M11)

```js
    async function openCsvImport(opts) {
      opts = opts || {};
      const U = window.MoriUI; if (!U) return;
      const body = document.createElement('div');
      body.innerHTML = `<p class="hint">${escapeHtml(tt('dash.csvimport.hint', '…'))}${opts.templateUrl ? ` <a class="csv-tpl" href="${escapeHtml(opts.templateUrl)}">${escapeHtml(tt('dash.csvimport.template', '양식 다운로드'))}</a>` : ''}</p>
        <div class="field"><label for="csv_import_file">${escapeHtml(tt('dash.csvimport.file', 'CSV 파일'))}</label><input type="file" id="csv_import_file" accept=".csv,text/csv" /></div>
        <div class="field"><label for="csv_import_text">${escapeHtml(tt('dash.csvimport.paste', 'CSV 내용'))}</label><textarea id="csv_import_text" rows="7" class="mono" placeholder="hostname,owner,team,…"></textarea></div>
        <div id="csv_import_result" aria-live="polite"></div>`;
      /* 파일 → textarea (FileReader, BOM 제거) 는 지금 그대로 */
      await U.modal({ title: opts.title || tt('dash.csvimport.title', 'CSV 가져오기'), body,
        actions: [{ label: tt('ui.close', '닫기'), kind: 'ghost', value: null },
                  { label: tt('dash.csvimport.run', '가져오기'), kind: 'primary', value: (dlg) => { run(dlg); return undefined; } }] });   // undefined → 닫지 않는다
    }
```
- `MoriUI.modal` 의 `actions[].value` 가 함수이고 `undefined` 를 돌려주면 닫히지 않는다(ui-kit.js `modal` 의 `if (v !== undefined) done(v)`) — 결과(가져옴 n건 · 오류 줄 · 경고 줄)를 모달 안에 보인 채 둔다. **지금 서명이 그렇다 — 끝에서 다시 확인했다(§12).**
- 결과: `U.alert(errs.length ? 'warning' : 'success', html, {html:true})` — `{n}` 은 숫자, 오류 · 경고 줄은 `escapeHtml` 뒤 `<br>` 로 잇는다(지금과 같은 escape). 실패: `U.alert('danger', tt('dash.csvimport.fail') + msg)`. `r.json()` 이 실패하면(HTML 오류 쪽) `HTTP n`.
- 요청 `POST opts.url {csv}` · `onDone` · `templateUrl` 서명은 그대로. id `csv_import_file` · `csv_import_text` · `csv_import_result` 유지(`csv_import_modal` · `csv_import_title` · `csv_import_go` · `csv_import_tpl` 은 없어진다 — tests · scripts 에 참조 없음. `tests/test_csv_import.py` 의 `csv_import` 는 파이썬 모듈 이름이다).
- [CSV 가져오기] 버튼 표시는 `_applyRiskGating` 에서(B9).

### 7-3. `showScanDiff(repo)` · `provenanceBadges(tags)` (심사 준비 것)

- `showScanDiff`: M11 의 칸을 숨겨 빌려 쓰던 것 → `U.modal({ title: \`${tt('dash.ctl.diff_title')} — ${repo}\`, body: el })` 에 `U.loading` → 결과. 결과는 `<dl class="ui-desc">`(이전 → 현재 · 신규 · 제거 · 유지 · Δ · 변경 원인) + 비결정성이면 `U.alert('danger', …)`. hex 5 · style 5 → 0. **`escapeHtml(d.prev.commit||'?').slice(0,8)` 은 escape 뒤에 자른다 — `&amp;` 같은 엔티티가 잘려 깨질 수 있다 → 자른 뒤 escape.** 제목의 `repo` 는 `MoriUI.modal` 이 escape 한다.
- `provenanceBadges`: **이번에 모양을 바꾸지 않는다**(9단계 통제 트리와 같이 본다). 부르는 곳(약 :4577)의 onclick 안 `showScanDiff('${escapeHtml(env.repo)}')` 도 9단계. 8단계는 `showScanDiff` 가 M11 없이도 돌게 하는 것까지.

---

## 8. i18n (`_DASHBOARD_I18N`, ko + en — 사전 끝에 "8단계" 블록으로 모아 더한다)

지금 자산 블록의 `tt()` 키 186개는 ko · en 모두 있다(`dash.prov.` + 값 합성 1개 제외 — `tests/test_i18n_keys.py` 대상).

### 8-1. 새 키

| 키 | ko | en |
|---|---|---|
| `dash.assets.tabs_aria` | 자산 화면 구분 | Asset views |
| `dash.assets.empty_filtered` | 조건에 맞는 자산이 없습니다. | No assets match the filters. |
| `dash.assets.col.importance` | 중요도 | Importance |
| `dash.assets.col.by_severity` | 심각도별 | By severity |
| `dash.assets.col.remediation` | 조치 | Remediation |
| `dash.assets.col.rem_state` | 조치 상태 | Remediation status |
| `dash.assets.rem_counts` | 계획 {p} · 예외 {e} | {p} plans · {e} exceptions |
| `dash.assets.host_level` | 호스트 단위 | Host-level |
| `dash.assets.sev_gt0` | {sev} 1건 이상 | {sev} ≥ 1 |
| `dash.assets.kind_pc` | PC | PC |
| `dash.assets.row_hint` | 행을 누르면 상세와 조치현황을 볼 수 있어요. | Select a row to see details and remediation status. |
| `dash.assets.refresh_busy` | {source} 수집 중… | Collecting {source}… |
| `dash.assets.refresh_done` | {source} 수집을 마쳤습니다. | {source} collection finished. |
| `dash.assets.refresh_err` | {source} 수집 오류: {msg} | {source} collection failed: {msg} |
| `dash.assets.host_missing_title` | 호스트를 찾을 수 없습니다 | Host not found |
| `dash.vuln.bulk_aria` | 일괄 조치 | Bulk actions |
| `dash.vuln.select_all` | 모두 선택 | Select all |
| `dash.vuln.select_one` | {cve} 선택 | Select {cve} |
| `dash.vuln.bulk_note` | 선택한 {n}건의 CVE에 같은 내용이 적용됩니다. | The same values apply to all {n} selected CVEs. |
| `dash.vuln.load_fail` | 기존 값을 불러오지 못했습니다. 저장하면 덮어쓸 수 있어 저장을 막았습니다. | Couldn't load the current values. Saving is disabled to avoid overwriting them. |
| `dash.vuln.partial_fail` | {ok}건 성공, {fail}건 실패 | {ok} succeeded, {fail} failed |
| `dash.risk.matrix_aria` | 위험성 평가 매트릭스 (영향도 × 발생가능성) | Risk matrix (impact × likelihood) |
| `dash.risk.cell_aria` | 영향도 {i} × 발생가능성 {l}, {s}점 {lv}, {n}건 | Impact {i} × likelihood {l}, score {s} {lv}, {n} items |
| `dash.risk.assessed_head` | 평가 완료 {a} / {t} | Assessed {a} / {t} |
| `dash.risk.prov.yes` / `.no` | 있음 / 없음 | Yes / No |
| `dash.risk.saved_toast` | 위험성 평가를 저장했습니다. | Risk assessment saved. |
| `dash.csvimport.file` / `.paste` | CSV 파일 / CSV 내용 | CSV file / CSV content |
| `dash.host.links_title` | 원본 도구에서 보기 | Open in source tool |

`kit` 이 만드는 것(사전에 손으로 넣지 않는다): `ui.status.risk_assess.{assessed,suggested,doa_accept}`.

### 8-2. 값만 바꾸는 키 (**기존 줄을 고친다** — 새 줄을 더하면 중복 키 검사에 걸린다)

| 키 | 지금 ko → 새 ko | 새 en |
|---|---|---|
| `dash.mine.hint` | 행을 더블클릭하면… → 행을 누르면 상세와 조치현황을 볼 수 있어요. | Select a row to see host details and remediation status. |
| `dash.risk.matrix_sub` | (그대로) + 마지막 문장 유지 | 그대로 |
| `dash.dyn.vuln_notice_plan` · `dash.dyn.vuln_notice_exc` | **삭제**(D2) — 값에 `<div style='…color:#9A6700'>` HTML 이 들어 있다(사전 안의 hex) | |

### 8-3. 쓰지 않게 되는 키 (다른 곳에서 쓰는지 `grep` 한 뒤 ko · en 같이 지운다)

`dash.mine.dblclick` · `dash.dyn.dblclick_vuln` · `dash.risk.dblclick_hint` · `dash.risk.open_modal`(D3) · `dash.dyn.view_vuln_detail` · `dash.dyn.cve_plan_detail` · `dash.dyn.cve_exception_detail` · `dash.dyn.notice_btn` · `dash.dyn.add_plan_btn` · `dash.dyn.add_exception_btn` · `dash.modal.plan_exists_title` · `dash.modal.open_summary_tab` · `dash.modal.action_plan` · `dash.ph.plan_example` · `dash.dyn.asset_detail.trivy` · `dash.dyn.bulk_none` · `dash.dyn.host_not_found`(제목 키로 대체) · `dash.dyn.collecting` · `dash.dyn.collect_done` · `dash.dyn.collect_err` · `dash.assets.online/offline/unknown`(→ `ui.status.host.*`, **`loadFleetStatus` 가 `dash.assets.online` · `offline` 을 쓰므로 그 둘은 남긴다**). 영어 값이 빈 글자인 `dash.dyn.cases_unit`(en `""`) 을 `{n}건` 틀에 쓰지 않게, 새 문구는 `{n}` 을 문장 안에 넣는다.

---

## 9. 공용 부품 · CSS · 역할

### 9-1. 공용 더하기 (작게 — 다른 화면에 영향 없게)

| 파일 | 더할 것 | 이유 |
|---|---|---|
| `kit` | STATUS `risk_assess`(§0-8) · (선택) ICONS `action_download` · `action_upload` | |
| `js/ui-kit.js` | **없음.** 머리 체크박스는 표를 그린 뒤 자산 코드가 `th` 에 넣는다(§5-2) | 공용 표를 지금 다른 작업이 쓰고 있다 — 서명을 건드리지 않는다. `columns[].headHtml` 을 더하고 싶으면 9단계(심사 준비도 일괄 선택이 있다)에서 한 번에 |
| `css/components.css` | `.ui-tabs .cnt { margin-left: 6px; font-size: 12px; font-weight: 600; color: var(--gr-muted); }` `.ui-tabs [aria-selected="true"] .cnt { color: inherit; }` | 가이드 · 계정 탭도 쓸 수 있는 공용 조각(pages §7 의 8번 `.tabs` + `.cnt`) |
| `css/dashboard.css` | "자산 현황 (8단계)" 블록 — **토큰만**: `#tab_assets .asset-tabs` · `.asset-actions` · `.asset-meta` · `.asset-group` · `.asset-mine-sum` · `.asset-links` · `.asset-remed` · `.host-desc` · `.risk-matrix*` · `.risk-cell(.t-*)(.accepted)` · `.risk-legend` · `.risk-doa` · `dialog.ui-modal.vuln-list` · `.vuln-bulk` · `.csv-preview-wrap` · `.m-section:empty` | |
| `css/dashboard.css` 삭제 | `.asset-sub-nav*`(:89-91, :119) · `.asset-search-bar*`(:93-97) · `.asset-search-count`(:98). **`.badge.online/offline/unknown`(:32-35) · `.modal-overlay`(:233) · `.icon-btn` · `.dl-pill` · `.inp` 는 남긴다** — 심사 준비 · 프로필 모달 · `pdca_do_modal` 이 아직 쓴다(`grep` 으로 확인 뒤 9단계에서) | |
| `tpl/design_preview.py` | `risk_assess` 배지 3종 · 위험 매트릭스 칸 견본(4톤 × 수용/비수용) | 테마 4색에서 칸 대비 확인 |

### 9-2. 죽은 코드 · 정리 대상

| 무엇 | 어디 | 처리 |
|---|---|---|
| `planCell` · `exCell` · `sevColor`(쓰지 않음) | `renderTrivyTable` :1864-1892 | 삭제 |
| M2 · M5 와 그 함수 · 리스너 · `_planHostId` · `_planHostname` | :1922-1936 · :2071-2087 · :2541-2555, `tpl/dashboard.py` :176-201 · :286-299 | 삭제(D2) |
| `_getOwnerData` | :1810 | `exCell` 이 없어지면 `downloadAssetsCSV` 만 쓴다 — 남김 |
| `_hostRiskScore` · `_importanceForHost` | :1798-1808 | B2 뒤 부르는 곳 0 → 삭제 |
| `RISK_LEVEL_COLORS` · `_RISK_LV_EN` · `_AXIS_EN` · `_locLevel` · `_locAxis` | :2189-2200 | 삭제. **`_IMPL_EN` · `_locImpl` 은 심사 준비(약 :3761)가 쓴다 → 남긴다** |
| `_riskBadge` · `window._riskBadge` | :2203-2210 | 본문을 `U.statusBadge('risk', …)` 를 돌려주는 얇은 함수로(서명 `(level, small, score)` 유지). 부르는 곳이 없어지면 9단계 끝에 삭제 |
| `_MINE_IMP_COLOR` | :1629 | 삭제 |
| `_kv` | :1669 | 삭제(`.ui-desc`) |
| `WAZUH_URL` | :1787 | 홈(약 :636) · 알림(약 :1031)이 쓴다 → 남김. `FLEET_URL` 등 4개 상수는 자산 블록 가운데에 있다 — 위치 그대로 |
| `_pgApply` 호출 4곳 | :1859 · :1918 · :2065 · :2452 | 삭제. 함수 · `window._pgSize` · `_pgGo` 는 9단계(약 :3046) |
| `_ensureCsvImportModal` | :5229 | 삭제 |
| `window.` 대입 | :61-64(`openOwnerModal` · `openPlanModal` · `closePlanModal` · `closeOwnerModal`) · `_updateVulnBulkCount` · `_toggleVulnBulkAll` · `openVulnBulkAction` · `_riskRecalc` · `saveRiskAssessment` · `saveRiskDoa` · `openRiskCellModal` · `closeRiskMatrixModal` | 인라인 처리기가 사라지면 삭제. **남길 것**: `switchAssetTab` · `loadAssets` · `filterAssetTable` · `downloadAssetsCSV` · `onDemandRefresh` · `renderMyServers` · `openHostDetail` · `closeHostDetail` · `openRiskModal` · `closeRiskModal` · `openRiskLevelModal` · `closeRiskBucketModal` · `openRiskMatrixModal` · `loadRiskMatrix` · `loadRiskDoa` · `shortcutMyServers`(계정 메뉴 템플릿이 부른다) · `openCsvPreview` · `openCsvImport` · `importAssetOwnersCsv` · `showScanDiff` · `provenanceBadges` · `_isMyAsset` · `_canAssessRisk` · `_applyRiskGating` |
| DOMContentLoaded 리스너 3개(약 :2512 · :2541) | 담당자 저장 · 계획 저장 · 취약점 저장/해제 | 자산 블록 안의 일반 함수 + `_dlgInit` 뒤 한 번 붙이기로 정리(스크립트가 `</body>` 앞에 있어 DOM 이 이미 있다 — 다른 블록이 그렇게 한다) |
| 해시 딥링크 리스너(약 :2496-2510) | 자산 블록 한가운데 | **건드리지 않는다**(셸 것). 자산 코드를 다시 짤 때 지우지 않게 주의 |

### 9-3. 역할별 동작 — 바뀌면 안 되는 것

| 무엇 | admin | security | monitor · helpdesk · user | auditor | 근거 |
|---|---|---|---|---|---|
| 자산 탭 메뉴 | ○ | ○ | ○ | ✕(`allowed_tabs` 에 없음) | `/auth/me` |
| PC · 서버 · 취약점 · 내 서버 표, 호스트 상세, 취약점 목록 | ○ | ○ | ○ | — | 화면 게이트 없음 |
| 위험성 매트릭스 카드 `#risk_matrix_card` | ○ | ○ | ✕ | — | `_applyRiskGating` |
| DoA 저장 | ○ | 읽기만 | — | — | `_renderDoaCtl` + 서버 admin |
| 취약점 목록의 위험등급 열 · [평가] | ○ | ○ | ✕ | — | `_canAssessRisk()` |
| 위험 구간 모달의 [평가] | ○ | ○ | ✕(홈 히어로도 위험 역할만 연다) | — | 〃 |
| 위험 평가 모달의 "산정 근거" | ○ | **✕** | — | — | `_currentUserRole === 'admin'` |
| 조치 계획 · 예외(개별 · 일괄), 담당자 수정, 새로고침(수집) | ○ | ○ | ○ | — | 화면 · 서버 게이트 없음(§0-5 보안 메모) |
| 호스트 상세 "로컬 계정" | 계정 열람 역할(`account_view_roles`, 기본 admin · security) | 〃 | ✕ | — | `_canViewAccounts()` + 서버 `_require_gov` |
| 호스트 상세 "특권/sudo 승인 요청"(서버만) | ○ | ○ | ○ | — | 서버 로그인만 |
| [CSV 가져오기] | ○ | ○ | **지금 보임(눌러서 403) → 숨김(B9)** | — | 서버 `require_admin_or_security` |
| CSV 내보내기 | ○ | ○ | ○ | — | |

---

## 10. 테스트

### 10-1. 단위 (`tests/`)

| # | 파일 | 검사 |
|---|---|---|
| T1 | `test_dashboard_render.py` — `test_assets_fragment_clean_and_ids_kept`(5 · 6단계 것과 같은 꼴) | `_TAB_ASSETS_HTML` 에 hex 없음 · `style=` 없음 · `on\w+=` 없음, §1-3 "유지" id 전부, `role="tablist"` · `role="tabpanel"` 4개, `risk_matrix_card` 가 `class="card hidden"` 으로 시작 |
| T2 | 〃 `test_asset_modals_are_ui_modal` | `<dialog id="X" class="ui-modal…"` — `owner_modal` · `vuln_list_modal` · `vuln_action_modal` · `risk_modal` · `risk_bucket_modal` · `host_detail_modal` · `report_preview_modal`, 각 `aria-labelledby` 가 실제 id, §5 의 폼 id 전부. `plan_modal` · `vuln_plans_notice_modal` · `risk_matrix_modal` 은 **없음**. 그 구간에 hex · `style=` · `on\w+=` 없음. `modal-overlay` 남은 개수 = 2(`profile_modal` · `pdca_do_modal`) |
| T3 | 〃 `test_key_js_functions_in_external` 에 더하기 | §1-3 의 유지 함수 이름. `getElementById('fleet_total')` 이 **없음**(B1) |
| T4 | `test_ui_kit.py` | `risk_assess` 3값 + ko/en, `test_unified_rules` 두 줄(§0-8) |
| T5 | `test_i18n_keys.py` · `test_i18n_parity.py` | §8-1 키 ko · en 짝, `{…}` 자리표시자 이름이 ko · en 에서 같음, 사전 값에 `style=` · hex 가 없음(삭제한 `vuln_notice_*` 회귀 방지) |
| T6 | `test_georu_palette.py` | 자동(자산 블록의 hex 가 줄어든다 — 실패하면 안 됨) |
| T7 | `test_api_server.py:589-594` | 그대로 통과(`assets_mine_section` · `renderMyServers`) |
| T8 | JS 정적 검사(파이썬으로 dashboard.js 를 읽음) | 자산 블록 구간("Asset Collection Board" ~ "Compliance PDCA")에 `alert(` · `confirm(` · `prompt(` · `onclick=` · `ondblclick=` · `style="` 0건(`openPdcaDoModal` 구간은 9단계까지 예외 목록) |

### 10-2. 헤드리스 클릭 시나리오 — **옮기기 전에 먼저 더한다** (`scripts/ui_scenarios_check.py`, 22번부터)

원칙: 데모 서버 + **쓰기는 한 건도 보내지 않는다.** `Session._on_request` 가 GET 이 아닌 요청을 오류로 잡는다(탭 전환 감사 로그만 허용). 저장 버튼은 누르지 않거나, 누를 때는 `page.route` 로 가로채 200 을 돌려주고 `s.local_writes` 로 센다(5단계 `_AccountsMock` 방식). `window.alert/confirm/prompt` 는 `__nativeCalls` 로 잡는다(`_acc_native_calls`).

**지금 코드(div 오버레이)와 옮긴 뒤(`<dialog>`) 모두에서 통과해야 하므로** 열림 판정을 도우미 하나로 쓴다:

```python
def _shown(page, sel: str) -> bool:        # div.modal-overlay(display:flex) · <dialog>(open → display:block) 둘 다
    return page.evaluate("(s) => { const e = document.querySelector(s); return !!e && getComputedStyle(e).display !== 'none'; }", sel)
def _wait_shown(page, sel, want=True): page.wait_for_function("([s, w]) => { const e = document.querySelector(s); return (!!e && getComputedStyle(e).display !== 'none') === w; }", arg=[sel, want])
```
행 열기는 `_open_row(page, row)` = 옮기기 전 `dblclick`, 옮긴 뒤 `click`(전환 날 한 줄 수정 — 또는 `ASSETS_V2 = page.evaluate("!!document.querySelector('#asset_sub_tabs')")` 로 가른다). 닫기는 옮기기 전 `page.evaluate("closeX()")`, 옮긴 뒤 Esc(`_press_escape_closes`) + [취소] 둘 다.

| # | 시나리오 | 단계 · 기대 |
|---|---|---|
| **S1** `22 assets load` | 자산 탭이 그려진다 (**B1 회귀 방지 — 지금 작업 트리에서는 실패해야 정상**, B1 을 고치면 통과) | `open_ui('#assets')` → `#fleet_table table` 행 3 · `switchAssetTab('zabbix')` 행 7 · `'trivy'` 행 5 · `#assets_status` 에 "오류" 없음 · `pageerror` 0 · `#fleet_search_team` 옵션 ≥ 1 + 전체 · `#zabbix_search_category` 옵션 = 분류 5 + 1 |
| **S2** `23 assets filter` | 하위 탭 · 걸러내기 | 탭 4개 전환(구역 하나만 보임, 옮긴 뒤 `aria-selected` · 화살표 키) · 호스트명 `web` 입력 → 서버 2행 + 개수 "2 / 7" · 상태 `offline` → PC 1행 · "내 자산만" → admin 담당 3대 중 서버 3행 · 심각도 `critical` → 2행 · 날짜 범위 → 행 수 = `/assets` 로 직접 센 값 · `switchAssetTab('mine')` → 행 3(`assigned_servers`) · 묶음 기준 5종 전환 |
| **S3** `24 host detail chain` | M9 → M3 | 서버 표 `db-primary` 행 열기 → `#host_detail_modal` 보임 · 제목 = 호스트명 · "조치현황 (미조치 2건)"(`/dashboard/host-remediation/db-primary` 로 직접 받아 대조) · [수정] → `#owner_modal` 보임 + `owner_modal_owner.value == 'DBA'` · `owner_modal_importance.value == '상'` · 카테고리 · 중요도 줄 보임 / 예외 줄 숨김 · **[취소]** → M3 닫힘 · M9 는 그대로 열려 있음 · 닫기 → 둘 다 닫힘. PC(`ops-win-01`)로 한 번 더: 카테고리 · 중요도 줄 숨김. 요청 중 쓰기 0 |
| **S4** `25 vuln list chain` | M4 → M6(계획 · 예외 · 일괄) → 취소 | 취약점 표 `web-server-01` 열기 → `#vuln_list_modal` 보임 · 행 2 · 위험등급 열 있음(admin) · [조치 계획] → `#vuln_action_modal` 보임, 계획 구역 보임 / 예외 구역 숨김, 제목 "조치 계획 작성" · 취소 → M4 그대로 · [조치 예외] → 예외 구역 보임, [예외 해제] 숨김(예외 없음) · 취소 · 체크 0건에서 [일괄 조치 계획] → (옮기기 전) `alert` 1번 / (옮긴 뒤) 버튼 `disabled` · 체크 2건 → 개수 "2" · 머리 체크 `checked` · [일괄 조치 예외] → 제목 "일괄 조치 예외" · 취소 · 쓰기 0 |
| **S5** `26 risk chain` | 매트릭스 → M8 → M7, M4 → M7 | 취약점 탭: `#risk_matrix_card` 보임 · (옮기기 전) [매트릭스 열기] → M1 / (옮긴 뒤) 카드 안 격자 · 9점 칸 숫자 = `matrix[0][2]`(4) · 칸 누름 → `#risk_bucket_modal` 보임 · 제목에 "(4)" · 행 4 · [평가] → `#risk_modal` 보임 · `risk_impact.value == '3'` · `risk_likelihood.value == '3'` · `#risk_modal_grade` 에 "9" · 영향도를 `1` 로 바꾸면 "3" + 등급 글자가 바뀜(계산 표시) · "산정 근거" 보임(admin) · 취소 · 등급 칩 "높음" → 행 2 · M4 의 [평가] → M7 · 취소. 0건 칸(`matrix[2][0]`)은 눌러도 아무것도 열리지 않음. 쓰기 0 |
| **S6** `27 csv preview / import` | M10 · M11 | [CSV 내보내기](서버) → `#report_preview_modal` 보임 · 머리 14칸 · 행 7 · `#report_preview_download` 의 `href` 가 `/assets?format=csv&source=zabbix` · PDF 링크 숨김 · 닫기 · 취약점 [CSV 내보내기] → 행 5 · `download` 이름 `mori-trivy-filtered-…csv` · 닫기 · [CSV 가져오기] → 가져오기 상자 보임 · 양식 링크 `href` = `/assets/owners/import-template.csv` · 빈 채 [가져오기] → "CSV 내용이 비어 있습니다" + **요청 0** · 닫기 |
| **S7** `28 assets roles` | 역할(가짜 `/auth/me` — 6단계 `_fake_me`) | `monitor`: `#risk_matrix_card` 숨김 · 취약점 목록에 위험등급 열 · [평가] 없음 · [CSV 가져오기](옮긴 뒤) 숨김 · 호스트 상세에 `#host_detail_acct` 없음 · `/accounts/host/` 요청 0. `security`: 매트릭스 보임 · `#doa_input` 없음(읽기 전용 글자) · 위험 평가 모달에 "산정 근거" 숨김. `admin`: `#doa_input` 있음 |
| **S8** `29 assets saves (mocked)` | 저장 흐름 — 전부 가로챔 | `page.route` 로 `PUT /vulnerabilities/*/plan` · `…/exception` · `DELETE …/exception` · `PUT …/risk` · `POST /assets/owners` · `PUT /settings/risk` · `POST /assets/refresh` 를 200 으로. ① M6 계획 저장 → 가로챈 본문이 `{plan_text, plan_target_date, plan_updated_by}` · M6 닫힘 · **M4 는 열린 채 다시 그려짐**(예외 없음 — `InvalidStateError` 회귀 방지) ② 일괄 2건 → PUT 2번, 순서대로 ③ 가짜 `/assets`(예외 있는 취약점) → [예외 해제] → 확인 상자 [취소] → DELETE 0 → 다시 [확인] → DELETE 1 · 네이티브 `confirm` 0번(옮긴 뒤) ④ M7 저장 → 본문 8필드 · **목록이 같은 호스트로 남음(B4)** ⑤ M3 저장 → 서버 본문에 `hostname` · `owner` · `team` · `category` · `importance`, **`exception_until` · `exception_reason` 키가 없음(B17)**, PC 면 `category` · `importance` 키도 없음 ⑥ DoA 저장 → `{doa: n}` ⑦ 새로고침 → `{source:'fleet'}` + 결과 띠. 끝에 `s.local_write_seen` = 기대 수 |
| **S9** `30 assets fake data` | 가짜 `/assets` · risk-summary (5단계 `_AccountsMock` 방식) | 25행(쪽 넘김 3쪽 · 쪽을 넘겨도 선택 유지 · "모두 선택" = 전체) · 조치 상태 5종 배지가 `_remState` 대로 · `<img src=x onerror=…>` · `x');window.__xss=1;//` 를 호스트명 · 담당자 · 팀 · 분류 · CVE · 패키지 · 계획 글자 · 예외 사유 · `vuln_id` 에 넣고 표 · 호스트 상세 · 취약점 목록 · 조치 모달 · 위험 모달 · CSV 미리보기를 열어 `_acc_no_xss` · `/assets` 503 → 실패 띠 + [다시 시도] · risk-summary 500 → 위험점수 열 `-` + 매트릭스 칸 실패 띠 · 평가된 항목(`assessed:true`) · `doa_accept:true` 의 배지 |
| **S10** `31 assets english` | `lang='en'` | 탭 · KPI · 표 머리 · 모달 5종 · 매트릭스에 한글 0(데이터 값 — 분류 "웹 서버" · 팀 · 담당자 — 는 예외 목록) · 위험 구간 제목이 "Very high" · 상태 배지 "Online" |
| 기존 **19 · 20 · 21** | 홈 → M7 · M8 | `closeRiskModal()` · `closeRiskBucketModal()` 이름과 `display` 판정이 그대로라 **고치지 않아도 통과해야 한다**(§6-1). D4 로 M8 을 닫지 않게 되므로 19번의 순서(히어로 행 → M7 닫기 → 등급 칩 → M8 닫기)는 영향 없음 |

순서: **S1 ~ S7 을 지금 코드에 맞춰 먼저 넣는다**(S1 은 B1 을 고친 직후부터 통과). S8 ~ S10 은 옮기면서. `scripts/dashboard_headless_check.py` 는 손대지 않아도 되지만, 자산 탭 전환 뒤 `pageerror` 0 을 이미 본다 — `MoriUI` 없는 대체 경로가 예외를 던지지 않는지 여기서 걸린다.

### 10-3. 손으로 볼 것 (컨펌 캡처 전)

테마 4색 × (PC · 서버 · 취약점 · 내 서버 · 호스트 상세 · 취약점 목록 · 위험 평가) / 390px(모달이 아래 시트로, 취약점 목록 표 가로 스크롤) / 키보드만으로 "취약점 탭 → 행 → 목록 → [평가] → Esc → Esc" / axe(자산 탭 + 모달 3종) 위반 0.

---

## 11. 위험 (중요한 순서)

| # | 위험 | 막는 법 |
|---|---|---|
| **R1** | **B1 — 지금 작업 트리에서 자산 탭이 죽어 있다.** 8단계 명세 · 시나리오를 "지금 동작"에 맞추려 해도 화면이 안 뜬다. | 순서 0 에서 10줄만 먼저 지운다(6단계 담당 또는 구현자 A). S1 로 고정 |
| **R2** | **쌓임 뒤집힘**(§6-5 규칙 5). 부모를 먼저 `<dialog>` 로 바꾸면 자식이 가려져 "눌러도 아무 일도 없다". | 잎 먼저. S3 ~ S5 가 "자식이 보인다"를 `elementFromPoint` 로도 확인(가운데 점의 최상위 요소가 자식 모달 안인지) |
| **R3** | **저장 뒤 `showModal()` 중복 → `InvalidStateError`** — 저장은 됐는데 화면이 예외로 멈춘다. | `_dlgOpen` 의 `open` 확인 + S8 ① |
| **R4** | **담당자 수정이 다른 값을 지우거나 굳힌다**(B17 예외 기한 · B18 중요도 · 줄 숨김을 `hidden` 으로 바꿀 때 저장 리스너의 `style.display` 판정). 증적 데이터 손실 — 지금도 있는 버그라 **0 단계에서 B1 과 같이 먼저 고치는 것을 권한다.** | S8 ⑤ 가 본문을 키 단위로 대조 |
| **R5** | **일괄 선택이 바뀐다.** `MoriUI.table` 로 옮기면 "모두 선택"이 보이는 쪽만 고르게 되기 쉽다 → 사용자는 30건을 골랐다고 믿는데 10건만 적용. | `Set` + "그 호스트의 모든 취약점". S9 가 25행에서 확인. 일괄 모달에 "선택한 n건" 을 크게 |
| **R6** | **숫자가 바뀐다**: B2(위험점수 2건 상승) · 조치현황 묶음 색(예외 만료 ↔ 기한 초과) · 호스트 상태 글자(`online` → "온라인"). | ✋ 컨펌 때 앞뒤 표로 보여 준다. 계산식은 서버 것 |
| **R7** | **`_riskSummary` 를 두 화면이 쓴다**(홈 히어로 · 자산). 한쪽이 `map` 없이 덮으면 `openRiskModal` 의 정보 줄이 `vuln_id: …` 로 떨어진다. | `loadRiskMatrix` 한 곳에서만 채우고 홈(약 :441)도 그 함수를 부르게 — **홈 블록은 6단계 소유**라 구현자 A 가 맞춘다. 못 맞추면 지금처럼 두 곳이 같은 꼴(`items` + `map`)로 채운다 |
| **R8** | **`openReportPreview`(9단계)가 M10 껍데기 변경으로 깨진다** — `style.display='flex'` 를 `<dialog>` 에 쓰면 뒤 배경 없이 문서 흐름에 그려진다. | §7-1 에서 같이 바꾼다. 심사 준비 리포트 카드 → 미리보기 → PDF 링크를 S6 에 한 줄 더한다 |
| **R9** | **행 클릭으로 바꾸면(D1) 글자를 긁어 복사하려다 모달이 열린다.** | `onRowClick` 안에서 `if (String(window.getSelection())) return;` |
| **R10** | **언어 전환이 열린 모달을 못 따라간다.** `onLangChange` → `loadAssets` 는 표만 다시 그린다. 정적 `data-i18n` 은 `applyI18n` 이 바꾸지만 JS 가 넣은 제목 · 본문은 옛 언어. | 지금도 같다. 열려 있는 모달은 닫는다(`document.querySelectorAll('dialog.ui-modal[open]')` 중 자산 것) — 가장 단순. ✋ 알림 |
| **R11** | **다른 작업과 겹침**: dashboard.js 홈 블록(6단계 마무리) · 공용 kit. | §12 의 파일 · 함수 나눔. 8단계는 `ui-kit.js` 서명을 바꾸지 않는다 |
| **R12** | 서버 쓰기 권한 없음(§0-5 보안 메모)이 개편으로 "더 잘 보이게" 된다 — [조치 계획] 버튼이 또렷해진다. | 화면 규칙은 그대로. 별도 이슈로 올린다(7단계) |

---

## 12. 작업 순서 · 세 사람으로 나누기

파일 · 함수가 겹치지 않게 나눈다. **B · C 는 dashboard.js 의 자기 함수만**, 그 밖의 파일은 모두 A.

| | **구현자 A — 틀 · 부품 · 번역 · 테스트 + 목록 화면** | **구현자 B — 취약점 · 위험 (모달 M4 · M6 · M7 · M8)** | **구현자 C — 호스트 상세 · 담당자 · CSV (M3 · M9 · M10 · M11)** |
|---|---|---|---|
| 파일 전담 | `kit` · `css/components.css` · `css/dashboard.css` · `tpl/screens/assets.py` · `tpl/dashboard.py`(자산 모달 마크업 **전부** — B · C 가 §5 대로 요청) · `tpl/design_preview.py` · `i18n.py`("8단계" 블록 하나) · `tests/*` · `scripts/ui_scenarios_check.py` | (없음 — dashboard.js 만) | (없음 — dashboard.js 만) |
| dashboard.js 함수 | 위임 리스너 · `_dlgInit/_dlgOpen/_dlgClose` · `_assetTable`(§1-4 · §6-2 · §3-1), `switchAssetTab` · `loadAssets` · `_renderAssetKpis` · `_renderAssetCounts` · `_assetKpiFilter` · `filterAssetTable` · `_populate*` · `_updateSearchCount` · `renderAssetTable` · `_ASSET_TABLE_CFG` · `renderMyServers` · `_mineRow` · `_renderMineTables` · `_myServersVulnBanner` · `_isMyAsset` · `onDemandRefresh` · `downloadAssetsCSV` · `shortcutMyServers` · `_applyRiskGating`(약 :3466) · `window.` 대입 정리(:55-64) | `renderTrivyTable` · `_hostRisk`(새) · `_vulnBulkBarHtml` · `_updateVulnBulkCount` · `_toggleVulnBulkAll` · `openVulnBulkAction` · `_renderVulnListBody` · `openVulnListModal` · `closeVulnListModal` · `_refreshVulnList`(새) · `_remState`(새) · `openVulnActionModal` · `closeVulnActionModal` · 취약점 저장/해제 리스너 · `_riskBadge` · `loadRiskMatrix` · `loadRiskDoa` · `_renderDoaCtl` · `saveRiskDoa` · `openRiskMatrixModal` · `_riskBucketRows` · `_openRiskBucket` · `openRiskLevelModal` · `openRiskCellModal` · `closeRiskBucketModal` · `_refreshRiskBucket`(새) · `_levelForScore` · `renderRiskMatrix` · `_riskRecalc` · `openRiskModal` · `closeRiskModal` · `saveRiskAssessment` · M2 · M5 함수 삭제 | `_hostFromCache` · `_kv` · `_hostDeepLinks` · `openHostDetail` · `closeHostDetail` · `_remedBucket` · `_renderRemediation` · `_ownerForHost` · `_getOwnerData` · `openOwnerModal` · `closeOwnerModal` · 담당자 저장 리스너 · `_renderCsvPreviewBody` · `openCsvPreview` · `closeReportPreview` · `openReportPreview` 의 본문 그리기(9단계 담당과 합의) · `_ensureCsvImportModal`(삭제) · `openCsvImport` · `importAssetOwnersCsv` · `showScanDiff` |
| 서로 기대는 것 | B · C 에게 주는 것: `_dlgOpen/_dlgClose` · `_assetTable` · kind `risk_assess` · 모달 마크업(id 는 §5) · i18n 키 · `#assets_notice`. B 의 `renderTrivyTable` 은 A 의 `filterAssetTable` 이 부른다(서명 `(rows, containerEl)` 유지) | A 에게 기대는 것: 위 계약. C 에게 주는 것: `openRiskModal` · `openVulnListModal` 서명 그대로 | A 에게 기대는 것: 위 계약. A 의 표가 `openHostDetail(hostname)` 을 부른다(서명 유지). B 와는 `_riskSummary` 만 읽는다 |

순서(단계마다 합칠 수 있다):

0. **(A 또는 6단계 담당) B1 고치기** — `loadAssets` 의 죽은 10줄 삭제. 한 커밋, 지금 바로. → 자산 탭이 다시 뜬다.
1. **(A) 안전망** — 시나리오 S1 ~ S7 을 **지금 코드**에 맞춰 넣는다(`_shown` · `_open_row` 도우미). T3 의 B1 검사. 전부 초록인 것을 확인하고 시작. 화면 변화 없음.
2. **(A) 공용 조각** — `kit`(`risk_assess`) · `components.css`(`.ui-tabs .cnt`) · `dashboard.css` 자산 블록 · 미리보기 쪽 견본 · T4 · i18n 새 키(§8-1 — 쓰지 않는 키는 `test_i18n_parity` 가 막지 않는지 확인, 막으면 3 과 같이). 화면 변화 없음 → ✋ 미리보기 쪽에서 매트릭스 칸 · 배지 컨펌.
3. **(A) 도우미 + 잎 모달 마크업** — `_dlgInit/_dlgOpen/_dlgClose` · `_assetTable`, `tpl/dashboard.py` 의 M3 · M6 · M7 · M10 을 `<dialog>` 로 ‖ **(B) M6 · M7 동작**(§5-2 · §5-3) ‖ **(C) M3 · M10 · CSV 가져오기 · `showScanDiff`**(§5-4 · §7). **마크업과 동작은 모달 단위로 같이 합친다**(인라인 처리기가 사라지는 순간 위임이 있어야 한다). 이 시점에 부모는 아직 `div` — S3 ~ S6 통과.
4. **(A) 부모 모달 마크업 M4 · M8 · M9** ‖ **(B) 취약점 목록 · 위험 구간 · 위험 매트릭스 카드 · 취약점 표**(§4 · §5-2 · §5-3, M1 · M2 · M5 삭제) ‖ **(C) 호스트 상세**(§5-1). S8 · S9 추가.
5. **(A) 탭 틀 · 목록 표** — `_TAB_ASSETS_HTML` 교체 + `switchAssetTab` · `loadAssets` · KPI · PC/서버/내 서버 표 · 새로고침 · 내보내기(§1 · §2 · §3). D1(행 클릭)이 여기서 켜진다 → 시나리오의 `_open_row` 전환. T1 · T2 · T8 · S10.
6. **(셋 다) 죽은 코드 · CSS · i18n 정리**(§9-2 · §8-3) → `bash scripts/check.sh` · `python -m unittest tests.test_dashboard_render tests.test_ui_kit tests.test_i18n_keys tests.test_i18n_parity tests.test_georu_palette tests.test_api_server` · 헤드리스 2종 · `scripts/ui_scenarios_check.py`(1 ~ 31).
7. ✋ 사용자 컨펌 — D1 ~ D9 · R6 의 숫자 변화 · 역할 3종(admin · security · monitor) 화면을 나란히.

두 사람이면 B 와 C 를 합친다(순서는 같다). 3 과 4 는 B · C 가 서로 기다리지 않는다.

### 공용 부품 서명 — 끝에서 다시 확인한 것 (작성 시점 `js/ui-kit.js` 283줄)

`window.MoriUI = { esc, t, icon, statusMeta, statusLabel, statusBadge, chip, kpi, kpis, stepper, progress, empty, loading, alert, errorInto, table, modal, confirm, backdropClose }`

| 부품 | 서명 (이 명세가 기대는 부분) |
|---|---|
| `statusBadge(kind, value, {small, label, title})` | `label` 은 escape 된다. `data-status="kind:value"` 가 붙는다(시나리오가 읽는다). 소문자 값은 대문자로 한 번 더 찾는다 |
| `chip(text, {label})` | escape 됨 |
| `kpi({label, value, unit, sub, tone, icon, attrs, progress})` | `attrs` 가 있으면 `<button type="button">` — `aria-pressed` 는 `attrs` 문자열에 넣는다 |
| `progress(pct, {label, tone, small})` | 네이티브 `<progress>` |
| `table(el, columns, {rows, pageSize, sizes, empty, onRowClick, caption})` → `{setRows(rows, keepPage, {empty}), setPage, render, setColumns(cols, {empty, caption})}` | `columns[]`: `{key, label, labelKey, render, value, num, sortable, cls}`. **`onRowClick` 은 행 안 모든 클릭에 돈다.** 10행 이하면 쪽 넘김 숨김 |
| `modal({title, body(HTML 또는 Node), size:'lg', danger, actions:[{label, kind, value}], dismissible})` → `Promise` | `value` 가 함수면 `value(dlg)`, **`undefined` 를 돌려주면 닫지 않는다** |
| `confirm({title, body, html, danger, okLabel, cancelLabel})` → `Promise<boolean>` | |
| `alert(tone, body, {title, html})` · `errorInto(el, message, retry)` · `loading(lines)` · `empty(text)` · `backdropClose(dlg, close)` | |

6단계가 넣은 것: `_canOpenTab(tab)` · `_gotoTab('assets:trivy')`(→ `switchTab` + `switchAssetTab`) · `_gotoAttr` · kind `collector` · `.ui-seg` · `.ui-check(s)` · `ui.step.*` — 자산 탭은 `_gotoTab` 의 도착지로만 관련된다(`switchAssetTab` 서명 유지가 조건).
