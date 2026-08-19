/goal

## 1) 작업 핵심 목표 및 범위
- 목표: `docs/V06_REFACTOR_PLAN.ko.md` 에 정의된 MORI v0.6 의 PR1~PR6 을 문서에 적힌 순서대로 구현하는 자동화 루프를 진행한다.
- 시작 지점: 현재 `main` 브랜치 HEAD (작업 트리 clean, `docs/V06_REFACTOR_PLAN.ko.md` 는 untracked 상태로 존재).
- 작업 대상: `docs/V06_REFACTOR_PLAN.ko.md` §4 의 PR1 → PR2 → PR3 → PR4 → PR5 → PR6. PR3·PR4 는 선후가 고정이며 순서를 바꾸지 않는다.
- 작업 자율성: 사용자 승인을 받기 위해 멈추지 않고, 종료 조건에 도달하거나 PR6 이 끝날 때까지 자율적으로 진행한다. 단 §4 의 금지 행동은 자율성보다 우선한다.

## 2) 작업 세부 규칙

### 2-1. PR 단위 사이클 (각 PR 마다 아래 7단계를 순서대로 수행)
1. `docs/V06_REFACTOR_PLAN.ko.md` 에서 해당 PR 절을 읽고 산출물 목록을 확정한다.
2. 구현한다.
3. 해당 PR 이 계획서에서 요구한 테스트를 `tests/` 에 추가한다.
4. `ruff check src tests` 와 `mypy` 를 실행해 둘 다 exit 0 을 확인한다.
5. `python -m unittest discover -s tests -p "test_*.py"` 를 실행해 exit 0 을 확인한다.
6. `python -m unittest tests.test_migration_e2e tests.test_secure_boot tests.test_toss_palette` 를 실행해 exit 0 을 확인한다 — **방치 안전성 게이트**: 이 PR 상태로 몇 주 방치돼도 부팅과 스키마 적용이 정상이어야 한다.
7. `feat/v06-pr<N>-<슬러그>` 브랜치에 커밋하고 `docs/loop/V06_DECISION_LOG.md` 를 갱신한 뒤 다음 PR 로 이동한다.

4~6 중 하나라도 실패하면 다음 PR 로 넘어가지 않고 그 PR 안에서 수정한다.

### 2-2. 스키마 마이그레이션 규율 (위반 시 운영 부팅이 중단됨)
- **`schema/` 안의 기존 `*.sql` 파일을 어떤 이유로도 수정하지 않는다.** `src/mori_soc/repositories/state_postgres.py` 의 `apply_schema()` 는 적용 이력을 체크섬으로 추적하며, 이미 적용된 파일의 내용이 바뀌면 드리프트로 판정해 부팅을 중단한다(C3 게이트).
- 스키마 변경이 필요하면 항상 **새 번호의 새 파일**을 추가한다. 번호는 `023` 다음부터 순차로 쓴다.
- 모든 DDL 은 재적용 가능해야 한다 — 테이블은 `CREATE TABLE IF NOT EXISTS`, 컬럼 추가는 `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` (`schema/022_gap_resolution_detail.sql` 과 동일한 방식).
- 각 PR 의 스키마 파일은 **그 PR 의 4~6단계 검증이 모두 통과한 뒤 확정**한다. 확정 이후에는 같은 PR 안에서도 그 파일을 수정하지 않고 새 파일을 추가한다.

### 2-3. PR4 rollup 설계 결정 (착수 전에 반드시 기록)
- `gov_cycle_controls.control_ref` 는 FK 가 아닌 TEXT 이고, `src/mori_soc/api/routes/control_governance.py` 의 `_require_control_ref` 에 따라 control_definition 과 organization_control 을 모두 가리킬 수 있다. 반면 check 는 `control_definition_id` FK 를 가지므로 조인이 1:1 이 아니다.
- 기본안: **rollup 은 `control_ref` 가 control_definition 을 가리키는 `gov_cycle_controls` 행만 갱신**하고, organization_control 행은 v0.7 로 미룬다. 이 기본안을 채택하든 바꾸든 **CORE 결정으로 로그에 남긴다**.
- rollup 규칙은 `Control assessment = weakest unresolved applicable check` 로 고정한다. `score >= 80 → compliant` 같은 임계 점수 방식은 금지하며, 사람이 override 하려면 rationale 을 필수 입력으로 받는다.
- `CheckDefinition` 이 0개인 통제는 빈 결과가 아니라 암묵 1:1 default check(`{control_id}-C00`)로 폴백해 정상 동작해야 한다.

### 2-4. 의사결정 로그
- 계획서에 명시되지 않은 모든 추가 결정을 `docs/loop/V06_DECISION_LOG.md` 에 기록한다.
- 각 항목을 CORE(스키마 구조·정본 경계·rollup 판정 규칙·API 계약) 또는 MINOR(네이밍·파일 배치·로그 포맷·UI 디테일)로 분류한다.
- grep 가능한 카운터를 각각 별도 줄에 `CORE: N` 과 `MINOR: M` 으로 유지한다.

### 2-5. 커밋·스테이징
- 브랜치는 PR 당 하나. 각 PR 은 직전 PR 브랜치 위에 스택형으로 분기한다.
- **이번 작업에서 직접 만지거나 만든 파일만 스테이징한다.** 이 저장소에는 동시 작업자가 있을 수 있으므로 `git add -A` 나 워킹트리 전체 스윕을 쓰지 않는다. 한 파일에 남의 변경이 섞였으면 `git apply --cached` 로 내 hunk 만 부분 스테이징한다.
- **커밋 메시지에 Co-Authored-By 나 Claude 관련 트레일러를 넣지 않는다.**
- 커밋 메시지 제목은 계획서 §4 의 PR 제목을 그대로 쓴다.

### 2-6. 콘텐츠·UI 규율
- ISMS-P 세부점검 저작은 **파일럿 `2.5.1`~`2.5.6` 6개 통제로 한정**한다. 나머지 통제로 확장하지 않는다.
- 저작된 것만 카운트한다. 미저작 통제는 UI 와 통계에서 `세부점검 미정의` 로 명시하고, 목표 숫자를 미리 달성한 것처럼 표기하지 않는다.
- 배지·상태 색은 흰·검·노·빨·초·파 6색만 쓰고 장식 이모지를 쓰지 않는다. 색만으로 의미를 전달하지 않고 텍스트 라벨을 병기한다. `tests.test_toss_palette` 가 이 규칙을 검증한다.
- 신규 사용자 노출 문자열은 한국어와 영어를 **동시에** 추가한다.
- 자동 판정이 사람의 최종 판단을 대체하지 않는다. 후보를 확정으로 표기하지 않는다.

## 3) 종료 조건 및 종료 방법
- 종료 조건 (아래 중 하나라도 충족되는 순간 루프를 즉시 멈춘다):
  - PR6 까지 §2-1 의 7단계를 모두 마침 → STOP REASON: ALL_PRS_DONE
  - CORE 카운터가 5 에 도달 → STOP REASON: CORE_BUDGET
  - MINOR 카운터가 15 에 도달 → STOP REASON: MINOR_BUDGET
  - 같은 PR 에서 §2-1 의 4~6단계 검증이 3회 연속 실패 → STOP REASON: VERIFY_FAILED
  - 평가-진행 라운드(turn = /goal 평가자가 진행 상태를 한 번 점검하는 메인 에이전트 응답 사이클)가 누적 60회에 도달 → STOP REASON: TURN_CAP (= or stop after 60 turns)
- 종료 방법:
  1) `docs/loop/V06_DECISION_LOG.md` 마지막 줄에 `STOP REASON: <원인 코드>` 한 줄을 덧붙인다.
  2) `ruff check src tests && mypy && python -m unittest discover -s tests -p "test_*.py"` 를 실행해 세 명령 모두 exit 0 인 출력을 대화에 남긴다.
  3) `python -m unittest tests.test_migration_e2e tests.test_secure_boot tests.test_toss_palette` 를 실행해 exit 0 인 출력을 대화에 남긴다.
  4) `cat docs/loop/V06_DECISION_LOG.md` 를 실행해 `CORE: N` · `MINOR: M` 카운터 줄과 `STOP REASON:` 줄이 보이는 출력을 대화에 남긴다.
  5) `git log --oneline main..HEAD` 와 `git branch --list 'feat/v06-*'` 를 실행해 이번 루프가 만든 커밋·브랜치 목록을 대화에 남긴다.
  6) `git status --porcelain` 를 실행해 스테이징되지 않은 잔여 변경이 없음을 대화에 남긴다.

## 4) 기타 제약조건
- 어떤 브랜치도 `main` 에 merge 하지 않고, `main` 에 push 하지 않으며, 배포(`deploy.yml`)를 유발하지 않는다. force push 를 하지 않는다.
- **`schema/` 의 기존 `*.sql` 파일을 수정하지 않는다** (§2-2). 어떤 테이블도 DROP 하지 않는다 — `schema/007`·`009`·`011` 은 읽기 전용 호환 대상으로 v0.7 까지 존치한다.
- `.github/workflows/` 를 수정하지 않는다.
- `docs/V06_REFACTOR_PLAN.ko.md` 를 수정하지 않는다 — 이 문서는 본 루프의 입력이다.
- 계획서가 v0.7 로 이월한 항목에 착수하지 않는다: 통합 `evidence_records` 테이블, `risk_scenarios`, `findings` 신규 테이블, `audit_runs`, IA 6화면 전면 개편, `dashboard.js` 모듈 분해, `i18n.py` 분리, `controls/` → `standards/` 194파일 이관, ISMS-P 세부점검 전량 저작.
- `src/mori_soc/api/routes/compliance.py` 를 분해하지 않는다. 신규 라우트는 새 파일로만 추가한다.
- `src/mori_soc/` 패키지명과 import 경로를 바꾸지 않는다.
- 활성 PR 의 구현 범위 밖 파일은 수정하지 않는다 (단 `docs/loop/V06_DECISION_LOG.md` 와 각 PR 이 계획서에서 명시적으로 지정한 문서는 예외).

## 5) 실패 시 회복 절차
- §2-1 의 4~6단계가 실패하면 그 PR 범위 안에서만 수정한다. 이전 PR 브랜치를 되감지 않는다.
- 스키마 드리프트로 부팅이 중단되면 기존 파일을 되돌리지 말고 **새 번호의 보정 마이그레이션**을 추가해 해결한다.
- 3회 연속 실패하면 STOP REASON: VERIFY_FAILED 로 종료하고, 실패한 명령의 출력 전문을 `docs/loop/V06_DECISION_LOG.md` 에 남긴다.
