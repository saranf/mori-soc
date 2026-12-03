-- 세션 토큰은 이제 SHA-256(hex, 64자)으로만 저장한다(api/session_store._key).
-- 예전 행은 평문 토큰(uuid4, 36자) — DB 가 새면 그대로 로그인 세션이 되므로 지운다(해당 사용자는 다시 로그인).
DELETE FROM ui_sessions WHERE length(token) <> 64;
