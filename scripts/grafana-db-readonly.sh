#!/usr/bin/env bash
# ============================================================================
# MORI SOC — Grafana 용 MORI DB 읽기 전용 계정(grafana_ro) 만들기/비밀번호 갱신 (여러 번 실행해도 안전)
#
# "MORI 운영 현황" 대시보드가 쓰는 테이블만 SELECT 권한을 준다. 세션은 항상 read-only.
# 비밀번호: 환경변수 GRAFANA_DB_RO_PASSWORD, 없으면 ./.env 의 같은 키. 영숫자 16자 이상.
#   사용:  ./scripts/grafana-db-readonly.sh
#   그다음: docker compose --profile observability up -d grafana   (데이터소스가 새 비밀번호를 읽도록)
# 비밀번호는 표준입력으로 psql 에 넘겨 명령줄·프로세스 목록에 남기지 않는다.
# ============================================================================
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
cd "$(dirname "$0")/.."
PW="${GRAFANA_DB_RO_PASSWORD:-}"
if [ -z "$PW" ] && [ -r .env ]; then PW="$(grep -E '^GRAFANA_DB_RO_PASSWORD=' .env | tail -1 | cut -d= -f2-)"; fi
[[ "$PW" =~ ^[A-Za-z0-9]{16,}$ ]] || { echo "❌ GRAFANA_DB_RO_PASSWORD 가 없거나 형식이 다름 (영숫자 16자 이상)" >&2; exit 1; }
CONTAINER="${MORI_SOCDB_CONTAINER:-$(docker ps -q --filter label=com.docker.compose.service=soc-postgres | head -1)}"
[ -n "$CONTAINER" ] || { echo "❌ soc-postgres 컨테이너를 찾지 못함 (MORI_SOCDB_CONTAINER 지정)" >&2; exit 1; }

{ printf "\\\\set pw '%s'\n" "$PW"; cat <<'SQL'; } | docker exec -i "$CONTAINER" sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -q'
SELECT 'CREATE ROLE grafana_ro LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grafana_ro') \gexec
ALTER ROLE grafana_ro WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'pw';
ALTER ROLE grafana_ro SET default_transaction_read_only = on;
ALTER ROLE grafana_ro SET statement_timeout = '15s';
SELECT format('GRANT CONNECT ON DATABASE %I TO grafana_ro', current_database()) \gexec
GRANT USAGE ON SCHEMA public TO grafana_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM grafana_ro;
GRANT SELECT ON hosts, alerts, vulnerabilities, source_syncs, ui_incidents, ui_triage_state, directory_accounts TO grafana_ro;
SQL
echo "✅ grafana_ro 준비 완료 (SELECT: hosts, alerts, vulnerabilities, source_syncs, ui_incidents, ui_triage_state, directory_accounts)"
