-- 036 — 증적 레코드의 컬럼 밖 필드 보존
-- content_hash 입력인 repo·commit·source_event_id·findings_count·verified·summary 등이 컬럼에 없어
-- 재시작하면 사라졌고, 해시가 달라져 승인된 통제(코드 리뷰·개인정보 흐름)가 draft 로 돌아갔다.
-- 컬럼에 없는 키는 extra(JSONB)에 그대로 둔다. 재실행 안전.
ALTER TABLE control_evidence ADD COLUMN IF NOT EXISTS extra jsonb;
