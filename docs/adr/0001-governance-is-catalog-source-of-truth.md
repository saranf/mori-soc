# ADR-0001 — governance 모델이 통제 카탈로그의 단일 정본이다

- 상태: 채택 (v0.6)
- 관련: `docs/V06_REFACTOR_PLAN.ko.md` §4 PR2, `docs/CONTROL_MODEL.md`

## 맥락

런타임 정본이 둘이다.

```
controls/*.yaml → src/mori_soc/data/controls_catalog.json → services/control_catalog.py
gov_frameworks / gov_framework_versions / gov_control_definitions → services/control_governance.py
```

같은 통제를 두 경로로 읽으면 어느 쪽이 맞는지 말할 수 없다. 감사 증적 제품에서
"정본이 둘"은 그 자체로 결함이다.

## 결정

**governance 모델(`gov_*`)을 런타임 단일 정본으로 삼는다.**

- `controls/*.yaml` 은 런타임 정본이 아니라 **seed/content 패키지**로 역할을 바꾼다.
- `controls_catalog.json` 은 deprecated 중간 산출물로 표시한다.
- 기존 `/controls/*` API 를 즉시 죽이지 않고 `services/governance_catalog_adapter.py`
  compatibility layer 를 한 버전 유지한다. `control_catalog.py` 는 점차 얇게 만들어 v0.7 에 폐기한다.

## 근거

`services/control_governance.py` 에 이미 `plan_catalog_import()` 이 있고,
`docs/CONTROL_GOVERNANCE.md` 도 "정본을 둘로 두지 않기 위한 일방 흡수"를 명시하고 있다.
방향을 새로 정하는 것이 아니라 **이미 선언한 방향을 완주**하는 것이다.

## 결과

- 통제 조회 경로가 하나로 수렴한다.
- 기존 UI·테스트는 adapter 가 legacy shape 를 유지해 주므로 깨지지 않는다.
- 콘텐츠 저작(YAML)과 런타임 상태(DB)의 역할이 분리된다.
