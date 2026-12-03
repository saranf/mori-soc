#!/usr/bin/env python3
"""내보낸 증적 ZIP 검증 — 심사원·제3자가 MORI 서버 없이 번들 변조 여부를 확인한다.

  PYTHONPATH=src python scripts/verify_evidence_bundle.py evidence-bundle.zip
  MORI_EVIDENCE_SIGNING_KEY=... PYTHONPATH=src python scripts/verify_evidence_bundle.py evidence-bundle.zip

종료코드 0 = 통과, 1 = 변조·누락·서명 불일치, 2 = 매니페스트 없음.
키가 없으면 파일 해시만 본다(서명은 '확인 안 함'으로 정직하게 표시).
"""
from __future__ import annotations

import json
import os
import sys
import zipfile

from mori_soc.services.evidence_bundle import MANIFEST_NAME, verify_signed_manifest


def main(argv: list[str]) -> int:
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
    sig = {True: "OK", False: "FAIL", None: "not checked (no key or unsigned)"}[r["signature_ok"]]
    print(f"bundle_hash  {manifest.get('bundle_hash', '')}")
    print(f"generated_at {manifest.get('generated_at', '')}")
    print(f"files        {len(manifest.get('files') or {})} listed · {'OK' if r['files_ok'] else 'FAIL'}")
    print(f"signature    {sig}")
    for name in r["mismatched"]:
        print(f"  changed/missing/extra: {name}")
    print("RESULT       " + ("PASS" if r["ok"] else "FAIL"))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
