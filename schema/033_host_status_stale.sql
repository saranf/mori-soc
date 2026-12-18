-- 033 — hosts.status 에 'stale' 허용
-- Zabbix 웹 시나리오 결과가 신선도 기준보다 오래되면 online/offline 대신 stale 로 저장한다
-- (오래된 성공을 "온라인"으로 보여 주지 않기 위해). 재실행 안전(idempotent): DROP 후 재생성.

ALTER TABLE hosts DROP CONSTRAINT IF EXISTS hosts_status_check;
ALTER TABLE hosts ADD CONSTRAINT hosts_status_check
    CHECK (status IN ('online', 'offline', 'unknown', 'stale'));
