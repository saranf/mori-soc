# shellcheck shell=bash
# MORI_API_PORT 에 주소가 섞인 옛 값을 compose 가 읽을 수 있게 나눈다 — 스크립트에서 source 해서 쓴다.
#
# 예전 compose 는 API 포트를 "${MORI_API_PORT}:8000" 로 묶어서 MORI_API_PORT=127.0.0.1:18000 처럼 주소를 같이 넣는
# 서버가 있었다. 지금은 "${MORI_BIND_ADDR}:${MORI_API_PORT}:8000" 이라 그 값이면 "127.0.0.1:127.0.0.1:18000:8000" 이
# 되어 compose 가 'invalid IP address' 로 멈춘다. 그런 값을 만나면 주소는 MORI_BIND_ADDR, 포트는 MORI_API_PORT 로
# 나눠 export 한다(셸 환경변수가 .env 보다 우선하므로 이어지는 docker compose 가 나뉜 값을 쓴다).
# 주소를 버리고 포트만 쓰면 API 가 밖으로 열리는데 앱은 "이 컴퓨터 안에서만" 으로 판단하므로, 주소를 반드시 옮긴다.
#
# 쓰는 법: source 한 뒤 mori_compose_env 를 부른다. 스크립트가 .env 를 다시 source 하면 그 뒤에 한 번 더 부른다.

_MORI_ENV_FILE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/.env"

# .env 에서 KEY 의 마지막 값(따옴표 · 줄 끝 주석 · CR 제거). 없으면 빈 문자열.
_mori_env_get() {
  [ -f "$_MORI_ENV_FILE" ] || return 0
  { grep -E "^[[:space:]]*(export[[:space:]]+)?$1=" "$_MORI_ENV_FILE" || true; } | tail -n 1 | tr -d '\r' |
    sed -E "s/^[[:space:]]*(export[[:space:]]+)?$1=//; s/[[:space:]]+#.*$//; s/^[\"']//; s/[\"']$//"
}

mori_compose_env() {
  local v="${MORI_API_PORT-}" bind="${MORI_BIND_ADDR-}"
  [ -n "$v" ] || v="$(_mori_env_get MORI_API_PORT)"
  [ -n "$bind" ] || bind="$(_mori_env_get MORI_BIND_ADDR)"
  case "$v" in *:*) ;; *) return 0 ;; esac

  local addr="${v%:*}" port="${v##*:}"
  if [ -n "$bind" ] && [ "$bind" != "$addr" ]; then
    echo "❌ MORI_API_PORT=$v 의 주소($addr)와 MORI_BIND_ADDR=$bind 가 다릅니다 — 어느 쪽에 열지 정할 수 없어 멈춥니다." >&2
    echo "   .env 를 MORI_API_PORT=$port 와 MORI_BIND_ADDR=<열 주소> 로 고쳐 주세요." >&2
    return 1
  fi
  export MORI_BIND_ADDR="$addr" MORI_API_PORT="$port"
  if [ -z "${_MORI_COMPOSE_ENV_NOTED-}" ]; then
    _MORI_COMPOSE_ENV_NOTED=1
    echo "ℹ️  MORI_API_PORT=$v → MORI_BIND_ADDR=$addr · MORI_API_PORT=$port 로 나눠 씁니다. .env 도 이렇게 고쳐 두면 이 안내가 사라집니다." >&2
  fi
}
