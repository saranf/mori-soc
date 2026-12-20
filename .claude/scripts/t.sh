#!/usr/bin/env bash
# 로컬 테스트 러너(Docker 불필요) — memory 백엔드로 unittest 를 돌린다.
#   .claude/scripts/t.sh                       # 전체 스위트 (~20초)
#   .claude/scripts/t.sh tests.test_reports    # 모듈 지정 (여러 개 가능)
# Postgres 테스트는 MORI_DATABASE_URL 이 없으면 스스로 skip 한다(CI 에서 최종 확인).
set -euo pipefail
cd "$(dirname "$0")/../.."

export PYTHONPATH="src:."
export MORI_QUERY_BACKEND="${MORI_QUERY_BACKEND:-memory}"
export MORI_ADMIN_PASSWORD="${MORI_ADMIN_PASSWORD:-1234}"
export MORI_DEMO_MODE="${MORI_DEMO_MODE:-true}"

if [ "$#" -eq 0 ]; then
  exec .venv/bin/python -m unittest discover -s tests -p "test_*.py"
fi
exec .venv/bin/python -m unittest "$@"
