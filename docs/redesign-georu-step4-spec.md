# georu 개편 4단계 구현 명세 — 가이드 · 콘솔 감사 로그 · 조치 · 자산·담당자

> 작성 2026-11-28 · 브랜치 `feature/design-system` · 상위: [redesign-georu-plan.md](redesign-georu-plan.md) "다음 계획" #4, [redesign-georu-pages.md](redesign-georu-pages.md) §2-7 · §3-2 · §3-3 · §3-5 · §6 · §7
> 줄 번호는 **작성 시점 작업 트리** 기준이다. 다른 작업이 동시에 진행 중이라 dashboard.js 는 이미 +13줄 정도 밀렸다. 함수 이름으로 다시 찾을 것.
> 경로 줄임: `js/` = `src/mori_soc/api/static/js/`, `css/` = `…/static/css/`, `tpl/` = `src/mori_soc/api/templates/`, `kit` = `src/mori_soc/api/_ui_kit.py`.
> 기준 패턴: 알림 분류(`dashboard.js` "#redesign-georu 2단계", `tpl/screens/triage.py`)와 인시던트(`"#redesign-georu 3단계"`, `tpl/screens/incidents.py`).

---

## 0. 먼저 알아야 할 것 (네 화면 공통)

### 0-1. 실측해서 찾은 버그 (개편과 같이 고치거나 먼저 고친다)

| # | 화면 | 버그 | 근거 |
|---|---|---|---|
| B1 | 조치 | **`/trivy/vulnerabilities` 는 늘 빈 목록이다.** 라우트가 `trivy_data.get("by_host", [])` 를 읽는데, `build_assets_payload` 는 `trivy.rows` 를 만든다. 데모에는 Critical 2건 · High 2건이 있는데 응답은 `count: 0` 이다. **CSV 링크(`?format=csv&severity=critical`)도 머리줄만 내려온다.** | `routes/sources.py:216` 대 `payloads.py:606-640`. 실측: `/assets` → `trivy.critical=2, high=2`, `/trivy/vulnerabilities?severity=critical` → `{"count":0,"by_host":[]}` |
| B2 | 조치 | `loadAdminVulnActions` 가 `h.vulnerabilities` 와 `v.action.plan_text` 를 읽는다. 실제 필드는 `h.vulns[]` 이고, `plan_text` · `plan_target_date` · `plan_updated_by` · `exception_until` · `exception_reason` 는 취약점 객체에 **평평하게** 들어 있다. B1 을 고쳐도 계획 · 예외 칸은 늘 "미등록"으로 나온다. | `js/console.js:2029-2047` 대 `payloads.py:588-603` |
| B3 | 조치 | 제목은 "Critical / High" 인데 `severity=critical` 만 요청한다. 서버의 severity 거르기는 **호스트 단위**(그 심각도가 1건 이상인 호스트의 취약점을 전부 줌)라서 결과가 섞인다. | `console.js:2025`, `sources.py:220-221` |
| B4 | 조치 | `loadAdminActionPlans` 가 `data.zabbix.by_host` · `fleet.by_host` · `trivy.by_host` 와 `h.plan.{text,target_date}` 를 읽는다. 실제는 `zabbix.hosts[]` · `fleet.hosts[]` · `trivy.rows[]` 이고 필드는 `action_plan` · `action_target_date`(trivy 행만 `action_updated_by` 가 더 있음)이다. **계획이 있어도 표가 늘 비어 있다.** | `console.js:2085-2087` 대 `payloads.py:509-510 · 547-548 · 575-577` |
| B5 | 가이드 | **본문의 코드 블록(```)이 깨진다.** 한 줄 코드 정규식(`` `([^`]+)` ``)이 펜스 정규식보다 먼저 돌아 ```` ``` ```` 를 `` `` `` + `<code>` 로 쪼갠다. 그 결과 `<pre>` 가 0개 나오고, 코드가 아닌 본문까지 `<code>` 로 감싸인다. 실측: zabbix_setup 펜스 8개 → `<pre>` 0개. 표(52줄) · 번호 목록(30) · 인용(24)은 아예 처리하지 않는다. 펜스 안의 `# 주석` · `### …` 줄도 제목으로 바뀐다. | `js/dashboard.js` `renderMarkdownLite`(약 :3156). 본문 통계는 `/guides` 응답에서 셈 |
| B6 | 가이드 | 관리자가 콘솔에서 숨긴 가이드가 그대로 보인다. `guidePrefs = defaultPreferences.guides` 로 **배포 기본값만** 읽고, `/dashboard/preferences` 로 받은 `userPreferences.guides` 는 쓰지 않는다. | `dashboard.js` 약 :3127, `loadPreferences` 약 :915-934 |
| B7 | 자산·담당자 | **XSS 위험.** `onclick="editOwner('${escapeHtml(o.hostname)}')"` 에서 `escapeHtml` 은 `'` 를 `&#39;` 로 바꾸지만, HTML 속성값은 브라우저가 다시 `'` 로 되돌린 뒤 JS 로 실행한다. 그래서 호스트명에 `'` 가 들어 있으면 JS 문자열이 끊긴다. 호스트명은 CSV 가져오기(`/assets/owners/import`)로도 들어온다. | `console.js:1150-1152` |
| B8 | 자산·담당자 | 언어를 바꿔도 목록이 다시 그려지지 않는다. `switchAdminTab('assets')` 가 로더를 부르지 않고, `onLangChange` 는 `switchAdminTab` 만 부른다. | `console.js:1367-1392` |
| B9 | 자산·담당자 | `deleteOwner` 가 응답 코드를 보지 않는다. 404 가 나도 조용히 목록만 다시 그린다. `editScopeTags` 는 `prompt()`, 삭제는 `confirm()` 이다. | `console.js:1186-1199 · 1242-1249` |
| B10 | 감사 로그 | 서버가 최근 **1,000건만** 준다(`limit=1000`). 응답의 `total` 이 더 커도 화면은 알려 주지 않는다. | `routes/audit.py:157-192` |

> B1 은 서버를 한 줄 고치면 된다(§3-6). **화면 작업과 따로 커밋**하길 권한다. `tests/test_api_server.py:451-456` 이 응답 키 `by_host` 를 확인하므로 키 이름은 그대로 둔다.

### 0-2. 콘솔에서 공용 부품을 쓸 때의 함정

- **`css/console.css:46` 의 `input, select, textarea, button { width:100%; padding:10px 12px; … }` 가 공용 부품에도 걸린다.** `.ui-btn` 은 `width:auto` 가 있어서 괜찮다. 하지만 `.ui-pager button` · `.ui-pager select` 에는 width 지정이 없어서 **콘솔에서는 페이지 버튼이 한 줄을 다 차지한다.** `:52-53` 의 `button` · `button:hover` 도 `.ui-pager button` 과 우선순위(0,1,1)가 같은데, console.css 가 나중에 실리므로 hover 색을 덮는다. 다만 `.ui-pager button:hover:not(:disabled)` 가 더 강해서 실제로 보이는 문제는 width 하나다. → §5 CSS ①에서 고친다.
- `console.css:45` 의 `label { font-weight:700 }` 이 툴바 라벨에 걸린다. 겉모습만의 문제라 그대로 둔다.
- **헤드리스 검사가 ui-kit.js 를 싣지 않는다.** `scripts/console_headless_check.py:26-32` 와 `dashboard_headless_check.py` 는 file:// 로 페이지를 열고 console.js(또는 dashboard.js)만 인라인으로 넣는다. 그래서 `/static/js/ui-kit.js` 를 불러오지 못하고 **`window.MoriUI` 가 없는 채로 돈다.** 2·3단계처럼 `if (!window.MoriUI)` 대체 경로를 꼭 두고, 이번 단계에서 두 스크립트가 `ui-kit.js` 도 인라인으로 넣게 고칠 것을 권한다(§6). 그러지 않으면 새 코드 경로는 헤드리스에서 한 번도 실행되지 않는다.
- **표 머리 글자는 `label: tt('키','한국어')` 형태로 쓴다(`labelKey` 를 쓰지 않는다).** `tests/test_i18n_parity.py:59` 의 `_TT` 정규식은 `tt('리터럴','리터럴')` 만 찾는다. `labelKey` 나 템플릿 리터럴 키는 사전에서 빠져도 테스트에 걸리지 않는다. 동적 키(`'admin.dyn.cat.' + c`)는 `tests/test_i18n_keys.py` 에 합성 키 검사를 더한다(§6).
- 콘솔의 `tt(k, f)` 는 `{변수}` 치환을 하지 않는다(console.js:4). 변수가 있는 글자는 `MoriUI.t(key, fb, {host})` 를 쓰거나 `tt(...).replace('{host}', h)` 로 바꾼다.
- 콘솔의 공용 `_pgApply`(console.js:76-108)는 이번 단계가 끝나면 **현황 탭 freshness(:2010) 한 곳에서만** 쓴다. 지우지 말고 "이전/다음"만 `tt('ui.pager.prev','이전')` · `tt('ui.pager.next','다음')` 로 바꾼다(:101-103). 이 키는 사전에 이미 있다.

### 0-3. 상태표(`kit` STATUS)에 더할 것

모두 `kit` 의 `STATUS` 에 넣는다. 그러면 `ui.status.<kind>.<value>` 번역이 대시보드 · 콘솔 사전에 자동으로 들어간다(`i18n.py:3428-3432`). `tests/test_ui_kit.py` 가 톤 · 아이콘 · 영어에 한글 없음을 자동으로 검사한다.

```python
    "remediation": {  # 취약점 조치 상태 — 콘솔 조치 탭 (값은 화면이 계산, §3-3)
        "overdue": ("danger", None, "기한 지남", "Overdue"),
        "no_plan": ("warning", None, "계획 없음", "No plan"),
        "planned": ("info", "status_clock", "조치 예정", "Planned"),
        "exception": ("neutral", None, "예외 승인", "Exception"),
        "exception_expired": ("warning", None, "예외 만료", "Exception expired"),
    },
    "coverage": {  # 인증범위 커버리지 — 콘솔 자산·담당자 (≥90 · ≥60 · 미만 · 대상 없음)
        "good": ("success", None, "충분", "Good"),
        "partial": ("warning", None, "부족", "Partial"),
        "poor": ("danger", None, "미흡", "Poor"),
        "none": ("neutral", None, "대상 없음", "No assets"),
    },
    "auth": {  # 로그인 이벤트 — 콘솔 감사 로그 (audit._LOGIN_ACTIONS + LOGIN_LOCKED)
        "LOGIN": ("success", None, "로그인", "Signed in"),
        "LOGOUT": ("neutral", None, "로그아웃", "Signed out"),
        "LOGIN_FAIL": ("danger", None, "로그인 실패", "Sign-in failed"),
        "LOGIN_LOCKED": ("critical", None, "잠김", "Locked out"),
    },
```

- 이미 있는 kind 중에서 쓰는 것: `severity`(조치 탭 — 소문자 `critical`/`high` 는 ui-kit.js `statusKey` 가 대문자로 찾음), `triage`(감사 로그의 트리아지 `from→to`).
- **상태가 아니라 칩(`MoriUI.chip`)으로 쓰는 것**(계획 문서 "1단계에서 정할 것"): 로그 분류 9종, 자산 분류(category), 중요도 상 · 중 · 하, 범위 태그, 데이터 출처(zabbix · fleet · trivy).
- `test_unified_rules` 를 따른다: 사람이 봐야 하는 것(`no_plan` · `exception_expired`)은 warning, 진행 중(`planned`)은 info.
- 감사 로그의 `LOGIN_LOCKED` 는 서버 `_LOGIN_ACTIONS`(audit.py:17)에 없어서 분류가 `action` 으로 들어온다. 화면은 분류와 상관없이 `auth` 표에 있는 값이면 배지로 그린다. (서버 쪽 집합에 더하는 것은 선택 — 그러면 "로그인" 분류 필터에도 잡힌다.)

---

## 1. 가이드 & 기준 (`tab_guides`, 사용자 대시보드)

### 1-1. 지금 구조

| 무엇 | 위치 |
|---|---|
| 템플릿 | `tpl/screens/guides.py:6-17` `_TAB_GUIDES_HTML` — `#tab_guides` > `#guide_sub_tabs`(:8) + `section.card` > `#guide_content_title`(:11) · `#guide_updated_at`(:12) · `#guide_content_body`(:14) |
| 부트스트랩 | `window.__MORI__.guideLabels`(`tpl/dashboard.py:482`, `_common.py:56-65` `USER_DASHBOARD_GUIDE_LABELS` 8종) · `defaultPreferences.guides` |
| JS | `dashboard.js` (줄은 작업 트리 기준, 밀릴 수 있음): 전역 노출 :69-70 · `switchTab` 안 :143-146 · `onLangChange` :167 · 상태 `currentGuideId` · `guideSubBtns` · `guidePrefs` 약 :3123-3127 · `buildGuideSubTabs` 약 :3129 · `switchGuideTab` 약 :3145 · `renderMarkdownLite` 약 :3156 · `loadGuide` 약 :3172 |
| API | `GET /guides/{id}?lang=ko\|en` → `{id, title, content, title_en, content_en, updated_at}`. `lang=en` 이면 `title_en/content_en` 을 `title/content` 로 바꿔 준다. **단, `updated_at` 이 있으면(관리자가 고친 글) 바꾸지 않는다**(`routes/guides.py:24-37`). 데모 8종은 모두 `updated_at: null` 이다 |
| 설정 | `GET /dashboard/preferences` → `user_dashboard.guides: {<id>: bool}` (콘솔 설정 탭에서 저장) |
| 마크다운 실사용(8종, ko+en) | `###` 86 · `##` 16 · `####` 18 · `- [ ]` 108 · `- ` 60 · 펜스 줄 60(=30블록) · 표 줄 52 · 번호 목록 30 · `> ` 24 · `---` 54 · `**` 108. `# ` 14줄은 **전부 펜스 안의 주석**이다. 링크 문법 `[](…)` 는 없다(맨 URL 만 있음) |

### 1-2. 지울 색 · 인라인 스타일 (hex 20 · style 24)

- `guides.py:8` `style="display:flex;…border-bottom:1px solid #D8DEE4…"` · `:9` `style="padding:0"` · `:10` 머리 flex 인라인 · `:11` h2 인라인 · `:12` `color:#1F2328` · `:14` `color:#1F2328;line-height:1.8;white-space:pre-wrap…`
- `buildGuideSubTabs` 의 `btn.style.cssText = '…color:#1F2328…'`
- `switchGuideTab` 의 `btn.style.borderBottomColor` · `btn.style.color = … '#1F2328'`
- `renderMarkdownLite` 전체(인라인 hex 14 · style 13): `#1A7F37` · `#1F2328` · `#D8DEE4` · `#F6F8FA` · `#9A6700`
- `loadGuide`: `'<span style="color:#1F2328">'` 로딩 · `'<span style="color:#D1242F">'` 오류

### 1-3. 목표 마크업 (`guides.py` 전체 교체)

```html
    <!-- ── Tab: 가이드·기준 ── #redesign-georu 4단계: 왼쪽 목록(.ui-tabs.vertical, 모바일은 가로) + 문서(.ui-prose) -->
    <div class="tab-panel" id="tab_guides">
      <div class="guide-layout">
        <span id="guide_nav_lbl" class="ui-sr-only" data-i18n="dash.guide.nav_aria">가이드 목록</span>
        <div id="guide_sub_tabs" class="ui-tabs vertical" role="tablist" aria-labelledby="guide_nav_lbl" aria-orientation="vertical"></div>
        <section class="card guide-doc" id="guide_panel" role="tabpanel" tabindex="0">
          <header class="guide-doc-head">
            <h2 id="guide_content_title"></h2>
            <span id="guide_updated_at" class="guide-doc-meta"></span>
          </header>
          <div id="guide_notice"></div>
          <article id="guide_content_body" class="ui-prose" aria-live="polite"></article>
        </section>
      </div>
    </div>
```

- id 네 개(`guide_sub_tabs` · `guide_content_title` · `guide_updated_at` · `guide_content_body`)와 `tab_guides` 는 **그대로 둔다**(`tests/test_dashboard_render.py:33-35` 는 `tab_guides` 를 확인한다). 새 id: `guide_nav_lbl` · `guide_panel` · `guide_notice`.
- 탭 버튼 id `guide_tab_<id>` 는 그대로 둔다(JS 만 씀).

### 1-4. JS (dashboard.js "── Guides ──" 블록 교체, 머리에 `// #redesign-georu 4단계` 주석)

```js
    let currentGuideId = null;
    const guideSubBtns = {};
    const guideSubTabsEl = document.getElementById('guide_sub_tabs');
    const _guideCache = {};                 // `${id}:${lang}` → 응답 (탭을 오갈 때 다시 받지 않게)
    function _visibleGuideIds() {           // B6: 관리자가 저장한 값(userPreferences)을 우선
      const prefs = (userPreferences && userPreferences.guides) || defaultPreferences.guides || {};
      return Object.keys(guideLabels).filter((id) => prefs[id] !== false);
    }
    function buildGuideSubTabs() {
      if (!guideSubTabsEl) return;
      const ids = _visibleGuideIds();
      guideSubTabsEl.innerHTML = '';
      Object.keys(guideSubBtns).forEach((k) => delete guideSubBtns[k]);
      if (!ids.length) {                    // 다 숨겨진 경우
        currentGuideId = null;
        document.getElementById('guide_content_title').textContent = '';
        document.getElementById('guide_updated_at').textContent = '';
        document.getElementById('guide_content_body').innerHTML = window.MoriUI
          ? window.MoriUI.empty(tt('dash.guide.none_visible', '표시할 가이드가 없습니다. 관리자 콘솔 › 설정에서 켤 수 있어요.'))
          : escapeHtml(tt('dash.guide.none_visible', '표시할 가이드가 없습니다. 관리자 콘솔 › 설정에서 켤 수 있어요.'));
        return;
      }
      if (!ids.includes(currentGuideId)) currentGuideId = ids[0];   // 숨겨진 가이드를 보고 있었으면 첫 가이드로
      ids.forEach((id) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.id = 'guide_tab_' + id;
        btn.setAttribute('role', 'tab');
        btn.setAttribute('aria-controls', 'guide_panel');
        btn.textContent = tt('dash.dyn.guide.' + id, guideLabels[id]);
        btn.addEventListener('click', () => switchGuideTab(id));
        guideSubTabsEl.appendChild(btn);
        guideSubBtns[id] = btn;
      });
      _syncGuideTabs();
    }
    function _syncGuideTabs() {
      Object.entries(guideSubBtns).forEach(([id, btn]) => {
        const on = id === currentGuideId;
        btn.setAttribute('aria-selected', on ? 'true' : 'false');
        btn.tabIndex = on ? 0 : -1;          // 로빙 tabindex
      });
      const cur = guideSubBtns[currentGuideId];
      if (cur) document.getElementById('guide_panel')?.setAttribute('aria-labelledby', cur.id);
    }
    // 화살표 · Home · End 로 탭 이동 (WAI-ARIA tabs)
    guideSubTabsEl?.addEventListener('keydown', (e) => {
      const ids = Object.keys(guideSubBtns), i = ids.indexOf(currentGuideId);
      const next = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: ids.length - 1 }[e.key];
      if (next === undefined || !ids.length) return;
      e.preventDefault();
      const id = ids[(next + ids.length) % ids.length];
      switchGuideTab(id); guideSubBtns[id].focus();
    });
    function switchGuideTab(guideId) { currentGuideId = guideId; _syncGuideTabs(); loadGuide(guideId); }
```

`loadGuide(guideId)`:
1. 처음 받을 때만 `bodyEl.innerHTML = MoriUI.loading(6)` 를 넣는다(캐시에 있으면 바로 그린다).
2. `fetch('/guides/'+id+'?lang='+lang)` → 캐시에 넣는다.
3. 제목 `titleEl.textContent = g.title || id`.
4. 메타 `updatedEl.innerHTML`: `g.updated_at` 이 있으면 `escapeHtml(tt('dash.dyn.guide_updated_prefix','수정: ') + g.updated_at.slice(0,10))`, 없으면 `MoriUI.chip(tt('dash.guide.default','기본 내용'))`.
5. 안내 `#guide_notice`: `lang==='en' && g.updated_at && !g.title_en` 일 때 `MoriUI.alert('info', tt('dash.guide.en_fallback', '…'))`, 아니면 비운다.
6. 본문 `bodyEl.innerHTML = renderMarkdownLite(g.content || '')`.
7. 실패하면 `MoriUI.errorInto(bodyEl, e.message, () => loadGuide(guideId))`. MoriUI 가 없으면 `escapeHtml` 글자만 넣는다.

- `onLangChange`(:167)는 그대로 둔다. 캐시 키에 lang 이 들어 있으므로 언어를 바꾸면 다시 받는다.
- 코드 블록 [복사] 버튼(선택): `bodyEl` 에 클릭 위임 → `navigator.clipboard.writeText(pre.innerText)`, 글자는 `dash.guide.copy` / `dash.guide.copied`.

### 1-5. `renderMarkdownLite` 다시 쓰기 (B5) — 줄 단위 파서, 인라인 스타일 없음

규칙(입력은 **먼저 줄로 나누고, 출력할 때 조각마다 escape** 한다. 사용자 HTML 은 통과시키지 않는다):

| 입력 | 출력 |
|---|---|
| ```` ```lang ```` … ```` ``` ```` (먼저 처리, 안쪽은 다른 규칙을 적용하지 않음) | `<pre class="ui-code"><code data-lang="lang">escape(안쪽)</code></pre>` |
| `# ` · `## ` | `<h2>`(문서 제목이 이미 h2 이므로 `#` 도 h2) |
| `### ` / `#### ` | `<h3>` / `<h4>` |
| `\|…\|` 다음 줄이 `\|---\|` 꼴 | `<div class="ui-table-wrap"><table class="ui-table"><thead>…</thead><tbody>…</tbody></table></div>` (칸은 인라인 규칙 적용) |
| `> ` (이어진 줄은 합침) | `<blockquote>` |
| `- [ ] ` / `- [x] ` | `<ul class="tasks"><li data-done="0\|1">` + `MoriUI.icon('status_neutral'\|'status_success')` + 스크린리더 글자(`dash.guide.task_todo` / `task_done`) + 본문 |
| `- ` / `* ` | `<ul><li>` |
| `1. ` | `<ol><li>` |
| `---` | `<hr>` |
| 빈 줄 | 문단 · 목록을 닫음 |
| 그 밖 | `<p>` (이어진 줄은 `<br>` 로 이음) |
| 인라인 | 순서: ① `` `코드` `` 를 자리표시로 빼 둠 ② escape ③ `**굵게**` → `<strong>` ④ 맨 URL `https?://[^\s<)]+` → `<a href rel="noopener" target="_blank">` ⑤ 코드 되돌림 `<code>` |

- 목록 들여쓰기(2칸 이상)는 한 단계 중첩만 지원한다(본문의 들여쓴 줄은 모두 펜스 안에 있다).
- 함수 이름 `renderMarkdownLite` 는 유지한다. 콘솔 설정 탭의 가이드 미리보기(7단계)에서도 쓸 수 있게 순수 함수로 둔다.

### 1-6. 상태값

없다. "기본 내용"은 칩으로, 할 일 체크는 아이콘 + 글자로 보인다(상태색을 쓰지 않음).

### 1-7. i18n (`_DASHBOARD_I18N`)

| 키 | ko | en |
|---|---|---|
| `dash.guide.nav_aria` | 가이드 목록 | Guide list |
| `dash.guide.default` | 기본 내용 | Default content |
| `dash.guide.none_visible` | 표시할 가이드가 없습니다. 관리자 콘솔 › 설정에서 켤 수 있어요. | No guides to show. An admin can turn them on in Console › Settings. |
| `dash.guide.en_fallback` | 관리자가 고친 가이드라 영어판이 없어 한국어로 보여요. | This guide was edited by an admin and has no English version, so it is shown in Korean. |
| `dash.guide.task_todo` | 할 일 | To do |
| `dash.guide.task_done` | 완료 | Done |
| `dash.guide.copy` (선택) | 복사 | Copy |
| `dash.guide.copied` (선택) | 복사됨 | Copied |

그대로 다시 쓰는 키: `dash.dyn.guide.<id>` 8개, `dash.dyn.guide_updated_prefix`. 쓰지 않게 되는 키: `dash.dyn.default_content`(다른 곳에서 쓰는지 grep 한 뒤 지움 — 작성 시점에는 가이드에서만 씀), `dash.dyn.loading` 은 다른 화면도 쓰므로 둔다.

### 1-8. CSS

- components.css: `.ui-tabs` · `.ui-prose` · `.ui-code` · `.ui-sr-only`(§5).
- dashboard.css(가이드 전용):
```css
    .guide-layout { display: grid; gap: 20px; }
    @media (min-width: 900px) { .guide-layout { grid-template-columns: 240px minmax(0, 1fr); align-items: start; } }
    .guide-doc { padding: 20px 24px 24px; max-width: 860px; }
    .guide-doc-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
    .guide-doc-head h2 { margin: 0; font-size: 18px; }
    .guide-doc-meta { font-size: 12px; color: var(--gr-muted); }
```

### 1-9. 위험

- 마크다운 파서를 새로 쓰므로 XSS 회귀가 생길 수 있다 → 단위 검사(§6 G1)에 `<script>` · `"` · `'` · 펜스 안의 HTML 을 넣는다.
- 관리자가 고친 가이드(`PUT /guides/{id}`)는 문법이 제각각일 수 있다. 파서는 모르는 줄을 문단으로 떨어뜨려야 하고, 예외를 던지면 안 된다.
- 언어를 바꿀 때 캐시 키에서 lang 을 빼먹으면 다른 언어 본문이 남는다.

---

## 2. 감사 로그 (`atab_logs`, 콘솔)

### 2-1. 지금 구조

| 무엇 | 위치 |
|---|---|
| 템플릿 | `tpl/console_tabs.py:317-347` — 제목 `admin.h.unified_log` · 부제 · 필터 줄(:324-340: `#ulog_q` · `#ulog_category`(9종 + 전체) · `#ulog_from` · `#ulog_to` · `#ulog_search_btn` · `#ulog_reload`) · `#ulog_list` · `#ulog_status` |
| JS | `console.js:1581-1645`: `ULOG_CAT`(:1586, 분류 → [키, 한국어, 색]) · `loadUnifiedLog`(:1597) · 이벤트 :1642-1645(새로고침 · 검색 · 분류 change · Enter). 탭 전환 `switchAdminTab`(:1376) |
| API | `GET /admin/logs?q&category&date_from&date_to&limit=1000` (admin · security · auditor, 그 밖은 403) → `{logs:[{ts, actor, category, action, target, detail, source}], total, categories:[9]}`, 최신순. 데모: 24건, 대부분 `login/LOGIN` · `action/TAB_SWITCH` |
| 값 | category: login · action · asset · vuln · triage · incident · evidence · account · control_evidence. action 예: `LOGIN` · `LOGOUT` · `LOGIN_FAIL` · `LOGIN_LOCKED` · `TAB_SWITCH` · `INTERPRET` · `QUERY` · `SIGNUP_APPROVE` · `USER_TAB_PERM_SET/RESET` · 트리아지 `pending→reviewing` · 인시던트 `created` · `status_changed` · `analyst_changed` · `handler_changed` · `note` · 자산 `변경` · 계정 `승인 <kind>` · 통제 `증적 <source>` (**마지막 셋은 서버가 만드는 한국어**, audit.py:110 · :146 · :153) |

### 2-2. 지울 색 · 인라인 (hex 13 · style 21)

- 템플릿 :324 `style="width:220px"` · :337-338 `style="width:150px"` ×2 · :339-340 `style="padding:6px 14px"` ×2 · 필터 줄 `style="display:flex…"`(:323)
- `ULOG_CAT` 의 색 칸(`#9A6700` · `#D1242F` · `#1A7F37` · `var(--gr-primary)`) — 분류는 상태가 아니므로 색을 없앤다
- `loadUnifiedLog` 의 `<table style>` · `<tr style="background:#F6F8FA">` · `<th style>` ×6 · `<td style>` ×6(`#1F2328` · `#9A6700` · `#D8DEE4`)

### 2-3. 목표 마크업 (`_ATAB_LOGS_HTML` 교체)

```html
    <div class="atab-panel" id="atab_logs">
      <div class="stack">
        <section class="card">
          <h2 data-i18n="admin.h.unified_log">통합 이력 로그</h2>
          <div class="subtext" data-i18n="admin.s.sub.unified_log">…</div>
          <div class="ui-toolbar">
            <label class="search grow"><span id="ulog_search_icon" aria-hidden="true"></span>
              <span class="ui-sr-only" data-i18n="ui.search">검색</span>
              <input id="ulog_q" type="search" placeholder="행위자·대상·내용 검색" data-i18n-placeholder="admin.s.ph.ulog_q" /></label>
            <label for="ulog_category" class="ui-sr-only" data-i18n="admin.dyn.col.category">분류</label>
            <select id="ulog_category"> …옵션 10개 그대로… </select>
            <label for="ulog_from" class="tb-lbl" data-i18n="admin.s.ph.ulog_from">시작일</label>
            <input id="ulog_from" type="date" />
            <label for="ulog_to" class="tb-lbl" data-i18n="admin.s.ph.ulog_to">종료일</label>
            <input id="ulog_to" type="date" />
            <button id="ulog_search_btn" type="button" class="ui-btn" data-i18n="admin.s.btn.search">검색</button>
            <button id="ulog_reload" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.refresh">새로고침</button>
            <span class="count" id="ulog_status" aria-live="polite"></span>
          </div>
          <div id="ulog_notice"></div>
          <div id="ulog_list"></div>
        </section>
      </div>
    </div>
```

- id `ulog_q` · `ulog_category` · `ulog_from` · `ulog_to` · `ulog_search_btn` · `ulog_reload` · `ulog_list` · `ulog_status` 는 그대로 둔다. `ulog_status` 는 툴바의 `.count` 로 옮긴다. 새 id: `ulog_search_icon` · `ulog_notice`.
- `.inp-sm` · `.secondary` 클래스를 뗀다. `.tb-lbl` 은 §5 의 `.ui-toolbar .tb-lbl`(12.5px · `--gr-body`)이다. 인시던트 툴바의 `style="font-size:12.5px;color:var(--gr-body)"` 인라인도 이 클래스로 바꿀 수 있다.

### 2-4. JS (`console.js` 통합 이력 블록 교체)

```js
    // #redesign-georu 4단계 — 공용 표 + 분류 칩(색 없음) + 로그인 배지 + 행 상세 모달.
    const ULOG_CAT = {   // 분류 → [i18n 키, 한국어]  (색 칸 삭제)
      login: ['admin.dyn.cat.login', '로그인'], action: ['admin.dyn.cat.action', '행동'], asset: ['admin.dyn.cat.asset', '자산'],
      vuln: ['admin.dyn.cat.vuln', '취약점'], triage: ['admin.dyn.cat.triage', '트리아지'], incident: ['admin.dyn.cat.incident', '인시던트'],
      evidence: ['admin.dyn.cat.evidence', '증적'], account: ['admin.dyn.cat.account', '계정'], control_evidence: ['admin.dyn.cat.control_evidence', '통제증적'],
    };
    const _ulogCat = (c) => { const m = ULOG_CAT[c]; return m ? tt(m[0], m[1]) : (c || '-'); };
    // 서버가 한국어로 만드는 action 앞머리 → 키 (audit.py:110 · :146 · :153)
    const _ULOG_ACT_PREFIX = [['변경', 'changed'], ['승인 ', 'approved'], ['증적 ', 'evidence']];
    function _ulogActionHtml(l) {
      const U = window.MoriUI, a = l.action || '';
      const AUTH = ((window.MORI_UI || {}).status || {}).auth || {};     // 상태표에 있는 로그인 이벤트만 배지로
      if (U && AUTH[a]) return U.statusBadge('auth', a, { small: true });
      const tri = l.category === 'triage' && a.split('→');               // 'pending→reviewing'
      if (U && tri && tri.length === 2) return U.statusBadge('triage', tri[0] || 'pending', { small: true }) + ' → ' + U.statusBadge('triage', tri[1], { small: true });
      for (const [p, k] of _ULOG_ACT_PREFIX) if (a.startsWith(p)) return escapeHtml(tt('admin.log.act.' + k, p.trim()) + (a.slice(p.length) ? ' ' + a.slice(p.length) : ''));
      const label = tt('admin.log.act.' + a, '');                       // 아는 코드면 번역, 모르면 코드 그대로
      return label ? escapeHtml(label) : `<span class="mono">${escapeHtml(a || '-')}</span>`;
    }
    let _ulogGrid = null, _ulogRows = [];
    function _ulogColumns() {
      const U = window.MoriUI;
      return [
        { key: 'ts', label: tt('admin.dyn.col.time', '시각'), sortable: true, cls: 'muted nowrap', render: (l) => escapeHtml(formatTime(l.ts)) },
        { key: 'category', label: tt('admin.dyn.col.category', '분류'), sortable: true, value: (l) => _ulogCat(l.category), render: (l) => U.chip(_ulogCat(l.category)) },
        { key: 'actor', label: tt('admin.dyn.col.actor', '행위자'), sortable: true },
        { key: 'action', label: tt('admin.dyn.col.action', '액션'), render: _ulogActionHtml },
        { key: 'target', label: tt('admin.dyn.col.target', '대상'), render: (l) => `<span class="clip" title="${escapeHtml(l.target || '')}">${escapeHtml(l.target || '-')}</span>` },
        { key: 'detail', label: tt('admin.dyn.col.detail', '상세'), render: (l) => `<span class="clip" title="${escapeHtml(l.detail || '')}">${escapeHtml(l.detail || '-')}</span>` },
      ];
    }
    function _openUlogDetail(l) {
      const U = window.MoriUI, row = (k, v) => `<dt>${escapeHtml(k)}</dt><dd>${v}</dd>`;
      U.modal({ title: tt('admin.log.detail_title', '이력 상세'), body: '<dl class="ui-desc">'
        + row(tt('admin.dyn.col.time', '시각'), escapeHtml(formatTime(l.ts)))
        + row(tt('admin.dyn.col.category', '분류'), U.chip(_ulogCat(l.category)))
        + row(tt('admin.dyn.col.actor', '행위자'), escapeHtml(l.actor || '-'))
        + row(tt('admin.dyn.col.action', '액션'), _ulogActionHtml(l))
        + row(tt('admin.dyn.col.target', '대상'), `<span class="mono">${escapeHtml(l.target || '-')}</span>`)
        + row(tt('admin.dyn.col.detail', '상세'), `<span style="white-space:pre-wrap">${escapeHtml(l.detail || '-')}</span>`)
        + row(tt('admin.dyn.col.source', '출처'), escapeHtml(l.source || '-')) + '</dl>' });
    }
```

> `_openUlogDetail` 의 `white-space:pre-wrap` 인라인 하나는 `.ui-desc dd.pre` 클래스로 바꿔도 된다(§5 ⑨).

`loadUnifiedLog()` 순서:
1. `#ulog_search_icon` 이 비어 있으면 `MoriUI.icon('action_search')` 를 넣는다.
2. 처음이면 `ulogListEl.innerHTML = MoriUI.loading(5)`.
3. 파라미터는 지금과 같다(q · category · date_from · date_to).
4. `!res.ok` 이면: 403 → `MoriUI.alert('warning', tt('admin.log.forbidden','통합 로그는 admin · security · auditor 만 볼 수 있어요'))`, 그 밖은 `MoriUI.errorInto(ulogListEl, 'HTTP '+status, loadUnifiedLog)`. 그리고 `_ulogGrid = null`.
5. 성공: `_ulogRows = data.logs || []`. `_ulogGrid` 이 없으면 `MoriUI.table(ulogListEl, _ulogColumns(), { rows, empty: tt('admin.dyn.none_log','이력 없음'), caption: tt('admin.h.unified_log','통합 이력 로그'), onRowClick: _openUlogDetail })`, 있으면 `setRows(rows, false)`.
6. `#ulog_status` = `` `${tt('admin.dyn.col.total','총')} ${data.total}${tt('admin.dyn.count_suffix','건')}` ``(지금 글자 그대로).
7. B10: `data.total > _ulogRows.length` 이면 `#ulog_notice` = `MoriUI.alert('info', tt('admin.log.truncated','최근 {shown}건만 보여요 (전체 {total}건). 기간 · 검색어로 좁혀 보세요.').replace('{shown}', n).replace('{total}', total))`, 아니면 비운다.
8. `MoriUI` 가 없으면(헤드리스) `ulogListEl.textContent = …건수` 만 넣고 끝낸다.

- 언어 전환: `switchAdminTab('logs')` 가 이미 다시 받는다. 열 이름을 새 언어로 그리려면 `loadUnifiedLog` 시작에서 `_ulogGrid = null` 로 둔다(서버 왕복 1번 — 로그는 작아서 괜찮다).
- 이벤트 바인딩(:1642-1645)은 그대로 둔다. 날짜 input 에 `change` → `loadUnifiedLog` 를 더해도 된다(선택).
- 무결성 배지(`/admin/audit-log/verify`)는 **이번 단계에서 넣지 않는다.** 데모가 `{"ok":false,"broken_at":1,"source":"db"}` 를 돌려주므로, 넣으면 처음 보는 화면에 "변조 의심"이 뜬다. 원인을 따로 확인한 뒤 결정한다(§7 R6).

### 2-5. i18n (`_ADMIN_I18N`)

| 키 | ko | en |
|---|---|---|
| `admin.log.detail_title` | 이력 상세 | Log entry |
| `admin.log.truncated` | 최근 {shown}건만 보여요 (전체 {total}건). 기간 · 검색어로 좁혀 보세요. | Showing the latest {shown} of {total}. Narrow it down by date or search. |
| `admin.log.forbidden` | 통합 로그는 admin · security · auditor 만 볼 수 있어요 | Only admin, security and auditor can view the unified log |
| `admin.log.act.changed` | 변경 | Changed |
| `admin.log.act.approved` | 승인 | Approved |
| `admin.log.act.evidence` | 증적 | Evidence |
| `admin.log.act.TAB_SWITCH` | 탭 이동 | Tab switch |
| `admin.log.act.INTERPRET` | 자연어 해석 | NL interpret |
| `admin.log.act.QUERY` | 질의 실행 | Query run |
| `admin.log.act.SIGNUP_APPROVE` | 가입 승인 | Sign-up approved |
| `admin.log.act.USER_TAB_PERM_SET` | 사용자 탭 권한 변경 | User tab access set |
| `admin.log.act.USER_TAB_PERM_RESET` | 사용자 탭 권한 초기화 | User tab access reset |
| `admin.log.act.created` | 생성 | Created |
| `admin.log.act.status_changed` | 상태 변경 | Status changed |
| `admin.log.act.analyst_changed` | 담당자 변경 | Analyst changed |
| `admin.log.act.handler_changed` | 조치자 변경 | Handler changed |
| `admin.log.act.note` | 노트 | Note |

로그인 4종은 `ui.status.auth.*`(§0-3)가 맡는다. 다시 쓰는 키: `admin.dyn.cat.*` 9 · `admin.dyn.col.{time,category,actor,action,target,detail,source,total}` · `admin.dyn.count_suffix` · `admin.dyn.none_log` · `admin.s.ph.ulog_*` · `admin.s.opt.*cat*`.

> `tt('admin.log.act.' + a, '')` 는 폴백이 빈 글자라서 `_TT` 정규식 검사에 걸리지 않는다 → §6 의 합성 키 검사로 막는다.

### 2-6. 위험

- 이벤트를 1,000건까지 모두 한 번에 받아 클라이언트에서 정렬 · 쪽 나눔을 한다. 지금과 같은 방식이라 성능 변화는 없다.
- `detail` 에 사용자 입력(인시던트 노트 등)이 들어 있다 → 반드시 escape 한다(위 코드는 모두 escape 함).
- 행을 누르면 모달이 열린다. 글자를 드래그해 복사하려는 사용자와 부딪힐 수 있다 → 상세 모달에서 복사할 수 있으므로 받아들인다.

---

## 3. 조치 (`atab_remediation`, 콘솔)

### 3-1. 지금 구조

| 무엇 | 위치 |
|---|---|
| 템플릿 | `console_tabs.py:60-83` — 카드 1: 제목 `admin.h.trivy_remediation` · 부제 `data-i18n-html="admin.s.sub.trivy"`(링크 `/ui#assets`, **i18n 값 안에 `style="color:var(--gr-primary)"`** — i18n.py:2821 · :3292) · `.actions`(`#admin_reload_vulns` · Critical CSV `<a>`) · `#admin_vuln_actions`. 카드 2: `admin.h.action_plans` · `#admin_action_plans` |
| JS | `console.js:2019-2061` `loadAdminVulnActions` · `:2062-2104` `loadAdminActionPlans` · 탭 전환 :1377 |
| API (지금) | `/trivy/vulnerabilities?severity=critical` (B1 때문에 늘 빔) · `/assets` (B4 때문에 늘 빔) |
| API (목표) | **`GET /assets` 한 번**으로 두 표를 같이 채운다. `trivy.rows[] = {host_id, hostname, critical, high, medium, low, info, total, latest_cve, action_plan, action_target_date, action_updated_by, exception_until, vulns:[{vuln_id, cve, severity, package_name, installed_version, fixed_version, detected_at, plan_text, plan_target_date, plan_updated_by, exception_until, exception_reason, exception_updated_by, action_updated_at}], vuln_plans_count, vuln_exceptions_count}` · `trivy.{total_vulns, critical, high, affected_hosts}` · `zabbix.hosts[]` · `fleet.hosts[]` 의 `{host_id, hostname, status, owner, team, action_plan, action_target_date}` |
| 데모 | trivy 5호스트 6건: critical 2(openssh-server@web-server-01 · runc@app-server-01) · high 2(glibc · postgresql) · medium 2. 계획 · 예외 0건 |
| 권한 | 콘솔 탭은 admin · security(`_ADMIN_TAB_BY_ROLE`, console.js:2110) |

### 3-2. 지울 색 · 인라인 (hex 13 · style 17)

- 템플릿 :67(subtext `<a style>`, i18n 두 값도 같이) · :71 `.actions style` · :73 `<a … style="display:inline-flex…">`
- `loadAdminVulnActions`: `#1F2328` ×5 · 심각도 `color:${…'#D1242F':'#9A6700'}` · 예외 `#9A6700` · `font-family:ui-monospace` · `font-size` 인라인
- `loadAdminActionPlans`: `color:#9A6700` (목표일) · `#1F2328` ×2

### 3-3. 조치 상태 계산 (`remediation` kind)

```js
    const _todayStr = () => { const d = new Date(), p = (n) => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };
    function _remState(v, today) {          // v = 취약점 1건 (평평한 필드)
      const exc = (v.exception_until || '').slice(0, 10), due = (v.plan_target_date || '').slice(0, 10);
      if (exc) return exc >= today ? 'exception' : 'exception_expired';
      if (v.plan_text) return due && due < today ? 'overdue' : 'planned';
      return 'no_plan';
    }
```
날짜는 `YYYY-MM-DD` 문자열로 비교한다(입력이 `<input type=date>` 값). 정렬 순서: overdue 0 · no_plan 1 · exception_expired 2 · planned 3 · exception 4.

### 3-4. 목표 마크업 (`_ATAB_REMEDIATION_HTML` 교체)

```html
    <div class="atab-panel" id="atab_remediation">
      <div class="stack">
        <section class="card">
          <h2 data-i18n="admin.h.trivy_remediation">Trivy 취약점 조치 상태</h2>
          <div class="subtext" data-i18n-html="admin.s.sub.trivy">Critical / High 취약점과 … <a href="/ui#assets">…</a> …</div>
          <div class="ui-kpis" id="admin_rem_kpis" style="margin-bottom:14px"></div>
          <div class="ui-toolbar">
            <label class="search grow"><span id="rem_search_icon" aria-hidden="true"></span>
              <span class="ui-sr-only" data-i18n="ui.search">검색</span>
              <input id="rem_search" type="search" placeholder="호스트 · CVE · 패키지 검색" data-i18n-placeholder="admin.rem.search_ph" /></label>
            <label for="rem_sev" class="ui-sr-only" data-i18n="admin.dyn.col.severity">심각도</label>
            <select id="rem_sev">
              <option value="both" data-i18n="admin.rem.sev.both">치명 + 높음</option>
              <option value="critical" data-i18n="admin.rem.sev.critical">치명만</option>
              <option value="high" data-i18n="admin.rem.sev.high">높음만</option>
            </select>
            <span class="count" id="rem_count" aria-live="polite"></span>
            <button id="admin_reload_vulns" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.refresh">새로고침</button>
            <a href="/trivy/vulnerabilities?format=csv&amp;severity=critical" class="ui-btn" id="rem_csv" data-i18n="admin.s.btn.critical_csv">Critical CSV</a>
          </div>
          <div id="admin_vuln_actions"></div>
        </section>
        <section class="card">
          <h2 data-i18n="admin.h.action_plans">호스트별 조치 계획</h2>
          <div class="subtext" data-i18n="admin.s.sub.action_plans">…</div>
          <div id="admin_action_plans"></div>
        </section>
      </div>
    </div>
```
- id `admin_vuln_actions` · `admin_action_plans` · `admin_reload_vulns` 는 그대로 둔다. 새 id: `admin_rem_kpis` · `rem_search_icon` · `rem_search` · `rem_sev` · `rem_count` · `rem_csv`.
- `.ui-kpis` 의 `style="margin-bottom:14px"` 는 2·3단계도 같은 인라인을 쓴다. 통일하려면 `.ui-kpis + .ui-toolbar { margin-top:14px }` 로 바꿀 수 있다(선택).
- CSV 링크는 B1 을 고치기 전에는 빈 파일이 내려온다. B1 을 먼저 고치지 않으면 링크를 숨긴다.

### 3-5. JS (두 로더를 하나로)

```js
    // #redesign-georu 4단계 — /assets 한 번 → 취약점 조치 표 + 호스트별 계획 표 (B1~B4 해결)
    let _remVulns = [], _remPlans = [], _remVulnGrid = null, _remPlanGrid = null, _remFilter = '';
    async function loadAdminRemediation() {
      const el = document.getElementById('admin_vuln_actions'), pl = document.getElementById('admin_action_plans');
      if (!el || !pl) return;
      const U = window.MoriUI;
      if (!U) { el.textContent = tt('admin.dyn.loading', '로딩 중…'); return; }   // 헤드리스 대체 경로
      _remVulnGrid = _remPlanGrid = null;
      el.innerHTML = U.loading(4); pl.innerHTML = U.loading(2);
      try {
        const res = await fetch('/assets');
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const d = await res.json(), today = _todayStr();
        _remVulns = [];
        ((d.trivy || {}).rows || []).forEach((h) => (h.vulns || []).forEach((v) => {
          if (v.severity === 'critical' || v.severity === 'high') _remVulns.push({ ...v, hostname: h.hostname || h.host_id, _state: _remState(v, today) });
        }));
        const seen = new Set();
        _remPlans = [];
        [['zabbix', (d.zabbix || {}).hosts], ['fleet', (d.fleet || {}).hosts], ['trivy', (d.trivy || {}).rows]].forEach(([src, arr]) => (arr || []).forEach((h) => {
          const k = h.host_id || h.hostname;
          if (!(h.action_plan || h.action_target_date) || seen.has(k)) return;
          seen.add(k);
          const due = (h.action_target_date || '').slice(0, 10);
          _remPlans.push({ hostname: h.hostname || h.host_id, source: src, text: h.action_plan || '', due, by: h.action_updated_by || '', overdue: !!due && due < today });
        }));
        _renderRemKpis(); _renderRemVulns(); _renderRemPlans();
      } catch (e) { U.errorInto(el, e.message, loadAdminRemediation); pl.innerHTML = ''; }
    }
    // 호환: 다른 곳에서 부를 수 있게 이름은 남긴다
    const loadAdminVulnActions = loadAdminRemediation;
    function loadAdminActionPlans() {}      // loadAdminRemediation 이 함께 그림
```
> `function loadAdminVulnActions` · `function loadAdminActionPlans` 를 검사하는 테스트는 없다(grep 확인). 그래서 이름을 남기지 않고 `switchAdminTab`(:1377)을 `loadAdminRemediation()` 하나로 바꾸는 편이 더 깔끔하다. **권장: 별칭 없이 교체.**

KPI(`_renderRemKpis`, 눌러서 거르기 — 트리아지 KPI 패턴과 같음, `aria-pressed`):
```js
      const n = (f) => _remVulns.filter(f).length;
      U.kpi({ label: tt('admin.rem.kpi.critical','치명'), value: n((v) => v.severity === 'critical'), tone: 'danger', icon: 'status_error', attrs: 'data-rf="critical" aria-pressed=…' })
      U.kpi({ label: tt('admin.rem.kpi.high','높음'), value: n((v) => v.severity === 'high'), tone: 'warning', attrs: 'data-rf="high" …' })
      U.kpi({ label: tt('admin.rem.kpi.no_plan','계획 없음'), value: n((v) => v._state === 'no_plan' || v._state === 'overdue'), tone: 'warning', icon: 'status_warning', attrs: 'data-rf="todo" …' })
      U.kpi({ label: tt('admin.rem.kpi.exception','예외 적용'), value: n((v) => v._state === 'exception'), tone: '', icon: 'status_neutral', attrs: 'data-rf="exception" …' })
```
`_remFilter` 는 '', critical, high, todo, exception 중 하나다. `#rem_sev` select 와 KPI 의 critical/high 거르기가 겹친다 → **select 는 빼고 KPI 거르기만 두는 것을 권한다**(인시던트 · 트리아지와 같은 방식). select 를 두려면 KPI 는 상태(todo/exception)만 맡게 한다. 둘 중 하나로 결정해 사용자 컨펌을 받는다.

취약점 표 열:
```js
      { key: 'hostname', label: tt('admin.dyn.col.host','호스트'), sortable: true, render: (v) => `<strong>${escapeHtml(v.hostname || '-')}</strong>` },
      { key: 'cve', label: 'CVE', sortable: true, cls: 'mono', value: (v) => v.cve || v.vuln_id, render: (v) => escapeHtml(v.cve || v.vuln_id || '-') },
      { key: 'package_name', label: tt('admin.dyn.col.package','패키지'), sortable: true,
        render: (v) => escapeHtml(v.package_name || '-') + (v.installed_version ? `<span class="sub mono">${escapeHtml(v.installed_version)}${v.fixed_version ? ' → ' + escapeHtml(v.fixed_version) : ''}</span>` : '') },
      { key: 'severity', label: tt('admin.dyn.col.severity','심각도'), sortable: true, value: (v) => (v.severity === 'critical' ? 0 : 1),
        render: (v) => U.statusBadge('severity', v.severity, { small: true }) },
      { key: '_state', label: tt('admin.dyn.col.status','상태'), sortable: true, value: (v) => _REM_ORDER[v._state],
        render: (v) => U.statusBadge('remediation', v._state, { small: true }) },
      { key: 'plan_text', label: tt('admin.dyn.col.action_plan','조치 계획'),
        render: (v) => v.plan_text ? `<span class="clip" title="${escapeHtml(v.plan_text)}">${escapeHtml(v.plan_text)}</span><span class="sub">${escapeHtml(tt('admin.dyn.due_prefix','기한 '))}${escapeHtml(v.plan_target_date || '-')} · ${escapeHtml(v.plan_updated_by || '-')}</span>` : '<span class="muted">-</span>' },
      { key: 'exception_until', label: tt('admin.dyn.col.exception','예외'), sortable: true,
        render: (v) => v.exception_until ? `~${escapeHtml(v.exception_until)}<span class="sub clip" title="${escapeHtml(v.exception_reason || '')}">${escapeHtml(v.exception_reason || '')}</span>` : '<span class="muted">-</span>' },
```
- 빈 상태: 전체가 0건이면 `tt('admin.rem.none','치명 · 높음 취약점이 없어요')`, 거르기 결과만 0건이면 `tt('admin.rem.no_match','조건에 맞는 취약점이 없어요')`.
- 150건 자르기(`slice(0,150)` + "건 더" 행)는 **없앤다**. 공용 표가 쪽을 나눈다.
- 기본 정렬은 `_state` 순서 → 심각도. 그래서 할 일이 맨 위에 온다. 표는 정렬 상태를 열 단위로만 갖고 있으므로, `rows` 를 넘기기 전에 미리 정렬해 둔다.
- `#rem_count` = 거르는 중일 때만 `${rows.length} / ${_remVulns.length}`.
- 행 클릭은 없다(편집은 /ui 자산 탭에서 함. 부제의 링크가 안내함).

계획 표 열:
```js
      { key: 'hostname', label: tt('admin.dyn.col.host','호스트'), sortable: true, render: (r) => `<strong>${escapeHtml(r.hostname)}</strong>` },
      { key: 'source', label: tt('admin.dyn.col.source','출처'), render: (r) => U.chip(r.source) },
      { key: 'due', label: tt('admin.dyn.col.target_date','목표일'), sortable: true,
        render: (r) => escapeHtml(r.due || '-') + (r.overdue ? ' ' + U.statusBadge('remediation', 'overdue', { small: true }) : '') },
      { key: 'text', label: tt('admin.dyn.col.plan_content','계획 내용'), render: (r) => `<span class="clip wide" title="${escapeHtml(r.text)}">${escapeHtml(r.text || '-')}</span>` },
      { key: 'by', label: tt('admin.dyn.col.changed_by','변경자'), render: (r) => escapeHtml(r.by || '-') },
```
- 빈 상태: `tt('admin.dyn.none_action_plans','등록된 조치 계획 없음')`(데모는 0건이라 이것이 보임).
- `updated_at` 은 `/assets` 에 없다. 지금 보이는 "업데이트 시각"은 원래 늘 비어 있었으므로 열을 뺀다. 필요하면 `payloads.py:509 · 547` 에 `action_updated_at` · `action_updated_by` 를 더한다(선택, 서버).

### 3-6. 서버 한 줄 수정 (B1, 따로 커밋)

`routes/sources.py:216`:
```python
        rows = trivy_data.get("rows", [])          # payload 키는 rows (by_host 아님)
```
응답 키 `by_host` 는 그대로 둔다(`test_api_server.py:456`). 테스트를 하나 더한다: 데모 store 에 critical 1건을 넣고 `severity=critical` → `count >= 1`, CSV 가 2줄 이상인지 확인한다.

### 3-7. i18n (`_ADMIN_I18N`)

| 키 | ko | en |
|---|---|---|
| `admin.rem.kpi.critical` | 치명 | Critical |
| `admin.rem.kpi.high` | 높음 | High |
| `admin.rem.kpi.no_plan` | 계획 없음 · 기한 지남 | No plan / overdue |
| `admin.rem.kpi.exception` | 예외 적용 | Exceptions |
| `admin.rem.search_ph` | 호스트 · CVE · 패키지 검색 | Search host, CVE, package |
| `admin.rem.sev.both` · `.critical` · `.high` (select 를 둘 때만) | 치명 + 높음 · 치명만 · 높음만 | Critical + High · Critical only · High only |
| `admin.rem.none` | 치명 · 높음 취약점이 없어요 | No critical or high vulnerabilities |
| `admin.rem.no_match` | 조건에 맞는 취약점이 없어요 | No vulnerabilities match |
| **값 변경** `admin.s.sub.trivy` | Critical / High 취약점의 조치 계획 · 예외 현황이에요(읽기 전용). 편집은 <a href="/ui#assets">사용자 대시보드 › 자산 현황 › 취약점 카드</a>에서 해요. | Remediation plans and exceptions for Critical / High vulnerabilities (read-only). Edit them on the <a href="/ui#assets">vulnerability card in Dashboard › Assets</a>. |
| **값 변경** `admin.h.action_plans` | 호스트별 조치 계획 | Action plans by host |
| **값 변경** `admin.s.sub.action_plans` | 호스트마다 등록한 조치 계획과 목표일이에요. | Remediation plans and target dates registered per host. |

`admin.s.sub.trivy` 는 두 값 모두에서 `style=` 을 뺀다(링크 색은 `.card .subtext a` CSS 로 — §5 ⑧). 값을 바꿀 때는 **기존 줄을 고친다**. 같은 키를 새로 더하면 `test_no_duplicate_keys_in_any_i18n_dict` 에 걸린다. 쓰지 않게 되는 키: `admin.dyn.none_critical_vuln` · `admin.dyn.more_rows_short` · `admin.dyn.unregistered`(다른 곳에서 쓰는지 grep 한 뒤 정리) · `admin.dyn.col.updated`(다른 곳도 씀 → 둔다).

### 3-8. 위험

- 데이터 출처가 `/trivy/vulnerabilities` 에서 `/assets` 로 바뀐다. `/assets` 는 Zabbix · Fleet 를 늦게 폴링할 수 있어(503 가능, assets.py:166-170) 응답이 조금 느리다 → 로딩 뼈대로 가린다.
- 지금까지 늘 0건이던 표에 실제 데이터가 나온다. 운영자가 처음 보는 "계획 없음" 경고가 생긴다 → 컨펌 때 설명한다.
- KPI 거르기와 select 를 둘 다 두면 결과를 헷갈린다 → 하나만 둔다.

---

## 4. 자산·담당자 (`atab_assets`, 콘솔)

### 4-1. 지금 구조

| 무엇 | 위치 |
|---|---|
| 템플릿 | `console_tabs.py:85-109` — 제목 `admin.h.asset_owners` · 부제 · `#owners_list.list`(:90, `max-height:360px;overflow-y:auto`) · `#owner_form_title`(:91, 파랑 인라인) · 2열 폼(:92-99) `#own_hostname` · `#own_owner` · `#own_email` · `#own_team` · `#own_category` · `#own_importance`(select: '' 자동 · 상 · 중 · 하) · `.actions` `#add_owner` · `#cancel_edit_owner`(인라인 `display:none`) · `#reload_owners` · `#owner_status` |
| JS | `console.js:1117-1272`: 요소 상수 :1118-1128 · `impLabel/impColor` :1130-1131 · `loadOwners` :1133 · `loadScopeCoverage` :1165(목록 안 `#scope_cov_box` 에 그림) · `editScopeTags` :1186(`prompt`) · `_ownersCache`/`editOwner` :1202-1227(폼 채우기 + `scrollIntoView`) · `_resetOwnerForm` :1229 · 취소 :1240 · `deleteOwner` :1242(`confirm`) · `#add_owner` 클릭 :1251-1270 · `#reload_owners` :1271. 전역 노출 :32-33 · :1184 · :1200. 처음 그리기 `initialize` :2152 |
| API | `GET /assets/owners` → `{owners:[{hostname, owner, category, importance, exception_until, exception_reason, email, team, updated_at, scope_tags?}]}` · `POST /assets/owners`(부분 upsert — 안 보낸 필드는 기존 값 유지, `scope_tags` 는 쉼표 문자열 또는 배열, assets.py:63-99) · `DELETE /assets/owners/{hostname}`(없으면 404) · `GET /assets/scope-coverage` → `{tags:[{tag, assets, monitored, unmonitored, coverage_pct}], in_scope:{tag, assets, monitored, unmonitored, coverage_pct}, total_assets, monitored_hosts, known_tags:[4]}` |
| 데모 | 담당자 4건(web-server-01 · web-server-02 · db-primary · app-server-01), 범위 태그 0. `known_tags` = 인증범위 포함 · 개인정보처리시스템 · 운영환경 · 쇼핑몰 서비스 |
| 권한 | 콘솔 탭: admin · security · monitor · helpdesk |

### 4-2. 지울 색 · 인라인 (hex 25 · style 31)

- 템플릿 :90 `max-height/overflow` · :91 제목 파랑 · :92 grid 인라인 · :102 `display:none`
- `impColor`(`#D1242F` · `#9A6700` · `#1A7F37`) — 중요도는 칩으로 바꾸고 색은 없앤다
- `loadOwners` 행 마크업 전체(`#D8DEE4` · `#1F2328` · `#1A7F37` · `#FFEBE9` · `#D1242F`, 버튼 3개 인라인)
- `loadScopeCoverage`(`#1A7F37` · `#9A6700` · `#D1242F` · `#D8DEE4` · `#1F2328` · `#69717C`)
- `editOwner` 의 `ownHostnameEl.style.opacity` · `ownerFormTitleEl.style.color='#9A6700'` · `cancelEditBtn.style.display`, `_resetOwnerForm` 의 같은 것

### 4-3. 결정: 폼은 `<dialog class="ui-modal">` 로

계획 §3-3 은 "표 + 아래 폼 카드"를 제안했다. 이 명세는 **인시던트 생성 모달과 같은 정적 `<dialog>`** 를 권한다. 이유는 셋이다. ① 수정할 때 스크롤을 옮길 필요가 없다. ② `.ui-modal .field` · `.m-cols` 스타일이 이미 있어서 새 CSS 가 거의 없다. ③ 콘솔의 전역 `input {width:100%}` 규칙과 부딪히지 않는다. id 는 모두 그대로 쓴다. 사용자가 카드 방식을 고르면 같은 마크업을 `section.card` 안에 두고 `dialog` 만 빼면 된다.

### 4-4. 목표 마크업 (`_ATAB_ASSETS_HTML` 교체)

```html
    <div class="atab-panel" id="atab_assets">
      <section class="card">
        <h2 data-i18n="admin.h.asset_owners">자산 담당자 관리</h2>
        <div class="subtext" data-i18n="admin.s.sub.asset_owners">…</div>
        <div id="scope_cov_box"></div>                      <!-- KPI + 태그별 커버리지 (loadScopeCoverage) -->
        <div class="ui-toolbar">
          <label class="search grow"><span id="own_search_icon" aria-hidden="true"></span>
            <span class="ui-sr-only" data-i18n="ui.search">검색</span>
            <input id="own_search" type="search" placeholder="호스트 · 담당자 · 팀 검색" data-i18n-placeholder="admin.own.search_ph" /></label>
          <span class="count" id="own_count" aria-live="polite"></span>
          <button id="reload_owners" type="button" class="ui-btn ghost" data-i18n="admin.s.btn.reload_list">목록 새로고침</button>
          <button id="own_new_btn" type="button" class="ui-btn primary" data-i18n="admin.own.new_btn">+ 새 자산</button>
        </div>
        <div id="owners_list"></div>
      </section>
    </div>

    <dialog id="owner_edit_modal" class="ui-modal" aria-labelledby="owner_form_title">
      <div class="m-head">
        <h2 id="owner_form_title" data-i18n="admin.dyn.new_asset">새 자산 등록</h2>
        <button type="button" class="x" id="owner_modal_x" aria-label="닫기" data-i18n-title="ui.close" title="닫기"></button>
      </div>
      <div class="m-body">
        <div class="m-cols">
          <div class="field"><label for="own_hostname" data-i18n="admin.s.lbl.hostname">호스트명</label><input id="own_hostname" placeholder="예: db-prod-01" data-i18n-placeholder="admin.s.ph.hostname" /></div>
          <div class="field"><label for="own_owner" data-i18n="admin.s.lbl.owner">담당자</label><input id="own_owner" … /></div>
          <div class="field"><label for="own_email" data-i18n="admin.s.lbl.email">이메일</label><input id="own_email" type="email" … /></div>
          <div class="field"><label for="own_team" data-i18n="admin.s.lbl.team">팀</label><input id="own_team" … /></div>
          <div class="field"><label for="own_category" data-i18n="admin.s.lbl.category">분류 (카테고리)</label><input id="own_category" … /></div>
          <div class="field"><label for="own_importance" data-i18n="admin.s.lbl.importance">중요도</label><select id="own_importance">…옵션 4개 그대로…</select></div>
        </div>
        <div id="owner_status" aria-live="polite"></div>
      </div>
      <div class="m-foot">
        <button id="cancel_edit_owner" type="button" class="ui-btn ghost" data-i18n="admin.dyn.cancel">취소</button>
        <button id="add_owner" type="button" class="ui-btn primary" data-i18n="admin.s.btn.add_edit">등록 / 수정</button>
      </div>
    </dialog>
```
- 그대로 두는 id: `owners_list` · `owner_form_title` · `own_hostname` · `own_owner` · `own_email` · `own_team` · `own_category` · `own_importance` · `add_owner` · `cancel_edit_owner` · `reload_owners` · `owner_status` · `scope_cov_box` · `atab_assets`. 테스트나 스크립트가 직접 보는 id 는 없다(grep: console.js · console_tabs.py 에만 있음). 그래도 이름은 바꾸지 않는다.
- 새 id: `own_search_icon` · `own_search` · `own_count` · `own_new_btn` · `owner_edit_modal` · `owner_modal_x`.
- `<dialog>` 는 `ADMIN_TABS_HTML` 문자열 안, `atab_assets` div **밖**에 둔다(인시던트 모달과 같은 방식).
- `#cancel_edit_owner` 는 이제 "모달 닫기"이고 늘 보인다(`display:none` 토글 삭제).

### 4-5. JS

```js
    // #redesign-georu 4단계 — 공용 표 + 정적 <dialog> 폼 + MoriUI.confirm/modal. 인라인 onclick 제거(B7).
    const ownerModalEl = document.getElementById('owner_edit_modal');
    let _ownersCache = [], _ownerGrid = null, _ownKnownTags = [];
    const _impLabel = (v) => ({ '상': tt('admin.s.opt.high','상'), '중': tt('admin.s.opt.mid','중'), '하': tt('admin.s.opt.low','하') })[v] || v;
    const _IMP_RANK = { '상': 0, '중': 1, '하': 2 };
    function _ownerColumns() {
      const U = window.MoriUI;
      return [
        { key: 'hostname', label: tt('admin.s.lbl.hostname','호스트명'), sortable: true,
          render: (o) => `<strong>${escapeHtml(o.hostname)}</strong>` + (o.email ? `<span class="sub">${escapeHtml(o.email)}</span>` : '') },
        { key: 'owner', label: tt('admin.s.lbl.owner','담당자'), sortable: true, render: (o) => o.owner ? escapeHtml(o.owner) : `<span class="muted">${escapeHtml(tt('admin.own.no_owner','미지정'))}</span>` },
        { key: 'team', label: tt('admin.s.lbl.team','팀'), sortable: true },
        { key: 'category', label: tt('admin.own.col.category','분류'), sortable: true, render: (o) => o.category ? U.chip(o.category) : '<span class="muted">-</span>' },
        { key: 'importance', label: tt('admin.s.lbl.importance','중요도'), sortable: true, value: (o) => _IMP_RANK[o.importance] ?? 9,
          render: (o) => o.importance ? U.chip(_impLabel(o.importance)) : `<span class="muted">${escapeHtml(tt('admin.own.imp_auto','자동'))}</span>` },
        { key: 'scope_tags', label: tt('admin.own.col.tags','범위 태그'), value: (o) => (o.scope_tags || []).join(','),
          render: (o) => (o.scope_tags || []).length ? `<span class="ui-chips">${o.scope_tags.map((t) => U.chip(t)).join('')}</span>` : '<span class="muted">-</span>' },
        { key: 'updated_at', label: tt('admin.dyn.col.updated','업데이트'), sortable: true, cls: 'muted nowrap', render: (o) => escapeHtml(formatTime(o.updated_at)) },
        { key: '_act', label: '', cls: 'nowrap', render: (o) => {
          const h = escapeHtml(o.hostname);   // data- 속성 값 (HTML 컨텍스트 → escape 로 충분)
          return `<button type="button" class="ui-btn sm ghost" data-own-act="scope" data-host="${h}">${escapeHtml(tt('admin.dyn.scope','범위태그'))}</button>`
            + `<button type="button" class="ui-btn sm" data-own-act="edit" data-host="${h}">${escapeHtml(tt('admin.dyn.edit','수정'))}</button>`
            + `<button type="button" class="ui-btn sm ghost danger-text" data-own-act="delete" data-host="${h}">${escapeHtml(tt('admin.dyn.delete','삭제'))}</button>`;
        } },
      ];
    }
    // 위임 — 한 번만 붙인다 (표를 다시 그려도 남음)
    ownersListEl?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-own-act]'); if (!b) return;
      const host = b.getAttribute('data-host'), act = b.getAttribute('data-own-act');
      if (act === 'edit') editOwner(host); else if (act === 'delete') deleteOwner(host); else if (act === 'scope') editScopeTags(host);
    });
```

`loadOwners()`:
1. 아이콘을 넣는다(`#own_search_icon` ← `action_search`, `#owner_modal_x` ← `nav_close`).
2. 처음이면 `MoriUI.loading(4)`.
3. `GET /assets/owners` → `_ownersCache`.
4. 거른 행(검색어가 hostname · owner · team · email · category · scope_tags 에 들어 있는지, 소문자로 비교)을 정렬 없이 `MoriUI.table(ownersListEl, _ownerColumns(), { rows, empty: tt('admin.dyn.none_owners','등록된 담당자 없음'), caption: tt('admin.h.asset_owners','자산 담당자 관리') })` 에 넘기거나 `setRows`.
5. `#own_count` 를 채운다.
6. `loadScopeCoverage()` 를 부른다.
7. 실패하면 `MoriUI.errorInto(ownersListEl, e.message, loadOwners)`.
`#own_search` 에 `input` 이벤트 → 다시 그리기(서버 왕복 없음).

`loadScopeCoverage()` → `#scope_cov_box`:
```js
      const pct = (c) => (!c.assets ? 'none' : c.coverage_pct >= 90 ? 'good' : c.coverage_pct >= 60 ? 'partial' : 'poor');
      const is = d.in_scope || {};
      _ownKnownTags = d.known_tags || [];
      box.innerHTML = U.kpis([
          { label: tt('admin.own.kpi.total','등록 자산'), value: d.total_assets ?? 0, icon: 'status_info' },
          { label: tt('admin.dyn.scope_cov','인증범위 커버리지'), value: is.assets ? is.coverage_pct : '-', unit: is.assets ? '%' : '',
            sub: `${is.monitored || 0} / ${is.assets || 0}`, tone: { good: 'success', partial: 'warning', poor: 'danger', none: '' }[pct(is)] },
          { label: tt('admin.own.kpi.uncovered','미커버 자산'), value: is.unmonitored || 0, tone: is.unmonitored ? 'danger' : '' },
          { label: tt('admin.own.kpi.no_owner','담당자 없음'), value: _ownersCache.filter((o) => !o.owner).length, tone: … ? 'warning' : '' },
        ])
        + `<div class="own-tags">` + ((d.tags || []).length
            ? (d.tags.map((t) => U.statusBadge('coverage', pct(t), { label: `${t.tag} ${t.monitored}/${t.assets} (${t.coverage_pct}%)` })).join(' '))
            : `<span class="muted">${escapeHtml(tt('admin.dyn.scope_notag','…'))}</span>`) + `</div>`
        + `<details class="own-help"><summary>${escapeHtml(tt('admin.own.help_summary','읽는 법'))}</summary><p>${tt('admin.dyn.scope_help','…')}</p></details>`;
```
(`admin.dyn.scope_help` 은 `<b>` 를 쓰는 신뢰된 사전 HTML 이라 escape 하지 않는다 — 지금과 같다.)

`editOwner(host)`: `_ownersCache` 에서 찾는다(없으면 GET 한 번 더). 그다음:
- 폼 칸을 채운다.
- `ownHostnameEl.readOnly = true`.
- `ownerFormTitleEl.textContent = MoriUI.t('admin.own.edit_title', '{host} 수정', { host })`.
- `#owner_status` 를 비운다.
- `ownerModalEl.showModal()` 후 `ownOwnerEl.focus()`.

`#own_new_btn` 클릭: `_resetOwnerForm()` → `showModal()` → `ownHostnameEl.focus()`.

`_resetOwnerForm()`: 칸을 비우고 `readOnly=false`, 제목을 `tt('admin.dyn.new_asset','새 자산 등록')` 로 되돌린다. 인라인 style 대입은 모두 지운다.

`#cancel_edit_owner` · `#owner_modal_x`: `ownerModalEl.close()`. `close` 이벤트에서 `_resetOwnerForm()` 을 부른다(지금의 "수정 취소됨" 글자는 모달이 닫히므로 필요 없다).

`#add_owner`: 지금 로직 그대로. 상태 글자만 바꾼다. `#owner_status` 에 `MoriUI.alert('info'|'danger', 글자)` 를 넣고, 성공하면 `ownerModalEl.close()` → `loadOwners()`. 저장 중에는 버튼을 `disabled` 로 둔다.

`deleteOwner(host)`:
```js
      const ok = await MoriUI.confirm({ danger: true, title: tt('admin.own.delete_title','자산 정보 삭제'),
        body: MoriUI.t('admin.own.confirm_delete', "'{host}' 자산 정보를 삭제할까요? …", { host }), okLabel: tt('admin.dyn.delete','삭제') });
      if (!ok) return;
      const res = await fetch(`/assets/owners/${encodeURIComponent(host)}`, { method: 'DELETE' });
      if (!res.ok) { /* B9 */ ownersListEl 위에 MoriUI.alert('danger', tt('admin.dyn.delete_fail_prefix','삭제 실패: ') + res.status) 를 잠깐 보임 — 위치: #scope_cov_box 앞에 #own_notice 를 둘지 결정 */ return; }
      await loadOwners();
```
> 삭제 실패 알림을 보일 자리가 필요하면 템플릿 툴바 아래에 `<div id="own_notice"></div>` 를 더한다(권장).

`editScopeTags(host)`: `prompt` → `MoriUI.modal`.
```js
      const o = _ownersCache.find((x) => x.hostname === host) || {};
      const body = `<div class="field"><label for="scope_tags_in">${escapeHtml(tt('admin.own.col.tags','범위 태그'))}</label>`
        + `<input id="scope_tags_in" value="${escapeHtml((o.scope_tags || []).join(', '))}" /></div>`
        + `<p class="muted" style="margin:0 0 8px">${escapeHtml(tt('admin.own.scope_hint','쉼표로 구분해요. 아래 태그를 누르면 넣어져요.'))}</p>`
        + `<div class="ui-chips">${_ownKnownTags.map((t) => `<button type="button" class="ui-chip" data-tag="${escapeHtml(t)}"><b>${escapeHtml(t)}</b></button>`).join('')}</div>`;
      const val = await MoriUI.modal({ title: MoriUI.t('admin.own.scope_title','{host} 범위 태그', { host }), body,
        actions: [{ label: tt('admin.dyn.cancel','취소'), kind: 'ghost', value: null },
                  { label: tt('admin.s.btn.save','저장'), kind: 'primary', value: (dlg) => dlg.querySelector('#scope_tags_in').value }] });
      // 칩 클릭: modal() 은 body 를 받기 전이라 위임을 못 붙인다 → document 수준 위임 한 번:
      //   document.addEventListener('click', e => { const c = e.target.closest('dialog.ui-modal [data-tag]'); if (c) { 입력칸에 덧붙임 } })
      if (val == null) return;
      POST /assets/owners {hostname: host, scope_tags: val} → 결과를 확인하고 → loadOwners()
```
(`<p style="margin:0 0 8px">` 인라인 하나는 `.ui-modal .hint` 클래스로 바꿔도 된다 — §5 ⑥.)

`switchAdminTab`(:1376 근처)에 `if (tab === 'assets') { _ownerGrid = null; loadOwners(); }` 를 더한다(B8 — 언어를 바꿀 때도 다시 그려짐). `initialize`(:2152)의 `await loadOwners()` 는 그대로 둔다.

전역 노출(:32-33 `deleteOwner` · `editOwner`, :1184 `loadScopeCoverage`, :1200 `editScopeTags`)은 인라인 onclick 이 없어지면 필요 없다. 다른 파일에서 쓰는지 grep 한 결과 **console.js 안에서만 쓴다** → 지워도 된다. 바깥에 영향이 없게 하려면 남겨도 무방하다.

### 4-6. i18n (`_ADMIN_I18N`)

| 키 | ko | en |
|---|---|---|
| `admin.own.search_ph` | 호스트 · 담당자 · 팀 검색 | Search host, owner, team |
| `admin.own.new_btn` | + 새 자산 | + New asset |
| `admin.own.edit_title` | {host} 수정 | Edit {host} |
| `admin.own.col.category` | 분류 | Category |
| `admin.own.col.tags` | 범위 태그 | Scope tags |
| `admin.own.no_owner` | 미지정 | Unassigned |
| `admin.own.imp_auto` | 자동 | Auto |
| `admin.own.kpi.total` | 등록 자산 | Registered assets |
| `admin.own.kpi.uncovered` | 미커버 자산 | Uncovered assets |
| `admin.own.kpi.no_owner` | 담당자 없음 | No owner |
| `admin.own.help_summary` | 읽는 법 | How to read |
| `admin.own.delete_title` | 자산 정보 삭제 | Delete asset info |
| `admin.own.confirm_delete` | '{host}' 자산 정보를 삭제할까요? 담당자 · 분류 · 범위 태그가 지워지고 되돌릴 수 없어요. | Delete asset info for '{host}'? Owner, category and scope tags will be removed. This can't be undone. |
| `admin.own.scope_title` | {host} 범위 태그 | Scope tags · {host} |
| `admin.own.scope_hint` | 쉼표로 구분해요. 아래 태그를 누르면 넣어져요. | Separate with commas. Click a tag below to add it. |
| **값 변경** `admin.dyn.scope_help` | 읽는 법: 자산에 붙인 범위 태그별로 <b>모니터링(기술 신호)으로 수집되는 비율</b>이에요. '인증범위 포함' 태그 자산 중 실제로 수집되는 비율이 인증범위 커버리지예요. 충분 ≥90% · 부족 ≥60% · 미흡 &lt;60%. 수집되지 않는 자산은 증적 공백 후보예요. | How to read: for each scope tag, the <b>share of assets collected by monitoring</b>. For assets tagged 'In scope', that share is the scope coverage. Good ≥90% · Partial ≥60% · Poor &lt;60%. Uncollected assets are evidence-gap candidates. |
| **값 변경** `admin.dyn.scope_notag` | 범위 태그가 붙은 자산이 없어요. 표의 [범위태그] 버튼으로 지정하세요. | No assets have scope tags yet. Use the [Scope tags] button in the table. |

쓰지 않게 되는 키: `admin.dyn.scope_prompt` · `admin.dyn.confirm_delete_owner`(영어 문장이 " delete this asset info?" 로 이어 붙이는 방식이라 바꿈) · `admin.dyn.editing` · `admin.dyn.edit_cancelled` · `admin.dyn.scope_inscope` · `admin.dyn.scope_uncov`. 다른 곳에서 쓰는지 grep 한 뒤 지운다. 지울 때는 ko · en 양쪽을 함께 지운다(parity).

### 4-7. 위험

- 대시보드 자산 탭의 담당자 모달(`tpl/dashboard.py` `owner_modal`)도 같은 데이터를 다른 폼으로 고친다. 이번 단계에서는 합치지 않는다(8단계).
- 위임 리스너를 `loadOwners` 안에서 붙이면 클릭이 여러 번 실행된다 → 블록 맨 위에서 **한 번만** 붙인다.
- 정적 `<dialog>` 가 콘솔 전역 `dialog { width:min(760px…) }` 의 영향을 받는다 → `dialog.ui-modal` 이 더 강해서 괜찮다(인시던트에서 확인됨).
- `editScopeTags` 모달의 칩 클릭: `MoriUI.modal` 이 `body` 를 Node 로도 받으므로, 위 코드처럼 문자열 대신 **Node 를 만들어 리스너를 직접 붙이는** 편이 document 수준 위임보다 안전하다(권장).

---

## 5. 공용 CSS 더하기 (`css/components.css`)

```css
/* ① 콘솔 전역 `input, select, button { width:100% }`(console.css:46) 막기 */
.ui-pager button, .ui-pager select { width: auto; }
/* ② 링크 모양 버튼 */
a.ui-btn { text-decoration: none; }
/* ③ 하위 탭 — role=tablist / tab + aria-selected (가이드 · 이후 자산 하위 탭 · 콘솔 권한/설정) */
.ui-tabs { display: flex; gap: 2px; border-bottom: 1px solid var(--gr-line); overflow-x: auto; -webkit-overflow-scrolling: touch; }
.ui-tabs [role="tab"] { all: unset; box-sizing: border-box; padding: 10px 16px; margin-bottom: -1px; border-bottom: 2px solid transparent;
  font-size: 13.5px; font-weight: 600; color: var(--gr-body); white-space: nowrap; cursor: pointer; }
.ui-tabs [role="tab"]:hover { color: var(--gr-heading); }
.ui-tabs [role="tab"][aria-selected="true"] { color: var(--gr-primary); border-bottom-color: var(--gr-primary); }
.ui-tabs [role="tab"]:focus-visible { outline: 2px solid var(--gr-primary); outline-offset: -2px; border-radius: 4px; }
@media (min-width: 900px) {
  .ui-tabs.vertical { flex-direction: column; border-bottom: 0; border-left: 1px solid var(--gr-line); overflow: visible; }
  .ui-tabs.vertical [role="tab"] { margin: 0 0 0 -1px; border-bottom: 0; border-left: 2px solid transparent; padding: 9px 14px; white-space: normal; }
  .ui-tabs.vertical [role="tab"][aria-selected="true"] { border-left-color: var(--gr-primary); background: var(--gr-primary-10); }
}
/* ④ 문서 본문 (마크다운) */
.ui-prose { font-size: 14px; line-height: 1.75; color: var(--gr-heading); overflow-wrap: anywhere; }
.ui-prose h2 { margin: 24px 0 8px; font-size: 16px; font-weight: 700; } .ui-prose > h2:first-child { margin-top: 0; }
.ui-prose h3 { margin: 20px 0 6px; font-size: 14.5px; font-weight: 700; }
.ui-prose h4 { margin: 14px 0 4px; font-size: 13.5px; font-weight: 700; color: var(--gr-body); }
.ui-prose p { margin: 0 0 10px; }
.ui-prose ul, .ui-prose ol { margin: 0 0 10px; padding-left: 22px; } .ui-prose li { margin: 2px 0; }
.ui-prose ul.tasks { list-style: none; padding-left: 0; }
.ui-prose ul.tasks li { display: flex; gap: 8px; align-items: flex-start; }
.ui-prose ul.tasks svg { width: 16px; height: 16px; flex: none; margin-top: 4px; color: var(--gr-muted); }
.ui-prose ul.tasks li[data-done="1"] svg { color: var(--gr-success); }
.ui-prose ul.tasks li[data-done="1"] > span:last-child { color: var(--gr-muted); text-decoration: line-through; }
.ui-prose code { padding: 1px 6px; border-radius: 4px; background: var(--gr-gray-10); font-family: var(--gr-font-mono); font-size: 12.5px; }
.ui-prose blockquote { margin: 12px 0; padding: 8px 12px; border-left: 3px solid var(--gr-primary); background: var(--gr-surface); color: var(--gr-body); }
.ui-prose hr { border: 0; border-top: 1px solid var(--gr-line); margin: 18px 0; }
.ui-prose .ui-table-wrap { margin: 10px 0 14px; }
.ui-prose a { color: var(--gr-primary); }
/* ⑤ 코드 블록 */
.ui-code { position: relative; margin: 8px 0 14px; padding: 12px 14px; overflow-x: auto; border: 1px solid var(--gr-line); border-radius: var(--gr-r-field);
  background: var(--gr-surface); font-family: var(--gr-font-mono); font-size: 12.5px; line-height: 1.6; color: var(--gr-heading); white-space: pre; }
.ui-code code { padding: 0; background: none; font-size: inherit; }
/* ⑥ 모달 보조 */
.ui-modal .field input[readonly] { background: var(--gr-gray-10); color: var(--gr-muted); }
.ui-modal .hint { margin: 0 0 8px; font-size: 12.5px; color: var(--gr-muted); }
/* ⑦ 표 보조 — 두 번째 줄 · 자르기 · 줄바꿈 금지 · 칩 묶음 */
.ui-table .sub { display: block; margin-top: 2px; font-size: 12px; color: var(--gr-muted); }
.ui-table .clip { display: block; max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ui-table .clip.wide { max-width: 480px; }
.ui-table .nowrap { white-space: nowrap; }
.ui-chips { display: inline-flex; flex-wrap: wrap; gap: 4px; }
button.ui-chip { cursor: pointer; font: inherit; } button.ui-chip:hover { border-color: var(--gr-primary); }
.ui-btn.danger-text { color: var(--gr-danger); }
.ui-desc dd.pre { white-space: pre-wrap; }
/* ⑧ 툴바 라벨 · 화면 낭독기 전용 */
.ui-toolbar .tb-lbl { font-size: 12.5px; font-weight: 500; color: var(--gr-body); }
.ui-sr-only { position: absolute !important; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0; }
```
- console.css 에 하나 더한다: `.card .subtext a { color: var(--gr-primary); }`(`admin.s.sub.trivy` 링크 — dashboard.css 에도 같은 것이 필요하면 함께 넣는다). 콘솔 자산 탭 전용: `.own-tags { margin: 10px 0 4px; display:flex; flex-wrap:wrap; gap:6px }` · `.own-help { margin: 6px 0 14px; font-size: 12.5px; color: var(--gr-body) }`.
- 새 hex 를 쓰지 않는다(`tests/test_georu_palette.py` 의 허용 팔레트). 위 CSS 는 토큰만 쓴다.
- `/design/components` 미리보기(`tpl/design_preview.py`)에 `.ui-tabs` · `.ui-prose` · `.ui-code` 견본을 더하면 4색 테마 컨펌이 쉬워진다(권장).

---

## 6. 테스트

| # | 무엇 | 어디 |
|---|---|---|
| G1 | `renderMarkdownLite` 검사: 펜스 8개 → `<pre class="ui-code">` 8개, 펜스 안 `# x` 가 h2 가 되지 않음, 표 → `<table class="ui-table">`, `<script>` · `"` · `'` 가 escape 됨, `style=` 0개 | 새 `scripts/markdown_lite_check.mjs`(node 로 함수 문자열을 뽑아 실행)나 headless 안의 `page.evaluate`. JS 단위 테스트 틀이 없으므로 **headless 에 넣는 편이 가장 싸다** |
| G2 | 가이드 템플릿 id 유지(`guide_sub_tabs` · `guide_content_title` · `guide_updated_at` · `guide_content_body` · `role="tablist"`) | `tests/test_dashboard_render.py` 에 한 줄 |
| C1 | 콘솔 템플릿 id 유지(`ulog_list` · `admin_vuln_actions` · `admin_action_plans` · `owners_list` · `owner_edit_modal` · `own_hostname` …)와 세 탭 조각에 `style="…#` 가 0개인지 | `tests/test_console_render.py` |
| C2 | 합성 키: `admin.dyn.cat.` + `audit._LOG_CATEGORIES` 9개 · `admin.log.act.` + [changed, approved, evidence, TAB_SWITCH, INTERPRET, QUERY, SIGNUP_APPROVE, USER_TAB_PERM_SET, USER_TAB_PERM_RESET, created, status_changed, analyst_changed, handler_changed, note] | `tests/test_i18n_keys.py` (`_assert_keys` 재사용) |
| C3 | 상태표: `remediation` · `coverage` · `auth` 가 두 사전에 다 들어감 — 자동(`test_ui_kit.test_every_status_translated_on_both_pages`). 통일 규칙 한 줄 더: `tone("remediation","no_plan") == tone("triage","pending")` | `tests/test_ui_kit.py` |
| C4 | B1: `/trivy/vulnerabilities?severity=critical` 가 데모 store 에서 1건 이상 + CSV 가 2줄 이상 | `tests/test_api_server.py` |
| H1 | 헤드리스가 `ui-kit.js` 와 `window.MORI_UI` 를 실은 상태로 돌게: `console_headless_check.py:26-32` · `dashboard_headless_check.py` 의 인라인 치환에 `ui-kit.js` 도 넣는다(`MORI_UI` 는 렌더된 HTML 에 이미 있음) | `scripts/*_headless_check.py` (다른 작업이 고치는 중 — 겹치지 않게 조율) |
| H2 | 헤드리스 시나리오: `switchTab('guides')` 뒤 `#guide_sub_tabs [role=tab]` 가 8개, 화살표 키로 이동 · 콘솔 `switchAdminTab('logs'/'remediation'/'assets')` 에서 예외 0(백엔드가 없으므로 errorInto 경로) | 같은 파일 |
| — | i18n parity · tt 키 존재 · EN 값에 한글 없음 · 중복 키 없음 — 자동 | `tests/test_i18n_parity.py` |

`tests/test_console_render.py:38-42`(함수 이름 검사)는 `switchAdminTab` · `applyAdminRoleTabs` 만 보므로, 조치 로더 이름을 바꿔도 깨지지 않는다.

---

## 7. 위험 (위에서 중요한 순서)

| # | 위험 | 대응 |
|---|---|---|
| R1 | 조치 탭은 지금 **실제로 동작하지 않는다**(B1~B4). 개편 뒤 처음으로 데이터가 보이므로 "디자인만 바꿨는데 숫자가 생겼다"는 혼란이 생길 수 있다 | 컨펌 때 버그 수정이 같이 들어갔다고 알린다. B1 서버 수정은 따로 커밋 |
| R2 | 콘솔 전역 CSS(`button/input width:100%`)가 공용 부품을 깨뜨린다(페이지 버튼) | §5 ① 먼저 넣기. 콘솔에서 공용 표를 처음 쓰는 단계라 여기서 터진다 |
| R3 | 헤드리스가 MoriUI 없이 돌아서 새 코드가 검증되지 않는다 | §6 H1. 그 전까지는 모든 로더에 `if (!window.MoriUI)` 대체 경로 |
| R4 | 마크다운 파서를 새로 쓰면서 XSS 회귀 · 관리자가 고친 글 렌더 깨짐 | 조각마다 escape, G1 검사, 모르는 문법은 문단으로 |
| R5 | B7 XSS(호스트명의 `'`)는 CSV 가져오기로 들어올 수 있다 | data- 속성 + 위임으로 교체(§4-5) — 이번 단계의 보안 수정으로 기록 |
| R6 | 감사 로그 무결성 배지: 데모 `verify` 가 `ok:false, broken_at:1` | 이번 단계에서 넣지 않는다. 원인(DB 첫 항목 · seq 시작값)을 따로 조사 |
| R7 | 서버가 만드는 한국어 action(`변경` · `승인 …` · `증적 …`)과 `detail`(예: `잘못된 비밀번호 ip=…`)은 EN 에서도 한국어로 보인다 | 앞머리만 클라이언트에서 번역(§2-4). 근본 해결은 서버가 코드를 내는 것(별도 작업) |
| R8 | i18n 값을 바꿀 때(`admin.s.sub.trivy` · `scope_help` · `admin.h.action_plans` 등) 키를 새로 더하면 중복 키 테스트에 걸린다 | 기존 줄을 고친다. ko · en 둘 다 |
| R9 | 다른 작업이 dashboard.js · console.js · i18n.py · scripts/ 를 동시에 고치고 있다 | 함수 이름으로 다시 찾고, 블록 단위로 바꾼다. i18n 은 사전 끝에 모아서 더해 충돌을 줄인다 |

---

## 8. 죽은 코드 · 정리 대상

| 무엇 | 위치 | 처리 |
|---|---|---|
| 빈 머리 주석 `// ── Guide Tab ──` (바로 다음이 Compliance) | dashboard.js 약 :2738 | 삭제 |
| `buildGuideSubTabs` 의 안 쓰는 `idx` 인자 | 가이드 블록 | 새로 쓰면서 사라짐 |
| `renderMarkdownLite` 끝의 `.replace(/\n/g, '\n')`(아무것도 안 함) | 같은 함수 | 새로 쓰면서 사라짐 |
| `guidePrefs` 상수 (B6 원인) | 약 :3127 | `_visibleGuideIds()` 로 교체 |
| `loadAdminVulnActions` 의 `slice(0,150)` + "건 더" 행 · 잘못된 필드 주석(:2029 "by_host 구조 …") | console.js | 교체 |
| `loadAdminActionPlans` 의 `by_host` · `h.plan` 읽기 | console.js:2085-2087 | 교체 |
| `impColor` · `impLabel`(전역 const) | console.js:1130-1131 | `_impLabel` 로 교체, 색 삭제 |
| `window.deleteOwner` · `window.editOwner` · `window.editScopeTags` · `window.loadScopeCoverage` (인라인 onclick 이 없어지면 바깥에서 쓰는 곳이 없음) | console.js:32-33 · :1184 · :1200 | 삭제 가능 (grep: 템플릿 · 테스트 · 스크립트에서 쓰지 않음) |
| `_editingHostname` (모달을 쓰면 `readOnly` 로 판단 가능) | console.js:1128 | 남겨도 됨. `deleteOwner` 에서만 씀 |
| 콘솔 `_pgApply` 의 박힌 "이전/다음" | console.js:101-103 | 키로 교체. 함수는 현황 탭 때문에 7단계까지 둔다 |
| `_ADMIN_TAB_BY_ROLE` 의 없는 탭 `compliance` · `triage` | console.js:2110-2117 | 이번 범위가 아님(권한 관리 7단계) — 메모만 |
| `STATUS_BADGE` · `_sourceBadge` (현황 진단 전용, 영어 PASS/FAIL) | console.js:1915-1926 | 이번 범위가 아님(7단계, `check` kind 로) — 메모만 |
| i18n 정리 후보 | `dash.dyn.default_content` · `admin.dyn.none_critical_vuln` · `admin.dyn.more_rows_short` · `admin.dyn.unregistered` · `admin.dyn.scope_prompt` · `admin.dyn.confirm_delete_owner` · `admin.dyn.editing` · `admin.dyn.edit_cancelled` · `admin.dyn.scope_inscope` · `admin.dyn.scope_uncov` | 쓰는 곳이 없는지 grep 으로 확인한 뒤 ko · en 같이 삭제 |

---

## 9. 작업 순서 제안 (한 화면씩 컨펌)

1. **공용 CSS**(§5) + `kit` 상태 3종(§0-3) + 헤드리스에 ui-kit.js 싣기(§6 H1) — 화면 변화 없음.
2. **가이드** (사용자 대시보드, 가장 눈에 띔) → ✋ 컨펌.
3. **감사 로그** (콘솔에서 공용 표를 처음 씀 → R2 확인) → ✋.
4. **B1 서버 수정**(따로 커밋) → **조치** → ✋ (KPI 거르기 대 select 결정).
5. **자산·담당자** (모달 대 카드 결정, B7 보안 수정) → ✋.
6. i18n 정리 · 죽은 코드 삭제 · 테스트 C1~C4 · G1~G2.
