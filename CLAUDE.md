# MORI SOC — Claude 작업 안내

ISO 27001 / ISMS-P 감사 증적 레이어. Python 3.12 · FastAPI · PostgreSQL. 소스 `src/mori_soc`, 테스트 `tests/` (unittest).
상세: `CONTRIBUTING.md`, 지표 규칙 `docs/METRICS_MAP.md`, 결정 기록 `docs/adr/`.

## 명령 (이 맥엔 Docker 없음 — `.venv` 사용)

- 전체 테스트: `.claude/scripts/t.sh` (memory 백엔드, ~20초. Postgres 테스트는 자동 skip)
- 일부 테스트: `.claude/scripts/t.sh tests.test_reports tests.test_api_server`
- 로컬 게이트 전부: `.claude/scripts/check.sh` 또는 `/check`
- 린트: `.venv/bin/ruff check src tests` · 타입: `.venv/bin/mypy`
- `make check` / `make headless` 는 Docker 필요 → CI 에서 확인

## 코드 규칙

- **화면에 새 숫자** → `services/metrics.py` 에서 계산 + `DEFINITIONS` (KO·EN) 항목. 두 화면 이상이면 `services/metric_invariants.py` 의 `CHECKS` 에 불변식. JS 는 서버 필드를 표시만 한다.
- **UI 문자열** → `api/i18n.py` 에 KO·EN 둘 다.
- **라우트는 얇게** → `api/routes/<domain>.py`, 공유 상태는 `RouteContext`.
- **마이그레이션 불변 (ADR-0004)** → 커밋된 `schema/*.sql` 은 절대 수정 금지(훅이 막음). 새 번호 파일, `IF NOT EXISTS`.
- 동작이 바뀌면 `tests/test_*.py` 에 테스트 추가. 주변 코드의 주석 밀도·명명·관용구를 따른다(주석은 한국어).
- import 정렬(ruff I)은 편집 후 훅이 자동 수정한다.

## 커밋

- 형식: `fix(scope): 한국어 요약 — 세부1, 세부2` (기존 로그 참고). 단계별 커밋 하나.
- 커밋·푸시는 요청받았을 때만. `main` 직접 커밋 금지.

## 진행 중 작업

- 브랜치 `cycle/v4-qa-fixes` — 계획·체크리스트 `docs/QA_FIX_PLAN_2026-12.ko.md` (단계 끝나면 `[x]` 갱신).
