# MORI 화면별 georu 개편 분석 (Phase 4 준비)

> 작성: 2026-11-28 · 브랜치 `feature/design-system` · 상위 계획: [redesign-georu-plan.md](redesign-georu-plan.md) §1 · Phase 4
> 목적: 모든 화면(사용자 대시보드 7탭 · 관리자 콘솔 6탭 · 로그인 · 가입 요청 · 오류 쪽)을 화면 단위로 쪼개, georu 컴포넌트로 옮기는 순서와 범위를 정한다.

## 0. 기준과 측정 방법

- **기준 소스 = git `HEAD`(c89c352)**. 작성하는 동안 다른 작업(Phase 1·3: `tokens.css` · `scripts/recolor_georu.py` · 템플릿/CSS 수정)이 작업 트리를 바꾸고 있었다. 그래서 줄 번호와 개수는 모두 `git show HEAD:<path>` 기준이다. 아래 `파일:줄` 인용도 HEAD 기준이다.
- 경로 줄임: `js/dashboard.js` = `src/mori_soc/api/static/js/dashboard.js`, `js/console.js`, `css/*.css` 도 같은 폴더. `tpl/` = `src/mori_soc/api/templates/`.
- **hex 개수**: 정규식 `#[0-9a-fA-F]{6}\b | #[0-9a-fA-F]{3}\b` 로 센 값. `rgba(...)` 토스색(콘솔 JS 8 · CSS 22)과 `el.style.x = …` 대입은 넣지 않았다.
- **인라인 style 개수**: 리터럴 `style=` 의 개수(템플릿 속성 + JS 문자열 안 마크업).
- **화면별로 나눈 방법**: 템플릿은 화면 파일(`tpl/screens/<화면>.py`, `console_tabs.py` 의 `_ATAB_*` 상수)과, `tpl/dashboard.py` 안 모달 블록을 쓰는 화면에 붙였다. JS는 최상위 함수의 줄 범위를 화면에 붙였다(아래 각 절에 범위를 적음). 검산: dashboard.js 합계 1,036 hex(전부 배정), console.js 223 hex(전부 배정), dashboard.py 159, console_tabs.py 18이 모두 맞는다. 여러 화면이 같이 쓰는 헬퍼는 "공통"으로 따로 셌다.
- **데이터 양**: http://localhost:18000 데모(admin)에서 GET 으로 확인. 호스트 PC 3 · 서버 7 · Trivy 행 5 · 경보 8 · 인시던트 0 · PDCA 점검 26 · SoA 93행 · 미조치 20 · `/controls/tree` 32KB · 통합 로그 8건이다. **운영 데이터는 이보다 몇십 배 클 수 있으므로** 표는 모두 페이지 넘김을 전제로 한다.

### HEAD 전체 수치 (파일 단위)

| 파일 | hex | `style=` | 줄 |
|---|---|---|---|
| js/dashboard.js | 1,036 | 995 | 4,917 |
| js/console.js | 223 | 198 | 2,308 |
| tpl/dashboard.py (셸 + 모달 20개) | 159 | 177 | 544 |
| tpl/screens/*.py (7개) | 151 | 222 | 601 |
| tpl/console.py · console_tabs.py | 14 · 18 | 16 · 56 | 138 · 349 |
| tpl/auth_pages.py | 47 | 14 | 172 |
| css/dashboard.css · console.css | 18 · 15 | — | 268 · 205 |

---

## 1. 공통 셸 (모든 화면이 함께 씀)

### 1-A. 사용자 대시보드 셸: `tpl/dashboard.py`
- **블록**: 상단 바(브랜드 · 탭 7개 `#main_tabs_nav` dashboard.py:38-46 · 포털 링크 · 새로고침 · 계정 메뉴 `#account_menu` :50-66), 모달 20개(:68-462), 모바일 하단 탭 `#bottom_nav`(:463, 버튼 12개), NLQ 떠 있는 버튼과 대화상자(:500-516).
- **JS**: `switchTab` js/dashboard.js:134, `applyRoleBasedTabs` :4755(`/auth/me` → `allowed_tabs` 로 탭 숨김), 탭 드래그 정렬 `_initTabReorder` :4723, 프로필 `saveProfile` :4822(`/auth/profile`), NLQ `runNlqQuery` :846(`/interpret`), `renderNlqResult` :879, 페이지 넘김 `_pgApply` :183, `initialize` :4902.
- **수치(공통 몫)**: hex 85 · style 60 (dashboard.js 1-243 · 811-919 · 3031-3069 · 4704-4917, dashboard.py 1-67 · 79-99 · 196-222 · 463-544). 여기에 CSV 미리보기·가져오기 공용 모달(js 4482-4646) hex 35 · style 27이 더 있다.
- **문제**
  - **모달 방식이 셋이다**: 네이티브 `<dialog>` 7개(overview · info · nlq_guide · evidence · triage · incident · nlq_fab), `div.modal-overlay` 14개(plan · profile · owner · vuln_list · … · host_detail, 그리고 screens/incidents.py:33 · assets.py:79), JS 가 직접 만드는 오버레이(`_ensureCsvImportModal` js:4552, `position:fixed;inset:0;background:rgba(0,0,0,.7)` :4557). 포커스 가두기 · Esc · `aria-modal` 처리가 방식마다 다르다.
  - `_pgApply`(js/dashboard.js:183, js/console.js:76)가 **두 파일에 그대로 복사**돼 있고, "이전/다음" 글자가 `tt()` 없이 박혀 있다(dashboard.js:209-211, console.js:101-103). 헤드리스 EN 가드는 `[data-i18n]` 요소만 보므로 이 글자는 걸리지 않는다.
  - `applyRoleBasedTabs` 가 `.hero p` 에 환영 배지를 넣는데(js:4782-4785), HEAD 템플릿에는 `.hero` 가 없다. 죽은 코드다.
  - 계정 메뉴는 전부 인라인 스타일이다(dashboard.py:51-66, console.py:39-55). 콘솔 메뉴에는 어두운 테마 때 쓰던 `box-shadow:0 8px 24px rgba(0,0,0,0.45)` 가 남아 있다(console.py:41).
- **georu 대응**: 상단 바 → `.topbar` + `.tabs`(현재 탭은 `--gr-primary` 밑줄). 계정 메뉴 → `.dd` / `.dd-menu`(`.dd-head` 에 이름 · 역할). Phase 1B 테마 고르기 → `details.popover`. 모달 → georu `.modal` 을 네이티브 `<dialog>` 하나로 통일. 페이지 넘김 → `nav.pagination`. 하단 탭 → 그대로 두고 토큰만 적용.
- **노력 · 위험**: M · 중간. 모달을 통일하면 화면 20개가 모두 영향을 받으므로, **컴포넌트를 먼저 만들고 각 화면을 손볼 때 하나씩 옮긴다**.

### 1-B. 관리자 콘솔 셸: `tpl/console.py`
- **블록**: 상단 바(탭 6개 console.py:27-34 · 사용자 배지 `#admin_user_badge` · 새로고침 · 계정 메뉴), 모바일 하단 탭(:62-81), `dialog#query_guide_modal`(:83), `dialog#overview_modal`(:94).
- **JS**: `switchAdminTab` js/console.js:1365(탭마다 늦게 불러올 함수를 고름), `applyAdminRoleTabs` :2261.
- **RBAC**: `/admin` 페이지 자체는 로그인만 하면 누구나 열 수 있다(`routes/pages.py`). 탭은 클라이언트의 `_ADMIN_TAB_BY_ROLE`(console.js:2252-2259)로 숨긴다(admin 전부 · security 는 settings 빼고 · monitor/helpdesk 는 overview+assets · auditor 는 overview+logs · user 는 overview). 이 표에는 지금은 없는 탭 `compliance` · `triage` 가 남아 있다.
- **수치(공통)**: hex 21 · style 21.
- **문제**: 역할 배지 `<span style="background:#e5e8eb;color:#3182f6…">`(console.js:2284)를 같은 모양으로 대시보드에서도 따로 만든다(dashboard.js:4784).
- **georu 대응**: 1-A 와 같음. 역할 배지는 `.badge`(중립).

---

## 2. 사용자 대시보드 탭

RBAC 기본값(`src/mori_soc/api/auth.py:103-110`): admin · security = 전 탭, monitor = 인시던트 빼고, auditor = 대시보드 · 심사 준비 · 가이드, helpdesk · user = 대시보드 · 자산 · 가이드. 계정 탭은 `account_view_roles`(기본 admin · security, auth.py:115)로 따로 정한다.

### 2-1. 대시보드 (`tab_dashboard`)

1. **목적 · 사용자**: 로그인 직후 첫 화면, 모든 역할이 본다. 히어로는 역할에 따라 내용이 다르다. admin · security 는 위험 등급 KPI와 위험 TOP 6, 그 밖의 역할은 내 서버 취약점 · 조치율(js:384-449, `_canAssessRisk` :3036). 증적 공백 카드는 admin · security 만(`_applyEvidenceGating` js:3046), 계정 거버넌스 카드는 계정 열람 역할만(`_applyAccountGating` :3058).
2. **블록(위→아래, screens/dashboard.py)**
   | 블록 | 위치 | 그리는 JS | API |
   |---|---|---|---|
   | 패널 편집 버튼 · 편집 상자 | :9-23 | `togglePanelEdit` :622 · `renderPanelEditor` :665 · `savePanelPreferences` :700 | `/dashboard/preferences` |
   | 상태 띠 `#mori_state_strip` | :25 | `renderMoriHeader` :465 | `/compliance/pdca` · `/dashboard/evidence-gaps` |
   | 셋업 진행 레일 `#mori_setup_rail` | :29-36 | `renderMoriHeader` | 〃 |
   | 첫 실행 안내 `#mori_first_run` | :38 | `renderFirstRunGuide` :451 | (summary) |
   | 요약 카드 `#overview_cards`(기본 꺼짐) | :48 | `renderOverview` :572 → `openOverviewModal` :244 | `/dashboard/summary` |
   | 보안 히어로 `#security_hero_section` | :50-56 | `renderSecurityHero` :384 · `_heroKpi` :353 | `/vulnerabilities/risk-summary` · `/assets` |
   | `#dash_grid`: 증적 공백 | :60-67 | `loadEvidenceGaps` :4673 | `/dashboard/evidence-gaps` |
   | 〃 인프라 현황(24h/12h) | :69-78 | `renderInfraStatus` :551 · `setInfraWindow` :543 | summary |
   | 〃 계정 거버넌스 | :80-91 | `loadAccountsGov` :4264 | `/accounts/overview` |
   | 〃 PC · 서버 · 취약점 미니 카드 | :92-127 | `loadFleetStatus` :942 | `/assets` |
   | 〃 Source Coverage · Latest Host Status · Risk Summary · Recent Activity | :128-151 | :718 · :747 · :766 · :787 | summary |
3. **문제**
   - **수치**: hex 135 · style 134(js 244-810 · 920-991 · 4673-4703 = 98/67, screens/dashboard.py 34/66, overview 모달 3/1). 섹션 16개. 기본 설정은 히어로 하나만 켜 두지만(`_common.py:58-80`), 다 켜면 아주 길게 내려가는 화면이 된다.
   - **KPI 타일이 다섯 가지 모양이다**: `_heroKpi`(js:353, 인라인 26px/800), `.metric-card`(renderOverview), `.mori-strip .ms-metric`(css/dashboard.css), `.stat-mini`(:98-125 PC · 서버 · 취약점), 심사 준비 탭의 `_metricCard`(js:2947).
   - **색만으로 상태를 보인다**: 히어로 KPI 숫자 색(js:395-398), 순위 숫자 색 `rankColor`(:401), 조치율 막대 색(빨강 · 노랑 · 초록, :439), `C n` / `H n` 빨강 · 노랑 글자(:437). 아이콘도 글자 등급도 없다.
   - JS 안에 `<style>` 을 넣는다(`.hero-rank-row`, js:404). JS 전체에서 이곳 하나다.
   - `renderLatestStatus` · `renderRiskSummary` 의 표 머리 글자가 영어로 박혀 있다(`<th>Host</th><th>Status</th>…` js:754 · :773). 한국어 화면에서도 영어로 나온다.
   - 인프라 24h/12h 전환 버튼이 인라인 스타일 토글이다(screens/dashboard.py:73-74). 자산 하위 탭 · 가이드 하위 탭과 구현이 다 다르다.
4. **georu 대응**: 상태 띠 → `.grid.kpi > .card`(`.k`/`.v` + `tone-ok/warn/bad` + `.stat-ico`). 셋업 레일 → `.stepper`(`.step.done/.active`). 첫 실행 → `.empty` + 일러스트. 히어로 위험 TOP → georu 표(머리 soft) 또는 `.list-group` + 상태 배지. 24h/12h → `.segmented.sm`. 진행 막대 → `.progress`. Recent Activity → `.timeline`/`.tl-item`. 패널 편집 → `.check-group.inline`. 증적 공백 → `.card` + `.badge` 줄.
5. **배치 제안** (KPI 한 줄 + 작업 큐 + 위험 TOP)
   ```
   ┌ 상태 KPI: 준비율 ◔ │ 증적 공백 n │ 24h 경보 n │ Critical 취약 n │ 오프라인 n ┐  ← .grid.kpi (tone+아이콘)
   ├──────── 오늘의 작업 큐(증적 공백) 2fr ────────┬──── 위험 TOP 6 1fr ────┤
   │  표: 통제 · 공백 사유 · 기한 · [채우기]          │  배지(등급+아이콘) CVE 점수 │
   ├──────── 셋업 진행(.stepper, 다 끝나면 접힘) ────────────────────────────┤
   └ (패널 편집으로 켜는 보조 카드: 인프라 · 자산 미니 · Coverage · Activity — 2열 그리드) ┘
   ```
6. **노력 · 위험**: **L · 중~높음**. 역할마다 다른 히어로, 패널 편집 · 크기 저장(`_savePanelWidths` :642), 다른 탭 헬퍼(`_riskBadge` · 증적 공백)를 함께 쓴다. **테스트**: `test_dashboard_render`(탭 패널 id · 함수명 · `access_uncovered` 키 · data-i18n ≥200), `scripts/dashboard_headless_check.py`(pageerror + EN 한글 잔존, `renderMoriHeader` 존재), `test_i18n_parity` · `test_i18n_keys`. 히어로 역할별 분기를 검사하는 테스트는 없다.

### 2-2. 알림 분류 (`tab_triage`)

1. **목적 · 사용자**: 최근 24시간 경보를 분류한다(미확인 → 검토 중 → 조치 완료). admin · security · monitor.
2. **블록**: 안내 띠(screens/triage.py:10, 30초 자동 갱신 설명) → 요약 띠 `#triage_summary`(:13) → 경보 표 `#triage_table`(:14) → 새로고침 · 자동 갱신 선택(:15-25) → `dialog#triage_modal`(dashboard.py:110-136). JS: `loadTriage` js:1007(`/alerts`, 최근 10건만 :1029), `openTriageModal` :1068(`POST /alerts/{id}/triage`), `createAutoRefresh` :85.
3. **문제**
   - **수치**: hex 31 · style 30(js 992-1116 23/22, 모달 1/3, 화면 7/5). 표 1개라 짧다.
   - **같은 상태에 색이 둘이다**: 요약 띠의 "미확인"은 파랑(`ms-v blue`, js:1020)인데, 표의 상태 버튼은 `TRIAGE_STATUS_COLORS.pending = #f04452` 빨강(js:48-49)이다.
   - 상태 버튼이 `background:${color};color:#fff`(js:1049)다. 노랑 · 초록 바탕에 흰 글자는 4.5:1 에 못 미친다.
   - **심각도는 색이 없다**: 흰 칩에 `a.severity` 원문만 쓴다(js:1045). 정작 중요한 심각도는 구분되지 않고, 상태만 색으로 구분된다.
   - 표 머리 9칸에 장식색이 섞여 있다(파랑 · 초록 · 노랑 · 잉크, js:1054-1062). 담당자 칸은 초록 글자, 변경자 칸은 노랑 글자(:1044 · :1048)인데 의미 없는 색이다.
   - 표 전체가 인라인 `<table style=…>`(js:1052)이고, `css` 의 `table` 규칙과 따로 논다.
4. **georu 대응**: 안내 띠 → `.alert.info`. 요약 띠 → `.grid.kpi`(3칸) 또는 `.tabs` 의 `.cnt` 숫자. 표 → georu `table`(머리 `--gr-primary-soft` · `--gr-th`). 심각도 · 상태 → 공용 **상태 배지**(아이콘 + 글자). 소스 → `.chip`. 자동 갱신 → `.toolbar` 안 `select`.
5. **배치 제안**: `[미확인 n][검토 중 n][조치 완료 n]` 탭형 필터(누르면 표 거름) + 툴바(새로고침 · 자동 갱신) + 표(시각 · 심각도 배지 · 호스트 · 메시지 · 담당 · 상태 배지 · [처리]).
6. **노력 · 위험**: **S · 낮음**. 표 1개와 모달 1개뿐이라 **공용 표 · 상태 배지 컴포넌트를 처음 시험하기에 가장 알맞다**. 테스트: headless(`switchTab('triage')`), i18n 2종. 렌더 테스트는 패널 id만 본다.

### 2-3. 인시던트 (`tab_incidents`)

1. **목적 · 사용자**: 경보를 하나로 묶어 조사 노트 · 담당 · 상태를 관리한다. admin · security 만(auth.py:104-105).
2. **블록**: 검색 · 날짜 필터 · [조회] · [+ 새 인시던트] · [CSV] 툴바(screens/incidents.py:13-25) → 요약 띠 `#incident_summary`(:27) → 카드 목록 `#incidents_list`(:28) → 생성 모달 `#incident_create_modal`(:33-66, 호스트 자동완성 `_incHostSearch` js:1324) → 상세 `dialog#incident_modal`(dashboard.py:137-168) → CSV 안내 모달(:322-340). JS: `loadIncidents` js:1128(`/incidents`), `openIncidentModal` :1175(`/incidents/{id}` 상태 · 노트), `openIncidentCsvPreview` :2936.
3. **문제**
   - **수치**: hex 72 · style 66(js 29/19, 모달 16/20, 화면 27/27). 화면 템플릿 70줄에 hex 27이 들어 있어 밀도가 높다. 필터 입력칸마다 인라인 스타일이다(incidents.py:14-24).
   - **상태색 정의가 둘이고 서로 어긋난다**: `INC_STATUS_COLORS`(js:57, open=노랑 · investigating=파랑)는 정의만 있고 쓰이지 않는다. 실제로는 `loadIncidents` 안의 `STATUS_COLOR`(js:1150, open=빨강 · investigating=노랑)를 쓴다.
   - 상태 배지가 `background:${color};color:#fff` 에 **영어 코드 원문**(`inc.status`)을 그대로 쓴다(js:1166). 번역도 대비도 되지 않는다.
   - 담당자 줄 초록 글자 · 조치자 노랑 글자(js:1163 · :1158)는 의미 없는 상태색이다.
   - [+ 새 인시던트] 버튼은 인라인으로 다시 칠한 주 버튼이고(incidents.py:23), CSV 버튼도 인라인이다. `button` / `.secondary` 클래스와 겹친다.
4. **georu 대응**: 툴바 → `.toolbar`(검색 · 기간 · `.btn.primary` · `.btn`). 목록 → georu 표(제목 · 상태 배지 · 호스트 · 담당 · 노트 수 · 생성 시각). 상세 모달 → `.modal` + `dl.desc-list`(정보) + `.timeline`(노트). 생성 모달 → `.field`(44px) + 자동완성 `.dd-menu`. 빈 상태(데모 0건) → `.empty`.
5. **배치 제안**: 상태 탭 `[열림][조사 중][종결]` → 툴바 → 표. 상세는 오른쪽 넓은 모달로 열고, 안에서 정보 · 노트 타임라인 · 상태 변경을 보여 준다.
6. **노력 · 위험**: **S~M · 낮음**. 테스트: headless 탭 전환, i18n. 인시던트 API 테스트(`test_api_server`)는 마크업과 상관없다.

### 2-4. 자산 현황 (`tab_assets`)

1. **목적 · 사용자**: PC(Fleet) · 서버(Zabbix) · 취약점(Trivy) · 내 담당 서버 목록과 조치(계획 · 예외 · 위험성 평가). 인시던트를 쓰지 못하는 역할(monitor · helpdesk · user)도 이 탭은 본다. 위험성 평가 매트릭스는 admin · security 만(`_applyRiskGating` js:3038). 담당자 수정 · CSV 가져오기는 admin · security(`routes/assets.py:130`).
2. **블록**: 하위 탭 4개 `.asset-sub-nav`(screens/assets.py:9-14, `switchAssetTab` js:1359)
   - PC: 검색 바(:28-32) + `#fleet_table`(`renderAssetTable` js:1627, 열 = 호스트 · 상태 · 담당/팀 · IP)
   - 서버: 검색 바(:51-56) + `#zabbix_table`(같은 함수)
   - 취약점: 위험성 매트릭스 카드 `#risk_matrix_card`(:66-86, `renderRiskMatrix` :2119, 위임 결재 `_renderDoaCtl` :2034, `/settings/risk`) + `#trivy_table`(`renderTrivyTable` :1655, 열 = 호스트 · 위험점수 · 합계 · 담당 · 탐지일)
   - 내 서버: 묶음 기준 선택 + `#mine_table`(`renderMyServers` :1372 · `_mineRow` :1423)
   - 모달 9개(dashboard.py): 조치 계획 :169 · 담당자 :223 · 취약점 목록 :267(`_renderVulnListBody` js:1766, 열 8개 + 일괄 조치 바 `_vulnBulkBarHtml` :1733) · 계획 안내 :279 · 취약점 조치 :341 · 위험성 평가 :386(`openRiskModal` :2174) · 위험 구간 :441 · 호스트 상세 :452(`openHostDetail` :1486, `/accounts/host/` · `/dashboard/host-remediation/`) + 매트릭스 확대 모달(assets.py:79)
   - API: `/assets` · `/assets/owners` · `/assets/plans/{id}` · `/vulnerabilities/{id}` · `/vulnerabilities/risk-summary` · `/settings/risk` · `/assets/refresh`
3. **문제**
   - **수치: hex 381 · style 391**(js 1359-2573, 1,215줄 267/250; 모달 95/103; 화면 19/38). 심사 준비 다음으로 많다. 가장 무거운 함수는 `_renderVulnListBody`(49/50), `renderTrivyTable`(45/28), `openPdcaDoModal`(27/29, 위치는 자산 쪽이지만 심사 준비에서 부른다 js:2699), `_riskBucketRows`(17/19).
   - **위험 등급 색이 겹친다**: `RISK_LEVEL_COLORS`(js:1982)에서 '높음'과 '중간'이 둘 다 `#f5a623` 이다. 색으로는 두 등급을 가를 수 없다. 배지(`_riskBadge` :1996)에 글자는 있지만 아이콘이 없다.
   - 중요도 상 · 중 · 하가 빨강 · 노랑 · 초록이다(`_MINE_IMP_COLOR` js:1422). 위험 상태색을 "중요도"라는 다른 뜻에 다시 쓰고 있다.
   - `${c}22` 처럼 색 뒤에 알파를 붙이는 곳이 이 탭에만 3곳 있다(js:1468 · :1560-1561, `_riskBadge` :2001). 전체로는 dashboard.js 8곳, console.js 1곳(:365). Phase 3 치환 스크립트가 이를 `color-mix()` 로 바꾼다(`scripts/recolor_georu.py` 10행, 작업 트리).
   - 모달 9개가 모두 `div.modal-overlay` 다. 일괄 조치 바 · 계획 · 예외 폼이 모달마다 다시 그려진다.
   - 하위 탭(`.asset-sub-nav`), 검색 바(`.asset-search-bar` css), 개수 표시가 이 탭 전용 클래스다.
4. **georu 대응**: 하위 탭 → `.tabs`(+ `.cnt` 개수). 검색 바 → `.toolbar`. 표 4개 → 공용 데이터 표 + `nav.pagination`. 상태(online/offline) → 상태 배지. 위험 매트릭스 → `.card` 안 5×5 격자(칸마다 숫자 + 등급 글자, 색은 보조). 호스트 상세 → `.modal` + `dl.desc-list.boxed` + `.tabs`(개요 · 취약점 · 계정 · 조치). 조치 · 위험 모달 → `.field` 폼 + `.alert.warn`(예외 기한). 일괄 조치 → 표 위 고정 `.toolbar`(선택 n건). 갱신 → `.btn` + `.spinner`.
5. **배치 제안**
   ```
   [PC 3][서버 7][취약점 5][내 서버]  ← .tabs + .cnt
   ┌ KPI: 영향 호스트 · Critical · High · 조치율 ◔ ┐ (취약점 탭일 때만)
   ├ 툴바: 검색 · 상태 · 팀 · 내 것만 · [CSV] [갱신] ┤
   ├ 표 (행 클릭 → 호스트 상세 모달)                 ┤
   └ (admin·security) 위험성 매트릭스 카드는 표 위 접이식 ┘
   ```
6. **노력 · 위험**: **L · 높음**. 모달이 서로 이어지고(목록 → 조치 → 위험 평가), 권한 분기와 일괄 조치가 얽혀 있다. 테스트: `test_risk_routes`(API), `test_csv_import`(API), headless `switchTab('assets')`. **화면 동작(모달 열기 · 일괄 선택)을 검사하는 테스트는 없다** → 개편 전에 headless 클릭 시나리오를 더하는 것을 권한다.

### 2-5. 심사 준비 (`tab_compliance`)

1. **목적 · 사용자**: ISMS-P · ISO 27001 준비율, 미조치 항목, SoA, 통제 카탈로그와 증적, 개인정보 흐름, 코드 리뷰 스캔, 리포트 다운로드. admin · security · monitor · auditor. 통제 카탈로그와 증적은 admin · security 만(`_applyEvidenceGating` js:3046). 편집 가능 여부는 서버의 `can_edit` 로 정한다(`/controls/tree`).
2. **블록 (screens/compliance.py)**
   | 블록 | 위치 | JS | API |
   |---|---|---|---|
   | 준비율 히어로(링 + 한 줄 + 집계 기준 details) | :9-26 | `loadCompliance` :2589 | `/compliance/pdca` |
   | PDCA 카드 4장 `#pdca_cards` | :28 | `_metricCard` :2947 → `openPdcaDoModal` :1883 | 〃 |
   | 미조치 / 기한 초과 표(열 7개) + CSV | :33-41 | `loadCompliance` | 〃 (데모 20행) |
   | SoA 카드 | :43-54 | `loadSoaSummary` :2574 | `/compliance/soa` (93행) |
   | details "상세 분석": 통제 카탈로그 | :56-101 | `loadControlTree` :3210 · `toggleControlDetail` :3264 · `_evRecordsHtml` :3365 | `/controls/tree` (32KB) · `/controls/detail/*` |
   | 〃 증적 신선도 · 감사 표본 · 기한 · 변경 리포트 | :71-74 | :3083 · :3117 · :3158 · :3184 | `/controls/evidence-freshness` · `/controls/audit-sample` · `/gaps/deadlines` · `/controls/change-report` |
   | 〃 관리 바(Claude 키 · 스냅샷 일정 · 범위) · 편집기 · 법령 NLP | :76-99 | `openClaudeKey` :4221 · `openControlEditor` :3535 · `openNlpImport` :3592 · `openCodeReviewScan` :3629 · `openPrivacyFlow` :3756 | `/controls/*` · `/privacy/*`(13종) |
   | 통제 항목 상태 · 카테고리별 · PDCA Cycle | :104-118 | `loadCompliance` | `/compliance/pdca` |
   | details 리포트 다운로드 | :123-128 | `loadReportCards` :2844 · `openReportPreview` :2891 | `/compliance/reports` |
3. **문제**
   - **수치: hex 510 · style 564**(js 1,598줄에 471/496, 모달 11/12, 화면 28/56). **전체 hex 의 약 31%** 가 여기 있다. 무거운 함수: `loadCompliance` 64/64, `openCodeReviewScan` 52/69, `loadPrivacyFlow` 28/23, `_evRecordsHtml` 22/24, `loadEvidenceFreshness` 20/24, `renderPolicyDiff` 19/20.
   - 폼 마크업이 JS 에 박혀 있다. 입력칸 스타일 문자열 `const inp = 'background:#f7f8fa;…'` 이 6번 복사돼 있다(dashboard.js, 예: :3324 · :3546 · :3595 · :3632 · :4224). 같은 입력칸 인라인 문자열이 템플릿과 JS 를 합쳐 23곳이다.
   - **같은 통제 상태가 여러 모양이다**: `_ctlStatusBadge`(js:3070, 10px 글자 · `${c}22` 바탕), `_FRESH_META`(:3076, 증적 상태 5종을 색으로 구분), 콘솔의 `STATUS_BADGE`(console.js:1913, PASS/FAIL 영문). '해당없음'과 '미정'은 둘 다 잉크색이라(js:3068) 색으로는 구분되지 않는다.
   - **소스 색이 상태색과 겹친다**: `_CTL_SOURCE_COLOR`(js:3066)에서 `loki` 가 위험 빨강, `trivy` 가 주의 노랑, `fleet` 이 완료 초록이다. "색 = 상태" 원칙과 부딪친다.
   - **아주 길다**: 카드 11장 + details 2개 + JS 가 만드는 하위 패널(편집기 · NLP · 스캔 · 개인정보 흐름)이 `#ctl_nlp`/`#ctl_editor` 자리를 번갈아 쓴다(js:3630-3631, :3593-3594).
   - 준비율 링 `.mori-ring`(css/dashboard.css:263-267)은 `conic-gradient(var(--c-blue)…)` 다. 진행 표시라 포인트색을 써도 되지만, georu `.ring-progress` 와 크기 · 굵기가 다르다.
4. **georu 대응**: 히어로 → `.ring-progress.lg` + `.page-head` + `.grid.kpi`(PDCA 4장, `tone-*`). 미조치 표 → 공용 표 + 기한 초과는 `.badge.err` + 아이콘. SoA → `.card` + `.progress-row`. 통제 카탈로그 → `.tabs`(카탈로그 · 증적 신선도 · 감사 표본 · 기한 · 변경) + 트리 행은 `.list-group`, 펼친 상세는 `dl.desc-list` + 증적 기록 `.timeline` + `.file-list`. 관리 기능(Claude 키 · 스냅샷 · NLP · 스캔 · 개인정보) → 각각 `.modal`(폼 · 긴 내용). 워크플로 템플릿 · 명령 → `.code-block`(복사 버튼). 차트 → 지금 HTML 막대를 `.progress` 로. 리포트 → `.tiles` 카드 + 미리보기 `.modal`.
5. **배치 제안**
   ```
   ┌ ◔ 준비율 72% │ 이행 n · 부분 n · 미이행 n · 기한초과 n (KPI) ┐
   ├ [미조치·기한초과] [SoA] [통제 카탈로그] [증적] [개인정보] [리포트]  ← .tabs (스크롤 대신 탭) ┤
   └ 고른 탭의 내용만 보여 줌. 관리 도구는 탭 오른쪽 [⋯] .dd-menu → 모달 ┘
   ```
6. **노력 · 위험**: **L(가장 큼) · 높음**. 증적 · 감사 산출물과 직접 이어지고, 권한(`can_edit`), 개인정보 흐름 상태 기계, PDF/CSV 내보내기(테마를 따르지 않는 고정 팔레트 — 계획 §1B 제외)가 걸려 있다. **두세 PR 로 나누기를 권한다**: ① 히어로 · KPI · 미조치 표 · SoA, ② 통제 카탈로그 · 증적, ③ 개인정보 · 코드 스캔 · Claude 키 모달. 테스트: `test_dashboard_render`(`loadCompliance` · `loadSoaSummary` · `soa_card`), `test_privacy_data_flow`, headless `openControlCatalog`, `test_i18n_keys`(동적 키).

### 2-6. 계정 (`tab_accounts`)

1. **목적 · 사용자**: 서버 · PC 로컬 계정 인벤토리, 접속 발자취, 승인 대장(허용 계정 · sudo), IP 목록. 계정 열람 역할만(기본 admin · security). 탭 버튼은 처음에 `display:none`(dashboard.py:44)이고 `_applyAccountGating`(js:3058)이 연다. 승인 · 반려는 admin 만(`routes/accounts_gov.py:44`).
2. **블록 (screens/accounts.py)**: 계정 목록 + 검색 · 유형 · 이상 필터(:9-20, `renderAccounts` js:4314, 열 = 호스트 · 계정 · 특권 · 최근 로그인 · 이상) → 접속 발자취(:22-33, `loadAccessTrail` :4286, `/accounts/access-trail`, Loki 링크) → 승인 대장 + 추가 폼(:35-46, `renderAccApprovals` :4342, `addAccApproval` :4423 · 승인/반려 :4406/:4414) → IP 리스트 + 필터 + CSV 내보내기 · 가져오기(:47-62, `renderAccIpList` :4458, 공용 `openCsvPreview` :4505).
3. **문제**
   - **수치**: hex 74 · style 101(js 4264-4481 41/77, 화면 33/24). 화면 64줄에 hex 33이라 템플릿 밀도가 가장 높다. JS 의 style 대 hex 비가 크다. 표마다 `padding:4px 6px` 같은 칸 스타일을 따로 붙인다(js:4306).
   - **결과 배지**: 성공은 초록, 실패는 빨강, 그 밖은 잉크(js:4304)다. 글자는 있지만 아이콘이 없고, `${c}22` 바탕이다.
   - 이상 탐지 배지 `_accFindBadge`(js:4313)가 10px 글자다. 작은 글자 + 색으로 구분해서 읽기 어렵다.
   - 데모에서는 계정 0 · 발자취 `available:false` 라 거의 빈 상태로 보인다. 빈 상태 안내가 `class="empty"` 한 줄뿐이다.
4. **georu 대응**: 표 4개 → 공용 표. 필터 → `.toolbar`. 이상 · 특권 → 상태 배지(주의/위험 + 아이콘). 승인 폼 → `.field` 한 줄 폼. 승인/반려 → `.btn` · `.btn.danger` + 확인 `.modal`(지금은 `confirm()`; 대시보드 JS 전체에 alert/confirm/prompt 21회). 빈 상태 → `.empty`(다음 할 일 안내 + 수집 설정 링크).
5. **배치 제안**: `.grid.kpi`(계정 n · 특권 n · 휴면 n · 승인 대기 n) → `.tabs`[계정 목록 · 접속 발자취 · 승인 대장 · IP] → 탭별 툴바와 표.
6. **노력 · 위험**: **M · 중간**(민감정보 RBAC). 테스트: `test_dashboard_render`(`loadAccountsGov` · `loadAccessTrail` · `acc_trail`), `test_account_recon`, `test_route_context_rbac`.

### 2-7. 가이드 & 기준 (`tab_guides`)

1. **목적 · 사용자**: 에이전트 설치 · 심사 기준 · 대응 절차 문서 8종. 모든 역할. 어떤 가이드를 보일지는 admin 이 콘솔 설정에서 정한다.
2. **블록**: 하위 탭 `#guide_sub_tabs`(screens/guides.py:8, `buildGuideSubTabs` js:2963) → 제목 · 갱신일 · 본문 카드(:9-14, `loadGuide` :3006 `/guides/{id}`, `renderMarkdownLite` :2990).
3. **문제**: hex 23 · style 21(js 20/15, 화면 3/6). 하위 탭 버튼을 `btn.style.cssText` 로 만들고 현재 탭을 `style.borderBottomColor` 로 칠한다(js:2971 · :2984-2985). `role="tab"` / `aria-selected` 가 없다. 마크다운 렌더러가 제목 · 코드 · 목록마다 인라인 hex 를 넣는다(:2990-3005, 14/13).
4. **georu 대응**: 하위 탭 → `.tabs`(또는 왼쪽 `.guide-toc`). 본문 → 문서 타이포그래피(`h2/h3` 제목 글꼴) + `.code-block` + `kbd`. 렌더러는 인라인 스타일 대신 클래스를 내보내게 바꾼다.
5. **배치 제안**: 데스크톱은 왼쪽 목차 240px + 본문 최대 760px, 모바일은 위쪽 `.tabs` 가로 스크롤.
6. **노력 · 위험**: **S · 낮음**. 테스트: headless, i18n(`title_en`/`content_en` 은 API 데이터라 가드 밖).

---

## 3. 관리자 콘솔 탭 (`tpl/console_tabs.py`)

### 3-1. 현황 (`atab_overview`)
1. **목적 · 사용자**: 실사용 시작 온보딩, 수집 상태, 호스트 상태와 위험 요약. 모든 역할(`user` 는 이 탭만 본다).
2. **블록**: 온보딩 카드 `#onboarding_card`(console_tabs.py:8, `renderOnboarding` console.js:495, 207줄, `/onboarding/status` · `/onboarding/connectors` · `/onboarding/control-todo` · `/onboarding/go-live` · `/onboarding/scan-setup`) → 요약 띠 `#admin_state_strip`(:10) → 지표 카드 `#overview_cards`(:13, `renderOverview` :429 → `dialog#overview_modal`) → details 시스템 진단: Phase 2 헬스(`loadAdminPhase2Health` :1927) · Source Coverage(:702) · Collector freshness 표(`loadAdminSourceFreshness` :1969, 열 7개) → Latest Host Status(:722) · Risk Summary(:747) · Recent Activity(:773). API: `/dashboard/summary` · `/compliance/pdca` · `/incidents` · `/dashboard`.
3. **문제**: hex 54 · style 68(JS 620줄). 온보딩 한 함수가 14/34다. **대시보드의 `renderOverview` · `renderLatestStatus` · `renderRiskSummary` · `renderRecentActivity` · `renderDetailTable` 류를 콘솔이 따로 다시 구현했다**(console.js:303-788 대 dashboard.js:256-810). 같은 데이터인데 표 모양이 둘이다. freshness 표의 STALE/에러를 색 배지로만 보인다(`_sourceBadge` console.js:1921, 바탕은 소스와 상관없이 토스 파랑 rgba 고정).
4. **georu 대응**: 온보딩 → `.stepper` + `.conn-list`(커넥터 연결 확인 목록, georu 초기 설정 화면) + `.code-block`(env · 워크플로). 성숙도 배지 → 상태 배지. 지표 → `.grid.kpi`. freshness → 공용 표 + 상태 배지(+ lag 글자). Activity → `.timeline`.
5. **배치 제안**: 온보딩이 끝나기 전에는 `.stepper` 를 맨 위에, 끝나면 한 줄 `.alert.ok` 로 접는다 → KPI → 2열(호스트 상태 표 | 위험 요약 표) → 진단은 접이식.
6. **노력 · 위험**: **M · 중간**. 테스트: `test_onboarding_routes` · `test_onboarding`(API), `test_i18n_keys`(onboarding 동적 키 5종), `scripts/console_headless_check.py`.

### 3-2. 조치 (`atab_remediation`)
1. **목적 · 사용자**: Trivy Critical/High 조치 계획 · 예외 현황(읽기 전용, 편집은 /ui 자산 탭), 호스트별 조치 계획. admin · security.
2. **블록**: 취약점 조치 표(:63-74, `loadAdminVulnActions` console.js:2162, `/trivy/vulnerabilities`, 열 = 호스트 · 패키지 · 심각도 · 계획 · 예외 · CVE) + Critical CSV 링크 → 조치 계획 표(:75-80, `loadAdminActionPlans` :2205, `/assets`).
3. **문제**: hex 14 · style 17. 링크와 버튼 모양을 인라인으로 맞춘다(:67 · :71). 심각도를 색 글자로만 보인다.
4. **georu 대응**: `.toolbar`(새로고침 · CSV) + 공용 표 × 2 + 상태 배지. 데모 0건 → `.empty`("Critical 취약점 없음").
5. **배치**: KPI 3칸(Critical · 계획 있음 · 예외) + 표 2개.
6. **노력 · 위험**: **S · 낮음**. 테스트: headless 탭 전환.

### 3-3. 자산·담당자 (`atab_assets`)
1. **목적 · 사용자**: 호스트별 담당자 · 팀 · 분류 · 중요도 등록. admin · security · monitor · helpdesk.
2. **블록**: 담당자 목록 `#owners_list`(:90, `loadOwners` console.js:1131, `/assets/owners`, 범위 커버리지 `loadScopeCoverage` :1163가 목록 안에 끼어 들어감 :1157) → 등록/수정 폼 6칸 2열(:91-99) → 버튼 · 상태 줄.
3. **문제**: hex 29 · style 25. 목록은 `max-height:360px;overflow-y:auto` 안쪽 스크롤이다(:90). 폼 제목이 파랑 인라인이다(:91). 사용자 대시보드 자산 탭의 담당자 모달(dashboard.py:223-266)과 **같은 데이터를 다른 폼으로** 편집한다.
4. **georu 대응**: 목록 → 공용 표(행마다 [수정] [삭제]) + `nav.pagination`. 폼 → `.field` 2열 그리드, 수정 중이면 `.alert.info`("db-prod-01 수정 중 · 취소"). 중요도 → `.segmented`.
5. **배치**: 위에 표(검색 툴바), 아래 또는 오른쪽에 폼 카드.
6. **노력 · 위험**: **S · 낮음**. 테스트: `test_csv_import`(API), headless.

### 3-4. 권한 관리 (`atab_access`)
1. **목적 · 사용자**: 가입 요청 승인, LDAP 사용자, 역할별 탭 권한, 계정 열람 역할, 계정 수집 설정, 유저별 탭. admin · security(`settings` 는 admin 만).
2. **블록 (console_tabs.py)**: 가입 요청(:224-233, `loadSignupRequests` console.js:1407 · `handleSignupRequest` :1449, `/auth/signup-requests`) → LDAP(:235-252, `loadLdapUsers` :1485, `/admin/ldap/*`, 추가 폼은 inline `width:130px` 입력칸 5개) → 역할별 탭 권한(:254-263, `loadRolePermissions` :1662, 체크박스 격자) → 계정 열람 역할(:265-274, `loadAccountViewRoles` :1721) → 계정 수집(:276-301, `loadAccountCollection` :1785, 스크립트 안내 `pre` :294) → 유저별 탭(:303-312, `loadUserTabPermissions` :1825).
3. **문제**: **hex 77 · style 68**(콘솔에서 가장 많다, JS 446줄). 카드 6장이 이어지는 긴 화면이다. LDAP 역할 변경 `ldapSetRole`(:1568)에 hex 11(상태 메시지 색). 체크박스 격자가 카드마다 다르게 그려진다(`display:grid;gap:16px` :257, `display:flex;flex-wrap:wrap;gap:14px` :268, `display:grid;gap:14px` :309). 저장 결과를 `.status-line` 에 색 글자로만 알린다.
4. **georu 대응**: `.tabs`[가입 요청 · 사용자(LDAP) · 역할 권한 · 계정 정책] 으로 나눈다. 가입 요청 → 공용 표 + 승인 `.modal`(역할 고르기 · 초기 비밀번호 1회 표시는 `.code-block` + 복사). 역할 × 탭 → **행렬 표**(행 = 역할, 열 = 탭, 칸 = 체크박스). 지금 역할마다 카드로 늘어놓은 방식보다 한눈에 보인다. 계정 수집 → `.check` 스위치 + `.segmented`(Fleet/스크립트) + `.code-block`. 저장 결과 → `.alert` + `role="status"`.
5. **배치 제안**
   ```
   [가입 요청 (n)] [사용자] [역할 권한] [계정 정책]
   역할 권한 탭:  역할\탭 │ 대시보드 알림 인시던트 자산 심사 가이드
                 admin  │   ☑      ☑      ☑      ☑    ☑    ☑   … [저장]
   ```
6. **노력 · 위험**: **M · 높음**. 권한 저장이 잘못되면 사용자가 잠긴다. admin 은 항상 포함되게 서버가 지킨다(auth.py:121-129). 테스트: `test_route_context_rbac`, `test_login_security`(가입 요청 흐름 일부), headless.

### 3-5. 감사 로그 (`atab_logs`)
1. **목적 · 사용자**: 로그인 · 자산 · 취약점 · 트리아지 · 인시던트 · 증적 · 계정 · 통제 변경 이력 통합 검색. admin · security · auditor.
2. **블록**: 필터 줄(검색 · 분류 9종 · 기간 · 검색 · 새로고침, :323-341) → 로그 표 `#ulog_list`(`loadUnifiedLog` console.js:1595, `/admin/logs`, 열 = 시각 · 분류 · 행위자 · 액션 · 대상 · 상세).
3. **문제**: hex 14 · style 21. 필터 입력칸 폭이 인라인 px 다(:324-340). 분류 칩 색이 분류마다 다르다(인라인 hex).
4. **georu 대응**: `.toolbar`(검색 · select · 날짜 2칸 · `.btn`) + 공용 표 + `nav.pagination` + 분류는 `.chip.soft`(색 없이 글자). 해시 체인 검증(`/admin/audit-log/verify`)이 있으므로 머리에 "무결성 확인됨" `.badge.ok` 를 둘 수 있다.
5. **배치**: 툴바 + 표(상세는 행을 펼쳐서 봄).
6. **노력 · 위험**: **S · 낮음**. 테스트: headless(`switchAdminTab('logs')`).

### 3-6. 설정 (`atab_settings`)
1. **목적 · 사용자**: 사용자 대시보드 기본 카드 · 섹션 · 자산 열 · 가이드 노출, Slack Webhook, 가이드 편집(마크다운), Dev Tools(NLQ · 구조화 질의). admin 만.
2. **블록**: 대시보드 설정(:115-128, `renderDashboardPreferences` console.js:134 · `saveDashboardPreferences` :163, `/admin/dashboard/preferences`, `.toggle-grid` 4개) → Webhook(:129-142, `loadWebhooks` :1274) → 가이드 편집(:143-163, `loadGuideForEdit` :1330, `textarea` 280px 고정폭 글꼴 인라인) → details Dev Tools(:167-215, `interpretNaturalText` :843 · `runQuery` :984 · `downloadCsv` :1020, `/interpret` · `/query` · `/catalog`; 모달 `#query_guide_modal`).
3. **문제**: hex 14 · style 24(템플릿 8/18 대부분이 Dev Tools 소제목 `h3 style=…color:#191f28` 4번 반복 :174 · :178 · :194 · :210). JS 574줄 중 화면 코드는 적고 질의 로직이 대부분이다. 결과 영역 `.query-result-area` / `.result-table` 이 콘솔 전용 표 스타일이다(css/console.css).
4. **georu 대응**: `.tabs`[대시보드 기본값 · 알림 연동 · 가이드 편집 · 개발 도구]. 토글 → `.check-group.inline`. Webhook → 공용 표 + 추가 폼. 가이드 편집 → `select` + `.field` + 미리보기 2열. Dev Tools → `.code-block`(요청 JSON) + 공용 표(결과).
5. **배치**: 탭 4개, 각 탭은 카드 하나.
6. **노력 · 위험**: **M · 낮음**(관리자 전용, 동작이 단순함). 테스트: `test_console_render`, headless.

### 3-7. 죽은 코드 (콘솔)
`loadAdminCompliance`(console.js:2017) · `loadAdminTriage`(:2084) · `loadAdminIncidents`(:2127), 모두 145줄 · hex 32 · style 26. 이 함수들이 그리는 `#admin_compliance_cards` · `#admin_triage_list` · `#admin_incidents_list` 와 리로드 버튼은 HEAD 템플릿 어디에도 없다. 그런데 **`tests/test_console_render.py:38-40` 이 `function loadAdminCompliance` · `function loadAdminTriage` 가 있는지 검사한다**. 지우려면 테스트도 함께 고쳐야 한다. 지우면 Phase 3 치환 대상이 32개 줄어든다.

---

## 4. 로그인 · 가입 요청 · 오류 쪽

### 4-1. 로그인 (`render_login_html`, auth_pages.py:5-88)
1. **목적**: 누구나(비로그인). `/login?next=…`(routes/auth.py:111), `POST /auth/login`, 잠김은 429.
2. **블록**: 한영 토글 → 카드(로고 "M" · 제목 · 부제) → 아이디 · 비밀번호 → [로그인] → `#status` 줄 → 가입 요청 링크.
3. **문제**: hex 22 · style 0. 색이 모두 페이지 안 `<style>` 블록에 있다(:16-42). 외부 CSS 를 쓰지 않으므로 **tokens.css 를 링크하지 않으면 테마가 먹지 않는다**. 오류 · 잠김을 `#status` 회색 글자(`#8b95a1`, :41)로만 보인다. `role="alert"` 도 아이콘도 없다. Enter 키를 `document` 전체에서 받는다(:85). `error` 인자로 `.login-error` 를 그리는 경로(:7)는 지금 호출하는 곳이 없다(routes/auth.py:111 은 `next_url` 만 넘김).
4. **georu 대응**: `.login-split`(A 나눔형) · `.field` 44px · `.alert.err` + `role="alert"` · Caps Lock 안내 · 데모 띠 `.login-env`. 계획 Phase 2 그대로.
5. **배치**: 계획 문서 Phase 2 그림.
6. **노력 · 위험**: **S · 낮음**(id · 동작을 유지하면 됨). 테스트: `test_login_security`(잠김 · 세션 만료, 로직), `test_secure_boot`, `test_i18n_parity`(`_LOGIN_I18N`), `test_georu_palette`(작업 트리, 로그인 렌더 포함).

### 4-2. 가입 요청 (`render_signup_request_html`, auth_pages.py:91-171)
1. **목적**: 비로그인 사용자가 계정을 요청한다(`POST /auth/signup-request`). 콘솔 권한 관리 탭과 이어진다.
2. **블록**: 카드 → 이름 · 아이디 · 이메일 · 부서 · 사유 → [제출] → 성공하면 JS 가 카드 내용을 바꿔 넣는다(:122).
3. **문제**: hex 25 · style 14. 로그인과 **CSS 가 약 25줄 겹친다**(:139-160 대 :17-41, 둘레 · 모서리 · 크기만 조금씩 다름). 성공 제목이 초록 글자 `#15c47e`(:122 · :129)라 대비가 모자라다. 성공 화면 아이콘 자리가 빈 `<div style="font-size:48px"></div>` 다(이모지를 빼고 남은 흔적). `status-line` 기본색이 위험 빨강이라(:160) "제출 중…" 안내도 빨강으로 보인다.
4. **georu 대응**: 로그인과 같은 `.login-split` 틀 + `.field` + 성공은 `.err2` 형식(아이콘 원 `.done-ico` + 제목 + 다음 행동 버튼).
5. **노력 · 위험**: **S · 낮음**. 로그인과 같은 PR 로 묶는다. 테스트: i18n parity(`_SIGNUP_I18N`).

### 4-3. 오류 쪽 (403 · 404 · 500)
- **지금은 HTML 오류 쪽이 없다.** 예외 처리기가 모든 HTTP 오류를 JSON 으로 돌려준다(server.py:428-432, `errors.py` 택소노미). 브라우저로 없는 주소를 열면 `{"detail":"Not Found","code":"not_found","retryable":false}` 가 그대로 보인다(데모에서 `/nope` 로 확인, `application/json`). 로그인하지 않은 페이지 요청은 `/login?next=` 로 302(auth.py:432).
- **제안**: `Accept: text/html` 이고 경로가 API 가 아닐 때만 georu `.err2`(403 · 404, 셸 안) / `.err-full`(500 · 점검)로 HTML 을 내보낸다. 요청 번호와 "대시보드로" 버튼을 넣는다. JSON 클라이언트의 응답은 그대로 둔다.
- **노력 · 위험**: **S · 중간**(서버 예외 처리기를 바꿈 — `test_error_taxonomy` 가 JSON 형태를 지키는지 확인). 새 테스트가 필요하다: HTML Accept 이면 HTML, 그 밖에는 JSON.

---

## 5. 요약표

hex · style 은 §0 의 방법으로 HEAD 에서 센 값이다(템플릿 + 그 화면의 JS 함수). 공통 셸 · 공용 CSV 모달 · 콘솔 죽은 코드는 따로 줄을 두었다.

| 화면 | 역할 (기본) | 주요 블록 | hex | style= | 노력 | 위험 |
|---|---|---|---|---|---|---|
| 공통 셸 (대시보드) | 전체 | 상단 바 · 계정 메뉴 · 하단 탭 · NLQ · 모달 틀 | 85 | 60 | M | 중 |
| 공용 CSV 미리보기 · 가져오기 | 화면별 | 모달 2 | 35 | 27 | S | 낮 |
| 대시보드 | 전체 (히어로 역할별) | 상태 띠 · 셋업 레일 · 히어로 · 작업 큐 · 보조 카드 10 | 135 | 134 | L | 중~높 |
| 알림 분류 | admin · security · monitor | 요약 띠 · 표 1 · 모달 1 | 31 | 30 | S | 낮 |
| 인시던트 | admin · security | 툴바 · 목록 · 모달 3 | 72 | 66 | S~M | 낮 |
| 자산 현황 | 인시던트 빼고 거의 전체 (매트릭스 admin · security) | 하위 탭 4 · 표 4 · 매트릭스 · 모달 9 | 381 | 391 | L | 높 |
| 심사 준비 | admin · security · monitor · auditor | 히어로 · KPI · 표 · SoA · 카탈로그 · 개인정보 · 스캔 · 리포트 | 510 | 564 | L+ | 높 |
| 계정 | 계정 열람 역할 (admin · security) | 표 4 · 승인 폼 · CSV | 74 | 101 | M | 중 |
| 가이드 | 전체 | 하위 탭 · 마크다운 본문 | 23 | 21 | S | 낮 |
| 공통 셸 (콘솔) | 로그인 사용자 | 상단 바 · 하단 탭 · 모달 2 | 21 | 21 | S | 낮 |
| 콘솔 현황 | 전체 | 온보딩 · KPI · 진단 · 표 3 | 54 | 68 | M | 중 |
| 콘솔 조치 | admin · security | 표 2 | 14 | 17 | S | 낮 |
| 콘솔 자산·담당자 | admin · security · monitor · helpdesk | 목록 · 폼 | 29 | 25 | S | 낮 |
| 콘솔 권한 관리 | admin · security | 카드 6 (가입 · LDAP · 역할 · 열람 · 수집 · 유저) | 77 | 68 | M | 높 |
| 콘솔 감사 로그 | admin · security · auditor | 툴바 · 표 | 14 | 21 | S | 낮 |
| 콘솔 설정 | admin | 토글 · Webhook · 가이드 편집 · Dev Tools | 14 | 24 | M | 낮 |
| 콘솔 죽은 코드 | — | (그리는 곳 없음) | 32 | 26 | S (삭제) | 낮 |
| 로그인 | 비로그인 | 폼 | 22 | 0 | S | 낮 |
| 가입 요청 | 비로그인 | 폼 · 성공 | 25 | 14 | S | 낮 |
| 오류 쪽 | 전체 | (없음 → 신설) | 0 | 0 | S | 중 |
| **합계** | | | **1,648** | **1,678** | | |

> 합계는 §0 파일 단위 표와 일치한다(CSS 33개 제외, 3자리 hex 포함). 계획 §1 의 1,649 와는 세는 방법이 달라 조금 차이 난다.

## 6. 추천 작업 순서

계획 Phase 4 는 "사용자 대시보드 → 알림 분류 → …" 순서다. 이 분석으로는 **공용 컴포넌트를 먼저 만들고, 작은 화면에서 검증한 다음, 컴포넌트를 모아 쓰는 대시보드는 뒤로** 미루는 편이 위험이 적다. 대시보드 히어로는 자산 탭의 `_riskBadge` 와 심사 준비의 증적 공백을 가져다 쓰므로, 그 부품이 먼저 정리돼 있어야 두 번 고치지 않는다.

| 순서 | 묶음 | 이유 |
|---|---|---|
| 0 | **공용 컴포넌트 PR** (§7 의 1~6) + 콘솔 죽은 코드 삭제(테스트 함께 수정) | 화면 PR 마다 같은 배지 · 표 · KPI 를 다시 만들지 않게. 삭제하면 치환 대상이 32개 준다 |
| 1 | 로그인 · 가입 요청 (계획 Phase 2) | 따로 떨어진 화면, 눈에 띄는 결과, tokens.css 링크를 확인 |
| 2 | 알림 분류 | 표 1 · 모달 1. **상태 배지 + 데이터 표 + 요약 KPI** 를 처음 쓰는 곳으로 가장 알맞다 |
| 3 | 인시던트 | 같은 부품 + 모달 통일(`<dialog>`) 시험. 상태색 어긋남(js:57 대 :1150) 정리 |
| 4 | 가이드 · 콘솔 감사 로그 · 콘솔 조치 · 콘솔 자산·담당자 | 모두 S. 툴바 · `.tabs` · 페이지 넘김을 다지는 단계 |
| 5 | 계정 | 표 4개를 공용 표로. RBAC 은 건드리지 않음 |
| 6 | 대시보드 | 앞에서 만든 KPI · 배지 · `.stepper` · `.timeline` 을 조립. 역할별 히어로 headless 확인을 더함 |
| 7 | 콘솔 현황 · 설정 · 권한 관리 | 현황은 대시보드 렌더러와 합칠 기회(§3-1). 권한 관리는 위험이 높아 단독 PR |
| 8 | 자산 현황 | 모달 9개 연쇄. 먼저 headless 클릭 시나리오를 더한 뒤 |
| 9 | 심사 준비 (2~3 PR) | 가장 크고, 증적 · 산출물과 이어짐. 맨 마지막 |
| 병행 | 오류 쪽 HTML | 서버 예외 처리기만 바꿈. 아무 때나 넣을 수 있음 |

## 7. 한 번만 만들 공용 컴포넌트

| # | 컴포넌트 | georu 기준 | 대체할 지금 구현 (HEAD) | 쓰는 화면 |
|---|---|---|---|---|
| 1 | **상태 배지** `statusBadge(kind, value)` — 바탕 10% + 진한 글자 + 상태 아이콘 + 번역 글자 | `.badge` + `ok/warn/err/info` (theme-georu.css:143-152), 아이콘 `status_*` | `TRIAGE_STATUS_COLORS`(js:48) · `STATUS_COLOR`(:1150) · 안 쓰는 `INC_STATUS_COLORS`(:57) · `_riskBadge`(:1996) · `_ctlStatusBadge`(:3070) · `_FRESH_META`(:3076) · `_accFindBadge`(:4313) · 결과 배지(:4304) · `_MINE_IMP_COLOR`(:1422) · console `STATUS_BADGE`(:1913) · `_sourceBadge`(:1921) · `.badge.online/offline`(css). 인라인 알약 모양만 dashboard 26 · console 19곳 | 모든 표 화면 |
| 2 | **데이터 표** — georu 머리, 정렬 · 빈 상태 · 페이지 넘김 포함 | `table`/`th`(theme-georu.css:131-138) + `nav.pagination`(components-extra.css:17-24) | `<table>` dashboard 30 · console 13개(그중 인라인 `<table style>` 26 · 1). 장식색 `<th>` 41곳. 복사된 `_pgApply` 두 벌 | 알림 · 인시던트 · 자산 · 심사 · 계정 · 콘솔 전부 |
| 3 | **KPI 타일** — `.k`/`.v` + tone + 아이콘 + 눌러서 이동 | `.grid.kpi > .card` · `tone-*` · `.stat-ico` · `.card.clickable` | `_heroKpi` · `.metric-card` · `.mori-strip .ms-metric` · `.stat-mini` · `_metricCard` · 콘솔 `renderOverview` | 대시보드 · 알림 · 인시던트 · 심사 · 계정 · 콘솔 현황 |
| 4 | **빈 상태 · 불러오는 중 · 실패** | `.empty` · `.skeleton` · 실패는 `.alert.err` + [다시 시도](`retryable` 사용, errors.py) | `class="empty"` 한 줄 99곳(dashboard.js), "로딩 중…" 글자 | 전부 |
| 5 | **모달** — 네이티브 `<dialog>` 하나, 머리 · 본문 · 발 · 위험 확인 | `.modal` + 사용자 컴포넌트 Modal(알림 · 확인 · 위험 확인 · 폼 · 긴 내용) | `<dialog>` 9 · `.modal-overlay` 14 · JS 생성 오버레이 · `alert/confirm/prompt` 29회(dashboard 21 · console 8) | 전부 |
| 6 | **툴바 (필터 줄)** | `.toolbar`(theme-georu.css:163-176, 고른 필터는 `.on`) | `.asset-search-bar` · 인시던트 필터(incidents.py:13) · 감사 로그 필터(console_tabs.py:323) · 같은 인라인 입력칸 문자열 23곳 · `const inp=` 6곳 | 인시던트 · 자산 · 계정 · 감사 로그 |
| 7 | **알림 띠** | `.alert.info/ok/warn/err` (+ `role="alert"`/`status`) | `border-left:3px solid` 안내 4곳 · 색 글자 `.status-line` 결과 메시지 | 알림 · 콘솔 계정 수집 · 로그인 · 저장 결과 전부 |
| 8 | **하위 탭 · 세그먼트** | `.tabs`(+`.cnt`) · `.segmented` | `.asset-sub-nav` · 가이드 하위 탭(JS 인라인) · 인프라 24h/12h 인라인 버튼 | 자산 · 가이드 · 대시보드 · 심사 · 콘솔 권한/설정 |
| 9 | **진행 표시** | `.ring-progress` · `.progress` · `.stepper` | `.mori-ring` · 조치율 인라인 막대(js:439) · `.mori-rail` | 대시보드 · 심사 · 콘솔 온보딩 |
| 10 | **설명 목록 · 코드 블록 · 타임라인** | `dl.desc-list` · `.code-block` · `.timeline` | `_kv`(js:1462) · 인시던트 정보 · `#acctcol_cmd` pre · 워크플로 템플릿 · Recent Activity · 인시던트 노트 | 자산 상세 · 인시던트 · 콘솔 · 심사 |
| 11 | **드롭다운 메뉴 · 팝오버** | `.dd-menu` · `details.popover` | 계정 메뉴 두 벌(dashboard.py:50-66 · console.py:39-55) | 셸 · 테마 고르기(1B) |

**공용 컴포넌트를 만들 때 지킬 것**
- 상태 이름 → (tone, 아이콘, i18n 키)를 **한 표**(`STATUS_TONE`)에 모은다. 지금 같은 상태가 화면마다 다른 색인 것(알림 분류 미확인 파랑/빨강, 인시던트 open 노랑/빨강)을 여기서 한 번에 바로잡는다.
- 소스(zabbix · trivy · loki …)와 중요도(상 · 중 · 하)는 상태가 아니다 → `.chip.soft`(색 없음)로 내린다. 상태색은 상태에만 쓴다(계획 Phase 0-2).
- 배지 · 표 머리 · 페이지 넘김 글자는 모두 `tt()` 키로. "이전/다음", `<th>Host</th>` 같은 박힌 글자를 없앤다.
- 표 컴포넌트는 지금 `_pgApply` 의 동작(10행 이하면 바 숨김, 크기 10~100)을 그대로 유지해, 화면마다 결과가 바뀌지 않게 한다.

## 8. 테스트 공백 (개편 전에 더하면 좋은 것)

- `test_dashboard_render` · `test_console_render` 는 **구조 불변식만** 본다(패널 id · 함수 이름 · data-i18n 개수). 화면별 블록이 있는지는 확인하지 않는다 → 화면마다 핵심 id(예: `triage_table` · `pdca_hero` · `risk_matrix_card`)가 남아 있는지 검사를 더한다.
- 헤드리스 검사(`scripts/*_headless_check.py`)는 탭 전환과 EN 잔존만 본다 → 모달 열기(트리아지 · 인시던트 · 호스트 상세 · 위험 평가)와 역할별 히어로(admin 대 helpdesk)를 시나리오로 더한다.
- JS 문자열에 박힌 한국어(`이전` · `다음`)와 영어 표 머리는 EN 가드에 걸리지 않는다 → `tt()` 로 바꾼 뒤 `test_i18n_parity` 의 `test_every_tt_key_exists_in_page_dictionary` 가 덮게 한다.
- 계획 Phase 6 의 axe 검사를 화면 단위로(로그인 · 대시보드 · 알림 · 자산 · 심사 · 콘솔 권한) 돌리고, 위 순서대로 위반 0 을 게이트로 둔다.
