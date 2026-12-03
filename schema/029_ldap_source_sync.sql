-- 029 — ldap 를 source_syncs 소스로 허용
-- LDAP 동기화 폴러는 SourceSync(source='ldap') 를 기록하는데 CHECK 제약이 막아 worker 가
-- CheckViolation 으로 종료됐다. 재실행 안전(idempotent): 기존 제약을 DROP 후 재생성.

ALTER TABLE source_syncs DROP CONSTRAINT IF EXISTS source_syncs_source_check;
ALTER TABLE source_syncs ADD CONSTRAINT source_syncs_source_check
    CHECK (source IN ('fleet', 'wazuh', 'zabbix', 'host_log', 'trivy', 'code_review', 'ldap'));
