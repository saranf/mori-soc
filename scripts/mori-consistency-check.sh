#!/usr/bin/env bash
# ============================================================================
# MORI SOC — 화면 간 숫자 일치 점검 (읽기 전용)
#
# 사용법:
#   ./scripts/mori-consistency-check.sh                 # .env 의 포트·관리자 계정으로 점검
#   ./scripts/mori-consistency-check.sh --only I1,I3    # 일부 불변식만
#   MORI_BASE_URL=https://mori.example.com ./scripts/mori-consistency-check.sh
#
# 동작:
#   실행 중인 인스턴스에 로그인(POST /auth/login 한 번)한 뒤 GET 만으로 화면 응답을 받아
#   docs/METRICS_MAP.md §3 의 불변식(I1~I15 · D-05)을 검사한다. 아무것도 바꾸지 않는다.
#   검사 본체: src/mori_soc/services/metric_invariants.py (테스트가 쓰는 것과 같은 함수, 표준 라이브러리만)
#
# 출력 · 종료 코드 (cron 에 그대로 걸 수 있다):
#   0  "OK 17 invariants consistent (...)" 한 줄
#   1  위반마다 한 줄 — "VIOLATION <id>: <무엇이 다른가>: <값> != <값>"
#   2  "ERROR ..." — 접속·로그인 실패(점검을 못 했다)
#
# 환경변수 (옵션, .env 에서 자동 로드):
#   MORI_BASE_URL           점검할 주소 (기본: http://localhost:${MORI_API_PORT:-18000})
#   MORI_CHECK_USER         admin 또는 security 계정 (기본: MORI_AUTH_ENABLED 가 켜져 있으면 MORI_ADMIN_USER)
#   MORI_CHECK_PASSWORD     그 계정 비밀번호 (기본: MORI_ADMIN_PASSWORD)
#   PYTHON                  파이썬 실행 파일 (기본: python3, 3.9 이상)
# ============================================================================
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

case "${1:-}" in -h|--help) sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit 0;; esac

# .env 로드 (있으면) — 이미 내보낸 MORI_BASE_URL · MORI_CHECK_* 는 .env 보다 우선한다
_URL="${MORI_BASE_URL:-}"; _USER="${MORI_CHECK_USER-__unset__}"; _PW="${MORI_CHECK_PASSWORD:-}"
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
mori_compose_env  # .env 를 다시 읽었으니 한 번 더 나눈다

case "$(printf '%s' "${MORI_AUTH_ENABLED:-}" | tr '[:upper:]' '[:lower:]')" in
  1|true|yes|on) DEFAULT_USER="${MORI_ADMIN_USER:-admin}";;
  *) DEFAULT_USER="";;   # 인증을 끈 인스턴스는 로그인 없이 읽는다
esac
[ "$_USER" = "__unset__" ] && _USER="${MORI_CHECK_USER:-$DEFAULT_USER}"

export MORI_BASE_URL="${_URL:-${MORI_BASE_URL:-http://localhost:${MORI_API_PORT:-18000}}}"
export MORI_CHECK_USER="$_USER"
export MORI_CHECK_PASSWORD="${_PW:-${MORI_CHECK_PASSWORD:-${MORI_ADMIN_PASSWORD:-}}}"

# 파일을 직접 실행한다 — 앱 의존성(fastapi 등)이 없는 호스트의 python3 로도 돈다
exec "${PYTHON:-python3}" "$PROJECT_ROOT/src/mori_soc/services/metric_invariants.py" "$@"
