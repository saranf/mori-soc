-- 026_check_evidence_links.sql — 세부점검 판정 ↔ 증적 연결(v0.6 PR5).
--
-- v0.6 는 통합 evidence_records 테이블을 만들지 않는다. 이미 증적이 여러 테이블에 나뉘어
-- 살고 있어서(control_evidence·ui_evidence_events·ui_evidence_approvals) 통합 테이블을
-- 지금 추가하면 정본이 셋이 된다. 목표 문장("세부점검을 실제 기술증적과 연결")은
-- **연결만으로** 충족되므로 링크 테이블만 둔다. 통합은 v0.7.
--
-- 그래서 evidence 쪽에는 FK 를 걸지 않고 (kind, ref) 쌍으로 가리킨다.
-- kind 가 어느 저장소인지 말하고 ref 가 그 안의 식별자다.
CREATE TABLE IF NOT EXISTS gov_check_evidence_links (
    link_id             TEXT PRIMARY KEY,
    check_assessment_id TEXT NOT NULL
        REFERENCES gov_check_assessments(check_assessment_id) ON DELETE CASCADE,
    -- evidence_kind: control_evidence | evidence_event | evidence_approval | live_observation
    --                | file_reference | manual_statement | scan_result
    -- 파일이 반드시 있어야 하는 제품이 아니다. NAS 경로·Zabbix 이벤트·커밋 해시도 증적이다.
    evidence_kind       TEXT NOT NULL,
    evidence_ref        TEXT NOT NULL,
    -- role: primary(이 점검을 직접 입증) | supporting(보강) | contextual(맥락)
    -- "재사용 가능 ≠ 충분함" — 같은 증적이 다른 점검에서는 supporting 일 수 있다.
    role                TEXT NOT NULL DEFAULT 'supporting',
    -- 증적 자체의 관측 시점. 링크 생성 시점(created_at)과 다르다 —
    -- 어제 만든 링크가 3년 전 관측을 가리킬 수 있고, 신선도는 관측 시점으로 판단한다.
    observed_at         TEXT,
    content_hash        TEXT,
    note                TEXT,
    metadata            JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by          TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- 같은 증적을 같은 점검에 두 번 붙이지 않는다.
    UNIQUE (check_assessment_id, evidence_kind, evidence_ref)
);

CREATE INDEX IF NOT EXISTS ix_check_evidence_links_assessment
    ON gov_check_evidence_links (check_assessment_id, role);
CREATE INDEX IF NOT EXISTS ix_check_evidence_links_ref
    ON gov_check_evidence_links (evidence_kind, evidence_ref);

COMMENT ON TABLE gov_check_evidence_links IS
    '세부점검 판정과 증적의 연결(v0.6). 증적 저장소가 여럿이라 FK 대신 (kind, ref) 로 가리킨다.';
COMMENT ON COLUMN gov_check_evidence_links.role IS
    'primary/supporting/contextual — 같은 증적도 점검에 따라 역할이 다르다(재사용 가능 != 충분함).';
