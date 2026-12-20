#!/usr/bin/env bash
# ============================================================================
# MORI SOC — 운영용 .env 만들기
#
# 사용법:
#   ./scripts/mori-init-env.sh
#
# .env.example 을 복사해 placeholder(change_this_… · generate_with_…)를 무작위 값으로 채운다.
# 관리자(admin) 비밀번호는 한 번만 화면에 보여 준다 — 적어 두고, 첫 로그인 뒤 바꾸세요.
# 이미 .env 가 있으면 아무것도 하지 않는다(덮어쓰지 않는다).
# ============================================================================
set -euo pipefail
# MORI_API_PORT 에 주소가 섞인 옛 값(127.0.0.1:18000)을 주소·포트로 나눈다 — scripts/lib/compose-env.sh
# shellcheck source=lib/compose-env.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib/compose-env.sh"; mori_compose_env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."

if [ -f .env ]; then
  echo "❌ .env 가 이미 있습니다 — 덮어쓰지 않습니다. 새로 만들려면 먼저 옮겨 두세요(예: mv .env .env.old)."
  exit 1
fi
[ -f .env.example ] || { echo "❌ .env.example 이 없습니다 — 저장소 루트에서 실행하세요."; exit 1; }

umask 077   # 비밀번호가 든 파일 — 본인만 읽게
python3 - <<'PY'
import re
import secrets

text = open(".env.example", encoding="utf-8").read()
admin = secrets.token_urlsafe(18)
filled = 0


def fill(match: "re.Match[str]") -> str:
    global filled
    name = match.group(1)
    filled += 1
    if name == "MORI_ADMIN_PASSWORD":
        return f"{name}={admin}"
    if name == "FLEET_SERVER_PRIVATE_KEY":
        return f"{name}={secrets.token_urlsafe(32)}"
    return f"{name}={secrets.token_urlsafe(24)}"


text = re.sub(r"(?m)^([A-Z0-9_]+)=(?:change_this_|generate_with_)\S*", fill, text)
# 증적 번들 서명 키 — 운영 모드는 서명 키가 없으면 번들을 내주지 않는다(scripts/verify_evidence_bundle.py 로 검증)
if re.search(r"(?m)^MORI_EVIDENCE_SIGNING_KEY=\s*$", text):
    text = re.sub(r"(?m)^MORI_EVIDENCE_SIGNING_KEY=\s*$", f"MORI_EVIDENCE_SIGNING_KEY={secrets.token_hex(32)}", text)
    filled += 1
open(".env", "w", encoding="utf-8").write(text)
print(f"✅ .env 를 만들었습니다 — 비밀 값 {filled}개를 무작위로 채웠습니다.")
print("")
print(f"   관리자 계정:  admin / {admin}")
print("   (이 비밀번호는 다시 보여 주지 않습니다. .env 의 MORI_ADMIN_PASSWORD 에도 들어 있습니다.)")
PY
chmod 600 .env
echo ""
echo "다음:"
echo "  1) docker compose up -d soc-postgres mori-api mori-worker"
echo "  2) 이 컴퓨터의 브라우저에서 http://localhost:${MORI_API_PORT:-18000}"
echo "  3) 다른 컴퓨터에서 접속하게 하려면 HTTPS 를 먼저 붙이세요 — docs/HTTPS_SETUP.md"
