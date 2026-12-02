-- 025_check_assessments.sql — 인증주기별 세부점검 판정(v0.6 PR4). v0.6 의 심장.
--
-- 왜 별도 테이블인가: gov_cycle_controls 가 통제 단위 상태를 갖는다면, 여기는 그 아래
-- **세부점검 단위**의 판정이다. 통제 하나에 독립적인 확인 사항이 여럿 있으므로
-- "부분적으로 되고 있다"를 표현하려면 이 층이 있어야 한다(docs/CHECK_MODEL.md).
--
-- 핵심 설계: evidence_status 와 assessment_status 를 **끝까지 분리**한다.
--   evidence_status   = 증적이 갖춰졌는가  (사실)
--   assessment_status = 통제가 작동한다고 볼 것인가 (사람 판단)
-- 둘을 한 필드로 합치면 "증적은 완벽한데 통제는 작동하지 않는다"를 표현할 방법이 없다.
-- 019~021 과 같은 패턴: 원본 레코드 전체는 metadata JSONB, 조회·무결성 필드만 컬럼으로.
CREATE TABLE IF NOT EXISTS gov_check_assessments (
    check_assessment_id   TEXT PRIMARY KEY,
    cycle_id              TEXT NOT NULL
        REFERENCES gov_assurance_cycles(cycle_id) ON DELETE RESTRICT,
    cycle_control_id      TEXT NOT NULL
        REFERENCES gov_cycle_controls(cycle_control_id) ON DELETE RESTRICT,
    -- check_definition_id 는 FK 를 걸지 않는다. 세부점검이 저작되지 않은 통제는 런타임에서
    -- 암묵 1:1 default check(-C00)로 폴백하는데, 그 폴백은 gov_check_definitions 에
    -- 저장되지 않는 계산상의 존재이기 때문이다(docs/CHECK_MODEL.md §5).
    -- 실재하는 정의를 가리키는지는 서비스층이 검증한다(cycle_control.control_ref 와 같은 방식).
    check_definition_id   TEXT NOT NULL,
    applicability         TEXT,
    assessment_status     TEXT,
    evidence_status       TEXT,
    assignee              TEXT,
    reviewer              TEXT,
    due_date              TEXT,
    assessment_note       TEXT,
    reviewed_at           TEXT,
    reviewed_by           TEXT,
    revision              INTEGER NOT NULL DEFAULT 0,
    metadata              JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- 한 주기의 한 점검은 하나의 판정만 갖는다.
    UNIQUE (cycle_id, check_definition_id)
);

CREATE INDEX IF NOT EXISTS ix_gov_check_assessments_cycle_control
    ON gov_check_assessments (cycle_control_id);
CREATE INDEX IF NOT EXISTS ix_gov_check_assessments_cycle
    ON gov_check_assessments (cycle_id, assessment_status);

COMMENT ON TABLE gov_check_assessments IS
    '인증주기별 세부점검 판정(v0.6). 증적 상태와 판정 상태를 분리 보관하고 history 로 as-of 재현한다.';
COMMENT ON COLUMN gov_check_assessments.evidence_status IS
    '증적이 갖춰졌는가 — 사실. assessment_status 와 독립이다.';
COMMENT ON COLUMN gov_check_assessments.assessment_status IS
    '통제가 작동한다고 볼 것인가 — 사람 판단. 증적이 approved 여도 ineffective 일 수 있다.';
