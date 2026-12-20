# QA 수정 계획 — 2026-12-19 QA + 공개(오픈소스 베타) 준비

2026-12-19 QA(리포트 다운로드 · 하위 탭 · API 전수) 결과와 "남이 설치해서 써볼 수 있는 수준" 점검 항목을
코드에서 원인까지 확인해 묶은 계획이다. 브랜치 `cycle/v4-qa-fixes`, 단계마다 커밋 하나.

- 범위: **1단계(오픈소스 베타)** 까지. 심사 증적 제출 수준(통제 매핑 전문가 검토 · 모의해킹 · 법/지원)은 이 계획 밖.
- 표기: `[x]` 끝남 · `[ ]` 남음 · `[~]` 일부만(남은 것을 옆에 적는다).

## 결정 (추천안으로 확정, 2026-12-19)

| # | 결정 | 확정 |
|---|---|---|
| 1 | 리포트 시각 | 서버 표시 시간대(`MORI_DISPLAY_TZ`, 기본 Asia/Seoul). JSON API 는 UTC 유지 |
| 2 | 리포트 언어 | 한영 병기 대신 요청 언어(`?lang` · `mori_lang` 쿠키) 하나로 |
| 3 | "최근 7일 trivy high" | "신규 N · 그중 열림 M" 을 함께 답한다 |
| 4 | 증적 서명 | 운영 모드에서 키가 없으면 번들 거부 + 공개키 방식(Ed25519) |
| 5 | code_review 오래됨 기준 | 90일(증적 오래됨 기준과 같게). B14 "기준 없음" 을 바꾼다 |
| 6 | root 계정 | 자동 예외 대신 "기본 관리자 계정 · 등록 필요" 로 표시, 전역 승인 1건으로 해소 |
| 7 | SoA 'Implemented' | 담당자 선언(이행) 또는 점검 결과로만. 증적은 별도 열(ADR-0003) |
| 8 | 위험 매트릭스 | critical 이면 영향도를 한 단계 올린다(3×3 · 1~9 유지) |
| 9 | 월간 리포트 | "최근 30일" 로 기간 명시. 월 선택(`month=YYYY-MM`)은 다음 주기 |
| 10 | 기본 설치 | 운영 모드가 기본. 데모는 `mori-start-demo.sh` 로만 |
| 11 | Trivy 탭 배지 | 열린 취약점 수(호스트 수는 툴팁) |
| 12 | Zabbix 서버 자기 감시 | compose 에 에이전트 서비스 추가 |

계획에서 바꾼 것: 모르는 `?format=` 은 422 가 아니라 **400** 이다 — 다른 열거형 쿼리(severity · source)가 이미 400 + "… must be one of" 라서 그쪽에 맞췄다.

## 0단계 — 서버에서 확인(읽기만, 운영자가 직접)

코드로 확인할 수 없는 것. 결과에 따라 2단계 Trivy 수정의 **원인 설명**이 달라진다(수정 자체는 어느 경우든 동작하게 만든다).

1. 배포 버전: GitHub Actions `deploy` 마지막 성공 실행이 main 최신인지.
2. Trivy 재스캔 중복 원인
   ```bash
   docker compose logs mori-api | grep boot-cleanup          # 부팅 정리가 돌았는지
   ./scripts/cleanup_duplicate_vulnerabilities.py --dry-run   # 표시 대상 건수(읽기만)
   ```
   ```sql
   SELECT cve, package_name, count(*) AS rows,
          count(*) FILTER (WHERE resolved_at IS NULL) AS open_rows,
          count(DISTINCT installed_version)       AS versions,
          count(DISTINCT raw_payload->>'target')  AS targets,
          count(DISTINCT raw_payload->>'PkgPath') AS pkg_paths,
          count(DISTINCT host_id)                 AS host_ids
   FROM vulnerabilities WHERE source = 'trivy'
   GROUP BY 1, 2 ORDER BY rows DESC LIMIT 15;
   SELECT status, message, last_success_at FROM source_syncs WHERE source = 'trivy';
   ```
   - dry-run 이 수천 건 → 표시만 안 된 것. dry-run 0 + targets · pkg_paths 가 많음 → 스캔 경로가 매번 바뀜(도커 레이어).
   - versions 가 많음 → 실제 업그레이드를 "해결 + 신규" 로 센 것. message 가 `ok:` → 워커 수집기가 덮어씀, `http ingest:` → 원격 push.
3. anonymous 58건(2026-12-17 14:19Z): 그 전에 실명 TAB_SWITCH 가 있는지, 직전 LOGIN 행, API 로그의 `AUTH DISABLED` 경고.
4. 대시보드 묵은 데이터: F5 로 새로 고쳐도 예전 숫자인지.

운영 정리: 계정 수집을 `MORI_HOSTNAME=<자산명>` 으로 다시 보내기 · LDAP 테스트 계정(`mori-e2e-*` · `ldaptest-*`) 정리 ·
쓰기 QA 는 스테이징에서.

## 1단계 — 급한 보안 문제

- [x] 로그인 실패 · 잠금: 행위자 `anonymous`, 입력한 아이디는 64자로 잘라 상세에. 128자 넘는 아이디는 기록 없이 400.
      원장 한 항목 길이 상한(행위자 64 · 상세 1000, 제어문자 제거). 로그아웃은 세션이 있을 때만 기록.
      `/admin/action-audit-log` 횟수 제한(`MORI_RATELIMIT_AUDIT_MAX`). 실패 카운터 키 수 상한.
- [x] '변경자(작성)' 입력란 3곳 → 읽기 전용 "기록자"(로그인 계정). 화면은 기록자를 보내지 않고, 서버는 인증이 켜져 있으면
      본문값을 쓰지 않는다. 처리 이력은 실제 변경자를 먼저 보인다. 경보 처리 · 인시던트 변경을 원장에도 기록
      (`TRIAGE_UPDATE` · `INCIDENT_CREATE/UPDATE/NOTE`, 통합 로그에는 한 번만).
- [x] 내려받기 감사: 첨부 응답을 미들웨어 하나로 `EXPORT` 기록(미리보기는 `[preview]`). 번들 zip 은 기존 기록 유지.
- [x] API 응답 규칙: 모르는 `format` 400, 없는 리포트 종류 404, 자산에도 계정에도 없는 호스트 404,
      카탈로그에 없는 통제 ID 로 증적 기록 404.

## 2단계 — 숫자 정합성

- [x] Trivy 식별: 세는 단위 = 호스트 · CVE · 패키지(경로 · 버전은 "설치 위치"). 신규 · 해결은 이 단위의 "구간" 으로 센다 —
      재스캔 · 경로 변경 · 버전 변경으로 행 ID 가 바뀌어도 숫자가 흔들리지 않는다(`services/vuln_findings.py`).
- [x] 조치 계획 · 예외 · 위험평가를 같은 단위로 이어받기(행 ID 가 바뀌어도 사라지지 않는다. 예외 해제도 건 단위).
- [x] 식별 키에서 바뀌는 경로(도커 · containerd 레이어 · /proc) 정규화, 온보딩 스캔에서 컨테이너 저장소 제외 + 호스트명 전송.
- [x] 워커 Trivy 수집기: 읽을 파일이 없으면 기록하지 않는다(push 기록을 "성공 0건" 으로 덮어쓰던 것).
- [x] 식별 흔들림 경고: 진단 표 Trivy 행 + 불변식 I16(정합성 점검 17개).
- [x] 자연어 질의: 건 단위로 계산(열린 것만 · 호스트명 기준), `top` · `high` · `7d` 같은 질의어를 호스트명으로 잡지 않기,
      예시는 이 환경의 실제 호스트 · 소스로(`guide_example_items`), 모르는 호스트명은 경고.
- [x] 오래된 커넥터: code_review 90일, 기준값 한 곳(`metrics.stale_threshold` — `MORI_<SRC>_STALE_SECONDS` 반영).
- [x] 대시보드 홈 · 관리 콘솔 현황 갱신(탭 복귀 · 창 다시 보기 · 뒤로 가기 복원 때 1분 넘은 데이터면 새로, "n분 전" 표시),
      워커가 DB 에 쓴 계정 데이터를 1분마다 다시 읽기.
- [x] 커버리지 한 정의(지금 보고 중인 소스 기준 `coverage.connected`) + 검토율은 "진행률" 로 분리 + 툴팁.
- [x] 호스트 연결: 관리자가 "계정 수집 호스트 = 자산" 을 지정(`/accounts/host-links`, 호스트 상세의 연결 · 해제 단추).
      "등록 자산" → "담당자 등록 자산"(수집된 자산 수를 부제로).

## 3단계 — 리포트 공통

- [x] BOM: CSV 출력 한 곳으로(스트리밍 · zip 안 · 관리 콘솔 질의 포함).
- [x] 표시 시간대(파일명 · PDF 머리말 · CSV 시각 열).
- [x] 공용 라벨표(상태 · 판정 코드 · 하위 키) + 요청 언어.
- [x] PDF 표 너비 · 줄바꿈 · 머리말(생성 시각 · 대상 기간 · 승인/서명란).
- [x] 수식 방어: 값이 `-` 하나뿐이면 제외(서버 · 브라우저 같은 규칙).

## 4단계 — 리포트 내용

- [x] 자산 점검(플랫폼 · IP · 점검 결과 열)  - [x] 계정/권한(라벨 · root)  - [x] 로그 수집(경과 · 기준)
- [x] 취약점(CVE 목록 순서 · "외 N건")  - [x] 위험성 평가 대장(패키지 · 설치 위치)  - [x] 월간(기간 · N/A · 라벨 · 한 페이지)
- [x] 미리보기 창(가로 스크롤 표시)  - [x] SoA(미평가 · 증적 열 · 한국어)  - [x] 통제별 증적 PDF(인벤토리 · 내려받은 사람)
- [x] 개인정보 흐름 PDF(글자 폭 · 제목/그림 · 부록 CSV)  - [x] 인시던트 CSV(호스트 · 담당자)

## 5단계 — 공개 준비

- [x] 안전한 기본값(운영 모드 기본 · 127.0.0.1 바인딩 · `.env.example` 운영용 · `mori-init-env.sh`)  - [x] HTTPS 없으면 운영 모드 부팅 거부(루프백 전용만 예외)
- [x] 증적 서명 필수 + Ed25519 + 번들 해시를 원장에(+ 매니페스트에 원장 끝)  - [~] 요청 바디 타입(보안 쓰기 경로 6곳을 모델로 + 늘지 않게 막는 테스트. 남은 71곳은 `DICT_BODY_CEILING` 을 내리며 옮긴다)
- [x] 깨끗한 시작(`mori-clean-start.sh` — 백업 후 DB 를 비운다)  - [x] 업그레이드 테스트(이전 태그 → 현재) · `docs/UPGRADE.md` · 배포 전 백업
- [x] 복구 리허설 테스트  - [x] 설치 문서 · `/health` 빌드 표시  - [x] 로컬 admin 비상 계정(이미 있음 — LDAP 이 켜져도 로컬 admin 은 로컬 비밀번호로만 인증)  - [x] SBOM(CI 산출물)

## 6단계 — UI 다듬기

- [x] 카드 라벨 줄바꿈(keep-all)  - [x] 용어 통일(미확인 경보 · 알 수 없음 · 특권 칩)  - [x] Trivy 탭 배지(열린 취약점 수)  - [x] Loki 미설정/오류 구분
- [x] Zabbix 장기 불가 표시(N일째 · 오류) + 에이전트 서비스(compose — Docker 로 띄워 확인하지는 못함)  - [x] 위험 매트릭스(critical 영향도 상향)

## 7단계 — 재 QA 에서 볼 것

- 이번 QA 가 못 본 것: 모바일 화면 폭, 쓰기 API 99개.
- `scripts/mori-consistency-check.sh` + 이번에 더한 불변식.
- 헤드리스 UI 점검(`make headless`)은 Docker 가 필요해 이 작업 중에는 돌리지 못했다 — 배포 전에 한 번 돌린다.

## 진행 기록

- 2026-12-19: 로컬 검증 환경(Python 3.12 venv + Postgres 16)에서 기준선 1124개 통과 확인. 1단계 끝(테스트 1161개 통과).
- 2026-12-20: 2단계 끝(테스트 1223개 통과).
- 이어서: 3 · 4단계 끝(테스트 1250개 통과). 브라우저로 보는 화면 점검(`make headless`)은 이 맥에 Docker 가 없어 못 돌렸다 — CI 에서 확인.
- 5 · 6단계 끝(테스트 1276개 통과). 남은 것: 요청 본문 모델 71곳(상한 테스트로 관리), Docker 가 필요한 확인(`make check` · `make headless` · compose 로 실제 기동)은 CI/서버에서.
