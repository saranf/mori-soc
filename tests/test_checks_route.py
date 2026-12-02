"""세부점검 조회 라우트 + UI 규율 (v0.6 PR6).

라우트가 지키는 것:
  - 세부점검이 없는 통제도 빈 목록이 아니라 `checks_defined=false` 로 **명시**한다.
  - 판정이 없으면 '모름'이지 '통과'가 아니다.
  - 심사원 안내의 caveats(증명되지 않는 것) 자리가 응답에 항상 있다.

UI 가 지키는 것:
  - 색만으로 의미를 전달하지 않는다 — 상태 배지에 항상 텍스트 라벨이 붙는다.
  - 신규 문자열은 한/영 동시에 존재한다.
"""
from __future__ import annotations

import pathlib
import re
import unittest

_JS = (pathlib.Path(__file__).resolve().parent.parent
       / "src" / "mori_soc" / "api" / "static" / "js" / "dashboard.js").read_text(encoding="utf-8")


class RouteRegistrationTest(unittest.TestCase):
    def test_route_module_is_registered_in_server(self) -> None:
        server = (pathlib.Path(__file__).resolve().parent.parent
                  / "src" / "mori_soc" / "api" / "server.py").read_text(encoding="utf-8")
        self.assertIn("from mori_soc.api.routes.checks import register_checks", server)
        self.assertIn("register_checks(ctx)", server)

    def test_new_endpoints_live_outside_compliance(self) -> None:
        """compliance.py 는 이미 90KB — 신규 엔드포인트를 여기 더하지 않는다."""
        compliance = (pathlib.Path(__file__).resolve().parent.parent
                      / "src" / "mori_soc" / "api" / "routes" / "compliance.py").read_text(encoding="utf-8")
        self.assertNotIn("/checks", compliance.replace("/controls/detail/{control_id}/checks", ""))


class ResponseShapeTest(unittest.TestCase):
    """라우트 본문을 직접 호출하지 않고, 계약이 코드에 있는지 확인한다(DB 비의존)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.src = (pathlib.Path(__file__).resolve().parent.parent
                   / "src" / "mori_soc" / "api" / "routes" / "checks.py").read_text(encoding="utf-8")

    def test_declares_checks_defined(self) -> None:
        self.assertIn('"checks_defined"', self.src)

    def test_missing_assessment_defaults_to_not_assessed(self) -> None:
        """판정이 없을 때 통과로 보이게 하는 기본값이 있으면 안 된다."""
        self.assertIn('or "not_assessed"', self.src)
        self.assertIn('or "missing"', self.src)
        self.assertNotIn('or "effective"', self.src)
        self.assertNotIn('or "approved"', self.src)

    def test_caveats_always_present_in_payload(self) -> None:
        self.assertIn('"caveats"', self.src)

    def test_governance_failure_falls_back_instead_of_500(self) -> None:
        self.assertIn("logger.warning", self.src)


class PaletteAndLabelTest(unittest.TestCase):
    """georu 디자인 시스템 + 색만으로 의미 전달 금지.

    배지는 MoriUI.statusBadge 하나로만 낸다 — 톤 · 아이콘 · 글자가 늘 함께 나오고,
    색은 테마 토큰에서 온다. 세부점검 UI 코드에 hex · 인라인 style 이 직접 들어오면 실패한다.
    """

    def setUp(self) -> None:
        self.section = _JS[_JS.index("async function _ctlRenderChecks"):
                           _JS.index("/* M2-7: 통제 이행 상태 편집 폼")]

    def test_no_hardcoded_color_or_inline_style(self) -> None:
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,6}\b", self.section), [])
        self.assertNotIn("style=", self.section)

    def test_badges_go_through_status_badge(self) -> None:
        """statusBadge 는 늘 텍스트 라벨을 낸다 — 색각 이상 · 흑백 출력에서도 의미가 남는다."""
        self.assertIn("statusBadge('check_assessment'", self.section)
        self.assertIn("statusBadge('check_evidence'", self.section)

    def test_no_decorative_emoji_in_checks_ui(self) -> None:
        emoji = re.findall(r"[\U0001F300-\U0001FAFF\u2700-\u27BF\u2600-\u26FF]", self.section)
        self.assertEqual(emoji, [], f"장식 이모지 발견: {emoji}")

    def test_undefined_controls_are_labelled_not_blank(self) -> None:
        self.assertIn("dash.chk.undefined", self.section)

    def test_section_is_wired_into_control_detail(self) -> None:
        self.assertIn("data-chk-sec", _JS)
        self.assertIn("_ctlRenderChecks(id, box.querySelector('[data-chk-sec]'))", _JS)


class I18nParityTest(unittest.TestCase):
    def test_every_new_key_exists_in_both_languages(self) -> None:
        from mori_soc.api import i18n
        ko = i18n._DASHBOARD_I18N.get("ko", {})
        en = i18n._DASHBOARD_I18N.get("en", {})
        new_keys = sorted(k for k in ko if k.startswith("dash.chk."))
        self.assertTrue(new_keys, "세부점검 i18n 키가 하나도 없습니다.")
        missing = [k for k in new_keys if k not in en]
        self.assertEqual(missing, [], f"영문 누락: {missing}")

    def test_status_vocabulary_is_fully_registered(self) -> None:
        """상태 어휘가 STATUS 표에 하나라도 없으면 화면에 원문 코드가 회색 배지로 노출된다.
        STATUS 가 ui.status.* 번역 키(ko/en)를 만들므로 표만 맞으면 번역도 맞다."""
        from mori_soc.api._ui_kit import STATUS
        from mori_soc.services.check_rollup import ASSESSMENT_ORDER, EVIDENCE_ORDER
        self.assertEqual(set(STATUS["check_assessment"]), set(ASSESSMENT_ORDER))
        self.assertEqual(set(STATUS["check_evidence"]), set(EVIDENCE_ORDER))
        for kind in ("check_assessment", "check_evidence"):
            for value, (_tone, _icon, ko, en) in STATUS[kind].items():
                self.assertTrue(ko and en, f"{kind}.{value} 라벨 누락")

    def test_failures_are_never_toned_as_success(self) -> None:
        """확인된 실패 · 모름이 초록으로 보이면 안 된다."""
        from mori_soc.api._ui_kit import STATUS
        a, e = STATUS["check_assessment"], STATUS["check_evidence"]
        for v in ("ineffective", "design_deficient"):
            self.assertEqual(a[v][0], "danger")
        self.assertEqual(a["not_assessed"][0], "neutral")
        self.assertNotEqual(e["missing"][0], "success")

if __name__ == "__main__":
    unittest.main()
