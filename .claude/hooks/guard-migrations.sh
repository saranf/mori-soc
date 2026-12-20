#!/usr/bin/env bash
# PreToolUse(Edit|Write|MultiEdit): 이미 커밋된 schema/*.sql 수정을 막는다 (ADR-0004).
# 새 번호의 새 파일, 아직 커밋 전인 파일은 허용.
set -uo pipefail
file=$(jq -r '.tool_input.file_path // empty')
case "$file" in
  */schema/*.sql) ;;
  *) exit 0 ;;
esac

root="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel)}"
rel="${file#"$root"/}"
if git -C "$root" cat-file -e "HEAD:$rel" 2>/dev/null; then
  echo "차단: $rel 은 이미 커밋된 마이그레이션입니다. ADR-0004 — 적용된 마이그레이션은 불변. 새 번호 파일(schema/NNN_*.sql, IF NOT EXISTS)로 보정하세요." >&2
  exit 2
fi
exit 0
