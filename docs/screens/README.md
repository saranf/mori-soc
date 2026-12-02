# MORI 주요 화면 캡처

georu-design 개편(`feature/design-system`) 중 찍은 화면입니다. 기준: 데모 데이터 · 한국어 · 1440×900 (탭 화면은 전체 길이).
계획은 [../redesign-georu-plan.md](../redesign-georu-plan.md), 화면별 분석은 [../redesign-georu-pages.md](../redesign-georu-pages.md).

| 파일 | 화면 | 테마 |
|---|---|---|
| `01-login.png` | 로그인 — 나눔형 | Georu 파랑 (기본) |
| `02-signup-request.png` | 가입 요청 — 나눔형 | 기본 |
| `03-login-teal.png` | 로그인 | 청록 |
| `04-login-mobile.png` | 로그인 — 모바일 390px (폼만) | 기본 |
| `10-dashboard.png` ~ `15-guides.png` | 사용자 대시보드 · 알림 분류 · 인시던트 · 자산 · 심사 준비 · 가이드 | 기본 |
| `20-admin-overview.png` ~ `25-admin-settings.png` | 관리자 콘솔 · 현황 · 조치 · 자산·담당자 · 권한 · 감사 로그 · 설정 | 기본 |
| `30-theme-picker.png` | 상단 바 테마 고르기 | 기본 |
| `31-dashboard-teal.png` | 대시보드 | 청록 |

다시 찍기 (데모가 떠 있을 때, 데모 계정만):

```bash
docker run --rm --add-host=host.docker.internal:host-gateway -v "$PWD":/app -w /app \
  -e MORI_BASE_URL=http://host.docker.internal:18000 -e MORI_USER=admin -e MORI_PASSWORD=1234 \
  mcr.microsoft.com/playwright/python:v1.47.0-jammy \
  bash -c 'pip install -q playwright==1.47.0; python scripts/capture_screens.py'
```

> 지금 단계(Phase 1 · 1B · 2 · 3)는 색 · 로그인까지입니다. 대시보드 · 콘솔의 배치와 모서리 등 모양은 Phase 4(화면별)에서 바뀝니다.
