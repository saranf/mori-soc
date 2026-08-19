# ADR — 아키텍처 결정 기록

되돌리기 어렵거나, 나중에 "왜 이렇게 했지?"가 반드시 나올 결정만 남긴다.
각 문서는 맥락 → 결정 → 근거 → 결과 순서다.

| # | 결정 | 상태 |
|---|------|------|
| [0001](0001-governance-is-catalog-source-of-truth.md) | governance 모델이 통제 카탈로그의 단일 정본 | 채택 (v0.6) |
| [0002](0002-legacy-catalog-tables-retained-until-v07.md) | 구 카탈로그 테이블은 v0.7 까지 존치 (DROP 금지) | 채택 (v0.6) |
| [0003](0003-control-rollup-is-weakest-link.md) | 통제 판정 = 가장 약한 미해결 점검 (임계 점수 금지) | 채택 (v0.6) |
| [0004](0004-schema-migrations-are-immutable.md) | 적용된 마이그레이션 파일은 불변 | 채택 (v0.6) |
| [0005](0005-rollup-join-targets-control-definitions.md) | rollup 은 control_definition 행만 갱신 | 채택 (v0.6) |
