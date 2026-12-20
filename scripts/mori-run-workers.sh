#!/usr/bin/env bash
# ============================================================================
# MORI SOC — Worker 실행/관리 스크립트
#
# 사용법:
#   ./scripts/mori-run-workers.sh              # 통합 워커 시작
#   ./scripts/mori-run-workers.sh status       # 워커 상태 확인
#   ./scripts/mori-run-workers.sh restart      # 워커 재시작
#   ./scripts/mori-run-workers.sh logs         # 워커 로그 확인
#   ./scripts/mori-run-workers.sh cycle        # 수동 1회 수집 사이클 실행
# ============================================================================
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

ACTION="${1:-start}"

case "$ACTION" in
  start)
    echo "🔄 Starting MORI unified worker..."
    docker compose up -d mori-worker
    echo "   ✅ Worker started"
    echo "   📋 Logs: docker compose logs -f mori-worker"
    echo ""
    echo "   Enabled pollers (from .env):"
    grep -E '^MORI_ENABLE_' .env 2>/dev/null | while IFS='=' read -r key val; do
      icon="❌"
      [ "$val" = "true" ] && icon="✅"
      poller="${key#MORI_ENABLE_}"
      echo "     $icon $poller"
    done || echo "     (check .env for MORI_ENABLE_* settings)"
    ;;

  status)
    echo "📊 Worker status:"
    docker compose ps mori-worker 2>/dev/null || echo "   Worker is not running"
    echo ""
    echo "🔍 API readiness (/health/ready — 공개 엔드포인트):"
    MORI_PORT="${MORI_API_PORT:-18000}"
    curl -fsS "http://localhost:${MORI_PORT}/health/ready" 2>/dev/null && echo "" || echo "   ❌ API not ready (docker compose logs mori-api)"
    echo ""
    # 소스별 수집 현황은 로그인 세션이 필요한 화면(/ui) 정보 — 여기선 워커 로그의 최근 사이클로 대신한다.
    echo "📋 Recent worker cycles:"
    docker compose logs --tail=20 mori-worker 2>/dev/null || echo "   (no worker logs)"
    ;;

  restart)
    echo "🔄 Restarting worker..."
    docker compose restart mori-worker
    echo "   ✅ Worker restarted"
    ;;

  logs)
    echo "📋 Worker logs (Ctrl+C to exit):"
    docker compose logs -f --tail=100 mori-worker
    ;;

  cycle)
    echo "⚡ Running one-shot collection cycle..."
    # 워커가 떠 있으면 리더 락을 쥐고 있어 별도 1회 실행은 standby 로 끝난다 — 재시작하면 첫 사이클이 즉시 돈다.
    if docker compose ps --status running --services 2>/dev/null | grep -qx mori-worker; then
      docker compose restart mori-worker
      echo "   ✅ Worker restarted — first cycle runs immediately (docker compose logs -f mori-worker)"
    else
      docker compose run --rm -e MORI_WORKER_RUN_ONCE=true mori-worker
    fi
    ;;

  stop)
    echo "⏹ Stopping worker..."
    docker compose stop mori-worker
    echo "   ✅ Worker stopped"
    ;;

  *)
    echo "Usage: $0 {start|status|restart|logs|cycle|stop}"
    exit 1
    ;;
esac

