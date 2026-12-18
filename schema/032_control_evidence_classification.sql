-- 032 — 증적 분류(classification)를 증적 내용과 분리 (BUG-01)
-- 예전 재분류는 source/reference(content_hash 입력)를 덮어써 저장 해시와 재계산 해시가 어긋났다.
-- 원본 기록은 그대로 두고 분류만 따로 적는다. NULL = evidence(기본). 재실행 안전.
ALTER TABLE control_evidence ADD COLUMN IF NOT EXISTS classification text;
-- 분류 변경 이력: [{at(UTC ISO Z), by, reason, from, to}]
ALTER TABLE control_evidence ADD COLUMN IF NOT EXISTS classification_history jsonb;
