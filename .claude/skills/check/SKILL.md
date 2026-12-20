---
name: check
description: MORI SOC 로컬 품질 게이트(ruff·팔레트·JS 문법·mypy·전체 unittest)를 Docker 없이 .venv 로 실행한다. 커밋 전, "체크/검사 돌려줘", "/check" 일 때 사용.
---

# 로컬 품질 게이트

1. `.claude/scripts/check.sh` 를 실행한다 (약 20초).
2. 실패하면 어느 단계에서 깨졌는지와 원인 파일:줄을 짚고, 고칠 수 있으면 고친 뒤 **실패한 단계만** 다시 돌려 확인한다.
   - 테스트 하나만: `.claude/scripts/t.sh tests.test_xxx`
   - ruff: `.venv/bin/ruff check <파일>` (import 정렬은 `--fix --select I`)
3. 결과를 한두 줄로 보고한다. Postgres E2E · trivy · headless 는 로컬에서 안 돈다는 점을 숨기지 않는다.

`.venv` 가 없으면: `uv venv --python 3.12 && uv pip install -e ".[dev]"`.
