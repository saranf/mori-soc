#!/usr/bin/env python3
"""README 첫 화면 GIF — "Zabbix 경보 → 담당자 판단 → 통제 증적 승인 → 번들 검증" 을 실제로 돌려 찍는다.

샘플 데이터 데모에서만 돌린다(경보 처리 · 증적 승인을 실제로 쓴다). 운영 스택 · 운영 계정 금지.
  COMPOSE_PROJECT_NAME=mori-gif MORI_API_PORT=28000 ./scripts/mori-start-demo.sh   # 깨끗한 데모
  MORI_BASE_URL=http://localhost:28000 MORI_EVIDENCE_SIGNING_KEY=<데모 .env 의 키> PYTHONPATH=src python scripts/capture_flow_gif.py
→ docs/demo/mori-flow-ko.gif · mori-flow-en.gif  (playwright · Pillow 필요)

3·4단계는 화면이 아니라 API · CLI 라서, 실제 요청 · 출력을 그대로 터미널 모양으로 찍는다(꾸민 출력 없음).
"""
from __future__ import annotations

import html
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import zipfile

from _headless_common import BASE, PASSWORD
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "demo"
# Zabbix 경보 흐름과 맞는 통제 — ISMS-P 2.11.3 이상행위 분석 · ISO A.8.16 모니터링(언어마다 따로 승인)
CONTROL = {"ko": "2.11.3", "en": "A.8.16"}
ALERT_TEXT = "Disk usage"     # 시드 경보 al-03 (source=zabbix)
WIDTH, FRAME_MS = 1200, 2600
# 데모 .env 의 서명 키(있으면 4단계에서 HMAC 서명까지 확인) — 데모 키만
SIGNING_KEY = os.getenv("MORI_EVIDENCE_SIGNING_KEY", "")

T = {
    "ko": {
        "s1": "1 / 4  Zabbix 경보 도착 — 알림 분류에 그대로 들어온다",
        "s2": "2 / 4  담당자가 판단 — 상태 · 메모를 남기면",
        "s2b": "2 / 4  …누가 · 언제 · 무엇을 이 해시체인 감사로그에 남는다",
        "s3": "3 / 4  통제 증적 승인 — security 가 검토, admin 이 승인 (API)",
        "s4": "4 / 4  심사원이 번들 검증 — 서버 없이, 파일 하나만 바뀌어도 FAIL",
        "note": "디스크 정리 완료 — 로그 로테이션 적용",
    },
    "en": {
        "s1": "1 / 4  A Zabbix alert arrives in triage",
        "s2": "2 / 4  The owner decides — status + note",
        "s2b": "2 / 4  …who · when · what lands in the hash-chained audit log",
        "s3": "3 / 4  Control evidence approved — security reviews, admin approves (API)",
        "s4": "4 / 4  The auditor verifies the bundle — offline; one changed file = FAIL",
        "note": "Disk cleaned up — log rotation applied",
    },
}

# 6색 규칙: 검 · 흰 · 노(번호) · 초(PASS) · 빨(FAIL) · 파(명령)
_BANNER_JS = """(t) => {
  const d = document.createElement('div');
  d.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:2147483647;background:#000;color:#fff;'
    + 'font:600 22px/1.4 system-ui,sans-serif;padding:14px 24px';
  const [n, rest] = [t.slice(0, 5), t.slice(5)];
  d.innerHTML = '<span style="color:#FFD400">' + n + '</span>' + rest.replace(/</g, '&lt;');
  document.body.appendChild(d);
}"""


def _term_html(caption: str, lines: list[tuple[str, str]]) -> str:
    color = {"cmd": "#3B82F6", "ok": "#22C55E", "bad": "#EF4444", "": "#FFFFFF"}
    body = "\n".join(f'<span style="color:{color[k]}">{html.escape(s)}</span>' for k, s in lines)
    return ("<!doctype html><meta charset=utf-8><body style='margin:0;background:#000'>"
            "<pre style='margin:0;padding:84px 32px 32px;color:#fff;font:18px/1.55 Menlo,monospace;"
            f"white-space:pre-wrap'>{body}</pre>")


def _shot(page, caption: str) -> Image.Image:
    page.evaluate(_BANNER_JS, caption)
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


def _term_shot(browser, caption: str, lines: list[tuple[str, str]]) -> Image.Image:
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_content(_term_html(caption, lines))
    img = _shot(page, caption)
    page.close()
    return img


def _ctx(browser, lang: str, user: str):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    host = BASE.split("//", 1)[1].split(":")[0].split("/")[0]
    ctx.add_cookies([{"name": "mori_lang", "value": lang, "domain": host, "path": "/"}])
    r = ctx.request.post(f"{BASE}/auth/login", data={"username": user, "password": PASSWORD})
    if not r.ok:
        sys.exit(f"login {user} failed: HTTP {r.status} — 샘플 데이터 데모에서만 돌리세요")
    return ctx


def _transition(ctx, control: str, target: str) -> tuple[str, dict]:
    r = ctx.request.post(f"{BASE}/controls/evidence/{control}/transition",
                         data={"target": target, "reason": "README demo"})
    body = r.json()
    if not r.ok:
        sys.exit(f"transition {target} failed: HTTP {r.status} {body}")
    keep = {k: body.get(k) for k in ("status", "actor", "reviewer", "approver", "content_hash", "version")}
    return f"$ curl -X POST {BASE}/controls/evidence/{control}/transition -d '{{\"target\":\"{target}\"}}'", keep


def _verify(path: pathlib.Path) -> list[tuple[str, str]]:
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_evidence_bundle.py"), str(path)],
                       capture_output=True, text=True,
                       env={"PYTHONPATH": str(ROOT / "src"), "MORI_EVIDENCE_SIGNING_KEY": SIGNING_KEY})
    out = [("cmd", f"$ python scripts/verify_evidence_bundle.py {path.name}")]
    for ln in p.stdout.splitlines():
        out.append(("ok" if "PASS (signature verified)" in ln else "bad" if ("FAIL" in ln or "changed" in ln) else "", ln))
    return out


def run(browser, lang: str) -> list[Image.Image]:
    t = T[lang]
    frames: list[Image.Image] = []
    admin = _ctx(browser, lang, "admin")
    page = admin.new_page()

    # 1 — 분류 탭의 Zabbix 경보
    page.goto(f"{BASE}/ui#triage", wait_until="networkidle")
    page.wait_for_function("typeof switchTab === 'function'")
    page.evaluate("switchTab('triage')")
    page.wait_for_selector("#triage_table tbody tr[data-i]")
    page.fill("#triage_search", ALERT_TEXT)
    page.wait_for_timeout(500)
    frames.append(_shot(page, t["s1"]))

    # 2 — 처리 패널에서 판단 → 저장
    page.locator("#triage_table tbody tr[data-i]").first.click()
    page.wait_for_function("document.getElementById('triage_modal').classList.contains('is-open')")
    page.fill("#triage_modal_note", t["note"])
    page.select_option("#triage_modal_status", "resolved")
    page.click("#triage_modal_save")                           # 상태 · 메모는 [저장]을 눌러야 한 번에 저장(기록 1건)
    page.wait_for_function("/저장|saved/i.test(document.querySelector('#triage_modal .ui-alert')?.textContent || '')")
    frames.append(_shot(page, t["s2"]))

    # 2b — 감사로그 + 해시체인 검증 줄
    page.goto(f"{BASE}/admin#logs", wait_until="networkidle")
    page.wait_for_selector("#ulog_chain .ui-alert")
    page.wait_for_timeout(500)
    frames.append(_shot(page, t["s2b"]))
    admin.close()

    # 3 — 증적 승인(실제 API): security 검토 → admin 승인
    sec, adm = _ctx(browser, lang, "security"), _ctx(browser, lang, "admin")
    r = adm.request.post(f"{BASE}/controls/evidence-snapshot/run", data={})   # 새 데모엔 통제 증적이 아직 없다
    if not r.ok:
        sys.exit(f"evidence snapshot failed: HTTP {r.status}")
    lines: list[tuple[str, str]] = []
    for ctx, target in ((sec, "reviewed"), (adm, "approved")):
        cmd, body = _transition(ctx, CONTROL[lang], target)
        lines += [("cmd", cmd), ("", json.dumps(body, ensure_ascii=False, indent=2)), ("", "")]
    frames.append(_term_shot(browser, t["s3"], lines))

    # 4 — 번들 내려받기 → 검증 PASS → 파일 하나 바꾸면 FAIL
    with tempfile.TemporaryDirectory() as d:
        good = pathlib.Path(d) / "evidence-bundle.zip"
        r = adm.request.get(f"{BASE}/controls/evidence-bundle.zip")
        if not r.ok:
            sys.exit(f"bundle download failed: HTTP {r.status}")
        good.write_bytes(r.body())
        bad = pathlib.Path(d) / "evidence-bundle-edited.zip"
        with zipfile.ZipFile(good) as src, zipfile.ZipFile(bad, "w") as dst:
            names = src.namelist()
            victim = next(n for n in names if n.endswith(".csv") and "/" in n)
            for n in names:
                data = src.read(n)
                dst.writestr(n, data + b"\nedited after export" if n == victim else data)
        lines = [("cmd", f"$ curl -o {good.name} {BASE}/controls/evidence-bundle.zip"), ("", "")]
        lines += _verify(good) + [("", ""), ("cmd", f"$ # edit {victim}"), ("", "")] + _verify(bad)
    sec.close()
    adm.close()
    frames.append(_term_shot(browser, t["s4"], lines))
    return frames


def save_gif(frames: list[Image.Image], path: pathlib.Path) -> None:
    small = [f.resize((WIDTH, round(f.height * WIDTH / f.width)), Image.LANCZOS) for f in frames]
    # FASTOCTREE: 면적이 작은 색(배너 번호 노랑 · PASS/FAIL)도 팔레트에 남긴다(MEDIANCUT 은 회색으로 뭉갬)
    pal = [f.quantize(colors=255, method=Image.FASTOCTREE, dither=Image.NONE) for f in small]
    durations = [FRAME_MS] * len(pal)
    durations[-1] = FRAME_MS * 2   # 마지막(PASS/FAIL) 은 길게
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=durations, loop=0, optimize=True)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for lang in ("ko", "en"):
            frames = run(browser, lang)
            path = OUT / f"mori-flow-{lang}.gif"
            save_gif(frames, path)
            print(f"{path.relative_to(ROOT)}  {len(frames)} frames  {path.stat().st_size // 1024} KiB")
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
