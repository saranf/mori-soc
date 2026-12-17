"""공용 UI 부품 (다음 계획 1단계) — 상태표 단일 출처 · 번역 · 페이지 연결 · 미리보기 쪽.

① 상태표의 모든 (kind, value) 가 대시보드 · 콘솔 사전 ko/en 에 있다 (영어 화면에 한글이 새지 않게)
② 톤 · 아이콘이 정의된 값만 쓴다
③ 대시보드 · 콘솔이 window.MORI_UI + components.css + ui-kit.js 를 싣는다
④ /design/components 는 데모 모드에서만 열린다
"""
from __future__ import annotations

import json
import os
import re
import unittest
from unittest.mock import patch

from mori_soc.api import i18n
from mori_soc.api._ui_kit import (
    ICONS,
    STATUS,
    TONE_ICON,
    TONES,
    UI_TEXT,
    ui_kit_bootstrap_json,
)
from mori_soc.api.templates import render_query_console_html, render_user_dashboard_html
from mori_soc.api.templates.design_preview import render_design_preview_html

try:
    from fastapi.testclient import TestClient  # noqa: F401

    _HAVE_FASTAPI = True
except Exception:  # pragma: no cover
    _HAVE_FASTAPI = False


class StatusTableTest(unittest.TestCase):
    def test_tones_and_icons_are_known(self) -> None:
        for kind, values in STATUS.items():
            for value, (tone, icon, ko, en) in values.items():
                self.assertIn(tone, TONES, f"{kind}.{value}")
                self.assertIn(icon or TONE_ICON[tone], ICONS, f"{kind}.{value}")
                self.assertTrue(ko.strip() and en.strip(), f"{kind}.{value} 글자 없음")
                self.assertIsNone(re.search(r"[가-힣]", en), f"{kind}.{value} 영어 글자에 한글")

    def test_every_status_translated_on_both_pages(self) -> None:
        for name, d in (("dashboard", i18n._DASHBOARD_I18N), ("admin", i18n._ADMIN_I18N)):
            for lang in ("ko", "en"):
                for kind, values in STATUS.items():
                    for value in values:
                        self.assertIn(f"ui.status.{kind}.{value}", d[lang], f"{name}/{lang}")
                for key in UI_TEXT:
                    self.assertIn(key, d[lang], f"{name}/{lang}")

    def test_bootstrap_is_json_and_script_safe(self) -> None:
        boot = json.loads(ui_kit_bootstrap_json())
        self.assertEqual(set(boot["status"]), set(STATUS))
        self.assertEqual(boot["status"]["triage"]["pending"]["tone"], "warning")

    def test_unified_rules(self) -> None:
        """컨펌한 통일 규칙이 깨지지 않게 — 같은 의미는 같은 톤."""
        tone = lambda k, v: STATUS[k][v][0]  # noqa: E731
        self.assertEqual(tone("triage", "pending"), tone("incident", "open"))        # 사람이 봐야 함 = 주의
        self.assertEqual(tone("triage", "reviewing"), tone("incident", "investigating"))  # 진행 중
        self.assertNotEqual(tone("risk", "높음"), tone("risk", "중간"))              # 예전엔 같은 색이었음
        self.assertEqual(tone("risk", "매우높음"), "critical")
        self.assertEqual(tone("remediation", "no_plan"), tone("triage", "pending"))   # 사람이 봐야 함
        self.assertEqual(tone("remediation", "planned"), tone("triage", "reviewing"))  # 진행 중
        self.assertEqual(tone("collector", "error"), tone("host", "offline"))        # 수집기 오류 = 위험 (6단계)
        self.assertEqual(tone("collector", "stale"), tone("triage", "pending"))      # 오래됨 = 사람이 봐야 함
        # 7단계 — 콘솔 현황 · 권한
        self.assertEqual(tone("connector", "not_configured"), tone("triage", "pending"))   # 사람이 봐야 함 = 주의
        self.assertEqual(tone("posture", "insecure"), tone("host", "offline"))             # 위험
        self.assertEqual(tone("connector", "configured"), tone("remediation", "planned"))  # 진행 중 = 안내

    def test_collector_and_stepper_text(self) -> None:
        # 6단계 — 수집기 상태 6값(B13: inactive=미설정) · 단계 표시 글자 3개
        self.assertEqual(set(STATUS["collector"]), {"success", "running", "error", "unknown", "inactive", "stale"})
        for key in ("ui.step.done", "ui.step.now", "ui.step.todo"):
            self.assertIn(key, UI_TEXT)
            self.assertIsNone(re.search(r"[가-힣]", UI_TEXT[key][1]), key)


    def test_step7_kinds_and_text(self) -> None:
        # 7단계 — 새 kind 5종 · 복사/저장 글자 5개 · 아이콘 2개
        self.assertEqual(set(STATUS["connector"]), {"connected", "configured", "waiting", "not_configured"})
        self.assertEqual(set(STATUS["posture"]), {"hardened", "insecure", "unknown"})
        self.assertEqual(set(STATUS["readiness"]), {"ready", "not_ready"})
        self.assertEqual(set(STATUS["service"]), {"enabled", "disabled"})
        self.assertEqual(set(STATUS["tab_override"]), {"custom", "default"})
        for key in ("ui.copy", "ui.copied", "ui.save", "ui.saved", "ui.saving"):
            self.assertIn(key, UI_TEXT)
            self.assertIsNone(re.search(r"[가-힣]", UI_TEXT[key][1]), key)
        for name in ("action_copy", "action_key"):
            self.assertIn(name, ICONS)

    def test_step8_risk_assess(self) -> None:
        # 8단계 — 위험 평가 상태 3값 (ko/en), 판단 전은 색 없음, 위험도 높음 ≠ 중간 (B3 회귀)
        tone = lambda k, v: STATUS[k][v][0]  # noqa: E731
        self.assertEqual(set(STATUS["risk_assess"]), {"assessed", "suggested", "doa_accept"})
        self.assertEqual(tone("risk_assess", "suggested"), "neutral")
        self.assertNotEqual(tone("risk", "높음"), tone("risk", "중간"))
        for v, (_tone, _icon, ko, en) in STATUS["risk_assess"].items():
            self.assertTrue(ko, v)
            self.assertIsNone(re.search(r"[가-힣]", en), v)
        for name in ("action_download", "action_upload"):
            self.assertIn(name, ICONS)

    def test_step9_kinds(self) -> None:
        # 9단계 (T3) — 심사 준비 새 kind 4종 + remediation.exception_soon, 통일 규칙 2줄 (§0-7)
        tone = lambda k, v: STATUS[k][v][0]  # noqa: E731
        self.assertEqual(set(STATUS["catalog"]), {"draft", "reviewed"})
        self.assertEqual(set(STATUS["flowreview"]), {"confirmed", "pending"})
        self.assertEqual(set(STATUS["scan"]), {"verified", "unverified", "varies"})
        self.assertEqual(set(STATUS["apikey"]), {"on", "off"})
        self.assertIn("exception_soon", STATUS["remediation"])
        # 사람이 봐야 함 = 주의 — 초안 꼬리표 · 담당자 확인 전 · 미확인 알림
        self.assertEqual(tone("catalog", "draft"), tone("flowreview", "pending"))
        self.assertEqual(tone("flowreview", "pending"), tone("triage", "pending"))
        self.assertEqual(tone("scan", "verified"), tone("flowreview", "confirmed"))
        # readiness(코드 스캔 붙이기 준비 여부)는 심사 준비율과 무관 — 값이 그대로 두 개
        self.assertEqual(set(STATUS["readiness"]), {"ready", "not_ready"})
        for kind in ("catalog", "flowreview", "scan", "apikey"):
            for v, (_tone, _icon, ko, en) in STATUS[kind].items():
                self.assertTrue(ko, f"{kind}.{v}")
                self.assertIsNone(re.search(r"[가-힣]", en), f"{kind}.{v}")
        # 심사 KPI · 도넛 · 코드 블록이 쓰는 아이콘
        for name in ("data_checklist", "status_clock", "status_activity", "action_check", "action_refresh",
                     "nav_external", "nav_chevron-right", "action_copy", "status_warning"):
            self.assertIn(name, ICONS)


class ReviewRegressionTest(unittest.TestCase):
    """코드 리뷰(3단계)에서 나온 문제의 회귀 방지."""

    def test_kpi_icons_exist(self) -> None:
        # '전체' KPI 가 쓰는 아이콘이 표에 없으면 빈 아이콘이 나왔다
        # 6단계: 대시보드 홈 KPI · 단계 표시 · 원본 도구 링크가 쓰는 이름까지
        for name in ("status_bell", "nav_list", "infra_server", "data_checklist", "people_shield", "status_activity",
                     "action_tool", "action_check", "nav_external", "nav_close", "status_success", "status_warning",
                     "status_error"):
            self.assertIn(name, ICONS)

    def test_step6_components_css(self) -> None:
        # 6단계 공용 더하기가 components.css 에 있고, CSS content 에 한글이 박혀 있지 않다 (B5 — 영어 화면에 '지금' 이 남았다)
        import pathlib

        import mori_soc.api.templates.dashboard as dash_mod
        css_dir = pathlib.Path(dash_mod.__file__).parent.parent / "static" / "css"
        comp = (css_dir / "components.css").read_text(encoding="utf-8")
        for sel in (".ui-stepper", ".ui-progress", ".ui-seg", ".ui-checks", ".ui-kpis.sm"):
            self.assertIn(sel, comp, f"components.css 에 {sel} 없음")
        for name in ("components.css", "dashboard.css", "shell.css"):
            text = (css_dir / name).read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"""content:\s*["'][^"']*[가-힣]""", text), [], f"{name} 의 content 에 한글")

    def test_step6_ui_kit_js_exports(self) -> None:
        import pathlib

        import mori_soc.api.templates.dashboard as dash_mod
        js = (pathlib.Path(dash_mod.__file__).parent.parent / "static" / "js" / "ui-kit.js").read_text(encoding="utf-8")
        for s in ("function stepper(steps, opts)", "function progress(pct, opts)", "stepper: stepper", "progress: progress",
                  "o.progress != null", "'ui.step.' + st"):
            self.assertIn(s, js, f"ui-kit.js 에 {s} 없음")

    def test_step6_preview_samples(self) -> None:
        html = render_design_preview_html()
        for s in ('id="stepper"', "U.stepper(", "U.progress(", 'class="ui-seg"', 'class="ui-checks"', "ui-kpis sm"):
            self.assertIn(s, html, f"미리보기에 {s} 견본 없음")
        self.assertNotIn("_heroKpi", html)

    def test_step9_components(self) -> None:
        # 9단계 (T4) — 도넛 · 접이 · 결과 글자 · 코드 복사 · 링크 단추가 components.css 에, ring · code 가 ui-kit.js 에,
        # 미리보기 쪽에 도넛 0% · 46% · 100% · 값 없음 견본
        import pathlib

        import mori_soc.api.templates.dashboard as dash_mod
        static = pathlib.Path(dash_mod.__file__).parent.parent / "static"
        comp = (static / "css" / "components.css").read_text(encoding="utf-8")
        for sel in (".ui-ring", ".ui-ring.lg", "details.ui-fold", ".ui-msg", ".ui-msg.t-success", ".ui-code-wrap", ".ui-link", ".ui-table .pre"):
            self.assertIn(sel, comp, f"components.css 에 {sel} 없음")
        block = comp[comp.index("9단계 공용 더하기"):]
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", block), [], "9단계 블록에 hex 색")
        js = (static / "js" / "ui-kit.js").read_text(encoding="utf-8")
        for s in ("function ring(pct, opts)", "function code(text, opts)", "ring: ring", "code: code", "data-ui-copy", "stroke-dasharray"):
            self.assertIn(s, js, f"ui-kit.js 에 {s} 없음")
        ring_src = js[js.index("function ring(pct, opts)"):js.index("function code(text, opts)")]
        self.assertNotIn("style=", ring_src)
        html = render_design_preview_html()
        for s in ('id="rings"', "U.ring(", "[0, 46, 100, null]", 'class="ui-fold"', "U.code('name: code-review\\non", "ui-link"):
            self.assertIn(s, html, f"미리보기에 {s} 견본 없음")

    def test_commented_url_env_is_empty(self) -> None:
        # .env 의 `KEY=   # 예: https://…` 가 값으로 읽혀 Wazuh 링크가 주석 글자로 걸렸다
        from mori_soc.api.templates._common import _url_env

        with patch.dict(os.environ, {"X_URL": "# 예: https://wazuh.example (비우면 숨김)"}):
            self.assertEqual(_url_env("X_URL"), "")
        with patch.dict(os.environ, {"X_URL": " https://wazuh.example "}):
            self.assertEqual(_url_env("X_URL"), "https://wazuh.example")

    def test_incident_title_not_overwritten_by_i18n(self) -> None:
        # 언어 전환(applyI18n)이 열린 모달의 인시던트 제목을 '인시던트 상세'로 덮었다
        # Phase B: 상세는 슬라이드 패널 — 제목은 MoriUI.panel 이 그린다(언어 전환에도 panel.title 로 준 제목 유지), 템플릿에는 data-i18n 제목이 없음
        html = render_user_dashboard_html()
        self.assertRegex(html, r'<aside data-panel="incident" id="incident_modal"')
        self.assertNotIn('id="incident_modal_title" data-i18n', html)


class PageWiringTest(unittest.TestCase):
    def test_pages_load_ui_kit(self) -> None:
        for name, html in (("dashboard", render_user_dashboard_html()), ("console", render_query_console_html()),
                           ("preview", render_design_preview_html())):
            self.assertIn("window.MORI_UI=", html, name)
            self.assertRegex(html, r'/static/css/components\.css\?v=[0-9a-f]{8}', name)
            self.assertRegex(html, r'/static/js/ui-kit\.js\?v=[0-9a-f]{8}', name)
            self.assertNotIn("__UI_KIT__", html, name)
            # 부트스트랩이 ui-kit.js 보다 먼저
            self.assertLess(html.index("window.MORI_UI="), html.index("/static/js/ui-kit.js"), name)


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi 미설치 — 런타임 테스트 스킵")
class PreviewRouteTest(unittest.TestCase):
    def _client(self, demo: str):
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        env = {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DEMO_MODE": demo}
        with patch.dict(os.environ, env, clear=False):
            return TestClient(create_app(QueryService(InMemoryQueryStore())))

    def test_demo_only(self) -> None:
        with patch.dict(os.environ, {"MORI_DEMO_MODE": "true"}):
            r = self._client("true").get("/design/components")
            self.assertEqual(r.status_code, 200)
            self.assertIn("공용 부품 미리보기", r.text)
        # 운영 모드(명시 false 또는 MORI_PROFILE=production)에서만 404 — 데모 계정이 생기는 조건과 같은 판정
        with patch.dict(os.environ, {"MORI_DEMO_MODE": "false", "MORI_ALLOW_INSECURE_AUTH": "true"}):
            self.assertEqual(self._client("false").get("/design/components").status_code, 404)
        with patch.dict(os.environ, {"MORI_DEMO_MODE": "true", "MORI_PROFILE": "production", "MORI_ALLOW_INSECURE_AUTH": "true"}):
            self.assertEqual(self._client("true").get("/design/components").status_code, 404)


if __name__ == "__main__":
    unittest.main()
