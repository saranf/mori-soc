# CONTROL_MODEL — 통제·거버넌스 축

MORI 가 "지켜야 할 기준"을 어떻게 모델링하는지 정의한다.
세부점검·판정 축은 [CHECK_MODEL.md](./CHECK_MODEL.md), 운영 절차는
[CONTROL_GOVERNANCE.md](./CONTROL_GOVERNANCE.md) 를 참조한다.

## 1. 두 개의 축

통제에는 성격이 다른 두 축이 있고, 섞으면 둘 다 망가진다.

| 축 | 무엇인가 | 누가 정하는가 | 바뀌는가 |
|----|----------|---------------|----------|
| **기준 통제** (ControlDefinition) | 인증기준이 요구하는 항목 | 인증기관 (ISMS-P·ISO) | 버전 안에서 **불변** |
| **내부 통제** (OrganizationControl) | 우리 조직이 실제로 운영하는 통제 | 우리 조직 | 계속 바뀜 |

기준 통제를 조직이 고칠 수 있게 하면 "우리가 기준을 바꿨다"가 되어 증적의 의미가 사라진다.
반대로 내부 통제를 기준에 고정하면 조직의 실제 운영을 표현할 수 없다. 그래서 분리한다.

## 2. 계층

```
Framework                     ISMS-P · ISO 27001
 └─ FrameworkVersion          2023 · 2022        ← 버전 단위로 고정
     └─ ControlDefinition     기준 통제           ← 버전 안에서 immutable
         └─ CheckDefinition   세부점검            ← CHECK_MODEL.md

OrganizationControl           우리 조직의 통제
 ├─ mapped Controls           어떤 기준 통제를 충족하는가 (N:M)
 ├─ EvidenceContract          무엇을 어떤 주기로 증적화할 것인가
 └─ EvidenceMapping           어느 기술 소스가 그 증적을 만드는가
```

## 3. 정본

**런타임 정본은 governance 테이블(`gov_*`)이다** ([ADR-0001](./adr/0001-governance-is-catalog-source-of-truth.md)).

```
controls/ · standards/  (콘텐츠 저작)
        ↓ import
gov_frameworks → gov_framework_versions → gov_control_definitions   ← 런타임 정본
        ↓
API · UI · Reports
```

- `controls/*.yaml` 은 런타임 정본이 아니라 **seed/content 패키지**다.
- `src/mori_soc/data/controls_catalog.json` 은 deprecated 중간 산출물이다.
- 기존 `/controls/*` API 는 `governance_catalog_adapter` 를 통해 legacy shape 를 유지한다.
- 구 테이블(`schema/007`·`009`·`011`)은 v0.7 까지 존치한다 ([ADR-0002](./adr/0002-legacy-catalog-tables-retained-until-v07.md)).

## 4. EvidenceContract — 조직이 정하는 증적 규칙

`CheckDefinition.evidence_requirements`(기준상 무엇을 봐야 하는가)와
`EvidenceContract`(우리 조직은 실제로 무엇을 어떤 주기로 증적화하기로 했는가)는
**역할이 다르므로 둘 다 존치한다**.

```
기준이 요구:  "권한 정기검토 증적이 필요하다"

우리 EvidenceContract:
  frequency        매월
  allowed_sources  LDAP export
  minimum_coverage privileged 계정 100%
  reviewer         security 역할 필수
  maximum_age_days 35
```

기준은 "무엇을", 계약은 "얼마나 자주·누가·어디까지"를 정한다.

## 5. 인증주기 (AssuranceCycle)

```
AssuranceCycle              2026 인증주기
 ├─ ScopeSnapshot           범위 동결 — 이 시점의 자산·서비스
 ├─ CycleControl            이 주기에서 평가할 통제
 │   ├─ evidence_status     증적이 갖춰졌는가        (사실)
 │   └─ assessment_status   통제가 작동한다고 보는가  (사람 판단)
 └─ AuditSnapshot           감사시점 재현용 스냅샷
```

`evidence_status` 와 `assessment_status` 는 **끝까지 분리한다**.
증적이 `approved` 여도 판정은 `ineffective` 일 수 있다 — 증거가 완벽한 것과
통제가 잘 작동하는 것은 전혀 다른 사실이기 때문이다.

## 6. 지키는 규칙

- 기준 통제는 버전 안에서 immutable. 바뀌면 새 FrameworkVersion 이다.
- 정본은 하나. 같은 통제를 두 경로로 읽지 않는다.
- 증적 상태와 판정 상태를 한 필드로 합치지 않는다.
- 시스템이 스스로 "준수"를 확정하지 않는다. 판정 주체는 항상 사람이다.
