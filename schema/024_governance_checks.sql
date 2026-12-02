-- 024_governance_checks.sql — 세부점검 정의(v0.6 PR3). ISMS-P 통제 아래의 실제 평가 단위.
--
-- 왜 필요한가: 통제 하나에는 서로 독립적인 확인 사항이 여러 개 들어 있어(계정 발급 승인,
-- 퇴직자 회수, 권한 정기검토…) 통제 단위로만 판정하면 "부분적으로 되고 있다"를 표현할 수
-- 없다. 평가 단위를 세부점검으로 내린다. 자세한 배경은 docs/CHECK_MODEL.md.
--
-- CheckDefinition 은 ControlDefinition 과 마찬가지로 **FrameworkVersion 안에서 불변**이다.
-- 내용이 바뀌면 새 버전이지 같은 레코드를 고치는 것이 아니다.
-- 019~021 과 같은 패턴: 원본 레코드 전체는 metadata JSONB 에 두고, 조회·무결성에 필요한
-- 필드만 컬럼으로 승격한다.
CREATE TABLE IF NOT EXISTS gov_check_definitions (
    check_id              TEXT PRIMARY KEY,
    framework_version_id  TEXT NOT NULL
        REFERENCES gov_framework_versions(framework_version_id) ON DELETE RESTRICT,
    control_definition_id TEXT NOT NULL
        REFERENCES gov_control_definitions(control_id) ON DELETE RESTRICT,
    -- check_uid: 표시번호가 바뀌어도 이어지는 개념적 계보 식별자(control_uid 와 같은 역할).
    check_uid             TEXT NOT NULL,
    -- display_code: 통제 안에서의 표시번호. 예) 2.5.1-C01
    display_code          TEXT NOT NULL,
    -- sequence: 통제 안에서의 표시 순서. 심사 흐름 순서를 콘텐츠가 정한다.
    sequence              INTEGER NOT NULL DEFAULT 0,
    title                 TEXT,
    -- question_text: 심사원이 실제로 묻는 형태의 문장. 통제 제목과 다르다.
    question_text         TEXT,
    -- 아래 JSONB 4종은 서비스층이 구조를 검증한다(스키마는 담기만 한다).
    --   interpretations       official / mori_summary / org_interpretation / operation_guide
    --   applicability_rule    이 점검이 언제 적용 대상인지(범위·조건)
    --   evidence_requirements 기준상 무엇을 봐야 하는가 (조직의 EvidenceContract 와 별개)
    --   automation_candidates 어떤 기술 소스가 이 점검을 뒷받침할 수 있는가(후보이지 확정 아님)
    interpretations       JSONB NOT NULL DEFAULT '{}'::jsonb,
    applicability_rule    JSONB NOT NULL DEFAULT '{}'::jsonb,
    evidence_requirements JSONB NOT NULL DEFAULT '{}'::jsonb,
    automation_candidates JSONB NOT NULL DEFAULT '[]'::jsonb,
    content_hash          TEXT,
    metadata              JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- 한 버전 안에서 계보 식별자는 유일하다.
    UNIQUE (framework_version_id, check_uid),
    -- 한 통제 안에서 표시번호는 유일하다.
    UNIQUE (control_definition_id, display_code)
);

CREATE INDEX IF NOT EXISTS ix_gov_checks_control
    ON gov_check_definitions (control_definition_id, sequence);
CREATE INDEX IF NOT EXISTS ix_gov_checks_version
    ON gov_check_definitions (framework_version_id);

COMMENT ON TABLE gov_check_definitions IS
    'ISMS-P 등 인증기준의 세부점검 정의(v0.6). 통제=관리 기준, 세부점검=실제 평가 단위. 버전 안에서 불변.';
COMMENT ON COLUMN gov_check_definitions.evidence_requirements IS
    '기준상 무엇을 봐야 하는가. 조직이 실제로 무엇을 어떤 주기로 증적화할지는 gov_evidence_contracts 가 따로 정한다.';
COMMENT ON COLUMN gov_check_definitions.automation_candidates IS
    '자동 증적 후보 소스. 후보이지 확정이 아니다 — 연결 여부는 사람이 판단한다.';
