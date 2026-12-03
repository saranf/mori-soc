-- 031_evidence_approval_snapshot.sql — 승인 당시 증적 레코드 원문(canonical JSON)을 승인 행에 함께 보관.
-- content_hash 만으로는 "무엇을" 승인했는지 재현할 수 없다 — 원문으로 해시를 재계산해 승인본을 재검증한다.
-- 예전 행은 NULL(재검증 불가로 표시). 매 부팅 재실행돼도 안전(IF NOT EXISTS).
ALTER TABLE ui_evidence_approvals ADD COLUMN IF NOT EXISTS evidence_snapshot TEXT;
