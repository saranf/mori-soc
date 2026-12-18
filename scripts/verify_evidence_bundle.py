#!/usr/bin/env python3
"""내보낸 증적 ZIP 검증 — 심사원·제3자가 MORI 서버 없이 번들 변조 여부를 확인한다.

  PYTHONPATH=src python scripts/verify_evidence_bundle.py evidence-bundle.zip
  MORI_EVIDENCE_SIGNING_KEY=... PYTHONPATH=src python scripts/verify_evidence_bundle.py evidence-bundle.zip
  MORI_EVIDENCE_SIGNING_KEY=... PYTHONPATH=src python scripts/verify_evidence_bundle.py --require-signature evidence-bundle.zip

종료코드 0 = 통과, 1 = 변조·누락·서명 불일치, 2 = 매니페스트 없음·사용법 오류,
3 = --require-signature 인데 서명을 확인하지 못함(키 없음 또는 미서명 번들).

RESULT 줄 읽는 법:
  PASS (signature verified)                         파일 해시 + HMAC 서명 모두 확인
  PASS — hashes only, signature NOT verified        파일 해시만 확인. 키가 없거나 미서명 번들이라 서명은 보지 않았다.
      매니페스트가 ZIP 안에 같이 있으므로, 이 결과만으로는 매니페스트까지 다시 쓴 변조를 걸러내지 못한다.
  FAIL                                              변조·누락·서명 불일치
"""
from __future__ import annotations

import json
import os
import sys
import zipfile

from mori_soc.services.evidence_bundle import MANIFEST_NAME, verify_signed_manifest


def main(argv: list[str]) -> int:
    require_signature = "--require-signature" in argv
    argv = [a for a in argv if a != "--require-signature"]
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    with zipfile.ZipFile(argv[1]) as zf:
        if MANIFEST_NAME not in zf.namelist():
            print(f"FAIL  {MANIFEST_NAME} 없음 — MORI 가 만든 증적 번들이 아니거나 매니페스트가 제거됨")
            return 2
        manifest = json.loads(zf.read(MANIFEST_NAME))
        files = {n: zf.read(n) for n in zf.namelist() if n != MANIFEST_NAME and not n.endswith("/")}
    r = verify_signed_manifest(manifest, files, secret=os.getenv("MORI_EVIDENCE_SIGNING_KEY", "").strip())
    not_checked = ("NOT verified — bundle is signed but MORI_EVIDENCE_SIGNING_KEY is not set" if manifest.get("signed")
                   else "NOT verified — bundle is unsigned")
    sig = {True: "OK", False: "FAIL", None: not_checked}[r["signature_ok"]]
    print(f"bundle_hash  {manifest.get('bundle_hash', '')}")
    print(f"generated_at {manifest.get('generated_at', '')}")
    print(f"files        {len(manifest.get('files') or {})} listed · {'OK' if r['files_ok'] else 'FAIL'}")
    print(f"signature    {sig}")
    for name in r["mismatched"]:
        print(f"  changed/missing/extra: {name}")
    if not r["ok"]:
        print("RESULT       FAIL")
        return 1
    if r["signature_ok"]:
        print("RESULT       PASS (signature verified)")
        return 0
    # 서명을 보지 않은 통과를 그냥 PASS 로 적지 않는다
    print("RESULT       PASS — hashes only, signature NOT verified")
    return 3 if require_signature else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
