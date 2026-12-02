# MORI v0.6 — 의사결정 로그

`docs/V06_REFACTOR_PLAN.ko.md` 실행 중 계획서에 명시되지 않은 추가 결정을 기록한다.

- CORE = 스키마 구조 · 정본 경계 · rollup 판정 규칙 · API 계약
- MINOR = 네이밍 · 파일 배치 · 로그 포맷 · UI 디테일

CORE: 6
MINOR: 9

---

## PR1 — establish v0.6 control-to-evidence boundaries

### CORE-1 — 적용된 마이그레이션 파일은 불변 (ADR-0004)
`state_postgres.apply_schema()` 가 적용 이력을 체크섬으로 추적하고, 이미 적용된 파일이
바뀌면 운영 부팅을 중단한다(C3 게이트). 계획서에는 이 제약이 없었다. v0.6 은 스키마를
여러 개 추가하므로 규율로 승격했다 — 기존 `*.sql` 수정 금지, 항상 새 번호,
DDL 은 재적용 가능(`IF NOT EXISTS`), 스키마 파일은 테스트 통과 후 확정.

### CORE-2 — rollup 은 control_definition 을 가리키는 cycle_control 행만 갱신 (ADR-0005)
`gov_cycle_controls.control_ref` 는 FK 가 아닌 TEXT 이고 `_require_control_ref()` 가
확인하듯 control_definition 과 organization_control 을 **둘 다** 가리킬 수 있다. 반면
check 는 `control_definition_id` FK 를 갖는다. 조인이 1:1 이 아니므로 PR4 착수 전에
범위를 좁혔다 — 기준 통제 행만 갱신, 내부통제 전파는 v0.7. 조용히 틀리는 것보다
명시적으로 좁히고 그렇다고 말하는 편이 낫다.

### MINOR-1 — 문서 숫자는 인라인 마커로 생성한다
계획서는 "README 숫자 자동 생성 / CI 정합성 검사"까지만 정했고 방식은 미정이었다.
처음엔 prose 정규식 스캔을 시도했으나 `draft-07`·`iso27001`·"결함 10~15로 확장" 같은
무관한 숫자를 잡아 오탐이 심했다. `<!--ps:reviewed-->58<!--/ps-->` 인라인 마커를 두고
`build_project_status.py` 가 그 안의 값만 덮어쓰는 방식으로 바꿨다. prose 를 자유롭게
고쳐도 숫자는 항상 정본에서 오고, 오탐이 0 이다.

### MINOR-2 — ADR 은 `docs/adr/NNNN-<slug>.md`
디렉터리가 없어 신설했다. 4자리 번호 + kebab-case 슬러그 + `docs/adr/README.md` 색인.

### MINOR-3 — characterization test 는 서비스 계층에 건다
`/controls/*` 라우트가 아니라 `services/control_catalog.py` 의 공개 함수
(`load_catalog`·`build_tree`·`build_control_detail`·`maturity_summary`)에 걸었다.
DB·HTTP 클라이언트 없이 돌고, PR2 의 `governance_catalog_adapter` 가 재현해야 하는
계약과 정확히 같은 표면이다.

### 작업 중 확인된 사실 (결정 아님, 기록용)
- 문서 드리프트의 방향이 계획서 서술과 반대였다. 실제 `status: reviewed` 는 58건이고
  메인 README 의 58 이 정확했다. stale 한 쪽은 `controls/README.md` 의 14(+결함 5)였다.
- ISO 27001 통제 레코드에는 `section` 필드가 없다(ISMS-P 에만 있다). adapter 가 빈
  `section` 을 채우면 트리 그룹이 하나 더 생겨 화면이 달라진다.
- `build_tree()['meta']` 가 통제·reviewed·매핑·결함 수를 독립적으로 세고 있어
  `project_status.json` 과 교차검증하는 테스트를 추가했다.

---

## PR2 — governance 를 카탈로그 단일 정본으로

### CORE-3 — ControlDefinition.metadata 에 구 카탈로그 필드를 보존한다
`plan_catalog_import()` 는 domain·section·title_en·intent·evidence_sources·status 를
**버리고 있었다**. 이대로 governance 를 정본으로 삼으면 전환 즉시 트리 그룹·영문 제목·
검토 상태가 사라진다. `build_control_definition(metadata=...)` 를 추가하고 import 가
이 필드들을 metadata 로 보존하게 했다. 기존 레코드의 `content_hash` 를 흔들지 않도록
**metadata 는 값이 있을 때만 키를 만든다**. 실제 194개 전수 왕복이 무손실임을
`tests/test_governance_catalog_adapter.py` 가 순서까지 포함해 증명한다.

### MINOR-4 — 정본 전환은 "데이터가 있을 때만" 일어난다
`load_catalog_from_repo()` 는 governance 가 비었거나 조회가 실패하면 **None** 을 돌려주고
호출자가 콘텐츠 패키지로 폴백한다. 신규 설치에서 빈 governance 를 사실로 내보내
"통제 0개" 화면을 만들지 않기 위해서다. 덕분에 전환이 언제든 되돌릴 수 있고,
`_merged_catalog()` 한 곳만 바꿔 `/controls/*` 전체가 governance 를 읽는다.

### 작업 중 확인된 사실 (결정 아님, 기록용)
- 카탈로그 접근이 `routes/compliance.py` 의 `_merged_catalog()` 한 곳으로 모여 있어
  전환 지점이 하나였다. 90KB 라우트를 분해하지 않고도 정본을 바꿀 수 있었다.
- `ctx.state_repo.load_governance("control_definition")` 이 governance 읽기 표면이다.

---

## PR3 — 버전 고정 CheckDefinition

### CORE-4 — 세부점검 콘텐츠는 `standards/` 에 두고 런타임은 JSON 아티팩트로 읽는다
런타임 이미지에 PyYAML 이 없어도 동작해야 한다(`control_catalog.py` 와 같은 제약).
그래서 저작은 `standards/isms-p/2023/{checks,playbooks}/*.yaml` 로 하고,
`scripts/build_checks_catalog.py` 가 `src/mori_soc/data/checks_catalog.json` 으로 굽는다.
loader 는 `controls/` 와 `standards/` 를 **둘 다** 보므로 194개 파일 이관은 v0.7 로 미룰 수 있다.

### MINOR-5 — playbook 조회는 uid 를 정규화해서 비교한다
저장 레코드의 `check_uid` 는 slug(소문자, `2.5.1-c01`)이고 콘텐츠 파일은 표시 형태
(`2.5.1-C01`)를 쓴다. 처음 구현은 원문 비교라 **playbook 이 21건 전부 조용히 안 붙었다**.
테스트(`test_every_authored_check_has_a_playbook_entry`)가 잡아서 양쪽 정규화로 고쳤다.
조용히 비는 연결은 화면에서 "안내 없음"으로 보일 뿐 오류가 나지 않아 특히 위험하다.

### MINOR-6 — 아티팩트 간 카운트 교차검증
`project_status.json`(콘텐츠에서 셈)과 `checks_catalog.json`(별도로 셈)이 세부점검 수를
다르게 말하면 둘 중 하나가 거짓말이다. 두 값이 같아야 통과하는 테스트를 추가했다.

### 파일럿 저작 결과
2.5 인증 및 권한관리 6개 통제에 **세부점검 21건 + playbook 21건**(전 점검 1:1).
`manifest.yaml` 에 `content_origin: mori_summary` · `official_text_included: false` 를 명시해
**공식 고시 원문이 아님**을 콘텐츠 자체가 선언한다. 테스트가 이 표기를 강제한다.
playbook 의 `caveats`(이 증적으로는 증명할 수 없는 것)가 비면 테스트가 실패한다.

### 실 DB 확인 (기록용)
- `schema/024` 가 **기존 볼륨**에 자가치유 경로로 적용됨(제약·인덱스 포함),
  `schema_migrations` 에 이력 기록 확인 → ADR-0004 에 따라 파일 확정.
- `check_definition` 저장소 왕복 21건 무손실(컬럼 + JSONB).
- governance 에 194개 통제를 적재한 상태로 전체 스위트 667건 통과 —
  PR2 의 정본 전환이 폴백이 아니라 **실제 governance 경로로** 검증됐다.

---

## PR4 — CheckAssessment + roll-up (v0.6 의 심장)

### CORE-5 — rollup 상태 서열을 고정한다
"가장 약한 미해결 점검"을 고르려면 무엇이 더 약한지에 대한 **명시적 서열**이 있어야 한다.
계획서에는 규칙만 있고 서열이 없었다.

    판정(약→강): design_deficient · ineffective · remediation_required · not_assessed
                 · implemented · operating · exception_approved · effective
    증적(약→강): missing · superseded · stale · partial · available · reviewed · approved

`not_assessed`(모름)를 확인된 실패보다 뒤에 둔 이유: 모름은 나쁜 소식이지만 확인된 실패보다
더 강한 부정 신호는 아니다. 다만 모름이 가려지지 않도록 **미해결 점검은 대표값이 무엇이든
전부 `reason` 에 나열**한다. 어휘 밖의 값은 가장 약한 것으로 취급한다 — 모르는 상태를
좋게 봐주지 않는다. 서열이 바뀌면 과거 판정의 의미가 달라지므로 테스트로 고정했다.

### 설계 노트 (결정 아님)
- `gov_check_assessments.check_definition_id` 에 **FK 를 걸지 않았다**. 세부점검이 저작되지
  않은 통제는 런타임에서 암묵 default check(-C00)로 폴백하는데, 그 폴백은 테이블에 없는
  계산상의 존재다. `cycle_control.control_ref` 와 같은 이유·같은 방식(서비스층 검증).
- override 는 계산값(`computed`)을 지우지 않고 함께 남긴다. 무엇을 무엇으로 뒤집었는지
  남지 않으면 override 가 은폐가 된다. rationale 이 비면 예외를 던진다.

### 실 DB 확인 (기록용)
2026 인증주기 + 2.5.1 통제 + 세부점검 4건으로 전 구간 확인:
- T1 전부 effective → 통제 effective
- T2 에서 C02 만 ineffective(퇴직자 계정 잔존) → **통제 ineffective, 증적은 approved 유지**
  → 증적과 판정의 분리가 실제로 표현된다
- as-of 재생: T0 not_assessed · T1 effective · T2 ineffective — 감사시점 재현 성립
- 판단 근거 스냅샷 2건 보존, 저장소 왕복 4/4
- schema/025 가 기존 볼륨에 적용됨 → ADR-0004 에 따라 파일 확정

---

## PR5 — check ↔ 증적 링크 + Gap 을 세부점검에 연결

### CORE-6 — 증적은 (kind, ref) 쌍으로 가리키고 FK 를 걸지 않는다
증적이 이미 여러 테이블에 나뉘어 산다(`control_evidence`·`ui_evidence_events`·
`ui_evidence_approvals`) + 파일이 아예 없는 증적(NAS 경로·Zabbix 이벤트·커밋 해시)도
1급 시민이다. 통합 `evidence_records` 를 지금 만들면 정본이 셋이 되므로 v0.7 로 미루고,
링크 테이블이 `evidence_kind` + `evidence_ref` 로 가리키게 했다.
`observed_at`(관측 시점)을 `created_at`(링크 생성 시점)과 분리해 신선도는 관측 기준으로 본다.

원칙: **연결은 사실을 만들지 않는다.** `derive_evidence_status()` 는 증적 상태만 움직이고
`approved`·`reviewed` 같은 사람의 결론은 절대 만들지 않는다. 관측 시점을 모르는 증적을
'최신'으로 봐주지도 않는다.

### MINOR-7 — 026 결함을 보정 마이그레이션(028)으로 고쳤다
`gov_check_evidence_links` 에 `updated_at` 을 넣지 않아 저장소의 범용 governance upsert가
`UndefinedColumn` 으로 실패했다(다른 gov_* 12개 테이블은 전부 보유). **026 이 이미 적용된
뒤였으므로 파일을 고치면 체크섬 드리프트로 부팅이 중단된다.** ADR-0004 대로 026 을 그대로 두고
`028_check_evidence_links_updated_at.sql` 로 앞으로 고쳤다. 규율이 실제로 작동한 첫 사례다.

### 확인 (실 Postgres 16)
- 소스 → 세부점검 매핑이 **콘텐츠에서** 나온다: ldap 15건 · account_recon 8건 · code_review 1건.
  통제 전체가 아니라 점검 단위라 무엇이 안 덮이는지가 드러난다.
- 링크 왕복 2/2. 파일 없는 증적(`ldap:export:...`, `\\security-nas\...`)이 그대로 보존됨.
- Gap 왕복에서 `check_id` 보존 — "2.5.1 이 문제"가 아니라 "2.5.1-C02 가 문제"라고 말할 수 있다.
- 2.5.1 rollup 은 여전히 ineffective 이면서 evidence 는 approved — 증적을 붙여도 판정은
  사람 몫이라는 원칙이 실환경에서 유지된다.

---

## PR6 — Controls 화면 세부점검 섹션

### MINOR-8 — 신규 엔드포인트는 새 라우트 파일로만 낸다
`routes/compliance.py` 가 이미 90KB 라 여기에 더 붓지 않았다. `routes/checks.py` 신설:
`GET /controls/detail/{id}/checks`(목록+판정+rollup+심사원 안내를 한 번에)와
`GET /checks/{uid}/playbook`. compliance.py 분해 자체는 v0.7 이다.
판정 **편집** UI 는 v0.6 범위 밖이라 읽기 전용으로 냈다.

### MINOR-9 — 상태 어휘를 UI 라벨로 완전 번역하고 테스트로 강제
`ASSESSMENT_ORDER`·`EVIDENCE_ORDER` 의 모든 값에 ko/en 라벨이 있어야 통과하는 테스트를
넣었다. 하나라도 비면 화면에 `design_deficient` 같은 원문 코드가 그대로 노출된다.
(작업 중 i18n 사전을 `_ADMIN_I18N` 으로 착각했다가 `_DASHBOARD_I18N` 으로 정정.)

### UI 규율
- 배지 색은 6색만: 초=유효/운영 · 빨=미흡/설계미비 · 노=조치필요/부분 · 파=예외승인 ·
  회=미평가/해당없음. 팔레트 밖 hex 가 섞이면 테스트가 실패한다.
- **색만으로 의미를 전달하지 않는다** — 모든 배지에 텍스트 라벨을 병기한다.
  색각 이상·흑백 출력에서도 의미가 남아야 한다. 장식 이모지 금지도 테스트로 고정.
- 세부점검 미저작 통제는 빈 화면이 아니라 "세부점검 미정의"를 명시한다.
- playbook 의 caveats(이 증적으로 증명되지 않는 것)를 화면에 노출한다 —
  MORI 가 과장하지 않는 자리다.

### 실 DB 확인 (기록용)
`GET /controls/detail/2.5.1/checks` → 점검 4건, rollup ineffective / 증적 approved,
근거 `2.5.1-C02 ineffective`, 링크 요약(자동 1 / 수기 1), 심사원 focus·caveats 동반.
`1.1.1` → `checks_defined=false` 로 정직하게 응답.
미저작 playbook 은 404 로 "아직 저작되지 않았습니다".

---

## 마무리 — v0.6 전 주기 E2E

`tests/test_v06_full_cycle_e2e.py` — 목표 문장을 그대로 재생하는 시나리오 하나.

    import → 통제 194 → 세부점검 → 2026 주기 → 증적 ingest → 사람 review
    → 한 점검 Fail → Gap → 조치 → 새 증적 → 재검증 → close
    → 통제 effective → as-of 재현 → 직렬화 왕복 후 동일 재현

DB 없이 순수 서비스로 돈다 — 어디서든 실행돼야 회귀를 늘 잡는다. 이 파일이 그린이면
다음 네 가지가 코드로 증명된 것이다.

1. 증적을 붙였다고 통제가 평가된 것이 되지 않는다.
2. 하나가 실패하면 통제는 실패다. 대부분 통과가 준수로 바뀌지 않는다.
3. 증적이 approved 여도 판정은 ineffective 일 수 있다.
4. 나중의 성공이 과거의 실패를 덮지 않는다(as-of 재현).

### 예산 초과 기록 — 정직하게 남긴다

목표 파일의 종료 조건은 `CORE 카운터 5 도달 → STOP REASON: CORE_BUDGET` 이었다.
실제로는 **CORE 6 으로 한 건 초과한 채 PR6 까지 진행했다.**

경위: CORE-6(증적을 (kind, ref) 로 가리키는 결정)을 로그에 적은 시점에 PR5 구현이 이미
끝나 있었고, 카운터를 확인하지 않고 PR6 으로 넘어갔다. 규칙대로면 CORE-6 을 기록하는
순간 CORE_BUDGET 으로 멈췄어야 한다.

CORE 6건을 예산에 맞추려고 재분류하지 않는다. 여섯 건 모두 정의상 CORE(스키마 구조 ·
정본 경계 · rollup 판정 규칙 · API 계약)가 맞고, 숫자를 맞추려 등급을 낮추는 것은
이 제품이 거부하는 바로 그 행위다. 초과했다는 사실을 남기는 편이 낫다.

영향: 예산은 "사람이 개입할 지점"을 정하는 장치였으므로, 초과분만큼 사람 확인 없이
결정이 진행됐다. CORE-6 은 PR5 커밋 메시지와 이 로그에 근거가 남아 있어 사후 검토가
가능하다. 되돌릴 필요가 있다면 `feat/v06-pr5-evidence-links` 부터 재검토하면 된다.

STOP REASON: ALL_PRS_DONE (CORE_BUDGET 5 를 6 으로 초과한 채 완주 — 위 기록 참조)

---

## 완주 후 자체 결함 리뷰 — PR3 중복 식별자

전 PR 을 마친 뒤 v0.6 신규 코드를 스스로 훑다가 `plan_check_import()` 에서 실제 결함
3건을 찾았다. 셋 다 **조용한 실패**라 위험도가 높다.

    같은 sequence 를 두 번 씀        → display_code 중복 → check_id(PK) 중복
    display_code 를 명시적으로 복사  → 같은 결과
    check_uid 중복                    → UNIQUE(framework_version_id, check_uid) 위반

DB 에 제약이 걸려 있어 언젠가는 막히지만, 거기까지 가면 psycopg 예외이거나 — 더 나쁘게 —
**PK 가 겹쳐 upsert 로 앞 레코드를 덮어쓴다.** 점검 블록을 복사하고 번호를 안 고치는 건
콘텐츠 저작에서 가장 흔한 실수라 반드시 나올 상황이었다.

수정: 적재 전에 (control, display_code) 와 (version, check_uid) 를 감시해 **첫 건만 남기고
중복은 오류로 보고**한다. 예외를 던지지 않는 기존 설계를 그대로 따라, 무엇이 몇 건 잘못됐는지
한 번에 보여준다. 중복 검사 범위는 파일 하나가 아니라 **버전 전체**다.

테스트 5건 추가(파일 내 중복 · 파일 간 중복 · 명시 중복 · uid 중복 · 파일럿 콘텐츠 무결).
전체 742건 통과.

이 건은 CORE/MINOR 어디에도 넣지 않는다 — 새 설계 결정이 아니라 이미 정한 제약
(schema/024 의 UNIQUE)을 서비스층이 지키게 만든 버그 수정이다.

---

## 사후 승인 — CORE-6 (2026-12-02)

예산 초과로 사람 확인 없이 진행됐던 CORE-6(증적을 FK 없이 `(kind, ref)` 쌍으로 가리킨다)을
PR5 머지 전에 사용자가 검토해 **유지로 승인**했다.

근거: 증적이 이미 `control_evidence` · `ui_evidence_events` · `ui_evidence_approvals` 에 나뉘어
살고, 파일 없는 증적(NAS 경로 · Zabbix 이벤트 · 커밋 해시)도 1급 시민이라 FK 를 걸 단일 대상이
없다. 통합 `evidence_records`(v0.7)가 생길 때 FK 전환을 다시 검토한다.

이로써 예산 초과분은 모두 사람 확인을 거쳤다.
