"""숫자 단일화 — 화면 간 불변식(docs/METRICS_MAP.md §3)을 실제 HTTP 응답으로 잠근다.

픽스처 하나(build_fixture)를 인메모리 앱에 싣고, 검사는 services.metric_invariants.check_all 이 한다
(운영 인스턴스 점검 스크립트가 같은 함수를 HTTP 로 돌린다). 이 파일은 그 위에 픽스처에서만 알 수 있는
기댓값(정확한 건수·라벨·재시작)을 더한다.
"""
from __future__ import annotations

import io
import json
import os
import re
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

import mori_soc.api
from mori_soc.api import i18n
from mori_soc.api.server import create_app
from mori_soc.models import (
    Alert,
    ControlCheckResult,
    Host,
    HostAlias,
    SourceSync,
    Vulnerability,
)
from mori_soc.repositories.state_memory import InMemoryStateRepository
from mori_soc.repositories.state_postgres import PostgresStateRepository
from mori_soc.services import metric_invariants
from mori_soc.services.evidence import content_hash, stamp_evidence
from mori_soc.services.metrics import DEFINITIONS
from mori_soc.services.query_service import InMemoryQueryStore, QueryService

NOW = datetime.now(tz=timezone.utc)
SCAN_OLD = (NOW - timedelta(days=2)).isoformat()
SCAN_NEW = (NOW - timedelta(days=1)).isoformat()

APPROVED_CONTROL = "1.2.1"     # 검토 완료 + 증적 소스 있음 → 승인된 증적 집합
MANUAL_CONTROL = "1.3.1"       # 수기 증적 1건 + 컬럼 밖 필드를 가진 코드 리뷰 증적 1건
DRAFT_CONTROL = "1.1.1"        # 초안·증적 소스 없음 → 자동 스냅샷은 참고 기록으로 재분류 대상
REFERENCE_ONLY_CONTROL = "1.1.2"   # 참고 기록만 있는 통제 → 어디에도 안 센다

# 픽스처에서 손으로 센 기댓값 — build_fixture 의 주석과 짝.
EXPECTED_GAPS = {"vuln_pending": 2, "exceptions_expiring": 1, "untriaged_alerts": 1, "code_review_pending": 1,
                 "overdue": 2, "control_pending": 2, "unmapped_assets": 2, "access_uncovered": 3}
EXPECTED_REPORTING = ["fleet", "wazuh", "zabbix", "trivy", "host_log", "ldap", "code_review"]
EXPECTED_HEALTHY = ["fleet", "zabbix", "ldap", "code_review"]


def _alias(host_id: str, source: str, value: str) -> HostAlias:
    return HostAlias(alias_id=f"{source}-{host_id}", host_id=host_id, source=source, alias_type="hostname",
                     alias_value=value)


def _cr(alert_id: str, repo: str, scan_time: str, severity: str = "high") -> Alert:
    return Alert(alert_id=alert_id, source="code_review", observed_at=datetime.fromisoformat(scan_time),
                 message=alert_id, severity=severity, raw_payload={"_provenance": {"repo": repo, "scan_time": scan_time}})


def _scan_event(repo: str, scan_time: str, finding_ids: list[str]) -> dict[str, Any]:
    return {"id": f"cr-scan-{repo}-{scan_time}", "host_id": repo, "artifact_name": repo, "delta_type": "code_review_scan",
            "cve": "", "summary": f"scan {repo} findings {len(finding_ids)}", "source": "code_review",
            "envelope": {"repo": repo, "scan_time": scan_time}, "received_at": scan_time,
            "findings_count": len(finding_ids), "finding_ids": finding_ids}


def build_fixture() -> tuple[InMemoryQueryStore, InMemoryStateRepository]:
    """불변식 검사용 데이터 한 벌 — (질의 스토어, 운영 상태 저장소). 같은 둘로 앱을 다시 만들면 '재시작'이다."""
    hosts = [
        Host("server-web01", "web01", status="online", last_seen_at=NOW),               # zabbix(정상) → 온라인
        Host("web01", "web01", status="online", last_seen_at=NOW - timedelta(days=3)),  # 같은 호스트의 옛 host_id → 1대로
        Host("server-db01", "db01", status="offline", last_seen_at=NOW),                # zabbix + wazuh
        Host("pc-kim", "kim-mac", status="online", last_seen_at=NOW),                   # fleet(정상) → 온라인
        Host("server-log01", "log01", status="online", last_seen_at=NOW),               # host_log 만(오래됨) → stale(I14)
        Host("server-scn01", "shop-web", status="stale", last_seen_at=NOW),             # 웹 시나리오가 오래됨(수집기가 준 stale)
        Host("trivy-nginx", "nginx:1.25", status="unknown", last_seen_at=NOW),          # 동기화 이력 없는 소스(trivy)의 이미지
        Host("server-lonely", "lonely01", status="online", last_seen_at=NOW),           # 어떤 소스에도 없음 → 미매핑
    ]
    aliases = [
        _alias("server-web01", "zabbix", "web01"), _alias("web01", "zabbix", "web01"),
        _alias("server-db01", "zabbix", "db01"), _alias("server-db01", "wazuh", "db01"),
        _alias("pc-kim", "fleet", "kim-mac"), _alias("server-log01", "host_log", "log01"),
        _alias("server-scn01", "zabbix", "shop-web"), _alias("trivy-nginx", "trivy", "nginx:1.25"),
    ]
    syncs = [
        SourceSync("zabbix", "success", NOW, last_success_at=NOW),
        SourceSync("fleet", "success", NOW, last_success_at=NOW),
        SourceSync("wazuh", "error", NOW, last_success_at=NOW, last_error_at=NOW, message="401"),        # 오류 — 보고 중, 정상 아님
        SourceSync("host_log", "success", NOW - timedelta(hours=2), last_success_at=NOW - timedelta(hours=2)),  # 오래됨(SLA 10분)
        SourceSync("ldap", "success", NOW, last_success_at=NOW),                                          # 호스트 없는 소스
        SourceSync("code_review", "success", NOW - timedelta(days=60), last_success_at=NOW - timedelta(days=60)),  # 푸시형 — 90일 안이면 정상
    ]
    alerts = [
        Alert("a-wazuh-high", "wazuh", NOW - timedelta(hours=1), "ssh brute force", host_id="server-db01", severity="high"),
        Alert("a-zbx-crit", "zabbix", NOW - timedelta(hours=2), "disk full", host_id="server-web01", severity="critical"),  # reviewing
        Alert("a-zbx-high2", "zabbix", NOW - timedelta(hours=4), "cpu", host_id="server-web01", severity="high"),           # reviewing
        Alert("a-old", "zabbix", NOW - timedelta(days=10), "old", host_id="server-web01", severity="high",
              resolved_at=NOW - timedelta(days=9)),                                                                           # 7일 밖
        Alert("a-med", "wazuh", NOW - timedelta(hours=3), "medium", host_id="server-db01", severity="medium"),              # 전체 미확인에만
        Alert("a-done", "wazuh", NOW - timedelta(hours=5), "done", host_id="server-db01", severity="high"),                 # triage resolved
        # 코드 리뷰 — org/app: 스캔 2회(최신 스캔에 cr-a2 · cr-a3), org/empty: 최신 스캔 0건(옛 스캔의 cr-b1 만 남음)
        _cr("cr-a1", "org/app", SCAN_OLD), _cr("cr-a2", "org/app", SCAN_NEW), _cr("cr-a3", "org/app", SCAN_NEW, "medium"),
        _cr("cr-b1", "org/empty", SCAN_OLD),
    ]
    vulns = [
        Vulnerability("v-t-crit", "server-web01", NOW, source="trivy", cve="CVE-1", severity="critical"),          # 미조치
        Vulnerability("v-t-exc", "server-web01", NOW, source="trivy", cve="CVE-2", severity="high"),               # 예외 유효(3일 뒤 만료)
        Vulnerability("v-t-expired", "server-db01", NOW, source="trivy", cve="CVE-3", severity="high"),            # 예외 만료 + 계획 기한 지남
        Vulnerability("v-t-resolved", "server-db01", NOW, source="trivy", cve="CVE-4", severity="critical",
                      resolved_at=NOW),                                                                             # 해결됨(예외 임박이어도 안 셈)
        Vulnerability("v-f-crit", "pc-kim", NOW, source="fleet", cve="CVE-5", severity="critical"),                # fleet — trivy 수에는 없음
        Vulnerability("v-f-high", "pc-kim", NOW, source="fleet", cve="CVE-6", severity="high"),
    ]

    def _check(i: int, status: str, **kw: Any) -> ControlCheckResult:
        return ControlCheckResult(f"chk-{i}", "A.8.1", "host", "server-web01", status, NOW, **kw)

    checks = [_check(1, "pass"), _check(2, "pass"), _check(3, "pass"),
              _check(4, "fail", remediation_due_at=NOW - timedelta(days=1)),   # 기한 초과
              _check(5, "warning"), _check(6, "not_applicable"), _check(7, "not_checked")]
    store = InMemoryQueryStore(hosts=hosts, host_aliases=aliases, source_syncs=syncs, alerts=alerts,
                               vulnerabilities=vulns, control_checks=checks)

    repo = InMemoryStateRepository()
    for aid, status in (("a-zbx-crit", "reviewing"), ("a-zbx-high2", "reviewing"), ("a-done", "resolved"),
                        ("cr-a1", "superseded"), ("cr-b1", "reviewing")):
        repo.save_triage(aid, {"status": status, "analyst": "kim"})
    soon, past = (NOW + timedelta(days=3)).isoformat(), (NOW - timedelta(days=2)).isoformat()
    repo.save_vuln_action("v-t-exc", {"exception_until": soon, "exception_reason": "패치 대기"})
    repo.save_vuln_action("v-t-expired", {"exception_until": past, "plan_text": "교체",
                                          "plan_target_date": (NOW - timedelta(days=5)).isoformat()})
    repo.save_vuln_action("v-t-resolved", {"exception_until": soon})
    repo.save_asset_owner("web01", {"hostname": "web01", "owner": "kim", "team": "infra"})
    repo.save_host_accounts("web01", [{"username": "root"}])        # 자산과 이름이 맞음
    repo.save_host_accounts("ghost-host", [{"username": "root"}])   # 어떤 자산과도 안 맞음 → 미매핑
    repo.save_evidence_event("s1", _scan_event("org/app", SCAN_OLD, ["cr-a1", "cr-a2"]))
    repo.save_evidence_event("s2", _scan_event("org/app", SCAN_NEW, ["cr-a2", "cr-a3"]))
    repo.save_evidence_event("s3", _scan_event("org/empty", SCAN_OLD, ["cr-b1"]))
    repo.save_evidence_event("s4", _scan_event("org/empty", SCAN_NEW, []))
    # 증적 — 컬럼 밖 필드(repo · commit …)를 가진 코드 리뷰 증적, 초안 통제의 자동 스냅샷, 이미 참고 기록인 것
    for rec in (
        {"id": "ev-cr", "control_id": MANUAL_CONTROL, "title": "scan", "body": "b", "collected_by": "ci",
         "collected_at": "2026-01-01", "reference": "", "source": "code_review", "repo": "org/app", "commit": "abc123",
         "findings_count": 2, "verified": True, "source_event_id": "run-1", "summary": "s",
         "created_at": NOW.isoformat()},
        {"id": "ev-auto-draft", "control_id": DRAFT_CONTROL, "title": "자동 스냅샷", "body": "hosts", "collected_by": "system",
         "collected_at": "2026-01-01", "reference": "auto:snapshot", "source": "auto", "created_at": NOW.isoformat()},
        {"id": "ev-ref", "control_id": REFERENCE_ONLY_CONTROL, "title": "참고", "body": "", "collected_by": "system",
         "collected_at": "2026-01-01", "reference": "auto:snapshot", "source": "auto", "classification": "reference",
         "classification_history": [{"at": "2026-01-01T00:00:00Z", "by": "admin", "reason": "r",
                                     "from": "evidence", "to": "reference"}], "created_at": NOW.isoformat()},
    ):
        repo.save_control_evidence(rec["id"], stamp_evidence(rec))
    return store, repo


def make_client(store: InMemoryQueryStore, repo: InMemoryStateRepository) -> TestClient:
    with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": ""}, clear=False):
        return TestClient(create_app(QueryService(store), state_repo=repo))


def load_fixture() -> tuple[TestClient, InMemoryQueryStore, InMemoryStateRepository]:
    """픽스처를 실은 앱 — 수기 증적 2건과 승인된 증적 집합은 실제 API 로 만든다."""
    store, repo = build_fixture()
    client = make_client(store, repo)
    for cid in (APPROVED_CONTROL, MANUAL_CONTROL):
        r = client.post(f"/controls/detail/{cid}/evidence-records", json={"title": f"정책서 {cid}"})
        assert r.status_code == 200, r.text
    for target in ("reviewed", "approved"):
        r = client.post(f"/controls/evidence/{APPROVED_CONTROL}/transition", json={"target": target})
        assert r.status_code == 200, r.text
    return client, store, repo


def http_fetch(client: TestClient):
    def fetch(path: str) -> Any:
        r = client.get(path)
        assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:200]}"
        return r.json()
    return fetch


def _js(name: str) -> str:
    return (Path(mori_soc.api.__file__).parent / "static" / "js" / name).read_text(encoding="utf-8")


class MetricInvariantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client, cls.store, cls.repo = load_fixture()
        cls.fetch = staticmethod(http_fetch(cls.client))

    def _violations(self, *only: str) -> list[str]:
        return [str(v) for v in metric_invariants.check_all(self.fetch, only or None)]

    def test_all_implemented_invariants_hold(self) -> None:
        self.assertEqual(self._violations(), [])

    def test_checker_reports_missing_fields_and_broken_sums(self) -> None:
        # 검사 자체가 깨진 응답을 잡는지 — 합계를 1 올리고, 필드를 하나 지운다
        gaps = self.fetch(metric_invariants.GAPS)

        def broken(path: str) -> Any:
            if path == metric_invariants.GAPS:
                return {**gaps, "total": gaps["total"] + 1}
            if path == metric_invariants.PDCA:
                return {k: v for k, v in self.fetch(path).items() if k != "pending_count"}
            return self.fetch(path)

        got = [str(v) for v in metric_invariants.check_all(broken, ("I1", "I11"))]
        self.assertTrue(any(v.startswith("I1: total vs sum of in_total tiles") for v in got), got)
        self.assertTrue(any(v.startswith("I11: response is missing") for v in got), got)

    # ── I1 — 증적 공백 = 작업 큐 타일 6개 ────────────────────────────────────────────────────────
    def test_i1_gap_total_is_six_tiles_and_two_are_labelled_outside(self) -> None:
        self.assertEqual(self._violations("I1"), [])
        d = self.fetch("/dashboard/evidence-gaps")
        self.assertEqual(d["gaps"], EXPECTED_GAPS)
        self.assertEqual(d["total"], 11)                                     # 2 + 1 + 1 + 2 + 2 + 3
        self.assertNotEqual(d["total"], sum(d["gaps"].values()))             # 8개 전부의 합이 아니다
        outside = [t["key"] for t in d["tiles"] if not t["in_total"]]
        self.assertEqual(outside, ["exceptions_expiring", "overdue"])
        # 화면: 합계 밖 타일은 서버 in_total 로 판정해 라벨에 "(합계 제외)" 를 붙인다
        src = _js("dashboard.js")
        self.assertIn("x.in_total === false", src)
        self.assertIn("tt('dash.gap.not_in_total'", src)
        self.assertEqual(i18n._DASHBOARD_I18N["ko"]["dash.gap.not_in_total"], "(합계 제외)")
        self.assertEqual(i18n._DASHBOARD_I18N["en"]["dash.gap.not_in_total"], "(not in total)")
        self.assertNotIn("_gapTotal", src)                                   # 화면에서 다시 더하던 폴백은 없다(J-01)
        self.assertEqual(d["untriaged_alerts_all"], 2)

    def test_exceptions_expiring_counts_open_vulnerabilities_only(self) -> None:
        # v-t-resolved 도 3일 뒤 예외 만료지만 이미 해결된 취약점이라 세지 않는다
        self.assertEqual(self.fetch("/dashboard/evidence-gaps")["gaps"]["exceptions_expiring"], 1)

    # ── I2 — 미조치 합계 ──────────────────────────────────────────────────────────────────────────
    def test_i2_pending_total_and_difference_to_gap_total(self) -> None:
        self.assertEqual(self._violations("I2"), [])
        p = self.fetch("/compliance/pdca")
        self.assertEqual(p["pending_sources"], {"control_check": 2, "trivy": 2, "alert": 1, "code_review": 1})
        self.assertEqual((p["pending_count"], p["overdue_count"]), (6, 2))
        self.assertEqual(self.fetch("/dashboard/evidence-gaps")["total"] - p["pending_count"], 2 + 3)

    # ── I5 — 수집 소스 ────────────────────────────────────────────────────────────────────────────
    def test_i5_reporting_list_equals_collector_table(self) -> None:
        self.assertEqual(self._violations("I5"), [])
        s = self.fetch("/dashboard/summary")
        ov = s["overview"]
        self.assertEqual(ov["sources_reporting_list"], EXPECTED_REPORTING)
        self.assertEqual([r["source"] for r in s["overview_details"]["sources_healthy"]], EXPECTED_HEALTHY)
        self.assertEqual((ov["sources_healthy"], ov["sources_reporting"], ov["sources_unhealthy"]), (4, 7, 2))
        rows = {r["source"]: r for r in s["source_coverage"]}
        # 동기화 이력 없이 호스트만 있는 소스는 "미설정"이 아니라 "알 수 없음" — 표와 목록이 같은 집합
        self.assertEqual((rows["trivy"]["status"], rows["trivy"]["reporting"], rows["trivy"]["is_stale"]),
                         ("unknown", True, False))
        self.assertIn(rows["host_log"]["lag_seconds"] // 60, (120, 121, 122))   # 모듈 NOW 는 느린 CI 에서 1~2분 묵는다
        self.assertIsNone(rows["trivy"]["lag_seconds"])
        # 심사 준비 진행도의 소스 수 = 콘솔 "보고 중인 소스"(D-03) — 호스트 없는 ldap · code_review 포함
        step = next(x for x in self.fetch("/onboarding/readiness")["steps"] if x["id"] == "sources")
        self.assertEqual(step["count"], 7)
        health = self.client.get("/health?detailed=true").json()["source_coverage"]
        self.assertEqual((health["reporting"], health["healthy"]), (7, 4))     # /health 도 같은 "정상 수집기" 정의

    def test_scan_history_filter_is_applied_before_the_limit(self) -> None:
        # 다른 종류 이벤트가 더 최근에 많이 쌓여도 스캔 이력은 limit 만큼 나온다(예전엔 먼저 자르고 걸렀다)
        store, repo = build_fixture()
        for i in range(20):
            repo.save_evidence_event(f"other-{i}", {"id": f"other-{i}", "delta_type": "vuln_new", "host_id": "h",
                                                    "received_at": (NOW + timedelta(minutes=i)).isoformat()})
        d = http_fetch(make_client(store, repo))("/evidence?delta=code_review_scan&limit=3")
        self.assertEqual((d["count"], {e["delta_type"] for e in d["events"]}), (3, {"code_review_scan"}))

    def test_ingested_records_is_labelled_as_loaded_not_cumulative(self) -> None:
        ov = self.fetch("/dashboard/summary")["overview"]
        self.assertEqual(ov["ingested_records"], len(self.store.alerts) + len(self.store.vulnerabilities))
        # DB 에서 불러올 때만 창이 있다(MORI_DATABASE_URL 이 있으면 일수, 없으면 None)
        self.assertEqual(ov["ingested_alert_window_days"] is None, not os.getenv("MORI_DATABASE_URL", "").strip())
        self.assertFalse(ov["is_empty"])
        for d in (i18n._DASHBOARD_I18N, i18n._ADMIN_I18N):
            self.assertIn("누적 수집량이 아닙니다", d["ko"]["ui.metric.ingested_records"])
            self.assertIn("MORI_ALERT_WINDOW_DAYS", d["en"]["ui.metric.ingested_records"])
        self.assertEqual(i18n._ADMIN_I18N["ko"]["admin.ov.card.ingested_records"], "불러온 레코드")
        self.assertIn("not cumulative", i18n._ADMIN_I18N["en"]["admin.ov.card_sub.ingested_records"])

    # ── I8 — 증적 건수 ────────────────────────────────────────────────────────────────────────────
    def test_i8_controls_with_evidence_equals_freshness_rows_without_reference_records(self) -> None:
        self.assertEqual(self._violations("I8"), [])
        f = self.fetch("/controls/evidence-freshness")
        ids = sorted(c["control_id"] for c in f["controls"])
        self.assertEqual(ids, sorted([DRAFT_CONTROL, APPROVED_CONTROL, MANUAL_CONTROL]))
        self.assertNotIn(REFERENCE_ONLY_CONTROL, ids)
        self.assertEqual(self.fetch("/compliance/pdca")["controls_with_evidence"], 3)
        self.assertEqual(f["integrity"]["records"], 4)               # 수기 2 + 코드 리뷰 1 + 자동 스냅샷 1
        self.assertEqual(f["integrity"]["reference_records"], 1)
        month = self.fetch(f"/controls/change-report?month={NOW.strftime('%Y-%m')}")
        self.assertEqual(month["new_evidence_count"], 4)
        self.assertNotIn(REFERENCE_ONLY_CONTROL, month["new_evidence_by_control"])

    def test_coverage_counts_reviewed_controls_only_and_categories_follow_the_tree(self) -> None:
        tree = self.fetch("/controls/tree")
        controls = [c for fw in tree["tree"] for d in fw["domains"] for s in d["sections"] for c in s["controls"]]
        full = set(tree["coverage"]["full"]["sources"])
        self.assertEqual(tree["coverage"]["full"]["covered"],
                         sum(1 for c in controls if c["status"] == "reviewed" and set(c["evidence_sources"]) & full))
        cats = self.fetch("/compliance/pdca")["categories"]
        self.assertEqual(sum(c["total"] for c in cats), len(controls))   # 카테고리 표와 트리가 같은 카탈로그(D-13)

    # ── I11 — 미조치: 타일 · 모달 ─────────────────────────────────────────────────────────────────
    def test_i11_pending_tile_and_do_modal_read_the_same_field(self) -> None:
        self.assertEqual(self._violations("I11"), [])
        # Do 모달도 서버 건수를 쓴다 — 500건으로 잘린 목록을 다시 세지 않는다(D-11)
        modal = re.search(r"function openPdcaDoModal\(\)[\s\S]*?\n    \}", _js("dashboard.js")).group(0)
        self.assertIn("d.pending_count", modal)
        self.assertIn("d.overdue_count", modal)
        self.assertNotIn("items.length", modal)
        self.assertNotIn(".filter(", modal)
        self.assertIn("p.pending_count", _js("console.js"))          # 진단 "미조치"

    def test_i11_count_stays_full_when_the_list_is_truncated(self) -> None:
        store, repo = build_fixture()
        store.control_checks.extend(ControlCheckResult(f"bulk-{i}", "A.8.1", "host", "server-web01", "fail", NOW)
                                    for i in range(600))
        fetch = http_fetch(make_client(store, repo))
        p = fetch("/compliance/pdca")
        self.assertTrue(p["pending_truncated"])
        self.assertEqual((len(p["pending_remediations"]), p["pending_count"]), (500, 606))
        self.assertEqual([str(v) for v in metric_invariants.check_all(fetch, ("I1", "I2", "I11"))], [])

    # ── D-05 — 준비율 · 취약률은 서버 필드 ────────────────────────────────────────────────────────
    def test_rates_come_from_the_server(self) -> None:
        self.assertEqual(self._violations("D-05"), [])
        p = self.fetch("/compliance/pdca")
        self.assertEqual((p["total_checks"], p["readiness_pct"], p["weakness_pct"], p["pass_rate"]), (7, 43, 29, 60.0))
        self.assertEqual(p["status_pct"]["pass"], 42.9)
        src = _js("dashboard.js")
        for gone in ("/ pdca.total_checks * 100", "(sc.pass || 0) / tc * 100", "weak / tc", "doneCount / 5"):
            self.assertNotIn(gone, src)
        r = self.fetch("/onboarding/readiness")
        self.assertEqual((r["done"], r["total"], r["pct"]), (2, 5, 40))     # sources · controls
        empty = http_fetch(make_client(InMemoryQueryStore(), InMemoryStateRepository()))
        p0 = empty("/compliance/pdca")
        self.assertEqual((p0["readiness_pct"], p0["weakness_pct"]), (None, None))   # 점검이 없으면 0% 가 아니다
        self.assertTrue(empty("/dashboard/summary")["overview"]["is_empty"])

    # ── I13 — 증적 해시 ───────────────────────────────────────────────────────────────────────────
    def _assert_stored_hashes(self, repo: InMemoryStateRepository, n: int) -> dict[str, str]:
        stored = repo.load_control_evidence()
        self.assertEqual(len(stored), n)
        for rid, rec in stored.items():
            self.assertTrue(rec.get("content_hash"), rid)
            self.assertEqual(rec["content_hash"], content_hash(rec), rid)
        return {rid: rec["content_hash"] for rid, rec in stored.items()}

    def test_i13_content_hash_survives_reclassify_and_restart(self) -> None:
        client, store, repo = load_fixture()
        fetch = http_fetch(client)
        self.assertEqual([str(v) for v in metric_invariants.check_all(fetch, ("I13",))], [])
        before = self._assert_stored_hashes(repo, 5)
        # 재분류 — 초안 통제의 자동 스냅샷이 참고 기록이 된다. 해시는 그대로, 증적 수에서만 빠진다
        r = client.post("/controls/evidence/reclassify-unmapped", json={"apply": True})
        self.assertEqual((r.status_code, r.json()["ids"]), (200, ["ev-auto-draft"]), r.text)
        self.assertEqual(self._assert_stored_hashes(repo, 5), before)
        fetch = http_fetch(client)
        self.assertEqual([str(v) for v in metric_invariants.check_all(fetch, ("I8", "I13"))], [])
        self.assertEqual(fetch("/compliance/pdca")["controls_with_evidence"], 2)
        self.assertEqual(fetch("/controls/evidence-freshness")["integrity"]["reference_records"], 2)
        # 재시작 = 같은 저장소로 앱을 다시 만든다. 저장된 해시를 덮어쓰지 않고 그대로 검증한다
        restarted = make_client(store, repo)
        fetch = http_fetch(restarted)
        self.assertEqual([str(v) for v in metric_invariants.check_all(fetch)], [])
        self.assertEqual(self._assert_stored_hashes(repo, 5), before)
        self.assertEqual(restarted.get(f"/controls/evidence/{APPROVED_CONTROL}/approvals").json()["current_status"],
                         "approved")
        # 저장된 내용이 바뀌면(변조) 재시작 뒤에도 드러난다 — 부팅이 해시를 다시 찍어 가리지 않는다
        tampered = repo.load_control_evidence()["ev-cr"]
        tampered["body"] = "changed"
        repo.save_control_evidence("ev-cr", tampered)
        got = [str(v) for v in metric_invariants.check_all(http_fetch(make_client(store, repo)), ("I13",))]
        self.assertEqual(got, ["I13: content_hash mismatch for evidence records: ['ev-cr']"])

    def test_i13_postgres_column_split_keeps_non_column_fields(self) -> None:
        """Postgres 는 정해진 컬럼 + extra(JSONB, 036)로 나눠 저장한다 — 그 모양을 거쳐도 해시가 같아야 한다.

        (실제 DB 왕복은 test_evidence_reclassify_integrity 의 DB 테스트가 본다. 여기서는 DB 없이 같은 분할을 흉내 낸다.)"""
        columns = PostgresStateRepository._CONTROL_EVIDENCE_COLUMNS

        class _PgShaped(InMemoryStateRepository):
            def save_control_evidence(self, evidence_id: str, record: dict[str, Any]) -> None:
                extra = json.loads(json.dumps({k: v for k, v in record.items() if k not in columns}))
                super().save_control_evidence(evidence_id, {**extra, **{k: record[k] for k in columns if k in record}})

        repo = _PgShaped()
        rec = stamp_evidence({"id": "ev-cr", "control_id": MANUAL_CONTROL, "title": "scan", "body": "b",
                              "collected_by": "ci", "collected_at": "2026-01-01", "reference": "", "source": "code_review",
                              "repo": "org/app", "commit": "abc123", "findings_count": 2, "verified": True,
                              "source_event_id": "run-1", "summary": "s"})
        self.assertFalse({"repo", "commit", "findings_count", "verified", "source_event_id", "summary",
                          "content_hash", "version"} & columns)       # 모두 extra 로 간다
        repo.save_control_evidence("ev-cr", rec)
        self.assertEqual(self._assert_stored_hashes(repo, 1), {"ev-cr": rec["content_hash"]})
        fetch = http_fetch(make_client(InMemoryQueryStore(), repo))
        self.assertEqual([str(v) for v in metric_invariants.check_all(fetch, ("I8", "I13"))], [])

    # ── I14 — stale 호스트 ────────────────────────────────────────────────────────────────────────
    def test_i14_host_with_only_stale_sources_is_not_online(self) -> None:
        self.assertEqual(self._violations("I14"), [])
        s, a = self.fetch("/dashboard/summary"), self.fetch("/assets")
        ov = s["overview"]
        self.assertEqual((ov["total_hosts"], ov["online_hosts"], ov["offline_hosts"], ov["unknown_hosts"],
                          ov["stale_hosts"]), (7, 3, 1, 3, 2))
        status = {h["hostname"]: h["status"] for h in s["overview_details"]["total_hosts"]}
        self.assertEqual(status["log01"], "stale")          # 수집기는 online 이라 했지만 유일한 소스(host_log)가 오래됨
        self.assertEqual(status["shop-web"], "stale")       # 수집기가 준 stale
        self.assertEqual(status["web01"], "online")         # zabbix 가 정상
        self.assertEqual(status["lonely01"], "online")      # 소스 정보가 없으면 수집기 값 그대로
        self.assertEqual(a["hosts"]["by_kind"]["server"], {"total": 5, "online": 2, "offline": 1, "unknown": 2, "stale": 2})
        self.assertEqual(a["hosts"]["by_kind"]["pc"], {"total": 1, "online": 1, "offline": 0, "unknown": 0, "stale": 0})
        self.assertEqual(a["hosts"]["by_kind"]["other"]["total"], 1)       # 이미지 스캔 대상
        self.assertEqual(sorted(h["hostname"] for h in a["zabbix"]["hosts"]),
                         ["db01", "log01", "lonely01", "shop-web", "web01"])   # 같은 호스트명(web01)은 1대
        report = self.fetch("/compliance/reports/asset_inspection")
        by_name = {h["hostname"]: h["status"] for h in report["hosts"]}
        self.assertEqual(by_name["log01"], "stale")

    def test_fresh_vulnerability_source_does_not_keep_a_host_online(self) -> None:
        from types import SimpleNamespace

        from mori_soc.services.metrics import effective_host_status
        hosts = [Host("h1", "web", status="online"), Host("h2", "scan-only", status="online")]
        alias = lambda src, hid: SimpleNamespace(source=src, host_id=hid)   # noqa: E731
        store = SimpleNamespace(hosts=hosts, host_aliases=[alias("zabbix", "h1"), alias("trivy", "h1"), alias("trivy", "h2")])
        row = lambda src, stale: {"source": src, "last_sync_at": "x", "is_stale": stale}   # noqa: E731
        # Zabbix(가용성) 오래됨 + Trivy(취약점) 최신 → stale. 가용성 소스가 없는 호스트는 연결된 소스 전체로 본다.
        self.assertEqual(effective_host_status(store, [row("zabbix", True), row("trivy", False)]),
                         {"h1": "stale", "h2": "online"})
        self.assertEqual(effective_host_status(store, [row("zabbix", False), row("trivy", True)]),
                         {"h1": "online", "h2": "stale"})

    # ── 정의(툴팁) ────────────────────────────────────────────────────────────────────────────────
    def test_definitions_reach_both_pages_in_both_languages(self) -> None:
        hangul = re.compile(r"[가-힣]")
        for name, text in DEFINITIONS.items():
            self.assertTrue(hangul.search(text["ko"]), name)
            self.assertIsNone(hangul.search(text["en"]), name)
            for d in (i18n._DASHBOARD_I18N, i18n._ADMIN_I18N):
                self.assertEqual(d["ko"][f"ui.metric.{name}"], text["ko"])
                self.assertEqual(d["en"][f"ui.metric.{name}"], text["en"])
        used = set(re.findall(r"_metricTip\('(\w+)'\)", _js("dashboard.js"))) | set(
            re.findall(r"(\w+): '(\w+)'", re.search(r"const _OV_METRIC = \{([^}]*)\}", _js("console.js")).group(1)))
        names = {u if isinstance(u, str) else u[1] for u in used}
        self.assertTrue(names)
        self.assertLessEqual(names, set(DEFINITIONS))

    # ── I3 — Critical/High 취약점: 모든 소스 vs Trivy ─────────────────────────────────────────────
    def test_i3_critical_high_vulnerabilities_agree(self) -> None:
        self.assertEqual(self._violations("I3"), [])
        ov, a = self.fetch("/dashboard/summary")["overview"], self.fetch("/assets")
        self.assertEqual((ov["critical_vulns"], ov["high_vulns"]), (2, 3))             # trivy + fleet
        self.assertEqual((a["trivy"]["critical"], a["trivy"]["high"]), (1, 2))         # trivy 만 — 라벨이 범위를 밝힌다
        self.assertEqual(a["trivy"]["remediation_counts"],
                         {"total": 3, "critical": 1, "high": 2, "no_plan": 1, "planned": 0, "overdue": 0,
                          "exception": 1, "exception_expired": 1})
        for lang in ("ko", "en"):
            self.assertIn("Trivy", i18n._DASHBOARD_I18N[lang]["dash.hero.critical_risk"])
            self.assertIn("Trivy", i18n._DASHBOARD_I18N[lang]["dash.assets.trivy_total"])
            self.assertIn("Trivy", i18n._ADMIN_I18N[lang]["admin.rem.kpi.critical"])
        # 조치 화면 KPI 와 조치 상태는 서버 값 — 화면에 상태 판정 함수가 없다(J-23)
        self.assertIn("remediation_counts", _js("console.js"))
        self.assertNotIn("remState", _js("ui-kit.js") + _js("console.js") + _js("dashboard.js"))

    def test_overdue_follows_one_date_rule(self) -> None:
        # 기한 당일은 아직 기한 내, 다음 날(UTC)부터 지남 — 계획·예외·호스트 단위 계획 모두 같은 규칙(D-02)
        from mori_soc.services.metrics import remediation_state
        today = NOW.date()
        iso = lambda d: (today + timedelta(days=d)).isoformat()   # noqa: E731
        self.assertEqual(remediation_state({"plan_text": "p", "plan_target_date": iso(0)}, today), "planned")
        self.assertEqual(remediation_state({"plan_text": "p", "plan_target_date": iso(-1)}, today), "overdue")
        self.assertEqual(remediation_state({"exception_until": iso(0) + "T23:00:00+09:00"}, today), "exception")
        self.assertEqual(remediation_state({"exception_until": iso(-1)}, today), "exception_expired")
        self.assertEqual(remediation_state({}, today), "no_plan")

    # ── I4 — 미트리아지 ───────────────────────────────────────────────────────────────────────────
    def test_i4_untriaged_tile_not_above_triage_screen(self) -> None:
        self.assertEqual(self._violations("I4"), [])
        g, al = self.fetch("/dashboard/evidence-gaps"), self.fetch("/alerts")
        # 타일 = 미확인(pending) 이면서 높음 이상 1건(a-wazuh-high). 검토 중 2건은 따로, 보통 1건은 전체 미확인에만
        self.assertEqual((g["gaps"]["untriaged_alerts"], g["untriaged_alerts_all"], g["reviewing_alerts"]), (1, 2, 2))
        self.assertEqual(al["counts"], {"total": 5, "pending": 2, "reviewing": 2, "resolved": 1})
        self.assertNotIn("_TRIAGE_BUCKET", _js("dashboard.js"))       # 분류 묶음은 서버 triage_bucket
        self.assertIn("const _triageStatusOf =", _js("dashboard.js"))   # 배지 · 분류 창이 아직 쓰는 원래 상태 읽기 — 지우면 표가 안 그려진다
        ov = self.fetch("/dashboard/summary")["overview"]
        self.assertEqual(ov["alerts_24h"], 4)                          # 높음 이상 · 코드 리뷰 제외(D-15)

    # ── I6 — 호스트 위험점수 ──────────────────────────────────────────────────────────────────────
    def test_i6_host_risk_score_is_the_same_everywhere(self) -> None:
        self.assertEqual(self._violations("I6"), [])
        s, a = self.fetch("/dashboard/summary"), self.fetch("/assets")
        scores = {r["hostname"]: r["risk_score"] for r in s["risk_summary"]}
        self.assertGreater(scores["web01"], 0)
        self.assertEqual([r["hostname"] for r in s["risk_summary"]].count("web01"), 1)   # 옛 host_id 와 한 줄(D-16)
        self.assertEqual({r["hostname"]: r["risk_score"] for r in a["trivy"]["rows"]},
                         {h: scores[h] for h in ("web01", "db01")})
        self.assertNotIn("byHost", _js("dashboard.js"))                # 화면에서 다시 계산하던 호스트 위험(J-07)
        trivy = self.fetch("/vulnerabilities/risk-summary?source=trivy")
        self.assertEqual((trivy["total"], self.fetch("/vulnerabilities/risk-summary")["total"]), (3, 5))

    def test_risk_fields_do_not_reach_other_roles(self) -> None:
        # 위험성 평가는 admin · security 전용 — 새 필드(risk_score · mine)로 새지 않는다
        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        _LOGIN_FAILURES.clear()
        store, repo = build_fixture()
        env = {"MORI_DEMO_SEED": "0", "MORI_DEMO_MODE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
               "MORI_ADMIN_PASSWORD": "1234", "MORI_LDAP_ENABLED": "", "MORI_DATABASE_URL": ""}
        with patch.dict(os.environ, env, clear=False):
            app = create_app(QueryService(store), state_repo=repo)
            clients = {}
            for role in ("admin", "helpdesk", "monitor"):
                clients[role] = TestClient(app)
                r = clients[role].post("/auth/login", json={"username": role, "password": "1234"})
                self.assertEqual(r.status_code, 200, r.text)
            for role in ("helpdesk", "monitor"):
                c = clients[role]
                self.assertEqual(c.get("/vulnerabilities/risk-summary").status_code, 403, role)
                a, s = c.get("/assets").json(), c.get("/dashboard/summary").json()
                rows = [*a["fleet"]["hosts"], *a["zabbix"]["hosts"], *a["trivy"]["rows"],
                        *s["latest_status"], *s.get("risk_summary", [])]
                self.assertTrue(rows)
                self.assertEqual({(r.get("risk_score"), r.get("risk_level") or None) for r in rows}, {(None, None)}, role)
                self.assertNotIn('"score"', json.dumps(a))
            r = clients["helpdesk"].post("/auth/profile", json={"display_name": "헬프", "assigned_servers": ["DB01"]})
            self.assertEqual(r.status_code, 200, r.text)
            mine = clients["helpdesk"].get("/assets").json()["mine"]
            # 내 서버(db01): 취약점 1건(예외 만료 — 계획이 적혀 있어 조치율의 분자에 든다)
            self.assertEqual((mine["assets"], mine["vulns_total"], mine["vulns_actioned"], mine["actioned_pct"]), (1, 1, 1, 100))
            self.assertEqual([(h["hostname"], h["pct"]) for h in mine["hosts"]], [("db01", 100)])
            self.assertEqual(clients["monitor"].get("/assets").json()["mine"]["assets"], 0)
            self.assertEqual([str(v) for v in metric_invariants.check_all(http_fetch(clients["admin"]))], [])

    # ── I7 — 담당자 없음 ──────────────────────────────────────────────────────────────────────────
    def test_i7_hosts_without_owner_agree(self) -> None:
        self.assertEqual(self._violations("I7"), [])
        r = self.fetch("/onboarding/readiness")
        # web01 만 담당자 있음, 컨테이너 이미지(nginx:1.25)는 대상이 아니다
        self.assertEqual(r["hosts_without_owner"], ["db01", "kim-mac", "log01", "lonely01", "shop-web"])
        self.assertEqual(self.fetch("/assets/scope-coverage")["assets_without_owner"], 5)

    # ── I9 — 코드 리뷰 미조치 = 레포별 최신 스캔 ──────────────────────────────────────────────────
    def test_i9_code_review_pending_follows_latest_scan(self) -> None:
        self.assertEqual(self._violations("I9"), [])
        p = self.fetch("/compliance/pdca")
        rows = [r for r in p["pending_remediations"] if r["source"] == "code_review"]
        # org/app 최신 스캔의 high 1건(cr-a2). org/empty 는 최신 스캔이 0건이라 옛 cr-b1 은 미조치가 아니다
        self.assertEqual([r["check_id"] for r in rows], ["cr-a2"])
        self.assertEqual(self.fetch("/dashboard/evidence-gaps")["gaps"]["code_review_pending"], 1)

        def stale(path: str) -> Any:      # 최신 스캔에 없는 결함이 미조치로 남은 응답
            if path == metric_invariants.PDCA:
                return {**p, "pending_remediations": [*p["pending_remediations"], {**rows[0], "check_id": "cr-a1"}],
                        "pending_truncated": True}
            return self.fetch(path)
        got = [str(v) for v in metric_invariants.check_all(stale, ("I9",))]
        self.assertEqual(len(got), 1, got)
        self.assertIn("cr-a1", got[0])

    # ── I10 — 감사 로그: 서로 다른 모집단은 서로 다른 라벨 ────────────────────────────────────────
    def test_i10_audit_counts_are_different_populations_with_different_labels(self) -> None:
        self.assertEqual(self._violations("I10"), [])
        scopes = [self.fetch(p)["scope"] for p in ("/admin/audit-log/verify", "/admin/logs?limit=1",
                                                   "/admin/action-audit-log?limit=1")]
        self.assertEqual(scopes, ["action_audit", "unified_window", "memory_window"])
        for lang, chain_word, window_word in (("ko", "행동", "창"), ("en", "action", "window")):
            chain = i18n._ADMIN_I18N[lang]["admin.log.chain_ok"]
            window = i18n._ADMIN_I18N[lang]["admin.log.total_window"]
            self.assertIn(chain_word, chain.lower())
            self.assertIn(window_word, window)
            self.assertNotEqual(chain, window)
        self.assertIn("admin.log.total_window", _js("console.js"))

    # ── I12 — 시각은 UTC Z ────────────────────────────────────────────────────────────────────────
    def test_i12_timestamps_are_utc_z(self) -> None:
        self.assertEqual(self._violations("I12"), [])
        a = self.fetch("/assets")
        self.assertRegex(a["generated_at"], r"Z$")

        def offset(path: str) -> Any:
            return {**a, "generated_at": "2026-01-01T09:00:00+09:00"} if path == "/assets" else self.fetch(path)
        got = [str(v) for v in metric_invariants.check_all(offset, ("I12",))]
        self.assertEqual(len(got), 1, got)
        # 화면은 시각 문자열을 잘라 날짜를 만들지 않는다 — MoriUI.day()/fmtTime() 을 거친다
        raw_slice = re.compile(r"_(at|until|date|time)(\s*\|\|\s*''\))?\.slice\(0, ?10\)")
        for name in ("dashboard.js", "console.js", "overview.js"):
            self.assertIsNone(raw_slice.search(_js(name)), name)

    # ── 운영 점검 진입점(scripts/mori-consistency-check.sh 가 부르는 run/main) ───────────────────
    def test_checker_entry_exit_codes(self) -> None:
        out = io.StringIO()
        self.assertEqual(metric_invariants.run(self.fetch, out=out), 0)
        self.assertRegex(out.getvalue(), r"^OK 17 invariants consistent \(I1 .* D-05\)\n$")

        gaps = self.fetch(metric_invariants.GAPS)
        out = io.StringIO()
        code = metric_invariants.run(
            lambda p: {**gaps, "total": gaps["total"] + 1} if p == metric_invariants.GAPS else self.fetch(p), out=out)
        lines = out.getvalue().splitlines()
        self.assertEqual(code, 1)
        self.assertTrue(lines and all(x.startswith("VIOLATION I") or x.startswith("VIOLATION D-") for x in lines), lines)
        self.assertIn(f"VIOLATION I1: total vs sum of in_total tiles: {gaps['total'] + 1} != {gaps['total']}", lines)

        def down(path: str) -> Any:
            raise metric_invariants.CheckerError("connection refused")
        out = io.StringIO()
        self.assertEqual(metric_invariants.run(down, out=out), 2)
        self.assertTrue(out.getvalue().startswith("ERROR "))
        with patch("sys.stdout", io.StringIO()):
            self.assertEqual(metric_invariants.main(["--base-url", "http://127.0.0.1:9", "--timeout", "2"]), 2)


if __name__ == "__main__":
    unittest.main()
