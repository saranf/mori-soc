# CHECK_MODEL — 세부점검·판정 축

통제(Control)가 "관리 기준"이라면 세부점검(Check)은 **실제 평가 단위**다.
통제·거버넌스 축은 [CONTROL_MODEL.md](./CONTROL_MODEL.md) 를 참조한다.

## 1. 왜 통제만으로는 부족한가

ISMS-P 통제 하나는 여러 개의 독립적인 확인 사항을 담고 있다.

```
2.5.1 사용자 계정 관리
  ├─ 계정 발급이 승인 후 수행되는가
  ├─ 퇴직자 계정이 회수되는가
  ├─ 권한이 주기적으로 검토되는가
  └─ 계정 관리 이력이 남는가
```

이걸 통제 하나로 판정하면 "부분적으로 되고 있다"를 표현할 수 없다.
그래서 평가 단위를 세부점검으로 내린다.

## 2. 계층

```
ControlDefinition            기준 통제        ← 관리 기준
 └─ CheckDefinition          세부점검         ← 실제 평가 단위, 버전 안에서 immutable
     └─ CheckAssessment      인증주기의 판정   ← 사람 판단
         ├─ EvidenceRecord   무엇으로 증명했는가
         ├─ Human Review     누가 언제 판단했는가
         └─ Finding(Gap)     무엇을 조치해야 하는가
```

`CheckDefinition` 은 `ControlDefinition` 과 마찬가지로 **FrameworkVersion 안에서 불변**이다.
바뀌면 새 버전이다.

## 3. 두 상태를 분리한다

`CheckAssessment` 는 서로 다른 두 상태를 **각각** 가진다.

| 필드 | 묻는 것 | 성격 |
|------|---------|------|
| `evidence_status` | 증적이 갖춰졌는가 | **사실** — 수집 결과 |
| `assessment_status` | 통제가 작동한다고 볼 것인가 | **판단** — 사람 |

이 조합이 가능해야 한다.

```
evidence_status   = approved      증적은 완벽히 갖춰졌다
assessment_status = ineffective   그런데 통제는 작동하지 않는다
```

예: 계정 목록과 승인 기록이 모두 제출되었지만(증적 완비), 대사해 보니 승인일보다
계정 생성일이 빠른 건이 다수 발견된 경우(판정 실패). 두 상태를 한 필드로 합치면
이 사실을 표현할 방법이 없다.

## 4. Roll-up — 328 에서 101 로

**통제 판정 = 적용 대상 점검 중 가장 약한 미해결 점검**
([ADR-0003](./adr/0003-control-rollup-is-weakest-link.md)).

```
2.5.1 접근권한 관리
  C01 effective
  C02 ineffective
  C03 partial (증적 불충분)
  C04 not_applicable
```

```json
{
  "control": "2.5.1",
  "evidence_status": "partial",
  "assessment_status": "remediation_required",
  "checks": { "effective": 1, "ineffective": 1, "partial": 1, "not_applicable": 1 },
  "reason": ["C02 ineffective", "C03 evidence incomplete"]
}
```

지키는 것:

- 임계 점수(`score >= 80 → compliant`)를 쓰지 않는다.
- `not_applicable` 은 계산에서 빼되 **제외 사유를 남긴다**.
- 사람이 override 하려면 **rationale 이 필수**다.
- 결과에는 항상 **왜 그렇게 판정됐는지(`reason`)** 를 함께 낸다.
- 갱신 대상은 `control_ref` 가 control_definition 을 가리키는 `gov_cycle_controls` 행이다
  ([ADR-0005](./adr/0005-rollup-join-targets-control-definitions.md)).

## 5. 세부점검이 없는 통제

세부점검 저작은 통제마다 순차적으로 이뤄지므로, 대부분의 통제는 한동안 check 가 0개다.
이때 빈 화면이 되면 안 된다.

**암묵 1:1 default check** (`{control_id}-C00`) 로 폴백해 통제 자체를 단일 점검으로 취급한다.
UI 와 통계에서는 `세부점검 미정의` 로 명시한다 — **저작된 것만 카운트하고,
목표 숫자를 미리 달성한 것처럼 표기하지 않는다.**

## 6. 자동증적은 Control 이 아니라 Check 에 붙는다

v0.6 의 가장 큰 구조 변화다.

```
이전:  Fleet/Zabbix → Control evidence
이후:  Fleet/Zabbix → EvidenceRecord → CheckAssessment → (roll-up) → CycleControl
```

이렇게 하면 **자동화가 왜 그 통제를 입증하는지** 설명할 수 있다.

```
1.2.1 정보자산 식별
  C01 서버 자산 식별        ← Zabbix inventory
  C02 사용자 단말 식별      ← Fleet inventory
  C03 미관리 자산 식별      ← Zabbix × Fleet 대사
  C04 담당자·중요도 현행화  ← MORI asset-owner ledger
```

통제에 뭉뚱그려 붙으면 "Zabbix 가 있으니 자산식별 통제 충족"이라는 비약이 생긴다.
점검 단위로 붙으면 무엇이 덮이고 무엇이 안 덮이는지 드러난다.

## 7. Evidence Playbook — 콘텐츠가 본체

세부점검마다 "심사원이 실제로 무엇을 보는가"를 콘텐츠로 쌓는다.
DB 스키마보다 이 콘텐츠의 가치가 더 클 수 있다.

```yaml
control: "2.5.1"
checks:
  - check_uid: "2.5.1-C01"
    auditor_focus:
      ko: "계정 발급이 적절한 승인 후 수행되는지 확인"
    good_evidence:
      - "계정 신청·승인 기록"
      - "실제 LDAP 계정"
      - "승인자와 생성시각의 대사 결과"
    automated_sources: [ldap, account_reconciliation]
    manual_evidence: ["계정관리대장"]
    common_defects:
      - "승인일보다 계정 생성일이 빠름"
      - "퇴직자 계정 잔존"
    auditor_questions:
      - "최근 입사자 3명의 계정 발급 기록을 보여주세요."
    caveats:
      - "현재 계정 목록만으로 과거 승인 적정성을 증명할 수 없음."
```

`caveats` 가 특히 중요하다 — **이 증적으로는 증명할 수 없는 것**을 명시하는 자리다.
MORI 가 "문서를 올려주세요" 제품이 아니라 "이 주장을 무엇으로 증명했는가" 제품인 이유다.
