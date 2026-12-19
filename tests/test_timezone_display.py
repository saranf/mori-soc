"""B11 회귀 — 화면 시각은 공용 포맷터(MoriUI.fmtTime, 브라우저 현지 시각)로만 표시한다.

ISO 문자열을 잘라 'T' 를 공백으로 바꾸면 UTC 가 그대로 보여 다른 화면과 9시간 어긋났다.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

JS_DIR = Path(__file__).resolve().parent.parent / "src" / "mori_soc" / "api" / "static" / "js"
_ISO_SLICE = re.compile(r"""\.replace\(\s*(['"])T\1\s*,\s*(['"]) \2\s*\)""")


class TimezoneDisplayTests(unittest.TestCase):
    def test_no_iso_slicing_in_ui_js(self) -> None:
        hits = []
        for f in sorted(JS_DIR.glob("*.js")):
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if _ISO_SLICE.search(line):
                    hits.append(f"{f.name}:{i}")
        self.assertEqual(hits, [], "ISO 시각을 잘라 쓰지 말고 MoriUI.fmtTime 을 쓰세요")

    def test_csv_time_headers_name_the_display_timezone(self) -> None:
        # 내려받는 파일의 시각은 표시 시간대(MORI_DISPLAY_TZ)로 바꾸고, 머리글에 그 시간대 이름을 적는다.
        # 예전엔 UTC 값을 그대로 두고 머리글에만 "(UTC)"라고 적어, 화면과 9시간 어긋난 값을 읽게 했다(QA 2026-12-19).
        src = Path(__file__).resolve().parent.parent / "src" / "mori_soc" / "api" / "routes"
        for name, header in (("compliance.py", "점검일시 ({display_tz_label()})"), ("sources.py", "탐지시각 ({display_tz_label()})")):
            text = (src / name).read_text(encoding="utf-8")
            self.assertIn(header, text)
            self.assertNotIn("(UTC)\"", text)


if __name__ == "__main__":
    unittest.main()
