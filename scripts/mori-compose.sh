#!/usr/bin/env bash
# docker compose 대신 쓰는 실행 스크립트 — 인자는 그대로 docker compose 에 넘긴다.
#   ./scripts/mori-compose.sh up -d --build --remove-orphans
#   ./scripts/mori-compose.sh ps
# 넘기기 전에 .env 의 옛 형식 값을 지금 compose 에 맞게 고쳐 export 한다(scripts/lib/compose-env.sh).
# 배포 스크립트(Jenkins · GitHub Actions)는 이것을 부르게 해 두면, 비슷한 호환 처리를 저장소에서 계속 고칠 수 있다.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# shellcheck source=lib/compose-env.sh
. scripts/lib/compose-env.sh
mori_compose_env
exec docker compose "$@"
