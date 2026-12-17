#!/usr/bin/env bash
# ============================================================================
# MORI SOC — Grafana 용 LDAP 서비스 그룹 만들기 (여러 번 실행해도 안전)
#
# config/grafana/ldap.toml 이 역할을 정하는 그룹(groupOfNames)을 번들 OpenLDAP 에 만든다.
#   cn=grafana-admins / cn=grafana-editors / cn=grafana-viewers  (ou=groups,<도메인>)
# groupOfNames 는 member 가 하나 이상이어야 해서, Zabbix 서비스 그룹과 같이 바인드 계정
# (cn=admin,<도메인>)을 자리표시 멤버로 넣는다. 실제 사용자는 MORI 어드민 콘솔
# (LDAP 사용자 → 그룹) 에서 넣고 뺀다.
#
# 사용:  ./scripts/ldap-grafana-groups.sh            # 번들 openldap 컨테이너 자동 감지
#        MORI_LDAP_CONTAINER=mori-openldap-1 ./scripts/ldap-grafana-groups.sh
# 비밀번호는 컨테이너 안의 LDAP_ADMIN_PASSWORD 를 쓰므로 호스트 명령줄에 나오지 않는다.
# ============================================================================
set -euo pipefail

CONTAINER="${MORI_LDAP_CONTAINER:-$(docker ps -q --filter label=com.docker.compose.service=openldap | head -1)}"
[ -n "$CONTAINER" ] || { echo "❌ openldap 컨테이너를 찾지 못함 (identity 프로필이 떠 있는지 확인, 또는 MORI_LDAP_CONTAINER 지정)" >&2; exit 1; }

docker exec -i "$CONTAINER" sh -s <<'IN'
set -eu
BASE="dc=$(echo "$LDAP_DOMAIN" | sed 's/\./,dc=/g')"
ADMIN="cn=admin,$BASE"
GROUPS_OU="ou=groups,$BASE"
q() { ldapsearch -x -LLL -H ldap://localhost -D "$ADMIN" -w "$LDAP_ADMIN_PASSWORD" -b "$1" -s base dn 2>/dev/null | grep -q '^dn:'; }
add() { ldapadd -x -H ldap://localhost -D "$ADMIN" -w "$LDAP_ADMIN_PASSWORD" >/dev/null; }

if ! q "$GROUPS_OU"; then
  printf 'dn: %s\nobjectClass: organizationalUnit\nou: groups\n' "$GROUPS_OU" | add
  echo "✅ 생성: $GROUPS_OU"
fi
for g in grafana-admins:"Grafana Admin (+서버 관리자)" grafana-editors:"Grafana Editor" grafana-viewers:"Grafana Viewer"; do
  cn="${g%%:*}"; desc="${g#*:}"; dn="cn=$cn,$GROUPS_OU"
  if q "$dn"; then echo "= 이미 있음: $dn"; continue; fi
  printf 'dn: %s\nobjectClass: groupOfNames\ncn: %s\ndescription: %s\nmember: %s\n' "$dn" "$cn" "$desc" "$ADMIN" | add
  echo "✅ 생성: $dn"
done
IN
