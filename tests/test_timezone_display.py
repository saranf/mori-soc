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

    def test_csv_time_headers_declare_utc(self) -> None:
        src = Path(__file__).resolve().parent.parent / "src" / "mori_soc" / "api" / "routes"
        self.assertIn('"점검일시(UTC)"', (src / "compliance.py").read_text(encoding="utf-8"))
        self.assertIn('"탐지시각(UTC)"', (src / "sources.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
