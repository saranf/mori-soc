"""증적 번들 서명 — 운영 모드는 서명 키 없이 번들을 내주지 않고, 내보낸 번들의 해시가 원장에 남는다(QA 2026-12-19).

예전: 서명 키가 없어도 `signed: false` 번들이 조용히 나갔고(받은 뒤 고쳐도 알 수 없다), 원장에는 "몇 건"만 남아
나중에 들고 온 zip 이 그때 그 번들인지 맞춰 볼 수 없었다.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import unittest
import zipfile
from unittest.mock import patch

FASTAPI_AVAILABLE = importlib.util.find_spec("fastapi") is not None

_BASE = {
    "MORI_DEMO_SEED": "0", "MORI_PROFILE": "", "MORI_AUTH_ENABLED": "1", "MORI_ADMIN_USER": "admin",
    "MORI_LDAP_ENABLED": "", "MORI_LOGIN_MAX_FAILURES": "100", "MORI_INGEST_TOKEN": "",
    "MORI_RATELIMIT_ENABLED": "false", "MORI_DATABASE_URL": "", "MORI_QUERY_BACKEND": "memory",
    "MORI_EVIDENCE_SIGNING_KEY": "", "MORI_EVIDENCE_SIGNING_PRIVATE_KEY": "", "MORI_EVIDENCE_SIGNING_KEY_ID": "",
    "MORI_ALLOW_INSECURE_AUTH": "", "MORI_PUBLIC_URL": "", "MORI_COOKIE_SECURE": "", "MORI_BEHIND_TLS_PROXY": "",
}
_PW = "a-strong-admin-pw-for-tests"
_BUNDLES = ("/controls/evidence-bundle.zip", "/privacy/isms-3x-package.zip")


@unittest.skipUnless(FASTAPI_AVAILABLE, "requires fastapi")
class BundleSigningRouteTests(unittest.TestCase):
    def _client(self, **env: str):
        from fastapi.testclient import TestClient

        from mori_soc.api.routes.auth import _LOGIN_FAILURES
        from mori_soc.api.server import create_app
        from mori_soc.repositories.state_memory import InMemoryStateRepository
        from mori_soc.services.query_service import InMemoryQueryStore, QueryService

        _LOGIN_FAILURES.clear()
        p = patch.dict(os.environ, {**_BASE, "MORI_ADMIN_PASSWORD": _PW, **env}, clear=False)
        p.start()
        self.addCleanup(p.stop)
        c = TestClient(create_app(QueryService(InMemoryQueryStore()), state_repo=InMemoryStateRepository()))
        self.assertEqual(c.post("/auth/login", json={"username": "admin", "password": _PW}).status_code, 200)
        return c

    @staticmethod
    def _manifest(content: bytes) -> dict:
        from mori_soc.services.evidence_bundle import MANIFEST_NAME
        return json.loads(zipfile.ZipFile(io.BytesIO(content)).read(MANIFEST_NAME))

    def _ledger(self, c, action: str) -> list[dict]:
        return [e for e in c.get("/admin/action-audit-log", params={"limit": 500}).json()["logs"] if e["action"] == action]

    def test_production_without_a_key_refuses_every_bundle(self) -> None:
        c = self._client(MORI_DEMO_MODE="false", MORI_BIND_ADDR="127.0.0.1")
        for url in _BUNDLES:
            r = c.get(url)
            self.assertEqual(r.status_code, 503, url)
            self.assertIn("MORI_EVIDENCE_SIGNING_PRIVATE_KEY", r.json()["detail"])
        self.assertEqual(self._ledger(c, "EVIDENCE_BUNDLE_ZIP"), [])       # 내주지 않았으니 기록도 없다

    def test_demo_without_a_key_is_served_unsigned_and_says_so(self) -> None:
        c = self._client(MORI_DEMO_MODE="true")
        r = c.get(_BUNDLES[0])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["x-mori-bundle-signed"], "false")
        self.assertFalse(self._manifest(r.content)["signed"])
        self.assertIn("signed=no", self._ledger(c, "EVIDENCE_BUNDLE_ZIP")[0]["detail"])

    def test_production_with_ed25519_signs_and_records_the_hash(self) -> None:
        from mori_soc.services.evidence_bundle import (
            generate_ed25519_keypair,
            verify_signed_manifest,
        )
        private, public = generate_ed25519_keypair()
        c = self._client(MORI_DEMO_MODE="false", MORI_BIND_ADDR="127.0.0.1", MORI_EVIDENCE_SIGNING_PRIVATE_KEY=private)
        r = c.get(_BUNDLES[0])
        self.assertEqual(r.status_code, 200)
        z = zipfile.ZipFile(io.BytesIO(r.content))
        manifest = self._manifest(r.content)
        files = {n: z.read(n) for n in z.namelist() if n != "integrity-manifest.json"}
        self.assertTrue(verify_signed_manifest(manifest, files, public_key=public)["ok"])
        # 번들을 만든 시점의 원장 끝이 서명된 매니페스트 안에 있다(그 뒤 원장 꼬리를 잘라 내면 번들과 어긋난다)
        head = manifest["meta"]["audit_chain_head"]
        self.assertGreaterEqual(head["seq"], 1)
        self.assertEqual(len(head["hash"]), 64)
        # 원장: 번들 해시 · 서명 방식 · 키
        detail = self._ledger(c, "EVIDENCE_BUNDLE_ZIP")[0]["detail"]
        self.assertIn(f"sha256={manifest['bundle_hash']}", detail)
        self.assertIn(f"signed=ed25519 key={manifest['key_id']}", detail)
        self.assertEqual(r.headers["x-mori-bundle-hash"], manifest["bundle_hash"])

    def test_other_bundles_record_their_hash_through_the_export_row(self) -> None:
        c = self._client(MORI_DEMO_MODE="false", MORI_BIND_ADDR="127.0.0.1", MORI_EVIDENCE_SIGNING_KEY="hmac-key")
        r = c.get(_BUNDLES[1])
        self.assertEqual(r.status_code, 200)
        manifest = self._manifest(r.content)
        rows = [e for e in self._ledger(c, "EXPORT") if _BUNDLES[1] in e["detail"]]
        self.assertEqual(len(rows), 1)
        self.assertIn(f"sha256={manifest['bundle_hash']} signed=yes key=", rows[0]["detail"])


if __name__ == "__main__":
    unittest.main()
