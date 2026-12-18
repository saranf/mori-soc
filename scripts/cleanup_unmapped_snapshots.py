#!/usr/bin/env python3
"""증적 소스 없는·draft 통제에 찍힌 자동 스냅샷을 참고 기록으로 재분류 (B3 정리).

삭제·수정하지 않는다 — 원본 기록(source·reference)과 content_hash 는 그대로 두고 classification 만
"reference" 로 적어(누가·언제·왜는 classification_history) 증적 집계(개수·신선도·월별·번들)에서만 뺀다.
감사 로그 해시체인을 깨지 않도록 DB 에 직접 쓰지 않고 MORI API(admin 전용)를 부른다.

  사용:  MORI_URL=http://127.0.0.1:18000 MORI_ADMIN_USER=admin MORI_ADMIN_PASSWORD=… \\
         ./scripts/cleanup_unmapped_snapshots.py --dry-run     # 대상 건수·통제 목록만
         ./scripts/cleanup_unmapped_snapshots.py --apply       # 재분류 + 감사로그 EVIDENCE_RECLASSIFY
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
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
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
        return json.loads(op.open(req, timeout=30).read() or b"{}")

    post("/auth/login", {"username": user, "password": pw})
    res = post("/controls/evidence/reclassify-unmapped", {"apply": bool(a.apply)})
    print(f"{'재분류함' if res.get('apply') else '대상(dry-run)'}: {res.get('count', 0)}건, 통제 {len(res.get('controls', []))}개")
    print("  " + ", ".join(res.get("controls", [])[:60]) + (" …" if len(res.get("controls", [])) > 60 else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
