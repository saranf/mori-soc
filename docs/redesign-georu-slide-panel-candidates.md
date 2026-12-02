# 오른쪽 슬라이드 패널 — 페이지별 후보 (georu → MORI SOC)

> 분석 문서입니다. 코드는 바꾸지 않았습니다. 줄 번호는 2026-11-29 `feature/design-system` 작업 트리 기준이고, 다른 작업이 CSS/JS를 고치는 중이라 몇 줄씩 밀릴 수 있습니다.
> 원본 패턴: `georu-data-migration/georu-ui/src/main/resources/static/ui-assets/ui-panel.js`(480줄) · `ui.css:519-568` · `components.css:437-472, 665-700` · `templates/ui/*.html`. 디자인 근거: `georu-design/storybook/src/generated/catalog/c-panel.html`(판정 "채택 · 모든 화면의 상세 · 보조 기능 · 도움말"), `storybook/src/stories/user/components/Modal.stories.js`("언제 무엇을 쓰나" 표).

---

## 0. 요약

- georu에서는 **목록을 보면서 상세를 넘겨 보는 것**, **읽기 전용 원문(JSON · 로그 줄 · 적용 안내)**, **내보내기 · 보고서 옵션**, **최근 · 이력 목록**, **도움말**을 오른쪽 패널로 엽니다. **확인, 위험 확인, 짧은 폼(3칸 이하)**은 모달로 열고, **고르면 바로 닫히는 짧은 목록**은 팝오버로 엽니다.
- MORI에는 지금 정적 `<dialog class="ui-modal">`이 17개, `MoriUI.modal/confirm` 호출이 25곳 넘게 있습니다. 그중 **읽기 모달(`data-backdrop-close`) 8개와 NLQ 대화상자**가 패널 후보입니다. 그리고 자산 쪽 **모달 위 모달**(M4 → M6/M7, M9 → M3, M8 → M7)은 georu 규칙("모달 위에 모달을 띄우지 않기")을 어깁니다. 아래층을 패널로 바꾸면 이 문제가 풀립니다.
- **우선 5개**: ① 호스트 상세(M9) ② 호스트별 취약점(M4) ③ 경보 처리(triage) ④ 인시던트 상세 ⑤ 콘솔 이력 상세. 다섯 다음 묶음은 NLQ와 도움말 서랍입니다(§3).

---

## 1. 원본 패턴 (georu `ui-panel.js`)

### 1-1. 부품

| 부품 | 마크업 · API | 동작 요점 |
|---|---|---|
| **UI.panel** (슬라이드 패널) | `<aside class="sp" data-panel="detail" data-title="상세" data-width="60%\|520" [data-dock-label] [data-dock-icon] [data-dock="none"] [data-more-desc]>` · 여는 버튼 `[data-panel-open="name"]` · 안쪽 `[data-panel-close]` · `UI.panel.open/close/toggle/isOpen/title/nav/on/mark/unmark` | 패널은 **처음부터 DOM에 있고**, 닫혀도 `display:none`이 아님(`transform:translateX(100%)` + `visibility:hidden` + `inert` + `aria-hidden`). 그래서 id로 건 이벤트와 닫힌 동안의 갱신이 그대로 살아 있음. `setup()`은 내용 노드를 `.sp-body`로 **옮기고**(복제하지 않음) `body` 바로 아래로 뺌(main의 overflow에 묶이지 않게). 한 번에 패널 하나만 열리고, 다른 패널을 열면 딤을 유지한 채 바꿈 |
| 폭 손잡이 `.sp-grip` | 왼쪽 모서리 10px, `role=separator`, `aria-valuenow/min/max` | pointer로 끌기, ←/→ ±40px, Home=최대, End=최소, 두 번 누르면 기본 폭. 최소 360px, 최대 본문 폭(LNB 제외)의 90%. **`localStorage['ui.panel.<page>.<panel>.w']`에 화면 · 패널마다 기억.** 다 끌면 `resize` 이벤트를 쏴서 안쪽 차트 · 표가 폭을 다시 잼. 900px 이하에서는 손잡이를 숨기고 전체 폭 |
| 이전 · 다음 `.sp-nav` | `UI.panel.nav(name, prevFn\|null, nextFn\|null)` | 둘 다 null이면 숨김. **포커스가 패널 머리에 있을 때만** ↑/↓가 이전 · 다음으로 동작(본문에서는 스크롤). history.html은 쪽 끝에서 앞 · 뒤 쪽을 불러와 이어 감(`goPage`) |
| 머리 | 제목 `h2#sp-t-N`(=`aria-labelledby`) · 이전/다음 · ✕ | `UI.panel.title()`로 "실행ID 123 · 플러그인 · 테이블"처럼 대상 이름으로 바꿈 |
| 딤 `.sp-dim` | 자동 생성 | 누르면 닫힘. 기본은 LNB 오른쪽만 덮지만 Georu 테마(components.css:438)는 화면 전체를 덮음 |
| 키보드 · a11y | 문서 keydown | Esc로 닫힘, Tab은 패널 안에서 돎, 닫으면 연 요소로 포커스가 돌아감(`opener`). **`.modal-bg.open`이 있으면 키 처리를 모달에 양보함** → 패널 위에 확인 모달을 쌓는 것이 정식 흐름 |
| 표시 점 | `UI.panel.mark(name)` | 닫힌 패널 내용이 바뀌면 여는 버튼과 독 버튼에 점을 찍음(예: zip 내보내기 완료, APPLY.md 갱신) |
| `UI.panel.on(name, fn)` | 열 때마다 부름 | "열 때마다 새로" 불러오기(precheck 최근 점검, logs 파일 목록, scenario-design JSON) |
| **탭 막대(dock)** `.sp-dock` | 자동 생성. `data-dock="none"`이면 뺌 | 화면 **오른쪽 가운데에 고정**, 패널마다 버튼 하나(아이콘 20 + 11.5px 이름, 64px 폭). 도움말은 구분선 아래 맨 끝. 패널이 열리면 막대가 **패널 왼쪽 가장자리로 붙고**(`--sp-open-w`), 같은 버튼을 다시 누르면 닫힘. `aria-pressed`. 본문은 `padding-right: gutter + 76px`로 비켜남. 900px 이하에서는 오른쪽 아래 가로 막대 |
| **UI.help** (도움말 서랍) | 상단 `#helpLink` "? 도움말" → `aside.sp.sp-help[data-panel=help]`(480px) | 안내서 `screens.md`에서 `## <page>` 절만 잘라 마크다운으로 그림. 화면 고유 메모 `<template data-help>`는 복제하고, `[data-help-move]`는 노드를 그대로 옮김(JS가 id로 다시 그리는 살아 있는 요소). Ctrl/⌘ 클릭은 새 탭 |
| **UI.popover** | `UI.popover(btn, {load, empty, label, footer})` | 버튼 아래 작은 목록(`role=listbox`, ↑↓ Enter Esc). **딤 없음, 고르면 닫힘.** "최근 ▾" · "예제 ▾" |
| **UI.collapse** | `data-collapse` 카드 | 머리를 눌러 접음. 접힌 동안 한 줄 요약을 보이고, 오류 · 경고가 새로 생기면 저절로 펼침. **주 결과 · 안전 표시 카드에는 달지 않음** |

### 1-2. 실제 쓰임 (georu templates/ui)

| 화면 | 패널 | 폭 | 성격 |
|---|---|---|---|
| history.html | `detail` 상세 | 62% | 행 상세(요약 · 실행 흐름 타임라인 · 청크) + **이전/다음, 쪽을 넘어서도 이어 감** |
| | `export` 보고서 · 내보내기 | 640 | 목록 조건으로 PDF · XLSX · CSV · zip. 끝나면 `mark` |
| | `groups` 실행 그룹 | 65% | 묶음 판정. `?groupId=`로 바로 엶 |
| | (요청 JSON) | 모달 900px | **목록의 JSON 버튼은 아직 `.modal-bg`** 이고, 복사 · 다시 실행이 있음 |
| excel.html | `file` · `binding` · `preview` · `split` | 70% · 760 · 70% · 600 | 파일 상세 · 컬럼 대응표 · 미리보기 · 큰 파일 나눠 올리기(상한을 넘으면 자동으로 엶) |
| precheck.html | `recent` 최근 점검 | 720 | 이력 목록. 행이 `[data-panel-close]`(고르면 본문에 결과를 띄우고 닫힘), `on('recent')`로 열 때마다 새로 |
| execute.html | `request` 요청 JSON | 560 | 읽기 전용 코드. **JSON 붙여넣기(입력 + 적용)는 모달** |
| logs.html | `files` 로그 파일 · `line` 로그 줄 | 460 · 680 | 고르는 목록 / 행 상세 + 이전/다음 + "이 실행 이력" 링크 |
| architecture.html | `toc` 목차 | 380 | 긴 문서 목차(링크가 `data-panel-close`) |
| gen-code.html | `apply` 적용 안내 | 600 | APPLY.md 마크다운, 바뀌면 `mark` |
| notifications · scenario · scenario-design · system · tables · project | `msg` · `err` · `json`/`hist` · `cleanup`/`perf` · `todo` · `hist` | 560~75% | 알림 본문(이전/다음), 정의 오류, 정의 JSON, 변경 이력, 운영 기록 정리(**실행은 패널 안 버튼 → confirmModal**), 성능 원본 JSON |
| 공통 | 팝오버 | — | `UI.genRecent`(최근 생성 ▾), execute · scenario "최근 ▾", ddl "예제 ▾" |

### 1-3. 언제 무엇을 쓰나 (georu 규칙 정리)

| 상황 | 고를 것 | 근거 |
|---|---|---|
| 목록을 훑으며 **행 상세를 차례로** 본다 | **슬라이드 패널** + 이전/다음 | history detail · logs line · notifications msg |
| 읽기 전용 원문(JSON · 로그 · 마크다운 · 정의) | **슬라이드 패널** | execute request · gen-code apply · system perf |
| 보조 기능(내보내기 · 보고서 · 정리 · 나눠 올리기), 실행은 안에서 | **슬라이드 패널**(dock 버튼) → 실행 직전 확인은 **모달** | history export · system cleanup |
| 최근 · 이력 목록에서 하나를 고르면 본문이 바뀐다 | 많으면 **패널**(`data-panel-close`), 10건 안팎이면 **팝오버** | precheck recent / genRecent |
| 화면 설명 · 읽는 법 · 기준 | **도움말 서랍**(help 패널) | UI.help |
| 긴 문서의 목차 | **패널** | architecture toc |
| 결과 · 오류 알림(버튼 1개), 되돌릴 수 있는 작업 확인, **되돌릴 수 없는 작업**(글자 입력) | **모달** | Modal.stories 표 |
| 입력 3칸 이하 폼 | **모달**(모바일은 전체 화면) | 〃 |
| 입력이 길거나 단계가 있다 | **화면**(모달이 아님) | 〃 |
| 모달 위에 또 모달 | **금지**. 아래층을 패널로 두고 위에 모달 하나 | 〃 + ui-panel.js가 `.modal-bg.open`에 키를 양보 |
| 결과만 잠깐 | 토스트 | 〃 |
| 덜 중요한 카드 | `UI.collapse` 접기. 주 결과 카드에는 쓰지 않음 | ui-panel.js 주석 |

---

## 2. 페이지별 후보

**표 읽는 법**
- **제안**: `패널` = 슬라이드 패널, `모달` = 모달 유지, `팝오버`, `도움말` = 도움말 서랍(help 패널) 안으로, `독` = 독 버튼만(이미 있는 화면 영역을 독에서 엶)
- **폭**: `data-width` 제안값. %는 LNB를 뺀 본문 폭 기준
- **↑↓**: 이전/다음이 쓸모 있는지
- **독**: 독 라벨 / 아이콘(MORI `_ui_kit.py`에 있는 이름. 없으면 *새로 추가*로 표시). `—` = `data-dock="none"`(행 클릭으로만 엶)
- **우선**: 상 · 중 · 하

### 2-1. 사용자 대시보드 공통 (셸 · 전역 대화상자)

> **Phase B (2026-11-29)**: /ui 의 ✅ 줄은 반영됨. 남은 /ui 후보(통제 `control`, 발자취 `trail`, 가이드 `toc` · `guide`, 첫 방문 가이드 패널, 법령 `nlp`)는 §3-3 "검토 뒤" 그대로.

| 현재 UI (file:line) | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| NLQ FAB `#nlq_fab_btn` + `<dialog id="nlq_fab_dialog" class="ui-modal lg nlq-dialog">` (dashboard.py:420 · :423, 여는 곳 dashboard.js:5965) | ✅ 완료(Phase B) — 독 [질의] 자리 · 패널 `nlq` 640 · **패널** | `nlq` "자연어 질의" | 640 | × | 질의 / `action_search` | **상** | 결과 표를 보면서 뒤의 표와 맞춰 봐야 하는데, 모달은 뒤 화면을 막음. FAB가 표 끝 열과 버튼을 덮는 문제(uiux-review 2-8 #158)도 독으로 옮기면 사라짐. `nlq_textarea` · `nlq_run_btn` 등 id는 그대로 둠 |
| `<dialog id="nlq_guide_modal">` 옛 `.guide-dialog` (dashboard.py:95, dashboard.js:644) | ✅ 완료 — MoriUI.menu "예시 ▾" · **팝오버** | — (NLQ 패널 안 "예시 ▾") | — | — | — | 상 (NLQ와 함께) | 고르면 입력칸에 채우고 닫히는 짧은 목록이라 georu "예제 ▾"와 같음. 모달 위 모달도 없어짐 |
| `<dialog id="info_modal">` (dashboard.py:85, `showInfoModal` dashboard.js:636) | ✅ 완료 — MoriUI.modal 알림 · **모달** → `MoriUI.modal` 알림 | — | — | — | — | 하 | 버튼 1개짜리 결과 알림이라 모달이 맞음. 옛 `.guide-dialog`만 걷어 냄(review #163) |
| `<dialog id="profile_modal">` 프로필 편집 (dashboard.py:181) | **모달** | — | — | — | — | — | 3칸 폼 |
| `<dialog id="report_preview_modal">` CSV · 리포트 미리보기 (dashboard.py:262, `openCsvPreview` dashboard.js:5586) | ✅ 완료 — 패널 `export` 70%(독 없음, 받기 단추는 바닥 줄) · **패널** | `export` "미리보기 · 내보내기" | 70% | × | 내보내기 / `action_download` (그 화면에 CSV가 있을 때만) | 중 | 상위 50행 미리보기 표가 넓고, 받기 전에 필터를 바꿔 다시 보는 흐름. georu excel `preview` · history `export`와 같음. 자산 · 계정 · IP · 인시던트 · 심사 준비가 같이 쓰므로 패널 하나를 공용으로 둠 |
| `openCsvImport` (`MoriUI.modal`, dashboard.js:5641) | ✅ 유지 · **모달** | — | — | — | — | — | 파일 하나 + [가져오기] + 결과를 안에 보이는 짧은 단계 흐름. 바깥을 잘못 누르면 결과를 잃음 |
| 계정 메뉴 · 하단 탭(모바일) (dashboard.py:57 · :376) | 변경 없음 | — | — | — | — | — | 패널 대상이 아님 |
| (없음) 상단 "? 도움말" | ✅ 완료 — `<template data-help>` 6개(screens/help.py) · **도움말** 새로 | `help` "도움말 · <탭 이름>" | 480 | × | 도움말 / `nav_book` | 중 | 탭마다 흩어진 "읽는 법" 띠와 접이를 한곳에 모음(§2-2~2-7의 `도움말` 항목). 내용은 `/guides/<id>`와 `renderMarkdownLite`(dashboard.js:3463)를 다시 씀 |

### 2-2. 대시보드 홈 (`#tab_dashboard`, screens/dashboard.py)

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| `<dialog id="overview_modal">` 요약 카드 상세 목록 (dashboard.py:74, overview.js:101-120) | ✅ /ui · /admin 완료 — 패널 `overview` 60%, ↑/↓ 로 보이는 이웃 카드(overview.js `cardKeys`, Phase B 콘솔) · **패널** | `overview` "카드 상세" | 60% | ○ (KPI 카드 사이) | — | 중 | 읽기 전용 표 + 정렬 · 쪽 넘김. 카드를 바꿔 가며 보는 흐름. **콘솔과 같은 id를 쓰므로 한 번에 같이 옮김** |
| `#panel_edit_box` 패널 편집 인라인 카드 (screens/dashboard.py:12-25) | ✅ 완료 — 상단 바 [패널 편집] → 패널 `layout` 420 · **패널** | `layout` "화면 구성" | 420 | × | 화면 구성 / `action_settings` | 하 | 카드를 펼치면 홈 레이아웃이 아래로 밀림. 체크를 바꾸면 바로 뒤 화면에 반영되는 걸 보면서 고르는 설정이라 패널이 맞음(딤 투명도를 낮추는 변형도 고려) |
| 히어로 "위험 TOP" 행 → `openRiskModal` (dashboard.js:314 → :2348) | ✅ 유지 · **모달** (M7 폼 유지) | — | — | — | — | — | 평가 폼(약 9칸). 홈에서는 아래층이 없으므로 모달 하나만 뜸 |
| 히어로 호스트 행 → `openVulnListModal` (dashboard.js:339) | ✅ 완료 · **패널** (§2-5 `vulns` 재사용) | `vulns` | — | ○ | — | 상 (2-5와 함께) | 2-5와 같음 |
| `#mori_first_run` 가이드 버튼 `data-goto="guides:…"` (screens/dashboard.py:44-50) | **도움말** (가이드 패널) | `guide` "가이드" | 560 | × | — | 하 | 지금은 가이드 탭으로 화면이 바뀜. 패널로 열면 설치를 따라 하면서 셋업 진행 칸을 같이 볼 수 있음. [가이드 탭에서 열기 ↗] 링크는 남김 |
| `#evidence_gap_card` · 최근 활동 · 소스 현황 표 | 변경 없음 | — | — | — | — | — | 주 결과 카드라 패널로 빼지 않음(georu collapse 규칙과 같음) |

### 2-3. 알림 분류 Triage (`#tab_triage`, screens/triage.py)

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| `<dialog id="triage_modal">` 경보 처리 (dashboard.py:116, 행 클릭 dashboard.js:956 → `openTriageFor` :993 → `openTriageModal` :999) | ✅ 완료 — ↑/↓ · [저장 후 다음] · guard · **패널** | `alert` "경보 처리 · <호스트>" | 520 | **◎** | — | **상** | 경보를 위에서 아래로 차례로 처리하는 일이 이 탭의 본업. 지금은 열고 저장하고 닫고 다음 행을 누르는 3단계라 느림. 패널 + ↑↓ + "저장 후 다음" 버튼으로 바꿈. 처리 이력(`triage_modal_history`)과 원본 메시지도 세로 공간에 넉넉히 들어감. 30초 자동 갱신은 패널이 열린 동안 이미 멈춰 있음(screens/triage.py:16 문구) → 갱신 뒤 같은 alert_id 행을 다시 찾아 ↑↓를 다시 계산(logs.html:50과 같은 방식). **폼이 있으므로 고친 것이 있을 때 Esc · 딤으로 닫으면 `MoriUI.confirm`("저장하지 않고 닫을까요?")** |
| `#triage_help` 안내 띠 (screens/triage.py:14) | ✅ 완료 — 도움말 서랍으로 · **도움말** | `help` | — | — | — | 하 | 늘 펼쳐진 info 띠가 KPI 위 공간을 차지함. 한 줄 힌트만 남기고 상세는 서랍으로 |
| 모바일 8열 표 (review #91) | ✅ 완료 — 카드 목록 + 전체 폭 패널 · 패널(전체 폭) | `alert` | 100% (≤600) | ◎ | — | 상 (함께) | 행을 누르면 전체 폭 패널이 열려 상태 · [처리]가 화면 밖으로 밀리는 문제가 풀림 |

### 2-4. 인시던트 (`#tab_incidents`, screens/incidents.py)

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| `<dialog id="incident_modal" class="ui-modal lg">` 인시던트 상세 (dashboard.py:142, 행 dashboard.js:1144 → `openIncidentModal` :1176) | ✅ 완료 — ↑/↓ · guard · **패널** | `incident` "인시던트 · <제목>" | 60% | **◎** | — | **상** | 정보 + 상태 · 담당 변경 + 조사 노트 타임라인 + 노트 쓰기가 한 화면에 들어간 긴 내용이라 모달 `lg`로는 본문 스크롤이 김. 패널은 세로로 길게 쓰고, 노트를 쓰면서 목록의 다른 인시던트로 넘어갈 수 있음. 저장 단추가 두 개(`incident_modal_update_status` · `incident_modal_add_note`)라 고친 것이 있을 때 닫으면 확인 |
| `<dialog id="incident_create_modal">` 새 인시던트 (incidents.py:33, dashboard.js:1278) | ✅ 유지(인라인 처리기 삭제) · **모달** | — | — | — | — | — | 4칸 짧은 폼(제목 · 호스트 · 담당 · 조치자). 인라인 onclick만 걷어 냄(review #102) |
| [CSV 다운로드] → `openIncidentCsvPreview` (incidents.py:25, dashboard.js:3384) | ✅ 완료 · **패널** (공용 `export`) | `export` | 70% | × | 내보내기 / `action_download` | 중 | §2-1 공용 미리보기 패널 |

### 2-5. 자산 현황 (`#tab_assets`, screens/assets.py) — 하위 탭 PC · 서버 · 취약점 · 내 서버

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| **PC · 서버 · 내 서버** 행 → `<dialog id="host_detail_modal">` M9 (dashboard.py:366, 행 dashboard.js:1513 · :1716 → `openHostDetail` :1542; 표 아래 "행을 누르면 상세…" assets.py `dash.assets.row_hint`) | ✅ 완료 — ↑/↓ · 고른 행 표시 · **패널** | `host` "호스트 · <hostname>" | 62% | **◎** | — | **상 (1순위)** | 가장 자주 쓰는 행 상세. 지금은 안에서 M3 담당자 편집과 승인 요청(MoriUI.modal)을 **모달 위 모달**로 엶 → 패널로 바꾸면 그 위 모달은 한 층이 됨. 호스트를 차례로 점검하는 흐름이라 ↑↓ 효과가 큼. `_hostDetailSeq` 경쟁 방지와 `_hostFromCache`는 그대로 씀 |
| └ M9 안 [수정] → `<dialog id="owner_modal">` M3 (dashboard.py:203, `openOwnerModal` dashboard.js:2478) | ✅ 유지(패널 위 한 층) · **모달** | — | — | — | — | — | 폼. 패널 위 한 층 |
| **취약점** 행 → `<dialog id="vuln_list_modal">` M4 (dashboard.py:236, 행 dashboard.js:1755 → `openVulnListModal` :1895) | ✅ 완료 — ↑/↓ · [조치 ▾] 메뉴 · **패널** | `vulns` "취약점 · <호스트>" | 80% (가로 스크롤 방지로 70→80) | **◎** | — | **상** | CVE 표가 넓어서 모달 `lg`에서 CVE가 3줄로 꺾임(review #121). 체크 → 일괄 조치(`openVulnBulkAction` :1806) → M6, 행 → M7로 **모달 3층**이 됨. 패널로 바꾸면 2층(패널 + 모달)으로 줄어듦. 호스트 사이 ↑↓ |
| └ `<dialog id="vuln_action_modal">` M6 조치 계획 · 예외 (dashboard.py:278, :2014) + 예외 해제 `U.confirm` (:2069) | ✅ 유지(패널 위 한 층) · **모달** | — | — | — | — | — | 폼 + 위험 확인 |
| └ `<dialog id="risk_modal">` M7 위험성 평가 (dashboard.py:312, :2348) | ✅ 유지 · **모달** (나중에 검토) | — | — | — | — | 하 | 입력이 9칸 정도라 georu 규칙으로는 "화면/패널감"임. 다만 늘 다른 층 위에서 열리므로 지금은 모달 유지. 패널 안에서 "평가" 영역을 펼치는 방식은 2단계에서 검토 |
| 위험 매트릭스 칸 · 등급 칩 → `<dialog id="risk_bucket_modal">` M8 (dashboard.py:356, dashboard.js:2256-2257) | ✅ 완료(↑/↓ 없음) · **패널** | `risk` "위험 · <등급/칸>" | 60% | ○ (칸 사이) | — | 중 | 읽기 목록이고 안에서 M7을 쌓아 엶(D4). 패널로 두면 M7은 한 층이 됨 |
| 툴바 [CSV 내보내기] (assets.py:24 `data-asset-act="export"`) | ✅ 완료 · **패널** (공용 `export`) | `export` | 70% | × | 내보내기 / `action_download` | 중 | §2-1 |
| [CSV 가져오기] (assets.py:27) | ✅ 유지 · **모달** | — | — | — | — | — | §2-1 |
| 내 서버 `details.asset-group` 묶음 (dashboard.js:1491) | 변경 없음 | — | — | — | — | — | 본문 묶음이라 접이가 맞음 |

### 2-6. 심사 준비 (`#tab_compliance`, screens/compliance.py) — 하위 탭 할 일 · 통제 카탈로그 · 증적 · 개인정보 · 코드 스캔 · 리포트

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| 히어로 "집계 기준 자세히" `details.ui-fold` (compliance.py:22) | ✅ 완료 — 도움말 서랍 `criteria` 절 · **도움말** | `help` | — | — | — | 하 | 기준 설명이라 서랍으로 보냄(`data-help-move`) |
| 할 일 › Do 카드 → `<dialog id="pdca_do_modal">` (dashboard.py:249, `openPdcaDoModal` dashboard.js:1940) | ✅ 완료 — 패널 `todo`(독 없음) · **패널** | `todo` "조치가 필요한 항목" | 70% | × | 할 일 / `data_checklist` | 중 | 읽기 목록(미조치 표와 같은 열). 표를 보면서 카드 숫자와 맞춰 봄 |
| 통제 카탈로그 행 펼침 `.cmp-ctl-detail` (dashboard.js:3993-3996, `toggleControlDetail`) | **패널** (검토) | `control` "통제 · <ID>" | 60% | **◎** | — | 중 | 지금은 트리 안에서 펼쳐져 긴 목록이 출렁이고, 열린 통제가 여러 개 쌓임. 패널로 열면 ↑↓로 통제를 넘기며 상태 저장(`ctl-save`)과 증적을 볼 수 있음. 다만 트리 접힘 상태(`_ctlOpen`)와 캐시(`_ctlDetailCache`)가 얽혀 있어 2단계로 미룸 |
| 수기 증적 `<dialog id="evidence_modal" class="ui-modal lg">` (dashboard.py:107, `openEvidenceModal` dashboard.js:4214) | ✅ 완료 — [기록]은 바닥 주 버튼, 기록 칸에 글자가 있으면 guard · **패널** | `evidence` "수기 증적 · <통제ID>" | 560 | ○ | — | 중 | 기록 목록 + 기록 폼. 통제 상세에서 열리므로 `control` 패널과 함께 옮기면 "통제 패널 안의 증적 영역"으로 합칠 수 있음. 삭제 확인(`U.confirm` :4284)은 모달 |
| 통제 추가 · 수정 `openControlEditor` (MoriUI.modal, :4311) · 삭제 확인 (:4375) | **모달** | — | — | — | — | — | 관리자 폼 · 위험 확인 |
| 법령 NLP 임포트 `openNlpImport` (MoriUI.modal, :4390) | **패널** | `nlp` "법령 텍스트 임포트" | 640 | × | — (관리자 툴바 버튼) | 하 | 긴 글 붙여넣기 → 결과를 모달 안에 보이는 긴 흐름이라 georu 규칙으로는 패널 |
| Claude 키 `openClaudeKey` (MoriUI.modal, :5073) + 삭제 확인 | **모달** | — | — | — | — | — | 1칸 폼 |
| 지금 일괄 스냅샷 확인 (:4263) | **모달** | — | — | — | — | — | 확인 |
| 증적 › 신선도 · 감사 표본 · Gap · 월별 변경 "읽는 법" 띠 (dashboard.js:3738 · :3774 · :3830 · :3866) | ✅ 완료 — 띠 대신 [읽는 법] 단추 → 서랍의 그 절 · **도움말** | `help` | — | — | — | 중 | 같은 info 띠가 네 화면 위에 늘 펼쳐져 있음. 서랍에 "이 하위 화면" 절로 모으고 본문에는 한 줄만 |
| 개인정보 › 흐름도 · 처리업무 · 외부수신자 · 처리방침 · 감사 패키지 "읽는 법" (dashboard.js:4567 · :4661 · :4686 · :4716 · :4777) | ✅ 완료(처리업무 · 외부수신자 · 처리방침 · 감사 패키지 — 흐름도 "읽는 법" 접이는 그대로) · **도움말** | `help` | — | — | — | 중 | 위와 같음 |
| 개인정보 흐름표 리셋 확인 (:4816) | **모달** | — | — | — | — | — | 위험 확인 |
| 코드 스캔 "결과 읽는 법" 등 접이 5개 (dashboard.js:4444 · :4503) | **도움말** | `help` | — | — | — | 하 | D8에서 "글자 그대로 접이"로 정했으므로 옮겨도 글자는 그대로 둠 |
| 코드 스캔 › 변경 비교 `showScanDiff` (MoriUI.modal, :5721) | ✅ 완료 — 패널 `diff` 70% · **패널** | `diff` "스캔 변경 비교 · <repo>" | 70% | ○ (스캔 이력 사이) | — | 중 | 신규/제거 findings 목록 + 원인. 읽기 전용 긴 내용(georu system `perf` · scenario-design `hist`와 같음) |
| 스캔 이력 삭제 확인 (:5031) | **모달** | — | — | — | — | — | 확인 |
| 리포트 › 타일 → `openReportPreview` (:3372) | ✅ 완료 · **패널** (공용 `export`) | `export` | 70% | × | 내보내기 / `action_download` | 중 | §2-1 |

### 2-7. 계정 거버넌스 (`#tab_accounts`, screens/accounts.py) — 하위 탭 계정 목록 · 접속 발자취 · 승인 · IP

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| 계정 목록 표 (dashboard.js:5349, 지금은 행 클릭 없음) | ✅ 완료 — 패널 `account` 560, ↑/↓ · **패널** 새로 | `account` "계정 · <user>@<host>" | 560 | ◎ | — | 중 | 접근권한 검토는 이상 계정을 하나씩 확인하는 일이므로 행 상세(호스트 · 권한 · 마지막 로그인 · 발자취 몇 줄 · [승인 요청])가 쓸모 있음. 지금은 표 열만 봄 |
| 접속 발자취 표 (:5294) | **패널** 새로 (작게) | `trail` "발자취 상세" | 520 | ◎ | — | 하 | 원문 로그 한 줄(georu logs `line`과 같음). Loki 링크가 이미 있어 급하지 않음 |
| 승인 요청 사유 `U.modal` (:5419) · 거절 (:5444) · 삭제 (:5478) | **모달** | — | — | — | — | — | 1칸 폼 · 위험 확인 |
| 승인 추가 인라인 폼 `#acc_appr_form` (accounts.py:57) | 변경 없음 | — | — | — | — | — | 툴바 한 줄 폼 |
| [선별 CSV] · 홈 계정 카드 [CSV] (accounts.py:84, screens/dashboard.py:89) | ✅ 완료 · **패널** (공용 `export`) | `export` | 70% | × | 내보내기 / `action_download` | 하 | 미리보기가 있을 때만 |

### 2-8. 가이드 (`#tab_guides`, screens/guides.py)

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| 세로 탭 + `article#guide_content_body` (guides.py:11-18, `loadGuide` dashboard.js:3630) | **화면 유지** + 목차 패널(선택) | `toc` "목차" | 380 | × | 목차 / `nav_list` | 하 | 가이드 탭은 문서를 읽는 화면이라 본문을 패널로 옮기지 않음. 긴 가이드(isms_criteria · iso27001_criteria)에만 h2/h3 목차 패널(georu architecture `toc`, 링크 `data-panel-close`) |
| (다른 탭에서) 가이드 열기 | **도움말** | `guide` | 560 | × | — | 중 | 같은 `/guides/<id>?lang=` 응답을 패널로 엶. 탭 ↔ 가이드 매핑 예: 자산 → fleet_install · zabbix_setup, 인시던트 → incident_response, 자산 › 취약점 · 위험 → risk_methodology, 심사 준비 → isms_criteria · iso27001_criteria |

### 2-9. 콘솔 공통 · 현황 (`/admin` `#atab_overview`)

> **Phase B 콘솔 (2026-11-29)**: /admin 의 ✅ 줄은 반영됨(패널 `overview` · `diag` · `log` · `preview` · `request`, 도움말 서랍 overview · assets · logs). 남은 후보 — 조치 `vuln` 행 상세, LDAP `user` 행 상세, 로그 `export`(API 없음), 질의 가이드 팝오버 — 는 §3-3 "검토 뒤" 그대로.

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| `<dialog id="overview_modal">` (console.py:98, overview.js:101) | ✅ 완료(Phase B) — `<aside data-panel="overview">` 같은 id · ↑/↓ · **패널** | `overview` | 60% | ○ | — | 중 | §2-2와 같은 id · 같은 코드이므로 함께 옮김 |
| `<dialog id="query_guide_modal">` 질의 가이드 (console.py:87, `openGuideModal` console.js:233; 계정 메뉴 `#query_guide` console.py:43, 개발 도구 `#query_guide_link` console_tabs.py:201) | 보류 — 모달 유지 + 바닥 [닫기] 추가(Phase B). 예시를 고르면 개발 도구로 옮겨 채우는 흐름이라 팝오버 전환은 다음 차례 · **팝오버**(개발 도구) / **도움말**(계정 메뉴) | `help` | 480 | × | 도움말 / `nav_book` | 하 | 예시 칩을 고르면 채우는 목록 → 개발 도구 옆에서는 팝오버. 계정 메뉴에서 열 때는 설명서라 서랍 |
| `details#ov_diag` 시스템 진단 · 데이터 현황 · 수집기 상태 (console_tabs.py:39) | ✅ 완료(Phase B) — 패널 `diag` 62% + 독 [진단] · 현황 끝 여는 단추, 오류 · 오래됨이면 `mark` · **패널** + **독** | `diag` "시스템 진단" | 640 | × | 진단 / `status_activity` | 중 | 늘 접혀 있는 보조 정보라 georu system `perf`와 같은 독 패널 성격. 수집기 이상이 생기면 `mark`로 독에 점을 찍어 접힌 동안에도 알림(UI.collapse의 "경고면 펼침"과 같은 목적) |
| 온보딩 `.onb-fold` 4개 (console.js:381) | ✅ 완료(Phase B) — 3개는 본문 `.ui-folds` 구분선 목록, 용어 · 배지 뜻은 도움말 서랍(`<template data-help="overview">`) · 변경 없음 / **도움말** 일부 | `help` | — | — | — | 하 | 처음 쓰는 사람의 주 흐름이라 본문에 둠. 설명 문단만 서랍으로 |
| 호스트 최신 상태 · 위험 요약 표 (console_tabs.py:24-29) | 변경 없음 | — | — | — | — | — | 행 상세 API가 /ui 쪽(M9)에만 있음. 나중에 `host` 패널을 공용으로 만들면 연결 |

### 2-10. 콘솔 조치 현황 (`#atab_remediation`)

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| Trivy 조치 상태 표 `#admin_vuln_actions` (console_tabs.py:79, console.js:2275, 행 클릭 없음) | **패널** 새로 (읽기 전용) | `vuln` "취약점 · <CVE>" | 560 | ◎ | — | 하 | 계획 · 예외 사유가 `.clip`으로 잘려 title에만 있음. 행 상세로 전문을 보여 줌. 편집은 /ui로 보내는 링크 |
| 호스트별 조치 계획 표 (console.js:2288) | **패널** 새로 (위와 공용) | `vuln` | — | ◎ | — | 하 | 〃 |
| [Critical CSV] (console_tabs.py:76) | 변경 없음 | — | — | — | — | — | 바로 받기 |

### 2-11. 콘솔 자산 관리 (`#atab_assets`)

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| `<dialog id="owner_edit_modal">` 자산 등록 · 수정 (console_tabs.py:112, console.js:942) | ✅ 유지 · **모달** | — | — | — | — | — | 폼 |
| 범위 태그 `U.modal` (console.js:919) | ✅ 유지(선택 칩 + 표시 · 28px) · **모달** | — | — | — | — | — | 1칸 + 칩 |
| 삭제 확인 (console.js:970) | ✅ 유지(⋯ 메뉴에서) · **모달** | — | — | — | — | — | 위험 확인 |
| `details.own-help` "읽는 법" (console.js:898) | ✅ 완료 — 도움말 서랍 `assets` · **도움말** | `help` | — | — | — | 하 | 설명 |

### 2-12. 콘솔 권한 관리 (`#atab_access`) — 하위 탭 가입 요청 · 사용자(LDAP) · 탭 권한 · 계정 정책

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| 가입 승인 `U.modal` (console.js:1361) · 승인 완료 비밀번호 `dismissible:false` (:1434) · 반려 확인 (:1380) | ✅ 유지 · **모달** | — | — | — | — | — | 2칸 폼 / 한 번만 보이는 비밀 / 확인. 흐름을 멈춰야 함 |
| `<dialog id="ldap_add_modal">` LDAP 사용자 추가 (console_tabs.py:322, console.js:1558) · 비밀번호 재설정 (:1617) · 삭제 확인 (:1593 · :1645) | ✅ 유지 · **모달** | — | — | — | — | — | 폼 · 위험 확인 |
| 탭 권한 저장 확인 (:1870) · 사용자별 탭 `U.modal` (:1952) · 개별 설정 초기화 (:1981) · 열람 역할 확인 (:2035) · 계정 수집 끄기 (:2097) | ✅ 유지(되돌리기 확인 · 추가/제거 배지 · 영향 인원 추가) · **모달** | — | — | — | — | — | 체크 6개 폼과 "바뀐 것 확인 → 저장" 확인(§3-8 잠김 방지). 흐름을 멈추는 것이 목적 |
| (없음) LDAP 사용자 행 상세 | **패널** 새로 (선택) | `user` "사용자 · <username>" | 520 | ◎ | — | 하 | 그룹 · 역할 · 탭 권한 · 최근 로그인을 한곳에서. 지금은 열마다 단추가 흩어져 있음 |

### 2-13. 콘솔 감사 · 로그 (`#atab_logs`)

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| 통합 이력 행 → `_openUlogDetail` `U.modal({title:'이력 상세', body:'<dl class="ui-desc">…'})` (console.js:1694-1700, 행 :1739) | ✅ 완료(Phase B) — 패널 `log` 560 · ↑/↓ · 쪽 끝 → 다음 쪽 · 닫으면 본 행으로 초점 · 보는 행 표시 · **패널** | `log` "이력 상세" | 560 | **◎** | — | **상** | georu logs.html `line` · notifications `msg`와 똑같은 모양(요약 머리 + 설명 목록 + 원문 + 관련 링크). 감사할 때 로그를 차례로 넘겨 보는 일이 본업이라 ↑↓ 효과가 가장 확실함. 쪽 끝에서는 다음 쪽으로(georu history `goPage`) |
| 대상 · 상세 열 `.clip` (console.js:1690-1691) | ✅ (위 패널로 해결) | — | — | — | — | — | 잘린 글자는 패널에서 전문으로 |
| (없음) 내보내기 | **패널** (선택) | `export` | 640 | × | 내보내기 / `action_download` | 하 | 감사 증적으로 기간 · 분류 조건 CSV(georu history `export`). API가 생기면 |

### 2-14. 콘솔 설정 (`#atab_settings`) — 하위 탭 대시보드 기본값 · 알림 연동 · 가이드 편집 · 개발 도구

| 현재 UI | 제안 | 패널 이름 | 폭 | ↑↓ | 독 | 우선 | 이유 |
|---|---|---|---|---|---|---|---|
| 가이드 편집 `textarea#guide_edit_content` (console_tabs.py:179-193) | ✅ 완료(Phase B) — 패널 `preview` 50% · 고치는 동안 바로 다시 그림 · 렌더러는 새 공용 `static/js/markdown.js`(MoriMarkdown, dashboard.js 사본과 같은 규칙) · 독은 가이드 편집 하위 탭에서만(자리) · **패널** 새로 | `preview` "미리보기" | 50% | × | 미리보기 / *`action_eye` 새로 추가* | 중 | 마크다운을 고치면서 사용자 화면처럼 보이는지 확인할 곳이 없음. `renderMarkdownLite`를 공용으로 옮겨 패널에 그림. 저장하지 않고 떠날 때의 확인(console.js:1138)과 기본 덮어쓰기 확인(:1173)은 모달 |
| 개발 도구 › 요청 본문 · 응답 `#payload` · `#result` (console_tabs.py:228-236) | ✅ 완료(Phase B) — 패널 `request` 560, 질의 실행 · CSV 뒤 자동으로 열림, 독은 개발 도구 하위 탭에서만(자리) · **패널** + **독** | `request` "요청 · 응답 JSON" | 560 | × | 요청 JSON / *`action_code` 새로 추가* | 중 | georu execute `request`와 같음. 폼 아래 긴 textarea 두 개를 패널로 빼면 질의 폼이 짧아짐. id는 그대로 옮김 |
| 개발 도구 › 질의 가이드 링크 | **팝오버** | — | — | — | — | 하 | §2-9 |
| Webhook 목록 · 삭제 확인 (console.js:1039 · :1070) | ✅ 유지 · **모달**(확인) | — | — | — | — | — | — |

---

## 3. MoriUI로 옮길 때

### 3-1. API 제안 (`static/js/ui-kit.js`에 더함)

```text
마크업 (서버 템플릿)
  <aside class="ui-panel" data-panel="host" data-title-key="dash.host.detail_title" data-title="호스트 상세"
         data-width="62%" [data-dock-label-key] [data-dock-icon="infra_server"] [data-dock="none"]>
    …지금 dialog 안의 .m-body 내용 그대로 (id 유지)…
  </aside>
  <button data-panel-open="host">  ·  패널 안 [data-panel-close]

JS
  MoriUI.panel.open(name, {title, onOpen}) · close() · toggle(name) · isOpen(name)
  MoriUI.panel.title(name, text) · nav(name, prevFn|null, nextFn|null)
  MoriUI.panel.on(name, fn)            // 열 때마다
  MoriUI.panel.mark(name) · unmark(name)
  MoriUI.panel.guard(name, isDirtyFn)  // 새로: 고친 것이 있으면 닫기 · 이전/다음 · 다른 패널 전에 MoriUI.confirm
  MoriUI.popover(btn, {load, empty, label, footer})
  MoriUI.help.open() / [data-help-move] · <template data-help>
```

- **id와 핸들러를 그대로 둡니다.** dashboard.js · console.js는 `getElementById('host_detail_body')`처럼 id로 잡고 정적 리스너를 겁니다. georu `setup()`처럼 **내용 노드를 옮기기만 하고 복제하지 않으며**, 닫혀도 DOM에 남깁니다. 옮기는 순서는 이렇습니다. ① 템플릿에서 `<dialog id="X_modal" class="ui-modal">`을 `<aside class="ui-panel" data-panel="…" id="X_modal">`로 바꾸고, `m-head`의 제목 id(`aria-labelledby` 대상)는 남깁니다. ② JS에서 `MoriUI.showDialog(el)`과 `_dlgOpen(id)`을 `MoriUI.panel.open(name)`으로, `el.close()`와 `[data-close]`를 `MoriUI.panel.close()`로 바꿉니다. ③ `close` 이벤트에 걸린 정리(`_dlgInit`의 `onClose`, dashboard.js:1376-1381)는 패널이 쏘는 `close` CustomEvent로 받습니다(같은 이름으로 쏘면 기존 리스너가 그대로 동작함).
- **MoriUI.modal과의 관계**: 모달은 네이티브 `<dialog>.showModal()`이라 최상위 층(top layer)에 뜨고, 나머지 문서를 자동으로 inert로 만듭니다. 그래서 **패널 위에 모달**은 별도 처리 없이 됩니다. 남은 일은 패널의 문서 keydown(Esc · Tab 가두기 · ↑↓)이 `document.querySelector('dialog[open]')`이 있을 때 **양보**하게 하는 것입니다(georu의 `.modal-bg.open` 검사와 같음). **모달 안에서 패널을 여는 것은 금지**합니다. 패널은 top layer가 아니라서 모달 아래에 깔립니다.
- **i18n**: 제목 · 독 라벨은 `data-title-key` · `data-dock-label-key`로 받고 `t()`를 지나게 합니다. 패널을 만든 뒤 `window.applyI18n(panel)`을 부르고, 언어를 바꿀 때는 독 라벨을 다시 그립니다. ✕ · 이전 · 다음 · 손잡이 `aria-label`은 `ui.close` · `ui.panel.prev` · `ui.panel.next` · `ui.panel.resize` 새 키로 둡니다(test_i18n_parity · test_i18n_keys 대상).
- **CSS는 토큰만 씁니다.** `components.css`에 `.ui-panel` · `.ui-panel-dim` · `.ui-dock` · `.ui-pop`를 둡니다. 색은 `--gr-card` · `--gr-line` · `--gr-scrim` · `--gr-shadow-lg` · `--gr-primary(-10)`, 모서리는 `--gr-r-card`, 높이는 `--ctl-h(-sm)`만 쓰고 hex는 넣지 않습니다(test_georu_palette 가드). 폭은 `--panel-w`(인라인 style 대신 `el.style.setProperty`)로 받습니다. 움직임은 `transform .2s`로 하고 `prefers-reduced-motion`이면 끕니다.
- **모바일**: 600px 이하에서는 전체 폭(`width:100vw`) · 손잡이 숨김 · 머리 고정 · 본문만 스크롤 · 닫기 44px로 합니다. 601~900px에서는 `calc(100vw - var(--shell-w))`, 손잡이를 숨깁니다. 폭 기억(localStorage)은 900px를 넘을 때만 읽고 씁니다(georu resize 처리와 같음). 모든 localStorage 접근은 try/catch로 감쌉니다.
- **a11y**: `role="dialog"` · `aria-modal="true"` · `aria-labelledby`(머리 h2), 닫힘은 `inert` + `aria-hidden="true"`, 열 때 패널에 포커스, Tab 가두기, Esc로 닫기, 닫으면 연 요소로 돌아가기. 연 행이 다시 그려져 사라졌으면 지금 구역으로 보냅니다(dashboard.js:1388-1391의 규칙을 그대로 옮김). 손잡이는 `role=separator`와 aria-value 셋, 독 버튼은 `aria-pressed` · `aria-controls`, 행 표 `tr.clickable[tabindex=0]`의 Enter는 이미 `MoriUI.table`에 있습니다.
- **열린 행 표시**: `MoriUI.table`에 `selectedKey` 옵션을 더해 열린 행에 `aria-current="true"`를 붙입니다(georu history `markRow`). 이전/다음은 `grid` 정렬 뒤 `view` 배열 기준으로 하고, 쪽 끝에서는 `setPage`를 넘깁니다.

### 3-2. 독 막대 자리 (NLQ 버튼 · 접히는 LNB와 함께)

- **LNB**: `.shell-side`는 왼쪽 고정이고(`--shell-w` 240 → `html.shell-mini` 64, shell.css:3 · :123), z 1100입니다. 패널과 딤은 오른쪽에서 열리고 **딤의 left는 `var(--shell-w)`** 로 둡니다. 그러면 LNB가 늘 눌리고 미니로 접혀도 따라갑니다(georu ui.css:519-521과 같음. Georu 테마의 전체 덮기는 따르지 않음). 패널 최대 폭은 `calc(100vw - var(--shell-w) - 80px)`입니다.
- **상단 바**: `.topbar`는 sticky `--shell-top` 60px, z 1000입니다. 패널은 **top:0 전체 높이 + z 1150**(LNB 1100 위, `.acct-menu` · `.tp-pop` 1200 아래)으로 둡니다. 계정 메뉴와 테마 팝오버가 패널 위로 열려도 괜찮고, 패널이 열리면 그 팝오버들은 닫습니다.
- **독**: 오른쪽 가운데 고정, z 1140입니다. 패널이 열리면 `right: var(--panel-open-w)`로 패널 왼쪽에 붙습니다. 본문 `padding-right`는 `body:has(.ui-dock)`일 때만 76px 늘립니다. **독은 그 탭에 독 패널이 하나 이상 있을 때만 보입니다.** 탭을 바꿀 때마다(`switchTab` · `switchAdminTab`) 버튼을 다시 그립니다. MORI는 한 HTML 안의 탭 SPA라 georu처럼 화면당 한 번만 만들면 안 됩니다. 폭 기억 키도 `mori.panel.<app>.<tab>.<panel>.w`로 탭 단위로 둡니다.
- **NLQ**: 지금 FAB는 `right:20px; bottom:24px(≥769) / 88px(모바일)`에 z 1001입니다(dashboard.css:52-57). 제안은 **데스크톱에서 FAB를 독의 마지막 칸 "질의"(구분선 위, 도움말 바로 위)로 옮기는 것**입니다. 그러면 FAB가 표를 덮는 문제(review #158 · #383)가 함께 풀립니다. 독이 없는 탭(가이드 등)에서도 NLQ 하나만 있는 독을 띄워 자리를 일정하게 둡니다. **모바일(≤900)** 은 독이 오른쪽 아래 가로 막대가 되는데, 하단 탭(`.bottom-nav`, 높이 약 64)과 겹치므로 `bottom: calc(64px + 12px)`로 올리고 NLQ 칸을 포함합니다. FAB는 지웁니다.
- 순서(위 → 아래): 이 탭의 보조 패널(내보내기 · 진단 · 미리보기 …) → 구분선 → 질의(NLQ) → 도움말.

### 3-3. 순서 제안

1. **부품**: `MoriUI.panel` · `.ui-panel` · 독 · `guard`를 만들고, `/design` 미리보기(templates/design_preview.py)에 견본을 둡니다. 헤드리스 검사(`scripts/*_headless_check.py`)에 열기 · Esc · 포커스 복귀 · 모바일 전체 폭 · EN 한글 잔존을 더합니다.
2. **상위 5개**
   1. 자산 › 호스트 상세 M9 → `host` (↑↓, 위 모달 M3 한 층)
   2. 자산 › 호스트별 취약점 M4 → `vulns` (↑↓, M6 · M7 한 층. 홈 히어로 연결 포함)
   3. Triage › 경보 처리 → `alert` (↑↓ + 저장 후 다음 + guard)
   4. 인시던트 › 상세 → `incident` (↑↓ + guard)
   5. 콘솔 로그 › 이력 상세 → `log` (↑↓, 쪽 넘김)
3. **두 번째 묶음**: NLQ 패널 + 예시 팝오버 + FAB 정리 → 공용 `export` 미리보기 패널 → 도움말 서랍(읽는 법 띠 · 접이 · 가이드 매핑) → `overview`(두 앱 동시).
4. **세 번째 묶음**: `risk`(M8) · `todo`(Do) · `evidence` · `diff` · 콘솔 `diag` · `request` · 가이드 편집 `preview`.
5. **검토 뒤**: 통제 카탈로그 `control`, 계정 `account`, 콘솔 `vuln` · `user`, 홈 `layout`, 가이드 `toc`, M7을 패널 안으로 넣는 일.

> 화면 캡처(docs/screens)는 디자인을 확인받은 뒤 마지막에 다시 찍습니다.
