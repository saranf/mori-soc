#!/usr/bin/env bash
# 커밋/푸시 전 빠른 품질 게이트(R2) — CI 반복 실패(ruff·팔레트·JS 붕괴) 재발 방지.
#
# 전체 postgres 스위트·trivy·headless 는 CI 가 담당하고, 여기선 "빠르고 자주 깨지던" 것만
# 로컬에서 선제 차단한다: ruff(import 정렬 등) · JS 문법 · georu 팔레트 · 핵심 순수 테스트.
# 실행: bash scripts/check.sh   (또는 make check)
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
cd "$(dirname "$0")/.."

echo "== [1/3] ruff (lint · import 정렬) + 토스 hex 재유입 =="
# recolor_georu.py --check: 옛 토스 팔레트 hex · rgba 가 다시 들어오면 1 (표준 라이브러리만 — 같은 컨테이너에서)
docker run --rm -v "$PWD:/w" -w /w python:3.12-slim sh -c \
  "pip install -q ruff && ruff check src tests scripts && python scripts/recolor_georu.py --check"

echo "== [2/3] JS 문법 (static/js/*.js — console · dashboard · overview · ui-kit · shell · theme) =="
docker run --rm -v "$PWD/src/mori_soc/api/static/js:/js:ro" node:20-alpine \
  sh -c 'set -e; for f in /js/*.js; do node --check "$f"; echo "  $(basename "$f") OK"; done'

echo "== [3/3] 팔레트(6색) + 핵심 순수 테스트 (memory) =="
docker compose run --rm --no-deps -v "$PWD/src:/app/src" -v "$PWD/tests:/app/tests" \
  -e PYTHONPATH=/app/src:/app -e MORI_QUERY_BACKEND=memory -e MORI_ADMIN_PASSWORD=1234 -e MORI_DEMO_MODE=true \
  mori-api python -m unittest \
    tests.test_georu_palette tests.test_onboarding tests.test_secure_boot \
    tests.test_session_store tests.test_query_cache 2>&1 | tail -3

echo ""
echo "ALL CHECKS PASSED — 푸시해도 CI ruff/팔레트에서 안 막힙니다."
echo "(전체 postgres 스위트·trivy·headless 는 CI 에서 최종 확인)"
