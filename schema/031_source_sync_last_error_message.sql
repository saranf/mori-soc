-- 031 — 수집기 마지막 에러 메시지 보존 (B22)
-- source_syncs.message 는 다음 성공 주기에 "ok: N records" 로 덮여, 진단 창에 "최근 에러" 시각만 남고
-- 무슨 에러였는지는 사라졌다. 마지막 실패 메시지를 따로 둔다(성공해도 유지). 재실행 안전.
ALTER TABLE source_syncs ADD COLUMN IF NOT EXISTS last_error_message text;
