#!/usr/bin/env python3
"""내보낸 증적 ZIP 검증 — 심사원·제3자가 MORI 서버 없이 번들 변조 여부를 확인한다.

  # Ed25519 로 서명된 번들(권장) — 조직이 알려 준 **공개 키**만 있으면 된다
  PYTHONPATH=src python scripts/verify_evidence_bundle.py --public-key <base64> evidence-bundle.zip
  MORI_EVIDENCE_PUBLIC_KEY=<base64> PYTHONPATH=src python scripts/verify_evidence_bundle.py evidence-bundle.zip

  # HMAC 로 서명된 번들(예전 방식) — 서명에 쓴 비밀 키가 필요하다
  MORI_EVIDENCE_SIGNING_KEY=... PYTHONPATH=src python scripts/verify_evidence_bundle.py evidence-bundle.zip

  # 해시만 확인(키 없이)
  PYTHONPATH=src python scripts/verify_evidence_bundle.py evidence-bundle.zip

  # 서명을 확인하지 못하면 실패로(자동화 · 심사 제출 전 점검)
  ... --require-signature evidence-bundle.zip

  # 새 Ed25519 키 쌍 만들기(개인 키는 .env 에만, 공개 키는 심사원에게)
  PYTHONPATH=src python scripts/verify_evidence_bundle.py --generate-key

종료코드 0 = 통과, 1 = 변조·누락·서명 불일치, 2 = 매니페스트 없음·사용법 오류,
3 = --require-signature 인데 서명을 **믿을 수 있게** 확인하지 못함(키 없음 · 미서명 번들 · 번들 안의 키로만 확인).

RESULT 줄 읽는 법:
  PASS (signature verified)                         파일 해시 + 서명 모두 확인(내가 가진 키로)
  PASS — signature matches the key INSIDE the bundle
      파일 해시 + 서명이 번들 안에 든 공개 키와 맞는다. 그 키가 조직의 것인지는 이 결과만으로 알 수 없다 —
      출력된 지문(key fingerprint)을 조직이 따로 알려 준 값과 맞춰 보거나, --public-key 로 다시 검증한다.
  PASS — hashes only, signature NOT verified        파일 해시만 확인. 키가 없거나 미서명 번들이라 서명은 보지 않았다.
      매니페스트가 ZIP 안에 같이 있으므로, 이 결과만으로는 매니페스트까지 다시 쓴 변조를 걸러내지 못한다.
  FAIL                                              변조·누락·서명 불일치
"""
from __future__ import annotations

import json
import os
import sys
import zipfile

from mori_soc.services.evidence_bundle import (
    MANIFEST_NAME,
    generate_ed25519_keypair,
    public_key_fingerprint,
    verify_signed_manifest,
)


def _generate() -> int:
    private, public = generate_ed25519_keypair()
    print("# .env 에 넣는다(밖으로 내보내지 않는다)")
    print(f"MORI_EVIDENCE_SIGNING_PRIVATE_KEY={private}")
    print("")
    print("# 심사원 · 번들을 받는 사람에게 알려 준다(공개해도 된다)")
    print(f"public key   {public}")
    print(f"fingerprint  {public_key_fingerprint(public)}")
    return 0


def main(argv: list[str]) -> int:
    args = list(argv[1:])
    if "--generate-key" in args:
        return _generate()
    require_signature = "--require-signature" in args
    args = [a for a in args if a != "--require-signature"]
    public_key = os.getenv("MORI_EVIDENCE_PUBLIC_KEY", "").strip()
    if "--public-key" in args:
        i = args.index("--public-key")
        if i + 1 >= len(args):
            print(__doc__, file=sys.stderr)
            return 2
        public_key = args[i + 1].strip()
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    with zipfile.ZipFile(args[0]) as zf:
        if MANIFEST_NAME not in zf.namelist():
            print(f"FAIL  {MANIFEST_NAME} 없음 — MORI 가 만든 증적 번들이 아니거나 매니페스트가 제거됨")
            return 2
        manifest = json.loads(zf.read(MANIFEST_NAME))
        files = {n: zf.read(n) for n in zf.namelist() if n != MANIFEST_NAME and not n.endswith("/")}
    r = verify_signed_manifest(manifest, files, secret=os.getenv("MORI_EVIDENCE_SIGNING_KEY", "").strip(),
                               public_key=public_key)
    algo = str(manifest.get("signature_algorithm", "")) if manifest.get("signed") else ""
    not_checked = ("NOT verified — bundle is signed but MORI_EVIDENCE_SIGNING_KEY is not set" if manifest.get("signed")
                   else "NOT verified — bundle is unsigned")
    embedded_only = r["signature_ok"] is True and r.get("key_source") == "embedded"
    sig = {True: "OK", False: "FAIL", None: not_checked}[r["signature_ok"]]
    if embedded_only:
        sig = "OK against the key inside the bundle (origin NOT verified)"
    print(f"bundle_hash  {manifest.get('bundle_hash', '')}")
    print(f"generated_at {manifest.get('generated_at', '')}")
    print(f"files        {len(manifest.get('files') or {})} listed · {'OK' if r['files_ok'] else 'FAIL'}")
    print(f"signature    {sig}" + (f" [{algo}]" if algo else ""))
    if algo == "ed25519":
        print(f"key          {manifest.get('key_id', '')} · fingerprint {public_key_fingerprint(str(manifest.get('public_key', '')))}")
    head = (manifest.get("meta") or {}).get("audit_chain_head")
    if head:   # 번들을 만든 시점의 감사 원장 끝 — 서버의 /admin/audit-log/verify 결과와 맞춰 본다
        print(f"audit head   seq {head.get('seq')} · {head.get('hash')}")
    for name in r["mismatched"]:
        print(f"  changed/missing/extra: {name}")
    if not r["ok"]:
        print("RESULT       FAIL")
        return 1
    if r["signature_ok"] and not embedded_only:
        print("RESULT       PASS (signature verified)")
        return 0
    if embedded_only:
        print("RESULT       PASS — signature matches the key INSIDE the bundle; "
              "compare the fingerprint with the one your organization published, or pass --public-key")
        return 3 if require_signature else 0
    # 서명을 보지 않은 통과를 그냥 PASS 로 적지 않는다
    print("RESULT       PASS — hashes only, signature NOT verified")
    return 3 if require_signature else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
