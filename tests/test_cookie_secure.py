"""B2 회귀 — 세션 쿠키 Secure 와 HTTPS 경고가 같은 판정을 쓴다."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from mori_soc._env import https_ok
from mori_soc.api.routes.auth import _cookie_secure
from mori_soc.api.server import _https_ok

_KEYS = ("MORI_PUBLIC_URL", "MORI_COOKIE_SECURE", "MORI_BEHIND_TLS_PROXY")


class CookieSecureTests(unittest.TestCase):
    CASES = [
        ({}, False),
        ({"MORI_PUBLIC_URL": "https://mori.example.com"}, True),
        ({"MORI_PUBLIC_URL": "http://mori.example.com"}, False),
        ({"MORI_COOKIE_SECURE": "true"}, True),
        ({"MORI_BEHIND_TLS_PROXY": "true"}, True),     # 예전엔 쿠키만 False 였다
        ({"MORI_BEHIND_TLS_PROXY": "false"}, False),
    ]

    def test_cookie_and_https_warning_agree(self) -> None:
        for env, want in self.CASES:
            clean = {k: "" for k in _KEYS}
            clean.update(env)
            with self.subTest(env=env), mock.patch.dict(os.environ, clean):
                self.assertEqual(https_ok(), want)
                self.assertEqual(_cookie_secure(), want)
                self.assertEqual(_https_ok(), want)


if __name__ == "__main__":
    unittest.main()
