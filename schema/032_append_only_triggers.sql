-- 032_append_only_triggers.sql — 감사로그·거버넌스 이벤트 원장을 DB 수준에서 append-only 로 강제.
-- 애플리케이션은 INSERT 만 한다. UPDATE/DELETE 는 트리거가 거부한다(행 삭제로 체인 앞부분을 잘라내는 것 방지).
-- TRUNCATE 는 트리거 대상이 아니다(명시적 관리 작업 — 데모 초기화 등은 TRUNCATE 를 쓴다).
-- 매 부팅 재실행돼도 안전(CREATE OR REPLACE · DROP TRIGGER IF EXISTS).
CREATE OR REPLACE FUNCTION mori_reject_append_only_change() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'append-only table %: % is not allowed', TG_TABLE_NAME, TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_ui_audit_log_append_only ON ui_audit_log;
CREATE TRIGGER trg_ui_audit_log_append_only
    BEFORE UPDATE OR DELETE ON ui_audit_log
    FOR EACH ROW EXECUTE FUNCTION mori_reject_append_only_change();

DROP TRIGGER IF EXISTS trg_ctlgov_events_append_only ON ui_control_governance_events;
CREATE TRIGGER trg_ctlgov_events_append_only
    BEFORE UPDATE OR DELETE ON ui_control_governance_events
    FOR EACH ROW EXECUTE FUNCTION mori_reject_append_only_change();
