#!/usr/bin/env python3
"""근거 없이 만들어진 증적을 "무효"로 표시 (증적 신뢰성 P0, 2026-12-22).

대상: ① 연결된 적 없는 소스(Wazuh·Fleet·Loki 등)의 수치가 적힌 자동 스냅샷
      ② 통제와 무관한 공통 운영 기록 요약("인시던트 N · 위험평가 N · 감사이벤트 N")이 적힌 자동 스냅샷
      ③ --repo 로 지정한 심사 범위 밖 저장소의 코드 리뷰 증적
삭제·수정하지 않는다 — 원본 기록과 content_hash 는 그대로 두고 classification 만 "void" 로 적어
(누가·언제·왜는 classification_history) 증적 집계·내보내기에서만 뺀다. 감사 로그 해시체인을 깨지 않도록
DB 에 직접 쓰지 않고 MORI API(admin 전용)를 부른다. 판정은 "지금" 소스 연결 상태 기준이다.

  사용:  MORI_URL=http://127.0.0.1:18000 MORI_ADMIN_USER=admin MORI_ADMIN_PASSWORD=… \\
         ./scripts/void_invalid_evidence.py --dry-run --repo shopping_mall_test   # 대상·전후 목록만
         ./scripts/void_invalid_evidence.py --apply --repo shopping_mall_test --resnapshot
         ./scripts/void_invalid_evidence.py --undo        # 무효 처리 전부 되돌리기(이력은 남음)

  --resnapshot: 무효 처리한 통제 중 연결된 소스가 있는 통제는 새 규칙(연결된 소스만 근거)으로 다시 찍는다.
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
    g.add_argument("--undo", action="store_true")
    ap.add_argument("--repo", action="append", default=[], help="심사 범위 밖 저장소(owner/repo 또는 repo). 여러 번 가능")
    ap.add_argument("--resnapshot", action="store_true")
    ap.add_argument("--json", action="store_true", help="응답 전체를 JSON 으로 출력(보관용)")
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
        return json.loads(op.open(req, timeout=60).read() or b"{}")

    post("/auth/login", {"username": user, "password": pw})
    res = post("/controls/evidence/void-invalid", {"apply": a.apply or a.undo, "undo": a.undo,
                                                   "resnapshot": a.resnapshot, "repos": a.repo})
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    verb = "되돌림" if a.undo else ("무효 처리함" if a.apply else "대상(dry-run)")
    print(f"{verb}: 기록 {res['count']}건 · 통제 {len(res['controls'])}개")
    for why, n in res["by_reason"].items():
        print(f"  - {why}: {n}건")
    print(f"대상 통제: {', '.join(res['controls']) or '-'}")
    before, after = res["evidence_controls_before"], res["evidence_controls_after"]
    print(f"'증적 있음' 통제: {len(before)}개 → {len(after)}개")
    print(f"  전: {', '.join(before) or '-'}")
    print(f"  후: {', '.join(after) or '-'}")
    print(f"  증적이 없어지는 통제: {', '.join(res['controls_losing_evidence']) or '-'}")
    if res["resnapshot_controls"]:
        print(f"  새 규칙으로 다시 찍은 통제: {', '.join(res['resnapshot_controls'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
