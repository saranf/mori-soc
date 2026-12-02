-- 027_gaps_check_ref.sql — 기존 Gap 워크플로를 세부점검에 연결(v0.6 PR5).
--
-- v0.6 는 findings 신규 테이블을 만들지 않는다. ui_gaps 가 이미
-- candidate → confirmed → remediation → resolved 상태기계와 assignee·due_date·
-- evidence_ref·history·resolution_detail 을 갖추고 있어 신규 테이블은 순수 중복이다.
-- 필요한 건 "이 조치가 어느 세부점검에서 나왔는가" 한 가지뿐이므로 컬럼 하나만 더한다.
--
-- ADR-0004: 이미 적용된 016/022 를 고치지 않고 새 번호로 추가한다.
-- 기존 볼륨에도 적용되도록 IF NOT EXISTS.
ALTER TABLE ui_gaps ADD COLUMN IF NOT EXISTS check_id TEXT;

CREATE INDEX IF NOT EXISTS idx_gaps_check ON ui_gaps (check_id);

COMMENT ON COLUMN ui_gaps.check_id IS
    '이 Gap 이 나온 세부점검(gov_check_definitions.check_id). 통제 단위(control_id)보다 좁은 출처.';
