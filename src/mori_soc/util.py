"""공용 소형 유틸(중복 제거) — 시각·CSV 인코딩.

리뷰 findings C6(datetime.now 반복)·C4(CSV BOM 반복) 대응. 순수 함수.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

_UTF8_BOM = "﻿"   # Excel 이 UTF-8 을 인식하도록 앞에 붙이는 BOM


def now_iso() -> str:
    """현재 UTC 시각 ISO8601 문자열. (테스트는 이 함수를 patch 해 고정)"""
    return datetime.now(tz=timezone.utc).isoformat()


def to_utf8_bom(text: str) -> bytes:
    """CSV 문자열 → BOM 접두 UTF-8 바이트(Excel 한글 호환). 이미 BOM 이면 중복 안 붙임."""
    if text.startswith(_UTF8_BOM):
        return text.encode("utf-8")
    return (_UTF8_BOM + text).encode("utf-8")


# ── 표시 시간대 — 내려받는 파일(리포트 · 증적 · 번들)의 시각과 파일명 ─────────────────────────────────────
# 저장 · API 응답(JSON)은 UTC 그대로다. 사람이 여는 파일만 표시 시간대로 바꾼다 — 예전엔 파일명 · 본문이 모두 UTC 라
# 한국 시간 12/19 새벽에 받은 파일이 12/18 로 찍혔다(QA 2026-12-19).
DISPLAY_TZ_DEFAULT = "Asia/Seoul"
_FIXED_OFFSETS = {"Asia/Seoul": (9, "KST"), "Asia/Tokyo": (9, "JST"), "UTC": (0, "UTC")}


def display_tz() -> tzinfo:
    """``MORI_DISPLAY_TZ``(IANA 이름, 기본 Asia/Seoul)의 시간대. 시간대 자료(tzdata)가 없는 이미지에서는
    잘 아는 고정 오프셋(KST · JST · UTC)으로, 그것도 아니면 UTC 로 물러난다 — 시각이 틀리게 찍히는 일은 없다."""
    name = os.getenv("MORI_DISPLAY_TZ", "").strip() or DISPLAY_TZ_DEFAULT
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        hours, label = _FIXED_OFFSETS.get(name, (0, "UTC"))
        return timezone(timedelta(hours=hours), label)


def display_tz_label(at: datetime | None = None) -> str:
    """표시 시간대의 짧은 이름 — ``KST`` · ``UTC`` … 이름이 숫자뿐인 시간대는 ``UTC+09:00`` 모양."""
    moment = (at or datetime.now(tz=timezone.utc)).astimezone(display_tz())
    name = moment.tzname() or ""
    if name and not name.lstrip("+-").isdigit():
        return name
    offset = moment.utcoffset() or timedelta(0)
    minutes = int(offset.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    return f"UTC{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


def to_local(value: Any) -> datetime | None:
    """datetime 또는 ISO 문자열(…Z · +00:00 · 시간대 없음 = UTC) → 표시 시간대의 datetime. 시각이 아니면 None."""
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value or "").strip()
        if len(text) <= 10:   # 빈 값 · 날짜만(YYYY-MM-DD) — 시각이 아니다
            return None
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(display_tz())


def fmt_local(value: Any, *, seconds: bool = False) -> str:
    """표시 시간대의 ``YYYY-MM-DD HH:MM``(seconds=True 면 초까지). 시각이 아닌 값(날짜만 · 빈 값 · 글자)은 그대로."""
    dt = to_local(value)
    if dt is None:
        return "" if value is None else str(value)
    return dt.strftime("%Y-%m-%d %H:%M:%S" if seconds else "%Y-%m-%d %H:%M")


def file_stamp(at: datetime | None = None) -> str:
    """내려받는 파일 이름에 붙이는 시각 — 표시 시간대의 ``YYYYMMDD-HHMMSS``."""
    return (at or datetime.now(tz=timezone.utc)).astimezone(display_tz()).strftime("%Y%m%d-%H%M%S")


def local_date(at: datetime | None = None) -> str:
    """표시 시간대의 오늘 날짜 ``YYYY-MM-DD``."""
    return (at or datetime.now(tz=timezone.utc)).astimezone(display_tz()).strftime("%Y-%m-%d")


# 감사 원장 한 항목의 길이 상한 — 원장은 지울 수 없어서(append-only) 외부 입력이 그대로 들어가면 영구히 남는다.
AUDIT_USERNAME_MAX = 64
AUDIT_ACTION_MAX = 64
AUDIT_DETAIL_MAX = 1000


def audit_text(value: object, limit: int) -> str:
    """원장에 넣을 문자열 — 제어문자(줄바꿈 등)는 공백으로, ``limit`` 을 넘으면 잘라 끝에 … 를 붙인다.

    로그인 아이디처럼 인증 전 입력이 원장을 부풀리거나, 줄바꿈으로 다른 항목처럼 보이게 하는 것을 막는다.
    """
    text = "".join(ch if ch.isprintable() else " " for ch in str(value if value is not None else "")).strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def request_lang(request: object) -> str:
    """요청 언어 결정(ko/en): ?lang= 우선 → mori_lang 쿠키 → 기본 ko.

    PDF/CSV 등 산출물이 **UI 언어를 따라가도록** 하는 공용 헬퍼(공통화). fastapi 의존 없이
    덕타이핑으로 query_params·cookies 를 읽는다. 알 수 없는 값은 ko 로 수렴한다.
    """
    q = None
    try:
        q = request.query_params.get("lang")  # type: ignore[attr-defined]
    except Exception:
        q = None
    c = None
    try:
        c = request.cookies.get("mori_lang")  # type: ignore[attr-defined]
    except Exception:
        c = None
    lang = str(q or c or "ko").strip().lower()
    return "en" if lang == "en" else "ko"


__all__ = ["AUDIT_ACTION_MAX", "AUDIT_DETAIL_MAX", "AUDIT_USERNAME_MAX", "DISPLAY_TZ_DEFAULT", "audit_text",
           "display_tz", "display_tz_label", "file_stamp", "fmt_local", "local_date", "now_iso", "request_lang",
           "to_local", "to_utf8_bom"]
