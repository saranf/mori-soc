"""georu 팔레트 가드레일 — georu-design 개편 회귀 방지 (#redesign-georu, 이전 #redesign-toss).

색 = 상태 규율: 렌더된 UI(대시보드 · 콘솔 · 로그인 · 가입) + CSS/JS 자산 + 증적 산출물 생성기에
**georu 팔레트 밖 hex** 나 **장식 그라디언트**가 섞이면 실패시킨다. 토스 · 구팔레트로의 역행도 차단.
또 UI 자산에는 포인트 색 hex 를 직접 쓰지 못한다 — 테마를 바꿔도 안 바뀌기 때문 (var(--gr-primary) 를 쓸 것).
값 골든이 아니라 '허용셋' 방식 — 정당한 신규 색은 허용셋에 추가하면 되고, 무단 색은 걸린다.
"""
from __future__ import annotations

import pathlib
import re
import unittest

import mori_soc.api.templates.dashboard as _dash_mod
from mori_soc.api.templates._theme import THEMES
from mori_soc.api.templates.auth_pages import (
    render_login_html,
    render_signup_request_html,
)
from mori_soc.api.templates.console import render_query_console_html
from mori_soc.api.templates.dashboard import render_user_dashboard_html
from mori_soc.api.templates.design_preview import render_design_preview_html
from mori_soc.api.templates.error_pages import render_error_html

_STATIC = pathlib.Path(_dash_mod.__file__).parent.parent / "static"
_SERVICES = pathlib.Path(_dash_mod.__file__).parent.parent.parent / "services"

# 고정 색 (테마 무관): 상태 + 중성 — georu ui 팔레트. 6자리 hex 소문자.
_FIXED_HEX = {
    "1a7f37", "d1242f", "9a6700",            # 완료 · 위험 · 주의 (글자로도 4.5:1)
    "dafbe1", "ffebe9", "fff8c5",            # 상태 연한 바탕
    "1f2328", "59636e", "424a53", "69717c",  # 제목 · 본문 · 표 머리 · 흐린 글자
    "ffffff", "f6f8fa", "eff2f5",            # 카드 · 바탕 · 옅은 면
    "d8dee4", "d1d9e0", "c4cdd5",            # 구분선 · 진한 구분선 · 입력칸 테두리
    "3192aa", "186e74", "0550ae",            # 안내(info) 색 — 테마에 따라 청록/파랑
}
# 테마 포인트 계열 (tokens.css 의 :root[data-theme] 블록 · 테마 고르기 미리보기 · 고정 색 문서/Swagger)
_THEME_HEX = {
    "0969da", "0754ae", "dfecfa", "064187",  # blue (기본, 문서 · Swagger 고정색)
    "1b7c83", "166369", "e1eeef", "114d51",  # teal
    "8250df", "6840b2", "efe8fb", "51328a",  # purple
    "24292f", "1d2126", "e3e3e4", "16191d",  # ink
}
_ALLOWED_HEX = _FIXED_HEX | _THEME_HEX

# 토스 · 구팔레트 잔재 — 다시 나타나면 역행.
_FORBIDDEN_HEX = {
    # 토스 (#redesign-toss)
    "3182f6", "1b64da", "f04452", "15c47e", "f5a623", "191f28", "4e5968", "8b95a1",
    "f2f4f6", "f7f8fa", "eef1f4", "e5e8eb", "eaf1fe", "e3f8ef", "fdecee", "fef3d6",
    # 구팔레트
    "2563eb", "dc2626", "16a34a", "ca8a04", "7c3aed",
    "111827", "e5e7eb", "f9fafb", "f3f4f6", "6b7280",
    "dbeafe", "fef9c3", "dcfce7", "fee2e2", "a16207",
    "e2e8f0", "d1d5db", "cbd5e1", "4b5563", "f1f5f9", "f7f8fb",
}
_FORBIDDEN_RGB = {"49,130,246", "21,196,126", "240,68,82", "245,166,35", "139,149,161"}

_HEX_RE = re.compile(r"#([0-9a-fA-F]{6})\b")
_RGB_RE = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,")


def _hexes(text: str) -> set[str]:
    return {m.lower() for m in _HEX_RE.findall(text)}


def _read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


class GeoruPaletteGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # UI 자산: 포인트 hex 직접 사용 금지 대상
        cls.ui_assets: dict[str, str] = {
            "dashboard.css": _read(_STATIC / "css" / "dashboard.css"),
            "console.css": _read(_STATIC / "css" / "console.css"),
            "dashboard.js": _read(_STATIC / "js" / "dashboard.js"),
            "console.js": _read(_STATIC / "js" / "console.js"),
            "theme.js": _read(_STATIC / "js" / "theme.js"),
            "components.css": _read(_STATIC / "css" / "components.css"),
            "ui-kit.js": _read(_STATIC / "js" / "ui-kit.js"),
            "auth.css": _read(_STATIC / "css" / "auth.css"),
            "shell.css": _read(_STATIC / "css" / "shell.css"),
            "error.css": _read(_STATIC / "css" / "error.css"),
            "shell.js": _read(_STATIC / "js" / "shell.js"),
        }
        cls.assets: dict[str, str] = {
            **cls.ui_assets,
            "tokens.css": _read(_STATIC / "css" / "tokens.css"),
            "dashboard.html": render_user_dashboard_html(),
            "console.html": render_query_console_html(),
            "login.html": render_login_html(),
            "signup.html": render_signup_request_html(),
            "error.html": render_error_html(404, path="/ui/none") + render_error_html(500),
            "design-preview.html": render_design_preview_html(),
            # 증적 산출물 생성기 소스 (색 상수만 텍스트 스캔 — 모듈 임포트/reportlab 불필요).
            "pdf.py": _read(_SERVICES / "pdf.py"),
            "data_flow.py": _read(_SERVICES / "data_flow.py"),
            "soa.py": _read(_SERVICES / "soa.py"),
        }

    def test_no_forbidden_legacy_colors(self) -> None:
        """토스 · 구팔레트 색으로의 역행 차단 (hex · rgba)."""
        for name, text in self.assets.items():
            found = _hexes(text) & _FORBIDDEN_HEX
            self.assertEqual(found, set(), f"{name}: 토스/구팔레트 색 역행 {sorted(found)}")
            rgb = {",".join(m) for m in _RGB_RE.findall(text)} & _FORBIDDEN_RGB
            self.assertEqual(rgb, set(), f"{name}: 토스 rgba 역행 {sorted(rgb)}")

    def test_all_hex_within_palette(self) -> None:
        """모든 6자리 hex 가 georu 허용셋 안. (신규 색은 _FIXED_HEX / _THEME_HEX 에 명시적으로 추가)"""
        for name, text in self.assets.items():
            stray = _hexes(text) - _ALLOWED_HEX
            self.assertEqual(stray, set(), f"{name}: 허용셋 밖 hex {sorted(stray)} — 색=상태 규율 확인")

    def test_ui_assets_use_primary_variable(self) -> None:
        """UI CSS/JS 에 포인트 hex 를 직접 쓰면 테마 전환이 안 먹는다 → var(--gr-primary*) 를 쓸 것."""
        for name, text in self.ui_assets.items():
            found = _hexes(text) & _THEME_HEX
            self.assertEqual(found, set(), f"{name}: 포인트 hex 직접 사용 {sorted(found)} — var(--gr-primary) 로")

    def test_theme_swatches_match_tokens(self) -> None:
        """테마 고르기 미리보기 색 = tokens.css 의 --gr-primary (어긋나면 고른 색과 다른 색이 보임)."""
        tokens = self.assets["tokens.css"]
        for value, _key, swatch in THEMES:
            if value == "blue":
                block = tokens.split(":root[data-theme", 1)[0]
            else:
                block = tokens.split(f':root[data-theme="{value}"]', 1)[1].split("}", 1)[0]
            self.assertIn(f"--gr-primary: {swatch}", block, f"{value}: 미리보기 {swatch} ≠ tokens.css")

    def test_no_decorative_gradients(self) -> None:
        """장식 그라디언트 금지 (색 = 상태 규율)."""
        for name, text in self.assets.items():
            self.assertNotIn("linear-gradient", text, f"{name}: 장식 그라디언트")
            self.assertNotIn("radial-gradient", text, f"{name}: 장식 그라디언트")


if __name__ == "__main__":
    unittest.main()
