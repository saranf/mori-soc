#!/usr/bin/env bash
# 로컬 품질 게이트(Docker 불필요) — scripts/check.sh 와 CI(test.yml)의 빠른 부분을 .venv 로 재현.
# 순서: ruff → 팔레트 재유입 → JS 문법 → mypy → 전체 unittest(memory).
set -euo pipefail
cd "$(dirname "$0")/../.."

echo "== [1/5] ruff (src tests — CI 와 동일) =="
.venv/bin/ruff check src tests

echo "== [2/5] 옛 토스 팔레트 재유입 =="
.venv/bin/python scripts/recolor_georu.py --check

echo "== [3/5] JS 문법 (static/js) =="
for f in src/mori_soc/api/static/js/*.js; do node --check "$f"; done
echo "  OK"

echo "== [4/5] mypy (pyproject 의 files 목록) =="
.venv/bin/mypy

echo "== [5/5] unittest (memory 백엔드) =="
"$(dirname "$0")/t.sh" 2>&1 | tail -3

echo ""
echo "ALL LOCAL CHECKS PASSED (Postgres E2E · trivy · headless 는 CI 에서)"
