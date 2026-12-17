#!/bin/sh
# Grafana 시작 전에 대시보드 템플릿(config/grafana/dashboards/*.json)의 @@…@@ 자리표시를
# 배포 환경의 실제 주소로 채워 provisioning 경로에 쓴다. 그다음 원래 엔트리포인트(/run.sh)로 넘긴다.
#   @@MORI_UI_URL@@  ← MORI_UI_URL           @@ZABBIX_URL@@ ← MORI_GRAFANA_LINK_ZABBIX
#   @@FLEET_URL@@    ← MORI_GRAFANA_LINK_FLEET  @@WAZUH_URL@@ ← MORI_GRAFANA_LINK_WAZUH
set -eu
src=/etc/grafana/dashboard-templates
out=/var/lib/grafana/mori-dashboards
mkdir -p "$out"
rm -f "$out"/*.json
esc() { printf '%s' "$1" | sed 's/[&#\\]/\\&/g'; }
for f in "$src"/*.json; do
  [ -e "$f" ] || continue
  sed -e "s#@@MORI_UI_URL@@#$(esc "${MORI_UI_URL:-http://localhost:18000}")#g" \
      -e "s#@@ZABBIX_URL@@#$(esc "${MORI_GRAFANA_LINK_ZABBIX:-http://localhost:18081}")#g" \
      -e "s#@@FLEET_URL@@#$(esc "${MORI_GRAFANA_LINK_FLEET:-http://localhost:1337}")#g" \
      -e "s#@@WAZUH_URL@@#$(esc "${MORI_GRAFANA_LINK_WAZUH:-https://localhost:8443}")#g" \
      "$f" > "$out/$(basename "$f")"
done
exec /run.sh "$@"
