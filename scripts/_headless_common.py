"""헤드리스 점검 스크립트 공용 도우미 (#redesign-georu).

- dashboard_headless_check.py · console_headless_check.py: 렌더된 HTML 을 file:// 로 띄우므로 /static/js/* 를 인라인한다.
- ui_scenarios_check.py · capture_screens.py: 떠 있는 데모 주소 · 데모 계정(환경 변수).

스크립트는 `python scripts/<이름>.py` 로 돌리므로 scripts/ 가 sys.path 맨 앞에 있어 `import _headless_common` 이 된다.
"""
from __future__ import annotations

import os
import pathlib
import re
from collections.abc import Iterable

STATIC_JS = pathlib.Path(__file__).resolve().parent.parent / "src" / "mori_soc" / "api" / "static" / "js"

# 떠 있는 데모 — 계정은 데모 계정만 쓴다 (운영 계정 · 비밀번호를 넣지 말 것)
BASE = os.getenv("MORI_BASE_URL", "http://localhost:18000").rstrip("/")
USER = os.getenv("MORI_USER", "admin")
PASSWORD = os.getenv("MORI_PASSWORD", "1234")

# <script src="/static/js/<이름>.js"> — ?v=<해시> 캐시 무효화가 붙어도 찾는다
_SCRIPT_TAG = re.compile(r'<script src="/static/js/([\w.-]+)\.js(?:\?[^"]*)?"></script>')


def inline_static_js(html: str, names: Iterable[str] | None = None) -> str:
    """HTML 의 /static/js/<이름>.js 태그를 작업 트리 파일 내용으로 바꾼다 (file:// 로드용).

    names 를 안 주면 HTML 이 부르는 것 중 작업 트리에 있는 파일을 모두 넣는다 — 새 파일(overview.js 등)이 생겨도
    고칠 필요가 없다. 태그 자리에 그대로 넣으므로 템플릿의 순서(theme → ui-kit → 페이지 → shell)가 유지된다.
    """
    want = set(names) if names is not None else None

    def _sub(m: re.Match[str]) -> str:
        name = m.group(1)
        f = STATIC_JS / f"{name}.js"
        if (want is not None and name not in want) or not f.is_file():
            return m.group(0)
        return "<script>\n" + f.read_text(encoding="utf-8") + "\n</script>"

    return _SCRIPT_TAG.sub(_sub, html)


def is_net_error(msg: str) -> bool:
    """백엔드 없음 → fetch/네트워크성 console.error 는 예상된 것 (앱 JS 오류와 분리)."""
    m = msg.lower()
    return any(k in m for k in ("fetch", "failed to load", "net::", "load resource", "http"))
