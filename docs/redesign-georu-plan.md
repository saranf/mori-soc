# MORI UI 개편 계획 — georu-design 기준 · 청록 테마 · 나눔형 로그인

> 작성: 2026-11-28 · 브랜치 `feature/design-system` · 상태: **초안 — Phase 0 결정 대기**
> 요구사항: ① georu-design 기준 ② ~~기본 청록~~ → **기본 Georu 파랑, 청록은 고를 수 있는 테마** (2026-11-28 변경) ③ 나눔형 로그인 ④ **사용자가 색상 테마를 고르고, 고른 값은 브라우저 쿠키에 저장** ⑤ 화면별 분석 → [redesign-georu-pages.md](redesign-georu-pages.md)

## 진행 현황 (2026-11-28)

| 단계 | 상태 | 주요 파일 |
|---|---|---|
| Phase 1 토큰 단일화 | ✅ | `static/css/tokens.css` (옛 `--c-*` 는 별칭), dashboard/console.css 의 `:root` 제거 |
| Phase 1B 테마 + 쿠키 | ✅ | `templates/_theme.py` · `static/js/theme.js` · 라우트에서 `theme_from_request` · `tests/test_theme_cookie.py` |
| Phase 2 나눔형 로그인 · 가입 요청 | ✅ | `templates/auth_pages.py` · `static/css/auth.css` · `templates/_login_art.py` |
| Phase 3 hex 일괄 치환 | ✅ | `scripts/recolor_georu.py` (UI 포인트=변수, 상태·중성=georu ui 고정색, 문서·Swagger=고정색) · `tests/test_georu_palette.py` (구 test_toss_palette) |
| 정적 자산 캐시 무효화 | ✅ | `/static/*?v=<해시>` (`with_asset_versions`) — 배포 후 옛 CSS 가 섞여 보이는 문제 방지 |
| Phase 4 화면별 모양 | ⏳ | 순서는 화면별 분석 문서의 권장 순서를 따름 (공용 컴포넌트 먼저) |
| components.css (공용 컴포넌트) | ⏳ | Phase 4 첫 단계로 이동 |

캡처: [screens/](screens/README.md)

## 진행 방식 (2026-11-28 사용자 지시)

남은 단계를 **에이전트로 병렬 진행**하고 리드가 조율 · 통합 · 검증한다.
- 단계마다: 명세 에이전트 → 구현 에이전트(파일 · 함수 소유권을 나눔) → 리드 통합(린트 · 단위 테스트 · 재빌드 · `scripts/ui_scenarios_check.py`) → 독립 검토 에이전트 + 클릭 시나리오 확장 에이전트 → 리드가 지적 사항 수정.
- 같은 파일을 두 에이전트가 고칠 때는 함수 단위로 나누고 작은 Edit 만 쓴다(파일 통째 다시 쓰기 금지).
- 명세: [4단계](redesign-georu-step4-spec.md) · [6단계](redesign-georu-step6-spec.md) · [7단계](redesign-georu-step7-spec.md) · [8단계](redesign-georu-step8-spec.md) · [9단계](redesign-georu-step9-spec.md)
- 틀 추가 요청 반영: 본문 폭 제한 없음(전체 폭) · 왼쪽 메뉴 접기/펼치기(64px, 쿠키 `mori_nav`).
- 캡처(`docs/screens/`)는 전부 끝나고 사용자 컨펌 뒤 한 번만.

## 다음 계획 (2026-11-28)

원칙: **화면마다 사용자 디자인 컨펌 → 다음으로.** PR 은 사용자가 직접 만든다(작업만 진행). 캡처(`docs/screens/`)는 **전부 끝나고 컨펌난 뒤 한 번만** 찍는다.
순서는 [화면별 분석 §6](redesign-georu-pages.md#6-추천-작업-순서)을 따른다 — 공용 부품을 먼저 만들고 작은 화면에서 검증, 부품을 모아 쓰는 대시보드는 뒤로.

| # | 작업 | 내용 | 컨펌 |
|---|---|---|---|
| **0** | 지금 상태 컨펌 | 로그인 · 가입 요청(나눔형) · 테마 4색 · 색 치환 결과 | ✋ 사용자 |
| **1** ✅ 컨펌 | 공용 컴포넌트 + 미리보기 쪽 | `static/css/components.css` + `static/js/ui-kit.js`: ① 상태 배지(색+아이콘+글자, 상태표 `STATUS_TONE` 하나) ② 데이터 표(+페이지 넘김, `_pgApply` 두 벌 통합, "이전/다음" 번역) ③ KPI 타일(5벌 → 1) ④ 빈 상태 · 불러오는 중 · 실패 ⑤ `<dialog>` 모달 하나(알림 · 확인 · 위험 확인 · 폼) ⑥ 필터 툴바. **데모 모드 전용 미리보기 쪽 `/design/components`** 에 부품 전부를 테마 4개로 보여 줌. 콘솔 죽은 코드 삭제(+`test_console_render` 수정) | ✋ 미리보기 쪽에서 부품 모양 · 상태색 표 |
| 2 ✅ 컨펌 | 알림 분류 | 부품을 처음 쓰는 시범 화면 (표 1 · 모달 1). "미확인" 파랑/빨강 어긋남 정리 | ✋ 시범 화면 |
| 3 ✅ 컨펌 | 인시던트 | 상태색 두 벌(js:57 · :1150) 통합, 영어 상태 코드 노출 · 대비 미달 수정, 모달 → `<dialog>` | |
| 3.5 ✅ 컨펌 | 앱 셸 (레이아웃) | 사용자 결정(2026-11-28): 화면 컨펌 전에 틀부터. georu 앱 셸 = 왼쪽 메뉴 240px + 상단 바(지금 화면 이름 · 테마 · 계정). 대시보드 · 콘솔이 같은 메뉴(관리 콘솔 묶음은 admin 만). 기존 nav 요소를 그대로 옮겨 역할 숨김 · 딥링크 · 드래그 정렬 유지. ≤900px 서랍(☰) + 기존 하단 탭. 파일: `templates/_shell.py` · `api/_shell_data.py` · `static/css/shell.css` · `static/js/shell.js` | ✋ |
| 4 ✅ 컨펌 | 작은 화면 묶음 | 가이드 · 콘솔 감사 로그 · 조치 · 자산·담당자 — 상세 명세 [redesign-georu-step4-spec.md](redesign-georu-step4-spec.md) (조치 탭 데이터 0건 버그 · 자산 onclick XSS 포함) | |
| 5 ✅ 완료 | 계정 | 표 4개 → 공용 표 (RBAC 무변경) | |
| 6 ✅ 완료 | 사용자 대시보드 | KPI · 배지 · 진행 표시 조립, 역할별 히어로 headless 확인 추가 | ✋ |
| 7 ✅ 완료 | 콘솔 현황 · 설정 · 권한 관리 | 권한 관리는 잘못 저장하면 잠길 수 있어 **단독 작업** | |
| 8 ✅ 완료 | 자산 현황 | 모달 9개 연쇄 — headless 클릭 시나리오를 먼저 더하고 시작 | ✋ |
| 9 ✅ 완료 | 심사 준비 | 가장 큼(hex 510), 2~3 단위로 나눔. 증적 산출물과 이어짐 | ✋ |
| 병행 ✅ 완료 | 오류 쪽 HTML | 403 · 404 (앱 셸 안) · 500 · 점검 (전체 화면) — 지금은 브라우저에도 JSON 이 보임 | |
| 마지막 | 마무리 | 접근성 검사(axe, 테마 4개 × 주요 화면 위반 0) · CHANGELOG · README · **전체 캡처** | ✋ 최종 |

**1단계에서 정할 것 (미리보기 쪽에서 함께 컨펌):**
- 상태색 통일 표 — 예: 미확인/열림 = 주의(노랑), 검토 중/조사 중 = 안내, 해결/종결 = 완료(초록), 오탐 = 회색, 위험 높음 = 위험(빨강). 위험도 "높음 · 중간" 같은 색 문제도 여기서.
- 소스(zabbix · trivy · loki…) · 중요도(상 · 중 · 하) 배지는 상태가 아니므로 색 없는 칩으로.

**작업 환경 할 일 (사용자 판단):**
- Docker 디스크 가득 참 → 이미지 빌드 실패. `docker builder prune` (빌드 캐시 13GB) 권장.
- (제안) Dockerfile 에서 `apt-get`(fonts-nanum) 을 `COPY src` 앞으로 — 코드만 바꿔도 매번 apt 를 다시 받아 느리고 실패 잘 남.
- (제안) `mori-start-demo.sh` 가 로그인 없이 데모 인시던트를 넣어 0/3 실패 — 로그인 후 넣도록.

> 이 문서는 [redesign-toss-plan.md](redesign-toss-plan.md)(토스 팔레트, 2026-07-20)를 **대체**합니다. 토스 계획에서 끝낸 "팔레트 균일화" 덕분에 이번 작업이 기계적 치환으로 줄어듭니다(아래 §1).
> 기준 디자인 시스템: `~/Project/dvmoomoodv/georu-design` (토큰 `tokens/tokens.json` · 스토리북 `storybook/` · 아이콘 · 일러스트)

---

## 0. 무엇을 가져오나

| 가져오는 것 | georu-design 위치 | MORI 에 들어갈 곳 |
|---|---|---|
| 색 · 간격 토큰 (`--gr-*`) | `storybook/src/styles/theme-georu.css` `:root` | `static/css/tokens.css` (신설) |
| 브랜드 색 프리셋 · 토큰 계산 | `storybook/src/brand.js` `PRESETS` · `deriveTokens()` | `tokens.css` 의 `[data-theme=…]` 블록 — 프리셋마다 계산값을 고정해 넣음 |
| 위 막대 "브랜드 색" 고르기 | 스토리북 툴바 (`preview.js`) | 상단 바 테마 고르기 + 쿠키 (Phase 1B) |
| 컴포넌트 모양 (버튼 · 배지 · 알림 띠 · 입력칸 · 표 머리 · 카드) | `theme-georu.css` · `components.css` · `components-extra.css` | `static/css/components.css` (신설) |
| 나눔형 로그인 | 스토리 `Admin › 공용 화면 › Login › 새 버전 A 나눔형` + `.login-split` CSS | `templates/auth_pages.py` |
| 아이콘 (Tabler, currentColor) | `icons/svg/` · `icons/icons.inline.json` | 필요한 것만 인라인 |
| 일러스트 | `images/illustrations/security_*_light.svg` | `static/img/` |
| 접근성 검사 방법 | `storybook/scripts/a11y-check.mjs` (헤드리스 Chrome + axe) | MORI 화면 대상 스크립트로 응용 |

**가져오지 않는 것:** Georu 로고 · 제품 이름(MORI 는 MORI 로 유지 — Phase 0-4), 관리자 화면 v0.1 마크업(구조는 MORI 것 유지), 어두운 테마(Phase 0-2).

---

## 1. 지금 상태 (실측, 2026-11-28)

- 토큰 `:root` 가 [dashboard.css](../src/mori_soc/api/static/css/dashboard.css) · [console.css](../src/mori_soc/api/static/css/console.css) 에 **중복** 정의 (`--c-blue` 등 19개).
- 하드코드 hex **1,649개**(그중 `style="…#…"` 인라인 806개). 파일별: dashboard.js 1,025 · console.js 219 · templates/dashboard.py 154 · auth_pages.py 43 · screens/*.py 약 160.
- **그러나 서로 다른 값은 17개뿐** — 토스 이관 때 이미 균일화됨. → 한 장의 대응표로 일괄 치환 가능 (§Phase 3).

| 현재 hex (토스) | 개수 | 역할 | → georu 청록 토큰 |
|---|---|---|---|
| `#191F28` | 533 | 제목 글자 | `var(--gr-heading)` `#1F2328` |
| `#E5E8EB` | 222 | 구분선 | `var(--gr-line)` `#D8DEE4` |
| `#3182F6` | 190 | 포인트(현재 · 링크) | `var(--gr-primary)` **`#1B7C83`** |
| `#F04452` | 167 | 위험 | `var(--gr-danger)` `#CF222E` |
| `#F5A623` | 155 | 주의 | `var(--gr-warning)` `#D4A72C` (글자는 `--gr-warning-text` `#885B00`) |
| `#15C47E` | 150 | 완료 | `var(--gr-success)` `#1F883D` (글자는 `--gr-success-text` `#177031`) |
| `#F7F8FA` | 93 | 옅은 면 | `var(--gr-surface)` `#F6F8FA` |
| `#EEF1F4` | 34 | 옅은 면 2 | `var(--gr-gray-10)` `#EFF2F5` |
| `#FFFFFF` | 30 | 카드 | `var(--card)` |
| `#FEF3D6` | 22 | 주의 바탕 | `var(--gr-warning-10)` |
| `#8B95A1` | 14 | 흐린 글자 | `var(--gr-menu-title)` `#69717C` (4.5:1 맞춤) |
| `#EAF1FE` | 11 | 포인트 바탕 | `var(--gr-primary-soft)` `#E1EEEF` |
| `#FDECEE` | 10 | 위험 바탕 | `var(--gr-danger-10)` |
| `#E3F8EF` | 6 | 완료 바탕 | `var(--gr-success-10)` |
| `#4E5968` | 6 | 본문 글자 | `var(--gr-body)` `#59636E` |
| `#F2F4F6` | 4 | 페이지 바탕 | `var(--bg)` `#F6F8FA` |
| `#1B64DA` | 2 | 포인트 진하게 | `var(--gr-primary-dark)` `#166369` |

> 3자리 hex · `rgba(49,130,246,…)` 같은 토스 파랑 투명값은 Phase 3 시작 때 따로 세어 표에 더한다.

### 청록 토큰 (`brand.js` 로 계산 · 검증)

| 토큰 | 값 | 비고 |
|---|---|---|
| `--gr-primary` | `#1B7C83` | 흰 글자 대비 **4.93:1**, 바탕 `#F6F8FA` 위 글자 **4.63:1** → AA 통과, 자동 조정 없음 |
| `--gr-primary-dark` | `#166369` | 마우스 올림 |
| `--gr-primary-soft` | `#E1EEEF` | 표 머리 · 고른 줄 · 연한 바탕 |
| `--gr-primary-10` | `rgba(27,124,131,.1)` | 배지 · 포커스 링 |
| `--btn-primary-active` | `#114D51` | 누름 |
| `--gr-on-primary` | `#FFFFFF` | 포인트 위 글자 |

### 사용자가 고를 수 있는 테마 (기본 = Georu 파랑)

georu `PRESETS` 9색 중 **상태색과 겹치지 않는 4색만** 제공한다. 초록 · 빨강 · 주황은 MORI 의 완료 · 위험 · 주의와 같은 계열이라 "색 = 상태" 원칙이 깨지므로 뺀다. 분홍은 위험(빨강)과 가까워 뺀다.

| 쿠키 값 | 이름 | primary | dark (올림) | soft (연한 바탕) | active (누름) | 흰 글자 대비 | 바탕 위 글자 | info 색 |
|---|---|---|---|---|---|---|---|---|
| `teal` | 청록 | `#1B7C83` | `#166369` | `#E1EEEF` | `#114D51` | 4.93 | 4.63 | 파랑 `#0969DA` |
| `blue` (기본) | Georu 파랑 | `#0969DA` | `#0754AE` | `#DFECFA` | `#064187` | 5.19 | 4.88 | 청록 `#3192AA` |
| `purple` | 보라 | `#8250DF` | `#6840B2` | `#EFE8FB` | `#51328A` | 5.05 | 4.74 | 파랑 `#0969DA` |
| `ink` | 먹색 | `#24292F` | `#1D2126` | `#E3E3E4` | `#16191D` | 14.65 | 13.76 | 파랑 `#0969DA` |

모두 `brand.js` `deriveTokens()` 로 계산, WCAG AA(4.5:1) 통과 · 자동 조정 없음. **상태색(완료 · 위험 · 주의)은 테마와 상관없이 고정**이고, 바뀌는 것은 포인트 계열 토큰과 info 색뿐이다.

---

## Phase 0 — 결정 4건 (코드 전에)

1. **청록과 "안내(info)" 색 충돌** — georu 의 info 는 이미 청록(`#3192AA`)이다. 포인트를 청록으로 하면 둘이 구분되지 않는다.
   → **권장: info 는 테마에 따라 정한다.** 기본(청록) · 보라 · 먹색이면 파랑 `#0969DA`, 파랑 테마면 청록 `#3192AA`. 어느 테마에서도 포인트와 안내가 다른 색이 된다(§1 표의 info 열).
2. **청록과 "완료(초록)" 근접** — `#1B7C83`(청록)과 `#1F883D`(초록)은 색상각이 가까워, 색약 사용자나 작은 배지에서 헷갈릴 수 있다.
   → **권장: 상태 배지는 색 + 아이콘(`status_success` 등) + 글자를 함께 쓴다.** 포인트 청록은 버튼 · 링크 · 현재 탭 · 진행 표시에만, 상태 표시에는 쓰지 않는다.
3. **어두운 테마** — georu 는 다크를 지원하지만 MORI 는 "라이트 고정"이 명문 가드레일(`color-scheme: light only`).
   → **권장: 이번엔 라이트 유지.** 토큰은 `--gr-*` 변수로만 쓰므로 나중에 `admin-dark.css` 방식으로 덧입히기 쉽게 둔다.
4. **브랜드(로고 · 이름)** — georu 규칙상 시리즈 제품은 "Georu + 제품 이름"이다. MORI 를 `Georu MORI` 로 편입할지, MORI 브랜드를 유지하고 디자인 언어만 쓸지.
   → **권장: MORI 유지**, 디자인 언어 · 토큰 · 아이콘만 채택. 로그인 왼쪽 패널의 로고는 현재 "M" 마크를 청록으로 다시 그린 MORI 로고로. (편입을 원하면 `make-logos.js` 의 `PRODUCTS` 에 한 줄 더해 로고를 만든다.)

5. **테마를 어디까지 저장하나** — 요구사항은 "브라우저 쿠키". 같은 사람이 다른 PC에서도 같은 테마를 보게 하려면 계정 설정(`user_dashboard_prefs`)에도 저장해야 한다.
   → **권장: 1차는 쿠키만** (계정과 무관, 로그인 화면에도 바로 적용). 계정 동기화는 나중에 필요하면 추가(로그인 시 계정값 → 쿠키로 덮어쓰기).

부가 결정(기본값으로 진행, 이견 있으면 표시):
- **IA**: 상단 탭 유지 (georu 의 왼쪽 250px 메뉴 + 70px 상단 바 셸은 Phase 5 선택 트랙).
- **모서리 · 밀도**: 토스 20px → georu 값(카드 8px · 버튼 6px · 입력칸 7px · 배지 4px). 운영 화면답게 촘촘하게.
- **글꼴**: 제목만 Libre Franklin(영문) + Noto Sans KR SemiBold, 본문은 시스템 글꼴. 폐쇄망 배포를 고려해 woff 를 `static/fonts/` 에 직접 넣는다(외부 CDN 없음).

---

## Phase 1 — 토큰 · 컴포넌트 단일화 (화면 변화 = 색만)

- `static/css/tokens.css` 신설: georu `:root` + 청록 계산값 + info 파랑. **단일 소스.**
- 옛 변수는 **별칭으로 남겨** 한 번에 안 깨지게: `--c-blue: var(--gr-primary)`, `--c-red: var(--gr-danger)`, `--c-ink: var(--gr-heading)` …, `--c-r: 8px`. → `var(--c-*)` 를 쓰는 곳은 이 단계에서 바로 청록으로 바뀐다.
- dashboard.css · console.css 의 중복 `:root` 제거, 두 파일 모두 tokens.css 를 먼저 읽게.
- `static/css/components.css` 신설: georu 에서 버튼(primary · 보조 · 위험) · 배지(10% 바탕) · 알림 띠(`.alert.err/.warn/.info`, `role="alert"`) · 입력칸(44px · 15px) · 표 머리(soft 바탕) · 카드만 이식. 기존 클래스명은 유지하고 모양만 맞춘다.
- **게이트:** `test_dashboard_render` · `test_console_render` 그린, 마크업 변경 없음.

## Phase 1B — 색상 테마 고르기 + 쿠키 저장

**구조:** 테마는 `<html data-theme="teal">` 속성 하나로 정한다. `tokens.css` 에 `:root`(= 청록 기본) 와 `[data-theme="blue"]` · `[data-theme="purple"]` · `[data-theme="ink"]` 블록을 두고, 블록마다 §1 표의 포인트 계열 토큰 6개와 `--gr-info*` 만 덮어쓴다. 모든 화면이 `var(--gr-*)` 만 쓰므로(Phase 1 · 3) 속성만 바꾸면 전체가 바뀐다.

**쿠키:**

| 항목 | 값 | 이유 |
|---|---|---|
| 이름 | `mori_theme` | |
| 값 | `teal` · `blue` · `purple` · `ink` | 허용 목록만. 그 밖의 값은 무시하고 `teal` |
| `Path` | `/` | 로그인 · 대시보드 · 콘솔 모두 같은 값 |
| `Max-Age` | `31536000` (1년) | |
| `SameSite` | `Lax` | |
| `Secure` | HTTPS 배포(caddy 18443)일 때만 | http 데모에서도 동작하게 |
| `HttpOnly` | **안 씀** | 고르는 즉시 JS 가 바꿔야 함. 보안 정보가 아니라 괜찮음 |

**깜빡임 없이 그리기 (서버 렌더):** MORI 화면은 Python 템플릿이 그리므로, 서버가 요청 쿠키를 읽어 처음 HTML 에 `data-theme` 를 넣는다. 그래서 JS 가 뜨기 전에도 고른 색으로 보인다(기본 청록이 잠깐 보였다 바뀌는 현상 없음).
- `templates/_common.py` 에 `theme_from_request(request) -> str` 하나: 쿠키값을 허용 목록과 비교해 돌려준다. **허용 목록 비교가 곧 HTML 삽입 방지** — 쿠키값을 그대로 HTML 에 넣지 않는다.
- `render_login_html` · 대시보드 · 콘솔 · 가입 요청 · 오류 쪽의 `<html>` 에 이 값을 넣는다. 로그인 화면에서도 고른 테마가 보인다.

**고르는 곳 (UI):**
- 대시보드 · 콘솔 상단 바에 붓 아이콘 버튼 → 작은 팝오버에 색 동그라미 4개(이름 + 선택 표시, `role="radiogroup"`). georu 스토리북 위 막대의 "브랜드 색" 과 같은 방식.
- 누르면 ① `document.documentElement.dataset.theme = 값` ② `document.cookie = "mori_theme=…; Path=/; Max-Age=31536000; SameSite=Lax"` 로 저장. 새로고침이나 서버 왕복 없이 바로 바뀐다.
- 로그인 화면에는 고르기 버튼을 두지 않는다(쿠키에 저장된 값만 따른다). 필요하면 폼 아래 작은 점 4개로 추가 가능.
- 한영 토글과 나란히 두고, 문구는 `data-i18n` 키로(`theme.label` · `theme.teal` …).

**제외 · 주의:**
- 증적 PDF · CSV 내보내기는 테마와 무관하게 고정 팔레트(문서가 사람마다 다르게 나오면 안 됨).
- Grafana · Zabbix 등 외부 UI 는 대상 아님.
- 쿠키 테마는 브라우저 단위라 공용 PC 에서는 앞사람 테마가 남는다 — 색만 바뀌므로 문제 삼지 않음.

**테스트:** `tests/test_theme_cookie.py` — ① 쿠키 없음 → `data-theme="teal"` ② `mori_theme=purple` → `purple` ③ `mori_theme="><script>` 같은 잘못된 값 → `teal`(그대로 들어가지 않음) ④ 로그인 · 대시보드 · 콘솔 모두 적용. 접근성 검사는 테마 4개 × 주요 화면으로 돌린다.

## Phase 2 — 나눔형 로그인 (첫 번째 눈에 보이는 결과)

로그인은 따로 떨어진 화면이라 위험이 낮고, 개편을 한눈에 보여 준다. 그래서 화면 작업 중 가장 먼저 한다.

**배치 (georu `.login-split` 그대로):**

```
┌──────────────── 1.1fr ────────────────┬────────── 1fr ──────────┐
│ [MORI 로고]                            │                         │
│                                        │   로그인                 │
│ 기존 보안 도구 위에 얹는                 │   관리자에게 받은 계정으로  │
│ 감사 증적 레이어                         │                         │
│ (한 줄 설명)                            │   아이디  [__________]    │
│                                        │   비밀번호 [__________]   │
│ ✓ 사내 서버 안에서만 동작                 │   □ 아이디 저장  비번찾기  │
│ ✓ 모든 조치 · 열람 이력을 기록             │   [      로그인      ]    │
│ ✓ 역할별로 메뉴와 권한을 나눔              │                         │
│                                        │   가입 요청 · 도움말        │
│          [security_audit_log_trail]    │   MORI x.y.z             │
└──────── 바탕 --gr-primary-soft ─────────┴──────── 흰 바탕 ──────────┘
            900px 이하: 왼쪽 패널 숨기고 폼만
```

- 왼쪽 패널 바탕은 georu 의 하드코드 `#F0F7FF`(파랑) 대신 **`var(--gr-primary-soft)`(청록 연하게)**, 체크 아이콘은 `--gr-primary`.
- 일러스트: `security_audit_log_trail_light.svg`(감사 증적 메시지와 맞음) 또는 `security_access_auth_login_light.svg` 중 하나 → `static/img/` 로 복사.
- 폼은 **기존 id · 동작 유지**: `#username` · `#password` · `#login_btn` · `#status`, `POST /auth/login`, `next_url` 처리, 429 잠김 메시지.
- 카드형(B)의 장점 일부를 더한다: 오류 · 잠김은 입력칸 위 `.alert` + `role="alert"`, Caps Lock 안내, 입력칸 44px · 15px.
- 데모 모드(`MORI_DEMO_MODE=true`)면 폼 아래에 데모 계정 안내 띠를 보여 준다(운영에서는 숨김).
- 가입 요청 화면(`render_signup_request_html`)도 같은 나눔형 틀로 맞춘다.
- **i18n:** 왼쪽 패널 새 문구마다 `data-i18n` 키 + 영문 번역 추가(헤드리스 EN 한글 잔존 가드 · `test_i18n_parity` 대상).
- **게이트:** `test_login_security` · `test_secure_boot` · `test_i18n_keys` · `test_i18n_parity` 그린, 데스크톱 1280 · 태블릿 768 · 모바일 390 세 폭 캡처.

## Phase 3 — 하드코드 hex 일괄 치환 (§1 대응표)

- `scripts/recolor_georu.py` 작성: §1 표의 `[현재 hex, var(--토큰), 이름]` 목록으로 templates · static 을 치환. georu `import-v01.js` 의 `COLOR_MAP` 방식과 같다.
- **남은 토스색 검사**를 테스트로 고정: 치환 후 위 17개 hex 와 토스 파랑 rgba 가 소스에 0개여야 통과 (`tests/test_no_legacy_palette.py`).
- JS 문자열 안 인라인(`style="color:#3182f6"`)도 `var(--gr-primary)` 로 바뀌므로 CSS 변수가 그대로 먹는다. 클래스로 흡수하는 리팩터링은 Phase 4 에서 화면별로.
- 주의 · 완료처럼 **글자로 쓰인 곳**은 `--gr-warning-text` · `--gr-success-text` 로 따로 보낸다(밝은 노랑 · 초록 글자는 4.5:1 미달). 글자인지 바탕인지는 치환 스크립트가 `color:` / `background` 앞뒤 문맥으로 가른다.
- **게이트:** 렌더 테스트 + 남은 색 검사 + 대시보드 · 콘솔 전 탭 캡처 비교.

## Phase 4 — 화면별 georu 모양 맞추기

순서(위험 낮은 것부터): 사용자 대시보드 → 알림 분류 → 인시던트 → 자산 → 심사 준비 → 가이드 → 콘솔(현황 · 조치 · 자산·담당자 · 권한 · 감사로그 · 설정).

- 표: 머리 `--gr-primary-soft` · 글자 `--gr-th` 14px/500 · 칸 여백 11/14px.
- 배지: 같은 색 10% 바탕 + 진한 글자 + 상태 아이콘(Phase 0-2).
- 인라인 `style` 은 이 화면을 손볼 때 `components.css` 클래스로 흡수.
- 오류 쪽(403/404/500)은 georu `ErrorPages` 기준으로 함께 정리.
- RBAC 가시성 · 준비율 집계 규칙 등 기능 규칙은 바꾸지 않는다.

## Phase 5 — (선택) georu 앱 셸 · 어두운 테마

Phase 0 에서 고른 경우에만: 왼쪽 250px 메뉴 + 70px 상단 바(`shell()` 구조), RBAC 로 메뉴 거르기, `admin-dark.css` 방식의 다크.

## Phase 6 — 회귀 · 접근성 · 문서 (Phase 마다 반복)

- 테스트: render 2종 · login_security · secure_boot · i18n 3종 · 라우트 baseline · 헤드리스 EN 가드.
- **접근성:** georu `a11y-check.mjs` 방식(헤드리스 Chrome + axe-core)을 MORI 로그인 · 대시보드 · 콘솔에 돌려 WCAG 2.1 AA 위반 0 을 목표로.
- 문서: CHANGELOG, README 스크린샷(`docs/images/`), redesign-toss-plan.md 에 "대체됨" 표시.

---

## 추천 첫 PR (작게)

**Phase 1 + 1B + Phase 2 (로그인)** — tokens.css(테마 4개) · components.css 신설, 옛 변수 별칭, 테마 고르기 + `mori_theme` 쿠키, 나눔형 로그인 · 가입 요청 화면.
리뷰어가 볼 것: 로그인 화면 3폭 캡처 + 테마 4개로 바꾼 대시보드 캡처 4장. (단, Phase 3 전에는 하드코드 hex 가 남아 있어 테마를 바꿔도 **일부만** 바뀐다 — PR 설명에 명시하거나, 범위를 키워 Phase 3 까지 한 PR 로.)

## 리스크

- ⚠️ **테마 전환은 Phase 3 이 끝나야 완전해진다** — 하드코드 hex 1,649개가 남아 있으면 그 부분은 테마를 바꿔도 그대로다.
- ⚠️ **청록 ↔ 초록 혼동** (Phase 0-2) — 아이콘 · 글자 병기로 막지 않으면 "완료"와 "현재"가 섞여 보인다.
- ⚠️ **노랑 · 초록 글자 대비** — 토스의 밝은 `#F5A623` · `#15C47E` 를 georu 값으로 바꿔도 글자로 쓰면 미달. 반드시 `*-text` 토큰으로.
- ⚠️ **글꼴 파일 용량** — Noto Sans KR 전체는 무겁다. 제목용 SemiBold 하나만, 가능하면 서브셋.
- 가정: georu-design 은 같은 작성자의 자산이라 일러스트 · 아이콘(Tabler, MIT) · 글꼴(OFL) 복사에 라이선스 문제가 없음. 글꼴 OFL 파일은 함께 넣는다.

---

## 공용 부품 API — 2차 (Phase A, 2026-11-29)

> 사용자 대시보드(/ui) · 관리 콘솔(/admin) 작업이 **이 표면만** 쓰면 되도록 공용 층에 둔 부품입니다. 모두 토큰만 쓰고(hex 없음 — `tests/test_georu_palette.py`),
> 글자는 ko/en 사전(`api/_ui_kit.py` `UI_TEXT` · `api/_shell_data.py` `SHELL_I18N`)을 지납니다. 견본은 `/design/components` 12절(데모 모드).
> 점검: `tests/test_ui_kit_phase_a.py`, `scripts/ui_scenarios_check.py` 45~48.

### A-1. 오른쪽 슬라이드 패널 — `MoriUI.panel`

**언제**: 목록을 보면서 행 상세를 차례로(↑/↓) · 읽기 전용 원문(JSON · 로그 · 마크다운) · 내보내기 같은 보조 기능 · 도움말. **확인 · 위험 확인 · 3칸 이하 폼은 모달**(`MoriUI.modal/confirm`). 모달 위 모달 금지 → 아래층을 패널로.

마크업(템플릿) — 기존 `<dialog class="ui-modal">` 을 바꿀 때:

```html
<aside data-panel="host" data-title-key="dash.host.detail_title" data-title="호스트 상세" data-width="62%"
       data-dock-label-key="dash.host.dock" data-dock-icon="infra_server">   <!-- 행 클릭으로만 열면 data-dock="none" -->
  …지금 .m-body 안의 내용 그대로 (id · 리스너 유지)…
  <div data-panel-foot>                                                    <!-- 선택: 바닥 줄 -->
    <button type="button" class="ui-btn ghost" data-panel-close data-i18n="ui.close">닫기</button>
    <button type="button" class="ui-btn primary" id="host_save">저장</button>
  </div>
</aside>
<button type="button" data-panel-open="host">상세</button>                 <!-- 여는 단추(선택) · 안쪽 [data-panel-close] -->
```

- `data-width`: `"62%"`(LNB를 뺀 본문 폭 기준) 또는 `"520"`(px). 최소 360 · 최대 본문 폭 − 80.
- `data-panel-tab`: 독에 보일 탭. 없으면 놓인 탭 패널(`#tab_<x>` · `#atab_<x>`)에서 자동으로 읽는다. **`data-tab` 은 쓰지 말 것**(switchTab 이 `[data-tab]` 에 `.active` 를 붙임).
- JS 가 뜨면 머리(제목 `h2` · 이전/다음 · ✕) · 본문(`.p-body`) · 바닥(`.p-foot`) · 폭 손잡이(`.p-grip`)를 만들고 **노드를 옮기기만** 한다. 패널은 `body` 아래로 옮겨진다. 꾸미기 전에는 CSS 가 숨긴다.
- `<aside>` 에는 `role="dialog"` 를 줄 수 없어(axe aria-allowed-role) 꾸밀 때 **같은 속성 · 자식을 가진 `<div class="ui-panel">` 로 바꿔 끼운다**. ui-kit.js 를 읽는 즉시(페이지 스크립트보다 먼저) 하므로 `getElementById` 는 새 요소를 준다 — aside 요소 자체를 미리 변수에 잡아 두지 말 것. `<div data-panel>` 로 써도 된다.

JS:

```js
// 열기 → Promise<boolean>. 모달(<dialog open>)이 떠 있으면 열지 않고 false
MoriUI.panel.open('host', {
  title: host.hostname,                      // 이번 대상 이름 (안 주면 이전 제목 유지 → 처음엔 data-title-key)
  onPrev: () => showHost(i - 1),             // ↑ · 이전 단추 (null 이면 숨김). 머리에 초점이 있을 때만 ↑/↓
  onNext: () => showHost(i + 1),
  guard: () => form.dirty,                   // 닫기 · 이전/다음 · 다른 패널 · 다른 탭 전에 "고친 내용을 버릴까요?"
  focus: '#host_owner',                      // 선택: 열 때 초점 (기본: 패널 제목)
  onOpen: (el) => {}, onClose: (el) => {},   // 이번 한 번
});
MoriUI.panel.close();                        // → Promise<boolean> ([계속 고치기]면 false)
MoriUI.panel.toggle('host');  MoriUI.panel.isOpen('host');  MoriUI.panel.current();   // 열린 이름 | null
MoriUI.panel.title('host', 'web-01 · 취약점 12');          // 제목만 바꾸기 (언어 전환에도 유지)
MoriUI.panel.setNav('host', prevFn, nextFn);              // = nav()
MoriUI.panel.guard('host', () => dirty);                  // 늘 걸어 두기
const off = MoriUI.panel.on('host', 'open', fn);          // 'open' | 'close', 열 때마다 새로 불러오기 등. 돌려준 함수로 해제
MoriUI.panel.mark('export'); MoriUI.panel.unmark('export'); // 닫힌 동안 내용이 바뀜 → 독 · 여는 단추에 점
MoriUI.panel.body('host');  MoriUI.panel.element('host');   // .p-body · aside
MoriUI.panel.define('qa', { title, titleKey, width: '480', content: html|Node, foot: html|Node, tab: 'assets', dock: false, dockIcon, dockLabelKey });
el.addEventListener('close', …)              // aside 가 'open' · 'close' CustomEvent 를 쏜다 (옛 <dialog> close 리스너가 그대로 동작)
document.addEventListener('mori:panelclose', (e) => e.detail.name)   // 'mori:panelopen' 도
```

동작 규칙(부품이 맡음 — 페이지에서 다시 하지 말 것): 한 번에 하나(다른 패널을 열면 딤 유지한 채 바꿈) · 딤은 **LNB 오른쪽부터**(접힌 LNB 64px 도 따라감) · 딤/✕/Esc 로 닫힘 ·
`role=dialog` · `aria-modal` · 닫힘은 `inert` + `aria-hidden` · Tab 가두기 · 닫으면 연 요소로 초점(사라졌으면 지금 탭 패널) · **위에 모달이 있으면 Esc · Tab · ↑↓ 를 모달에 양보**(패널 위 확인창이 정식 흐름) ·
폭 손잡이(끌기 · ←/→ ±40 · Home/End · 두 번 누름 = 기본) 기억 `localStorage['mori.panel.<ui|admin>.<탭>.<패널>.w']`(막혀 있으면 기억만 안 함) · 900px 이하 손잡이 없음 · **600px 이하 전체 폭** ·
다른 탭으로 가면 닫힘(shell.js — 고친 것이 있으면 확인 뒤 전환, 같은 탭 다시 그리기는 그대로) · 열면 테마 · 계정 메뉴는 닫힘.

옮기는 순서(기존 모달 → 패널): ① `<dialog id="X" class="ui-modal">` → `<aside data-panel="x" id="X" …>`, `.m-head` 는 지우고(제목은 부품이 그림) `.m-body` 내용만 남김, `.m-foot` → `<div data-panel-foot>`
② `MoriUI.showDialog(el)` · `_dlgOpen(id)` → `MoriUI.panel.open('x', {title})`, `el.close()` · `[data-close]` → `MoriUI.panel.close()` · `[data-panel-close]`
③ `close` 이벤트 정리는 그대로(aside 가 같은 이름으로 쏨). 패널 안에서 확인이 필요하면 `MoriUI.confirm` (패널 위 모달 = 정상).

폴리시 규칙: 패널의 **주 동작(저장 · 변경 저장)은 바닥 줄 `primary`**, 옆 [닫기]는 `ghost`. 구획 안 보조 동작(노트 추가 등)은 그 구획 끝 오른쪽 정렬 보통 단추 — 본문에 `primary` 를 두지 않는다.
패널 표의 날짜 · 시각 칸은 `MoriUI.fmtTimeCell(v)`(날짜 nowrap + 아래 흐린 줄 시각), 이름 · 버전처럼 짧은 값은 `cls: 'nowrap'` — 좁은 패널에서 글자 단위로 쪼개지지 않게.
패널 위 모달이 뜨면 패널에도 딤 한 겹(`html:has(dialog:modal) .ui-panel.is-open::after`). 탭 패널 · tabindex=-1 구획에는 초점 링을 그리지 않는다(tokens.css).

### A-2. 독 막대 — `MoriUI.dock`

오른쪽 가운데 고정(패널이 열리면 패널 왼쪽에 붙음), 900px 이하는 오른쪽 아래 가로 막대(하단 탭 바 위). **그 탭에 단추가 하나 이상일 때만** 보이고, 본문은 `padding-right`(`--dock-gutter`) 로 비켜난다 — **상단 바는 비켜나지 않고 화면 오른쪽 끝까지**, 독은 화면 오른쪽 모서리에 붙은 탭(폴리시).
순서: 이 탭의 독 패널 → 구분선 → 자리(slot) → 도움말. 탭 전환 때 shell.js 가 `render()` 를 부른다(직접 부를 일은 거의 없음).

```js
// NLQ 자리 — FAB 대신 (대시보드 작업용). tabs 를 주면 그 탭에서만, panel 을 주면 그 패널이 열려 있을 때 aria-pressed
MoriUI.dock.setSlot('nlq', { labelKey: 'ui.nlq', icon: 'action_search', order: 90, onClick: (btn) => openNlq(btn) /*, tabs: ['dashboard'], panel: 'nlq' */ });
MoriUI.dock.removeSlot('nlq');
MoriUI.dock.render(tab?);  MoriUI.dock.currentTab();  MoriUI.dock.element();
```

### A-3. 도움말 서랍 — `MoriUI.help`

탭마다 `<template data-help="assets" data-title="(선택) 제목">…</template>` 를 두면 독에 [도움말]이 생긴다. 템플릿은 복제해 넣고(`data-i18n` 적용),
JS 가 id 로 다시 그리는 살아 있는 요소는 `data-help-move="assets"` 로 표시하면 열 때 옮겼다가 닫으면 제자리로 돌려놓는다. `data-help="*"` 는 모든 탭.

```js
MoriUI.help.open(tab?, opener?);  MoriUI.help.close();  MoriUI.help.toggle();  MoriUI.help.has(tab?);
```

### A-4. 팝오버 메뉴 — `MoriUI.menu(btn, pop, opts)` · 계정 메뉴 · `MoriShell`

- 테마 고르기와 계정 메뉴가 같은 동작: `aria-expanded` · 열면 첫 항목(또는 `aria-checked`)에 초점 · ↑↓ Home End · **Esc 로 닫고 단추로 초점** · 바깥 누름 · 초점 이탈 · 항목을 누르면 닫힘(`.lang-toggle` · `summary` 제외) · 다른 메뉴가 열리면 닫힘. 숨김은 `hidden` 속성.
- 모양은 `.ui-menu` · `.ui-menu-title` · `.ui-menu-item`(min-h `--ctl-h-sm`, 아이콘 16 + 글자 · 체크 `.check`) · `.ui-menu-sep` (tokens.css).
- **계정 단추는 두 앱 같은 마크업**(`templates/_shell.py account_html(app, items, lang_toggle)`): `[아바타][이름][▾]`, 메뉴 머리 = 이름 · 역할 칩 · 부서. 항목은 `menu_item(key, ko, icon=, href=, attrs=)`.
  이름 칸 id 는 그대로 — /ui `#ui_user_badge`, /admin `#admin_user_badge`. 채우기:

```js
MoriShell.setAccount({ username: me.username, role: me.role, displayName: me.display_name, department: me.department });  // 역할 글자는 shell.role.<role>
MoriShell.closeAccountMenu();   window.toggleAccountMenu();   // 옛 이름도 동작
```

### A-5. 표 → 카드 목록 — `MoriUI.table(…, {mobile: 'cards'})`

600px 이하에서 같은 DOM 을 카드로 바꾼다(CSS 만 — 초점 · 정렬 · 쪽 넘김 · 행 누름 위임이 그대로). 열에 표시를 단다:

```js
MoriUI.table(el, [
  { key: 'host', label: '호스트', primary: true },                       // 굵은 첫 줄 (없으면 첫 열)
  { key: 'title', label: '제목', secondary: true },                       // 둘째 줄 (여러 개 가능)
  { key: 'source', label: '소스', mobile: 'hide' },                       // 카드에서 숨김
  { key: 'score', label: '점수', num: true },                             // 나머지 = '이름 값' 줄
  { key: 'act', label: '', action: true, render: (r) => '<button class="ui-btn sm">처리</button>' },  // 오른쪽 위, 늘 보임 · 빈 머리는 낭독 글자 '동작'
], { rows, mobile: 'cards', emptyIcon: 'inbox', onRowClick: (r) => MoriUI.panel.open('alert', { title: r.title }) });
```

**패널 ↑/↓ · 고른 행 표시 (Phase B 추가)** — `opts.rowKey`(열 이름 | 함수)를 주면 표가 '패널이 보여 주는 행'을 기억한다(키로 — 자동 갱신 · 정렬 · 쪽 넘김에도 같은 행).
행을 누르면(Enter/Space 포함) 그 행에 `aria-current="true"`(바탕 `--gr-primary-10` + 왼쪽 3px 막대)가 붙고, 패널이 닫히면(`mori:panelclose`) 지운다.

```js
const grid = MoriUI.table(el, cols, { rows, rowKey: 'alert_id', onRowClick: (r) => openAlert(r, grid) });
// 여는 쪽: ↑/↓ = 표의 이전/다음 행(쪽 끝이면 다음 쪽으로 넘기고 onRowClick 을 다시 부른다)
MoriUI.panel.open('alert', { title: r.host, onPrev: grid.canStep(-1) ? () => grid.step(-1) : null, onNext: grid.canStep(1) ? () => grid.step(1) : null });
grid.select(row | null);  grid.selectKey(key);  grid.selected();  grid.view();   // view = 지금 정렬 · 거르기 뒤 행
```
고른 행이 거르기에서 빠지면 `step(1)` 은 그 자리에 온 행으로 간다([저장 후 다음] 흐름). /ui 의 `_panelShow(name, {title, grid, guard})`(dashboard.js)가 이 둘을 묶은 예.

### A-6. 작은 부품

| 부품 | 쓰는 법 | 비고 |
|---|---|---|
| 빈 상태 | `MoriUI.empty(text, {icon: 'inbox' \| 'plug' \| 'check' \| 'search'})` · 표는 `emptyIcon` | 수집 전 inbox · 꺼짐 plug · 할 일 없음 check(초록) · 검색 결과 없음 search(기본) |
| 접이 | `<details class="ui-fold"><summary>…</summary>…</details>` (링크 모양) · `<div class="ui-folds"><details class="ui-fold block"><summary>제목<span class="meta">요약</span></summary>…</details></div>` | 셰브런 16px 한 벌. 콘솔 진단 ▸ · `.onb-fold` · '읽는 법' ▶ 을 이것으로 |
| 날짜 범위 | `MoriUI.range({label: '탐지일', from: {id: 'f_from'}, to: {id: 'f_to'}})` → `.ui-range` | '~' 가 줄 끝에 혼자 남지 않음. 툴바 안에서도 같은 높이(`--ctl-h`) |
| 로고 마크 | `<span class="ui-logo-mark sm\|md\|lg" aria-hidden="true">M</span>` | 셸 28 · 오류 쪽 32 · 로그인 44 |
| 버튼 변형 | `.ui-btn.icon`(정사각, 이름은 `aria-label`) · `.ui-btn.subtle`(옅은 링크) | 상단 바 단계: 문서 = subtle · 새로고침 · 테마 = 아이콘 · 계정만 이름 |
| 툴바 건수 | `<span class="count">` 가 비면 자리를 차지하지 않음 | `.ui-toolbar .count:empty` |
| 초점 링 | 따로 쓰지 말 것 — tokens.css 공용 `:focus-visible`(2px `--gr-focus`) | ink 테마는 `--gr-focus` = 안내 파랑 |
| 건너뛰기 | 셸이 넣음 (`<a class="ui-skip" href="#main_content">`) | `<main id="main_content">` 를 지우지 말 것 |

### A-7. 셸이 맡는 것 (페이지에서 하지 말 것)

- 상단 바: 제목 옆 새로고침 아이콘(`#refresh_dashboard`, /admin 은 `data-tab-scope="overview"` — 제목 쪽이라 숨겨도 오른쪽이 밀리지 않음) · 오른쪽 [문서(옅게)][테마 점][계정 ▾].
  화면 단위 동작을 상단 바에 더할 때는 `.top-actions` 안 `.ui-btn` + `data-tab-scope="<탭>"`.
- 하단 탭 바(≤768): `_shell.bottom_nav_html(app)` — LNB 와 같은 순서 · 아이콘. 역할 숨김은 지금처럼 `[data-tab]` / `[data-atab]` 로.
- LNB: 1280px 이하 · 쿠키 없음 → 접힘으로 시작, 접힌 메뉴 이름표(hover · 키보드 초점), 서랍 ✕ · 스크롤 잠금.
