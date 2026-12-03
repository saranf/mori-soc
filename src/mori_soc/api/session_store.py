"""로그인 세션 영속 래퍼(M10 Phase A).

``PersistentSessionDict`` 는 dict 를 그대로 흉내내되(login 의 ``sessions[token]=`` ,
logout/만료의 ``sessions.pop`` 를 그대로 지원), 변경을 StateRepository 로 write-through
한다. 따라서 **login/logout/미들웨어 코드는 한 줄도 바뀌지 않는다.**

설계 노트
--------
* **관대 로드**: 최초 부팅에선 ui_sessions 테이블이 아직 없을 수 있어(스키마 적용 전
  세션 객체가 만들어짐) 로드 실패를 삼키고 빈 상태로 시작한다. 재기동 시엔 테이블이
  있으므로 기존 세션이 복원된다.
* **가용성 우선 write**: 영속 쓰기가 실패해도 인메모리 세션은 유지한다(로그인 자체를
  막지 않는다). 런타임 인증 판정은 인메모리 dict 로 하므로 DB 순단이 인증을 끊지 않는다.
  대신 그 세션은 재기동/타 인스턴스에 전파되지 않는다(경고 로그로 남긴다).
* **판정은 DB 기준**: ``in``/``get`` 은 저장소를 확인한다(토큰별 5초 캐시) — 다른 인스턴스의
  로그인을 인식하고, 로그아웃·폐기(행 삭제)를 반영한다. DB 조회가 실패하면 인메모리로 판정(가용성).
* in-place 변경(예: ``sessions[t]["last_seen"]=...``)은 write-through 되지 않는다
  (dict 값 자체의 변경은 __setitem__ 을 거치지 않으므로). last_seen 은 best-effort —
  복원 시 약간 과거일 수 있으나 세션 유효성엔 영향 없다.
"""
from __future__ import annotations

import logging
import time
from typing import Any

_log = logging.getLogger("mori_soc.session")

# DB 재확인 간격 — 한 요청 안의 반복 판정(미들웨어 2~3회 + 라우트)을 한 번의 조회로 줄인다.
# 다른 인스턴스의 로그아웃·폐기는 최대 이만큼 늦게 반영된다(같은 인스턴스는 즉시).
_RECHECK_SECONDS = 5.0


class PersistentSessionDict(dict):
    """StateRepository 로 write-through 하는 세션 dict."""

    def __init__(self, repo: Any) -> None:
        super().__init__()
        self._repo = repo
        self._local_only: set[str] = set()  # 영속 실패 토큰 — DB 에 없어도 폐기로 보지 않는다
        self._checked: dict[str, float] = {}  # token → 마지막 DB 확인 시각(monotonic)
        try:
            loaded = repo.load_sessions() or {}
            for token, rec in loaded.items():
                if isinstance(rec, dict):
                    super().__setitem__(token, rec)
            if loaded:
                _log.info("[session] %d 개 세션을 영속 저장소에서 복원", len(loaded))
        except Exception:
            # 테이블 미생성(최초 부팅) 등 — 빈 상태로 시작(관대). 이후 write 가 영속한다.
            _log.debug("[session] 초기 로드 생략(테이블 미생성 가능) — 빈 상태로 시작", exc_info=True)

    def __contains__(self, token: object) -> bool:
        load_one = getattr(self._repo, "load_session", None)
        if load_one is None or token in self._local_only or not isinstance(token, str):
            return super().__contains__(token)
        if super().__contains__(token) and time.monotonic() - self._checked.get(token, -1e9) < _RECHECK_SECONDS:
            return True
        try:
            rec = load_one(token)
        except Exception:
            return super().__contains__(token)  # DB 순단 — 인메모리로 판정(가용성)
        if rec is None:
            super().pop(token, None)  # 타 인스턴스 로그아웃·폐기 반영
            self._checked.pop(token, None)
            return False
        if not super().__contains__(token):
            super().__setitem__(token, rec)  # 타 인스턴스 로그인 반영
        self._checked[token] = time.monotonic()
        return True

    def get(self, token: Any, default: Any = None) -> Any:
        return super().get(token, default) if token in self else default

    def revoke_user(self, username: str) -> None:
        """username 의 모든 세션 폐기(로컬 + 영속 — 타 인스턴스도 다음 요청에 반영)."""
        for t in [t for t, r in super().items() if isinstance(r, dict) and r.get("username") == username]:
            super().pop(t, None)
            self._local_only.discard(t)
            self._checked.pop(t, None)
        try:
            self._repo.delete_user_sessions(username)
        except Exception:
            _log.warning("[session] 사용자 세션 영속 폐기 실패(%s)", username, exc_info=True)

    def __setitem__(self, token: str, record: dict[str, Any]) -> None:
        super().__setitem__(token, record)
        try:
            self._repo.save_session(token, record)
            self._local_only.discard(token)
        except Exception:
            self._local_only.add(token)
            # 영속 실패해도 로그인은 유지(가용성). 재기동/타 인스턴스 전파만 누락.
            _log.warning("[session] 영속 저장 실패 — 인메모리로만 유지(재기동 시 유실)", exc_info=True)

    def __delitem__(self, token: str) -> None:
        super().__delitem__(token)
        self._local_only.discard(token)
        self._checked.pop(token, None)
        self._delete_persisted(token)

    def pop(self, token: str, *default: Any) -> Any:
        existed = super().__contains__(token)
        self._local_only.discard(token)
        self._checked.pop(token, None)
        value = super().pop(token, *default)
        if existed:
            self._delete_persisted(token)
        return value

    def _delete_persisted(self, token: str) -> None:
        try:
            self._repo.delete_session(token)
        except Exception:
            _log.warning("[session] 영속 삭제 실패(토큰 %s…)", str(token)[:8], exc_info=True)


def build_session_store(state_repo: Any) -> dict:
    """MORI_SESSION_BACKEND 에 따라 세션 저장소를 만든다.

    ``postgres`` + Postgres 백엔드일 때만 영속 래퍼, 그 외엔 평범한 dict(현행 동작 유지).
    """
    import os

    backend = os.getenv("MORI_SESSION_BACKEND", "memory").strip().lower()
    if backend == "postgres" and type(state_repo).__name__ == "PostgresStateRepository":
        _log.info("[session] 영속 세션 백엔드 활성화(postgres)")
        return PersistentSessionDict(state_repo)
    return {}


__all__ = ["PersistentSessionDict", "build_session_store"]
