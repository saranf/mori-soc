-- 028_check_evidence_links_updated_at.sql — 026 보정(v0.6 PR5).
--
-- 026 에서 gov_check_evidence_links 에 updated_at 을 넣지 않았다. 링크는 append-only 라
-- 갱신 개념이 없다고 봤기 때문인데, 저장소의 범용 governance upsert 는 모든 정규 테이블에
-- updated_at 이 있다고 가정한다(다른 gov_* 12개 테이블 전부 보유). 그래서 링크 저장이
-- UndefinedColumn 으로 실패했다.
--
-- ADR-0004 에 따라 026 을 고치지 않고 새 번호로 보정한다. 이미 적용된 마이그레이션의
-- 내용을 바꾸면 체크섬 드리프트로 운영 부팅이 중단된다 — 되돌리기가 아니라 앞으로 고친다.
ALTER TABLE gov_check_evidence_links
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();
