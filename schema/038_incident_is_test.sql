-- 038 — 인시던트 "테스트" 표시(is_test)
-- 연습·점검용으로 만든 인시던트가 사고 대응 통제의 증적과 집계에 섞였다. 지우지 않고 사람이 "테스트"로 표시하면
-- 증적·집계에서만 뺀다(제목 문자열로 자동 판정하지 않는다). 기본 false = 실제 인시던트. 재실행 안전.
ALTER TABLE ui_incidents ADD COLUMN IF NOT EXISTS is_test boolean NOT NULL DEFAULT false;
