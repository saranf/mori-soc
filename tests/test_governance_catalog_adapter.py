"""governance 가 카탈로그 정본이 될 수 있는가 — 무손실 왕복 증명 (ADR-0001).

PR2 의 주장은 하나다. **통제 조회의 정본을 governance 로 옮겨도 화면은 그대로다.**
그 주장은 말로 하면 안 되고 왕복으로 증명해야 한다.

    구 카탈로그 194개
        → plan_catalog_import()      governance ControlDefinition 으로
        → governance_catalog_adapter 구 카탈로그 모양으로 되돌리기
        → 원본과 필드 단위로 같은가?

여기가 그린이면 정본 전환은 표면을 바꾸지 않는다. 깨지면 무엇이 사라지는지 정확히 나온다.
"""
from __future__ import annotations

import unittest

from mori_soc.services import control_catalog
from mori_soc.services import governance_catalog_adapter as adapter
from mori_soc.services.control_governance import plan_catalog_import

_NOW = "2026-01-01T00:00:00Z"


def _imported() -> list[dict]:
    catalog = control_catalog.load_catalog()
    plan = plan_catalog_import(catalog["controls"], now=_NOW, created_by="test")
    return plan["control_definitions"]


class RoundTripLosslessTest(unittest.TestCase):
    """실제 194개 통제로 왕복. 샘플이 아니라 전수다."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.original = control_catalog.load_catalog()["controls"]
        cls.restored = adapter.list_controls_legacy_shape(_imported())

    def test_control_count_preserved(self) -> None:
        self.assertEqual(len(self.restored), len(self.original))

    def test_ids_and_order_preserved(self) -> None:
        """트리의 도메인·섹션 순서가 저작 순서에 의존하므로 순서까지 본다."""
        self.assertEqual([c["id"] for c in self.restored],
                         [c["id"] for c in self.original])

    def test_every_legacy_field_round_trips(self) -> None:
        drift: list[str] = []
        for before, after in zip(self.original, self.restored, strict=True):
            for field in adapter.LEGACY_CONTROL_FIELDS:
                want, got = before.get(field), after.get(field)
                if field == "evidence_sources":
                    want, got = list(want or []), list(got or [])
                if want != got:
                    drift.append(f"{before.get('id')}.{field}: {want!r} → {got!r}")
        self.assertEqual(drift, [], "왕복에서 필드가 손실·변형되었습니다:\n  "
                                    + "\n  ".join(drift[:20]))

    def test_optional_fields_round_trip(self) -> None:
        """`section` 은 ISMS-P 에만, intent 는 있는 통제에만 — 있는 것은 살아남아야 한다."""
        drift: list[str] = []
        for before, after in zip(self.original, self.restored, strict=True):
            for field in ("section", "intent_ko", "intent_en"):
                if before.get(field):
                    if after.get(field) != before[field]:
                        drift.append(f"{before['id']}.{field}: "
                                     f"{before[field]!r} → {after.get(field)!r}")
                elif field == "section" and field in after:
                    drift.append(f"{before['id']}.section 이 없다가 생겼습니다: {after[field]!r}")
        self.assertEqual(drift, [], "선택 필드 왕복 실패:\n  " + "\n  ".join(drift[:20]))

    def test_no_control_silently_downgraded_to_draft(self) -> None:
        """reviewed 가 왕복에서 draft 로 떨어지면 커버리지가 조용히 줄어든다."""
        before = sum(1 for c in self.original if c.get("status") == "reviewed")
        after = sum(1 for c in self.restored if c.get("status") == "reviewed")
        self.assertEqual(after, before)


class LookupTest(unittest.TestCase):
    def test_get_known_control(self) -> None:
        found = adapter.get_control_legacy_shape(_imported(), "2.5.1")
        self.assertIsNotNone(found)
        self.assertEqual(found["id"], "2.5.1")
        self.assertEqual(found["framework"], "isms-p")

    def test_unknown_control_returns_none(self) -> None:
        """구 계약과 동일 — 없으면 예외가 아니라 None(라우트가 404 로 바꾼다)."""
        self.assertIsNone(adapter.get_control_legacy_shape(_imported(), "9.9.9-nope"))

    def test_framework_filter(self) -> None:
        iso = adapter.list_controls_legacy_shape(_imported(), framework="iso27001")
        self.assertTrue(iso)
        self.assertTrue(all(c["framework"] == "iso27001" for c in iso))


class SummaryTest(unittest.TestCase):
    def test_summary_matches_legacy_tree_meta(self) -> None:
        """어댑터 요약이 기존 build_tree()['meta'] 와 같은 값을 내야 화면이 안 바뀐다."""
        legacy_meta = control_catalog.build_tree()["meta"]
        summary = adapter.catalog_status_summary(
            _imported(),
            mappings=legacy_meta["mappings"],
            defects=legacy_meta["defects"],
        )
        self.assertEqual(summary, legacy_meta)

    def test_counts_are_not_invented(self) -> None:
        """세지 않은 것은 0 이다 — mappings/defects 를 지어내지 않는다."""
        summary = adapter.catalog_status_summary(_imported())
        self.assertEqual(summary["mappings"], 0)
        self.assertEqual(summary["defects"], 0)


class _FakeRepo:
    def __init__(self, definitions, *, raises=False):
        self._defs = definitions
        self._raises = raises
        self.calls: list[str] = []

    def load_governance(self, kind):
        self.calls.append(kind)
        if self._raises:
            raise RuntimeError("governance 조회 실패")
        return self._defs


class RuntimeSwitchTest(unittest.TestCase):
    """`_merged_catalog()` 가 쓰는 전환 규칙 — 정본은 governance, 없으면 폴백."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.base = control_catalog.load_catalog()

    def test_populated_governance_becomes_the_catalog(self) -> None:
        repo = _FakeRepo(_imported())
        got = adapter.load_catalog_from_repo(repo, base_catalog=self.base)
        self.assertIsNotNone(got)
        self.assertEqual(repo.calls, ["control_definition"])
        self.assertEqual(len(got["controls"]), len(self.base["controls"]))
        self.assertEqual(got["meta"], control_catalog.build_tree()["meta"])

    def test_empty_governance_falls_back(self) -> None:
        """신규 설치에서 빈 governance 를 사실로 내보내면 화면이 '통제 0개'가 된다."""
        self.assertIsNone(adapter.load_catalog_from_repo(_FakeRepo([]), base_catalog=self.base))

    def test_repo_without_governance_support_falls_back(self) -> None:
        self.assertIsNone(adapter.load_catalog_from_repo(object(), base_catalog=self.base))

    def test_repo_error_falls_back_instead_of_breaking_screen(self) -> None:
        """governance 조회가 실패해도 통제 화면 전체가 죽으면 안 된다."""
        repo = _FakeRepo(None, raises=True)
        self.assertIsNone(adapter.load_catalog_from_repo(repo, base_catalog=self.base))

    def test_mappings_and_defects_come_from_content_package(self) -> None:
        """매핑·결함은 governance 에 없다 — 폴백 카탈로그에서 그대로 이어받아야 한다."""
        got = adapter.load_catalog_from_repo(_FakeRepo(_imported()), base_catalog=self.base)
        self.assertEqual(got["mappings"], self.base["mappings"])
        self.assertEqual(got["defects"], self.base["defects"])


if __name__ == "__main__":
    unittest.main()
