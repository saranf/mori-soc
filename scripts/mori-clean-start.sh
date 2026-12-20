#!/usr/bin/env bash
# ============================================================================
# MORI SOC — 깨끗한 시작 (데모 데이터를 비우고 운영으로 넘어갈 때)
#
# 사용법:
#   ./scripts/mori-clean-start.sh            # 무엇을 할지 보여 주고 확인을 받는다
#   ./scripts/mori-clean-start.sh --yes      # 확인 없이(자동화용)
#
# 하는 일:
#   1) 지금 DB 를 backups/ 에 백업한다(mori-backup.sh). 백업이 실패하면 멈춘다.
#   2) MORI DB(mori_soc)를 비우고 새로 만든다 — 데모로 넣은 호스트 · 경보 · 취약점 · 분류 · 증적 · 감사 원장이 모두 사라진다.
#   3) mori-api · mori-worker 를 다시 띄운다(스키마는 부팅 때 스스로 적용된다).
#
# 하지 않는 일: .env 를 고치지 않는다. Zabbix · Fleet · Wazuh · Grafana · LDAP 의 데이터는 건드리지 않는다.
#
# 데모 행만 골라 지우지 않는 이유: 데모 데이터에는 "데모"라는 표시가 없어서, 골라 지우다가 실제 데이터를 지울 수 있다.
# 운영을 시작하기 전에 통째로 비우는 것이 안전하다. 이미 운영 데이터가 쌓였다면 이 스크립트를 쓰지 말 것.
# ============================================================================
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

[ -f .env ] && { set -a; . ./.env; set +a; }
mori_compose_env  # .env 를 다시 읽었으니 한 번 더 나눈다
DB_NAME="${MORI_DB_NAME:-mori_soc}"
DB_USER="${MORI_DB_USER:-mori}"
SERVICE="${COMPOSE_SERVICE:-soc-postgres}"

echo "🧹 MORI SOC — 깨끗한 시작"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "   DB '${DB_NAME}' 의 모든 MORI 데이터를 지웁니다(백업을 먼저 만듭니다)."
echo "   호스트 · 경보 · 취약점 · 분류 · 증적 기록 · 감사 원장이 사라집니다."
echo ""

_lc() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
case "$(_lc "${MORI_DEMO_MODE:-}")" in
  true|1|yes|on) echo "   ⚠️  .env 가 아직 데모 모드입니다 — 비운 뒤에도 데모 계정(1234)이 다시 생깁니다."
                 echo "       운영으로 넘어가려면 먼저 ./scripts/mori-init-env.sh 로 운영용 .env 를 만드세요." ;;
esac
case "$(_lc "${MORI_DEMO_SEED:-}")" in
  1|true|yes|on) echo "   ⚠️  MORI_DEMO_SEED 가 켜져 있습니다 — 다시 띄우면 데모 분류 · 담당자가 또 들어옵니다(.env 에서 0 으로)." ;;
esac

if [ "${1:-}" != "--yes" ]; then
  printf "   계속하려면 DB 이름(%s)을 그대로 입력하세요: " "$DB_NAME"
  read -r answer
  [ "$answer" = "$DB_NAME" ] || { echo "   취소했습니다."; exit 1; }
fi

echo ""
echo "1) 백업"
"$SCRIPT_DIR/mori-backup.sh"

echo ""
echo "2) DB 비우기"
docker compose stop mori-api mori-worker >/dev/null 2>&1 || true
docker compose exec -T "$SERVICE" psql -U "$DB_USER" -d postgres -v ON_ERROR_STOP=1 -q <<SQL
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${DB_NAME}' AND pid <> pg_backend_pid();
DROP DATABASE IF EXISTS "${DB_NAME}";
CREATE DATABASE "${DB_NAME}" OWNER "${DB_USER}";
SQL
echo "   ✅ ${DB_NAME} 를 새로 만들었습니다."

echo ""
echo "3) 다시 띄우기"
docker compose up -d mori-api mori-worker
echo ""
echo "✅ 끝. 백업은 backups/ 에 있습니다 — 되돌리려면 ./scripts/mori-restore.sh backups/<파일>"
echo "   이제 관리자 계정으로 로그인해 커넥터를 연결하세요(관리 콘솔 › 현황)."
