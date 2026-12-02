# georu 개편 UI/UX 검토 — 페이지별 "어울리지 않는 곳"

- 검토일 2026-11-29 · 브랜치 `feature/design-system` · 데모 http://localhost:18000 (admin · security · monitor · auditor · helpdesk)
- 원자료 3건을 합침: 공용 기반(토큰 · 부품 · 셸 · 인증 · 오류 · 미리보기), 사용자 대시보드(/ui), 관리 콘솔(/admin)
- 방법: Playwright 1440×900 · 390×844, KO/EN, 4 테마, axe-core(wcag2a/aa · 21a/aa), 쓰기 요청 차단
- 기준: georu-design — 입력 44px · 글자 15px(40~50대), 관리자 컨트롤 `--ctl-h:38px`, 토큰 색만 사용, 상태 = 색 + 아이콘 + 글자, WCAG AA
- 스크린샷: 경로는 `scratchpad/uiux/shots/` 기준(`foundation/` · `dashboard/` · `console/`)임. **세션 임시 폴더라 곧 지워짐.** 필요하면 `scripts/capture_screens.py`로 다시 찍을 것.
- 상태 표기: **진행 중** = 지금 하고 있는 조화 작업 범위에 들어감 · **미착수** = 아직 손대지 않음

---

## 1. 요약

- **점수(1~5)**: 공용 기반 평균 **3.6**(오류 쪽 4.6 · 로그인 3.7 · 미리보기 2.9) · 사용자 대시보드 **3.3**(NLQ · 계정 메뉴 블록 2.4) · 관리 콘솔 **3.4**(console.css 2.4 · console.py 2.7).
- **결론**: 부품을 하나로 모은다는 목표는 거의 이뤘음(dashboard.js hex 1,036 → 0, native alert 21 → 0, 모달 `ui-modal`로 통일). 그런데 **부품을 감싸는 옛 페이지 규칙(`@layer legacy`, 페이지 `.card` · `button` · `thead th`)이 부품이 정하지 않은 속성을 채워서** 한 화면에 두 디자인이 겹쳐 보임.
- 겉으로 가장 크게 보이는 어긋남: 카드 반경 20px 안에 8px 부품, 상단 바 버튼 3~4가지 모양, EN 표 머리만 대문자, 툴바 검색 아이콘 처짐, 카드끼리 붙음, KPI 크기 섞임.
- 기능 결함: 모바일 위험 매트릭스 "상" 열 잘림, 콘솔 390px 카드 잘림 · 1440px 가로 넘침(EN +209px), 탭 권한 저장 확인창이 "저장했어요."로 시작함.
- 기준 미달: 컨트롤 28~34px(georu 38/44px), 보조 글자 10~12.5px, 상태 배지 대비 4.06~4.48:1(axe serious가 거의 모든 화면에서 남).
- **지금 수정 중**: 토큰 척도(`--fs` · `--sp` · `--ctl-h` · `--tag-h` · 상태 글자 토큰), 부품 범위 리셋, `.ui-card` · `.ui-section-head`, 상단 바 `.ui-btn` 통일, 간격 리듬, 콘솔 legacy 입력 · 넘침 · 잘림, 확인창 문구, `<main>`, 매트릭스 잘림, 검색 아이콘, KPI 크기, NLQ · 계정 메뉴 · 하단 탭. 나머지(i18n 혼용, 모바일 표 카드화, 역할별 홈, 접근성 마감 등)는 **미착수**.

---

## 2. 페이지별 "어울리지 않는 곳"

> 칸: **무엇이 어색한가** · **근거**(file:line, 실측, 캡처) · **고칠 것** · **원인**(R#, §3) · **상태**
> 여러 보고서가 같은 것을 지적한 경우에는 한 번만 적음. 모든 화면에 공통인 항목은 2-0에 모음.

### 2-0. 모든 앱 화면 공통 (셸 · 상단 바 · 카드 틀)

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| 상단 바 버튼이 모양 3~4종임. 포털 알약 30~33px, 테마 각진 36~38px, 새로고침 알약 29~32px · 13px, 계정 알약 | `foundation/shell_ui_blue.png` · `console/d-ko_logs.png`, dashboard.py:50-53 · console.py:38-40 인라인 style, dashboard.css:24 · :46, console.css:22-25 · :41 | 모두 `.ui-btn`(`--ctl-h`), 인라인 style 삭제, 알약은 칩 전용 | R3 | 진행 중 |
| 카드 반경이 앱마다 다름. 콘솔 `.card` 20px 안에 8px 표 · KPI · 스테퍼가 들어가 "둥근 상자 안 각진 상자"가 됨. 모바일은 양쪽 모두 16px | console.css:37 · :79, dashboard.css:28 · :70, `console/d-ko_remediation.png` | `.ui-card`(`--gr-r-card` 8px · `--gr-shadow`)로 통일하고 페이지 `.card` 4곳 삭제 | R1 | 진행 중 |
| 카드 제목 무게가 셋임. `.card h2` 16/800, 진단 summary 15/700, `.set-h` 15/700, 모달 17/700. 800은 georu에 없는 굵기 | console.css:38 · :138 · :145, components.css:128 | `.ui-section-head` 제목 한 가지(16~17/700) | R5 · R6 | 진행 중 |
| 화면 단위 동작(패널 편집 · 새로고침 · CSV)이 카드 밖이나 툴바 끝에 따로 떠 있음 | `dashboard/ko_d_dashboard.png`, `console/d-ko_remediation.png` | 화면 동작은 상단 바 `.top-actions`로, 카드 동작은 섹션 머리 오른쪽 슬롯으로 | R6 | 진행 중 |
| 툴바 검색 돋보기가 입력칸 왼쪽 아래 테두리에 걸침. 모든 툴바에서 같음(알림 · 인시던트 · 자산 · 계정 · 조치 · 로그 · LDAP) | components.css:118(`top` 없음, svg가 `span#…_search_icon` 안에 있음) | `.search svg{top:50%;transform:translateY(-50%)}` | R2 | 진행 중 |
| 한 줄 안에 높이가 섞임. 툴바 34px 옆에 행 버튼 `.sm` 28px, 페이저 32/30px, 모달 입력 38px(실제로는 56px로 부풂) | components.css:65 · :96 · :107 · :113 · :138 | `--ctl-h` 40px · sm 32px · 터치 44px 토큰 공유 | R4 | 진행 중 |
| EN 화면에서만 표 머리가 대문자 + 자간("RANK · RISK LEVEL", "CONNECTOR") | dashboard.css:10 · console.css:10 `thead th{text-transform:uppercase}`, `.ui-table th`는 이 속성을 선언하지 않음, `foundation/shell_ui_en.png` | 부품 범위 리셋 | R2 · R7 | 진행 중 |
| 상태 배지(11~12px)가 10% 바탕 위에서 대비 4.06~4.48:1. axe serious: 미리보기 137 · 콘솔 현황 17 · /ui 6 · 개요 모달 10 | tokens.css:22-25, components.css:9-13 | `--gr-success/warning/danger-text` 글자 토큰, 배지 sm 최소 12px | R9 + 대비 | 진행 중 |
| 눌린 KPI 이름 4.28:1, 연한 바탕 위 primary 글자 4.15~4.41(teal · purple · blue), readOnly 입력 4.39 | components.css:31-32 · :116 · :282 | 연한 바탕 위 글자는 `--gr-primary-dark`, 눌린 `.k`와 readOnly 글자는 `--gr-body` | 대비 | 진행 중 (상태 글자 토큰 범위) |
| 카드끼리 간격이 0이거나 화면마다 다름(홈 · 자산은 붙고 컴플라이언스만 16px) | dashboard.css:137만 있음 | `.tab-panel` 스택 gap 16px 하나 | R5 | 진행 중 |
| `<main>` 랜드마크가 없어 모든 탭에서 axe landmark-one-main · region이 남 | console.py:32 `div.wrap`, /ui · /design 동일 | `<main id="main">` + skip link | — | 완료 (Phase A) |
| 메뉴를 접으면 브랜드 링크 이름이 없어짐(axe link-name serious) | _shell.py:73-76, shell.css:88 | `aria-label="MORI 홈"` | — | 진행 중 |
| 접힌 메뉴 라벨이 `title` 툴팁뿐이라 키보드 초점에서는 보이지 않음 | `foundation/shell_ui_mini_hover.png` | `:focus-visible`에도 보이는 CSS 툴팁 | — | 완료 (Phase A) |
| ink 테마에서 활성 · hover · 초점 링이 본문 글자색과 거의 같아 구분이 안 됨 | tokens.css:62-66, `foundation/shell_ui_ink.png` | ink 전용 soft/10 진하게 + `--gr-focus` 분리 | — | 완료 (Phase A) |
| 셸 메뉴 38px · 햄버거 36px · 소제목 11.5px(서랍 터치 기준 미달) | shell.css:17 · :25 · :51 | ≤900px에서 44px, 소제목 12.5px | R4 · R5 | 완료 (Phase A) |
| 빈 상태 아이콘이 의미를 구분하지 않음. "아직 데이터 없음" · "꺼짐" · "할 일 없음"이 모두 검색 돋보기로 나옴 | ui-kit.js:133 기본값, 콘솔 LDAP · 가입 · 대시보드 인시던트 노트 | `empty(text,{icon})`로 나눔(수집 전 inbox · 꺼짐 플러그 · 완료 체크) | — | 부품 완료 (Phase A `MoriUI.empty(text,{icon})`) · 화면별 아이콘 지정은 페이지 작업 |
| 접이식이 3종임: 진단 ▸ 12px 회색, `.onb-fold` 마커 없음, "읽는 법" 브라우저 ▶ | console.css:50-53 · :116 · :129 | 공용 `.ui-fold`(셰브런 16px) | R6 | 부품 완료 (Phase A `.ui-fold` · `.ui-fold.block`) · 콘솔 3곳 교체는 콘솔 작업 |
| 언어 토글 1px 검정 테두리 · 24px, 테마 팝오버 이름 "Georu 파랑 (기/본)"이 줄바꿈됨 | tokens.css:72-86, `foundation/theme_picker_open.png` | `--gr-line` 테두리 · 32px, `min-width:220px; nowrap`, "파랑 (기본)" | R3 | 완료 (Phase A) |

### 2-1. 로그인 · 가입 · 오류 쪽

전체적으로 georu에 가장 충실함(44px · 15px · 토큰 · axe 0). 어긋남은 **앱 안으로 들어갔을 때 다른 시스템처럼 보이는 것**임(R8).

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| 로그인 후 앱으로 넘어가면 44px → 34px, 6px 버튼 → 12px 옛 버튼, 카드 20px로 바뀜. 로고 마크도 44/10 · 32/8 · 30/8px로 각각 다름 | auth.css:13 · error.css:7 · shell.css:13, `foundation/login_ko_d.png` → `shell_admin_blue.png` | `.ui-logo-mark`(sm · md · lg), 인증 쪽도 components.css를 불러 씀 | R8 | 완료 (Phase A) |
| 로그인 오류 띠 `.alert.err`에 아이콘이 없어 앱의 `.ui-alert`와 다름 | auth.css:51, `foundation/login_ko_d_error.png` | `.ui-alert` 마크업 사용 | R8 | 완료 (Phase A) |
| 900px 이하에서 브랜드 패널을 통째로 숨겨 로고 · 제품 이름이 없음 | auth.css:69, `foundation/login_en_m.png` | 모바일에서는 `.ls-logo`만 폼 위에 표시 | — | 완료 (Phase A) |
| 브랜드 패널 그림이 바닥에 붙어 가운데 300px가 빔 | auth.css:23 | `justify-content:center` 또는 그림 max-height | — | 완료 (Phase A) |
| 아이디 placeholder "admin"이 미리 채운 값처럼 보이고 계정 이름을 암시함 | auth_pages.py:58 | 비우거나 "예: hong.gildong" | — | 완료 (Phase A) |
| 가입 폼에 필수 표시 · `aria-invalid` · 첫 오류 칸 초점이 없음. 제출 중에도 버튼이 활성 | auth_pages.py:130-152 | "(필수)" + `required`, 제출 중 disabled | — | 완료 (Phase A) |
| 링크 · 체크박스 초점이 브라우저 기본 검정 링, 체크박스 16px | auth.css:39 · :46, `foundation/login_ko_d_focus.png` | 공용 초점 링, 체크 20px | — | 완료 (Phase A) |
| 오류 쪽 한글이 단어 중간에서 줄바꿈됨("확인하/거나"), 로고 마크와 링크가 따로 있음 | error_pages.py:175, `foundation/error_404_ko.png` | `word-break:keep-all`, 한 `<a>`로 감쌈 | — | 완료 (Phase A) |

### 2-2. 사용자 대시보드 — 홈

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| 셋업 진행 카드와 "지금 봐야 할 보안 현황" 카드 사이 간격 0(다른 블록 사이는 16px) | `dashboard/ko_d_dashboard.png` y≈452 | 스택 gap 16px | R5 | 진행 중 |
| KPI 크기가 세 가지임. 상태 띠 3칸 · 히어로 4칸(110px, 아래가 빔) · 작업 큐 타일(이름이 2~4줄로 꺾임) · 계정 `.sm` | screens/dashboard.py, dashboard.css:293 | 기본 · `.sm` 두 가지만, 높이 맞춤 | R5 · R9 | 진행 중 |
| 위계가 흐림. KPI 줄 3개, 빨간 큰 숫자 10개 이상 | `ko_d_dashboard.png` | 상태 띠와 히어로를 합쳐 KPI 한 줄(최대 5), 작업 큐는 표로 | — | 완료 (Phase B — 상태 띠 + 히어로 → KPI 한 줄 최대 5. 작업 큐 표 전환은 보류) |
| [패널 편집] 28px가 카드 밖 오른쪽 위에 따로 있고, "업데이트: …" 13.5px가 카드 밖 회색 바닥에 떠 있음 | `ko_d_dashboard.png` | 둘 다 상단 바나 페이지 머리 행동 자리로 | R6 | 진행 중 |
| 아래 패널 그리드가 460px 고정이라 오른쪽 220px가 비고, 크기 조절 손잡이 ◢가 늘 보임 | dashboard.css:108-116 | `grid auto-fill minmax(420px,1fr)`, 손잡이는 편집 모드에서만 | R5 | 진행 중 (간격 리듬) |
| 계정 거버넌스 머리줄에 요약 · [CSV] · ghost 링크가 꺾여 들어감 | screens/dashboard.py:83-87 | 요약은 부제 줄로, 머리에는 버튼 둘만 | R6 | 진행 중 |
| 위험도와 심각도가 같은 낱말 · 같은 배지("높음")를 씀. 행마다 "자동 제안" 칩 · 채움 배지 · 10% 배지가 섞여 무게가 셋으로 갈림 | `ko_d_dashboard.png` 위험 TOP, js:302-310 | 심각도는 `CVSS` 칩으로 구분, "자동 제안"은 행에서 뺌 | R9 | 완료 (Phase B — 심각도 = 색 없는 `CVSS · 높음` 칩, 자동 제안 칩 삭제) |
| 셋업 CTA "증적 공백 27건 보러 가기 →"가 어느 카드의 버튼인지 모호함 | `ko_d_dashboard.png` | 해당 타일 sub 줄의 링크로 | R6 | 완료 (Phase B — 증적 공백 칸 둘째 줄 "심사 준비에서 보기 →") |
| 위험 TOP "순위" 열이 넓어 숫자가 가운데에 떠 보임 | — | num 열 64px | — | 완료 (Phase B) |
| 모바일에서 위험 TOP 표의 심각도 · 점수 열이 화면 밖에 있고 CVE가 3줄로 꺾임 | `ko_m_dashboard.png` | ≤600px 카드 목록 | — | 완료 (Phase B — `mobile: 'cards'`) |
| helpdesk 히어로 빈 상태 "취약점 없음"이 실제로는 담당 서버 0건이라서임. auditor에게는 '내 서버 조치율'이 맞지 않는 내용임 | `role_helpdesk_dashboard.png`, js:326 | "담당 서버가 아직 없어요" + [프로필 편집], 역할별 히어로 | — | 완료 (Phase B — 담당 서버 없음 안내 + [프로필 편집], auditor 히어로 = 심사 준비 · 24h 경보) |

### 2-3. 사용자 대시보드 — 알림 분류

개편 시범 화면답게 가장 깔끔함(3.7).

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| 툴바 34px 옆에 표 [처리] 28px, "자동 갱신" 12.5px | `ko_d_triage.png` | 한 높이 토큰 | R4 | 진행 중 |
| 청록 안내 띠가 카드 안에서 가장 진한 색 덩어리라 KPI보다 먼저 눈에 띔. 다른 탭에는 이런 띠가 없음. 문구도 "접수 → 조사중 → 완료"라 화면 상태 이름(미확인 · 검토 중 · 조치 완료)과 다름 | screens/triage.py:16 | 접는 `ui-fold`로 바꾸고 상태 낱말을 화면과 맞춤 | R6 | 완료 (Phase B — 도움말 서랍으로, 상태 낱말 맞춤) |
| 표 머리 "분석관" vs 모달 "담당자"(같은 사람), 소제목 "최근 24시간"인데 오래된 경보가 보임 | `ko_d_modal_triage.png` | 용어 통일 | — | 완료 (Phase B — "담당자" 하나, 소제목 "최근 24시간" 삭제) |
| 모바일에서 8열 표의 상태 · [처리]가 화면 밖에 있고 행 높이가 120px | `ko_m_triage.png` | 카드 목록 또는 행 탭으로 모달 열기 | — | 완료 (Phase B — 카드 목록 + 전체 폭 처리 패널) |
| 경보 표에 인라인 style 5곳 | dashboard.js:925-937 | `.clip` · `.sub` 클래스 | — | 완료 (Phase B) |

### 2-4. 사용자 대시보드 — 인시던트

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| 툴바가 두 덩어리로 갈라짐. 검색 · 날짜 · [조회] 뒤에 빈칸이 있고, [CSV] · [+ 새 인시던트]가 툴바 밖처럼 보임 | `ko_d_incidents.png`, `.count margin-left:auto` | 만들기 · CSV는 섹션 머리로, 툴바는 거르기만 | R6 | 진행 중 |
| 상세 모달에 바닥 줄이 없고 ✕만 있음. 호스트 상세는 바닥 "닫기"가 주 버튼(파랑)임. 읽기 모달 닫기 모양이 셋 | dashboard.py:368, `ko_d_modal_incident_detail.png` · `ko_d_modal_host_detail.png` | 읽기 모달 바닥 "닫기"는 항상 보조 `.ui-btn` | R3 | 완료 (Phase B — 읽기 패널 바닥 [닫기] = 보조 `.ui-btn`) |
| "생성" · "수정" 열 값이 같음, 목록마다 UUID가 보임 | js:1115 | "수정"만 남기고 상대 시간, UUID 숨김 | — | 완료 (Phase B — "수정"만 상대 시간, UUID 는 상세에만) |
| 상세 모달 사람 입력이 4개이고 안내가 placeholder에만 있음 | dashboard.py:152-157 | "변경자"는 자동, 안내는 `.hint` | — | 완료 (Phase B — 안내는 `.hint`, 비우면 로그인 사용자) |
| 생성 모달에 인라인 onclick · style | incidents.py:36-64 | 위임 리스너 | — | 완료 (Phase B — data-close · 위임 리스너) |

### 2-5. 사용자 대시보드 — 자산 (PC · 서버 · 취약점 · 내 서버 + 모달)

반응형 점수 1. 가장 고칠 것이 많은 화면임.

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| **모바일에서 위험 매트릭스 "상" 열(값이 있는 유일한 칸 9점 4건 · 6점 2건)이 잘리고 스크롤도 안 됨** | dashboard.css:19 legacy `table{min-width:480px}` + :70 `.card{overflow:hidden}`, `ko_m_assets_trivy.png` | legacy 두 규칙 삭제, `.risk-matrix{min-width:0}` | R2 | 진행 중 |
| 위험 매트릭스 카드와 취약점 현황 카드 간격 0 | dashboard.css:311-321, `ko_d_assets_trivy.png` y≈612 | 스택 gap | R5 | 진행 중 |
| 매트릭스 카드 안 테두리가 셋(실선 DoA 상자 · 점선 "기본 수용" 칸 · 칩 안의 배지 범례), DoA 상자 안에 34px 선택과 28px [저장]이 섞임 | `ko_d_assets_trivy.png` | DoA는 섹션 머리 한 줄(같은 높이), 범례는 배지만 | R6 · R9 | 진행 중 (섹션 머리 · 높이) |
| 매트릭스가 카드 폭의 1/3만 쓰고 오른쪽 2/3가 빔. 축 설명 · 범례가 칸과 떨어져 있음. 칸 글자 11px, 0건 숫자는 대비 1.61 | components.css:294-297 · :314 범례 opacity .6 = 2.59:1 | 칸 112px, 축 이름은 표 머리에, 범례는 표 아래, 0은 '–', 오른쪽에 구간별 TOP 3 | R9 | 완료 (Phase B — 칸 112px, 축 이름 표 머리, 범례 표 아래, 0 → '–', 오른쪽 TOP 3) |
| 매트릭스 칸 `.acc`가 청록(info)이라 빨강 · 노랑 칸 안에 의미 색이 두 개 공존함 | components.css:297 | `currentColor` + 굵기 | — | 완료 (Phase B — `currentColor` + 굵기) |
| 매트릭스 칸 aria-label이 보이는 글자를 포함하지 않음(axe label-content-name-mismatch 9) | `report_a.json` | "9점 매우 높음 4건 — …"로 시작 | — | 완료 (Phase B — aria-label 대신 보이는 글자 + 낭독 꼬리) |
| 카드 머리 [CSV][가져오기][새로고침]이 `.sm` 28px 3개라 주 행동이 모호함 | `ko_d_assets.png` | 34px 이상, 가져오기는 ⋯ 메뉴로 | R4 · R6 | 진행 중 (높이 · 섹션 머리) |
| "자산 현황 업데이트: …"가 카드 밖에 있음(홈과 같은 문제) | `ko_d_assets.png` | 섹션 머리 meta | R6 | 진행 중 |
| 취약점 행마다 "위험점수" 배지 + "자동 제안" 칩이 두 개씩 붙음 | `ko_d_assets_trivy.png` | 홈과 같이 정리 | R9 | 완료 (Phase B) |
| 날짜 범위 "탐지일: [ ] ~ [ ]"에서 모바일 "~"가 줄 끝에 혼자 남음. 콘솔 로그는 "시작일 · 종료일"이라 패턴이 둘 | `ko_m_assets_trivy.png` | `.ui-range` 묶음 한 패턴 | — | 완료 (Phase B — /ui 탐지일 · 인시던트 기간 `.ui-range`. 콘솔 로그는 콘솔 작업) |
| 하위 탭이 모바일에서 첫 탭이 잘린 채 시작함("t) 3"), 가장자리 힌트가 없음 | `ko_m_assets_trivy.png` | `scroll-padding-inline:16px` + 가장자리 흐림 | — | 완료 (Phase B — scroll-padding · snap. 가장자리 흐림은 그라디언트 금지 규율로 생략) |
| 모달 M4 취약점 목록: CVE가 3줄로 꺾이고 행마다 28px 버튼 2~3개 | `ko_d_modal_vuln_list.png` | CVE nowrap, [조치 ▾] 하나 | — | 완료 (Phase B — 패널 70%, CVE nowrap, [조치 ▾] 메뉴 하나) |
| 모달 M9 호스트 상세: [수정]이 글자 줄과 어긋나고, 조치현황 KPI 3칸이 크며, 로컬 계정은 스피너만 돎 | `ko_d_modal_host_detail.png` | `align-items:center`, KPI `.sm`, `ui-skeleton` | R9 | 진행 중 (KPI 크기) |
| 플랫폼 칩이 `windows` · `darwin` 내부 이름으로 나옴 | `ko_d_assets.png` | "Windows" · "macOS" | — | 완료 (Phase B) |

### 2-6. 사용자 대시보드 — 컴플라이언스(심사 준비)

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| KPI 두 크기가 위아래로 붙음. 히어로 `.sm`(20px · 72px) 아래 기본(28px · 110px)이 있고, 같은 정보(실패 7)가 두 번 나옴 | compliance.py:27 · :31, `ko_d_compliance.png` | 한 줄로 합침(도넛 · 통과/경고/실패 · 미조치 · 기한초과) | R9 | 진행 중 (크기) · 합치기 미착수 |
| 통제 카탈로그 관리 바에 28px 버튼 · 34px 선택 · 20px 배지가 한 줄에 섞이고, ghost "새로고침" 옆에 테두리 "전체 증적 ZIP"이 있음 | `ko_d_cmp_catalog.png` | 같은 높이 · 같은 종류, 키 관리는 ⋯ 메뉴로 | R3 · R4 | 진행 중 (높이) · 메뉴 이동 미착수 |
| 커버리지 설명 글이 KPI 아래 여백 없이 붙음 | dashboard.css:174 | 간격 리듬 | R5 | 진행 중 |
| ISO 카테고리 표 머리 44px vs 미조치 표 머리 34px(legacy `th` 패딩 누수) | dashboard.css:9 | 부품 범위 리셋 | R2 · R7 | 진행 중 |
| 수기 증적 모달: 주 행동 [기록]이 몸통 안 28px이고 바닥 [닫기]는 34px(저장이 닫기보다 작음) | `ko_d_modal_evidence.png` | [기록]을 바닥 주 버튼으로 | R3 | 완료 (Phase B — 패널 바닥 주 버튼) |
| ISO 섹션마다 한 행짜리 표를 반복함 | `ko_d_compliance.png` 아래 | 프레임워크마다 표 하나 | R7 | 완료 (Phase B) |
| PDCA 카드 4장이 3열이라 Act가 혼자 둘째 줄에 남음 | — | `repeat(4,1fr)` | R5 | 완료 (Phase B) |
| 한국어 화면에 "취약률 (Fail/Weakness)" · "lite 커버리지" · "A.5 Organizational controls"가 섞임 | `ko_d_cmp_catalog.png` | 한국어 + 괄호 영문 | — | 완료 (Phase B — "간이 커버리지 (lite)", ISO 도메인 "A.5 조직적 통제 (Organizational)") |
| 모바일에서 미조치 표 상태 · 기한 열이 화면 밖에 있고, 도넛이 화면의 1/4을 차지함 | `ko_m_compliance.png` | 카드 목록, 도넛 72px | — | 완료 (Phase B — 카드 목록, 도넛 72px) |

### 2-7. 사용자 대시보드 — 계정 · 가이드

| 화면 | 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|---|
| 계정 | 빈 상태 안 버튼이 `.sm` 28px라 큰 안내문 아래에서 작게 보임 | `ko_d_accounts.png` | 기본 크기 주 버튼 | R4 | 진행 중 |
| 계정 | 값이 모두 0인데 KPI 7칸(최소폭 128px, 다른 탭은 160px)이 한 줄을 차지함 | dashboard.css:293 | 수집 전에는 KPI 숨김, 160px | R9 | 진행 중 (KPI 크기) |
| 계정 | 하위 탭 위 소제목이 탭 이름을 반복함, `account`/`sudo` · "username"이 번역되지 않음 | accounts.py:28 | 빼거나 caption, i18n | — | 완료 (Phase B) |
| 가이드 | "기본 내용" 칩이 제목 줄 끝에서 상태 정보를 칩 모양으로 보여 줌 | `ko_d_guides.png` | 제목 아래 meta 줄 | R6 | 진행 중 (섹션 머리) |
| 가이드 | ISMS 인용 상자(포인트 색 왼쪽 막대)가 `.ui-alert t-info`와 다름 | — | `.ui-alert t-info` | — | 완료 (Phase B) |
| 가이드 | 고른 세로 탭 글자 4.25:1 | `report_a.json` | `--gr-primary-dark` | 대비 | 진행 중 |
| 가이드 | 코드 블록에 [복사]가 없고 키보드 스크롤이 안 됨(axe scrollable-region-focusable) | — | 렌더러가 `MoriUI.code()` 사용 | — | 완료 (Phase B) |

### 2-8. 사용자 대시보드 — 모달 · NLQ · 계정 메뉴 · 하단 탭

개편이 닿지 않은 마지막 블록임(평균 2.4).

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| **NLQ 대화상자만 옛 디자인임**: 22px 모서리, 위쪽 알약 "닫기", 바닥 없음, 고정폭 textarea, 굵은 13.5px 옛 버튼. KO 화면에서도 "Interpret · Run Query · Download CSV" | dashboard.py:418-433, dashboard.css:13 · :58, `ko_d_modal_nlq.png` vs `ko_d_modal_triage.png` | `ui-modal` + `.m-head/.m-foot`, `data-i18n` | R2 · R3 | 완료 (Phase B — 슬라이드 패널 `nlq`, 버튼 번역) |
| NLQ FAB이 표 마지막 열 · 마지막 [처리] · "총 n건"을 덮음(데스크톱 · 모바일). 화면에서 가장 큰 파란 덩어리라 KPI보다 먼저 보임 | `ko_d_dashboard.png` · `ko_d_triage.png` · `ko_d_assets_trivy.png` | 본문 `padding-bottom:88px` 또는 상단 바로 이동, 보조 색 | — | 완료 (Phase B — FAB 삭제, 독 [질의] 자리) |
| 계정 메뉴: 아이콘 · hover 없는 굵은 글자, 로그아웃은 분홍 알약(rgba 하드코딩), 그림자 `rgba(0,0,0,.45)`. 테마 팝오버와 다른 디자인 | dashboard.py:52-53, dashboard.css:61, `ko_d_account_menu.png` | 테마 팝오버(`.tp-opt`) 모양, `--gr-shadow-lg` | R3 | 진행 중 |
| 계정 메뉴에 `aria-expanded` · Esc · 초점 이동이 없음 | dashboard.js:5875-5884 | 팝오버 패턴 | — | 완료 (Phase A) |
| 하단 탭(모바일): 10px 글자 · 아이콘 없음 · 약 34px · 6칸, 계정 탭이 없음 | dashboard.py:372-391, dashboard.css:84-101 | 아이콘 + 12px + 56px, 5칸 넘으면 "더보기" | R4 · R5 | 진행 중 |
| 모달 입력 38px/14px인데 box-sizing이 없어 56px로 부풀고 dialog 오른쪽 끝이 잘림 | components.css:138, `foundation/modal_form_d.png` | 부품 범위 리셋 + 44px/15px | R2 · R4 | 진행 중 |
| `info_modal` · `nlq_guide_modal`이 옛 `.guide-dialog`(확인 버튼이 인라인 색) | dashboard.py:81-99 | `MoriUI.alert`로 대체 | R2 | 완료 (Phase B — MoriUI.modal 알림 · "예시 ▾" 팝오버) |
| NLQ 결과 표가 인라인 style 표임(머리 "Source/Summary/Record ID" 영어 고정, 11px) | dashboard.js:717-739 | `MoriUI.table` | R7 | 완료 (Phase B) |
| 모달 ✕에 focus-visible 스타일이 없음 | components.css:129 | 공용 초점 링 | — | 완료 (Phase A) |

### 2-9. 관리 콘솔 — 개요(현황)

평균 2.9. 반응형 1점.

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| **1440px에서 위험 요약 카드가 상단 바 경계 밖으로 20px(EN 209px) 튀어나감** | console.css:136 `.ov-cols{1fr 1fr}`, `console/d-en_overview.png`(폭 1649) | `minmax(0,1fr)` + 표 감싸개 스크롤 | — | 진행 중 |
| (모바일) 표 카드 오른쪽 테두리가 잘림 | console.css:76 `html,body{overflow-x:hidden}`, `m-ko_overview.png` | 숨김 삭제, 원인 수정 | — | 진행 중 |
| 온보딩 안에 스테퍼 칸 · 파란 머리 커넥터 표 · `.onb-fold` 접이식 4개가 같은 테두리 굵기로 쌓여 위계가 없음. 900px를 넘겨 KPI가 스크롤 아래로 밀림 | console.css:128-130, `d-ko_overview.png` | 접이식은 구분선 목록으로, 온보딩은 접힘을 기억하거나 "다음 할 일 1개" 띠로 | R1 · R6 | 완료 (Phase B 콘솔) — 접이 → `.ui-folds` 구분선 목록, 접힘 기억(localStorage) + "다음 할 일 1개" 띠, 용어 접이는 도움말 서랍 |
| 제목과 스테퍼 사이 간격이 거의 0(/ui는 약 20px) | R6 근거, `foundation/shell_admin_blue.png` | `.ui-section-head` 아래 여백 | R6 | 진행 중 |
| KPI 7장이 6+1로 줄바꿈되어 "수집 레코드" 혼자 둘째 줄에 있음 | components.css:24, `d-ko_overview.png` | ≥1280에서 7칸 또는 6장 | R9 | 진행 중 (KPI 크기) |
| 두 표의 밀도가 다름. 오른쪽 6열은 호스트명이 끊기고("dev-↵macbook-↵01") 취약점 열이 5줄 | `d-ko_overview.png` | 1440 미만 1열, 호스트 nowrap, 취약점 한 줄 요약 | — | 완료 (Phase B 콘솔) — 1600 미만 1열(1440 은 독 자리만큼 좁아 6열이 잘림), 호스트 nowrap, 취약점 한 줄 요약 |
| 최근 활동 타임라인이 전체 폭 카드의 왼쪽 40%만 씀 | `d-ko_overview.png` | 2열 한 칸 또는 최대폭 720px | R5 | 진행 중 (간격 리듬) |
| EN 커넥터 표 머리만 대문자 | console.css:10 | 리셋 | R2 | 진행 중 |
| "오늘 채울 통↵제" 제목이 두 줄로 끊김(진행 막대가 폭을 독점) | `d-ko_overview.png` | `.onb-fold .t{flex:none;nowrap}` | — | 완료 (Phase B 콘솔) |
| 진단 셰브런 ▸ 12px 회색, 접이식 3종 | console.css:50-53 | `.ui-fold` | R6 | 완료 (Phase B 콘솔) — 진단은 오른쪽 패널 `diag` + 독(이상 시 점), 옛 ▸ 규칙 삭제 |
| 커넥터 `missing_env`를 `<code>`로만 나열해 줄바꿈이 어색함, 정상 수집기 0이 주의 톤에 그침 | console.js:261 | 칩 목록, 0개면 위험 톤 | — | 완료 (Phase B 콘솔) — 칩 목록, 정상 수집기 0 = 위험 톤 |

### 2-10. 관리 콘솔 — 조치

콘솔에서 가장 정돈된 탭(3.7).

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| 검색 돋보기 처짐 | console_tabs.py:72, components.css:118 | 2-0과 같음 | R2 | 진행 중 |
| 버튼 무게가 거꾸로임. [새로고침] ghost 글자, [Critical CSV] 테두리. 대시보드는 CSV를 카드 머리에 둠 | `d-ko_remediation.png` | CSV는 섹션 머리로, 새로고침은 아이콘 버튼 | R3 · R6 | 진행 중 |
| "높음"이 KPI에서는 호박색 · 아이콘 없음, 표 배지에서는 빨강. 대시보드 Trivy KPI는 빨강 + ⚠ | console.js:2236 | `severity:high` 톤 + 아이콘 | R9 | 완료 (Phase B 콘솔) — danger + ⚠ |
| 빈 `#rem_count`가 `margin-left:auto` 자리를 차지해 검색과 새로고침 사이에 빈 틈이 생김 | components.css:120 | 빈 count는 `hidden` | — | 완료 (Phase A) |

### 2-11. 관리 콘솔 — 자산 · 담당자 (+ 모달)

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| 안내 문장 "범위 태그가 붙은 자산이 없어요…"가 약 17px 검정이라 카드 제목(16px)보다 큼 | console.js:896 `.muted`가 legacy body 16px를 상속 | `.ui-empty`/`.hint` 13px | R5 | 완료 (Phase B 콘솔) — `.hint` |
| 행 동작 3종: [범위태그] 글자만 · [수정] 테두리 · [삭제] 빨간 글자, 28px. 툴바 [+ 새 자산]은 34px | console.js:826-828, `role-helpdesk_assets.png` | [수정] + ⋯ 메뉴, 또는 셋 다 같은 보조 버튼 | R3 · R4 | 완료 (Phase B 콘솔) — [수정] + ⋯ `MoriUI.menu`(범위 태그 · 삭제) |
| KPI 4장 중 첫 장만 아이콘이 있음 | console.js:888-892 | 4장 모두 아이콘 | R9 | 완료 (Phase B 콘솔) |
| 툴바에서 건수 위치가 로그 탭과 다름 | — | 검색칸 바로 뒤로 통일 | R6 | 완료 (Phase B 콘솔) — 두 탭 모두 검색칸 바로 뒤 |
| 모달: 중요도 select 38px가 입력 40px보다 2px 낮고 브라우저 기본 화살표임. [등록 / 수정] 말투가 다르고, readOnly 호스트명 대비 4.39 | components.css:138, `d-ko_modal-owner-edit.png` | `.field :is(input,select){height:44px}`, "등록"/"저장", 글자 `--gr-body` | R2 · R4 | 완료 (Phase B 콘솔) — 새 자산 "등록" · 고치기 "저장" |
| 범위 태그 모달: 누를 수 있는 `button.ui-chip`(12px)이 표 안의 읽기 전용 칩과 똑같이 보임 | components.css:226, `d-ko_modal-owner-scope.png` | 선택 칩은 `+` 아이콘 + 28px 이상 | R9 | 완료 (Phase B 콘솔) — `+` 표시 · 28px · 눌림 상태(다시 누르면 뺌) |
| 동작 열 머리가 빈 칸(axe empty-table-header), helpdesk에게도 [수정][삭제]가 보임 | console.js:824 | 숨긴 라벨, 권한에 따라 숨김 | — | 완료 (Phase B 콘솔) — `action:true` 낭독 머리, admin · security 만 쓰기 단추(UI 만 — 서버 RBAC 그대로) |

### 2-12. 관리 콘솔 — 접근(권한 관리)

| 하위 탭 | 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|---|
| 공통 | 버튼이 있는 카드만 제목-부제 간격이 4px(다른 카드는 14px). 한 카드 안 두 절도 14px와 4px로 다름 | console.css:120 `.row-between > h2{margin:0}`, `d-ko_access-signup.png` | `.ui-section-head` | R6 | 진행 중 |
| 공통 | 카드 안 [새로고침] 28px ghost와 상단 바 [새로고침] 알약이 이름은 같고 모양 · 하는 일이 다름 | console.js:789 | 상단은 "지금 탭 새로고침"으로 하거나 현황 탭에서만 보임 | R3 · R6 | 진행 중 |
| 공통 | `<header class="row-between">`를 섹션 머리로 써서 axe landmark-unique · duplicate-banner | console_tabs.py:247 · :256 · :281 | `<div>` | — | 진행 중 (`<main>` · 랜드마크) |
| 탭 권한 | **저장 전 확인창 본문이 "저장했어요."로 시작함**(저장 후 문구 키를 재사용). [취소]를 눌러도 이미 저장된 것처럼 읽힘 | console.js:1871, i18n.py:2567, `d-ko_modal-roleperm-confirm.png` | 확인용 키 `admin.acc.role_confirm_hint` 신설 | — | 진행 중 |
| 탭 권한 | 역할 열 전체가 머리 색(연파랑)이라 "ㄱ자 파란 띠"가 생김. 아래 "유저별" 표는 첫 열이 흰색 | components.css:47을 `th[scope=row]`가 받음 | `.acc-matrix th[scope=row]{background:var(--gr-card)}` | R7 | 완료 (Phase B 콘솔) — `th[scope=row]` 카드 바탕 |
| 탭 권한 | [저장]이 권한 탭에서는 오른쪽, 설정 탭에서는 왼쪽 | console.css:147 vs :154 | 오른쪽 하나로 | R6 | 진행 중 (섹션 머리 · 행동 배치) |
| 탭 권한 | 바뀐 칸 표시가 2px 선 + 10% 바탕이라 거의 안 보이고, "바뀐 칸 1개"가 아이콘 없이 호박색 글자뿐 | console.css:155 · :162, `d-ko_access-tabs-dirty.png` | 칸 테두리 2px + 점 아이콘, 경고는 작은 `ui-alert` | — | 완료 (Phase B 콘솔) — 칸 테두리 2px + 점, 경고는 작은 `ui-alert` |
| 탭 권한 | 130px 칸 가운데 16px 체크박스 | console.css:161 | label로 칸 전체를 누를 수 있게(40px) | R4 | 완료 (Phase B 콘솔) — label 칸 전체(40px) |
| 탭 권한 | (모바일) 행렬이 잘리고 역할 열이 화면 반을 차지하며 고정되지 않음 | `m-ko_access-tabs.png` | 첫 열 sticky, 짧은 역할명 | — | 완료 (Phase B 콘솔) — 첫 열 sticky(짧은 역할명 대신 두 줄 줄바꿈) |
| 탭 권한 | [되돌리기]가 확인 없이 폐기됨, 확인창에 영향 인원이 없음, ＋/－ 전각 기호의 위계가 약함 | console.js:1892 | 바뀐 것이 있을 때만 활성 + 확인, 추가/제거 배지 | — | 완료 (Phase B 콘솔) — 바뀐 것이 있을 때만 활성 + 확인, 추가/제거 배지, 영향 인원(사용자별 탭 표 기준) |
| 가입 요청 | 빈 상태가 돋보기임(할 일 없음 → 체크 아이콘이 자연스러움) | U.empty | 아이콘 구분 | — | 완료 (Phase B 콘솔) — check 아이콘 (콘솔 표마다 inbox · search · check 구분) |
| LDAP(꺼짐) | 오른쪽 위 "꺼짐" 배지와 본문 돋보기 빈 상태가 다른 이야기를 함. 부제와 빈 문구가 같은 env 설명을 반복함 | console.js:1523, `d-ko_access-users.png` | info alert "LDAP이 꺼져 있어요 · 켜는 법 →" 하나, 배지는 제목 옆 | R6 | 완료 (Phase B 콘솔) — info alert 하나, 배지는 제목 옆 |
| 계정 정책 | 수집 경로 select만 legacy 모양(12px 반경 · 큰 여백 · 40px) | console.css:14, `d-ko_access-policy.png` | `.ui-select` 또는 `.segmented` | R2 | 완료 (Phase B 콘솔) — `.ui-seg` |
| 계정 정책 | 두 절이 hr로만 나뉘어 [저장]이 어느 절 것인지 헷갈림. [되돌리기]는 활성, [저장]은 비활성으로 엇갈림 | console.js:2027 | 카드 둘, 같은 조건으로 비활성 | R1 · R6 | 완료 (Phase B 콘솔) — 카드 둘, [되돌리기] · [저장] 같은 조건 |
| 사용자별 탭 모달 | 경고 띠와 "역할 기본값:" 줄 간격 0, 체크 6개가 5+1로 줄바꿈 | console.css:181, `d-ko_modal-usertab.png` | 모달 본문 `grid gap:12px`, 2~3열 | R5 | 완료 (Phase B 콘솔) — 본문 grid 12 · 체크 3열 |
| 열람 역할 확인 모달 | 제목이 카드 제목 그대로라 행동이 드러나지 않음 | `d-ko_modal-acctrole-confirm.png` | "열람 역할 저장" | — | 완료 (Phase B 콘솔) — "열람 역할 저장" |

### 2-13. 관리 콘솔 — 로그(감사 로그)

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| **(390px) 카드 · 툴바 오른쪽(분류 select · 날짜 · 건수)이 화면 밖으로 잘림** | console.css:76 + 날짜 고정폭, `m-ko_logs.png` | `overflow-x:hidden` 삭제, 모바일 툴바 세로 쌓기 | — | 진행 중 |
| 툴바 정렬선이 셋임: [검색] 테두리 + [새로고침] 글자 + 끝 "총 109건" + 아이콘 처짐. 날짜를 바꾸면 바로 다시 조회하므로 [검색]이 중복임 | console.js:1749-1752 | 한 높이 · 한 종류, 방식 하나 | R3 · R4 | 완료 (Phase B 콘솔) — [검색] 삭제(검색어 · 분류 · 날짜 바꾸면 다시 조회), 건수는 검색칸 뒤 |
| 쪽당 select("10")만 legacy 모양 | console.css:14 | legacy 입력 | R2 | 진행 중 |
| 기간 표기 "시작일 · 종료일" vs 대시보드 "탐지일: ~" | — | 한 패턴 | — | 완료 (Phase B 콘솔) — `.ui-range` "기간 [ ] ~ [ ]" |
| 날짜칸이 KO 화면에서도 "mm/dd/yyyy", 행을 눌러 상세를 여는 단서가 없음, TAB_SWITCH · 로그인이 로그를 채움 | `d-ko_logs.png`, dashboard.js:134 | 기간 프리셋, 행 끝 ›, 기본 거르기 "변경만" | — | 일부 완료 (Phase B) — 행 끝 › · 행 → 상세 패널. 기간 프리셋 · 기본 거르기 "변경만"은 조회 결과가 바뀌어 보류, 날짜 형식은 브라우저 로캘 |

### 2-14. 관리 콘솔 — 설정

| 하위 탭 | 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|---|
| 대시보드 기본값 | 문서 URL 입력만 옛 모양(12px 반경 · 37px · 13.3px), 아래 체크 목록은 georu | console.css:14 · :151, `d-ko_settings-prefs.png` | `.field` 공용 44px · 15px | R2 · R4 | 진행 중 |
| 대시보드 기본값 | [저장]이 왼쪽에 있음(권한 탭은 오른쪽) | console.css:147 | 오른쪽 | R6 | 진행 중 |
| 대시보드 기본값 | 체크 목록이 한 줄에 9개까지 늘어남 | — | 3열 그리드 | R5 | 완료 (Phase B 콘솔) — 3열 그리드 |
| 대시보드 기본값 | 부제에 백틱이 그대로 나옴("`/ui` 에서…"), 저장할 때 바뀐 것 표시 · 확인이 없음 | console_tabs.py:148, console.js:123 | `<code>`, dirty 표시 + 확인 | — | 완료 (Phase B 콘솔) — `<code>`, 바뀐 항목 수 표시 · 바뀐 것 없으면 [저장] 꺼짐(저장 확인창은 위험 작업이 아니라 넣지 않음) |
| 알림 연동 | 입력 2칸이 placeholder만 있고 툴바 34px라 다른 설정 입력(37px · 위 라벨)과 다름 | console_tabs.py:166-173 | 보이는 라벨 2칸 `.field` 폼 | R4 | 완료 (Phase B 콘솔) — 보이는 라벨 2칸 `.field` |
| 가이드 편집 | select · 제목 · textarea가 legacy 모양, textarea 280px 고정폭 글꼴, 미리보기가 없어 오른쪽이 빔 | console.css:14 · :16 | legacy 입력, 2열(편집 · `.ui-prose` 미리보기) | R2 | 완료 (Phase B 콘솔) — 마크다운 미리보기 패널 `preview`(MoriMarkdown · `.ui-prose`) |
| 개발 도구 | 자연어 "질문" 칸이 monospace라 한글 자간이 벌어짐 | console.css:16 legacy `textarea{font-family:ui-monospace}` | 질문 칸은 inherit, JSON 칸만 mono | R2 | 진행 중 |
| 개발 도구 | h2 없이 회색 부제로 시작함(axe heading-order), [초기화][요청 복사] 글자 버튼이 떠 있어 버튼 무게가 계단식이 아님 | console_tabs.py:196-198 | 섹션 머리 h2, 버튼 위계 | R3 · R6 | 완료 (Phase B 콘솔) — h2 "개발 도구" |
| 개발 도구 | 라벨 "의도(intent)"와 time_range · host_id가 섞이고, EN에서 빠른 질의 · intent 이름이 한국어 | console.js:484 · :501 | `label_en` 사용 | — | 미착수 — 빠른 질의 · intent 이름은 서버가 한국어로만 줌(`label_en` 은 서버 API 일, Phase B 범위 밖) |
| 질의 가이드 모달 | 바닥 [닫기]가 없음(이력 상세에는 있음) | `d-ko_modal-query-guide.png` | [닫기] 추가 | R3 | 완료 (Phase B 콘솔) |

### 2-15. 관리 콘솔 — 틀 (계정 메뉴 · 하단 탭바)

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| **계정 메뉴 링크 5개가 테두리 알약으로 겹쳐 쌓임**. 첫 줄 "Query guide"만 글자 모양임 | console.css:41 `.top-actions a`가 메뉴 안까지 잡음, `d-en_account-menu.png` | `.top-actions > a`, 테마 팝오버와 같은 부품 | R3 | 진행 중 |
| 계정 메뉴 인라인 style 14곳, 그림자 `rgba(0,0,0,.45)`, ARIA · Esc · 초점이 없음 | console.py:38-53, console.js:1260-1268 | 팝오버 부품 + `--gr-shadow-lg` | R3 | 완료 (Phase A) |
| 하단 탭바: 아이콘 없는 10px 글자, 2px 윗선, `aria-current` 없음. 햄버거 서랍과 같은 6개 탭을 중복함. 첫 버튼만 "Overview"(영어) | console.css:91-109, console.py:62-81, `m-ko_logs.png` | 삭제하거나 georu 탭바(아이콘 24 + 12px + 56px) | R4 · R5 | 완료 (Phase A — 아이콘 24 · 12px · 56px · LNB 순서 · `aria-current`, 서랍과의 중복은 유지) |

### 2-16. 디자인 미리보기 (/design/components)

평균 2.9. 부품 자체는 좋지만 **실제 화면의 충돌을 보여 주지 못함**(R10).

| 무엇이 어색한가 | 근거 | 고칠 것 | 원인 | 상태 |
|---|---|---|---|---|
| tokens.css + components.css만 불러와서 legacy 누수 · 카드 반경 · 옛 버튼이 미리보기에서는 보이지 않음. 미리보기는 정상인데 실제 화면은 다름(아래 표) | design_preview.py:90 | `?ctx=ui\|admin` 토글로 실제 CSS 포함, 헤드리스 계산 스타일 비교 | R10 | 완료 (Phase A) |
| 모달 입력칸 넘침(box-sizing 없음)이 미리보기에서도 보임 | `foundation/modal_form_d.png` | 리셋 | R2 | 진행 중 |
| 이 쪽 자체가 다국어가 아님(EN 토글을 해도 섹션 설명이 KO) | `foundation/crop_design_en_top.png` | i18n 키 | — | 완료 (Phase A) |
| 인라인 `style=` 30여 곳, `left:-9999px` sr-only 우회 | design_preview.py:101-318 · :139 | 지역 클래스 + `.ui-sr-only` | R5 | 완료 (Phase A) |
| `<main>` 없음(region 274) | — | `<main>` | — | 진행 중 |
| '톤 6가지' 상자가 오른쪽 표 높이만큼 늘어나 절반이 빔, 컨트롤 치수 표기가 없음 | `foundation/crop_design_top.png` | `align-items:start`, 높이 · 반경 표기 | — | 완료 (Phase A) |

미리보기와 실제 화면의 차이(확인됨):

| 부품 | 미리보기 | 실제 화면 |
|---|---|---|
| `ui-table` 머리 | 대소문자 그대로, 13px | EN에서 대문자 · 자간 |
| `ui-stepper` | 8px 상자, 반경 일치 | 콘솔 20px 카드 안, 제목과 간격 0 |
| `ui-kpi` | 28px 값, 짜임새 있음 | 홈은 127px 높이에 아래 절반이 빔 |
| 버튼 | `ui-btn` 한 벌 | 상단 바 · 카드 안에 옛 버튼 두 벌 |

---

## 3. 공통 원인 R1–R10과 처방

| R# | 원인 | 처방(공용 층에서 한 번) | 상태 |
|---|---|---|---|
| R1 | 카드 반경 · 그림자 · 여백이 페이지마다 다름(콘솔 20px · /ui 8px · 모바일 16px) | components.css `.ui-card`(`--gr-r-card` · `--sp-5` · `--gr-shadow`), 페이지 `.card` 4곳 삭제 | 진행 중 |
| R2 | legacy 전역 요소 규칙(`thead th`, `button`, `input`, `textarea`, `table{min-width}`)이 부품이 정하지 않은 속성으로 새어 듦 | 부품 범위 리셋 `:where(.ui-table,.ui-pager,.ui-toolbar,.ui-modal,.ui-tabs,.ui-seg) :is(th,td,button,input,select,textarea){all:revert-layer;box-sizing:border-box}`. 장기적으로 legacy 요소 선택자 삭제 | 진행 중 |
| R3 | 버튼이 세 벌 공존함(알약 999px · 12px/700 · 6px/500) | `.ui-btn` 하나 + `--ctl-h`, shell.css에 `.top-actions` 공통 규칙, 알약은 칩 전용 | 진행 중 |
| R4 | 크기 기준이 어긋남(인증 44 · 툴바 34 · sm 28 · 모달 38→56 · 옛 버튼 약 40) | `--ctl-h` 40 · `--ctl-h-sm` 32 · coarse 44 · `--field-font` | 진행 중 |
| R5 | 글자 · 간격 척도 토큰이 없음(font-size 20종, 여백 20종 이상, 반경 9종) | `--fs-xs…2xl`, `--sp-1…8`, body `--fs-md`, 스택 간격 하나 | 진행 중 |
| R6 | 페이지 머리 패턴이 셋 공존함(셸 상단 바 · 옛 카드 머리 · 화면 안 제목), 동작 위치가 제각각 | `.ui-section-head`(제목 · 설명 · 오른쪽 슬롯), 화면 동작은 상단 바로 | 진행 중 |
| R7 | 표 기본값이 두 벌(옛 11px 10px · 11.5px 대문자 vs `ui-table` 10px 14px · 13px) | R2 리셋 + `table:not(.ui-table)`로 좁힘, 남은 옛 표 이전(NLQ 결과 · ISO 반복 표) | 진행 중 (리셋) · 옛 표 이전 미착수 |
| R8 | 인증 · 오류 쪽과 앱이 다른 시스템처럼 보임(로고 3종, `.alert` vs `.ui-alert`) | 인증 쪽도 components.css 사용, `.ui-logo-mark`, `.btn` → `.ui-btn.primary.lg` | 완료 (Phase A) |
| R9 | 배지 · 칩 크기가 주변 글자 척도와 어긋남(13.5px 행 안의 11px 배지, 12px 알약 칩), KPI 크기 섞임 | `--tag-h` 22/20px, `--fs-xs`, 표 안에서는 기본 배지, 칩 반경 `--gr-r-badge` | 진행 중 |
| R10 | 미리보기가 '무균실'이라 위 충돌을 보여 주지 못함 | `?ctx=ui\|admin`, 헤드리스 "부품 계산 스타일 = 미리보기" 비교 | 완료 (Phase A) |

권장 순서(원 보고서): ① tokens.css(R4 · R5 · R9 · 대비) → ② components.css 리셋 · `.ui-card` · `.ui-section-head`(R1 · R2 · R6 · R7) → ③ shell.css 상단 바(R3) → 페이지 CSS의 `.card` · `button` · `.top-actions` · `thead th` 삭제 → R10. 지금 진행 중인 작업은 ①~③에 해당함.

---

## 4. 파일별 점수표 (1~5, – = 해당 없음)

### 4-1. 공용 기반

| 파일 | 위계 | 일관성 | 가독성 | 접근성 | 반응형 | 상태 | 다국어 | 피드백 | 유지보수 | 평균 |
|---|---|---|---|---|---|---|---|---|---|---|
| tokens.css | – | 4 | – | 2 | – | – | – | 3 | 4 | 3.3 |
| components.css | 4 | 3 | 3 | 2 | 3 | 4 | 3 | 4 | 3 | 3.2 |
| shell.css | 4 | 3 | 4 | 3 | 4 | – | 3 | 4 | 3 | 3.5 |
| auth.css | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | 4 | 3.7 |
| error.css | 5 | 4 | 4 | 4 | 5 | 4 | 4 | 4 | 4 | 4.2 |
| ui-kit.js | – | 4 | – | 3 | – | 5 | 3 | 4 | 4 | 3.8 |
| overview.js | 3 | 4 | 3 | 3 | 2 | 4 | 3 | 3 | 4 | 3.2 |
| shell.js | – | 4 | – | 4 | 4 | – | 4 | 4 | 3 | 3.8 |
| theme.js | – | 4 | – | 3 | 4 | – | 4 | 4 | 4 | 3.8 |
| _shell.py | 4 | 5 | 4 | 3 | – | – | 3 | – | 3 | 3.7 |
| auth_pages.py | 4 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | 3 | 3.4 |
| error_pages.py | 5 | 4 | 5 | 4 | 5 | 5 | 5 | 4 | 4 | 4.6 |
| design_preview.py | 3 | 3 | 3 | 2 | 3 | 5 | 1 | 4 | 2 | 2.9 |
| _theme.py | – | 4 | – | 3 | – | – | 4 | 4 | 3 | 3.6 |

### 4-2. 사용자 대시보드 (정보 구조 열 추가)

| 파일 / 화면 | 위계 | 일관성 | 가독성 | 구조 | 접근성 | 반응형 | 상태 | 다국어 | 피드백 | 유지보수 | 평균 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| templates/dashboard.py (셸 · 모달) | 4 | 3 | 3 | 4 | 3 | 3 | 3 | 3 | 3 | 3 | 3.2 |
| screens/dashboard.py · 홈 | 3 | 3 | 3 | 3 | 3 | 2 | 4 | 4 | 4 | 4 | 3.3 |
| screens/triage.py | 4 | 4 | 4 | 4 | 3 | 2 | 4 | 4 | 4 | 4 | 3.7 |
| screens/incidents.py | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 3 | 3.7 |
| screens/assets.py (+ 모달) | 3 | 4 | 3 | 4 | 2 | 1 | 4 | 4 | 4 | 4 | 3.3 |
| screens/compliance.py | 3 | 3 | 3 | 4 | 3 | 2 | 4 | 3 | 4 | 3 | 3.2 |
| screens/accounts.py | 3 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 4 | 3.8 |
| screens/guides.py | 4 | 4 | 4 | 4 | 3 | 4 | 3 | 3 | 3 | 5 | 3.7 |
| static/css/dashboard.css | 3 | 3 | 2 | 3 | 3 | 2 | – | – | 3 | 3 | 2.8 |
| static/js/dashboard.js · NLQ/프로필/계정 메뉴 | 2 | 1 | 3 | 3 | 2 | 3 | 3 | 2 | 3 | 2 | 2.4 |

(dashboard.js의 다른 블록은 해당 화면 행과 같은 점수)

### 4-3. 관리 콘솔

| 대상 | 위계 | 일관성 | 가독성 | 구조 | 접근성 | 반응형 | 상태 | 다국어 | 피드백 | 유지보수 | 평균 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| console.py | 3 | 2 | 3 | 3 | 2 | 2 | – | 4 | 3 | 2 | 2.7 |
| tabs › 현황 | 2 | 4 | 2 | 3 | 3 | 1 | 4 | 3 | 3 | 4 | 2.9 |
| tabs › 조치 | 4 | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 3.7 |
| tabs › 자산 · 담당자 | 3 | 3 | 3 | 4 | 3 | 4 | 4 | 4 | 4 | 4 | 3.6 |
| tabs › 권한 | 4 | 4 | 3 | 4 | 3 | 2 | 4 | 4 | 3 | 4 | 3.5 |
| tabs › 감사 로그 | 4 | 4 | 4 | 4 | 3 | 1 | 4 | 4 | 4 | 4 | 3.6 |
| tabs › 설정 | 3 | 3 | 3 | 4 | 3 | 3 | 4 | 2 | 2 | 4 | 3.1 |
| console.css | 3 | 2 | 3 | – | 2 | 2 | – | 3 | – | 2 | 2.4 |
| js › 현황 | 3 | 4 | 3 | 3 | 3 | 2 | 4 | 4 | 4 | 4 | 3.4 |
| js › 조치 | 4 | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 3.7 |
| js › 자산 · 담당자 · 범위 태그 | 3 | 3 | 3 | 4 | 3 | 4 | 4 | 4 | 4 | 4 | 3.6 |
| js › 가입 승인 · 결과 모달 | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | 5 | 4 | 4.0 |
| js › LDAP | 3 | 4 | 4 | 3 | 4 | 4 | 3 | 4 | 4 | 4 | 3.7 |
| js › 역할 × 탭 행렬 | 4 | 4 | 3 | 5 | 3 | 1 | 4 | 4 | 2 | 4 | 3.4 |
| js › 사용자별 탭 모달 | 3 | 4 | 3 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 3.8 |
| js › 계정 정책 | 3 | 3 | 3 | 4 | 3 | 4 | 4 | 4 | 4 | 4 | 3.6 |
| js › 감사 로그 · 상세 모달 | 4 | 4 | 4 | 4 | 3 | 2 | 4 | 4 | 4 | 4 | 3.7 |
| js › 설정 | 3 | 3 | 3 | 4 | 3 | 3 | 4 | 2 | 3 | 3 | 3.1 |
| js › 공통(탭 · 역할 · 계정 메뉴) | – | 4 | – | 4 | 3 | 3 | 4 | 4 | 3 | 4 | 3.6 |

경향: 구조 · 안전장치 · 상태 처리는 4점대, 크기 · 반응형 · legacy CSS가 2점대로 끌어내림.

---

## 5. TOP 이슈와 빠른 수정

### 5-1. TOP 이슈 (세 보고서를 합쳐 중복 제거, 사용자 영향 순)

| # | 이슈 | 심각도 | 근거 | 상태 |
|---|---|---|---|---|
| 1 | 탭 권한 저장 확인창이 "저장했어요."로 시작함(가장 위험한 화면의 가장 중요한 문장) | 높음 | console.js:1871, i18n.py:2567 | 진행 중 |
| 2 | 모바일에서 핵심 정보가 사라짐: 위험 매트릭스 "상" 열, 콘솔 로그 · 현황 카드 오른쪽 | 높음 | dashboard.css:19 · :70, console.css:76 | 진행 중 |
| 3 | 상태 배지 · 눌린 KPI 대비 4.06~4.48:1. 실패 · 기한 지남 · 높음 같은 가장 중요한 글자가 거의 모든 화면에서 axe serious | 높음 | tokens.css:22-25, components.css:9-13 · :31 | 진행 중 |
| 4 | 컨트롤 · 글자가 georu 기준 미달(버튼 34 · sm 28 · 입력 34/37/38, 보조 글자 12~12.5, 배지 11, 하단 탭 10, 체크 16) | 높음 | components.css:96-138, console.css:14 · :161 | 진행 중 (체크박스 미착수) |
| 5 | 콘솔 현황 1440px 가로 넘침(EN +209px) | 높음 | console.css:136 | 진행 중 |
| 6 | 모달 입력칸이 dialog 밖으로 넘치고 56px로 부풂(/ui · 미리보기) | 높음 | components.css:138 | 진행 중 |
| 7 | NLQ: 옛 디자인 대화상자 + 영어 버튼, FAB이 표 내용 · 버튼을 덮음 | 높음 | dashboard.py:418-433 | 완료 (Phase B) |
| 8 | 모바일 표에서 주 행동이 화면 밖에 있음(알림 [처리] · 위험 TOP 점수 · 미조치 상태 · 권한 행렬) | 높음 | `ko_m_triage.png` 등 | 완료 (/ui — 알림 · 위험 TOP · 미조치 카드 목록) · 권한 행렬 첫 열 sticky + 콘솔 표 카드 목록 완료 (Phase B 콘솔) |
| 9 | 두 디자인이 겹쳐 보임: 카드 20px vs 8px, 버튼 3벌, 상단 바 4가지 모양, EN 표 머리 대문자 | 중간 | R1 · R2 · R3 | 진행 중 |
| 10 | 콘솔 온보딩이 첫 화면을 다 차지해 KPI가 스크롤 아래에 있음, 대시보드 홈 위계 부족(KPI 줄 3 · 빨간 숫자 10+ · 카드 붙음 · 반만 찬 그리드) | 중간 | `d-ko_overview.png`, `ko_d_dashboard.png` | 콘솔 온보딩 완료 (Phase B — 접힘 기억 + 다음 할 일 띠 · 구분선 접이) · 대시보드 홈은 대시보드 작업 |
| 11 | 계정 메뉴(양쪽 앱): 알약 링크 겹침 · 인라인 style · ARIA/Esc 없음 | 중간 | console.css:41, console.py:38-53, dashboard.py:52 | 완료 (Phase A) |
| 12 | 툴바 검색 아이콘 처짐(모든 툴바) | 중간 | components.css:118 | 진행 중 |
| 13 | 같은 의미, 다른 모양: "높음" 톤(콘솔 KPI 호박 vs 배지 빨강), 위험도 · 심각도 같은 낱말, 행마다 "자동 제안" 칩, 빈 상태 돋보기 남용 | 중간 | console.js:2236, js:302-310, ui-kit.js:133 | 콘솔 쪽 완료 (Phase B — '높음' danger + ⚠, 빈 상태 아이콘 뜻별) · 대시보드 쪽은 대시보드 작업 |
| 14 | 되돌리기 · 저장 비대칭: 행렬 [되돌리기] 무확인 폐기, 설정 기본값 저장에 dirty/확인 없음 | 중간 | console.js:1892 · :123 | 완료 (Phase B 콘솔 — 행렬 · 계정 정책 [되돌리기]는 바뀐 것이 있을 때만 + 확인, 설정 기본값은 바뀐 항목 수 · 깨끗하면 [저장] 꺼짐) |
| 15 | 다국어 구멍: KO 화면의 영어(NLQ 버튼 · 컴플라이언스 용어 · overview 문구), EN 화면의 한국어(개발 도구 · 미리보기 쪽), 페이저 aria 영어 고정, EN 메뉴 '·' | 중간 | overview.js:121-128, ui-kit.js:295, console.js:484 · :501 | 미착수 |
| 16 | 접근성 마감: 접힌 메뉴 툴팁, 매트릭스 aria-label 불일치, ink 테마 초점, ✕ 초점 링, 작은 히트 영역(정렬 18 · seg 22 · 링크 21px) | 중간 | components.css:57 · :129 · :267 | 미착수 (브랜드 이름 · `<main>`은 진행 중) |
| 17 | auditor · helpdesk 홈이 비어 보이고 "취약점 없음"이 오해를 부름 | 중간 | js:326 | 완료 (Phase B) |

### 5-2. 빠른 수정 목록 (각 1시간 이내)

| 수정 | 위치 | 시간 | 상태 |
|---|---|---|---|
| 확인창 문구 키 분리(`admin.acc.role_confirm_hint`) | console.js:1871 | 15분 | 진행 중 |
| 검색 아이콘 `top:50%; translateY(-50%)` | components.css:118 | 5분 | 진행 중 |
| legacy `table{min-width:480px}` · 모바일 `.card{overflow:hidden}` 삭제, `.risk-matrix{min-width:0}` | dashboard.css:19 · :70 | 20분 | 진행 중 |
| `.ov-cols` → `minmax(0,1fr)` ×2 | console.css:136 | 10분 | 진행 중 |
| `html,body{overflow-x:hidden}` 삭제 + 모바일 툴바 세로 쌓기 | console.css:76 | 30분 | 진행 중 |
| 카드 스택 간격 `.tab-panel{display:flex;flex-direction:column;gap:16px}` | dashboard.css | 20분 | 진행 중 |
| 배지 · 눌린 KPI · 고른 탭 · readOnly 대비 6줄 | components.css:9-16 · :31-32 | 40분 | 진행 중 |
| legacy `thead th{text-transform}` 삭제 | dashboard.css:10 · console.css:10 | 5분 | 진행 중 |
| `.top-actions a` → `.top-actions > a` | console.css:41-42 | 5분 | 진행 중 |
| 상단 [새로고침][계정] 인라인 style 삭제 → `.ui-btn` | console.py:38 · :40, dashboard.py:50 | 20분 | 진행 중 |
| `<main id="main">`, `<header class="row-between">` → `<div>` | console.py:32, console_tabs.py:247 · :256 · :281 | 15분 | 진행 중 |
| 접힌 브랜드 링크 `aria-label` | _shell.py:73 | 5분 | 진행 중 |
| FAB 겹침 `padding-bottom:96px` | dashboard.css | 15분 | 진행 중 |
| NLQ 버튼 3개 `data-i18n` | dashboard.py:428-430 | 15분 | 완료 (Phase B) |
| 호스트 상세 바닥 "닫기"를 보조 버튼으로 | dashboard.py:368 | 2분 | 완료 (Phase B) |
| 위험 매트릭스 칸 aria-label을 보이는 글자로 시작 | dashboard.js 매트릭스 렌더 | 20분 | 완료 (Phase B) |
| 동작 열 머리 숨긴 라벨 | console.js:824 · :1028 | 10분 | 완료 (Phase B 콘솔) |
| 조치 KPI '높음' 아이콘 + 배지와 같은 톤 | console.js:2236 | 10분 | 완료 (Phase B 콘솔) |
| 자산 KPI 아이콘 통일 | console.js:888-892 | 10분 | 완료 (Phase B 콘솔) |
| 설정 부제 백틱 제거 | console_tabs.py:148 | 5분 | 완료 (Phase B 콘솔) |
| 행렬 · 계정 정책 [되돌리기]를 바뀐 것이 있을 때만 활성 | console.js:1892 · :2027 | 20분 | 완료 (Phase B 콘솔) |
| LDAP 꺼짐 빈 상태 아이콘 + 문서 링크 | console.js:1523 | 20분 | 완료 (Phase B 콘솔) (info alert) |
| helpdesk · monitor 홈 빈 상태 문구 + [프로필 편집] | dashboard.js:326 | 30분 | 완료 (Phase B) |
| 인시던트 UUID 숨김 · "생성" 열 삭제 | dashboard.js:1115 | 15분 | 완료 (Phase B) |
| PDCA 4열 | dashboard.css `#pdca_cycle_chart` | 10분 | 완료 (Phase B) |
| 가이드 코드 블록 `MoriUI.code()` | 가이드 렌더러 | 40분 | 완료 (Phase B) |
| 개발 도구 질문 칸 `font-family:inherit` | console.css:16 | 5분 | 진행 중 |

---

## 6. 진행 상태 정리

**수정 진행 중(지금 하고 있는 조화 작업)**: 토큰(`--fs` · `--sp` · `--ctl-h` · `--tag-h` · AA 상태 글자 토큰), 부품 범위 리셋(EN 대문자 th · 모달 입력 넘침), `.ui-card` 통일(콘솔 20px → 8px), `.ui-section-head`, 상단 바 버튼 `.ui-btn` 통일, 페이지 행동을 상단 바 · 섹션 머리로 이동, 본문 간격 리듬, 콘솔 legacy 입력, 콘솔 1440 넘침 · 390 잘림, 확인창 "저장했어요." 문구, 접힌 브랜드 접근 가능한 이름, `<main>` 랜드마크, 모바일 위험 매트릭스 잘림, 카드 간격, 툴바 검색 아이콘 정렬, KPI 크기, NLQ · 계정 메뉴 · 하단 탭 스타일, NLQ 버튼 겹침.

**미착수(다음 후보)**:
- 모바일 표 → 카드 목록 전환(알림 · 홈 위험 TOP · 컴플라이언스 미조치), 권한 행렬 sticky 첫 열
- 화면 재배치: 홈 KPI 한 줄 · 작업 큐 표, 콘솔 온보딩 접힘, 위험 매트릭스 재배치, 컴플라이언스 KPI 합치기
- 의미 통일: "높음" 톤, 위험도 · 심각도 구분, "자동 제안" 칩, 빈 상태 아이콘, 접이식 `.ui-fold`, 읽기 모달 닫기 버튼
- i18n 혼용(KO 속 영어 · EN 속 한국어, 미리보기 쪽, 페이저 aria)
- 접근성 마감(접힌 메뉴 툴팁, 매트릭스 aria-label, 계정 메뉴 ARIA/Esc, ✕ 초점, 히트 영역, 체크박스 크기, ink 테마 초점, skip link)
- 흐름: 되돌리기 확인 · 기본값 저장 dirty, 역할별 홈, 가입 폼 검증, 로그 기본 거르기
- R8(인증 · 오류 쪽 부품 공유, 로고 마크), R10(미리보기 실제 맥락 + 헤드리스 계산 스타일 비교)

---

## LNB · GNB 점검

- 점검일 2026-11-29 · 작업 트리 기준(커밋 전). `/ui` · `/admin` HTML과 `/static/*`을 모두 작업 트리 파일로 바꿔 띄움(`MORI_LOCAL_SRC` 라우트 가로채기, `scripts/ui_scenarios_check.py` `_install_local_src`). 그래서 옛 이미지 템플릿 때문에 틀어진 결과는 없음. API만 떠 있는 서버(:18000)에서 받았고 쓰기 요청은 0건임.
- 조합: 1440×900 · 1024×768 · 390×844(터치), KO/EN, blue · teal · purple · ink, LNB 펼침 · 접힘(쿠키 `mori_nav`와 접기 버튼). 메뉴 항목 13개를 하나씩 눌렀고, 다른 앱 링크 이동, hover · 키보드 초점, 테마 팝오버, 계정 메뉴, Esc, 스크롤 sticky, 서랍 열기 · 닫기(항목 · 스크림 · Esc)까지 확인함.
- 측정: `getBoundingClientRect` · `getComputedStyle`(px). 원자료는 `scratchpad/lnbgnb/measurements.json`, 캡처는 `scratchpad/lnbgnb/shots/`에 있음(세션 임시 폴더라 곧 지워짐).
- 기준: 4px 격자(`--sp-*`), `--ctl-h` 40/터치 44, georu-design `theme-georu.css`(메뉴 250 · 항목 14/500 `9.5px 14px` · 아이콘 20 · 묶음 이름 12/500 `18px 4px 8px` · 상단 바 70 · 거터 24), 형제 구현 georu-ui `layout.html` · `ui.css`(접기 단추가 브랜드 줄에 있음, ≤900px에서 아이콘 메뉴로 자동 전환).
- **잘 맞는 것**: 브랜드 줄 아래선과 상단 바 아래선이 같은 y=60(차이 0)임. 화면 제목 왼쪽 끝과 첫 카드 왼쪽 끝이 같음(264 · 접힘 88 · 모바일 12 = 본문 패딩과 같음). 상단 바 동작들은 높이 40(터치 44) · 간격 8 · 세로 중심이 모두 같음. 접힌 메뉴 아이콘은 가로 · 세로 중심 오차 0임. 팝오버는 버튼 오른쪽 끝과 정확히 맞고(Δ0) 화면 밖으로 나가지 않음. z-index는 팝오버 1200 > LNB 1100 > 스크림 1090 > 상단 바 1000으로 겹침 문제가 없음. sticky도 스크롤 900px 뒤 y=0을 유지함. /ui와 /admin의 메뉴 순서 · 위치 · 크기가 같음.

### LNB

| 위치 | 문제 | 측정값 | 근거(file:line) | 제안 | 우선순위 | 상태 |
|---|---|---|---|---|---|---|
| 접기 버튼 | 접으면 버튼이 **40px 아래로 이동**함. 펼친 상태에서만 바닥 줄(버전 · API 문서)이 보이기 때문임. 눌렀던 자리에서 버튼이 빠져나가서 다시 펼치려면 마우스를 옮겨야 함. 아래 여백도 펼침 8 · 접힘 10으로 다름 | 펼침 y=812 → 접힘 y=852(1440×900), margin `0 12px 8px` / `0 8px 10px` | shell.css:116 · :124 · :133 | 바닥 줄을 접힘에서도 같은 높이로 남기기(아이콘 하나로). 또는 georu · 형제 구현처럼 접기 버튼을 브랜드 줄 오른쪽(32px 아이콘)으로 옮기기. 아래 여백은 8로 통일 | 상 | 완료 (Phase A) |
| 활성 · hover (ink) | ink 테마에서 활성 항목 바탕과 hover 바탕이 거의 같은 회색이라 지금 화면을 구분할 수 없음 | 활성 `rgba(36,41,47,.1)` ≈ #E9EAEB, hover #EFF2F5, 글자 #1D2126 · #1F2328 | shell.css:28 · :30, tokens.css:91-95, `shots/admin_ko_ink_1440_full_lnb.png` | ink는 활성에 `--gr-primary-soft`(#E3E3E4)보다 진한 면 + 굵게 + 왼쪽 막대를 쓰고, hover는 `--gr-surface`로 낮추기(2-0 "ink 테마" 항목과 함께) | 상 | 완료 (Phase A) |
| 왼쪽 정렬선 | 세로로 줄이 맞지 않음. 브랜드 마크 · 소제목 · 아이콘 · 바닥 글자의 왼쪽 끝이 4가지이고, 브랜드 이름(58)과 메뉴 글자(50)도 8px 어긋남 | 마크 x=18 · 소제목 20 · 아이콘 22 · 바닥 18 / 브랜드 이름 58 · 메뉴 글자 50 | shell.css:11(`padding 0 18px`) · :18(`14px 12px`) · :19(`margin 4px 8px`) · :25(`8px 10px`) · :37 | 아이콘 열 하나에 맞추기: 브랜드 `padding 0 20px`, 마크 28(georu)이면 중심 34. 또는 scroll `padding 12px`, 항목 `padding 0 12px` → 아이콘 x=24 · 마크 x=24 · 소제목 x=24 · 바닥 x=24 | 중 | 완료 (Phase A) |
| 메뉴 항목 크기 | 항목 높이가 38px이라 4px 격자와 `--ctl-h`(40) 밖임. 접기 버튼도 38px | h 38 · 간격 2 → 줄 간격 40, 접기 38 | shell.css:25 · :116 | `height: var(--ctl-h)`(40), 간격 2(georu `margin 2px 0`과 같음). 터치는 아래 '모바일' 항목 참고 | 중 | 완료 (Phase A) |
| 활성 막대 | 3px 막대가 메뉴 맨 왼쪽(x=0)에 붙어 있고 활성 면은 x=12에서 시작함. 막대와 면 사이가 9px 떠서 따로 노는 것처럼 보임 | 막대 x 0~3, 면 x 12~227(접힘: 막대 0~3, 면 8~55) | shell.css:31-32 · :132 | georu처럼 막대를 빼고 면 + 굵기만 쓰기. 남기려면 형제 구현처럼 면 안쪽 `box-shadow: inset 3px 0 0 var(--gr-primary)` | 중 | 완료 (Phase A) |
| 항목 글자색 | 비활성 메뉴 글자가 본문 회색이라 흐려 보임. georu는 글자는 제목색, 아이콘만 회색 | 글자 #59636E(`--gr-body`), hover에서만 #1F2328 | shell.css:26 · :28 | 글자 `--gr-heading`, `.sn-ico`만 `--gr-body`. hover는 글자 · 아이콘을 `--gr-primary-dark`로(georu hover) | 중 | 완료 (Phase A) |
| 소제목 · 묶음 간격 | `line-height: normal`이라 언어마다 높이가 다름. 여백도 4px 격자 밖임 | 소제목 h KO 17 / EN 14, margin `4px 8px 6px`, 묶음 위 18, scroll 위 14 → 묶음 간 줄 간격 KO 79 / EN 76 | shell.css:18-20 | 소제목 `line-height:16px; margin:0 12px 8px`, 묶음 위 `--sp-5`(20) 또는 georu `18px 4px 8px`를 4px로 반올림(20/8), scroll `padding:16px 12px` | 중 | 완료 (Phase A) |
| 접힌 메뉴 이름표 | 이름은 `title` 툴팁뿐이라 나오기까지 지연이 있고 키보드 초점에서는 보이지 않음(2-0에 미착수로 있음) | 마우스를 올려도 화면에 아무것도 안 나옴 — `shots/ui_ko_blue_1440_mini_hover.png` | shell.js:24-26 | `:hover` · `:focus-visible`에 CSS 툴팁(오른쪽 8px, `--gr-shadow-lg`, `--fs-sm`) | 중 | 완료 (Phase A) |
| 1024px 폭 | 1024에서도 240px 메뉴가 펼친 채 남아 본문이 736px밖에 안 됨(카드 2열이 좁음). 형제 구현은 ≤900에서 자동으로 아이콘 메뉴가 됨 | 본문 736(1024) · 1152(1440) | shell.css:3 · :122-123 | 쿠키가 없을 때 ≤1280px이면 접힘으로 시작(`matchMedia`, 사용자가 고른 값은 그대로) | 중 | 완료 (Phase A) |
| 소제목 굵기 · 아이콘 · 여백 | georu 기준과 조금씩 다름 | 소제목 600(georu 500), 아이콘 18(20), 항목 padding 8/10(9.5/14), 반경 6(5) | shell.css:19 · :25 · :34 | 소제목 500, 아이콘 20, 좌우 padding 12(격자). 반경은 `--gr-r-btn` 6 그대로 | 하 | 완료 (Phase A) |
| 접힌 메뉴 묶음 구분 | 첫 소제목은 숨기고 둘째 소제목만 1px 선(위아래 10)으로 남겨서 묶음 사이만 27px 더 벌어짐 | 줄 간격 40 → 묶음 경계 67 | shell.css:129-130 | 선 위아래 `--sp-2`(8) → 경계 58. 4px 격자 | 하 | 완료 (Phase A) |
| 브랜드 블록 | georu 기준보다 마크가 크고 이름이 작음. `/admin`에서도 브랜드 링크가 `/ui`로 감 | 마크 30 · 이름 17px · 왼쪽 18(georu 28 · 19px · 22) | shell.css:11-16, _shell.py:73 | 마크 28 · 이름 `--fs-lg`(17) 유지 또는 19, 왼쪽 padding을 아이콘 열에 맞추기(위 항목). 링크는 지금 앱 홈으로 | 하 | 완료 (Phase A) |
| EN 메뉴 표기 | 대문자 쓰는 방식과 구분 기호가 섞임 | "User dashboard"(문장형) 옆에 "Alert Triage" · "Audit Readiness" · "Access Control"(단어마다 대문자), "Guides·References" · "Audit·Logs"(가운데점) | i18n.py:2115 · :3185-3187 | 문장형으로 통일: "Alert triage" · "Audit log" · "Guides & references" · "Assets & owners"(`shell.nav.*` 사전값과 맞춤) | 하 | 완료 (Phase A) |
| 버전 이중 표기 | 같은 버전이 두 군데 나옴. LNB 바닥 "MORI SOC 0.6.0"과 콘솔 온보딩 카드 아래 "MORI v0.6.0 · 업데이트…" | — `shots/admin_ko_blue_1440_full.png` | _shell.py:81, console 온보딩 꼬리 | 카드 안 버전은 지우고 업데이트 안내만 남기기 | 하 | 완료 (Phase B 콘솔) — 카드의 버전 숫자 삭제, 업데이트 안내만 |

### GNB(상단 바)

| 위치 | 문제 | 측정값 | 근거(file:line) | 제안 | 우선순위 | 상태 |
|---|---|---|---|---|---|---|
| 계정 버튼 | 두 앱에서 모양 · 이름이 다름. 아바타나 ▾가 없어서 메뉴라는 것도 알기 어려움 | /ui: 버튼 글자 = 사용자명 "admin"(64px) / /admin: 버튼 "계정"(52px) + 버튼 밖 "admin 어드민" 이름 + 역할 칩(98px, 알약 반경) | dashboard.py:54, console.py:37 · :41, console.js:2318 | 두 앱 같은 한 벌: `[아바타 22px][이름][▾]` 버튼 하나. 역할 칩은 메뉴 머리(이름 · 역할 · 부서)로 옮기고 `#admin_user_badge`는 삭제. georu `.login-user`(38px · 알약 · 아바타) 참고 | 상 | 완료 (Phase A) |
| 반픽셀 위치 | 상단 바 60px 안에 아래 테두리 1px이 들어가 안쪽이 59px가 됨. 버튼 · 브랜드 마크가 .5px에 놓여 1x 모니터에서 가장자리가 흐림 | 버튼 y=9.5(터치 7.5), 브랜드 마크 y=14.5, 팝오버 y=55.5 | shell.css:11 · :44-46 | 테두리를 `box-shadow: inset 0 -1px 0 var(--gr-line)`로 바꿔 안쪽 60 유지(버튼 y=10 · 마크 15 → 마크 28이면 16) | 중 | 완료 (Phase A) |
| 버튼 무게 | 동작 4개가 모두 테두리 있는 보조 버튼이라 무게가 같아서 상단 바가 무거워 보임 | 4 × 40px · 테두리 1px · 13/600, 1440 KO 폭 354px · EN 425px | shell.css:58-59, dashboard.py:50-52, tokens.css:112 | georu처럼 단계를 나누기: 문서 = 테두리 없는 회색 면(`--gr-surface`) 링크 또는 ↗ 아이콘, 새로고침 = 40×40 아이콘 버튼(이름표는 aria-label), 테마 = 색 점 아이콘 버튼, 계정만 이름 표시 | 중 | 완료 (Phase A) |
| 새로고침 범위 | /admin은 새로고침이 현황 탭에만 있어서 탭을 옮길 때마다 오른쪽 버튼들이 86px씩 움직임. /ui는 모든 탭에서 보여 두 앱 규칙도 다름 | 배지 x 1093.7 → 1179.7(현황 ↔ 다른 탭) | console.py:39(`data-tab-scope="overview"`), dashboard.py:52 | 새로고침을 맨 왼쪽(제목 쪽)으로 옮기거나, 숨기지 말고 `disabled` + 툴팁. /ui와 같은 규칙으로 | 중 | 완료 (Phase A) |
| 제목 줄 높이 | `line-height: normal`이라 언어를 바꾸면 제목이 2px 오르내림 | KO h27 · y16 / EN h23 · y18 | shell.css:49 | `line-height: 28px`(20px 글자) | 하 | 완료 (Phase A) |
| 상단 바 바탕 | 본문 바탕을 92%로 섞어 쓰므로, 스크롤하기 전에는 상단 바가 아래선 하나로만 구분됨. georu는 흰 띠 | `color-mix(--gr-bg 92%)` + blur 6px | shell.css:45 | `--gr-card`(흰색) + 아래선. 스크롤 뒤에 `--gr-shadow`를 더하면 띠가 분명해짐 | 하 | 완료 (Phase A) |
| 링크 중복 | /ui 데스크톱에서 "운영 문서 / 포털"이 상단 바와 계정 메뉴에 둘 다 있음. "관리자 콘솔"은 계정 메뉴와 LNB 묶음에 둘 다 있음 | — `shots/ui_ko_blue_1440_full_acctmenu.png` | dashboard.py:50 · :56 · :59 | 데스크톱 메뉴에서 문서 링크는 숨기고(≤900만 보이기) 계정 메뉴의 관리자 콘솔도 삭제(LNB가 담당) | 하 | 완료 (Phase A) |

### 팝오버(테마 · 계정 메뉴)

| 위치 | 문제 | 측정값 | 근거(file:line) | 제안 | 우선순위 | 상태 |
|---|---|---|---|---|---|---|
| 계정 메뉴 키보드 | Esc로 닫히지 않고, `aria-expanded`가 없고, 열어도 초점이 메뉴로 옮겨지지 않음(테마 팝오버는 셋 다 됨) | Esc 뒤 `display:block` 그대로, `aria-expanded=null` | dashboard.js:5875-5883, console.js:1260-1268 | theme.js의 open/close · 화살표 · Esc · focusout 로직을 공용 `MoriUI.menu()`로 빼서 두 팝오버에 같이 쓰기 | 상 | 완료 (Phase A) |
| 언어 토글 | 메뉴 안에서 혼자 검정 1px 테두리임. 높이 30, KO/EN 버튼은 22px라 터치 목표(44)에 많이 못 미침 | 토글 87×30, 버튼 38×22 · 12/700, 테두리 #1F2328 | tokens.css:101-107, i18n.py:71-81 | 메뉴 안에서는 세그먼트(`--ctl-h-sm` 32 / 터치 36~44, 테두리 `--gr-line`)로. 또는 "English로 보기" 항목 하나(`.am-item`) | 상 | 완료 (Phase A) |
| 테마 이름 줄바꿈 | "Georu 파랑 (기본)"이 두 줄로 나뉘어 첫 항목만 키가 큼(2-0 미착수와 같음) | 첫 항목 50px(EN 44) / 나머지 32(EN 30), 팝오버 폭 180 | tokens.css:118 · :121, _theme.py:22 | `min-width: 232px`(계정 메뉴와 같게) + `white-space: nowrap`, 이름 "파랑 (기본)" | 중 | 완료 (Phase A) |
| 두 팝오버 규격 | 같은 모양이라고 했지만 실제 값이 다름 | 폭 180 / 232, 제목 margin `2px 6px 6px` / `2px 8px 6px`, 항목 padding 7/8 · `line-height: normal`(KO 32 · EN 30) / 6/8 · min-h 32, 체크는 글자 ✓ | tokens.css:118-126 vs shell.css:69-78 | 공용 `.ui-menu` · `.ui-menu-item`(min-h `--ctl-h-sm`, padding `0 8px`, line-height 20, 체크는 `icon_svg('status_check')`)로 합치기 | 중 | 완료 (Phase A) |
| 로그아웃 정렬 | 다른 항목은 왼쪽 정렬(padding 8)인데 로그아웃만 가운데 정렬(padding 12)임 | — | shell.css:82 | `.am-item`과 같은 왼쪽 정렬 + 아이콘, 글자색만 `--gr-danger-text` | 하 | 완료 (Phase A) |
| 콘솔 계정 메뉴 내용 | 개발용 JSON 링크 3개(12px)가 계정 메뉴에 섞여 메뉴가 346px까지 길어짐 | 항목 11개 · 높이 346 | console.py:43-50 | "개발자 도구 ▸" 접이식 하나로 묶거나 설정 탭으로 옮기기 | 하 | 완료 (Phase A) |
| 팝오버 위치 | 버튼 아래 6px에 붙어서 팝오버 윗부분이 상단 바 아래선(60)을 4.5px 덮음 | 팝오버 y=55.5, 아래선 y=60 | shell.css:69, tokens.css:118 | `top: calc(100% + 10px)`(바 아래선 + 0) 또는 바 아래 4px | 하 | 완료 (Phase A) |

### 셸 ↔ 콘텐츠

| 위치 | 문제 | 측정값 | 근거(file:line) | 제안 | 우선순위 | 상태 |
|---|---|---|---|---|---|---|
| 본문 여백 | 위 20 · 좌우 24로 다르고, 모바일은 위 14 · 좌우 12임. georu는 모두 거터 24. /ui와 /admin의 모바일 첫 요소도 2px 차이남 | 데스크톱 첫 요소 y=80(60+20), 모바일 /ui 74 · /admin 76 | shell.css:43 · :45 · :98-99 | 위 여백 = 좌우와 같게(`--sp-6` 24 / 모바일 `--sp-3` 12). 첫 패널의 여분 2px도 제거 | 중 | 완료 (Phase A) |
| 첫 줄 구조 | 두 앱의 첫 줄 모양이 다름. /ui 홈은 상단 바 바로 아래 32px 도구 줄(업데이트 시각 · [패널 편집])이 따로 있고, /admin은 카드로 바로 시작함 | /ui 첫 요소 `.ui-section-head.dash-tools` h32, /admin `.card.onb` | dashboard 홈 도구 줄, `shots/ui_ko_blue_1440_full.png` | 업데이트 시각은 제목 옆 보조 글자로, [패널 편집]은 상단 바 `data-tab-scope="dashboard"` 동작으로 옮겨 첫 줄 = 카드로 통일 | 중 | 완료 (Phase B — 업데이트 시각 = 상단 바 제목 옆 보조 글자, [패널 편집] = 상단 바 `data-tab-scope="dashboard"` → 패널 `layout`) |
| 아래 여백 | 두 앱이 다름 | /ui 96(NLQ 버튼 자리) · /admin 48, 모바일 100 · 84 | dashboard.css:59, shell.css:43 · :98 | 떠 있는 버튼이 없는 /admin은 그대로 두고 값은 토큰으로 정리(`--sp-8`+버튼 높이) | 하 | 완료 (Phase A — 셸 값은 토큰, /ui NLQ 자리는 대시보드 작업) |

### 모바일(≤900px 서랍)

| 위치 | 문제 | 측정값 | 근거(file:line) | 제안 | 우선순위 | 상태 |
|---|---|---|---|---|---|---|
| 서랍 항목 높이 | 터치 기기에서 `--ctl-h`는 44가 되는데 메뉴 항목은 38px로 고정되어 있음(2-0 미착수) | 서랍 항목 h 38, 계정 메뉴 항목 36 | shell.css:25, tokens.css:76-78 | 항목 `height: var(--ctl-h)` → 터치에서 자동으로 44 | 상 | 완료 (Phase A) |
| 상단 바 높이 | 60px 바 안에 44px 버튼이 들어가 위아래가 7.5px로 빠듯함 | 버튼 y 7.5 ~ 51.5 | shell.css:3 · :51 | 터치일 때 `--shell-top: 64px`(버튼 위아래 10). 바 아래선은 inset shadow로 | 중 | 완료 (Phase A) |
| 하단 탭 | 하단 탭 순서가 LNB와 달라서 같은 화면이 다른 자리에 있음. 아이콘도 없고 높이가 53임 | LNB: 알림 → 인시던트 → 자산 / 하단: 알림 → 자산 → 인시던트, h 53 | dashboard.py:376-392, dashboard.css:84-101 | `UI_TABS` 순서와 아이콘(`icon_svg`)을 그대로 써서 만들기(_shell_data 재사용), 높이 56 + `env(safe-area-inset-bottom)` | 중 | 완료 (Phase A) |
| 서랍 닫기 | 서랍 안에 닫기 버튼이 없음. ☰ 버튼은 스크림 아래에 가려지고, 닫으려면 스크림 탭이나 Esc만 가능함 | `closeBtnInDrawer=false` | _shell.py:72-83 | 브랜드 줄 오른쪽에 ✕(44×44, `aria-label` "메뉴 닫기") | 중 | 완료 (Phase A) |
| 상단 바 테마 버튼 | 390px 상단 바에서 테마 버튼이 70px나 차지해 제목 자리가 줄어듦 | 테마 70 + 계정 60, 제목 영역 ≈170 | dashboard.py:51, shell.css:100-102 | ≤600px에서는 테마를 계정 메뉴 안 항목으로 옮기기 | 하 | 완료 (Phase A — 70px 글자 단추 → 44px 색 점 아이콘, 계정 메뉴로 옮기지는 않음) |
| 서랍 열림 스크롤 | 서랍이 열려 있는 동안 뒤 본문 스크롤이 잠기지 않음 | body overflow `clip visible` | shell.js:39-45 | 열릴 때 `body{overflow:hidden}`, 닫힐 때 복원 | 하 | 완료 (Phase A) |

**합계**: 상 6 · 중 17 · 하 14 (총 37). **Phase A 처리: 35건 완료 · 2건 미착수(버전 이중 표기 — 콘솔 작업, 첫 줄 구조 — 대시보드 작업)**. 다시 잰 값은 아래 '다시 잰 결과'. 상 6건은 접기 버튼 위치 이동, ink 활성 구분, 계정 버튼 통일, 계정 메뉴 키보드, 언어 토글, 서랍 항목 44px임.

### 다시 잰 결과 (Phase A 뒤, 같은 measure.py · 22조합 · 쓰기 0건)

| 항목 | 전 | 후 |
|---|---|---|
| 접기 단추 y (펼침 → 접힘, 1440×900) | 812 → 852 (40px 이동) | 808 → 808 (그대로), 아래 여백 8 · 8 |
| 메뉴 항목 높이 | 38 | 40 (터치 44) |
| 정렬선 (마크 · 소제목 · 아이콘 · 글자) | 18 · 20 · 22 · 50 (브랜드 이름 58) | 마크 20(중심 34) · 소제목 24 · 아이콘 24(중심 34) · 글자 56 = 브랜드 이름 56 |
| 접힌 메뉴 아이콘 · 마크 x | 22.5 · 16.5 (반픽셀) | 22 · 18 (오른쪽 선을 inset 으로) |
| 소제목 높이 KO / EN | 17 / 14 | 16 / 16 |
| 제목 높이 KO / EN | 27 / 23 (y 16 / 18) | 28 / 28 (y 16) |
| 상단 바 단추 y | 9.5 (터치 7.5) | 10 (터치 64px 바에서 10) |
| 상단 바 동작 묶음 x — /admin 탭 전환 | 1093.7 ↔ 1179.7 | 1253.7 하나 (새로고침은 제목 옆) |
| 첫 구획 y (데스크톱 / 모바일 /ui · /admin) | 80 / 74 · 76 | 84(60+24) / 76 · 76(64+12) |
| 테마 팝오버 폭 · y · 첫 항목 높이 | 180 · 55.5 · 50 | 232 · 60(바 아래선) · 32 |
| 계정 메뉴 Esc · aria-expanded | 안 닫힘 · 없음 | 닫힘 · true/false |
| ink 활성 / hover 면 | rgba(36,41,47,.1) / #EFF2F5 | rgba(36,41,47,.14) + 3px 막대 / #F6F8FA |
| 서랍 닫기 단추 · 스크롤 잠금 · 하단 탭 높이 | 없음 · clip · 53 | 있음(44×44) · hidden · 56 |
