"""CheckDefinition — 세부점검 정의(v0.6 PR3).

지키는 것:
  - 통제 아래 실제 평가 단위가 생성되고, 버전 안에서 식별자가 유일하다.
  - 검증이 예외가 아니라 **오류 목록**을 돌려준다(한 파일이 깨져도 나머지를 계속 센다).
  - 세부점검이 없는 통제도 default check 로 폴백해 화면이 비지 않는다.
  - 저작된 것만 센다 — 미저작 통제를 '보유'로 세지 않는다.
"""
from __future__ import annotations

import unittest

from mori_soc.services import checks, control_catalog
from mori_soc.services.control_governance import plan_catalog_import

_NOW = "2026-01-01T00:00:00Z"


def _control_definitions() -> list[dict]:
    catalog = control_catalog.load_catalog()
    return plan_catalog_import(catalog["controls"], now=_NOW, created_by="test")["control_definitions"]


class BuildTest(unittest.TestCase):
    def _build(self, **kw):
        base = dict(framework_version_id="isms-p:2023",
                    control_definition_id="isms-p:2023:2.5.1",
                    display_code="2.5.1-C01", title="계정 발급 승인", sequence=1)
        base.update(kw)
        return checks.build_check_definition(**base)

    def test_identifiers(self) -> None:
        rec = self._build()
        self.assertEqual(rec["check_id"], "isms-p:2023:2.5.1:2.5.1-c01")
        self.assertEqual(rec["check_uid"], "2.5.1-c01")
        self.assertEqual(rec["display_code"], "2.5.1-C01")

    def test_content_hash_is_stamped(self) -> None:
        self.assertTrue(self._build()["content_hash"].startswith("sha256:"))

    def test_same_content_same_hash(self) -> None:
        """버전 안에서 불변 — 같은 내용이면 같은 지문이어야 diff·무결성이 성립한다."""
        self.assertEqual(self._build()["content_hash"], self._build()["content_hash"])

    def test_changed_content_changes_hash(self) -> None:
        self.assertNotEqual(self._build()["content_hash"],
                            self._build(title="다른 제목")["content_hash"])

    def test_defaults_are_conservative(self) -> None:
        rec = self._build()
        self.assertEqual(rec["applicability_rule"], {"scope": "always"})
        self.assertEqual(rec["evidence_requirements"], {})
        self.assertEqual(rec["automation_candidates"], [])

    def test_unknown_interpretation_layers_are_dropped(self) -> None:
        rec = self._build(interpretations={"mori_summary": "요약", "made_up": "x"})
        self.assertEqual(rec["interpretations"]["mori_summary"], "요약")
        self.assertNotIn("made_up", rec["interpretations"])

    def test_display_code_helper(self) -> None:
        self.assertEqual(checks.check_display_code("2.5.1", 1), "2.5.1-C01")
        self.assertEqual(checks.check_display_code("2.5.1", 12), "2.5.1-C12")


class ValidateTest(unittest.TestCase):
    def _valid(self):
        return checks.build_check_definition(
            framework_version_id="isms-p:2023", control_definition_id="isms-p:2023:2.5.1",
            display_code="2.5.1-C01", title="t", sequence=1)

    def test_valid_record_has_no_errors(self) -> None:
        self.assertEqual(checks.validate_check_definition(self._valid()), [])

    def test_missing_required_field_is_reported(self) -> None:
        rec = self._valid(); rec["title"] = ""
        self.assertTrue(any("title" in e for e in checks.validate_check_definition(rec)))

    def test_unknown_applicability_scope_is_reported(self) -> None:
        rec = self._valid(); rec["applicability_rule"] = {"scope": "sometimes"}
        self.assertTrue(any("sometimes" in e for e in checks.validate_check_definition(rec)))

    def test_bad_automation_candidates_is_reported(self) -> None:
        rec = self._valid(); rec["automation_candidates"] = [1, 2]
        self.assertTrue(any("automation_candidates" in e
                            for e in checks.validate_check_definition(rec)))

    def test_validation_returns_list_not_raises(self) -> None:
        """한 건이 깨져도 나머지를 계속 세기 위해 예외를 던지지 않는다."""
        self.assertIsInstance(checks.validate_check_definition({}), list)


class DefaultCheckTest(unittest.TestCase):
    def test_control_without_checks_gets_default(self) -> None:
        control = next(c for c in _control_definitions() if c["display_code"] == "1.1.1")
        rec = checks.default_check_for_control(control, now=_NOW)
        self.assertEqual(rec["display_code"], "1.1.1-C00")
        self.assertEqual(checks.validate_check_definition(rec), [])

    def test_default_is_labelled_so_ui_can_say_undefined(self) -> None:
        """저작되지 않은 것을 저작된 것처럼 보이게 하지 않는다."""
        control = next(c for c in _control_definitions() if c["display_code"] == "1.1.1")
        self.assertTrue(checks.default_check_for_control(control)["metadata"]["is_default"])


class ImportPilotTest(unittest.TestCase):
    """실제 저작한 파일럿 콘텐츠(2.5 절)로 적재."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.result = checks.plan_check_import(
            checks.load_check_documents(), _control_definitions(), now=_NOW, created_by="test")

    def test_imports_without_errors(self) -> None:
        self.assertEqual(self.result["errors"], [])
        self.assertEqual(self.result["unmatched"], [])

    def test_every_check_is_valid(self) -> None:
        for rec in self.result["check_definitions"]:
            self.assertEqual(checks.validate_check_definition(rec), [], rec["display_code"])

    def test_check_ids_unique_within_version(self) -> None:
        ids = [r["check_id"] for r in self.result["check_definitions"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_display_codes_unique_within_control(self) -> None:
        seen: set[tuple[str, str]] = set()
        for r in self.result["check_definitions"]:
            key = (r["control_definition_id"], r["display_code"])
            self.assertNotIn(key, seen, f"중복 표시번호: {key}")
            seen.add(key)

    def test_every_check_links_to_an_existing_control(self) -> None:
        control_ids = {c["control_id"] for c in _control_definitions()}
        for r in self.result["check_definitions"]:
            self.assertIn(r["control_definition_id"], control_ids)

    def test_duplicate_display_code_is_rejected_not_silently_overwritten(self) -> None:
        """check_id 가 PK 라 중복이 적재되면 두 번째가 첫 번째를 upsert 로 덮어쓴다.

        저작 중 점검 블록을 복사하고 sequence 를 안 고치면 바로 생기는 상황이고,
        DB 까지 가면 조용한 데이터 손실이거나 psycopg 예외다. 적재 전에 잡는다.
        """
        doc = {"control": "2.5.1", "checks": [{"title_ko": "A", "sequence": 1},
                                              {"title_ko": "B", "sequence": 1}]}
        res = checks.plan_check_import([doc], _control_definitions(), now=_NOW)
        self.assertEqual(len(res["check_definitions"]), 1, "중복은 적재되면 안 된다.")
        self.assertTrue(any("표시번호" in e for e in res["errors"]))
        # 살아남은 것은 첫 건이다 — 나중 것이 앞 것을 덮지 않는다.
        self.assertEqual(res["check_definitions"][0]["title"], "A")

    def test_explicit_duplicate_display_code_is_rejected(self) -> None:
        doc = {"control": "2.5.1", "checks": [
            {"title_ko": "A", "display_code": "2.5.1-C01"},
            {"title_ko": "B", "display_code": "2.5.1-C01"}]}
        res = checks.plan_check_import([doc], _control_definitions(), now=_NOW)
        self.assertEqual(len(res["check_definitions"]), 1)

    def test_duplicate_check_uid_within_version_is_rejected(self) -> None:
        """UNIQUE(framework_version_id, check_uid) 를 DB 대신 여기서 먼저 잡는다."""
        doc = {"control": "2.5.1", "checks": [
            {"title_ko": "A", "check_uid": "same", "sequence": 1},
            {"title_ko": "B", "check_uid": "same", "sequence": 2}]}
        res = checks.plan_check_import([doc], _control_definitions(), now=_NOW)
        self.assertEqual(len(res["check_definitions"]), 1)
        self.assertTrue(any("check_uid" in e for e in res["errors"]))

    def test_duplicate_uid_across_documents_is_caught(self) -> None:
        """중복은 파일 하나 안이 아니라 **버전 전체**에서 유일해야 한다."""
        docs = [{"control": "2.5.1", "checks": [{"title_ko": "A", "check_uid": "dup", "sequence": 1}]},
                {"control": "2.5.2", "checks": [{"title_ko": "B", "check_uid": "dup", "sequence": 1}]}]
        res = checks.plan_check_import(docs, _control_definitions(), now=_NOW)
        self.assertEqual(len(res["check_definitions"]), 1)
        self.assertTrue(any("check_uid" in e for e in res["errors"]))

    def test_pilot_content_has_no_duplicates(self) -> None:
        """실제 저작 콘텐츠가 이 규칙을 이미 지키고 있는지."""
        res = checks.plan_check_import(checks.load_check_documents(),
                                       _control_definitions(), now=_NOW)
        self.assertEqual(res["errors"], [])
        self.assertEqual(len(res["check_definitions"]), 21)

    def test_unmatched_control_is_reported_not_silently_dropped(self) -> None:
        """저작한 콘텐츠가 조용히 사라지면 왜 안 보이는지 알 수 없다."""
        res = checks.plan_check_import([{"control": "9.9.9", "checks": [{"title_ko": "x"}]}],
                                       _control_definitions())
        self.assertEqual(res["unmatched"], ["9.9.9"])
        self.assertEqual(res["check_definitions"], [])


class ContentHonestyTest(unittest.TestCase):
    """콘텐츠 정직성 — 공식 고시 원문이 아님을 명시해야 한다."""

    def test_manifest_declares_content_origin(self) -> None:
        for m in checks.authoring_summary()["manifests"]:
            self.assertEqual(m["content_origin"], "mori_summary")
            self.assertFalse(m["official_text_included"],
                             "공식 고시 원문을 포함한다고 표기하면 라이선스·정확성 주장이 달라진다.")

    def test_authoring_summary_counts_only_what_is_authored(self) -> None:
        summary = checks.authoring_summary()
        total_controls = len(_control_definitions())
        self.assertGreater(summary["checks_authored"], 0)
        self.assertLess(summary["controls_with_checks"], total_controls,
                        "파일럿 단계이므로 전 통제가 저작되었을 리 없다.")

    def test_every_authored_check_has_a_playbook_entry(self) -> None:
        """심사원 관점 안내 없이 점검만 있으면 '체크박스 제품'이 된다."""
        missing = [r["check_uid"] for r in checks.plan_check_import(
            checks.load_check_documents(), _control_definitions())["check_definitions"]
            if checks.playbook_for_check(r["check_uid"]) is None]
        self.assertEqual(missing, [], f"playbook 이 없는 점검: {missing}")

    def test_playbook_entries_carry_caveats(self) -> None:
        """'이 증적으로는 증명할 수 없는 것'을 명시하는 자리가 비면 안 된다."""
        for doc in checks.load_check_catalog()["playbooks"]:
            for item in doc["checks"]:
                self.assertTrue(item.get("caveats"),
                                f"{item.get('check_uid')} 에 caveats 가 없습니다.")


if __name__ == "__main__":
    unittest.main()
