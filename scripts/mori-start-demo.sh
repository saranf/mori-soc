#!/usr/bin/env bash
# ============================================================================
# MORI SOC — 원커맨드 데모 실행
#
# 사용법:
#   ./scripts/mori-start-demo.sh
#
# .env 파일이 없으면 .env.example 을 복사하여 자동 생성합니다.
# 핵심 서비스(DB, API, Worker)만 기동하고, 샘플 데이터를 시딩합니다.
# ============================================================================
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

echo "🚀 MORI SOC Demo Start"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# 1) .env 확인
#    .env.example 은 운영용(운영 모드 · placeholder 비밀번호)이라 그대로는 데모가 뜨지 않는다 —
#    데모 값(데모 모드 · 샘플 시드 · admin/1234)으로 바꿔 넣는다. 이미 있는 .env 는 건드리지 않는다.
set_env() {  # $1=이름 $2=값 — .env 의 그 줄을 바꾸고, 없으면 덧붙인다
  if grep -q "^$1=" .env; then
    python3 - "$1" "$2" <<'PY'
import re, sys
name, value = sys.argv[1], sys.argv[2]
text = open(".env", encoding="utf-8").read()
open(".env", "w", encoding="utf-8").write(re.sub(rf"(?m)^{re.escape(name)}=.*$", lambda _m: f"{name}={value}", text))
PY
  else
    printf '%s=%s\n' "$1" "$2" >> .env
  fi
}
if [ ! -f .env ]; then
  echo "📄 .env not found — creating a DEMO .env from .env.example"
  cp .env.example .env
  set_env MORI_DEMO_MODE true
  set_env MORI_DEMO_SEED 1
  set_env MORI_ADMIN_PASSWORD 1234
  set_env GRAFANA_ADMIN_PASSWORD 1234
  echo "   ✅ demo .env created — 데모 전용(admin/1234 · 이 컴퓨터에서만 접속). 운영은 ./scripts/mori-init-env.sh 로 새로 만드세요."
else
  _mode="$(grep -E '^MORI_DEMO_MODE=' .env | tail -1 | cut -d= -f2 | tr '[:upper:]' '[:lower:]' || true)"
  case "$_mode" in
    true|1|yes|on) ;;
    *) echo "   ⚠️  기존 .env 는 데모 모드가 아닙니다(MORI_DEMO_MODE=${_mode:-미설정 → 운영}). 데모 계정 · 샘플 시연 일부는 건너뜁니다."
       echo "       데모로 보려면 .env 를 치우고 다시 실행하세요. 운영 데이터가 있는 곳에서는 실행하지 마세요." ;;
  esac
fi

# 2) Build & start core services
echo ""
echo "🔧 Building & starting core services..."
docker compose up -d --build soc-postgres openldap mori-api

echo ""
echo "⏳ Waiting for mori-api to be healthy..."
for i in $(seq 1 30); do
  if docker compose exec -T mori-api python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" 2>/dev/null; then
    echo "   ✅ mori-api is healthy"
    break
  fi
  if [ "$i" -eq 30 ]; then
    echo "   ❌ mori-api failed to become healthy after 30 attempts"
    echo "   Check logs: docker compose logs mori-api"
    exit 1
  fi
  sleep 2
done

# 4) Seed sample data
echo ""
echo "🌱 Seeding sample data..."
bash "$SCRIPT_DIR/mori-seed-sample-data.sh"

# 4-1~4-3) 시연 데이터(사고·분류·위험결정) — 인증이 켜진 상태 그대로 정식 로그인해서 넣는다.
#   토큰은 응답 헤더에서 직접 꺼내 Cookie 헤더로 보낸다: MORI_PUBLIC_URL 이 https 면 세션 쿠키가
#   Secure 라 curl 쿠키 저장소는 http://localhost 로 돌려보내지 않기 때문.
#   데모 역할 계정(security·1234)은 데모 모드에만 있다 — 운영 모드에선 로그인 시도 자체를 하지 않는다
#   (헛로그인은 실패 기록·계정 잠금 카운트만 남긴다).
# .env 를 먼저 읽어야 MORI_API_PORT 가 반영된다 — 예전엔 순서가 반대라 늘 18000(다른 스택일 수 있음)에 로그인했다.
[ -f .env ] && { set -a; . ./.env; set +a; }
mori_compose_env  # .env 를 다시 읽었으니 한 번 더 나눈다
MORI_PORT="${MORI_API_PORT:-18000}"
BASE="http://localhost:${MORI_PORT}"
_lc() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }
# compose 기본값이 운영 모드라, .env 에 MORI_DEMO_MODE 가 없으면 운영이다
IS_DEMO=0
case "$(_lc "${MORI_DEMO_MODE:-}")" in true|1|yes|on) IS_DEMO=1 ;; esac
[ "$(_lc "${MORI_PROFILE:-}")" = "production" ] && IS_DEMO=0

login_token() {  # $1=user $2=password → 세션 토큰(실패면 빈 문자열)
  local body
  body="$(python3 -c 'import json,sys; print(json.dumps({"username":sys.argv[1],"password":sys.argv[2]}))' "$1" "$2")"
  curl -s -D - -o /dev/null -X POST "${BASE}/auth/login" \
    -H "Content-Type: application/json" -d "$body" 2>/dev/null \
    | tr -d '\r' | sed -n 's/^[Ss]et-[Cc]ookie: mori_session=\([^;]*\).*/\1/p' | head -1
}
call() {  # $1=token $2=method $3=path $4=json → 성공(2xx)이면 0
  curl -sf -o /dev/null -X "$2" "${BASE}$3" -H "Cookie: mori_session=$1" \
    -H "Content-Type: application/json" -d "$4" 2>/dev/null
}
report() {  # $1=성공수 $2=전체 $3=설명
  if [ "$1" -eq "$2" ]; then echo "   ✅ $3 ($1건)"
  else echo "   ⚠️  $3 — $2건 중 $1건만 반영됨. 원인은 'docker compose logs mori-api' 에서 확인하세요."; fi
}

ADMIN_TOKEN="$(login_token "${MORI_ADMIN_USER:-admin}" "${MORI_ADMIN_PASSWORD:-1234}")"

echo ""
echo "📋 Creating demo incidents..."
if [ -z "$ADMIN_TOKEN" ]; then
  echo "   ⚠️  관리자 로그인이 안 돼 사고·분류 시연 데이터를 건너뜁니다 — .env 의 MORI_ADMIN_USER / MORI_ADMIN_PASSWORD 를 확인하세요."
else
  n=0
  call "$ADMIN_TOKEN" POST /incidents '{"title":"SSH brute force on web-server-01","hostname":"web-server-01","analyst":"security","alert_ids":["al-01"]}' && n=$((n+1))
  call "$ADMIN_TOKEN" POST /incidents '{"title":"Rootkit detection requires forensic review","hostname":"web-server-01","analyst":"security","alert_ids":["al-02"]}' && n=$((n+1))
  call "$ADMIN_TOKEN" POST /incidents '{"title":"db-primary disk usage critical","hostname":"db-primary","analyst":"monitor","alert_ids":["al-03"]}' && n=$((n+1))
  report "$n" 3 "데모 사고 생성 (메모리 저장 — API 재시작 시 초기화)"

  # 상태 분포 시연
  echo ""
  echo "🚨 Seeding demo triage states..."
  n=0
  call "$ADMIN_TOKEN" PATCH /alerts/al-01/triage '{"status":"reviewing","analyst":"security","note":"브루트포스 소스 IP 차단 + 로그 보존 진행","actor":"security"}' && n=$((n+1))
  call "$ADMIN_TOKEN" PATCH /alerts/al-02/triage '{"status":"reviewing","analyst":"security","note":"포렌식 이미지 채집 후 격리","actor":"security"}' && n=$((n+1))
  call "$ADMIN_TOKEN" PATCH /alerts/al-03/triage '{"status":"resolved","analyst":"monitor","note":"오래된 로그 archive 후 디스크 회수","actor":"monitor"}' && n=$((n+1))
  call "$ADMIN_TOKEN" PATCH /alerts/al-05/triage '{"status":"resolved","analyst":"monitor","note":"비정상 프로세스 종료 + 자원 안정화","actor":"monitor"}' && n=$((n+1))
  report "$n" 4 "알림 분류 상태 (검토중 2 / 해결 2 — 나머지는 대기)"
fi

# 위험평가·예외는 admin·security 전용이고, 기록 행위자는 본문 값이 아니라 로그인 사용자(security)로 남는다.
echo ""
echo "⚖️  Seeding demo risk decisions (as security)..."
if [ "$IS_DEMO" -ne 1 ]; then
  echo "   ℹ️  운영 모드라 데모 역할 계정이 없어 위험평가 시연을 건너뜁니다."
else
  SEC_TOKEN="$(login_token security 1234)"
  if [ -z "$SEC_TOKEN" ]; then
    echo "   ⚠️  security 데모 계정 로그인이 안 돼 위험평가 시연을 건너뜁니다."
  else
    n=0
    call "$SEC_TOKEN" PUT /vulnerabilities/v-01/risk '{"treatment":"mitigate","review_due":"2027-01-31"}' && n=$((n+1))
    call "$SEC_TOKEN" PUT /vulnerabilities/v-06/risk '{"treatment":"accept","accept_reason":"내부망 전용 · WAF 차단 규칙 적용","accept_approver":"CISO","review_due":"2027-03-31"}' && n=$((n+1))
    call "$SEC_TOKEN" PUT /vulnerabilities/v-08/exception '{"exception_until":"2027-02-28","exception_reason":"벤더 패치 대기 — 보완 통제(접속 IP 제한) 적용"}' && n=$((n+1))
    report "$n" 3 "위험평가·수용·예외 기록 (평가자 = security)"
  fi
fi

# 5) Start worker (background, optional — mori-api uses same image)
echo ""
echo "🔄 Starting worker (if available)..."
# --build: 워커는 api 와 별도 이미지라 빌드 없이 올리면 예전 코드로 뜬다.
docker compose up -d --build mori-worker || echo "   ⚠️  Worker skipped (dependency not ready — OK for demo mode)"

# 5.5) Zabbix 실전 시나리오 데모 problem 생성 (best-effort)
#      Zabbix problem → mori-worker 수집 → Alert Triage → Incident → 증적 export 를
#      열자마자 확인할 수 있도록 Zabbix 서버에 데모 트리거를 걸어 실제 problem 을 발생시킨다.
echo ""
echo "🎬 Seeding Zabbix live scenario (best-effort)..."
if [ -x "$PROJECT_ROOT/scripts/mori-zabbix-demo-problem.sh" ] && \
   "$PROJECT_ROOT/scripts/mori-zabbix-demo-problem.sh" >/dev/null 2>&1; then
  echo "   ✅ Zabbix demo problem armed → 30초 내 Alert Triage 에 source=zabbix 로 표시됩니다."
else
  echo "   ⚠️  Zabbix 시나리오 스킵 (zabbix-web 미준비 — 잠시 후 ./scripts/mori-zabbix-demo-problem.sh 재실행)"
fi

# 6) Summary
MORI_PORT="${MORI_API_PORT:-18000}"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ MORI SOC Demo is running!"
echo ""
echo "   🌐 Dashboard:  http://localhost:${MORI_PORT}/ui"
echo "   🔑 API:        http://localhost:${MORI_PORT}/docs"
echo "   📊 Health:     http://localhost:${MORI_PORT}/health"
echo ""
echo "   Default login: admin / ${MORI_ADMIN_PASSWORD:-1234}   (데모 역할 계정: security · monitor · auditor · helpdesk / 1234)"
echo ""
echo "   🔎 이번 수정 확인 포인트"
echo "      · 로그인 화면 상단 '데모 환경' 띠 (데모 계정이 있는 모드에서만)"
echo "      · 관리 콘솔 › 통합 이력 로그 — '감사로그 무결성 정상' 해시체인 검증 줄"
echo "      · 알림 분류 — al-09 'Service nginx down' 의 '소스 해소' 배지 (공백 중 해결 자동 마감)"
echo "      · 자산 › 취약점 — 재스캔에서 사라진 v-09·v-10 은 미해결 집계·위험 매트릭스에서 빠짐, 취약점 리포트 '해결' 2"
echo "      · 수집 상태 — ldap 소스 표시 / helpdesk 로 로그인하면 '조치 예외' 메뉴가 보이지 않음"
echo ""
echo "   🎬 Zabbix 실전 시나리오: 🚨 Alert Triage 탭에서 source=zabbix 'MORI DEMO...' 알림 확인"
echo "      → 알림 클릭 → Triage 처리 → Incident 생성 → 증적 CSV/PDF export"
echo ""
echo "   Stop demo (preserve real data):  ./scripts/mori-stop-demo.sh"
echo "   Stop containers only:            ./scripts/mori-stop-demo.sh --keep"
echo "   Wipe everything (volumes too):   ./scripts/mori-stop-demo.sh --purge"
echo "   Logs:                            docker compose logs -f mori-api"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

