"""dashboard 렌더 안전그물망 — dashboard.py 리팩터링용 회귀 가드.

구조 불변식 + 결정성 검증(바이트 골든 대신 — 동시편집·정당한 내용변경에 견딤).
P1(CSS)·P2(JS) 외부화 반영: HTML은 부트스트랩+`<script src>`, JS 함수·gap키는
static/js/dashboard.js 에 있다. 외부 JS는 node --check / 헤드리스 가드로 별도 검증.
"""
from __future__ import annotations

import pathlib
import unittest

import mori_soc.api.templates.dashboard as _dash_mod
from mori_soc.api.templates.dashboard import render_user_dashboard_html

_JS_PATH = pathlib.Path(_dash_mod.__file__).parent.parent / "static" / "js" / "dashboard.js"


class DashboardRenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = render_user_dashboard_html()
        cls.js = _JS_PATH.read_text(encoding="utf-8")

    def test_renders_nontrivial_string(self) -> None:
        self.assertIsInstance(self.html, str)
        self.assertGreater(len(self.html), 20_000)  # JS 외부화 후 ~45KB
        self.assertIn("<!doctype html>", self.html)

    def test_deterministic(self) -> None:
        self.assertEqual(self.html, render_user_dashboard_html())

    def test_tab_panels_present(self) -> None:
        for tab in ("tab_triage", "tab_incidents", "tab_assets",
                    "tab_compliance", "tab_guides", "tab_accounts"):
            self.assertIn(f'id="{tab}"', self.html, f"탭 패널 {tab} 누락")
        self.assertGreaterEqual(self.html.count('class="tab-panel"'), 6)

    def test_guide_ids_kept(self) -> None:
        # #redesign-georu 4단계 G2 — dashboard.js 가 쓰는 가이드 id · 탭 목록 역할 유지
        for s in ('id="guide_sub_tabs"', 'id="guide_content_title"', 'id="guide_updated_at"',
                  'id="guide_content_body"', 'id="guide_panel"', 'id="guide_notice"', 'role="tablist"'):
            self.assertIn(s, self.html, f"가이드 마크업 {s} 누락")

    def test_accounts_fragment_clean_and_ids_kept(self) -> None:
        # #redesign-georu 5단계 — 계정 탭: 인라인 hex · style · on* 처리기 없음, dashboard.js · 테스트가 쓰는 id 유지
        import re

        from mori_soc.api.templates.screens.accounts import _TAB_ACCOUNTS_HTML as frag
        self.assertFalse(re.search(r"#[0-9A-Fa-f]{3,8}\b", frag), "계정 탭 조각에 hex 색")
        self.assertNotIn("style=", frag, "계정 탭 조각에 인라인 style")
        self.assertFalse(re.search(r"\son[a-z]+\s*=", frag), "계정 탭 조각에 인라인 on* 처리기")
        for i in ("tab_accounts", "acc_kpis", "acc_sub_tabs", "acc_search", "acc_filter_type", "acc_filter_finding",
                  "acc_table", "acc_trail", "acc_trail_meta", "acc_trail_grafana", "acc_appr_user", "acc_appr_kind",
                  "acc_appr_host", "acc_appr_reason", "acc_appr_add", "acc_approvals", "ip_search", "ip_filter_team",
                  "ip_filter_cat", "ip_count", "acc_ip_list"):
            self.assertIn(f'id="{i}"', self.html, f"계정 탭 id {i} 누락")
        self.assertEqual(frag.count('role="tab"'), 4)
        self.assertEqual(frag.count('role="tabpanel"'), 4)
        for fn in ("function renderAccounts", "function renderAccApprovals", "function renderAccIpList",
                   "function switchAccSubTab"):
            self.assertIn(fn, self.js, f"JS 함수 {fn} 누락(dashboard.js)")

    def test_dashboard_fragment_clean_and_ids_kept(self) -> None:
        # #redesign-georu 6단계 — 대시보드 홈: 인라인 hex · style · on* 처리기 없음, JS · 설정 키 · 저장된 크기와 묶인 id 유지
        import re

        from mori_soc.api.templates.screens.dashboard import _TAB_DASHBOARD_HTML as frag
        self.assertFalse(re.search(r"#[0-9A-Fa-f]{3,8}\b", frag), "대시보드 홈 조각에 hex 색")
        self.assertNotIn("style=", frag, "대시보드 홈 조각에 인라인 style")
        self.assertFalse(re.search(r"\son[a-z]+\s*=", frag), "대시보드 홈 조각에 인라인 on* 처리기")
        kept = ("tab_dashboard", "mori_state_strip", "mori_state_strip_body", "mori_setup_rail", "mori_setup_note",
                "mori_setup_pct", "mori_setup_rail_body", "mori_first_run", "overview_cards", "security_hero_section",
                "security_hero_body", "dash_grid", "evidence_gap_card", "evidence_gap_ts", "evidence_gap_box",
                "infra_status_section", "infra_win_24", "infra_win_12", "infra_status_body", "acc_gov_dash_section",
                "acc_summary", "acc_finding_cards", "fleet_status_section", "zabbix_status_section",
                "trivy_status_section", "source_coverage_section", "source_coverage", "latest_status_section",
                "latest_status", "risk_summary_section", "risk_summary", "recent_activity_section", "recent_activity")
        new = ("dash_notice", "mori_state_lbl",
               "mori_state_cta", "mori_setup_title", "hero_goto_risk", "infra_title", "acc_dash_csv_btn",
               "fleet_status_body", "zabbix_status_body", "trivy_status_body")
        for i in kept + new:
            self.assertEqual(frag.count(f'id="{i}"'), 1, f"대시보드 홈 id {i} 누락 · 중복")
            self.assertIn(f'id="{i}"', self.html, f"대시보드 홈 id {i} 가 렌더된 HTML 에 없음")
        # Phase B '첫 줄 구조': 업데이트 시각은 상단 바 보조 글자, [패널 편집]은 상단 바 화면 동작(홈에서만), 고르는 상자는 슬라이드 패널 `layout`
        for i in ("panel_edit_toggle", "panel_edit_box", "panel_edit_cards", "panel_edit_sections", "panel_layout_reset",
                  "dashboard_status", "panel_edit_cards_lbl", "panel_edit_sections_lbl"):
            self.assertEqual(self.html.count(f'id="{i}"'), 1, f"홈 id {i} 누락 · 중복 (셸 · 패널로 옮김)")
            self.assertNotIn(f'id="{i}"', frag, f"{i} 는 홈 조각 밖(상단 바 · 패널)으로 옮겼다")
        self.assertRegex(self.html, r'<button id="panel_edit_toggle"[^>]*data-tab-scope="dashboard"')
        self.assertRegex(self.html, r'id="dashboard_status" data-tab-scope="dashboard"')
        self.assertRegex(self.html, r'<aside data-panel="layout" id="panel_edit_box"')
        # 권한으로 켜는 블록은 기본이 숨김 (B16 — /auth/me 실패 때 모두에게 보이지 않게)
        for i in ("mori_state_strip", "mori_setup_rail", "evidence_gap_card", "acc_gov_dash_section", "hero_goto_risk"):
            self.assertRegex(self.html, rf'class="[^"]*\bhidden\b[^"]*" id="{i}"|id="{i}" class="[^"]*\bhidden\b', f"{i} 기본 숨김")
        # 이동 · 기간 고르기는 속성으로 (처리기는 dashboard.js 위임)
        for attr in ('data-goto="guides:zabbix_setup"', 'data-goto="guides:fleet_install"', 'data-goto="assets:trivy"',
                     'data-goto="assets:zabbix"', 'data-goto="accounts"', 'data-infra-win="24h"', 'data-infra-win="12h"'):
            self.assertIn(attr, self.html, f"{attr} 누락")
        # 카드 상세 — 슬라이드 패널 `overview`(같은 id — 콘솔은 아직 <dialog>, overview.js 가 둘 다 연다). 제목은 패널이 그린다(overview_modal_title)
        self.assertRegex(self.html, r'<aside data-panel="overview" id="overview_modal"')
        for i in ("overview_modal_copy", "overview_modal_body"):
            self.assertIn(f'id="{i}"', self.html, f"카드 상세 id {i} 누락")
        for fn in ("function renderSecurityHero", "function renderMoriHeader", "function loadEvidenceGaps",
                   "function _canOpenTab", "function showOverviewDetail",
                   "function renderSourceCoverage", "function renderLatestStatus", "function renderRiskSummary",
                   "function renderRecentActivity"):
            self.assertIn(fn, self.js, f"JS 함수 {fn} 누락(dashboard.js)")
        for dead in ("_heroKpi", "hero-rank-row", "<style>", "function renderDetailTable", "function renderHostCell",
                     "statusToBadge"):
            self.assertNotIn(dead, self.js, f"dashboard.js 에 옛 코드 {dead} 잔존")

    def test_assets_fragment_clean_and_ids_kept(self) -> None:
        # #redesign-georu 8단계 T1 — 자산 탭: 인라인 hex · style · on* 처리기 없음, JS · 테스트 · 시나리오가 쓰는 id 유지
        import re

        from mori_soc.api.templates.screens.assets import _TAB_ASSETS_HTML as frag
        self.assertFalse(re.search(r"#[0-9A-Fa-f]{3,8}\b", frag), "자산 탭 조각에 hex 색")
        self.assertNotIn("style=", frag, "자산 탭 조각에 인라인 style")
        self.assertFalse(re.search(r"\son[a-z]+\s*=", frag), "자산 탭 조각에 인라인 on* 처리기")
        kept = ["tab_assets", "fleet_table", "zabbix_table", "trivy_table", "mine_table", "zabbix_search_category",
                "trivy_search_severity", "trivy_search_date_from", "trivy_search_date_to", "mine_group_by",
                "risk_matrix_card", "risk_matrix_assessed", "risk_doa_ctl", "risk_matrix_box", "assets_status",
                "mine_search_count"]
        for k in ("fleet", "zabbix", "trivy", "mine"):
            kept += [f"asset_tab_{k}", f"assets_{k}_section", f"asset_cnt_{k}"]
        for k in ("fleet", "zabbix"):
            kept += [f"{k}_search_status", f"{k}_search_team", f"{k}_search_mine"]
        for k in ("fleet", "zabbix", "trivy"):
            kept += [f"{k}_search_hostname", f"{k}_search_count", f"{k}_kpis", f"{k}_search_icon"]
        kept += ["asset_sub_tabs", "asset_tabs_lbl", "assets_notice", "mine_summary"]
        for i in kept:
            self.assertEqual(frag.count(f'id="{i}"'), 1, f"자산 탭 id {i} 누락 · 중복")
            self.assertIn(f'id="{i}"', self.html, f"자산 탭 id {i} 가 렌더된 HTML 에 없음")
        self.assertEqual(frag.count('role="tablist"'), 1)
        self.assertEqual(frag.count('role="tab"'), 4)
        self.assertEqual(frag.count('role="tabpanel"'), 4)
        self.assertIn('<section class="card hidden" id="risk_matrix_card">', frag)      # 권한으로 켠다 — 기본 숨김
        self.assertNotIn("risk_matrix_modal", frag)                                    # D3 — 팝업 없이 카드 안
        # [CSV 가져오기] 는 기본 숨김(B9 — _applyRiskGating 이 admin · security 에게만 켠다)
        self.assertEqual(len(re.findall(r'class="ui-btn sm hidden" data-asset-act="import"', frag)), 2)
        for act in ('data-asset-act="refresh" data-source="fleet"', 'data-asset-act="export" data-source="zabbix"',
                    'data-asset-act="export" data-source="trivy"', 'data-asset-tab="mine"'):
            self.assertIn(act, frag)

    def test_compliance_fragment_clean_and_ids_kept(self) -> None:
        # #redesign-georu 9단계 T1 — 심사 준비 탭: 인라인 hex · style · on* 처리기 없음, JS · 테스트 · 헤드리스가 찾는 id 유지
        import re

        from mori_soc.api.templates.screens.compliance import (
            _TAB_COMPLIANCE_HTML as frag,
        )
        self.assertFalse(re.search(r"#[0-9A-Fa-f]{3,8}\b", frag), "심사 준비 조각에 hex 색")
        self.assertNotIn("style=", frag, "심사 준비 조각에 인라인 style")
        self.assertFalse(re.search(r"\son[a-z]+\s*=", frag), "심사 준비 조각에 인라인 on* 처리기")
        kept = ("tab_compliance soa_card pdca_hero pdca_readiness_ring pdca_readiness_pct pdca_readiness_label pdca_hero_headline "
                "pdca_hero_counts pdca_cards pdca_pending_table pdca_pending_csv_btn soa_summary control_tree_card "
                "control_tree_coverage control_tree_box ctl_admin_bar ctl_key_status snap_schedule snap_scope snap_msg "
                "evidence_freshness_box audit_sample_box gap_deadlines_box change_report_box pdca_status_chart "
                "pdca_category_table pdca_cycle_chart report_download_area").split()
        new = ("cmp_notice cmp_tabs cmp_ev_seg cmp_privacy cmp_scan pdca_hero_checked pdca_pending_sources "
               "pdca_category_basis control_tree_rule snap_run").split()
        new += [f"cmp_p_{k}" for k in ("todo", "catalog", "evidence", "privacy", "scan", "reports")]
        for i in kept + new:
            self.assertEqual(frag.count(f'id="{i}"'), 1, f"심사 준비 id {i} 누락 · 중복")
            self.assertIn(f'id="{i}"', self.html, f"심사 준비 id {i} 가 렌더된 HTML 에 없음")
        self.assertEqual(frag.count('role="tabpanel"'), 6)
        self.assertIn('role="tablist"', frag)
        # D3 — 접이 카드 두 개(상세 분석 · 리포트)가 없어지고 하위 탭으로. 권한 카드는 기본 숨김(B1 · /auth/me 실패)
        self.assertNotIn('<details class="card"', frag)
        self.assertIn('<section class="card hidden" id="soa_card">', frag)
        self.assertIn('<section class="card hidden" id="control_tree_card">', frag)
        self.assertRegex(frag, r'id="ctl_admin_bar" class="[^"]*\bhidden\b')
        for gone in ("mori-ring", "mori-strip", "dl-pill", "metric", "dash.pdca.detail_toggle"):
            self.assertNotIn(gone, frag, f"심사 준비 조각에 옛 {gone}")
        # 증적 점검 세그먼트 4개 · 첫 상자만 보임
        self.assertEqual(len(re.findall(r'data-cmp="ev-seg" data-view="(fresh|sample|gap|change)"', frag)), 4)
        for b in ("audit_sample_box", "gap_deadlines_box", "change_report_box"):
            self.assertRegex(frag, rf'id="{b}"[^>]*\shidden')
        # 심사 준비 모달 — <dialog class="ui-modal">
        # Phase B — Do 항목 · 수기 증적은 슬라이드 패널(todo · evidence). 제목은 패널이 그린다(<id>_title), 수기 증적 [기록]은 바닥 주 버튼
        self.assertRegex(self.html, r'<aside data-panel="todo" id="pdca_do_modal"')
        self.assertRegex(self.html, r'<aside data-panel="evidence" id="evidence_modal"')
        self.assertRegex(self.html, r'id="evidence_modal_add" data-cmp="ev-add"')
        a, b = self.html.index('<aside data-panel="evidence"'), self.html.index('<aside data-panel="alert"')
        self.assertFalse(re.search(r"#[0-9A-Fa-f]{3,8}\b|style=|\son[a-z]+\s*=", self.html[a:b]), "evidence 패널에 인라인 색 · style · on*")
        for gone in ("function _evRecordsHtml", "function _toggleEvMore", "function _toggleBody", "_FRESH_META", "evbody_", "evmoretog_"):
            self.assertFalse(gone in self.js, f"옛 코드 {gone} 잔존")
        for fn in ("function _evRecordsInto", "function openEvidenceModal", "function loadEvidenceFreshness", "function loadAuditSample",
                   "function loadGapDeadlines", "function loadChangeReport", "function _safeHref"):
            self.assertTrue(fn in self.js, f"JS 함수 {fn} 누락")
        for i in ("pdca_do_modal_subtitle", "pdca_do_modal_body"):
            self.assertEqual(self.html.count(f'id="{i}"'), 1, i)
        for fn in ("function loadCompliance", "function loadSoaSummary", "function loadControlTree", "function openControlCatalog",
                   "function _applyEvidenceGating", "function openPdcaDoModal"):
            self.assertTrue(fn in self.js, f"JS 함수 {fn} 누락")
        for dead in ("function _metricCard", "function closePdcaDoModal", "window.__pdcaPending ="):
            self.assertFalse(dead in self.js, f"옛 코드 {dead} 잔존")

    def test_compliance_js_block_clean(self) -> None:
        # #redesign-georu 9단계 T1b — 심사 준비 JS 구간에 hex · 인라인 style · 인라인 처리기 · 네이티브 대화상자 없음 (B10 · §1-1)
        import re

        def cut(start: str, end: str) -> str:
            a = self.js.index(start)
            return self.js[a:self.js.index(end, a)]

        blocks = {
            "머리 ~ 리포트": cut("// #redesign-georu 9단계 — 심사 준비(tab_compliance)", "/* ── 인시던트 CSV 미리보기"),
            "증적 점검 ~ 관리 도구 · 개인정보 · 스캔": cut("// ── 증적 점검 4종 (9단계", "// ── 계정 거버넌스"),
            "openPdcaDoModal": cut("function openPdcaDoModal", "/* ── 취약점별 조치 계획"),
            "openControlCatalog": cut("function openControlCatalog", "window.openControlCatalog"),
        }
        for name, blk in blocks.items():
            blk = re.sub(r"(?m)^\s*//.*$|\s//\s.*$", "", blk)                    # 줄 주석은 빼고 본다
            for pat, what in ((r"(?<![\w.])(?:alert|confirm|prompt)\(", "네이티브 대화상자"), (r"\bon(?:click|dblclick|change|input|keydown)=", "인라인 처리기"),
                              (r'style="', "인라인 style"), (r"#[0-9A-Fa-f]{6}\b", "hex 색")):
                hits = [m.group(0) for m in re.finditer(pat, blk)]
                self.assertEqual(hits, [], f"심사 준비 JS({name})에 {what}: {hits[:5]}")
        # 인라인 처리기에 값을 끼우던 window.* 노출은 필요한 다섯 개만 (§1-4)
        for gone in ("window.openReportPreview", "window.reviewFlow", "window.deleteEvidenceRecord", "window.loadPrivacyFlow",
                     "window.savePiiCriteria", "window.loadEvidenceFreshness", "function closeReportPreview", "_CTL_SOURCE_COLOR",
                     "function _ctlStatusBadge", "catColor", "mori-ring", "ctl_nlp", "ctl_editor"):
            self.assertFalse(gone in self.js, f"옛 코드 {gone} 잔존")

    def test_asset_modals_are_ui_modal(self) -> None:
        # #redesign-georu 8단계 T2 — 자산 폼 모달은 정적 <dialog class="ui-modal">, 폼 id 유지, 죽은 모달 없음.
        # Phase B — 읽기 · 행 상세(M4 · M8 · M9 · 미리보기)는 슬라이드 패널(같은 id), 폼(M3 · M6 · M7)은 그 위 모달 한 층
        import re

        modals = {"owner_modal": "owner_modal_title", "vuln_action_modal": "vuln_action_modal_title", "risk_modal": "risk_modal_title"}
        for mid, title in modals.items():
            m = re.search(rf'<dialog id="{mid}" class="ui-modal[^"]*" aria-labelledby="([^"]+)"', self.html)
            self.assertIsNotNone(m, f"{mid} 가 <dialog class=ui-modal> 가 아님")
            self.assertEqual(m.group(1), title)
            self.assertIn(f'id="{title}"', self.html)
        panels = {"vuln_list_modal": "vulns", "risk_bucket_modal": "risk", "host_detail_modal": "host", "report_preview_modal": "export"}
        for mid, name in panels.items():
            self.assertRegex(self.html, rf'<aside data-panel="{name}" id="{mid}"', f"{mid} 가 슬라이드 패널 `{name}` 이 아님")
            self.assertNotIn(f'<dialog id="{mid}"', self.html)
        # 폼 모달은 바깥 클릭으로 닫지 않는다(입력을 잃지 않게)
        for mid in ("owner_modal", "vuln_action_modal", "risk_modal"):
            self.assertNotRegex(self.html, rf'<dialog id="{mid}"[^>]*data-backdrop-close')
        form_ids = ("owner_modal_hostname owner_modal_owner owner_modal_team owner_modal_category owner_modal_category_row "
                    "owner_modal_importance owner_modal_importance_row owner_modal_exception_until owner_modal_exception_reason "
                    "owner_modal_exception_row owner_modal_status owner_modal_save "
                    "vuln_list_modal_subtitle vuln_list_modal_body "
                    "vuln_action_modal_meta vuln_plan_section vuln_exception_section vuln_plan_text vuln_plan_target_date "
                    "vuln_plan_updated_by vuln_exception_until vuln_exception_reason vuln_exception_updated_by "
                    "vuln_action_modal_status vuln_action_modal_clear vuln_action_modal_save "
                    "risk_modal_meta risk_modal_grade risk_impact risk_likelihood risk_treatment risk_accept_approver "
                    "risk_review_due risk_accept_reason risk_residual risk_assessed_by risk_provenance risk_modal_status "
                    "risk_modal_save risk_bucket_modal_body host_detail_body "
                    "report_preview_download report_preview_download_pdf report_preview_subtitle report_preview_body").split()
        for i in form_ids:
            self.assertEqual(self.html.count(f'id="{i}"'), 1, f"모달 id {i} 누락 · 중복")
        for dead in ("plan_modal", "vuln_plans_notice_modal", "risk_matrix_modal", "plan_text", "csv_import_modal"):
            self.assertNotIn(f'id="{dead}"', self.html, f"죽은 모달 {dead} 잔존 (D2 · D3)")
        # 자산 모달 구간 — 인라인 hex · style · on* 없음
        a = self.html.index('<dialog id="owner_modal"')
        b = self.html.index('<template data-help=')
        seg = self.html[a:b]
        self.assertFalse(re.search(r"#[0-9A-Fa-f]{3,8}\b", seg), "자산 모달에 hex 색")
        self.assertNotIn("style=", seg, "자산 모달에 인라인 style")
        self.assertFalse(re.search(r"\son[a-z]+\s*=", seg), "자산 모달에 인라인 on* 처리기")
        # div 오버레이는 남지 않는다 (프로필도 simplify 2차에서 <dialog class="ui-modal"> 로)
        self.assertEqual(self.html.count('class="modal-overlay"'), 0)
        self.assertRegex(self.html, r'<dialog id="profile_modal" class="ui-modal"')

    def test_assets_js_functions_and_block_clean(self) -> None:
        # #redesign-georu 8단계 T3 · T8 — 부르는 곳이 있는 이름 유지, 자산 블록에 네이티브 대화상자 · 인라인 처리기 · 인라인 style 없음
        import re

        for fn in ("function switchAssetTab", "function loadAssets", "function renderMyServers", "function filterAssetTable",
                   "function downloadAssetsCSV", "function onDemandRefresh", "function openHostDetail",
                   "function openVulnListModal", "function openRiskModal", "function openRiskLevelModal",
                   "function closeRiskModal", "function closeRiskBucketModal", "function openCsvPreview",
                   "function openCsvImport", "function importAssetOwnersCsv", "function showScanDiff",
                   "function provenanceBadges", "function _isMyAsset", "function _applyRiskGating",
                   "function _dlgOpen", "function _dlgClose", "function _assetTable", "function _renderAssetKpis",
                   "function _assetKpiFilter", "function _renderAssetCounts", "function shortcutMyServers"):
            self.assertIn(fn, self.js, f"JS 함수 {fn} 누락(dashboard.js)")
        self.assertNotIn("getElementById('fleet_total')", self.js)                     # B1 — 사라진 id 에 쓰면 탭이 멈췄다
        a = self.js.index("// ── Asset Collection Board")
        b = self.js.find("// ── Compliance PDCA")
        if b < 0:   # 9단계 — 심사 준비 블록 머리 표지로 바뀜
            b = self.js.index("// #redesign-georu 9단계 — 심사 준비(tab_compliance)")
        blk = re.sub(r"(?m)^\s*//.*$|\s//\s.*$", "", self.js[a:b])                       # 줄 주석(“confirm() 대신 …”)은 빼고 본다
        pa, pb = blk.find("function openPdcaDoModal"), blk.find("function closePdcaDoModal")   # 9단계 소유
        if pa >= 0 and pb > pa:
            blk = blk[:pa] + blk[pb:]
        for pat, what in ((r"(?<![\w.])(?:alert|confirm|prompt)\(", "네이티브 대화상자"), (r"\bon(?:click|dblclick|change|input)=", "인라인 처리기"),
                          (r'style="', "인라인 style"), (r"#[0-9A-Fa-f]{6}\b", "hex 색")):
            hits = [m.group(0) for m in re.finditer(pat, blk)]
            self.assertEqual(hits, [], f"자산 블록에 {what}: {hits[:5]}")
        for dead in ("_MINE_IMP_COLOR", "function _mineRow", "_pgApply(", "RISK_LEVEL_COLORS", "_hostRiskScore"):
            self.assertNotIn(dead, blk, f"자산 블록에 옛 코드 {dead} 잔존")

    def test_css_and_js_externalized(self) -> None:
        import re
        # P1 · P2 — 외부 자산 + 캐시 무효화 ?v=<내용 해시> (#redesign-georu)
        self.assertRegex(self.html, r'href="/static/css/dashboard\.css\?v=[0-9a-f]{8}"')
        self.assertRegex(self.html, r'<script src="/static/js/dashboard\.js\?v=[0-9a-f]{8}"></script>')
        self.assertFalse(re.search(r'"/static/[^"?]+\.(?:css|js)"', self.html), "버전 없는 정적 자산 참조")
        self.assertIn("window.__MORI__ = {", self.html)                       # 부트스트랩

    def test_no_server_placeholder_leftover(self) -> None:
        # 렌더 후 서버 placeholder 가 남아있으면 안 됨(치환 누락)
        import re
        leftover = re.findall(r"__[A-Z]+_[A-Z_]*(?:URL|JSON|EXAMPLES|SCRIPT|TOGGLE)__", self.html)
        self.assertEqual(leftover, [], f"치환 안 된 placeholder: {set(leftover)}")

    def test_key_js_functions_in_external(self) -> None:
        for fn in ("function loadCompliance", "function loadAccountsGov",
                   "function loadSoaSummary", "function loadAccessTrail",
                   "function switchTab"):
            self.assertIn(fn, self.js, f"JS 함수 {fn} 누락(dashboard.js)")

    def test_js_uses_bootstrap_not_placeholder(self) -> None:
        self.assertIn("window.__MORI__", self.js)
        import re
        self.assertFalse(re.search(r"__[A-Z]+_[A-Z_]*(?:URL|JSON|EXAMPLES)__", self.js),
                         "dashboard.js 에 서버 placeholder 잔존")

    def test_session_features_present(self) -> None:
        for marker in ("soa_card", "acc_trail"):        # HTML 탭
            self.assertIn(marker, self.html, f"마커 {marker} 누락(html)")
        self.assertIn("access_uncovered", self.js)       # gap 타일 키(JS)

    def test_i18n_driven(self) -> None:
        self.assertGreaterEqual(self.html.count("data-i18n"), 200)


if __name__ == "__main__":
    unittest.main()
