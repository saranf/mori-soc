# ADR-0005 — rollup 은 control_definition 을 가리키는 cycle_control 행만 갱신한다

- 상태: 채택 (v0.6) · PR4 착수 시 재확인 대상
- 관련: ADR-0003, `schema/021_governance_normalized3.sql`, `src/mori_soc/api/routes/control_governance.py`

## 맥락

세부점검 판정을 통제로 roll-up 하려면 `gov_check_definitions` 에서
`gov_cycle_controls` 로 조인해야 한다. 그런데 두 쪽의 참조 방식이 다르다.

- `gov_check_definitions.control_definition_id` — `gov_control_definitions` 로의 **FK**
- `gov_cycle_controls.control_ref` — **FK 가 아닌 TEXT**

`control_ref` 는 `_require_control_ref()` 가 확인하듯 **기준 통제(control_definition)와
내부통제(organization_control) 둘 다** 가리킬 수 있다. 따라서 check → cycle_control 조인은
1:1 이 아니고, 아무 결정 없이 구현을 시작하면 조용히 틀린 행을 갱신하게 된다.

## 결정

**rollup 은 `control_ref` 가 control_definition 을 가리키는 `gov_cycle_controls` 행만
갱신한다.** organization_control 을 가리키는 행으로의 전파는 v0.7 로 미룬다.

- 갱신 대상 컬럼은 `gov_cycle_controls.evidence_status` 와 `assessment_status` 두 개다.
- 두 상태는 끝까지 분리한다 — 증적이 완비(`approved`)여도 판정은 `ineffective` 일 수 있다.
- organization_control 행은 갱신하지 않되, 조회 시 "세부점검 rollup 미적용"임을 명시한다.

## 근거

- 내부통제는 여러 기준 통제를 묶는 조직 고유 단위라, 매핑 규칙(N:M·가중)을 별도로 정의해야
  한다. 그 규칙을 정하지 않은 채 전파하면 ADR-0003 의 보수적 합산 원칙이 깨진다.
- 기준 통제 축만으로도 v0.6 목표 문장("세부점검을 증적과 연결하고 판정·조치를 남겨
  감사시점을 재현")은 충족된다.
- 조용히 틀리는 것보다 **명시적으로 범위를 좁히고 그렇다고 말하는 것**이 낫다.

## 결과

- rollup 구현이 단일하고 검증 가능한 조인 하나로 끝난다.
- 내부통제 축은 v0.7 에서 매핑 규칙과 함께 다룬다.
- UI 는 organization_control 에 대해 rollup 값을 사실인 것처럼 보여주지 않는다.
