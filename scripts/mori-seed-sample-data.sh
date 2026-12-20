#!/usr/bin/env bash
# ============================================================================
# MORI SOC — 샘플 데이터 시딩
#
# 사용법:
#   ./scripts/mori-seed-sample-data.sh
#
# soc-postgres 컨테이너에 직접 SQL을 실행하여 데모용 샘플 데이터를 삽입합니다.
# ============================================================================
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

# Load .env for DB credentials
if [ -f .env ]; then
  set -a; source .env; set +a
fi
mori_compose_env  # .env 를 다시 읽었으니 한 번 더 나눈다
DB_NAME="${MORI_DB_NAME:-mori_soc}"
DB_USER="${MORI_DB_USER:-mori}"

run_sql() {
  docker compose exec -T soc-postgres psql -U "$DB_USER" -d "$DB_NAME" -q -v ON_ERROR_STOP=1 <<< "$1"
}

run_sql_file() {
  docker compose exec -T soc-postgres psql -U "$DB_USER" -d "$DB_NAME" -q < "$1"
}

run_sql_lenient() {
  docker compose exec -T soc-postgres psql -U "$DB_USER" -d "$DB_NAME" -q <<< "$1"
}

echo "🌱 Seeding sample data into $DB_NAME..."

# ── 0) Apply schema migrations (idempotent) ──────────────────────────────────
echo "   🔧 Applying schema migrations..."
if [ -f "$PROJECT_ROOT/schema/001_phase1_initial.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/001_phase1_initial.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/002_phase2_compliance_identity.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/002_phase2_compliance_identity.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/003_phase2_ui_operational_state.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/003_phase2_ui_operational_state.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/004_risk_register.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/004_risk_register.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/005_alert_resolved.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/005_alert_resolved.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/006_evidence_events.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/006_evidence_events.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/007_controls.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/007_controls.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/008_settings.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/008_settings.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/009_control_status.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/009_control_status.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/010_accounts.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/010_accounts.sql" >/dev/null 2>&1 || true
fi
if [ -f "$PROJECT_ROOT/schema/011_catalog_edits.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/011_catalog_edits.sql" >/dev/null 2>&1 || true
fi
# 012+ 는 mori-api 부팅 시 자동 적용된다. LDAP 수집 상태 행(아래 11)에 필요한 029 만 여기서도 보장.
if [ -f "$PROJECT_ROOT/schema/029_ldap_source_sync.sql" ]; then
  run_sql_file "$PROJECT_ROOT/schema/029_ldap_source_sync.sql" >/dev/null 2>&1 || true
fi

# Fix legacy CHECK constraints (older DBs missing 'trivy' in source whitelists)
run_sql_lenient "
ALTER TABLE host_aliases DROP CONSTRAINT IF EXISTS host_aliases_source_check;
ALTER TABLE host_aliases ADD CONSTRAINT host_aliases_source_check
  CHECK (source IN ('fleet', 'wazuh', 'zabbix', 'host_log', 'trivy'));
ALTER TABLE vulnerabilities DROP CONSTRAINT IF EXISTS vulnerabilities_source_check;
ALTER TABLE vulnerabilities ADD CONSTRAINT vulnerabilities_source_check
  CHECK (source IN ('fleet', 'trivy'));
" >/dev/null 2>&1 || true

# ── 1) Hosts ─────────────────────────────────────────────────────────────────
echo "   📦 Hosts..."
run_sql "
INSERT INTO hosts (host_id, hostname, platform, primary_ip, status, risk_score, first_seen_at, last_seen_at) VALUES
  ('h-web-01', 'web-server-01', 'linux', '10.10.1.10', 'online', 35, now() - interval '90 days', now() - interval '5 minutes'),
  ('h-web-02', 'web-server-02', 'linux', '10.10.1.11', 'online', 20, now() - interval '60 days', now() - interval '3 minutes'),
  ('h-db-01',  'db-primary',    'linux', '10.10.2.10', 'online', 72, now() - interval '120 days', now() - interval '1 minute'),
  ('h-db-02',  'db-replica',    'linux', '10.10.2.11', 'online', 15, now() - interval '100 days', now() - interval '2 minutes'),
  ('h-app-01', 'app-server-01', 'linux', '10.10.3.10', 'online', 45, now() - interval '80 days', now() - interval '10 minutes'),
  ('h-pc-01',  'dev-macbook-01','darwin', '10.10.10.50','online', 60, now() - interval '30 days', now() - interval '15 minutes'),
  ('h-pc-02',  'dev-macbook-02','darwin', '10.10.10.51','online', 10, now() - interval '25 days', now() - interval '8 minutes'),
  ('h-pc-03',  'ops-win-01',   'windows','10.10.10.60','offline', 85, now() - interval '45 days', now() - interval '3 days'),
  ('h-fw-01',  'firewall-main','linux',  '10.10.0.1',  'online',  5, now() - interval '200 days', now() - interval '1 minute'),
  ('h-vpn-01', 'vpn-gateway',  'linux',  '10.10.0.5',  'online', 25, now() - interval '150 days', now() - interval '4 minutes')
ON CONFLICT (host_id) DO NOTHING;
"

# ── 2) Host Aliases ──────────────────────────────────────────────────────────
echo "   🔗 Host Aliases..."
run_sql "
INSERT INTO host_aliases (alias_id, host_id, source, alias_type, alias_value) VALUES
  ('a-z-01','h-web-01','zabbix','hostid','10201'), ('a-z-02','h-web-02','zabbix','hostid','10202'),
  ('a-z-03','h-db-01', 'zabbix','hostid','10203'), ('a-z-04','h-db-02', 'zabbix','hostid','10204'),
  ('a-z-05','h-app-01','zabbix','hostid','10205'), ('a-z-06','h-fw-01', 'zabbix','hostid','10206'),
  ('a-z-07','h-vpn-01','zabbix','hostid','10207'),
  ('a-f-01','h-pc-01', 'fleet','uuid','fleet-mac-01'), ('a-f-02','h-pc-02','fleet','uuid','fleet-mac-02'),
  ('a-f-03','h-pc-03', 'fleet','uuid','fleet-win-01'),
  ('a-t-01','h-web-01','trivy','hostname','web-server-01'), ('a-t-02','h-app-01','trivy','hostname','app-server-01'),
  ('a-t-03','h-pc-01', 'trivy','hostname','dev-macbook-01')
ON CONFLICT DO NOTHING;
"

# ── 3) Alerts ────────────────────────────────────────────────────────────────
echo "   🚨 Alerts..."
run_sql "
INSERT INTO alerts (alert_id, source, host_id, severity, message, rule_name, observed_at) VALUES
  ('al-01','wazuh','h-web-01','high','SSH brute force detected','sshd_auth_failed',now()-interval '2 hours'),
  ('al-02','wazuh','h-web-01','critical','Rootkit detected','rootkit_trojans',now()-interval '1 hour'),
  ('al-03','zabbix','h-db-01','high','Disk usage > 90%','disk_usage_high',now()-interval '30 minutes'),
  ('al-04','wazuh','h-pc-03','medium','Malware signature match','malware_detected',now()-interval '3 days'),
  ('al-05','zabbix','h-app-01','medium','CPU spike > 95%','cpu_high',now()-interval '45 minutes'),
  ('al-06','wazuh','h-pc-01','low','USB storage connected','usb_storage_connect',now()-interval '6 hours'),
  ('al-07','zabbix','h-fw-01','high','Unusual outbound traffic','net_anomaly',now()-interval '20 minutes'),
  ('al-08','wazuh','h-vpn-01','medium','Failed VPN auth attempts','vpn_auth_fail',now()-interval '4 hours')
ON CONFLICT (alert_id) DO NOTHING;
"
# 소스 해소 마감 시연 — 워커 공백 동안 Zabbix 에서 해결돼 다음 수집 때 resolved_at 으로 닫힌 알림.
# 분류 탭에서 '소스 해소' 배지로 보인다(원천 이벤트 id 가 있어야 자동 마감 대상).
run_sql "
INSERT INTO alerts (alert_id, source, host_id, severity, message, rule_name, observed_at, source_event_id, resolved_at) VALUES
  ('al-09','zabbix','h-web-02','high','Service nginx down','service_down',now()-interval '6 hours','30951',now()-interval '2 hours')
ON CONFLICT (alert_id) DO NOTHING;
"

# ── 4) Vulnerabilities ───────────────────────────────────────────────────────
echo "   🛡️ Vulnerabilities..."
run_sql "
INSERT INTO vulnerabilities (vuln_id, host_id, source, cve, severity, package_name, installed_version, fixed_version, detected_at) VALUES
  ('v-01','h-web-01','trivy','CVE-2024-6387','critical','openssh-server','8.9p1','9.3p2',now()-interval '5 days'),
  ('v-02','h-web-01','trivy','CVE-2024-2961','high','glibc','2.35','2.38',now()-interval '3 days'),
  ('v-03','h-app-01','trivy','CVE-2024-21626','critical','runc','1.1.10','1.1.12',now()-interval '7 days'),
  ('v-04','h-pc-01','fleet','CVE-2024-44308','high','WebKit','617.1.17','617.2.4',now()-interval '2 days'),
  ('v-05','h-db-01','trivy','CVE-2024-0985','high','postgresql','16.1','16.2',now()-interval '10 days'),
  ('v-06','h-web-02','trivy','CVE-2023-44487','medium','nginx','1.24.0','1.25.3',now()-interval '14 days'),
  ('v-07','h-pc-03','fleet','CVE-2024-30088','critical','windows-kernel','10.0.19041','10.0.19045',now()-interval '4 days'),
  ('v-08','h-vpn-01','trivy','CVE-2024-3661','medium','openvpn','2.6.6','2.6.9',now()-interval '8 days')
ON CONFLICT (vuln_id) DO NOTHING;
"
# 재스캔 마감 시연 — 다음 스캔에서 사라져(패치됨) resolved_at 으로 닫힌 취약점. 미해결 집계에서 빠지고,
# 보고서의 '해결' 수에 잡힌다. raw_payload 는 실제 수집기가 남기는 범위 키(Trivy: artifact_name·hostname,
# Fleet: host_id)와 같다 — 같은 호스트를 실제로 재스캔해도 같은 규칙으로 닫힌다.
run_sql "
INSERT INTO vulnerabilities (vuln_id, host_id, source, cve, severity, package_name, installed_version, fixed_version, detected_at, resolved_at, raw_payload) VALUES
  ('v-09','h-web-01','trivy','CVE-2024-45491','high','libexpat','2.5.0','2.6.3',now()-interval '20 days',now()-interval '1 day',
    '{\"artifact_name\":\"web-server-01\",\"hostname\":\"web-server-01\",\"PkgName\":\"libexpat\",\"VulnerabilityID\":\"CVE-2024-45491\"}'::jsonb),
  ('v-10','h-pc-02','fleet','CVE-2024-23222','high','WebKit','617.1.1','617.2.4',now()-interval '12 days',now()-interval '2 days',
    '{\"host_id\":\"fleet-mac-02\",\"hostname\":\"dev-macbook-02\"}'::jsonb)
ON CONFLICT (vuln_id) DO NOTHING;
"

# ── 5) Observations ──────────────────────────────────────────────────────────
echo "   📊 Observations..."
run_sql "
INSERT INTO host_observations (observation_id, source, host_id, observation_type, metric_name, metric_value, unit, observed_at) VALUES
  ('obs-01','zabbix','h-web-01','metric','cpu.util','42','%',now()-interval '5 minutes'),
  ('obs-02','zabbix','h-web-02','metric','cpu.util','28','%',now()-interval '5 minutes'),
  ('obs-03','zabbix','h-db-01','metric','disk.used_pct','91','%',now()-interval '5 minutes'),
  ('obs-04','zabbix','h-db-02','metric','mem.available','65','%',now()-interval '5 minutes'),
  ('obs-05','zabbix','h-app-01','metric','cpu.util','96','%',now()-interval '5 minutes'),
  ('obs-06','zabbix','h-fw-01','metric','net.out_bps','850000000','bps',now()-interval '5 minutes'),
  ('obs-07','fleet','h-pc-01','metric','disk.encrypted','1','bool',now()-interval '15 minutes'),
  ('obs-08','fleet','h-pc-02','metric','disk.encrypted','1','bool',now()-interval '8 minutes'),
  ('obs-09','fleet','h-pc-03','metric','disk.encrypted','0','bool',now()-interval '3 days')
ON CONFLICT (observation_id) DO NOTHING;
"

# ── 6) Control Check Results ─────────────────────────────────────────────────
echo "   ✅ Control Check Results..."
run_sql "
INSERT INTO control_check_results (check_id, control_id, entity_type, entity_id, status, checked_at, owner, note, remediation_due_at) VALUES
  ('cc-01','A.8.1','host','h-web-01','pass',now()-interval '1 day','보안팀','자산 등록 확인',NULL),
  ('cc-02','A.8.1','host','h-db-01','pass',now()-interval '1 day','보안팀','자산 등록 확인',NULL),
  ('cc-03','A.8.1','host','h-pc-03','fail',now()-interval '1 day','보안팀','오프라인 자산 미관리',now()+interval '7 days'),
  ('cc-04','A.8.8','host','h-web-01','fail',now()-interval '12 hours','보안팀','critical 취약점 미패치',now()+interval '3 days'),
  ('cc-05','A.8.8','host','h-app-01','warning',now()-interval '12 hours','보안팀','critical 취약점 존재',now()+interval '5 days'),
  ('cc-06','A.5.15','account','acct-admin','pass',now()-interval '2 days','IT팀','관리자 권한 적정',NULL),
  ('cc-07','A.5.15','account','acct-dev01','warning',now()-interval '2 days','IT팀','sudo 권한 검토 필요',now()+interval '14 days'),
  ('cc-08','A.8.15','host','h-db-01','pass',now()-interval '3 days','DBA팀','로그 수집 정상',NULL),
  ('cc-09','A.8.15','host','h-pc-03','fail',now()-interval '3 days','보안팀','3일간 로그 미수집',now()-interval '1 day'),
  ('cc-10','A.5.23','policy','policy-backup','pass',now()-interval '5 days','인프라팀','백업 정책 준수',NULL),
  ('cc-11','A.8.9','host','h-web-02','not_applicable',now()-interval '1 day','보안팀','해당 없음',NULL),
  ('cc-12','2.5.1','host','h-fw-01','pass',now()-interval '6 hours','네트워크팀','방화벽 정책 점검 완료',NULL),
  -- ── ISMS-P 인증기준(보호대책 2.x) 기반 통제 점검 ──────────────────────────
  ('isms-2.1.3','2.1.3','host','h-web-01','pass',now()-interval '1 day','보안팀','[2.1.3 정보자산의 식별] 자산 목록·중요도·담당자 등록',NULL),
  ('isms-2.1.3b','2.1.3','host','h-pc-03','fail',now()-interval '1 day','보안팀','[2.1.3 정보자산의 식별] 미등록/미분류 자산 존재',now()+interval '7 days'),
  ('isms-2.5.1','2.5.1','account','acct-ext01','fail',now()-interval '2 days','IT팀','[2.5.1 사용자 계정 관리] 외부인력 계정 미비활성',now()-interval '1 day'),
  ('isms-2.5.3','2.5.3','account','acct-admin','warning',now()-interval '2 days','IT팀','[2.5.3 사용자 인증] 관리자 MFA 미적용',now()+interval '14 days'),
  ('isms-2.5.4','2.5.4','account','acct-dev01','warning',now()-interval '2 days','IT팀','[2.5.4 비밀번호 관리] 변경주기(90일) 초과',now()+interval '10 days'),
  ('isms-2.6.1','2.6.1','host','h-fw-01','pass',now()-interval '6 hours','네트워크팀','[2.6.1 네트워크 접근] 접근통제 정책 적용',NULL),
  ('isms-2.6.7','2.6.7','host','h-vpn-01','pass',now()-interval '6 hours','네트워크팀','[2.6.7 인터넷 접속 통제] VPN 경유 접속',NULL),
  ('isms-2.7.1','2.7.1','host','h-db-01','warning',now()-interval '1 day','DBA팀','[2.7.1 암호정책 적용] 중요정보 컬럼 암호화 확인 필요',now()+interval '20 days'),
  ('isms-2.9.4','2.9.4','host','h-db-01','pass',now()-interval '3 days','DBA팀','[2.9.4 로그 및 접속기록 관리] 로그 수집·보존 정상',NULL),
  ('isms-2.9.4b','2.9.4','host','h-pc-03','fail',now()-interval '3 days','보안팀','[2.9.4 로그 및 접속기록 관리] 3일간 로그 미수집',now()-interval '1 day'),
  ('isms-2.10.8','2.10.8','host','h-web-01','fail',now()-interval '12 hours','보안팀','[2.10.8 패치관리] critical 취약점 미패치',now()+interval '3 days'),
  ('isms-2.10.8b','2.10.8','host','h-app-01','warning',now()-interval '12 hours','보안팀','[2.10.8 패치관리] high 취약점 조치 예정',now()+interval '5 days'),
  ('isms-2.11.3','2.11.3','host','h-web-02','pass',now()-interval '6 hours','보안팀','[2.11.3 이상행위 분석·모니터링] Wazuh 탐지 운영',NULL),
  ('isms-2.12.1','2.12.1','policy','policy-backup','pass',now()-interval '5 days','인프라팀','[2.12.1 재해·재난 대비] 백업 정책 준수',NULL)
ON CONFLICT (check_id) DO NOTHING;
"

# ── 7) Directory Accounts ────────────────────────────────────────────────────
echo "   👤 Directory Accounts..."
run_sql "
INSERT INTO directory_accounts (account_id, username, display_name, email, department, status, is_privileged, last_login_at) VALUES
  ('acct-admin','admin','시스템관리자','admin@mori.local','IT팀','active',true,now()-interval '1 hour'),
  ('acct-sec01','security01','보안담당자','sec01@mori.local','보안팀','active',true,now()-interval '3 hours'),
  ('acct-dev01','developer01','개발자1','dev01@mori.local','개발팀','active',false,now()-interval '2 hours'),
  ('acct-dev02','developer02','개발자2','dev02@mori.local','개발팀','active',false,now()-interval '5 hours'),
  ('acct-ops01','operator01','운영자1','ops01@mori.local','인프라팀','active',false,now()-interval '30 minutes'),
  ('acct-dba01','dba01','DBA','dba01@mori.local','DBA팀','active',true,now()-interval '4 hours'),
  ('acct-ext01','external01','외부인력','ext01@partner.com','외부','disabled',false,now()-interval '30 days')
ON CONFLICT (account_id) DO NOTHING;
"

# ── 8) Privilege Bindings ────────────────────────────────────────────────────
echo "   🔐 Privilege Bindings..."
run_sql "
INSERT INTO privilege_bindings (binding_id, account_id, privilege_type, target, granted_at, granted_by) VALUES
  ('pb-01','acct-admin','domain_admin','*',now()-interval '365 days','system'),
  ('pb-02','acct-sec01','sudo','h-web-01',now()-interval '90 days','acct-admin'),
  ('pb-03','acct-sec01','sudo','h-web-02',now()-interval '90 days','acct-admin'),
  ('pb-04','acct-dba01','db_admin','h-db-01',now()-interval '180 days','acct-admin'),
  ('pb-05','acct-dba01','db_admin','h-db-02',now()-interval '180 days','acct-admin'),
  ('pb-06','acct-dev01','sudo','h-app-01',now()-interval '60 days','acct-admin')
ON CONFLICT (binding_id) DO NOTHING;
"

# ── 9) Group Memberships ────────────────────────────────────────────────────
echo "   👥 Group Memberships..."
run_sql "
INSERT INTO group_memberships (membership_id, account_id, group_name, source, synced_at) VALUES
  ('gm-01','acct-admin','Domain Admins','ldap',now()),
  ('gm-02','acct-sec01','Security Team','ldap',now()),
  ('gm-03','acct-sec01','SOC Operators','ldap',now()),
  ('gm-04','acct-dev01','Developers','ldap',now()),
  ('gm-05','acct-dev02','Developers','ldap',now()),
  ('gm-06','acct-ops01','Operations','ldap',now()),
  ('gm-07','acct-dba01','DBA Group','ldap',now()),
  ('gm-08','acct-dba01','Domain Admins','ldap',now())
ON CONFLICT (membership_id) DO NOTHING;
"

# ── 10) Fleet Query Results (osquery) ────────────────────────────────────────
echo "   🔍 Fleet Query Results..."
run_sql "
INSERT INTO query_results (query_result_id, source, host_id, query_name, query_text, observed_at, result_json) VALUES
  ('qr-01','fleet','h-pc-01','installed_apps','SELECT name, version FROM apps;',now()-interval '20 minutes',
    '{\"rows\":[{\"name\":\"Slack\",\"version\":\"4.40.121\"},{\"name\":\"Chrome\",\"version\":\"131.0.6778\"}]}'::jsonb),
  ('qr-02','fleet','h-pc-02','installed_apps','SELECT name, version FROM apps;',now()-interval '12 minutes',
    '{\"rows\":[{\"name\":\"VS Code\",\"version\":\"1.95.3\"},{\"name\":\"Docker Desktop\",\"version\":\"4.36.0\"}]}'::jsonb),
  ('qr-03','fleet','h-pc-03','windows_security','SELECT * FROM windows_security_center;',now()-interval '3 days',
    '{\"rows\":[{\"firewall\":\"Good\",\"antivirus\":\"Snoozed\",\"autoupdate\":\"Off\"}]}'::jsonb),
  ('qr-04','fleet','h-pc-01','disk_encryption','SELECT name, encrypted FROM disk_encryption;',now()-interval '15 minutes',
    '{\"rows\":[{\"name\":\"/dev/disk1s1\",\"encrypted\":1}]}'::jsonb),
  ('qr-05','fleet','h-pc-02','disk_encryption','SELECT name, encrypted FROM disk_encryption;',now()-interval '8 minutes',
    '{\"rows\":[{\"name\":\"/dev/disk1s1\",\"encrypted\":1}]}'::jsonb),
  ('qr-06','fleet','h-pc-03','disk_encryption','SELECT name, encrypted FROM disk_encryption;',now()-interval '3 days',
    '{\"rows\":[{\"name\":\"C:\\\\\",\"encrypted\":0}]}'::jsonb),
  ('qr-07','fleet','h-pc-01','logged_in_users','SELECT user, host, time FROM logged_in_users;',now()-interval '5 minutes',
    '{\"rows\":[{\"user\":\"developer01\",\"host\":\"console\",\"time\":1714286400}]}'::jsonb),
  ('qr-08','fleet','h-pc-03','startup_items','SELECT name, path FROM startup_items;',now()-interval '3 days',
    '{\"rows\":[{\"name\":\"OneDrive\",\"path\":\"C:\\\\Program Files\\\\Microsoft OneDrive\"},{\"name\":\"Unknown.exe\",\"path\":\"C:\\\\Users\\\\Public\\\\unknown.exe\"}]}'::jsonb)
ON CONFLICT (query_result_id) DO NOTHING;
"

# ── 11) Source Syncs ─────────────────────────────────────────────────────────
# 데모용으로 4가지 상태(healthy / stale / error / running)를 모두 노출 — Collector Lag 카드 시연
#   zabbix: success + 최근 (healthy, SLA 5분 이내)
#   wazuh : success + SLA(10분) 초과 → 🟡 STALE
#   trivy : error → 🔴 (last_error_at + message 표시)
#   fleet : running → ⏳ (현재 수집 중)
echo "   🔄 Source Syncs..."
run_sql "
INSERT INTO source_syncs
  (source, status, last_sync_at, last_success_at, last_error_at, message,
   records_collected, envelopes_normalized, entities_saved) VALUES
  ('zabbix','success',  now()-interval '1 minute',  now()-interval '1 minute',  NULL,
   NULL, 47, 47, 94),
  ('wazuh', 'success',  now()-interval '18 minutes',now()-interval '18 minutes',NULL,
   NULL, 31, 31, 39),
  ('trivy', 'error',    now()-interval '2 hours',   now()-interval '8 hours',
   now()-interval '2 hours',
   'image scan timeout (registry unreachable)',  6,  6,  6),
  ('fleet', 'running',  now(),                      now()-interval '4 minutes', NULL,
   NULL, 23, 23, 46)
ON CONFLICT (source) DO UPDATE SET
  status=EXCLUDED.status, last_sync_at=EXCLUDED.last_sync_at,
  last_success_at=EXCLUDED.last_success_at, last_error_at=EXCLUDED.last_error_at,
  message=EXCLUDED.message, records_collected=EXCLUDED.records_collected,
  envelopes_normalized=EXCLUDED.envelopes_normalized, entities_saved=EXCLUDED.entities_saved;
"
# LDAP 계정 동기화 — 이제 Postgres 에 저장되고 수집 상태에도 뜬다(029 미적용 DB 면 조용히 건너뜀).
run_sql_lenient "
INSERT INTO source_syncs
  (source, status, last_sync_at, last_success_at, last_error_at, message,
   records_collected, envelopes_normalized, entities_saved) VALUES
  ('ldap','success', now()-interval '3 minutes', now()-interval '3 minutes', NULL, NULL, 7, 7, 22)
ON CONFLICT (source) DO UPDATE SET
  status=EXCLUDED.status, last_sync_at=EXCLUDED.last_sync_at, last_success_at=EXCLUDED.last_success_at,
  records_collected=EXCLUDED.records_collected, envelopes_normalized=EXCLUDED.envelopes_normalized,
  entities_saved=EXCLUDED.entities_saved;
" >/dev/null 2>&1 || true

echo ""
echo "   ✅ Sample data seeded successfully!"
echo "   📊 10 hosts, 9 alerts (1 source-resolved), 10 vulnerabilities (2 closed by rescan), 9 observations, 8 fleet queries, 12 control checks, 7 accounts, 5 source syncs (+ldap)"

