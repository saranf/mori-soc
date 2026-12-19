# 업그레이드

MORI 는 부팅할 때 `schema/*.sql` 중 아직 적용하지 않은 파일을 순서대로 적용한다(`schema_migrations` 에 기록).
그래서 업그레이드는 "새 코드로 다시 띄우기"다. 다만 되돌릴 수 있게 **항상 백업부터** 한다.

## 순서

```bash
./scripts/mori-backup.sh                      # 1) 백업 — backups/mori-soc-YYYYMMDD-HHMMSS.dump
git pull                                      # 2) 새 코드
docker compose up -d --build mori-api mori-worker   # 3) 다시 띄우기(스키마는 부팅 때 적용)
docker compose logs --tail 50 mori-api        # 4) "[schema]" 줄에 실패가 없는지
```

로그인한 뒤 `GET /health`(admin · security)의 `version` · `build` 로 어떤 빌드가 떠 있는지 확인한다.
`build` 는 이미지를 만들 때 넣는 커밋이다: `MORI_BUILD_COMMIT=$(git rev-parse HEAD) docker compose up -d --build`.

GitHub Actions 배포(`deploy.yml`)는 이 순서를 그대로 한다 — DB 가 떠 있으면 배포 전에 백업하고, 백업이 실패하면 배포하지 않는다.

## 되돌리기

```bash
git checkout <이전 태그 또는 커밋>
./scripts/mori-restore.sh backups/<백업 파일>
docker compose up -d --build mori-api mori-worker
```

새 스키마로 올라간 DB 를 예전 코드로 그대로 쓰지 않는다 — 백업으로 되돌린다.

## 무엇을 검증하고 있나

- **업그레이드 테스트**(`tests/test_upgrade_and_restore.py`): 이전 릴리스 태그(`v0.5.0-alpha.2`, `v0.6.0-alpha.1`)의
  스키마로 만든 DB 에 데이터를 넣고 지금 코드로 올린다. 모든 마이그레이션이 성공하고, 예전 데이터가 남고,
  지금 코드가 그 DB 를 읽어야 통과한다. 새 태그를 달면 `UPGRADE_FROM_TAGS` 에 더한다.
- **복구 리허설**(같은 파일): `pg_dump` → 새 DB 에 `pg_restore` 한 뒤 행 수가 같고 감사 원장의 해시 체인이
  끝까지 검증되는지, 복원한 DB 에 원장을 이어 쓸 수 있는지 본다.
- 둘 다 CI 에서 실제 PostgreSQL 로 돈다. 건너뛰면 CI 가 실패한다.

운영 DB 로 직접 리허설하려면: 백업 파일을 다른 서버(또는 다른 compose 프로젝트)에 복원하고
`/admin/audit-log/verify` 가 `ok` 인지 본다. 분기마다 한 번을 권한다.

## 이번 버전에서 바뀐 기본값 (2026-12, QA 반영) — 올리기 전에 꼭 확인

기본 설치가 **운영 모드**가 됐다. 예전 `.env` 를 그대로 쓰면 아래에서 막힐 수 있다.

| 바뀐 것 | 예전 | 지금 | `.env` 에서 할 일 |
| --- | --- | --- | --- |
| `MORI_DEMO_MODE` 를 적지 않았을 때 | 데모 | **운영** | 데모로 계속 쓰려면 `MORI_DEMO_MODE=true` 를 적는다. 운영이면 아래를 모두 채운다 |
| `MORI_DEMO_SEED` 를 적지 않았을 때 | 1(샘플 주입) | **0** | 데모면 `MORI_DEMO_SEED=1` |
| API 포트(18000)를 묶는 주소 | 모든 주소 | **127.0.0.1** | 다른 컴퓨터에서 18000 으로 직접 접속했다면 `MORI_BIND_ADDR=0.0.0.0`. 운영 모드는 HTTPS 가 함께 있어야 한다 |
| 운영 모드 + HTTPS 없음 | 경고만 | **부팅 거부**(127.0.0.1 전용은 예외) | `MORI_PUBLIC_URL=https://…` 또는 프록시 뒤라면 `MORI_BEHIND_TLS_PROXY=true` |
| 운영 모드 + 증적 서명 키 없음 | 미서명 번들 | **번들 내보내기 503** | `MORI_EVIDENCE_SIGNING_PRIVATE_KEY` — [EVIDENCE_SIGNING.md](EVIDENCE_SIGNING.md) |
| `MORI_ADMIN_PASSWORD=change_this_…` | 통과 | 약한 값으로 판정 | 실제 비밀번호로 |

부팅이 거부되면 `docker compose logs mori-api` 의 `[security] 운영 모드…` 줄에 무엇이 부족한지 나온다.

GitHub Actions 로 배포한다면 저장소 시크릿 `DEPLOY_ENV_FILE` 이 서버의 `.env` 가 된다 — **병합 전에** 그 값을 위 표대로 고친다.

그 밖에 바뀐 것:

- 내려받는 파일(CSV · PDF)의 시각은 표시 시간대로 나온다. `MORI_DISPLAY_TZ`(기본 `Asia/Seoul`)로 바꾼다. JSON API 는 UTC 그대로다.
- Trivy 취약점은 호스트 · CVE · 패키지 단위로 센다. 올린 뒤 첫 스캔에서 숫자가 줄어드는 것은 중복(설치 경로마다 한 줄)이 합쳐진 것이다.
- 화면의 "기록자"는 로그인한 계정이다. API 본문으로 기록자를 보내도 인증이 켜져 있으면 쓰지 않는다.
- 로그인 · 위험 결정 · 조치 계획/예외 · 경보 분류 · 계정 호스트 연결 API 는 모르는 필드를 422 로 거절한다.
