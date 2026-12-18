"""i18n 정합(개선③) — 코드가 런타임에 합성하는 tt() 키가 사전(ko·en)에 실제로 있는지.

`tt('onboarding.step.'+id, ...)` 처럼 접두사+변수로 만드는 키는 기계적 grep 으로 못 잡는다.
서비스가 내는 실제 id 로 완성 키를 만들어 사전 존재를 검증 → '새 id 추가 시 조용히 한글 폴백' 차단.
"""
from __future__ import annotations

import unittest

from mori_soc.api import i18n
from mori_soc.services.onboarding import (
    build_checklist,
    build_go_live,
    build_scan_setup,
    connector_catalog,
)

_ADMIN = i18n._ADMIN_I18N


def _all_admin_keys() -> set[str]:
    return set(_ADMIN.get("ko", {})) & set(_ADMIN.get("en", {}))


class ComposedI18nKeyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.keys = _all_admin_keys()

    def _assert_keys(self, prefix: str, ids: list[str]) -> None:
        missing = [f"{prefix}{i}" for i in ids if f"{prefix}{i}" not in self.keys]
        self.assertEqual(missing, [], f"사전에 없는 합성 키(→영어서 한글 폴백): {missing}")

    def test_checklist_step_keys(self) -> None:
        ids = [s["id"] for s in build_checklist({})["steps"]]
        self._assert_keys("onboarding.step.", ids)

    def test_connector_state_keys(self) -> None:
        # build_connectors 가 낼 수 있는 모든 state 값 — 7단계부터 상태 배지 kind `connector` 로 그린다.
        self._assert_keys("ui.status.connector.", ["connected", "configured", "waiting", "not_configured"])

    def test_golive_step_keys(self) -> None:
        g = build_go_live(True, False, False, False, False)
        self._assert_keys("onboarding.golive.step.", [s["id"] for s in g["steps"]])

    def test_scan_step_keys(self) -> None:
        s = build_scan_setup("https://m")
        self._assert_keys("onboarding.scan.step.", [x["id"] for x in s["steps"]])

    def test_maturity_and_mat_keys(self) -> None:
        # 커넥터 성숙도 배지 키(onboarding.mat.<maturity>).
        mats = sorted({c["maturity"] for c in connector_catalog()})
        self._assert_keys("onboarding.mat.", mats)

    def test_unified_log_category_keys(self) -> None:
        # 콘솔 감사 로그 분류 칩(admin.dyn.cat.<category>) — 서버 분류 9종 전부 (#redesign-georu 4단계 C2)
        from mori_soc.api.routes import audit

        self._assert_keys("admin.dyn.cat.", sorted(audit._LOG_CATEGORIES))

    def test_unified_log_action_keys(self) -> None:
        # tt('admin.log.act.' + action, '') — 폴백이 빈 글자라 parity 정규식이 못 잡는다
        self._assert_keys("admin.log.act.", [
            "changed", "approved", "evidence", "TAB_SWITCH", "INTERPRET", "QUERY", "SIGNUP_APPROVE",
            "USER_TAB_PERM_SET", "USER_TAB_PERM_RESET", "created", "status_changed", "analyst_changed",
            "handler_changed", "note",
        ])


    def test_step7_overview_composed_keys(self) -> None:
        # #redesign-georu 7단계 현황 — tt('admin.ov.card.' + key) · overview.js 의 t('ui.ov.entity.' + type) · 온보딩 조각
        from mori_soc.api.templates._common import USER_DASHBOARD_CARD_LABELS

        self._assert_keys("admin.ov.card.", sorted(USER_DASHBOARD_CARD_LABELS))
        # 현황 블록 글자는 overview.js 공용 키 (ui.ov.* — UI_TEXT 가 두 사전에 넣는다)
        self._assert_keys("ui.ov.entity.", [
            "alert", "vulnerability", "query_result", "observation", "host",
            "alerts", "vulnerabilities", "query_results", "observations",
        ])
        self._assert_keys("admin.onb.kind.", sorted({c["kind"] for c in connector_catalog()}))
        self._assert_keys("admin.onb.secret.", [x["name"] for x in build_scan_setup("https://m")["github_secrets"]])
        from mori_soc.api._ui_kit import STATUS

        for kind in ("connector", "posture", "readiness", "service", "tab_override"):
            self._assert_keys(f"ui.status.{kind}.", sorted(STATUS[kind]))

    def test_step7_settings_composed_keys(self) -> None:
        # #redesign-georu 7단계 설정 — tt('admin.dyn.pref.' + prefix + '.' + key) (B8 · B9)
        from mori_soc.api.templates._common import (
            USER_DASHBOARD_ASSET_COLUMN_LABELS,
            USER_DASHBOARD_CARD_LABELS,
            USER_DASHBOARD_GUIDE_LABELS,
            USER_DASHBOARD_SECTION_LABELS,
        )

        self.assertEqual(len(USER_DASHBOARD_GUIDE_LABELS), 8)
        self._assert_keys("admin.dyn.pref.user_card.", sorted(USER_DASHBOARD_CARD_LABELS))
        self._assert_keys("admin.dyn.pref.user_section.", sorted(USER_DASHBOARD_SECTION_LABELS))
        self._assert_keys("admin.dyn.pref.user_guide.", sorted(USER_DASHBOARD_GUIDE_LABELS))
        self._assert_keys("admin.dyn.pref.user_asset_col.", sorted(USER_DASHBOARD_ASSET_COLUMN_LABELS))
        for key in ("admin.set.tab.prefs", "admin.set.tab.notify", "admin.set.tab.guides", "admin.set.tab.dev"):
            self.assertIn(key, self.keys)

    def test_step7_access_composed_keys(self) -> None:
        # #redesign-georu 7단계 권한 — tt(x.labelKey, …) · tt('admin.dyn.rolename.' + r) · tt/U.t 치환 키(정규식이 못 잡음)
        import pathlib
        import re

        roles = ["admin", "security", "monitor", "auditor", "helpdesk", "user"]
        tabs = ["dashboard", "triage", "incidents", "assets", "compliance", "guides"]
        self._assert_keys("admin.dyn.tab.", tabs)
        self._assert_keys("admin.dyn.role.", roles)
        self._assert_keys("admin.dyn.rolename.", roles)
        self._assert_keys("admin.acc.su.backend.", ["ldap", "local"])
        self._assert_keys("admin.acc.tab.", ["signup", "users", "tabs", "policy"])
        # 치환 변수가 있는 키 — ko · en 모두 같은 {변수} 를 갖는다
        for key, names in (
            ("admin.acc.dirty", {"n"}), ("admin.acc.role_empty", {"role"}), ("admin.acc.ut.edit_title", {"user"}),
            ("admin.acc.ut.reset_body", {"user", "role"}), ("admin.acc.vr.remove_body", {"roles"}),
            ("admin.acc.vr.add_body", {"roles"}), ("admin.acc.su.approve_as", {"role"}),
            ("admin.acc.su.reject_body", {"name", "email"}), ("admin.acc.ldap.del_body", {"uid"}),
            ("admin.acc.ldap.role_body", {"uid", "from", "to"}), ("admin.acc.ldap.count", {"n"}),
            ("admin.acc.ldap.role_aria", {"uid"}),
        ):
            self.assertIn(key, self.keys)
            for lang in ("ko", "en"):
                self.assertEqual(set(re.findall(r"\{(\w+)\}", _ADMIN[lang][key])), names, f"{lang} {key}")
        # console.js 의 ROLE_PERM_* labelKey 전부
        js = (pathlib.Path(__file__).resolve().parent.parent / "src" / "mori_soc" / "api" / "static" / "js"
              / "console.js").read_text(encoding="utf-8")
        label_keys = re.findall(r"labelKey: '([^']+)'", js)
        self.assertTrue(label_keys)
        self.assertEqual([k for k in label_keys if k not in self.keys], [])
        # 치환 키 · 권한 블록의 en 값에 한글 없음
        for k in self.keys:
            if k.startswith("admin.acc.") or k == "admin.dyn.locked_short":
                self.assertNotRegex(_ADMIN["en"][k], "[가-힣]", k)

    def test_step7_korean_values_in_ko(self) -> None:
        # ko 값이 영어였던 제목 · 버튼 (§1-9 · §2-5)
        import re

        ko = _ADMIN["ko"]
        for k in ("admin.h.collector_health", "admin.h.latest_status", "admin.h.risk_summary", "admin.h.recent_activity",
                  "admin.actions.refresh", "admin.s.bn.overview", "admin.actions.query_guide", "admin.h.quick_actions",
                  "admin.h.nlq", "admin.h.query_builder", "admin.h.request_response", "admin.s.dlg.nlq_guide_title"):
            self.assertRegex(ko[k], re.compile("[가-힣]"), k)
        for k in ("admin.dyn.pref.user_card.total_hosts", "admin.dyn.pref.user_section.security_hero"):
            self.assertRegex(ko[k], re.compile("[가-힣]"), k)


class DashboardComposedI18nKeyTest(unittest.TestCase):
    """대시보드 홈(#redesign-georu 6단계)이 합성하는 키 — 폴백이 변수라 parity 정규식이 못 잡는다."""

    def setUp(self) -> None:
        d = i18n._DASHBOARD_I18N
        self.keys = set(d.get("ko", {})) & set(d.get("en", {}))

    def _assert_keys(self, prefix: str, ids: list[str]) -> None:
        missing = [f"{prefix}{i}" for i in ids if f"{prefix}{i}" not in self.keys]
        self.assertEqual(missing, [], f"대시보드 사전에 없는 합성 키(→영어서 한글 폴백): {missing}")

    def test_home_card_and_section_keys(self) -> None:
        # 서버가 요약 카드 · 패널을 더하면 이 테스트가 먼저 깨진다 (tt('dash.home.card.' + key, …))
        from mori_soc.api.templates._common import (
            USER_DASHBOARD_CARD_LABELS,
            USER_DASHBOARD_SECTION_LABELS,
        )

        self.assertEqual(len(USER_DASHBOARD_CARD_LABELS), 7)
        self.assertEqual(len(USER_DASHBOARD_SECTION_LABELS), 9)
        self._assert_keys("dash.home.card.", sorted(USER_DASHBOARD_CARD_LABELS))
        self._assert_keys("dash.home.section.", sorted(USER_DASHBOARD_SECTION_LABELS))

    def test_home_entity_keys(self) -> None:
        # 최근 활동(entity_type 단수) · 수집 레코드 상세(복수) — overview.js 공용 키
        self._assert_keys("ui.ov.entity.", [
            "alert", "query_result", "observation", "alerts", "vulnerabilities", "query_results", "observations",
        ])

    def test_gap_tile_and_stepper_keys(self) -> None:
        # 작업 큐 타일 8개(_GAP_TILES 표 — tt(key, ko)) · 단계 표시 상태(tt('ui.step.' + state))
        self._assert_keys("dash.gap.", ["vuln", "exc", "alert", "code_review", "overdue", "unmapped", "access", "control"])
        self._assert_keys("ui.step.", ["done", "now", "todo"])
        self._assert_keys("ui.status.collector.", ["success", "running", "error", "unknown", "stale"])

    def test_section_titles_are_korean_in_ko(self) -> None:
        # D8 — 섹션 제목 4개의 한국어 값 (영어가 박혀 있던 것)
        import re

        ko = i18n._DASHBOARD_I18N["ko"]
        for k in ("source_coverage", "latest_status", "risk_summary", "recent_activity"):
            self.assertRegex(ko[f"dash.card.{k}"], re.compile("[가-힣]"), k)
            self.assertEqual(ko[f"dash.card.{k}"], ko[f"dash.home.section.{k}"], k)   # 패널 편집 이름과 섹션 제목이 같다


class AssetsStep8I18nTest(unittest.TestCase):
    """#redesign-georu 8단계 T5 — 자산 현황 새 키 · 합성 키 · 사전 값 위생."""

    _NEW = ("dash.assets.tabs_aria dash.assets.kpi_aria dash.assets.empty_filtered dash.assets.col.importance "
            "dash.assets.col.by_severity dash.assets.col.remediation dash.assets.col.rem_state dash.assets.rem_counts "
            "dash.assets.host_level dash.assets.sev_gt0 dash.assets.sev_gt0_critical dash.assets.sev_gt0_high "
            "dash.assets.sev_gt0_medium dash.assets.kind_pc dash.assets.row_hint dash.assets.mine.cta "
            "dash.assets.refresh_busy dash.assets.refresh_done dash.assets.refresh_err dash.assets.host_missing_title "
            "dash.vuln.bulk_aria dash.vuln.select_all dash.vuln.select_one dash.vuln.bulk_note dash.vuln.load_fail "
            "dash.vuln.partial_fail dash.risk.matrix_aria dash.risk.cell_aria dash.risk.assessed_head dash.risk.prov.yes "
            "dash.risk.prov.no dash.risk.saved_toast dash.csvimport.file dash.csvimport.paste dash.host.links_title").split()

    def test_new_keys_pair_and_placeholders(self) -> None:
        import re

        ko, en = i18n._DASHBOARD_I18N["ko"], i18n._DASHBOARD_I18N["en"]
        ph = re.compile(r"\{(\w+)\}")
        for k in self._NEW:
            self.assertIn(k, ko, k)
            self.assertIn(k, en, k)
            self.assertIsNone(re.search(r"[가-힣]", en[k]), f"{k} 영어 값에 한글")
            self.assertEqual(sorted(ph.findall(ko[k])), sorted(ph.findall(en[k])), f"{k} 자리표시자 이름이 ko · en 에서 다르다")

    def test_composed_status_keys(self) -> None:
        # 화면이 값으로 만드는 키 — 호스트 상태 · 심각도(소문자 → 대문자) · 위험도 · 위험 평가 상태 · 조치 상태
        keys = set(i18n._DASHBOARD_I18N["ko"]) & set(i18n._DASHBOARD_I18N["en"])
        want = [f"ui.status.host.{v}" for v in ("online", "offline", "unknown", "stale")]
        want += [f"ui.status.severity.{v}" for v in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")]
        want += [f"ui.status.risk.{v}" for v in ("매우높음", "높음", "중간", "낮음")]
        want += [f"ui.status.risk_assess.{v}" for v in ("assessed", "suggested", "doa_accept")]
        want += [f"ui.status.remediation.{v}" for v in ("overdue", "no_plan", "planned", "exception", "exception_expired")]
        self.assertEqual([k for k in want if k not in keys], [])

    def test_no_markup_colour_in_dictionary(self) -> None:
        # 삭제한 dash.dyn.vuln_notice_* 처럼 사전 값에 인라인 style · hex 가 들어가지 않게 (자산 키 범위)
        import re

        for lang in ("ko", "en"):
            for k, v in i18n._DASHBOARD_I18N[lang].items():
                if k.startswith(("dash.assets.", "dash.vuln.", "dash.risk.", "dash.mine.", "dash.host.", "dash.csvimport.")):
                    self.assertNotIn("style=", v, f"{lang}:{k}")
                    self.assertIsNone(re.search(r"#[0-9A-Fa-f]{6}\b", v), f"{lang}:{k}")
        for gone in ("dash.dyn.vuln_notice_plan", "dash.dyn.vuln_notice_exc", "dash.mine.dblclick", "dash.risk.open_modal"):
            self.assertNotIn(gone, i18n._DASHBOARD_I18N["ko"], gone)


class ComplianceComposedKeyTest(unittest.TestCase):
    """#redesign-georu 9단계 T2 — 심사 준비가 값으로 만드는 키 · T() 로 부르는 키(parity 정규식이 못 봄)가 두 사전에 있다.

    서버가 상태 · 리포트 종류를 더하면 import 한 목록이 늘어 이 테스트가 먼저 깨진다.
    """

    def setUp(self) -> None:
        self.ko, self.en = i18n._DASHBOARD_I18N["ko"], i18n._DASHBOARD_I18N["en"]

    def _both(self, keys: list[str]) -> None:
        import re

        missing = [k for k in keys if k not in self.ko or k not in self.en]
        self.assertEqual(missing, [], f"심사 준비 합성 키 누락: {missing}")
        self.assertEqual([k for k in keys if re.search(r"[가-힣]", self.en[k])], [], "영어 값에 한글")

    def test_composed_keys(self) -> None:
        from mori_soc.services.evidence_approval import STATUSES as EV_ST
        from mori_soc.services.gap_workflow import STATUSES as GAP_ST
        from mori_soc.services.reports import REPORT_TYPES

        self._both([f"dash.cmp.tab.{k}" for k in ("todo", "catalog", "evidence", "privacy", "scan", "reports")])
        self._both([f"dash.cmp.src.{k}" for k in ("control_check", "trivy", "alert", "code_review")])
        self._both([f"dash.chg.st.{k}" for k in (*EV_ST, *GAP_ST)])
        self._both([f"dash.pf.cat.{k}" for k in ("일반", "고유식별", "비밀", "금융")])
        self._both([f"dash.pf.tab.{k}" for k in ("flow", "tasks", "ext", "policy", "pkg", "criteria")])
        self._both([f"dash.report.name.{k}" for k in REPORT_TYPES])
        self._both([f"dash.prov.{k}" for k in ("CODE", "API", "POLICY", "RULE", "AI", "HUMAN")])
        self._both([f"dash.ev.seg.{k}" for k in ("fresh", "sample", "gap", "change")])

    def test_status_kinds_and_t_keys(self) -> None:
        import pathlib
        import re

        import mori_soc.api as api_pkg
        self._both([f"ui.status.{kind}.{v}" for kind, vals in (("catalog", ("draft", "reviewed")), ("flowreview", ("confirmed", "pending")),
                    ("scan", ("verified", "unverified", "varies")), ("apikey", ("on", "off")), ("remediation", ("exception_soon",)))
                    for v in vals])
        # 코드 리뷰 패널은 T('key', …) 로 부른다 — test_i18n_parity 의 tt() 정규식에 안 걸리므로 여기서 본다
        js = (pathlib.Path(api_pkg.__file__).parent / "static" / "js" / "dashboard.js").read_text(encoding="utf-8")
        t_keys = sorted(set(re.findall(r"(?<![\w.])T\(\s*'([a-z][\w.\-]*[\w])'", js)))
        self.assertGreater(len(t_keys), 10)
        self._both(t_keys)

    def test_removed_keys_stay_removed(self) -> None:
        # §5-3 — 상태표(ui.status.*)가 대신하거나 화면에서 없어진 키
        for gone in ("dash.pdca.cnt_pass", "dash.pdca.cnt_warn", "dash.pdca.cnt_fail", "dash.dyn.pdca.click_hint", "dash.fresh.stale",
                     "dash.fresh.verified", "dash.pf.r_ok", "dash.pf.r_pending", "dash.ctl.ev_less", "dash.pdca.detail_toggle",
                     "dash.ctl.scan_backfill_done", "dash.ctl.scan_nondet_row"):
            self.assertNotIn(gone, self.ko, gone)
            self.assertNotIn(gone, self.en, gone)

    def test_compliance_help_has_no_colour(self) -> None:
        # §5-2 · R10 — 도움말 값(data-i18n-html · MoriUI.alert html)에 색 span 이 남지 않게 (굵은 글자만)
        import re

        for lang in ("ko", "en"):
            for k, v in i18n._DASHBOARD_I18N[lang].items():
                if k.startswith(("dash.fresh.", "dash.gapdl.", "dash.sample.", "dash.chg.", "dash.pf.", "dash.cmp.", "dash.pdca.", "dash.soa.",
                                 "dash.compliance.")):
                    self.assertNotIn("style=", v, f"{lang}:{k}")
                    self.assertIsNone(re.search(r"#[0-9A-Fa-f]{6}\b", v), f"{lang}:{k}")
        self.assertIn("점검 {t}건 중 통과 {p}건", self.ko["dash.pdca.hero_headline"])      # B5 — '통제 26개' 가 아니라 점검 건수


class OverviewSharedKeyTest(unittest.TestCase):
    """현황 블록(static/js/overview.js — 대시보드 · 콘솔 공용)이 합성하는 ui.ov.* 키가 두 사전 모두에 있다 (simplify 2차)."""

    def test_composed_overview_keys_in_both_pages(self) -> None:
        import pathlib
        import re

        import mori_soc.api as api_pkg

        js = (pathlib.Path(api_pkg.__file__).parent / "static" / "js" / "overview.js").read_text(encoding="utf-8")
        cols = set(re.findall(r"\bcol\('(\w+)'", js))
        self.assertGreater(len(cols), 15)
        want = [f"ui.ov.col.{c}" for c in cols] + ["ui.ov.col.last_alert"]
        want += [f"ui.ov.desc.{k}" for k in ("total_hosts", "offline_hosts", "alerts_24h", "critical_vulns",
                                             "sources_reporting", "sources_healthy", "ingested_records", "default")]
        want += [f"ui.ov.empty.{k}" for k in ("hosts", "alerts_24h", "critical_vulns", "sources", "ingested")]
        for d in (i18n._DASHBOARD_I18N, i18n._ADMIN_I18N):
            keys = set(d["ko"]) & set(d["en"])
            self.assertEqual([k for k in want if k not in keys], [])


if __name__ == "__main__":
    unittest.main()
