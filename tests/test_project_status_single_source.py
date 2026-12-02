"""프로젝트 현황 숫자의 단일 정본 보증 — README 드리프트 재발 차단.

배경: 메인 README 는 `58 reviewed`, `controls/README.md` 는 `14 reviewed` 라 서로 어긋나
있었다. 감사 증적 제품이 자기 숫자부터 틀리면 신뢰가 무너진다.

해결 방식 — 문서 숫자를 **사람이 세지 않고 생성**한다:
  1) `scripts/build_project_status.py` 가 콘텐츠(`controls/*.yaml`)에서 세어
     `src/mori_soc/data/project_status.json` 하나에 기록한다.
  2) 문서는 `<!--ps:reviewed-->58<!--/ps-->` 인라인 마커를 두고, 생성기가 그 안의 값만
     덮어쓴다. prose 를 자유롭게 고쳐도 숫자는 항상 정본에서 온다.
  3) 이 테스트가 `--check` 로 (1)·(2)의 일치를 강제한다.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATUS = ROOT / "src" / "mori_soc" / "data" / "project_status.json"
BUILDER = ROOT / "scripts" / "build_project_status.py"


def _status() -> dict:
    return json.loads(STATUS.read_text(encoding="utf-8"))


class ProjectStatusSingleSourceTest(unittest.TestCase):
    def test_status_file_exists_and_is_parseable(self) -> None:
        self.assertTrue(STATUS.exists(), f"{STATUS} 가 없습니다 — build_project_status.py 를 실행하세요.")
        data = _status()
        for key in ("frameworks", "controls", "reviewed_controls", "draft_controls",
                    "checks_authored", "controls_with_checks", "controls_without_checks",
                    "playbooks", "mappings", "common_defects", "by_framework"):
            self.assertIn(key, data)

    def test_status_and_docs_match_catalog_content(self) -> None:
        """콘텐츠를 고치고 다시 굽지 않으면(또는 문서 숫자를 손으로 틀리면) 여기서 막힌다."""
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML 미설치 — 카탈로그 재집계 불가")
        proc = subprocess.run([sys.executable, str(BUILDER), "--check"],
                              capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(proc.returncode, 0,
                         f"정본/문서 숫자가 콘텐츠와 어긋납니다.\n"
                         f"stdout={proc.stdout}\nstderr={proc.stderr}")

    def test_internal_consistency(self) -> None:
        d = _status()
        self.assertEqual(d["reviewed_controls"] + d["draft_controls"], d["controls"])
        self.assertEqual(d["controls_with_checks"] + d["controls_without_checks"], d["controls"])
        self.assertEqual(sum(f["controls"] for f in d["by_framework"].values()), d["controls"])
        self.assertEqual(sum(f["reviewed"] for f in d["by_framework"].values()), d["reviewed_controls"])

    def test_no_overclaiming_of_authored_checks(self) -> None:
        """저작된 것만 카운트한다 — 세부점검 0개인데 통제가 잡히면 과대표기다."""
        d = _status()
        self.assertLessEqual(d["controls_with_checks"], d["controls"])
        self.assertGreaterEqual(d["checks_authored"], d["controls_with_checks"])
        if d["checks_authored"] == 0:
            self.assertEqual(d["controls_with_checks"], 0,
                             "세부점검이 하나도 저작되지 않았는데 통제가 '보유'로 집계되었습니다.")

    def test_checks_catalog_matches_content(self) -> None:
        """세부점검 아티팩트도 콘텐츠와 어긋나면 막는다 — 저작하고 굽지 않으면 화면에 안 나온다."""
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML 미설치")
        builder = ROOT / "scripts" / "build_checks_catalog.py"
        proc = subprocess.run([sys.executable, str(builder), "--check"],
                              capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(proc.returncode, 0,
                         f"checks_catalog.json 이 콘텐츠와 어긋납니다.\n"
                         f"stdout={proc.stdout}\nstderr={proc.stderr}")

    def test_authored_checks_agree_across_artifacts(self) -> None:
        """두 아티팩트가 세부점검 수를 다르게 말하면 둘 중 하나가 거짓말이다."""
        from mori_soc.services import checks as checks_service
        d = _status()
        summary = checks_service.authoring_summary()
        self.assertEqual(summary["checks_authored"], d["checks_authored"])
        self.assertEqual(summary["controls_with_checks"], d["controls_with_checks"])

    def test_docs_carry_markers(self) -> None:
        """마커가 사라지면 생성기가 조용히 아무 것도 안 하게 되므로 존재를 강제한다."""
        for rel in ("README.md", "README.ko.md", "controls/README.md", "controls/README.en.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("<!--ps:reviewed-->", text, f"{rel} 에 reviewed 마커가 없습니다.")
            self.assertIn("<!--ps:controls-->", text, f"{rel} 에 controls 마커가 없습니다.")


if __name__ == "__main__":
    unittest.main()
