#!/usr/bin/env bash
# PostToolUse(Edit|Write|MultiEdit): 편집한 파일만 즉시 검사한다.
#  - *.py  : import 정렬(I001 — CI 반복 실패 원인)은 자동 수정, 남은 ruff 오류는 Claude 에게 되돌려준다.
#  - *.js  : node --check 로 문법 붕괴를 바로 잡는다.
set -uo pipefail
file=$(jq -r '.tool_input.file_path // empty')
[ -n "$file" ] && [ -f "$file" ] || exit 0
root="${CLAUDE_PROJECT_DIR:-.}"

case "$file" in
  *.py)
    ruff="$root/.venv/bin/ruff"
    [ -x "$ruff" ] || exit 0
    "$ruff" check --quiet --fix --select I "$file" >/dev/null 2>&1
    if ! out=$("$ruff" check --quiet "$file" 2>&1); then
      echo "ruff 오류 ($file):" >&2
      echo "$out" >&2
      exit 2
    fi
    ;;
  *.js)
    command -v node >/dev/null || exit 0
    if ! out=$(node --check "$file" 2>&1); then
      echo "JS 문법 오류 ($file):" >&2
      echo "$out" >&2
      exit 2
    fi
    ;;
esac
exit 0
