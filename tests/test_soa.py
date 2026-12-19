"""SoA(ISO 27001 적용선언서) 생성 로직 — 적용/제외·근거·이행상태·CSV.

순수 로직 + CSV(stdlib)만 검증(PDF는 reportlab 필요라 라이브에서). fastapi 불필요.
"""
from __future__ import annotations

import unittest

from mori_soc.services.soa import build_soa_rows, soa_summary, soa_to_csv

CATALOG = {"controls": [
    {"id": "A.8.15", "framework": "iso27001", "title_en": "Logging", "status": "reviewed",
     "intent_en": "Produce and protect logs.", "evidence_sources": ["loki", "wazuh"]},
    {"id": "A.8.2", "framework": "iso27001", "title_en": "Privileged access rights", "status": "draft",
     "intent_en": "Restrict privileged access.", "evidence_sources": []},
    {"id": "A.7.1", "framework": "iso27001", "title_en": "Physical security perimeters", "status": "draft",
     "intent_en": "Define secure areas.", "evidence_sources": []},
    {"id": "2.9.4", "framework": "isms-p", "title_ko": "로그관리"},  # ISO 아님 → 제외
]}
STATUS = {
    "A.8.15": {"status": "이행", "owner": "sec", "exception_reason": ""},
    "A.7.1": {"status": "해당없음", "exception_reason": "No physical datacenter; cloud-only."},
}


class BuildSoaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rows = build_soa_rows(CATALOG, STATUS)

    def test_only_iso_and_sorted(self) -> None:
        self.assertEqual([r["id"] for r in self.rows], ["A.7.1", "A.8.2", "A.8.15"])

    def test_implemented(self) -> None:
        r = next(r for r in self.rows if r["id"] == "A.8.15")
        self.assertTrue(r["applicable"])
        self.assertEqual(r["impl_status"], "Implemented")
        self.assertEqual(r["justification"], "Produce and protect logs.")
        self.assertTrue(r["reviewed"])

    def test_excluded_uses_reason(self) -> None:
        r = next(r for r in self.rows if r["id"] == "A.7.1")
        self.assertFalse(r["applicable"])
        self.assertEqual(r["impl_status"], "N/A")
        self.assertEqual(r["justification"], "No physical datacenter; cloud-only.")

    def test_no_status_is_not_assessed_not_planned(self) -> None:
        # QA 2026-12-19: 아무도 상태를 정하지 않은 통제가 "Planned"로 찍혀 전부 계획이 선 것처럼 보였다
        r = next(r for r in self.rows if r["id"] == "A.8.2")
        self.assertTrue(r["applicable"])
        self.assertEqual(r["impl"], "not_assessed")
        self.assertEqual(r["impl_status"], "Not assessed")

    def test_planned_only_with_plan_or_due(self) -> None:
        rows = build_soa_rows(CATALOG, {"A.8.2": {"status": "미정", "due_date": "2027-03-31"}})
        r = next(r for r in rows if r["id"] == "A.8.2")
        self.assertEqual(r["impl"], "planned")
        self.assertIn("기한 2027-03-31", soa_to_csv(rows))
        self.assertIn("due 2027-03-31", soa_to_csv(rows, "en"))

    def test_evidence_is_a_separate_axis(self) -> None:
        # ADR-0003: 증적 기록이 있어도 이행 상태는 그대로 — 증적 상태는 따로 싣는다
        ev = {"A.8.2": [{"generated_at": "2026-12-01T00:00:00+00:00"}],
              "A.8.15": [{"generated_at": "2026-01-01T00:00:00+00:00"}]}
        rows = build_soa_rows(CATALOG, STATUS, ev, now_iso="2026-12-19T00:00:00+00:00")
        by = {r["id"]: r for r in rows}
        self.assertEqual((by["A.8.2"]["impl"], by["A.8.2"]["evidence_state"]), ("not_assessed", "fresh"))
        self.assertEqual(by["A.8.15"]["evidence_state"], "stale")
        self.assertEqual(by["A.7.1"]["evidence_state"], "none")
        s = soa_summary(rows)
        self.assertEqual((s["evidence_recorded"], s["evidence_fresh"], s["implemented"]), (2, 1, 1))

    def test_justification_fallbacks(self) -> None:
        cat = {"controls": [{"id": "A.5.1", "framework": "iso27001", "title_en": "Policies", "title_ko": "정책"},
                            {"id": "A.5.2", "framework": "iso27001", "title_en": "Roles"}],
               "mappings": [{"isms_p": "1.1.1", "iso27001": ["A.5.1"], "note_ko": "정책 수립", "note_en": "Policy"}]}
        by = {r["id"]: r for r in build_soa_rows(cat, {})}
        self.assertEqual(by["A.5.1"]["justification_source"], "mapping")
        self.assertIn("ISMS-P 1.1.1", by["A.5.1"]["justification_ko"])
        self.assertEqual(by["A.5.2"]["justification_ko"], "근거 미작성")
        self.assertNotIn("baseline control", soa_to_csv(list(by.values()), "en"))

    def test_summary(self) -> None:
        self.assertEqual(soa_summary(self.rows),
                         {"total": 3, "applicable": 2, "excluded": 1, "implemented": 1, "not_assessed": 1, "planned": 0,
                          "evidence_wired": 1, "evidence_wired_reviewed": 1, "evidence_recorded": 0, "evidence_fresh": 0})

    def test_csv_header_and_rows(self) -> None:
        en = soa_to_csv(self.rows, "en").strip().splitlines()
        self.assertEqual(en[0], "Control,Title,Applicable,Implementation,Justification,Owner,"
                                "Evidence sources (designated),Evidence records,Catalogue review")
        self.assertEqual(len(en), 4)  # header + 3
        ko = soa_to_csv(self.rows).strip().splitlines()
        self.assertEqual(ko[0], "통제,제목,적용,이행 상태,근거,담당자,증적 소스 지정,증적 기록,카탈로그 검토")
        self.assertIn("미평가", "\n".join(ko))
        self.assertIn("아니오", "\n".join(ko))  # A.7.1 적용=아니오

    def test_pdf_both_languages(self) -> None:
        try:
            import reportlab  # noqa: F401
        except ImportError:
            self.skipTest("reportlab 없음")
        from mori_soc.services.soa import soa_to_pdf
        for lang in ("ko", "en"):
            self.assertTrue(soa_to_pdf(self.rows, lang=lang).startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
