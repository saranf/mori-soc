"""`/controls/*` 계약 고정 — v0.6 PR2 (governance 정본 전환)의 안전망.

PR2 는 통제 조회의 뒷단을 `services/control_catalog.py`(controls_catalog.json 기반)에서
governance 모델(`gov_*`)로 갈아끼운다([ADR-0001](../docs/adr/0001-governance-is-catalog-source-of-truth.md)).
그때 **응답 모양이 바뀌면 기존 UI·PDF·CSV 가 조용히 깨진다.**

이 테스트는 "무엇이 옳은가"를 규정하지 않는다. **지금 나오는 모양을 그대로 박아둔다**
(characterization test). PR2 에서 이 테스트가 깨지면 둘 중 하나다.
  - adapter 가 legacy shape 를 제대로 재현하지 못했다 → adapter 를 고친다
  - 계약을 의도적으로 바꿨다 → 이 테스트를 함께 고치고 그 사실을 PR 에 남긴다

어느 쪽이든 **변경이 눈에 보이게** 만드는 것이 목적이다.
"""
from __future__ import annotations

import json
import pathlib
import unittest

from mori_soc.services import control_catalog


class CatalogShapeCharacterizationTest(unittest.TestCase):
    """load_catalog() 가 내는 카탈로그 자체의 모양."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = control_catalog.load_catalog()

    def test_catalog_top_level_keys(self) -> None:
        self.assertEqual(set(self.catalog), {"meta", "controls", "mappings", "defects"})
        self.assertTrue(self.catalog["controls"], "카탈로그가 비어 있습니다.")

    def test_control_record_required_fields(self) -> None:
        """모든 통제 레코드가 갖는 필드 — adapter 가 반드시 재현해야 하는 최소 계약."""
        required = {"id", "framework", "version", "domain",
                    "title_ko", "title_en", "evidence_sources", "status"}
        for c in self.catalog["controls"]:
            missing = required - set(c)
            self.assertFalse(missing, f"통제 {c.get('id')} 에 필드 누락: {sorted(missing)}")

    def test_section_is_isms_p_only(self) -> None:
        """`section` 은 전 통제 공통이 아니다 — ISMS-P 에만 있고 ISO 에는 없다.

        adapter 가 ISO 통제에 빈 `section` 을 억지로 채우면 트리 그룹이 하나 더 생겨
        화면이 달라진다. 현재 계약을 그대로 유지해야 한다.
        """
        isms_missing = [c["id"] for c in self.catalog["controls"]
                        if c["framework"] == "isms-p" and "section" not in c]
        iso_having = [c["id"] for c in self.catalog["controls"]
                      if c["framework"] == "iso27001" and "section" in c]
        self.assertEqual(isms_missing, [], "ISMS-P 통제에 section 이 빠졌습니다.")
        self.assertEqual(iso_having, [], "ISO 통제에 section 이 새로 생겼습니다.")

    def test_control_ids_are_unique(self) -> None:
        ids = [c["id"] for c in self.catalog["controls"]]
        self.assertEqual(len(ids), len(set(ids)), "통제 id 가 중복됩니다.")

    def test_status_vocabulary(self) -> None:
        """status 어휘가 늘면 UI 라벨·커버리지 집계가 함께 바뀌어야 하므로 고정한다."""
        seen = {c.get("status") for c in self.catalog["controls"]}
        self.assertTrue(seen <= {"draft", "reviewed"}, f"예상 밖 status: {seen}")

    def test_frameworks_present(self) -> None:
        self.assertEqual({c.get("framework") for c in self.catalog["controls"]},
                         {"isms-p", "iso27001"})


class TreeShapeCharacterizationTest(unittest.TestCase):
    """build_tree() — Compliance 탭 트리가 그대로 받아 쓰는 구조."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tree = control_catalog.build_tree()

    def test_top_level_keys(self) -> None:
        self.assertEqual(set(self.tree), {"meta", "coverage", "tree"})

    def test_meta_keys(self) -> None:
        self.assertEqual(set(self.tree["meta"]),
                         {"controls", "isms_p", "iso27001", "reviewed", "mappings", "defects"})

    def test_coverage_shape(self) -> None:
        cov = self.tree["coverage"]
        self.assertEqual(set(cov), {"lite", "full", "review"})
        for key in ("lite", "full"):
            self.assertEqual(set(cov[key]), {"total", "covered", "pct", "sources"})   # sources: B19
        self.assertEqual(set(cov["review"]), {"reviewed", "draft", "total", "pct"})

    def test_coverage_is_not_inflated(self) -> None:
        """커버리지는 정직한 상한이어야 한다 — covered 가 total 을 넘지 않는다."""
        for key in ("lite", "full"):
            cov = self.tree["coverage"][key]
            self.assertLessEqual(cov["covered"], cov["total"])
            self.assertLessEqual(cov["pct"], 100.0)

    def test_leaf_control_node_shape(self) -> None:
        """트리 말단 통제 노드의 키 — UI 가 직접 참조하므로 이름이 바뀌면 화면이 빈다."""
        for fw in self.tree["tree"]:
            self.assertEqual(set(fw), {"framework", "domains", "counts"})   # counts: 머리줄 건수(서버 값, J-16)
            for dom in fw["domains"]:
                self.assertEqual(set(dom), {"domain", "sections", "counts"})
                for sec in dom["sections"]:
                    self.assertEqual(set(sec), {"section", "controls"})
                    for c in sec["controls"]:
                        self.assertEqual(
                            set(c),
                            {"id", "title_ko", "title_en", "evidence_sources", "status", "mapped"},
                        )
                        return
        self.fail("트리에 통제 노드가 하나도 없습니다.")


class TreeMetaAgreesWithProjectStatusTest(unittest.TestCase):
    """독립적으로 세는 두 카운터가 어긋나면 둘 중 하나가 거짓말이다.

    `build_tree()['meta']` 는 런타임 카탈로그에서, `project_status.json` 은
    콘텐츠 YAML 에서 각각 센다. 값이 갈리면 화면 숫자와 문서 숫자가 달라진다.
    """

    def test_counts_agree(self) -> None:
        status_path = (pathlib.Path(__file__).resolve().parent.parent
                       / "src" / "mori_soc" / "data" / "project_status.json")
        if not status_path.exists():
            self.skipTest("project_status.json 미생성")
        status = json.loads(status_path.read_text(encoding="utf-8"))
        meta = control_catalog.build_tree()["meta"]
        self.assertEqual(meta["controls"], status["controls"])
        self.assertEqual(meta["reviewed"], status["reviewed_controls"])
        self.assertEqual(meta["mappings"], status["mappings"])
        self.assertEqual(meta["defects"], status["common_defects"])


class ControlDetailCharacterizationTest(unittest.TestCase):
    """build_control_detail() — 통제 상세·PDF·CSV 가 공유하는 구조."""

    def test_known_control_detail_shape(self) -> None:
        detail = control_catalog.build_control_detail("2.5.1")
        self.assertIsNotNone(detail, "2.5.1 통제 상세를 만들지 못했습니다.")
        self.assertEqual(set(detail), {"control", "mapped_to", "defects",
                                       "evidence_live", "evidence_records", "generated_at"})
        self.assertEqual(detail["control"]["id"], "2.5.1")
        for key in ("intent_ko", "intent_en"):
            self.assertIn(key, detail["control"])

    def test_unknown_control_returns_none(self) -> None:
        """없는 통제는 예외가 아니라 None — 라우트가 이 규약에 기대어 404 를 만든다."""
        self.assertIsNone(control_catalog.build_control_detail("9.9.9-does-not-exist"))


class MaturityCharacterizationTest(unittest.TestCase):
    """maturity_summary() — `GET /controls/maturity` 응답의 뼈대."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = control_catalog.maturity_summary()

    def test_summary_shape(self) -> None:
        self.assertEqual(set(self.summary), {"order", "levels", "total", "controls"})

    def test_maturity_vocabulary_is_fixed(self) -> None:
        """성숙도 어휘 고정 — 레벨이 늘면 UI 배지와 커버리지 정의가 함께 바뀌어야 한다."""
        self.assertEqual(self.summary["order"],
                         ["draft", "reviewed", "mapped", "auto_evidence"])
        self.assertEqual(set(self.summary["levels"]), set(self.summary["order"]))

    def test_levels_sum_to_total(self) -> None:
        self.assertEqual(sum(self.summary["levels"].values()), self.summary["total"])

    def test_per_control_entries(self) -> None:
        entry = self.summary["controls"][0]
        self.assertEqual(set(entry), {"id", "maturity"})
        self.assertIn(entry["maturity"], self.summary["order"])


if __name__ == "__main__":
    unittest.main()
