#!/usr/bin/env python3
"""재스캔 중복으로 닫힌 Trivy 취약점 행을 표시 (N4 정리) — 삭제하지 않는다.

2026-12-03(b02fa31) 이전의 Trivy 취약점 id 에는 스캔 시각·리포트 내 위치가 들어 있어, 재스캔마다 같은 취약점이
새 행으로 쌓였고 뒤에 "재스캔에서 사라짐"으로 한꺼번에 닫혔다. 그 행은 조치된 것이 아닌데 리포트의 "해결"로 세였다.
이 스크립트는 그런 행에 resolved_reason = "duplicate_superseded" 를 적는다(schema/037). 행·resolved_at 은 그대로이고,
취약점 리포트·월간 리포트의 "해결(기간 내)"·"30일 신규"에서만 빠진다. 열린 취약점 수는 바뀌지 않는다.

판정 규칙(services/vuln_duplicates.py):
  같은 취약점 = 호스트명 · artifact_name · target · 패키지 · 설치 버전 · CVE · PkgPath 가 같은 Trivy 행
               (지금의 Trivy id 를 만드는 필드와 같다 — collectors/trivy.py _external_id).
  닫힌 행 R 은, 같은 취약점의 다른 행 S 가
    1) R 이 닫히기 전에(또는 같은 시각에) 이미 탐지됐고
    2) 아직 열려 있거나, R 보다 늦게 닫혔거나, 같은 시각에 닫혔으면 (탐지 시각, id) 가 더 뒤일 때
  재스캔 중복으로 표시한다. 닫힌 뒤에 다시 나타난 취약점(조치 후 재발)과 혼자 닫힌 행(실제 해결)은 표시하지 않는다.
  한꺼번에 닫힌 묶음에 열린 행이 없으면 가장 최근 1행은 "해결"로 남는다.

감사 로그 해시체인을 깨지 않도록 DB 에 직접 쓰지 않고 MORI API(admin 전용)를 부른다. 여러 번 돌려도 결과가 같다.

  사용:  MORI_URL=http://127.0.0.1:18000 MORI_ADMIN_USER=admin MORI_ADMIN_PASSWORD=… \\
         ./scripts/cleanup_duplicate_vulnerabilities.py --dry-run     # 대상 건수·호스트별 건수만(아무것도 안 바꿈, 기본)
         ./scripts/cleanup_duplicate_vulnerabilities.py --apply       # 표시 + 감사로그 VULN_DUPLICATE_MARK
  순서:  배포(037 적용) 뒤 운영 서버에서 사람이 --dry-run 으로 건수를 확인하고 나서 --apply 한다.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import sys
import urllib.request


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()   # 아무것도 안 주면 --dry-run (바꾸는 쪽은 --apply 를 적어야만)
    g.add_argument("--dry-run", action="store_true", help="대상만 보여 준다(기본)")
    g.add_argument("--apply", action="store_true", help="대상 행에 resolved_reason 을 적는다")
    a = ap.parse_args()
    base = os.getenv("MORI_URL", "http://127.0.0.1:18000").rstrip("/")
    user, pw = os.getenv("MORI_ADMIN_USER", "admin"), os.getenv("MORI_ADMIN_PASSWORD", "")
    if not pw:
        print("MORI_ADMIN_PASSWORD 가 필요합니다.", file=sys.stderr)
        return 2
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def post(path: str, body: dict) -> dict:
        req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Origin": base})
        return json.loads(op.open(req, timeout=120).read() or b"{}")

    post("/auth/login", {"username": user, "password": pw})
    res = post("/vulnerabilities/mark-duplicates", {"apply": bool(a.apply)})
    hosts = res.get("by_host", {})
    done = f"표시함: {res.get('marked', 0)}건" if res.get("apply") else f"대상(dry-run): {res.get('count', 0)}건"
    print(f"{done} → resolved_reason={res.get('reason')} (삭제 없음), 호스트 {len(hosts)}대")
    print(f"  Trivy 행: 열림 {res.get('open_rows', 0)} · 닫힘 {res.get('resolved_rows', 0)}"
          f" (그중 이미 표시됨 {res.get('already_marked', 0)})")
    for name, n in list(hosts.items())[:40]:
        print(f"  {name}: {n}")
    if len(hosts) > 40:
        print(f"  … 외 {len(hosts) - 40}대")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
