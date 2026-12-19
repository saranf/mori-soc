"""내려받는 파일의 공통 규칙 — BOM · 표시 시간대(파일명 · 시각) · 수식 방어 · 표시 문구 · PDF 표 너비.

QA(2026-12-19): 스트리밍 CSV 에 BOM 이 없어 엑셀에서 한글이 깨짐, 파일명 · 시각이 UTC 라 한국 새벽에 받은 파일이
전날로 찍힘, 빈 값이 ``'-`` 로 나감, 상태가 ``success`` · ``online`` 원문으로 나감, PDF 표가 왼쪽 절반만 차거나 잘림.
"""
from __future__ import annotations

import asyncio
import csv
import importlib.util
import io
import os
import pathlib
import re
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from mori_soc.services.csv_export import (
    _defuse,
    csv_streaming_response,
    csv_text_response,
    render_csv,
)
from mori_soc.services.labels import STATUS, status_label
from mori_soc.util import display_tz_label, file_stamp, fmt_local, local_date, to_local

BOM = "\ufeff".encode("utf-8")
MOMENT = datetime(2026, 12, 18, 18, 57, 32, 440136, tzinfo=timezone.utc)   # 한국 시간 12/19 03:57 — QA 가 받은 시각
_JS = pathlib.Path(__file__).resolve().parents[1] / "src" / "mori_soc" / "api" / "static" / "js"


def _body(resp) -> bytes:
    async def read() -> bytes:
        return b"".join([chunk if isinstance(chunk, bytes) else chunk.encode() async for chunk in resp.body_iterator])
    return asyncio.run(read())


class CsvEncodingTests(unittest.TestCase):
    def test_both_csv_helpers_emit_a_bom_and_the_same_media_type(self) -> None:
        text = csv_text_response("이름\n홍길동\n", "mori-a")
        stream = csv_streaming_response([{"name": "홍길동"}], {"name": "이름"}, "mori-b")
        self.assertTrue(text.body.startswith(BOM))
        self.assertTrue(_body(stream).startswith(BOM))               # 예전엔 스트리밍 쪽에 BOM 이 없었다
        self.assertEqual(text.media_type, stream.media_type)
        self.assertEqual(_body(csv_streaming_response([], {"a": "A"}, "x")).count(BOM), 1)   # 한 번만

    def test_filenames_use_the_display_timezone(self) -> None:
        with patch("mori_soc.services.csv_export.file_stamp", lambda: file_stamp(MOMENT)):
            for resp in (csv_text_response("a\n", "mori-a"), csv_streaming_response([], {"a": "A"}, "mori-a")):
                self.assertIn('filename="mori-a-20261219-035732.csv"', resp.headers["content-disposition"])

    @unittest.skipUnless(importlib.util.find_spec("fastapi"), "requires fastapi")
    def test_every_csv_route_starts_with_a_bom(self) -> None:
        from fastapi.testclient import TestClient

        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService
        with patch.dict(os.environ, {"MORI_DEMO_SEED": "0", "MORI_AUTH_ENABLED": "", "MORI_DATABASE_URL": ""},
                        clear=False):
            c = TestClient(create_app(QueryService(InMemoryQueryStore()), state_repo=InMemoryStateRepository()))
            urls = ["/compliance/reports/asset_inspection?format=csv", "/compliance/soa.csv", "/accounts/overview.csv",
                    "/incidents?format=csv", "/assets?source=zabbix&format=csv", "/trivy/vulnerabilities?format=csv",
                    "/compliance/pdca/pending.csv", "/privacy/data-flow.csv", "/privacy/data-tables.csv",
                    "/privacy/processing-tasks.csv", "/privacy/external-recipients.csv", "/privacy/data-file-overview.csv"]
            for url in urls:
                r = c.get(url)
                self.assertEqual(r.status_code, 200, url)
                self.assertTrue(r.content.startswith(BOM), url)
                self.assertRegex(r.headers["content-disposition"], r'-\d{8}-\d{6}\.csv"$', url)   # 표시 시간대 시각
            # 머리글은 사람이 읽는 이름 · 시각 열에는 표시 시간대 — 내부 필드명(host_key …)이 그대로 나가지 않는다
            acc = c.get("/accounts/overview.csv").content.decode("utf-8-sig").splitlines()[0]
            self.assertTrue(acc.startswith("호스트,호스트 유형,계정,UID,특권,sudo,디렉터리 등록,마지막 로그인 ("), acc)
            self.assertTrue(c.get("/accounts/overview.csv?lang=en")
                            .content.decode("utf-8-sig").startswith("Host,Host type,Account"))
            inc = c.get("/incidents?format=csv").content.decode("utf-8-sig").splitlines()[0]
            for col in ("인시던트 ID", "상태", "담당 분석가", "관련 호스트", "자산 담당자", "생성 ("):
                self.assertIn(col, inc)
            self.assertNotIn("(UTC)", c.get("/compliance/pdca/pending.csv").content.decode("utf-8-sig").splitlines()[0])
            q = c.post("/query?format=csv", json={"intent": "offline_hosts"})
            self.assertTrue(q.content.startswith(BOM))
            # zip 안의 CSV 도 BOM — 패키지를 풀어 엑셀로 열어도 한글이 깨지지 않는다
            import zipfile
            z = zipfile.ZipFile(io.BytesIO(c.get("/privacy/isms-3x-package.zip").content))
            for name in z.namelist():
                if name.endswith(".csv"):
                    self.assertTrue(z.read(name).startswith(BOM), name)
            self.assertIn("data-tables.csv", z.namelist())           # PDF 가 "부록 A"로 가리키는 표가 패키지에 들어 있다


class DefuseTests(unittest.TestCase):
    def test_placeholder_dash_and_plain_numbers_are_left_alone(self) -> None:
        for value in ("-", " - ", "—", "-5", "+1,234.5", "-0.25", "plain", ""):
            self.assertEqual(_defuse(value), value, repr(value))

    def test_everything_else_starting_with_a_trigger_is_defused(self) -> None:
        for value in ("=1+2", "+cmd", "-cmd", "@SUM(A1)", "\tx", "\rx", "-inf", "-nan", "+1_000", "--", "-1+1", "- 1"):
            self.assertEqual(_defuse(value), "'" + value, repr(value))

    def test_csv_keeps_the_placeholder_as_is(self) -> None:
        rows = list(csv.reader(io.StringIO(render_csv([{"ip": "-", "os": "=x"}], {"ip": "IP", "os": "OS"}))))
        self.assertEqual(rows[1], ["-", "'=x"])                      # 예전엔 '- 로 나갔다

    def test_browser_rule_matches_the_server_rule(self) -> None:
        js = (_JS / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn(r"/^[+-]?\d[\d,]*(\.\d+)?$/", js)              # 서버 _PLAIN_NUMBER 와 같은 식
        self.assertIn("['-', '—', '–'].includes(t)", js)
        self.assertNotIn("toISOString().slice(0,10)}.csv", js)       # 파일명 날짜는 현지(MoriUI.today)


class DisplayTimeTests(unittest.TestCase):
    def test_default_is_korea_time(self) -> None:
        with patch.dict(os.environ, {"MORI_DISPLAY_TZ": ""}, clear=False):
            self.assertEqual(display_tz_label(MOMENT), "KST")
            self.assertEqual(fmt_local(MOMENT), "2026-12-19 03:57")
            self.assertEqual(fmt_local("2026-12-18T18:57:32.440136Z", seconds=True), "2026-12-19 03:57:32")
            self.assertEqual(fmt_local("2026-12-18T18:57:32+00:00"), "2026-12-19 03:57")
            self.assertEqual(file_stamp(MOMENT), "20261219-035732")  # QA: UTC 라서 12/18 로 찍혔다
            self.assertEqual(local_date(MOMENT), "2026-12-19")

    def test_non_times_pass_through(self) -> None:
        self.assertEqual(fmt_local("2026-12-18"), "2026-12-18")       # 날짜만은 그대로(시각이 아니다)
        self.assertEqual(fmt_local(None), "")
        self.assertEqual(fmt_local("n/a"), "n/a")
        self.assertIsNone(to_local("not a time at all"))

    def test_timezone_is_configurable_and_bad_names_fall_back_to_utc(self) -> None:
        with patch.dict(os.environ, {"MORI_DISPLAY_TZ": "UTC"}, clear=False):
            self.assertEqual((display_tz_label(MOMENT), fmt_local(MOMENT)), ("UTC", "2026-12-18 18:57"))
        with patch.dict(os.environ, {"MORI_DISPLAY_TZ": "America/New_York"}, clear=False):
            self.assertEqual(fmt_local(MOMENT), "2026-12-18 13:57")
        with patch.dict(os.environ, {"MORI_DISPLAY_TZ": "Not/AZone"}, clear=False):
            self.assertEqual((display_tz_label(MOMENT), fmt_local(MOMENT)), ("UTC", "2026-12-18 18:57"))

    def test_korea_time_works_without_tzdata(self) -> None:
        import builtins
        real_import = builtins.__import__

        def no_zoneinfo(name, *args, **kwargs):
            if name == "zoneinfo":
                raise ImportError("no tzdata in this image")
            return real_import(name, *args, **kwargs)

        with patch.dict(os.environ, {"MORI_DISPLAY_TZ": "Asia/Seoul"}, clear=False), \
                patch.object(builtins, "__import__", no_zoneinfo):
            self.assertEqual((display_tz_label(MOMENT), fmt_local(MOMENT)), ("KST", "2026-12-19 03:57"))


class LabelTests(unittest.TestCase):
    def test_stored_values_become_screen_wording(self) -> None:
        self.assertEqual(status_label("host", "online"), "온라인")
        self.assertEqual(status_label("host", "online", "en"), "Online")
        self.assertEqual(status_label("collector", "success"), "정상")
        self.assertEqual(status_label("severity", "critical"), "치명")   # 대소문자 무관
        self.assertEqual(status_label("account", "orphan_priv", "en"), "Unregistered privilege")
        self.assertEqual(status_label("bool", True), "예")
        self.assertEqual(status_label("treatment", ""), "미정")

    def test_unknown_values_are_shown_not_hidden(self) -> None:
        self.assertEqual(status_label("host", "weird"), "weird")
        self.assertEqual(status_label("no-such-kind", "x"), "x")
        self.assertEqual(status_label("host", None), "")

    def test_screen_and_reports_share_one_table(self) -> None:
        from mori_soc.api import _ui_kit
        self.assertIs(_ui_kit.STATUS, STATUS)


@unittest.skipUnless(importlib.util.find_spec("reportlab"), "requires reportlab")
class PdfLayoutTests(unittest.TestCase):
    def test_columns_fill_the_page_and_keep_words_whole(self) -> None:
        from mori_soc.services.pdf import fit_col_widths, get_pdf_font, text_width
        font = get_pdf_font()
        headers = ["호스트", "상태", "IP", "확인할 것"]
        rows = [["rohee · rohigraphy.co.kr", "오프라인", "127.0.0.1", "오프라인, 미확인 경보, 담당자 없음, 접속기록 미수집 " * 3]]
        widths = fit_col_widths(headers, rows, 700.0, font=font)
        self.assertAlmostEqual(sum(widths), 700.0, places=3)           # 쪽 너비를 꽉 채운다
        self.assertGreaterEqual(widths[2], text_width("127.0.0.1", font, 8))        # 낱말이 끊기지 않는 폭
        self.assertGreaterEqual(widths[0], text_width("rohigraphy.co.kr", font, 8))
        self.assertEqual(max(range(4), key=lambda i: widths[i]), 3)    # 긴 글 열이 남는 폭을 가져간다
        narrow = fit_col_widths(["a", "b"], [["x", "y"]], 500.0, font=font)
        self.assertAlmostEqual(sum(narrow), 500.0, places=3)           # 내용이 짧아도 왼쪽에 몰리지 않는다

    def test_fit_and_wrap_use_real_width(self) -> None:
        from mori_soc.services.pdf import fit_text, get_pdf_font, text_width, wrap_text
        font = get_pdf_font()
        self.assertEqual(fit_text("PaymentMethod.token", 400, font, 6), "PaymentMethod.token")   # 들어가면 자르지 않는다
        cut = fit_text("PaymentMethod.token_reference_value", 60, font, 6)
        self.assertTrue(cut.endswith("…"))
        self.assertLessEqual(text_width(cut, font, 6), 60)
        lines = wrap_text("개인정보 처리흐름 상세 설명 텍스트가 아주 길다", 70, font, 6, max_lines=2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(text_width(line, font, 6) <= 70 for line in lines))
        self.assertEqual(wrap_text("", 50, font, 6), [""])

    def test_meta_line_is_human_readable(self) -> None:
        from mori_soc.services.pdf import doc_meta_line
        with patch.dict(os.environ, {"MORI_DISPLAY_TZ": ""}, clear=False):
            line = doc_meta_line("2026-12-18T18:58:18.440136Z", period=("2026-11-18T18:58:18Z", "2026-12-18T18:58:18Z"))
        self.assertTrue(line.startswith("생성 2026-12-19 03:58 KST · 대상 기간 2026-11-19 ~ 2026-12-19"), line)
        self.assertNotIn("440136", line)
        self.assertTrue(re.search(r"MORI \d+\.\d+", line))
        self.assertTrue(doc_meta_line("2026-12-18T18:58:18Z", lang="en").startswith("Generated 2026-12-19 03:58"))


if __name__ == "__main__":
    unittest.main()
