"""세부점검 ↔ 증적 연결 (v0.6 PR5).

지키는 것:
  - **연결은 사실을 만들지 않는다.** 증적을 붙였다고 판정이 바뀌지 않는다.
  - 파일이 없는 증적(NAS 경로·이벤트 id·커밋)도 1급 증적이다.
  - 자동 소스가 **어느 세부점검을** 뒷받침하는지 콘텐츠가 말한다 — 코드가 아니라.
"""
from __future__ import annotations

import unittest

from mori_soc.services import checks
from mori_soc.services.check_evidence import (
    build_evidence_link,
    checks_supported_by_source,
    derive_evidence_status,
    link_summary,
)
from mori_soc.services.control_catalog import load_catalog
from mori_soc.services.control_governance import plan_catalog_import

_NOW = "2026-06-01T00:00:00Z"


def _link(**kw):
    base = dict(check_assessment_id="cycle-2026:c01", evidence_kind="control_evidence",
                evidence_ref="ev-1", role="supporting", now=_NOW)
    base.update(kw)
    return build_evidence_link(**base)


class BuildTest(unittest.TestCase):
    def test_link_has_stable_id(self) -> None:
        self.assertEqual(_link()["link_id"], _link()["link_id"])

    def test_unknown_kind_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _link(evidence_kind="made_up")

    def test_unknown_role_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _link(role="sort_of_primary")

    def test_fileless_evidence_is_first_class(self) -> None:
        """'문서를 올려주세요' 제품이 아니다 — 위치·이벤트·커밋도 증적이다."""
        for kind, ref in (("file_reference", r"\\security-nas\ISMS\2026\access-review.xlsx"),
                          ("live_observation", "zabbix:event:12345"),
                          ("scan_result", "repo@9f2c1ab")):
            link = _link(evidence_kind=kind, evidence_ref=ref, role="primary")
            self.assertEqual(link["evidence_ref"], ref)

    def test_observed_at_is_separate_from_created_at(self) -> None:
        """어제 만든 링크가 3년 전 관측을 가리킬 수 있다 — 신선도는 관측 시점으로 본다."""
        link = _link(observed_at="2023-01-01T00:00:00Z", now=_NOW)
        self.assertEqual(link["observed_at"], "2023-01-01T00:00:00Z")
        self.assertEqual(link["created_at"], _NOW)


class EvidenceStatusTest(unittest.TestCase):
    def test_no_links_is_missing(self) -> None:
        self.assertEqual(derive_evidence_status([], now=_NOW), "missing")

    def test_only_supporting_is_partial(self) -> None:
        """보강 증적만 있고 직접 입증이 없으면 갖춰졌다고 하지 않는다."""
        self.assertEqual(derive_evidence_status([_link(role="supporting")], now=_NOW), "partial")

    def test_primary_link_is_available(self) -> None:
        link = _link(role="primary", observed_at=_NOW)
        self.assertEqual(derive_evidence_status([link], now=_NOW), "available")

    def test_old_primary_is_stale(self) -> None:
        link = _link(role="primary", observed_at="2026-01-01T00:00:00Z")
        self.assertEqual(derive_evidence_status([link], now=_NOW, max_age_days=35), "stale")

    def test_unknown_observation_time_is_not_treated_as_fresh(self) -> None:
        """관측 시점을 모르는 증적을 '최신'으로 봐주지 않는다."""
        link = _link(role="primary", observed_at="")
        self.assertEqual(derive_evidence_status([link], now=_NOW, max_age_days=35), "partial")

    def test_required_count_not_met_is_partial(self) -> None:
        link = _link(role="primary", observed_at=_NOW)
        self.assertEqual(derive_evidence_status([link], now=_NOW, required_count=2), "partial")

    def test_never_produces_human_judgment_states(self) -> None:
        """approved·reviewed 는 사람의 결론이다 — 링크에서 자동으로 나오면 안 된다."""
        for links in ([], [_link(role="primary", observed_at=_NOW)], [_link()]):
            self.assertNotIn(derive_evidence_status(links, now=_NOW), ("approved", "reviewed"))


class LinkingDoesNotCreateFactsTest(unittest.TestCase):
    """증적을 붙였다고 통제가 작동하는 것이 되지는 않는다."""

    def test_assessment_status_untouched_by_linking(self) -> None:
        ca = checks.build_check_assessment(cycle_id="cycle-2026",
                                           cycle_control_id="cycle-2026:2.5.1",
                                           check_definition_id="chk-1", now=_NOW)
        before = ca["assessment_status"]
        links = [_link(check_assessment_id=ca["id"], role="primary", observed_at=_NOW)]
        checks.apply_check_assessment_update(
            ca, actor="collector", now=_NOW,
            evidence_status=derive_evidence_status(links, now=_NOW))
        self.assertEqual(ca["evidence_status"], "available")
        self.assertEqual(ca["assessment_status"], before)
        self.assertEqual(before, "not_assessed")


class SummaryTest(unittest.TestCase):
    def test_counts_by_role_and_kind(self) -> None:
        s = link_summary([_link(role="primary", evidence_kind="live_observation"),
                          _link(evidence_ref="ev-2", evidence_kind="control_evidence")])
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["by_role"]["primary"], 1)
        self.assertEqual(s["automated"], 1)
        self.assertEqual(s["manual"], 1)


class SourceToCheckTest(unittest.TestCase):
    """v0.6 의 구조 변화 — 자동증적은 통제가 아니라 세부점검에 붙는다."""

    @classmethod
    def setUpClass(cls) -> None:
        catalog = load_catalog()
        defs = plan_catalog_import(catalog["controls"], now=_NOW)["control_definitions"]
        cls.checks = checks.plan_check_import(
            checks.load_check_documents(), defs, now=_NOW)["check_definitions"]

    def test_ldap_supports_specific_checks_not_whole_controls(self) -> None:
        supported = checks_supported_by_source("ldap", self.checks)
        self.assertTrue(supported)
        codes = {s["display_code"] for s in supported}
        self.assertIn("2.5.1-C01", codes)
        # 전부를 덮지는 않는다 — 무엇이 안 덮이는지가 드러나야 한다.
        self.assertLess(len(supported), len(self.checks))

    def test_source_mapping_comes_from_content_not_code(self) -> None:
        """코드에 소스별 분기를 심지 않는다 — 콘텐츠가 후보를 말한다."""
        code_review = checks_supported_by_source("code_review", self.checks)
        self.assertEqual({s["display_code"] for s in code_review}, {"2.5.4-C03"})

    def test_unknown_source_supports_nothing(self) -> None:
        self.assertEqual(checks_supported_by_source("nonexistent", self.checks), [])

    def test_matching_is_case_insensitive(self) -> None:
        self.assertEqual(len(checks_supported_by_source("LDAP", self.checks)),
                         len(checks_supported_by_source("ldap", self.checks)))


class GapCarriesCheckTest(unittest.TestCase):
    """조치는 신규 테이블이 아니라 기존 Gap 워크플로에 세부점검 출처만 더한다."""

    def test_gap_records_originating_check(self) -> None:
        from mori_soc.services.gap_workflow import build_gap
        gap = build_gap(source="check_assessment", control_id="2.5.1", key="c02",
                        title="퇴직자 계정 잔존", detail="3건", now=_NOW,
                        check_id="isms-p:2023:2.5.1:2.5.1-c02")
        self.assertEqual(gap["check_id"], "isms-p:2023:2.5.1:2.5.1-c02")
        self.assertEqual(gap["status"], "candidate")

    def test_existing_callers_unaffected(self) -> None:
        """check_id 를 안 주면 기존과 동일한 통제 단위 Gap 이다."""
        from mori_soc.services.gap_workflow import build_gap
        gap = build_gap(source="scan", control_id="2.5.1", key="k", title="t",
                        detail="d", now=_NOW)
        self.assertEqual(gap["check_id"], "")


if __name__ == "__main__":
    unittest.main()
