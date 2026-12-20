"""scripts/verify_evidence_bundle.py — 내보낸 증적 ZIP 을 서버 없이 검증하는 CLI."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import pathlib
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from mori_soc.services.evidence_bundle import write_bundle_with_manifest

_SPEC = importlib.util.spec_from_file_location(
    "verify_evidence_bundle",
    pathlib.Path(__file__).resolve().parent.parent / "scripts" / "verify_evidence_bundle.py",
)
cli = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cli)


class VerifyBundleCliTests(unittest.TestCase):
    def _zip(self, files: dict[str, bytes], secret: str = "", tamper: dict[str, bytes] | None = None) -> str:
        path = os.path.join(self._dir.name, "b.zip")
        with zipfile.ZipFile(path, "w") as zf:
            write_bundle_with_manifest(zf, files, generated_at="2026-12-03T00:00:00Z", secret=secret)
        if tamper:  # 매니페스트는 그대로 두고 내용만 바꿔 새 ZIP 으로
            with zipfile.ZipFile(path) as src:
                items = {n: src.read(n) for n in src.namelist()}
            items.update(tamper)
            with zipfile.ZipFile(path, "w") as zf:
                for n, d in items.items():
                    zf.writestr(n, d)
        return path

    def _run(self, path: str, key: str = "", *flags: str) -> tuple[int, str]:
        out = io.StringIO()
        with patch.dict(os.environ, {"MORI_EVIDENCE_SIGNING_KEY": key}), contextlib.redirect_stdout(out):
            code = cli.main(["x", *flags, path])
        return code, out.getvalue()

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)

    def test_untouched_signed_bundle_passes(self) -> None:
        code, out = self._run(self._zip({"a.pdf": b"A"}, secret="k"), key="k")
        self.assertEqual(code, 0)
        self.assertIn("signature    OK", out)
        self.assertIn("RESULT       PASS (signature verified)", out)

    def test_modified_file_fails(self) -> None:
        code, out = self._run(self._zip({"a.pdf": b"A"}, secret="k", tamper={"a.pdf": b"B"}), key="k")
        self.assertEqual(code, 1)
        self.assertIn("a.pdf", out)

    def test_added_file_fails(self) -> None:
        code, _ = self._run(self._zip({"a.pdf": b"A"}, tamper={"extra.pdf": b"X"}))
        self.assertEqual(code, 1)

    def test_wrong_key_fails(self) -> None:
        code, out = self._run(self._zip({"a.pdf": b"A"}, secret="k"), key="other")
        self.assertEqual(code, 1)
        self.assertIn("signature    FAIL", out)

    def test_no_key_checks_hashes_only(self) -> None:
        code, out = self._run(self._zip({"a.pdf": b"A"}, secret="k"))
        self.assertEqual(code, 0)
        self.assertIn("signed but MORI_EVIDENCE_SIGNING_KEY is not set", out)
        self._assert_hash_only(out)

    def _assert_hash_only(self, out: str) -> None:
        # 서명을 보지 않았으면 결과 줄이 그냥 PASS 여서는 안 된다
        result = [ln for ln in out.splitlines() if ln.startswith("RESULT")]
        self.assertEqual(result, ["RESULT       PASS — hashes only, signature NOT verified"])

    def test_unsigned_bundle_is_hash_only(self) -> None:
        code, out = self._run(self._zip({"a.pdf": b"A"}))
        self.assertEqual(code, 0)
        self.assertIn("bundle is unsigned", out)
        self._assert_hash_only(out)

    def test_require_signature(self) -> None:
        signed = self._zip({"a.pdf": b"A"}, secret="k")
        self.assertEqual(self._run(signed, "k", "--require-signature")[0], 0)
        self.assertEqual(self._run(signed, "", "--require-signature")[0], 3)
        self.assertEqual(self._run(self._zip({"a.pdf": b"A"}), "", "--require-signature")[0], 3)

    def test_missing_manifest_exit_2(self) -> None:
        path = os.path.join(self._dir.name, "plain.zip")
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("a.pdf", b"A")
        self.assertEqual(self._run(path)[0], 2)


    # ── Ed25519: 공개 키만으로 검증 ──────────────────────────────────────────────
    def _ed_zip(self, files: dict[str, bytes]) -> tuple[str, str]:
        from mori_soc.services.evidence_bundle import (
            ED25519_PREFIX,
            generate_ed25519_keypair,
        )
        private, public = generate_ed25519_keypair()
        return self._zip(files, secret=ED25519_PREFIX + private), public

    def test_ed25519_passes_with_the_public_key(self) -> None:
        path, public = self._ed_zip({"a.pdf": b"A"})
        code, out = self._run(path, "", "--require-signature", "--public-key", public)
        self.assertEqual(code, 0)
        self.assertIn("RESULT       PASS (signature verified)", out)
        self.assertIn("[ed25519]", out)

    def test_ed25519_without_a_public_key_is_not_called_verified(self) -> None:
        path, _ = self._ed_zip({"a.pdf": b"A"})
        code, out = self._run(path)
        self.assertEqual(code, 0)
        self.assertIn("INSIDE the bundle", out)
        self.assertNotIn("PASS (signature verified)", out)
        self.assertEqual(self._run(path, "", "--require-signature")[0], 3)

    def test_ed25519_wrong_public_key_fails(self) -> None:
        from mori_soc.services.evidence_bundle import generate_ed25519_keypair
        path, _ = self._ed_zip({"a.pdf": b"A"})
        code, out = self._run(path, "", "--public-key", generate_ed25519_keypair()[1])
        self.assertEqual(code, 1)
        self.assertIn("RESULT       FAIL", out)

    def test_generate_key_prints_a_usable_pair(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["x", "--generate-key"]), 0)
        self.assertIn("MORI_EVIDENCE_SIGNING_PRIVATE_KEY=", out.getvalue())
        self.assertIn("fingerprint", out.getvalue())


if __name__ == "__main__":
    unittest.main()
