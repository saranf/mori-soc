#!/usr/bin/env python3
"""토스 팔레트 → georu 토큰 일괄 치환 (docs/redesign-georu-plan.md Phase 3).

georu-design 의 import-v01.js COLOR_MAP 과 같은 방식: [원래 값 → 바꿀 값] 표 하나로 바꾼다.

- UI (templates · static/js): 포인트 계열만 CSS 변수로 → 테마를 바꾸면 따라 바뀐다.
  상태색 · 중성색은 테마와 무관하게 고정이므로 georu `ui` 팔레트 hex 로 1:1 교체
  (글자로 써도 4.5:1 — 글자/바탕 문맥을 가를 필요 없음).
- 증적 산출물 (services/pdf.py · data_flow.py · soa.py): 문서는 테마를 따르지 않으므로 전부 고정 hex.
- `${c}22` 처럼 색 뒤에 알파 2자리를 붙이던 JS 는 변수와 함께 쓸 수 없어 color-mix() 로 바꾼다.

사용: python3 scripts/recolor_georu.py [--check]   (--check: 바꿀 것이 남아 있으면 1 로 종료)
멱등 — 여러 번 돌려도 결과가 같다.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = ROOT / "src" / "mori_soc" / "api"
SERVICES = ROOT / "src" / "mori_soc" / "services"

# 고정 색 (테마 무관) — 토스 → georu ui 팔레트
FIXED = {
    "191f28": "1F2328",  # 제목 글자
    "4e5968": "59636E",  # 본문 글자
    "8b95a1": "69717C",  # 흐린 글자 (흰 바탕 4.5:1)
    "f2f4f6": "F6F8FA",  # 페이지 바탕
    "f7f8fa": "F6F8FA",  # 옅은 면
    "eef1f4": "EFF2F5",  # 옅은 면 2
    "e5e8eb": "D8DEE4",  # 구분선
    "f04452": "D1242F",  # 위험
    "15c47e": "1A7F37",  # 완료
    "f5a623": "9A6700",  # 주의
    "fef3d6": "FFF8C5",  # 주의 바탕
    "fdecee": "FFEBE9",  # 위험 바탕
    "e3f8ef": "DAFBE1",  # 완료 바탕
}
FIXED_RGB = {
    "21,196,126": "26,127,55",
    "240,68,82": "209,36,47",
    "245,166,35": "154,103,0",
    "139,149,161": "105,113,124",
}
# 포인트 계열 — UI 는 변수, 문서는 Georu 파랑 고정
PRIMARY_UI = {"3182f6": "var(--gr-primary)", "1b64da": "var(--gr-primary-dark)", "eaf1fe": "var(--gr-primary-soft)"}
PRIMARY_DOC = {"3182f6": "#0969DA", "1b64da": "#0754AE", "eaf1fe": "#DFECFA"}
PRIMARY_RGB_TOSS = "49,130,246"

UI_FILES = sorted(
    [*(API / "static" / "js").glob("*.js"), *(API / "templates").glob("*.py"),
     *(API / "templates" / "screens").glob("*.py"), API / "i18n.py"]
)
# 문서 · Swagger — 테마를 따르지 않는 고정 색
DOC_FILES = [SERVICES / "pdf.py", SERVICES / "data_flow.py", SERVICES / "soa.py", API / "server.py"]

_HEX = re.compile(r"#([0-9a-fA-F]{6})\b")
_RGBA = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,")
# JS 템플릿 리터럴의 `${color}22` → color-mix. 뒤는 CSS 값이 끝나는 글자여야 한다 (오탐 방지).
_ALPHA_SUFFIX = re.compile(r"\$\{([^{}]+)\}([0-9a-fA-F]{2})(?=[;\"'\s)`])")
# `col+'aa'` 꼴
_ALPHA_CONCAT = re.compile(r"([A-Za-z_$][\w$.]*)\s*\+\s*'([0-9a-fA-F]{2})'")


def _pct(two_hex: str) -> int:
    return round(int(two_hex, 16) / 255 * 100)


def recolor(text: str, *, ui: bool) -> str:
    primary = PRIMARY_UI if ui else PRIMARY_DOC

    def hex_sub(m: re.Match[str]) -> str:
        h = m.group(1).lower()
        if h in primary:
            return primary[h]
        if h in FIXED:
            return "#" + FIXED[h]
        return m.group(0)

    text = _HEX.sub(hex_sub, text)

    def rgba_sub(m: re.Match[str]) -> str:
        rgb = f"{m.group(1)},{m.group(2)},{m.group(3)}"
        if rgb == PRIMARY_RGB_TOSS:
            return "rgba(var(--gr-primary-rgb)," if ui else "rgba(9,105,218,"
        if rgb in FIXED_RGB:
            return f"rgba({FIXED_RGB[rgb]},"
        return m.group(0)

    text = _RGBA.sub(rgba_sub, text)
    if ui:
        text = _ALPHA_SUFFIX.sub(
            lambda m: f"color-mix(in srgb, ${{{m.group(1)}}} {_pct(m.group(2))}%, transparent)", text)
        text = _ALPHA_CONCAT.sub(
            lambda m: f"`color-mix(in srgb, ${{{m.group(1)}}} {_pct(m.group(2))}%, transparent)`", text)
    return text


def main() -> int:
    check = "--check" in sys.argv
    changed = []
    for files, ui in ((UI_FILES, True), (DOC_FILES, False)):
        for f in files:
            old = f.read_text(encoding="utf-8")
            new = recolor(old, ui=ui)
            if new != old:
                changed.append(f.relative_to(ROOT))
                if not check:
                    f.write_text(new, encoding="utf-8")
    for c in changed:
        print(("needs recolor: " if check else "recolored: ") + str(c))
    return 1 if (check and changed) else 0


if __name__ == "__main__":
    raise SystemExit(main())
