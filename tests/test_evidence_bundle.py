"""Signed Evidence Bundle — 매니페스트 무결성·서명 검증(정리·제품화 C4)."""
from __future__ import annotations

import io
import json
import unittest
import zipfile

from mori_soc.services.evidence_bundle import (
    MANIFEST_NAME,
    build_signed_manifest,
    verify_signed_manifest,
    write_bundle_with_manifest,
)


class EvidenceBundleTests(unittest.TestCase):
    FILES = {"a.csv": b"col\n1\n", "b.json": '{"k":"값"}'.encode("utf-8")}

    def test_unsigned_manifest_has_hashes(self) -> None:
        m = build_signed_manifest(self.FILES, generated_at="2026-07-17T00:00:00+00:00")
        self.assertFalse(m["signed"])
        self.assertEqual(set(m["files"]), {"a.csv", "b.json"})
        self.assertEqual(len(m["files"]["a.csv"]["sha256"]), 64)
        self.assertIn("bundle_hash", m)

    def test_signed_manifest_verifies_and_detects_tamper(self) -> None:
        secret = "s3cr3t-key"
        m = build_signed_manifest(self.FILES, generated_at="2026-07-17T00:00:00+00:00",
                                  key_id="k1", secret=secret)
        self.assertTrue(m["signed"])
        self.assertEqual(m["signature_algorithm"], "hmac-sha256")
        # 원본 그대로 → 파일·서명 모두 OK
        v = verify_signed_manifest(m, self.FILES, secret=secret)
        self.assertTrue(v["ok"])
        self.assertTrue(v["files_ok"])
        self.assertTrue(v["signature_ok"])
        # 파일 내용 변조 → files_ok False
        tampered = dict(self.FILES, **{"a.csv": b"col\n999\n"})
        v2 = verify_signed_manifest(m, tampered, secret=secret)
        self.assertFalse(v2["ok"])
        self.assertIn("a.csv", v2["mismatched"])
        # 서명 변조(잘못된 키) → signature_ok False
        v3 = verify_signed_manifest(m, self.FILES, secret="wrong-key")
        self.assertFalse(v3["signature_ok"])

    def test_extra_files_flagged_as_tamper(self) -> None:
        secret = "k"
        m = build_signed_manifest(self.FILES, generated_at="t", secret=secret)
        v = verify_signed_manifest(m, dict(self.FILES, **{"sneak.txt": b"x"}), secret=secret)
        self.assertIn("sneak.txt", v["mismatched"])

    def test_write_bundle_into_zip_includes_manifest(self) -> None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            m = write_bundle_with_manifest(zf, self.FILES, generated_at="t", secret="k", key_id="k1")
        names = set(zipfile.ZipFile(io.BytesIO(buf.getvalue())).namelist())
        self.assertIn(MANIFEST_NAME, names)
        self.assertIn("a.csv", names)
        # ZIP 안의 매니페스트로 재검증 가능
        z = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
        loaded = json.loads(z.read(MANIFEST_NAME))
        extracted = {n: z.read(n) for n in names if n != MANIFEST_NAME}
        self.assertTrue(verify_signed_manifest(loaded, extracted, secret="k")["ok"])
        self.assertEqual(m["key_id"], "k1")


class Ed25519BundleTests(unittest.TestCase):
    """Ed25519 서명 — 받는 사람은 공개 키만으로 검증한다(HMAC 은 검증자가 곧 위조 가능자였다, QA 2026-12-19)."""
    FILES = {"a.csv": b"col\n1\n", "b.json": b"{}"}

    def setUp(self) -> None:
        from mori_soc.services.evidence_bundle import (
            ED25519_PREFIX,
            generate_ed25519_keypair,
        )
        self.private, self.public = generate_ed25519_keypair()
        self.secret = ED25519_PREFIX + self.private

    def _manifest(self):
        return build_signed_manifest(self.FILES, generated_at="2026-12-19T00:00:00+00:00", secret=self.secret,
                                     extra={"audit_chain_head": {"seq": 7, "hash": "ab" * 32}})

    def test_signed_with_public_key_in_manifest(self) -> None:
        from mori_soc.services.evidence_bundle import public_key_fingerprint
        m = self._manifest()
        self.assertEqual(m["signature_algorithm"], "ed25519")
        self.assertEqual(m["public_key"], self.public)
        self.assertEqual(m["key_id"], public_key_fingerprint(self.public))   # key_id 미지정 → 공개 키 지문
        self.assertNotIn(self.private, json.dumps(m))                        # 개인 키는 번들에 들어가지 않는다

    def test_verifies_with_provided_public_key_only(self) -> None:
        v = verify_signed_manifest(self._manifest(), self.FILES, public_key=self.public)
        self.assertTrue(v["ok"] and v["signature_ok"])
        self.assertEqual(v["key_source"], "provided")

    def test_embedded_key_is_reported_as_such(self) -> None:
        v = verify_signed_manifest(self._manifest(), self.FILES)
        self.assertTrue(v["signature_ok"])
        self.assertEqual(v["key_source"], "embedded")       # 호출부(CLI)가 "출처는 확인 못 함"으로 적는다

    def test_resigned_by_another_key_fails_against_the_real_public_key(self) -> None:
        from mori_soc.services.evidence_bundle import (
            ED25519_PREFIX,
            generate_ed25519_keypair,
        )
        other_private, _ = generate_ed25519_keypair()
        forged = build_signed_manifest({"a.csv": b"col\n999\n", "b.json": b"{}"},
                                       generated_at="2026-12-19T00:00:00+00:00", secret=ED25519_PREFIX + other_private)
        files = {"a.csv": b"col\n999\n", "b.json": b"{}"}
        self.assertTrue(verify_signed_manifest(forged, files)["signature_ok"])            # 번들 안의 키로는 맞는다
        self.assertFalse(verify_signed_manifest(forged, files, public_key=self.public)["ok"])   # 진짜 키로는 틀린다

    def test_tampered_meta_or_files_fail(self) -> None:
        m = self._manifest()
        m["meta"]["audit_chain_head"]["seq"] = 8          # 원장 끝도 서명 대상이다
        self.assertFalse(verify_signed_manifest(m, self.FILES, public_key=self.public)["ok"])
        self.assertFalse(verify_signed_manifest(self._manifest(), dict(self.FILES, **{"a.csv": b"x"}),
                                                public_key=self.public)["ok"])

    def test_unsigned_or_hmac_bundle_fails_when_a_public_key_is_expected(self) -> None:
        unsigned = build_signed_manifest(self.FILES, generated_at="2026-12-19T00:00:00+00:00")
        self.assertFalse(verify_signed_manifest(unsigned, self.FILES, public_key=self.public)["ok"])
        hmac_signed = build_signed_manifest(self.FILES, generated_at="2026-12-19T00:00:00+00:00", secret="k")
        self.assertFalse(verify_signed_manifest(hmac_signed, self.FILES, public_key=self.public)["ok"])

    def test_env_prefers_ed25519(self) -> None:
        import os
        from unittest.mock import patch

        from mori_soc.services.evidence_bundle import (
            ED25519_PREFIX,
            signing_config_from_env,
        )
        with patch.dict(os.environ, {"MORI_EVIDENCE_SIGNING_PRIVATE_KEY": self.private, "MORI_EVIDENCE_SIGNING_KEY": "h"}):
            self.assertEqual(signing_config_from_env()[0], ED25519_PREFIX + self.private)
        with patch.dict(os.environ, {"MORI_EVIDENCE_SIGNING_PRIVATE_KEY": "", "MORI_EVIDENCE_SIGNING_KEY": "h"}):
            self.assertEqual(signing_config_from_env()[0], "h")


if __name__ == "__main__":
    unittest.main()


def test_bundle_writer_streams_and_verifies():
    import io
    import json
    import zipfile

    from mori_soc.services.evidence_bundle import (
        MANIFEST_NAME,
        BundleWriter,
        verify_signed_manifest,
    )
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as z:
        w=BundleWriter(z, secret="k")
        w.add("a/x.pdf", b"PDF-A"); w.add("b/y.csv", b"col\n1")
        m=w.finalize(generated_at="2026-07-17", extra={"bundle":"t"})
    assert m["signed"] is True and m["files"]["a/x.pdf"]["bytes"]==5
    # 매니페스트 파일명이 소문자 비충돌(대소문자 충돌 방지)
    assert MANIFEST_NAME=="integrity-manifest.json"
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as z:
        names=set(z.namelist()); assert MANIFEST_NAME in names
        files={n:z.read(n) for n in names if n!=MANIFEST_NAME}
        man=json.loads(z.read(MANIFEST_NAME))
    v=verify_signed_manifest(man, files, secret="k")
    assert v["ok"] and v["files_ok"] and v["signature_ok"] is True
    # 변조 감지
    files["a/x.pdf"]=b"TAMPERED"
    assert verify_signed_manifest(man, files, secret="k")["files_ok"] is False
