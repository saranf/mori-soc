# MORI v0.6 — Control-to-Evidence Refactor 실행계획 (현실판)

> 목표(단일 문장): **한 조직이 ISMS-P 세부점검을 실제 기술증적과 연결하고, 사람의 판단과 조치까지 남겨 특정 감사시점의 상태를 재현할 수 있다.**

이 문서는 v0.6 설계안을 **repo 실측 + 실제 개발속도**에 맞춰 재단한 실행계획이다.
설계 방향은 옳다. 문제는 **분량**이다. 원안 9 PR·스키마 6종·화면 6개는
현재 속도로 완주 불가능하므로, **목표 문장을 만족하는 최소 경로만 v0.6에 남기고
나머지는 v0.7로 명시 이월**한다.

---

## 0. 현실 제약 — 속도 실측 (2026-08-19)

| 지표 | 실측 |
|------|------|
| 총 커밋 / 기간 | 569 / 2026-03-19 ~ 08-15 (5개월) |
| 버스트 주 | W28 **182**, W29 **174** 커밋 |
| 평시 | W30 58 → W31 0 → W32 9 → W33 2 |
| 최근 30일 활동일 | **6일** |
| 커밋당 평균 | +76줄 |
| schema 017·019·020·021·022 | **전부 2026-07-17 하루** (버스트 1일) |
| 규모 | src 30,925줄 · 테스트 604개 · CI 4종 |

읽어야 할 두 가지:

1. **개발이 버스트형이다.** 몰아칠 땐 하루에 스키마 5개가 나오고,
   안 몰아칠 땐 4주에 활동일 6일이다. 달력 기준 일정은 의미가 없다.
   → 이 계획은 공수를 **버스트-데이(BD)** 로 표기한다. 1 BD ≈ 집중한 하루.
2. **긴 공백이 기본값이다.** 버스트 사이에 몇 주가 뜨므로,
   **모든 PR은 그 상태로 몇 주 방치돼도 제품이 정상 동작**해야 한다.
   이건 원안의 "PR마다 롤백 가능" 원칙보다 한 단계 강한 요구다.

---

## 1. v0.6 범위 확정 — 원안 대비 잘라낸 것

원안 9 PR ≈ **20 BD 이상**. 최근 속도로는 완주 전에 흐지부지될 위험이 크다.
목표 문장을 문법 요소로 쪼개서, 각 요소의 **최소 충족 경로**만 남겼다.

| 목표 문장의 요소 | 최소 충족 수단 | v0.6 포함 |
|------------------|----------------|-----------|
| 세부점검 | `gov_check_definitions` (schema 024) | ✅ PR3 |
| 실제 기술증적과 연결 | check↔기존 증적 **링크 테이블만** (통합 EvidenceRecord 아님) | ✅ PR5 |
| 사람의 판단 | `gov_check_assessments` + rollup (schema 025) | ✅ PR4 |
| 조치 | **기존 `ui_gaps`에 `check_id` 컬럼 1개 추가** | ✅ PR5 |
| 특정 감사시점 재현 | as-of history (PR4에 포함) | ✅ PR4 |

### v0.7로 이월 (v0.6에서 안 함)

| 이월 항목 | 이월 근거 |
|-----------|-----------|
| 통합 `evidence_records` (원안 schema 026) | 기존 006/015 증적 테이블과 3중 정본이 됨. 링크만으로 목표 충족 |
| `risk_scenarios` (원안 027) | 목표 문장에 risk 없음. `ui_risk_register`가 현재 동작 중 |
| `findings` 신규 테이블 (원안 028) | **`ui_gaps`가 이미 candidate→confirmed→remediation→resolved + assignee·due_date·evidence_ref·history JSONB를 갖춤.** 신규 테이블은 순수 중복. 게다가 `tests/test_findings_hash.py`와 이름 충돌 위험 |
| `audit_runs` (원안 029) | 내부심사는 v0.6 목표 문장 밖 |
| 전체 IA 개편 6화면 (원안 PR8) | 화면 6개 신설은 단독으로 5 BD+ |
| `dashboard.js` 384KB 모듈 분해 | 진행 중인 토스 UI 개편과 동시 수술 = 충돌 위험 |
| `i18n.py` 223KB 분리 | 새 화면을 1개로 줄였으므로 키 증가가 감당 가능해짐 |
| `controls/` → `standards/` 194파일 이관 | loader 양쪽 지원만 해두면 이관은 언제 해도 됨 |
| **ISMS-P 328 전량 저작** | §3 참조 — v0.6 최대 리스크. 파일럿만 |

> 잘라낸 항목은 **폐기가 아니라 이월**이다. 원안 설계(§2·§4·§5·§7·§13·§14·§19·§20)는
> 그대로 유효하며, 아래 PR들이 그 방향을 막지 않도록 확장 지점을 남겨둔다.

---

## 2. 실측으로 확인된 것 / 어긋난 것

원안 전제 중 **확인된 것**: governance 테이블 10종 존재, `plan_catalog_import()`
(`services/control_governance.py:283`) 존재, schema 023이 마지막,
파일 크기(compliance 90KB · dashboard.js 384KB · console.js 140KB · server.py 92KB ·
i18n 223KB · control_governance 43.8KB), `control_catalog.py`+`controls_catalog.json` 이중 정본,
통제 194개(isms-p 101 + iso 93).

**어긋난 것 2가지:**

- **README 드리프트 방향이 반대.** 실제 `status: reviewed` = isms-p 29 + iso 29 = **58**.
  메인 `README.md:91`의 58이 **정확**하고, `controls/README.md:7`의 **14가 stale**이다.
- **`findings` 이름 충돌.** `tests/test_findings_hash.py`가 이미 존재.
  → v0.6에서 신규 findings 테이블을 안 만들기로 해서 이 리스크는 소멸.

---

## 3. 최대 리스크: 328 세부점검 콘텐츠가 repo에 없다

원안은 PR3을 "schema 024, service, loader, **328 콘텐츠 import**"로 한 줄 처리했다. 실측:

- `controls/isms-p/*.yaml` 101개 = **총 1,007줄**, 파일당 평균 10줄
- 필드는 `id/framework/version/domain/section/title_ko/title_en/intent_ko/intent_en/evidence_sources/status` 뿐
- `checks:`·`sub_checks`·`세부점검` 키를 가진 파일 **0개**
- 문자열 `328`이 `docs/`·`README`·`controls/` 어디에도 **없음**

**328은 import 대상이 아니라 신규 저작 대상이다.** playbook(auditor_focus·good_evidence·
common_defects·auditor_questions·caveats)까지 포함하면 통제당 3~4 check × 5필드.
101 통제면 300+ 항목이고, 이건 코딩 버스트로 해결되는 종류가 아니라
**도메인 리서치 시간**이다. 하루 5통제씩 저작해도 20 BD.

### 대응 3종

1. **파일럿은 `2.5 인증 및 권한관리` 6개 통제**(2.5.1~2.5.6, 실측 확인)만 저작. ~1.5 BD.
   선정 이유: 원안 §7·§8·§17 예시가 전부 2.5.1 기반이고,
   `account_recon.py`·`accounts_gov.py`·LDAP 등 **자동증적이 이미 붙은 영역**이라
   Source→Evidence→Check→Rollup 전 구간을 한 도메인에서 끝까지 증명할 수 있다.
2. **check가 0개인 통제도 반드시 동작한다.** `CheckDefinition`이 없는 control은
   빈 화면이 아니라 **암묵 1:1 default check**(`{control_id}-C00`)로 폴백.
   이게 있어야 나머지 95개 통제가 v0.6 중간 상태에서 몇 주 방치돼도 정상이다. (§0-2)
3. **진척을 숫자로 정직하게 노출.** `project_status.json`에
   `controls_with_checks` / `checks_authored`를 넣고, 미저작 통제는 UI에서
   `세부점검 미정의`로 **명시**한다. 328을 목표치로 README에 미리 쓰지 않는다.

> 모리다움 가드: 저작된 것만 카운트한다. 후보를 확정으로 표기하지 않는다.

---

## 4. PR 계획 — 6개, 총 ~7.5 BD

각 PR은 **1 버스트 안에 끝나는 크기**로 재단했고, 끝난 상태로 방치돼도 동작한다.

### PR1 — `docs(product): v0.6 control-to-evidence 경계 확립` · 0.5 BD
기능 변경 0.
- `docs/FUNCTIONAL_SPEC.md` 첫 줄 → `MORI is a self-hosted Control-to-Evidence Operating System.`
- `docs/CONTROL_MODEL.md` / `CHECK_MODEL.md` 2종만 신설(원안 6종 → 2종으로 축소).
  기존 `CONTROL_GOVERNANCE.md`·`COMPLIANCE_GAP_ANALYSIS.md`·`SECURITY_CONTROL_MAPPING.md`는 링크로 연결
- `scripts/build_project_status.py` + `src/mori_soc/data/project_status.json` 단일 정본
- `controls/README.md:7`의 stale 숫자(14 reviewed 등) 정정
- `tests/test_project_status_single_source.py`
- ADR 3건: (a) governance = 단일 정본 (b) schema 007/009/011 **v0.7까지 존치, DROP 금지**
  (c) rollup은 weakest-link, 임계점수 금지
- **characterization test**: 현재 `/controls/*` 응답 형태 고정 ← PR2의 안전망
- 제품명: README 제품명은 **MORI**, `mori-soc`은 repo명.
  단 패키지명 `src/mori_soc/`·import 경로는 **건드리지 않는다**(전역 파급, v0.6 범위 밖)

### PR2 — `refactor(governance): governance를 카탈로그 단일 정본으로` · 1 BD
- `services/governance_catalog_adapter.py` — 3함수만
  (`list_controls_legacy_shape` / `get_control_legacy_shape` / `catalog_status_summary`)
- 기존 `/controls/*`가 governance를 읽도록 전환
- 구 DB **write/drop 없음**. `data/controls_catalog.json`은 deprecated 표기만

### PR3 — `feat(checks): 버전 고정 CheckDefinition` · 1.5 BD
- `schema/024_governance_checks.sql` (원안 컬럼 설계 그대로)
  - FK → `gov_control_definitions`, `UNIQUE(framework_version_id, check_uid)`,
    `UNIQUE(control_definition_id, display_code)`, 버전 내 immutable
- `services/checks.py` — `control_governance.py`(43.8KB)에 더 넣지 않는다
- loader: `controls/`와 `standards/` **양쪽 읽기**(이관은 v0.7)
- **파일럿 2.5.1~2.5.6 저작** + playbook
- 판정 UI 없음

### PR4 — `feat(assessment): CheckAssessment + roll-up` · 2 BD ← **v0.6의 심장**
- `schema/025_check_assessments.sql`
- **`assessment_status != evidence_status` 분리 유지** (현 governance 철학)
- `services/check_rollup.py` — **`Control assessment = weakest unresolved applicable check`**.
  `score >= 80 → compliant` 류 임계값 금지. override는 사람이 rationale 필수
- default check 폴백(§3-2) 여기서 구현
- as-of history
- 테스트: `test_check_definition.py` / `test_check_assessment.py` / `test_check_rollup.py`

### PR5 — `feat(evidence): check↔증적 링크 + gap을 check에 연결` · 1 BD
- `schema/026_check_evidence_links.sql` — 링크 테이블만
  (`check_assessment_id`, `evidence_ref`, `role`: primary/supporting/contextual).
  통합 `evidence_records`는 v0.7
- **`ui_gaps ADD COLUMN check_id`** — 신규 findings 테이블 대신 컬럼 1개
- 파일럿 도메인 자동증적 1종(account_recon/LDAP)을 check에 연결해
  **Source→Evidence→Check→Rollup 한 줄기를 실제로 관통**시킨다
- `EvidenceContract`(조직이 무엇을 어떤 주기로)와
  `CheckDefinition.evidence_requirements`(기준상 무엇을 봐야)는 **역할이 다르므로 둘 다 존치**

### PR6 — `feat(ui): Controls 화면에 세부점검 탭` · 1.5 BD
원안 3-pane 전면 개편이 아니라, 기존 `screens/compliance.py`에 **탭 하나**.
- 통제 상세에 `세부점검` 탭: check 목록 + 판정 + 증적 링크 + rollup 근거
- 미저작 통제는 `세부점검 미정의` 명시
- 배지 색은 6색 팔레트 준수(effective=초 / ineffective=빨 / partial=노 /
  N·A·미정의=검), **색만으로 의미 전달 금지 — 텍스트 라벨 병기**, 장식 이모지 금지
- 신규 i18n 키 한/영 동시 추가
- 화면 파일명 `compliance.py`→`controls.py` 개명은 **v0.7**(라우팅 파급)

### 마지막 — `tests/test_v06_full_cycle_e2e.py` (PR4~6에 걸쳐 완성)
파일럿 2.5.1 하나로 전 구간:
`import → check → cycle → 증적 ingest → 사람 review → 한 check Fail →
gap 생성 → remediation → 재증적 → verify → close → Control effective →
as-of replay → 재시작 후 동일 재현`

---

## 5. 진행 규율 (버스트형 개발 대응)

- **PR 순서 고정.** PR3·PR4는 앞뒤가 막혀 있어 순서 변경 불가. PR5·PR6은 교환 가능.
- **중단 안전점**은 매 PR 경계. PR3까지만 하고 몇 주 멈춰도 제품은 정상.
- **`compliance.py`(90KB) 분해는 v0.6에서 안 한다.** 신규 라우트만 새 파일
  (`routes/checks.py`)로 내고, 90KB 본체는 손대지 않는다 — 동시편집 충돌면적 최소화.
- **스테이징 주의.** 동시작업 액터가 있으므로 한 파일에 남의 hunk가 섞이면
  `git apply --cached`로 부분 스테이징한다. 커밋 트레일러는 붙이지 않는다.
- 매 PR 공통: 부팅 안전성 확인 · 문서 갱신 · 한/영 i18n 동시 반영.

---

## 6. 원안에서 그대로 채택 (변경 없음)

`GovernanceCatalogAdapter` 방향 · schema 007/009/011 DROP 금지 ·
loader 양쪽 지원 후 이관 · `assessment_status != evidence_status` ·
rollup weakest-link(임계점수 금지) · 파일 없는 증적(file_reference/live_observation/
scan_result) · 자동증적을 Control이 아니라 **Check에** 연결 · EvidenceContract 존치 ·
Sources(Zabbix/Fleet/Wazuh/Trivy/Loki/Code Review/LDAP) 전량 유지 ·
React 전면 재작성 금지 · **AI 자동 "준수" 판정 금지**.

v0.6에서 안 하는 것(원안 9종) 전부 동의: multi-tenant / SaaS / billing /
문서관리시스템 / Object Storage / React rewrite / AI 자동판정 / 클라우드 통제 대량추가.
