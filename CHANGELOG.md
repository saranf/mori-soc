# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); this is an alpha project.

> **Versioning** — the **package/app version** is single-sourced from `src/mori_soc/version.py`
> (currently `0.6.0`; pyproject reads it dynamically, the FastAPI app and `mori_soc.__version__`
> import it). The `v0.18.x-alpha.n` headings below are **historical release-log tags** kept for
> continuity — they are the changelog milestone counter, not the package version. New entries use
> the package version.

## [Unreleased] — 2026-12-22 — 데이터 연결과 판정 (수정 의뢰 2차 · P1)

### Fixed
- 수집한 계정 데이터가 2.5.x 증적에 들어가지 않던 문제: 2.5.1(수집 계정 현황 · 승인 대장) · 2.5.5(특권 계정 · 미승인 sudo · 미등록 특권) · 2.5.6(대사 결과 · 승인 대장) 증적이 계정 화면과 같은 함수(`account_governance`)의 같은 시점 값을 쓴다. 2.5.5 는 증적 소스가 없는 초안이었다 — `mori` 소스를 붙이고 검토 완료로 올렸다(검토 완료 통제 58 → 59). 2.5.2(식별) · 2.5.3(인증)은 맞는 데이터를 수집하지 않아 증적을 만들지 않는다.
- 휴면 계정 0건이 "휴면 없음"으로 읽히던 문제: 로그인 기록이 없는 계정은 휴면이 아니라 **판정 불가**다. `summary.dormant_undetermined`(로그인 가능한 계정 중 기록 없음) · `dormant_assessable`(기록 있음)을 싣고, 계정 탭의 휴면 KPI 아래 · 계정 리포트 · 월간 리포트(`local_dormant_undetermined`) · 2.5.6 증적에 적는다.
- 테스트 인시던트가 증적에 섞이던 문제: 인시던트 상세에서 "테스트 인시던트로 표시"를 켜면(`PATCH /incidents/{id}` `is_test`, `schema/038`) 사고 대응 통제의 증적과 집계에서 빠진다. 기록과 목록에는 남고 "테스트 · 증적 제외" 표시가 붙는다. 제목으로 자동 판정하지 않는다. `GET /incidents` 가 `total`(테스트 제외) · `test_total` 을 싣는다.
- 교차 점검 "소스 커버리지"의 합이 맞지 않던 문제(전체 2 · 수집 2 · 미수집 1): 자산과 연결되지 않은 계정 수집 호스트를 미수집에만 세고 전체에는 세지 않았다. 전체 = 수집 + 미수집. 연결은 계정 탭의 "자산 연결"(관리자 수동, 이름이 비슷하다고 자동 연결하지 않음)에서 한다.

## [Unreleased] — 2026-12-22 — 증적 신뢰성 (수정 의뢰 1차 · P0)

원칙: "0건"과 "수집 안 됨"을 구분한다. 근거 데이터가 없으면 증적을 만들지 않는다. **"증적 있음" 통제 수가 줄어드는 것이 정상이다.**

### Fixed — 증적
- 미연결 소스가 증적으로 기록되던 문제: Wazuh 가 미설정인데 "[Wazuh 탐지] 최근 7일 탐지 0건", Fleet 이 "수집 자산 0" 으로 스냅샷에 적혔다. 소스별 근거(`_source_metrics`)가 커버리지와 같은 연결 판정(`metrics.source_rows`)을 쓴다 — 미연결은 "수집 안 됨"(`state=not_collected`), 오류 · 오래된 데이터는 정상 0건으로 취급하지 않고(`state=error`), 연결된 소스의 0건만 증적이다. 통제 상세 · 증적 문서(CSV · PDF) · 번들(ZIP) · 스냅샷이 같은 값을 쓴다.
- 통제와 무관한 공통 문구("인시던트 N · 위험평가 N · 감사이벤트 N")가 "MORI 운영 기록" 증적으로 찍히던 문제: 통제별로 근거가 되는 운영 기록 종류를 매핑했다(`control_catalog.MORI_RECORD_KINDS`). 매핑이 없거나 해당 기록이 0건이면 "관련 운영 기록 없음 — 증적 없음"이다.
- 로그 보관기간이 Loki 와 무관하게 표시되던 문제: Loki 미연결인데 Zabbix 경보의 가장 오래된 날짜로 "관측 기록 범위 237일"이 나왔다. `span_days` · 충족 여부는 Loki 조회값으로만 계산하고, 미연결 · 오류면 "측정 불가"다. 이벤트 관측 범위는 `event_span_days`(참고)로만 내보낸다(`GET /compliance/log-review`).
- 스냅샷은 연결된 소스만 근거로 적고 빠진 소스를 "근거에서 제외한 소스"에 따로 적는다. 근거로 쓸 소스가 하나도 없는 통제에는 만들지 않는다 — 통제별 "자동 스냅샷"은 409 와 이유를 돌려주고, 일괄 · 일정 스냅샷은 건너뛴다.

### Added — 기존 기록 무효 처리
- 증적 분류에 "무효"(`classification = void`)를 추가했다. 원본 기록과 `content_hash` 는 그대로 두고 사유를 `classification_history` 에 남기며, 증적 개수 · 신선도 · 월별 변경 · 번들 · 승인 집합에서 뺀다(참고 기록과 같은 단일 판정 `is_excluded_record`).
- `POST /controls/evidence/void-invalid`(admin) · `scripts/void_invalid_evidence.py`: 기본은 dry-run 이고 대상 건수 · 사유 · 통제 목록과 **적용 전후 "증적 있음" 통제 목록**을 돌려준다. `--repo` 로 심사 범위 밖 저장소의 코드 리뷰도 무효 처리한다. `--undo` 로 되돌린다. 부팅 때 자동으로 돌지 않는다. `GET /controls/evidence/voided` 로 무효 기록과 사유를 본다. 절차는 `docs/GETTING_STARTED.md` §5-2.

### Changed — 동작 변화(업그레이드 때 확인)
- 근거 소스가 없는 통제의 "자동 스냅샷" 단추가 실패(409)로 답한다. 수기 증적은 그대로 추가할 수 있다.
- `GET /compliance/log-review` 의 `span_days` · `ok` · `observed` 가 Loki 미연결이면 `null` · `false` · `false` 다(예전엔 경보 기준 일수).
- `mori` 근거가 있던 통제 29개 중 운영 기록이 매핑된 것은 10개다(1.3.1 · 1.4.2 · 2.5.1 · 2.5.6 · 2.11.1 · 2.11.5 · A.5.18 · A.5.25 · A.5.26 · A.8.2). 나머지는 맞는 운영 기록 종류가 MORI 에 없어 "증적 없음"이다.

## [Unreleased] — 2026-12-20 — QA(2026-12-19) 반영 · 공개 준비

계획 · 체크리스트: `docs/QA_FIX_PLAN_2026-12.ko.md`. **올리기 전에 `docs/UPGRADE.md` 의 "바뀐 기본값"을 꼭 읽는다** —
기본 설치가 운영 모드가 되어, 예전 `.env` 그대로면 부팅이 거부될 수 있다.

### Fixed — 배포
- 옛 `.env` 의 `MORI_API_PORT=127.0.0.1:18000`(주소+포트)이 새 포트 형식 `"${MORI_BIND_ADDR}:${MORI_API_PORT}:8000"` 과 겹쳐 `invalid IP address: 127.0.0.1:127.0.0.1` 로 배포가 멈추던 문제. 새 실행 스크립트 `scripts/mori-compose.sh`(docker compose 대신 사용)와 compose 를 부르는 모든 스크립트가 주소는 `MORI_BIND_ADDR`, 포트는 `MORI_API_PORT` 로 나눠 넘긴다(`scripts/lib/compose-env.sh`). 주소를 버리지 않으므로 공개 범위는 그대로다. 두 값이 서로 다르면 멈춘다. GitHub Actions 배포도 이 스크립트를 쓴다. **자체 배포 스크립트(Jenkins 등)는 `docker compose …` 를 `./scripts/mori-compose.sh …` 로 바꾼다.**

### Changed — 기본값(업그레이드 때 확인)
- 기본 설치 = 운영 모드: compose 기본값 `MORI_DEMO_MODE=false` · `MORI_DEMO_SEED=0`, API 포트는 `127.0.0.1` 에만 묶는다(`MORI_BIND_ADDR`). `.env.example` 은 운영용. 데모는 `scripts/mori-start-demo.sh` 가 데모용 `.env` 를 만든다. `scripts/mori-init-env.sh` 가 무작위 비밀 값이 든 운영용 `.env` 를 만든다.
- 운영 모드는 HTTPS 가 없으면 부팅을 거부한다(루프백 전용만 예외, `MORI_PROFILE=production` 은 예외 없음). `change_this_…` 그대로인 admin 비밀번호도 약한 값으로 본다.
- 증적 번들: 운영 모드는 서명 키가 없으면 내보내지 않는다(503). Ed25519 서명(`MORI_EVIDENCE_SIGNING_PRIVATE_KEY`) — 받는 사람은 공개 키만으로 검증한다. 번들 해시 · 서명 여부가 원장에 남고, 매니페스트에 그 시점의 원장 끝이 들어간다. `docs/EVIDENCE_SIGNING.md`.
- 위험 산정: 심각도가 Critical 이면 영향도를 한 단계 올린다(3×3 그대로). 중요도 '하' 자산의 Critical 이 "중간"(3점)에서 "높음"(6점)이 된다 — 올린 뒤 매트릭스의 칸 수가 바뀐다.
- Trivy 취약점은 호스트 · CVE · 패키지 단위로 센다(설치 경로마다 한 줄이던 것). 조치 계획 · 예외 · 위험 결정은 그 단위로 이어받는다.
- 내려받는 파일(CSV · PDF · 파일명)의 시각은 표시 시간대(`MORI_DISPLAY_TZ`, 기본 Asia/Seoul). JSON API 는 UTC 그대로.

### Fixed — 보안
- 감사 원장: 로그인 실패가 입력한 아이디를 행위자로 적던 것(인증 전 입력이 원장에) → 행위자 `anonymous`, 아이디는 잘라 상세에. 원장 항목 길이 상한 · 제어문자 제거.
- 기록자: 화면의 "변경자" 입력란을 없애고 로그인 계정을 쓴다. 인증이 켜져 있으면 API 본문의 기록자 값을 쓰지 않는다.
- 내려받기: 첨부 응답은 어느 경로든 원장에 `EXPORT` 로 남는다(예전엔 증적 번들 zip 만).
- API: 모르는 `format` 400, 없는 리포트 · 통제 · 호스트 404. 로그인 · 위험 결정 · 조치 계획/예외 · 경보 분류 · 계정 호스트 연결은 모르는 필드 · 틀린 타입을 422 로 거절한다.

### Fixed — 숫자
- 자연어 질의가 닫힌 취약점까지 세던 것, `top` · `7d` 같은 질의어를 호스트명으로 잡던 것.
- 오래된 커넥터 기준 한 곳(`MORI_<SRC>_STALE_SECONDS`), 코드 리뷰는 90일. 홈 · 콘솔 현황이 탭으로 돌아오면 1분 넘은 데이터를 새로 받는다.
- 커버리지는 "지금 보고 중인 소스" 기준 한 정의. 계정 수집 호스트를 자산에 연결(`/accounts/host-links`).
- 정합성 점검 16 → 17개(Trivy 식별 흔들림).

### Fixed — 리포트
- CSV 는 모두 BOM(엑셀 한글), 같은 수식 방어 규칙(값이 `-` 하나면 그대로), 사람이 읽는 머리글 · 상태 문구 · 요청 언어.
- PDF 표가 쪽 너비에 맞고 글자가 칸 밖으로 넘치지 않는다. 머리말에 생성 시각 · 대상 기간, 끝에 작성 · 검토 · 승인 칸.
- 리포트 6종 내용 보강(자산 점검의 점검 결과 · 이유, 계정의 기본 관리자 계정, 로그 수집의 경과 · 기준, 취약점의 CVE 순서, 위험 대장의 패키지 · 설치 위치, 월간의 기간).
- 적용선언서: 상태를 정하지 않은 통제는 "미평가"(예전 "Planned"), 증적 기록은 따로 열, 한국어판.
- 통제별 증적 문서: 자산 목록이 빈 이유, Trivy 스캔 대상, "수집자" → "내려받은 사람". 개인정보 흐름 PDF 글자 잘림. 미리보기 창 첫 열 고정.

### Fixed — 화면
- 카드 라벨이 단어 가운데서 줄바꿈되던 것. 용어 통일("미확인 경보" · "알 수 없음" · 특권 칩).
- Trivy 탭 꼬리표가 호스트 수라 "취약점 N건"으로 읽히던 것 → 열린 취약점 수.
- Loki: 주소가 있는데 조회가 실패한 것을 "연동 안 함"으로 보이던 것 → 오류와 이유를 적는다.
- Zabbix: 며칠째 불가인 호스트에 "N일째 · 오류 문구"(호스트 상세 · 자산 점검 리포트). 번들 Zabbix 에 에이전트 서비스(`zabbix-agent`).

### Added — 운영
- 업그레이드 테스트(이전 릴리스 태그의 스키마 + 데이터 → 현재), 복구 리허설 테스트(pg_dump → pg_restore → 원장 체인 검증). CI 에서 실제 PostgreSQL 로 돈다.
- `/health`(admin · security)에 `version` · `build`. 배포 워크플로가 배포 전에 백업한다(실패하면 중단). CI 산출물에 SBOM(CycloneDX).
- `scripts/mori-clean-start.sh`(백업 후 DB 를 비운다), `docs/UPGRADE.md`.

### 확인하지 못한 것
- Docker 가 필요한 점검(`make check` · `make headless` · compose 로 실제 기동 · `zabbix-agent` 서비스)은 이 작업 환경에 Docker 가 없어 돌리지 못했다. CI 와 서버에서 확인한다.

## [Unreleased] — 2026-12-18 — Zabbix 에이전트 상태 · 오래된 열린 문제

QA N12 · N13. 새 화면 · 스키마 변경 없음. 다음 수집 주기에 저장된 값이 스스로 바로잡힌다(일회성 작업 없음).

### Fixed
- Zabbix 에이전트 관측: 에이전트 인터페이스가 없는 서버가 웹 시나리오로 온라인이면 `zabbix_agent_status: available` 이라 적던 것. 호스트당 관측 1건의 이름이 이제 **상태를 정한 근거**다 — `zabbix_agent_status`(`available` · `unavailable` · `unknown` · `no_interface` · `not_monitored`) / `zabbix_interface_status`(SNMP · IPMI · JMX, `available` · `unavailable`) / `zabbix_web_scenario_status`(`ok` · `failed` · `stale`). 호스트 상세 "최근 메트릭"에 한 · 영 라벨, 자산 도움말에 읽는 법.
- 서버 상태가 Zabbix 의 현재 답을 따른다: Zabbix 가 unknown 이라 해도 전에 저장된 online 이 남던 것. Zabbix 호스트 레코드는 상태의 출처(`status_authoritative`)라 unknown 도 덮어쓴다. Trivy · Fleet 질의 · 경보가 쓰는 unknown 은 전처럼 기존 상태를 못 지운다(인메모리 · Postgres 같은 규칙).
- 에이전트 판정: 에이전트 인터페이스(`type` 1)와 액티브 점검 중 하나라도 불가면 `unavailable` → 오프라인. 전에는 목록 앞쪽 인터페이스가 이겨, 에이전트가 불가여도 SNMP 가 가능하면(또는 패시브 가능 + 액티브 불가면) 온라인이었다. SNMP · IPMI · JMX 는 에이전트 정보가 없을 때만 쓴다. `host.get` 이 인터페이스 `type` 을 함께 받는다.
- 오래된 열린 문제: Zabbix 에서 아직 열려 있는 문제가 시작 시각이 7일보다 오래됐다는 이유로 알림 분류 목록 · 미확인 수 · 미트리아지 타일 · 미조치 합계에서 빠지던 것. 원천에서 열린 문제(`metrics.is_open_problem` — Zabbix, `resolved_at` 없음)는 나이와 무관하게 포함한다. 해결된 문제와 사건 기록(Wazuh 등)은 전처럼 7일 창.
- `problem.get`: 열린 문제를 먼저 따로 받는다(호출 1회 추가). `recent` 한 번으로 받으면 최근 해결된 문제가 `MORI_ZABBIX_PROBLEM_LIMIT` 을 채울 때 가장 오래된 열린 문제부터 잘리고, 그 주기에 닫힘 정리도 건너뛰었다.

### Fixed — 상태 판정 (외부 점검 NEW-01~03)
- 웹 시나리오: 수집 시각보다 5분 넘게 미래인 `lastclock`(시계 어긋남)은 성공·실패와 무관하게 알 수 없음으로 두고 경고 로그를 남긴다. 전에는 경과 시간이 음수라 "최신"으로 통과해 온라인/오프라인이 됐다.
- 웹 시나리오: `failed_step` 이 숫자 0 이어도 문자열 "0" 과 같은 성공으로 읽는다(전에는 알 수 없음). 빈 값·없음만 알 수 없음.
- "오래된 데이터" 판정: 온라인 호스트는 가용성 소스(Zabbix · Fleet)의 신선도만 본다. 전에는 Zabbix 가 오래돼도 Trivy 가 최근이면 온라인으로 남았다. 가용성 소스가 없는 호스트는 전처럼 연결된 소스 전체로 판단. 불변식 I14 도 같은 규칙.

### Changed — 데이터 정리 자동화
- API 가 부팅할 때 예전 버그가 남긴 데이터를 자동으로 표시한다: 증적 소스 없는·draft 통제의 자동 스냅샷 → 참고 기록(B3), Trivy 재스캔 중복 행 → `duplicate_superseded`(N4). 전에는 서버에서 스크립트를 돌려야 해서, 배포만 한 상태에선 "1.1.1 증적 있음 · auto 13", "해결 7366 / 30일 신규 8000" 이 그대로였다. admin API(dry-run)와 같은 판정 함수, 삭제 없음, 멱등, 감사 로그에 `system`. 로그 `[boot-cleanup]` 에 건수. 끄려면 `MORI_BOOT_DATA_CLEANUP=false`.
- 증적 재분류 API: 대상이 0건이면 감사 로그를 남기지 않는다.

### Changed — 숫자
- 오프라인 서버 수: 에이전트가 불가인데 다른 인터페이스 덕에 온라인이던 서버가 오프라인으로 바뀐다. 알 수 없음 수: Zabbix 가 더는 상태를 모르는 서버가 온라인에서 알 수 없음으로 바뀐다.
- 알림 분류 "전체" · "미확인", 대시보드 "미트리아지 경보", 심사 준비 "미조치 합계": 7일보다 오래된 열린 Zabbix 문제만큼 늘어난다. 라벨 "미트리아지 경보 (높음 이상 · 7일 + 열린 문제)".
- 결정: Zabbix 의 "에이전트 사용 불가" 문제는 그 자체로 호스트 상태를 바꾸지 않는다(트리거 이름으로 추측하지 않는다). 상태는 `host.get` 가용성이 정하고, 문제는 열려 있는 동안 경보로 계속 보인다.

## [Unreleased] — 2026-12-18 — 외부 리뷰 버그 · 숫자 정합 · 닫힌 PR #14 재적용

기능 동결 주기: 새 화면·연동 없이 버그 수정과 숫자 정의 통일만 한다.

### Fixed
- 증적 재분류: "참고 기록"으로 재분류해도 원본과 `content_hash` 를 그대로 둔다. 분류는 `classification`, 이력은 `classification_history`(해시 대상 아님)에 따로 남긴다. 전에는 재분류 뒤 해시가 맞지 않았다.
- 증적 재분류 `apply`: JSON boolean 만 받는다. 문자열 `"false"` 가 참으로 처리돼 실제 적용되던 것 → 400.
- 코드 리뷰·개인정보 증적이 재시작 뒤 컬럼 밖 필드를 잃어 해시가 바뀌고 승인이 초안으로 떨어지던 것 — `control_evidence.extra`(036)로 보존.
- 수집기 수: "보고 중" 모집단을 한 곳(`reporting_sources`)에서 정한다. 동기화 기록이 있거나 호스트가 1대 이상인 소스이고, "정상"은 그 안의 필터다.
- 코드 리뷰: 저장소별 최신 스캔만 센다. 이전 스캔의 발견은 `superseded`("새 스캔으로 대체됨")로 닫고 감사 로그(`CODE_REVIEW_SUPERSEDE`)에 남긴다. 스캔 비교는 스캔 단위로 한다.
- 호스트 위험 점수: 척도 하나(취약점 위험 행렬 최댓값, 1~9). 두 번째 계산식(`RiskScoreCalculator`)은 삭제했다. 자산 점검 보고서의 `risk_score` 열과 평균은 없어졌다.
- Zabbix 웹 시나리오: 마지막 값이 오래되면 online 이 아니라 `stale` 로 표시한다(`MORI_ZABBIX_STALE_SECONDS`, 기본 300 — 점검 주기가 5분보다 길면 올려야 한다). `033_host_status_stale.sql`.
- 증적 번들 검증 CLI: 서명을 확인하지 못했으면 "PASS — hashes only, signature NOT verified" 로 출력한다. `--require-signature` 면 종료 코드 3.
- Trivy: 다른 호스트·이미지의 보고서가 남의 취약점을 "해결됨"으로 닫던 것(범위 가드, 최신 보고서만, id 에 PkgPath).
- Zabbix: 호스트 목록이 비어 왔을 때 전부 "해결됨"으로 닫던 것.
- 배포: rsync 가 `backups/` 를 지우던 것, 복원 실패가 성공으로 보이던 것(`--single-transaction --exit-on-error`), 백업은 임시 파일에 쓴 뒤 이동.
- main CI: ruff import 정렬 7건.

### Fixed — 리포트
- 취약점 리포트 · 월간 리포트: 합계 · 심각도 · 호스트별 수는 열린 취약점만 센다(화면 · 위험 요약과 같은 수, 불변식 I3). 전에는 `total_vulnerabilities` 에 닫힌 행이 들어갔고 월간 심각도는 30일 신규 기준이었다. 닫힌 건은 "해결(기간 내) / Resolved (in period)"(최근 30일) 열 · 항목으로 따로 나온다. 리포트 JSON 의 `summary.resolved`(전체 − 열림)와 월간 `vulnerabilities.by_severity` 는 없어졌다(`resolved_in_period` · `open`).
- 재스캔 중복 취약점: 2026-12-03 이전 Trivy id 가 재스캔마다 만든 중복 행이 "해결"로 세이던 것. `vulnerabilities.resolved_reason`(037) 에 `duplicate_superseded` 로 표시하고(삭제 없음) 해결 · 신규 통계에서 뺀다. 표시는 `scripts/cleanup_duplicate_vulnerabilities.py`(`--dry-run` 확인 뒤 `--apply`, 감사 로그 `VULN_DUPLICATE_MARK`) — 배포 뒤 운영 서버에서 사람이 한 번 돌린다. `docs/GETTING_STARTED.md` §5-2.
- 월간 "30일 신규": 최초 탐지 시각 기준, 재스캔 중복 행 제외.
- 계정/권한 리포트: 디렉터리 계정(LDAP/AD)만 있던 것에 서버 · PC 로컬 계정 구획을 더했다 — 계정 탭과 같은 데이터 · 같은 이상 판정(CSV 는 첫 열 "구분 / Section"). 월간 리포트의 계정 수도 계정 탭과 같다(불변식 I15, `total_accounts` · `privileged_accounts` → `local_*` · `directory_*`). 계정 열람 역할이 아니면 월간 리포트에 로컬 계정 수치가 없다.
- 디렉터리 계정 특권 판정: MORI 역할이 admin 이거나 `-admins` 로 끝나는 그룹에 속하면 특권이다(전에는 잘 알려진 특권 그룹만). 자산 대사의 디렉터리 특권 계정 수도 같은 판정.
- 로그 수집 리포트: 미설정 소스(fleet · wazuh · host_log 등)도 "미설정 / Not configured" 행으로 나온다. 행 목록은 진단 수집기 표와 같고, 호스트 수는 서로 다른 호스트 수다. `total_sources` 는 미설정을 포함한 행 수(`not_configured_sources` 추가).
- 리포트 CSV 의 시각 열 머리에 `(UTC)`(최종확인일시 · 최종로그인 · 비밀번호설정일 · 최종동기화 · 최종성공 · 평가일시), 리포트 PDF 머리말에 "모든 시각 UTC / All times UTC".

### Fixed — 화면
- 호스트 상세 › 로컬 계정: 계정이 0건일 때 이유를 구분해 적는다. 계정은 수집됐지만 수집 호스트명이 자산명과 달라 이어지지 않은 경우 "이 자산과 연결된 계정 없음 — … (미연결 호스트: ubuntu)"(앞 3개 + "외 N", 서버 값 `unlinked_hosts` · `unlinked_total` · `inventory_hosts`). 전에는 항상 "수집된 계정 없음 (osquery push 필요)" 였다.
- 호스트 상세 › 조치현황: 줄마다 패키지 · 설치 버전(→ 고쳐진 버전)을 보인다. 같은 CVE 가 패키지마다 한 줄이라 중복처럼 보이던 것. `/dashboard/host-remediation` 항목에 `package_name` · `installed_version` · `fixed_version`.
- 호스트 상세 › 조치현황: "기타 위험" 묶음은 계획 없는 취약점 · 기한 전 계획 · 미해결 경보가 섞여 있었다 → "조치 계획 없음" · "조치 예정(기한 전)" · "미해결 경보"로 나눴다(응답 `buckets.other` → `no_plan` · `planned` · `alerts`, 합계는 그대로).
- 독(질의 · 도움말 단추): 행 상세 · 경보 처리 패널이 열린 동안 숨긴다. 패널 왼쪽에 붙어 목록 표를(좁은 화면은 패널 바닥 단추를) 가리던 것. 독에서 연 패널(질의 · 도움말 · 진단)은 그대로. `/ui` · `/admin` 공통.
- 경보 처리: 상태를 바꿔도 바로 저장하지 않는다. 상태 · 담당자 · 메모를 [저장] / [저장 후 다음] 한 번에 저장한다(요청 1건 · 처리 이력 1건). 저장하지 않고 닫거나 넘기면 버릴지 묻는다. 전에는 상태 변경 즉시 저장 + [저장] 으로 이력이 2건 남았다. 도움말에 저장 시점 · 상태 배지 읽는 법.

### Security
- 증적 승인: 검토·승인된 통제를 수정으로 우회하던 것 차단(400), 해시는 서버가 계산, 직무 분리 강제, 승인본에 든 증적 삭제는 409. 승인 시점 스냅샷 보관(034)과 검증.
- 감사 체인: 앞부분 삭제 감지(`full` 검증), append-only 트리거(035), 기록 실패분은 보류 목록에 두고 검증 응답의 `unpersisted` 로 드러낸다. 거버넌스 이벤트 기록 실패는 503.
- 역할 검사: 경보·사고·취약점 조치 계획·자산 새로고침 API 가 해당 탭 권한을 요구한다(전에는 로그인만 하면 됐다 — 일부 역할은 이제 403). 탭 권한은 재시작 뒤에도 유지. 세션 만료를 요청마다 확인.
- LDAP: 디렉터리에서 사라진 계정의 권한 회수, LDAPS 인증서 검증(`MORI_LDAP_CA_FILE` — 사설 CA 면 지정해야 한다), 가입 승인은 admin 전용·임의 비밀번호.
- 자산 새로고침 30초 쿨다운(429), OIDC JWKS 재조회 60초 제한.
- 이미지에서 pip 제거(setuptools CVE-2025-47273 HIGH).

### Changed
- 경보 스냅샷은 최근 `MORI_ALERT_WINDOW_DAYS`(기본 90)일만 읽는다. 미해결 경보와 코드 리뷰 발견은 기간과 무관하게 읽는다.
- pip-audit 가 CI 에서 실제 게이트가 됐다.

### Changed — 숫자 단일화
화면의 숫자는 모두 `services/metrics.py` 한 곳에서 계산한다. 같은 이름의 숫자가 화면마다 다르던 곳을 맞추면서 아래 값이 바뀐다.

호스트 · 수집 소스
- 자산 화면 PC/서버 목록: 같은 호스트명은 1대로, 호스트 1대는 한 종류로 센다. 옛 host_id 행과 양쪽에 걸친 호스트의 PC 쪽 행이 빠져 수가 줄 수 있다.
- 보고하는 소스가 모두 오래된(stale) 호스트는 온라인이 아니라 stale 로 표시한다. 보고서도 같다.
- 동기화 이력 없이 호스트만 있는 소스의 상태는 `inactive` 가 아니라 `unknown`.
- "수집 레코드" → "불러온 레코드"(누적이 아님) / "Loaded records".
- 호스트 위험 요약: 같은 호스트명은 한 줄, 경보 · 취약점 수는 그 호스트명 전체를 합산.
- 계정–자산 대사와 "접속기록 미수집 서버"는 host_id 가 아니라 호스트명 기준(수가 줄 수 있다).

증적 · 심사 준비
- 커버리지는 검토 완료 통제만 센다.
- 준비율 % = 통과 ÷ 전체 점검(서버 값).
- 부팅 때 저장된 `content_hash` 를 다시 찍지 않는다. `evidence-freshness.integrity.hash_mismatches` 로 불일치 기록을 노출.
- `/evidence` 에 필터를 주면 최근 5000건에서 **거른 뒤** limit 를 건다.
- 증적 공백 계산 중 대사 오류는 0 이 아니라 503.
- SoA "증적 연결" → "증적 소스 지정" / "Evidence source set"(카탈로그에 소스가 적힌 통제 — 증적 기록 유무와 다름).

경보 · 취약점 · 조치
- "미트리아지 경보" 타일과 미조치 합계는 **미확인**만 센다(검토 중 제외 — `reviewing_alerts` 로 따로). 타일이 전체 미확인보다 클 수 없다.
- "24h 경보"는 코드 리뷰 발견을 빼고 센다. 호스트별 표의 열은 "경보 24h (전체 심각도)".
- 날짜 경계 하나로 통일: 계획 기한 · 예외일은 **그날(UTC)까지 유효**, 다음 날부터 지남. 브라우저 현지 날짜로 판정하던 조치 화면도 같다.
- "기한 초과"(증적 공백 · PDCA)에 **예외가 만료된** Trivy Critical/High 가 들어간다.
- CVE 에 계획 · 예외가 없으면 호스트 단위 조치 계획 · 담당자 예외를 적용한다 — 미조치 · 예외 만료 임박 · 위험 점수 상향에 모두 반영.
- 코드 리뷰 미조치는 레포별 최신 스캔 기록을 따른다. 최신 스캔이 0건이면 이전 스캔의 발견은 미조치가 아니다.
- Trivy 만 세는 숫자는 라벨에 밝힌다: "Trivy 취약점", "치명 (Trivy)", "매우높음 위험 (Trivy)". 자산 표의 호스트 위험점수는 모든 소스 기준(서버 값)이라 Trivy 탭에서도 다른 표와 같다.
- 위험 매트릭스 칸의 "기본 수용"은 칸 전체가 아니라 건별 판정의 합 "기본 수용 k".
- 계정 탭 "특권" → "특권 (로컬 계정)" / "Privileged (local)".
- 감사 로그: "통합 이력 n건 (출처별 최근 창 기준)" 과 "행동 로그 n건 해시체인 검증" 은 다른 모집단임을 문구로 구분.

보고서(내려받는 산출물의 값이 바뀐다)
- 취약점 보고서: 심각도 분포 · 호스트별 수 · 영향 호스트는 **열린 취약점만**, 호스트명 기준.
- 위험 대장: 화면과 같은 계산 — 만료된 예외의 위험 상향이 반영된다.
- 자산 점검 · 월간: `total_hosts` 는 호스트명 기준, `unknown` 에 stale 포함, 정상 소스 수는 오래된 소스를 뺀다.
- 지표 응답의 시각은 모두 UTC `…Z`(전에는 `+00:00` 이 섞여 있었다). 저장된 증적 기록은 그대로다.

### Added
- `scripts/mori-consistency-check.sh`: 실행 중인 인스턴스에서 화면 간 숫자 불변식 16개를 읽기 전용으로 점검(종료 코드 0/1/2). `docs/GETTING_STARTED.md` §5-1.

### Docs
- `docs/METRICS_MAP.md`: 화면 숫자 122개의 계산 위치·정의·중복·불변식 현황, §6 해결 현황(최종).

## [Unreleased] — 2026-12-04 — 재점검

### Fixed
- CSP 가 `/redoc` 을 깨뜨리던 문제("Something went wrong"): ReDoc 의 blob 워커(`worker-src 'self' blob:`) · Google Fonts · 로고를 허용. UI 시나리오 64 가 `/redoc` 렌더도 확인.
- README 3단계(증적 승인 화면 경로)가 main 에 빠져 있던 것 반영 — PR #12 가 이미 병합된 #11 브랜치로 들어갔다.

## [Unreleased] — 2026-12-03 — 보안 보완 8건 · 증적 승인 화면 · 배포 설정 누락

### Security
- 보안 헤더(모든 응답, 401/302 포함): CSP 1단계(frame-ancestors 'none' · object-src · base-uri · form-action · 외부 리소스 차단 — 인라인 스크립트 때문에 'unsafe-inline' 은 아직 남김), X-Frame-Options DENY, nosniff, Referrer-Policy, HTTPS 일 때 HSTS.
- 세션 토큰: `secrets.token_urlsafe(32)` 로 만들고 DB(ui_sessions)엔 SHA-256 만 저장. 기존 평문 토큰 행은 `030_session_token_hash.sql` 이 지운다(다시 로그인 1회).
- 가입 승인 로컬 계정: 비밀번호를 scrypt 해시로만 보관하고 settings 로 영속 → 재시작해도 계정이 남는다. 초기 비밀번호도 `secrets` 로 생성.
- 운영 모드: `/docs` · `/openapi.json` · `/redoc` 는 로그인 뒤, `/metrics` 는 로그인 또는 `MORI_METRICS_TOKEN`(Bearer). 데모 모드는 그대로.
- OIDC 허용 목록: 숫자 항목은 `repository_id` / `repository_owner_id` 로 비교(이름 재사용 탈취 방지). 이름 항목은 계속 받되 경고 로그.
- CSRF: Origin 이 `null` 이거나 파싱 불가면 교차 출처로 차단.
- 웹훅: 사설 · loopback · 링크로컬(169.254 메타데이터) 주소면 등록 · 전송 거부. 사내 웹훅은 `MORI_WEBHOOK_ALLOWED_HOSTS`.
- CSV 수식 인젝션은 이미 서버(`csv_export._defuse` · SafeWriter) · 화면(`_csvCell`) 모두 막고 있어 변경 없음.

### Fixed
- `docker-compose.yml`: MORI 서비스가 `.env` 를 `env_file` 로 받는다 — 목록에 없던 변수(`MORI_COOKIE_SECURE` · OIDC 허용 목록 · Zabbix write-back · NLP 키 등)가 `.env` 에 적어도 컨테이너에 안 들어가 조용히 무시됐다.
- `mori-start-demo.sh`: `.env` 를 읽기 전에 API 주소를 정해 `MORI_API_PORT` 를 바꿔도 18000(다른 스택일 수 있음)에 로그인하던 것.
- `mori-zabbix-demo-problem.sh` · `mori-zabbix-template.sh`: worker 컨테이너 이름이 `mori-soc-` 고정이라 다른 compose 프로젝트의 데모가 남의 worker 에서 돌던 것.
- UI 시나리오 22: 수집기 수를 5 로 고정하던 것(ldap 소스 추가로 6) → API 의 source_coverage 수와 비교.

### Added
- 증적 승인 화면: 통제 › 수기 증적 패널에 승인 상태 배지 · 이력 · [검토 완료로 표시](admin·security) · [승인](admin) · [반려]. 전에는 API 로만 할 수 있었다.
- UI 시나리오 64: CSP 를 켠 채 /ui · /admin 모든 탭 · /docs 에서 위반 0 건 확인(다른 시나리오는 playwright eval 때문에 bypass_csp).

## [Unreleased] — 2026-12-03 — CI 복구 · 첫 화면 흐름 · 증적 번들 검증 CLI

### Fixed
- CI `tests`: 감사로그 해시체인 e2e 테스트의 fixture 시각을 실 기록기와 같은 UTC `Z` 형식으로(운영 체인은 정상 — `+00:00` 으로 넣은 fixture 만 TIMESTAMPTZ 왕복 후 해시가 달라졌다).
- CI `headless`: Python 3.10 인 playwright jammy 컨테이너 대신 러너 + Python 3.12 (`pip install -e .` 가 `>=3.12` 에서 막히던 것).
- CI `build`(Trivy): 이미지 빌드 때 `apt-get upgrade` — 베이스 이미지의 perl-base CRITICAL 3건(수정판 있음) 제거.
  게이트가 SARIF 출력이라 `severity: CRITICAL` 이 무시되고 HIGH 이하 수정판(pip 내장 setuptools 등)에도 실패하던 것 → `limit-severities-for-sarif`.

### Fixed (compose)
- `docker-compose.yml` 이 `MORI_EVIDENCE_SIGNING_KEY` 를 mori-api 로 넘기지 않아 compose 배포에선 증적 ZIP 서명이 늘 꺼져 있었다 → 전달 + `.env.example` 에 항목 추가.

### Added
- `scripts/capture_flow_gif.py` — 샘플 데모에서 4단계 흐름을 실제로 돌려 `docs/demo/mori-flow-{ko,en}.gif` 생성(README 첫 화면).
- `scripts/verify_evidence_bundle.py` — 내보낸 증적 ZIP 을 MORI 서버 없이 검증(파일 해시 · 추가 파일 · 키가 있으면 HMAC 서명). 종료코드 0 통과 / 1 변조 / 2 매니페스트 없음.

### Docs
- README(EN/KO) 첫 화면: 큰 제품명 · 추상 흐름 대신 "Zabbix 경보 → 담당자 판단 → 통제 증적 승인 → 번들 검증" 4단계 표(어디서 · 무엇이 남는지). 데모 GIF 포함.

## [Unreleased] — 2026-12-03 — 2차 점검 수정 (보안 · 성능)

### Security
- 비밀번호가 있는 로컬 계정(admin 등) 이름은 LDAP 로 인증하지 않는다 — 디렉터리에 같은 uid 를 만들어 admin 역할을 가로채던 경로 차단.
  LDAP 를 켰을 때 바인드 비밀번호가 `admin`·`mori` 등 기본값이면 운영 부팅 거부. phpLDAPadmin 은 `127.0.0.1` 에만 연다.
- 자산 담당자·중요도·예외 기한 저장/삭제는 admin·security 전용(삭제도 감사 기록).
- 알림 분류·사고·조치계획: 그 탭 권한이 있는 사용자만 쓰기, 처리자는 본문 `actor` 가 아니라 로그인 사용자(Zabbix ack 코멘트 포함).
- 위험평가 조회·위험 요약·위험 대장 보고서는 admin·security 전용, 계정 권한 보고서는 계정 열람 역할 전용(보고서 목록에서도 숨김).
- 호스트 특권 계정 목록은 계정 열람 역할 또는 admin·security 가 지정한 그 호스트 담당자만.
- 무인증 `/health` 는 상태·DB 도달 여부만(약한 기본값 목록·DB 오류 원문은 admin·security 에게만). `/health/ready` 오류 원문 제거.
- 길이 없는 chunked 본문 거부(411), 가입 신청은 분당 10회·대기 500건·필드 길이 상한.
- 증적 승인: 클라이언트가 보낸 PDF 해시를 받지 않음, 직무분리(SoD) 설정 시 검토자 본인 승인 금지(거버넌스와 같은 설정).
- 웹훅은 리다이렉트를 따라가지 않음, `docs_url` 은 http(s)·사이트 경로만.
- 엔드포인트·계정 수집 스크립트는 공유 `/tmp` 대신 실행 전용 임시 폴더 사용(심어 둔 패키지가 root 로 설치되던 경로 차단).

### Performance
- 조회 스냅샷 캐시 기본 10초(`MORI_QUERY_CACHE_TTL`, 0 이면 끔) — 홈 화면 1회에 DB 전체 로드 ~6회였다.
- 스냅샷에서 화면이 안 쓰는 원본 JSON(`raw_payload`·`result_json`) 제외(code_review 알림만 유지).
- `/alerts` 는 최근 7일(`?days=` 최대 90) + 검토 중 알림만. `/health` 는 무인증일 때 DB 전체 로드 안 함.
- 자산·최근 활동·증적 공백·증적 신선도 계산의 반복 전체 탐색 제거, 승인 이력은 쿼리 1회.
- 정기 증적 스냅샷은 화면 요청 대신 백그라운드에서, 여러 API 프로세스 중 하나만(advisory lock).
- 조회 저장소 DB 연결 풀(`psycopg[pool]`, `MORI_DB_POOL_MAX` 기본 10). 자산 감사 기록 메모리 사본은 최근 2000건(조회는 DB 전체).

## [Unreleased] — 2026-12-02 — 전체 점검 수정 (보안 · 해시체인 · 수집 정합성)

### Security
- 운영 모드(`MORI_DEMO_MODE=false`/`MORI_PROFILE=production`)에서 역할별 데모 계정(`security/monitor/auditor/helpdesk`, 비밀번호 1234) 제거 — admin 만 남는다.
- GitHub OIDC 인제스트는 `MORI_OIDC_ALLOWED_REPOS` 또는 `MORI_OIDC_ALLOWED_OWNER` 필수(둘 다 비면 401).
- 위험평가·위험 예외 저장/해제는 admin·security 전용, 기록 행위자(`*_by`)는 로그인 세션 사용자로 확정(본문 위조 무시).
- 로그인 잠금·요청 제한이 `X-Forwarded-For` 를 믿지 않는다(프록시 뒤에선 uvicorn `--forwarded-allow-ips`).
- LDAP 로그인/계정 관리의 uid 를 안전 문자로 제한(필터·DN 인젝션 차단), 로컬 비밀번호 상수시간 비교, 빈 비밀번호 항목 로그인 불가.
- LDAP 사용자 역할 변경·삭제·비밀번호 재설정 시 그 사용자의 기존 세션 즉시 폐기.
- `MORI_SESSION_BACKEND=postgres` 세션은 매 요청 DB 기준 판정 — 다른 인스턴스의 로그아웃·폐기가 즉시 반영.
- `/ingest/*` 세션 폴백은 admin·security + Origin(CSRF) 검사, 토큰은 상수시간 비교. 감사로그 POST 는 UI 이벤트(`TAB_SWITCH`·`QUERY`·`INTERPRET`)만 허용.
- 자산 CSV 수식 인젝션 방지, 증적 번들 ZIP 경로 탈출 방지, 키를 가진 검증자에게 미서명 매니페스트는 실패.

### Fixed
- Postgres 감사로그 체인 검증이 항상 실패하던 문제(저장 `...Z` vs 조회 `+00:00` 시각 형식) — 거버넌스 이벤트도 DB 세션 TZ 무관하게 UTC 로 읽는다.
- 동시 요청 시 감사로그·거버넌스 체인이 같은 prev_hash 로 갈라지던 경합(프로세스 내 잠금), 거버넌스 체인 검증이 앞 2000건만 보던 문제.
- 감사 기준일(as-of) 조회가 날짜만 주면 당일 변경을 빠뜨리던 문자열 비교 → 시각 비교(통제·점검 공용 `replay_history`).
- 활성(불변) 프레임워크 버전에 카탈로그 재import 로 통제가 추가되던 문제.
- LDAP 동기화가 Postgres 저장 미지원·`source_syncs` 제약으로 worker 를 종료시키던 문제(`schema/029`), 폴러 1개 실패가 worker 전체를 죽이지 않게.
- Trivy 가 스캔마다 중복 행을 만들고 취약점이 영원히 열려 있던 문제 — 안정 id + 재스캔에서 사라진 건 `resolved_at` 마감, 화면 집계는 미해결만.
- Zabbix: 워커 공백 동안 해결된 알림 마감, 매 주기 로그인 세션 로그아웃, 호스트 limit 도달 경고, write-back 세션 만료 시 1회 재로그인.
- Wazuh(neutral) 알림이 기존 서버 대신 유령 호스트를 만들던 문제 — 매퍼를 저장된 host_aliases 로 시딩.
- 수집 사이클을 단일 트랜잭션·단일 연결로(엔티티당 연결 제거, 부분 저장 방지), worker 리더 락 연결 끊김 감지·재획득, 부팅 스키마 적용 advisory lock.

### Changed (후속)
- 화면: 조치 예외 메뉴·일괄 예외 단추는 admin·security 만 표시. 작성자/평가자 칸은 읽기 전용(서버가 로그인 사용자로 기록하는 값을 그대로 보여 줌).
- 해시체인(감사로그·거버넌스) append 를 저장소 수준 advisory lock 으로 직렬화 — API 를 여러 프로세스로 띄워도 체인이 갈라지지 않는다.
- 단독 폴러(`--profile pollers`)는 소스별 advisory lock 을 쥔 동안만 폴링하고, 통합 worker 는 단독 폴러가 쥔 소스를 건너뛴다(이중 폴링 방지).
- Postgres 세션 판정의 DB 확인을 토큰별 5초 캐시 — 타 인스턴스의 로그아웃·폐기는 최대 5초 뒤 반영.
- Zabbix 호스트는 id 목록 → `MORI_ZABBIX_HOST_LIMIT` 묶음 단위 상세 조회(한도에서 잘리지 않음).
- Fleet 취약점도 상세(software 목록)를 온전히 받은 호스트 범위에서 재수집에 없으면 `resolved_at` 마감.
- 세부점검 매칭이 ISO 통제 id(`A.5.1` → 저장형 `a.5.1`)를 찾는다.
- 증적 승인 스냅샷 upsert 는 DB 에서 `approved→superseded` 표시만 허용(그 외 상태 덮어쓰기 불가).
- **데모 모드 판정 단일화**(`mori_soc._env.production_mode`) — 데모 = `MORI_DEMO_MODE` 미설정/참 이면서 `MORI_PROFILE≠production`.
  데모 계정(1234) 생성·로그인 화면 '데모 환경' 띠·`/design/components` 미리보기·스키마 fail-fast 가 모두 같은 판정을 따른다
  (예전엔 미설정이면 1234 계정은 있는데 데모 띠는 없었고, `MORI_PROFILE=production` 이어도 띠·미리보기가 열렸다).
- **데모에서 이번 수정이 보이게** — 관리 콘솔 › 통합 이력 로그 상단에 감사로그 해시체인 검증 줄(정상/깨짐·위치).
  샘플 데이터에 워커 공백 중 해결된 Zabbix 알림(al-09)·재스캔에서 사라진 취약점(v-09 trivy·v-10 fleet, 해결)·LDAP 수집 상태 추가.
  `mori-start-demo.sh` 는 인증 켜진 데모에서도 로그인 쿠키로 사고·분류를 시드하고, security 계정으로 위험평가·수용·예외를 기록(행위자=로그인 사용자).
  위험 요약·위험 등록부는 해결된 취약점을 빼고 센다.

### Removed
- 루트 일회용 하네스 `_routes_snapshot.py`·`_routes_baseline.json`·`_verify_templates.py`·`_scan_i18n_gaps.py`.

## [Unreleased] — 2026-07-20 — 전 UI 토스(Toss) 스타일 개편 (진행 중)

### Changed
- **전 UI 토스 디자인 언어 이관** — 그레이 앱 배경(#f2f4f6)+흰 카드 부양, 소프트 섀도, KPI 빅넘버
  (tabular-nums), 필형 상태칩, 슬림 탭. `dashboard.css`·`console.css` 재작성(클래스명 100% 보존 →
  마크업·JS·라우팅·i18n 무손상).
- **6색 = 상태 규율 유지, 값만 토스로 교체** — 파 `#3182f6`·위험 `#f04452`·완료 `#15c47e`·주의 `#f5a623`·
  잉크 `#191f28`·배경 `#f2f4f6`. JS/템플릿 인라인 hex 스윕(dashboard.js 959개 등), 6색 밖 잔재·장식
  그라디언트 전면 제거. 보조 텍스트를 회색(#8b95a1)으로 위계 복구.
- **증적 PDF/SVG 토스 팔레트** — 개인정보 처리흐름표·SoA·공용 PDF(`pdf.py`·`data_flow.py`·`soa.py`)
  색을 토스 중성색으로(흐름표 6색 의미매핑 수집파·저장초·이용노·파기빨 보존).
- **Swagger 기능별 분류 + 토스 테마 `/docs`** — `openapi_tags` 16개 그룹 설명·논리순서(핵심 통제·증적 →
  버티컬 → 증적소스 → 운영) + `swagger_ui_parameters`(docExpansion none·filter). `docs_url=None` + 커스텀
  라우트로 토스 CSS 주입(topbar 숨김·method별 6색·라운드 카드·시스템 폰트). openapi.json/redoc 무손상.

### Added
- **번들 Zabbix 모리답게** — 공식 rebranding(`deploy/zabbix/brand.conf.php`: MORI 로고 SVG·푸터·헬프)
  zabbix-web 마운트 + 라이트/다크 토스 액센트 CSS(`mori-accent.css`, 색 주입은 옵트인). 외부 Zabbix 제외.
- **대시보드 토스 IA** — 요약 KPI를 위험 히어로보다 위로, '오늘의 작업 큐'(액션)를 인프라(상태)보다 앞으로,
  최상단 패널-편집 크롬 최소화(드래그 안내·크기 초기화는 편집 박스로).
- **로그인·가입 페이지 토스 통일** — 파란 라운드 로고 마크·시스템 폰트·서피스 입력·소프트 섀도.
- 공용 컴포넌트(공통화): `.stat-mini`(미니 통계 타일 ×10)·`.detail-link`(상세 링크 ×4)·`.dl-pill`
  (CSV/PDF/ZIP 다운로드 필 ×6) — 반복 인라인 스타일 대체.
- 심사 준비 준비율 링 상시표시(데이터 0건이어도 토스 링 + 빈 상태 카피).
- 심사 준비 리포트 다운로드 · 관리자 시스템 진단을 접이식 `<details>` 드로어로(운영 우선), 공용 셰브런
  어포던스. 입력·셀렉트 배경 토스 서피스 정합(50개).
- 회귀 가드 테스트: `test_toss_palette.py`(6색 밖/구팔레트/그라디언트 유입 차단 — UI + 증적 PDF 생성기),
  `test_openapi_tags.py`(라우트 태그 그룹 메타 완전성), `test_swagger_docs.py`(토스 `/docs` 200 + 태그 순서 런타임).
  **전체 512 테스트 그린**(fastapi/reportlab venv 설치 후 실행).

### 남은 작업 (정직 표기)
- 뷰별 "한눈에" 정보설계(IA) 재구성은 **부분 완료** — 색·컴포넌트·주요 접이식 IA는 반영, 각 뷰의 세밀한
  카드/열 레이아웃 재배치는 브라우저 눈검증(디자인 판단)이 필요해 남김. 계획: `docs/redesign-toss-plan.md`.

## [0.6.0] — Control-to-Evidence 운영 플랫폼 + 감사 무결성 강화

### Added
- **통제 운영 플랫폼**(Framework/Version/ControlDefinition/OrganizationControl/AssuranceCycle/
  CycleControl/EvidenceContract/EvidenceMapping) + 버전 diff·운영주기 마이그레이션·as-of 재현·
  crosswalk·overlay·**append-only 이벤트 원장(hash chain)**. `docs/CONTROL_GOVERNANCE.md`.
- 15개 증적 신뢰·감사 실사용 로드맵(provenance·재현성·스캔 diff·증적 승인/불변·Gap 워크플로·
  개인정보 흐름 완성·신선도·범위 커버리지·위험기반 표본·Gap 기한·월별 변경 리포트).

### Changed / Fixed
- **버전 단일화**(version.py), FastAPI app version 0.2.0→0.6.0.
- CSV 수식 인젝션 무력화, starlette 9개 CVE 패치(fastapi 0.139.2).
- 거버넌스 감사 무결성: content_hash 안정성·버전 상태기계·참조 검증·no-op 방지·진짜 마이그레이션.

## [v0.18.8-alpha.1] — 2026-07-10 — 서버자산·취약점 요약을 대시보드 패널로 복원

### Changed
- **서버 자산 현황(Zabbix)·취약점 현황(Trivy) 요약을 대시보드 패널로 이동** — PC 자산(Fleet) 패널과
  동일한 패턴으로 대시보드에 배치(전체/온라인/오프라인, 영향호스트/전체/Critical/High) + "자산 현황에서
  상세 →" 링크. 자산 탭의 중복 요약 그리드는 제거. 대시보드 로더(`loadFleetStatus`)가 값 채움.
  (동시 편집 중 유실됐던 작업을 백업에서 라이트테마·최신 코드 위에 재이식.)

## [v0.18.7-alpha.1] — 2026-07-09 — Trivy 표 정리: Critical·최근CVE 컬럼 제거 + 담당자 이동 + 행 더블클릭

### Changed
- **메인 취약점 표에서 Critical·최근 CVE 컬럼 제거** — 두 정보는 상세 팝업(Critical 소계·CVE 목록)에
  이미 있어 표를 간결화(호스트·위험점수·합계·담당자·탐지일).
- **담당자 컬럼을 탐지일 바로 앞으로 이동.**
- **호스트 행 더블클릭 → 취약점 상세 팝업**(기존 합계 버튼 클릭도 유지).

## [v0.18.6-alpha.1] — 2026-07-09 — Trivy: 호스트별 조치계획/예외 → 팝업 일괄 설정

### Changed
- **메인 취약점 표에서 호스트별 "조치 계획"·"조치 예외" 컬럼 제거** — 표를 간결하게.
- **CVE 상세 팝업에 전체선택 + 일괄 설정** — 헤더 체크박스(전체선택)·행별 체크박스로 CVE를 골라
  "일괄 조치 계획"·"일괄 조치 예외" 한 번에 적용(선택 건수 표시). 저장은 선택 CVE마다
  `PUT /vulnerabilities/{id}/plan|exception`을 순회, 성공/실패 건수 안내. 개별 CVE 편집도 그대로.

## [v0.18.5-alpha.1] — 2026-07-09 — Alert Triage: 소스 클릭 링크 · 최근 10건 · 30초 자동새로고침

### Changed
- **소스 배지 = 링크** — 소스 아래 별도 링크를 없애고 소스 배지 자체를 누르면 원본(Zabbix 이벤트/
  Wazuh/Fleet 콘솔)으로 이동(`_alertSourceUrl`). URL이 설정된 소스만 링크.
- **최근 10건만 표시** — 24시간 경보 중 최신 10건만 보여주고, 나머지는 "각 플랫폼(Zabbix·Wazuh)에서
  확인" 안내문 노출.
- **30초 자동 새로고침** — Alert Triage 탭이 활성일 때 30초마다 `/alerts` 재조회(`_triageAutoRefresh`).
  Zabbix에서 문제가 해소되면 "소스 해소" 배지가 자동 반영됨. 트리아지 편집 모달이 열려 있으면 스킵,
  탭을 떠나면 타이머 자동 정리.

## [v0.18.4-alpha.1] — 2026-07-09 — 어드민 콘솔도 슬림 상단바로 통일

### Changed
- **어드민 콘솔 큰 타이틀 제거** — "MORI 점검·통제 운영 콘솔" 히어로를 없애고 대시보드와 동일한
  슬림 상단바(브랜드 "MORI 콘솔" + 탭 + 우측 액션)로 통일. 개발용 링크(API 문서·Health/Dashboard/
  Catalog JSON)와 Query Guide는 계정 메뉴로 이동해 상단을 정리. (탭 CSS·토스 상단바 스타일을 어드민
  스타일 블록에도 추가)

## [v0.18.3-alpha.1] — 2026-07-09 — 대시보드 헤더 → 토스식 슬림 상단바 (타이틀 제거)

### Changed
- **대시보드 큰 타이틀/인트로 제거** — "MORI 보안 점검 현황" 히어로(제목·소개문·환영문)를 없애고,
  토스증권처럼 **브랜드 + 탭 + 우측 액션(포털·새로고침·계정)** 을 한 줄 슬림 상단바(`.topbar`)로 통합.
  스크롤 없이 KPI·데이터가 바로 보임. 사용자명은 우측 계정 버튼에 표시. (모바일은 하단 탭 유지)

## [v0.18.2-alpha.1] — 2026-07-09 — 상단 여백 축소 (토스식 컴팩트 헤더)

### Changed
- **상단 크롬 세로 공간 축소** — 스크롤 없이 데이터가 보이도록 히어로/탭을 컴팩트하게:
  히어로 제목 30→22px, 상단 패딩 28→16, 히어로/탭 하단 여백 축소, 포털 링크·환영문 소형화,
  탭 버튼 패딩·글자 축소, KPI 타일 패딩 24→16. (콘텐츠 카드 여백은 유지)

## [v0.18.1-alpha.1] — 2026-07-09 — 글리프·특수문자 정리 + 카드/여백 단순화 + 자연스러운 카피

### Changed
- **글리프 제거** — 화살표·캐럿(◀ ▶ ▾ ▴ ↗ ↔)까지 모두 제거. 페이징은 "이전/다음" 텍스트로,
  토글·딥링크 화살표는 삭제(색·밑줄로 대체).
- **특수문자 정리** — 필수 표시 별표(`*`), 장식용 `&`, 엠대시(`—`) 제거·정돈(코드 내 연산자·정규식은 미접촉).
- **토스식 카드/여백** — 카드 그라디언트·강한 그림자 제거 → 단색 표면 + 아주 옅은 그림자,
  radius 20·padding 24 로 여백↑, 카드 간격 20, 헤더/타이틀 letter-spacing 정돈.
- **자연스러운 한국어 카피** — 주요 설명문의 번역체·문서투(~됩니다)를 친근한 구어체(~요)로 다듬고
  전문용어·괄호 설명을 덜어냄. 이모지 제거로 깨졌던 문장("기한 초과는 로 표시…") 복구.

## [v0.18.0-alpha.1] — 2026-07-09 — 디자인 통일: 단일 액센트 + 이모지 제거

### Changed
- **색상 통일** — 흩어져 있던 스카이/시안/틸/블루/보라 등 액센트 계열을 **단일 액센트
  `#38bdf8`** 로 수렴. 의미색은 위험 `#f87171`·경고 `#fbbf24`·정상 `#4ade80` 각 1색으로,
  슬레이트 근접값도 정규화(고유 색 30여 종 → 지배 팔레트 = 액센트1+의미3+슬레이트). 다크 테마 유지.
- **이모지 전면 제거** — 탭·헤더·버튼·상태 표시의 이모지(약 1,000개)를 모두 제거하고, 상태는
  기존 색 배지(CSS)로만 표현. 닫기 표시는 `×` 로 정리, 빈 아이콘 슬롯은 `:empty` 로 숨김.
  화살표·캐럿(◀ ▶ ▾ ↗ ↔) 등 기능성 글리프는 유지. 로그인·대시보드·어드민 전 페이지 적용.

## [v0.17.5-alpha.1] — 2026-07-09 — 전체 증적 한방에 ZIP 다운로드

### Added
- **전체 증적 ZIP** — 통제 카탈로그 상단 버튼 하나로 전 통제의 증적 문서를 **폴더별로 묶어
  ZIP** 다운로드. `{프레임워크}/{통제ID}_{제목}/evidence.pdf`+`evidence.csv` 구조 + 루트 `INDEX.csv`
  (통제·자산수·증적수 목록). `GET /controls/evidence-bundle.zip?scope=mapped|all` (admin·security).
  기본 scope=mapped(증적 소스 또는 문서화 증적이 있는 통제만), scope=all은 전 통제. 파일명 UTF-8.
  (개별 통제 상세에서 PDF/CSV 단건 다운로드는 그대로.)

### Added
- **Compliance PDCA "미조치 / 기한 초과 항목" 표에 페이징** 적용(`_pgApply`, 기본 10 · 10단위 ·
  최대 100). 23건처럼 길어질 때 화면이 늘어지지 않도록. (기존 자산/계정/인시던트 표와 동일 페이저)

## [v0.17.3-alpha.1] — 2026-07-09 — 증적 문서 다운로드(표) + 증적 목록 접기

### Changed
- **증적 다운로드를 '통제 팩' → '증적 문서'로 재설계** — 취지·매핑 등이 섞인 팩 대신,
  **증적만** 깔끔한 표로: **자산 인벤토리 표**(호스트명·IP·상태·소스, 실제 호스트 전부) +
  **문서화된 증적 표**(일자·유형·제목·수집자·참조). CSV는 섹션형(엑셀 2표), PDF는 스타일 테이블.
  `evidence_document_csv/pdf`. 화면 접기와 무관하게 **다운로드는 항상 전체**.
- **증적 목록 UI 접기** — 통제 상세의 수기·자동 증적이 많아도 **처음 3건만** 보이고 나머지는
  **"더보기 (N)"**, 긴 자동 스냅샷 본문은 **▾내용** 으로 접힘. (다운로드 문서는 전체 유지)

## [v0.17.2-alpha.1] — 2026-07-09 — 증적 스냅샷 상세화 + 정기 자동 스냅샷(admin 설정)

### Added
- **정기 증적 스냅샷 (admin 설정 — off/daily/weekly/monthly)** — 통제 카탈로그 관리 바에서
  주기·범위(증적 있는 통제만/전 통제)를 admin이 자유롭게 설정. **부팅 시** 도래 여부를 확인해
  일괄 스냅샷(재기동으로 월간 트리거 커버) + **열람 시 lazy 트리거**(장기 무재기동 서버 대응).
  **"지금 일괄 스냅샷"** 수동 실행 버튼도 제공. `GET/POST /controls/evidence-snapshot/config`,
  `POST /controls/evidence-snapshot/run` (admin). `evidence_snapshot_schedule|scope|last_run` 영속.

### Changed
- **자동 스냅샷 상세화** — 러프 요약 → **상세값 캡처**: 통제 취지·증적 힌트·이행상태 + 라이브
  증적의 **실제 호스트 목록**(‘수집 자산 3’이 아니라 hostname·IP·상태를 직접 나열, Fleet/Zabbix
  실인벤토리만) 을 구조화 저장. 크로스매핑·심사 결함은 증적 본문에서 제외(증적 성격 아님).
  단건/일괄 스냅샷 공통.

## [v0.17.1-alpha.1] — 2026-07-09 — 실증적 자동 증적 스냅샷

### Added
- **실증적 자동 기록 (원클릭 스냅샷)** — 통제 상세의 휘발성 라이브 집계(Fleet 자산 수·Zabbix
  경보/모니터링·크로스매핑 등)를 **날짜 찍힌 증적 레코드로 자동 생성**. 수기 타이핑 없이
  "이 날 이만큼의 증적이 있었다" 시점 증거를 박제. `POST /controls/detail/{id}/evidence-records/auto`
  (admin·security). 증적 레코드에 `source`(manual|auto) 구분 추가(`schema/011` 자가치유 ALTER),
  UI에 자동 배지, CSV `kind=auto` 로 표기.

## [v0.17.0-alpha.1] — 2026-07-09 — 통제 카탈로그 편집 · 법령 NLP 임포트 · 수기 증적 문서화

정본 카탈로그를 admin이 직접 편집하고, 법령/고시 텍스트를 통제 초안으로 자동 변환하며,
통제별 수기 증적을 문서화해 라이브 증적과 합본으로 CSV/PDF 다운로드한다.

### Added
- **카탈로그 직접 편집 (admin 전용)** — 통제 추가/수정/삭제. base 카탈로그(`controls/*.yaml`)와
  분리된 오버레이(`schema/011` `catalog_controls`)에 쌓여 카탈로그 재싱크에도 유지. `POST /controls`,
  `DELETE /controls/{id}`(base 통제는 숨김 op=delete, admin이 만든 통제는 완전 삭제). 트리에서
  / 인라인 편집, "통제 추가"폼. custom/법령 프레임워크도 트리에 렌더.
- **법령 텍스트 → 통제 NLP 임포트 (하이브리드, admin 전용)** — `POST /controls/import-nlp`.
  `MORI_ANTHROPIC_API_KEY`(또는 `ANTHROPIC_API_KEY`)가 있으면 **Claude API**로 정밀 구조화,
  없으면 **조항 단위 오프라인 휴리스틱**으로 초안 생성. 결과는 `status=draft`, `origin=nlp`로
  저장되어 admin이 검토·수정. 모델은 `MORI_NLP_MODEL`(기본 haiku).
- **수기 증적 문서화 (admin·security)** — 통제별 증적 레코드(제목·내용·수집자·수집일·참조링크)
  추가/삭제(`schema/011` `control_evidence`). `GET/POST/DELETE /controls/detail/{id}/evidence-records`.
- **증적 팩 CSV/PDF 선택 다운로드** — 라이브 증적 + 수기 증적 **합본**을 원하는 포맷으로.
  신규 `GET /controls/detail/{id}/evidence.csv`(UTF-8 BOM), 기존 PDF에도 수기 증적 섹션 추가.

### Changed
- 카탈로그 트리/상세/증적 PDF가 base + 오버레이 **병합본**으로 동작(`merge_edits`).
  `build_tree`가 알려진 프레임워크(ISMS-P·ISO) 뒤에 custom/법령 프레임워크도 렌더.

## [v0.16.0-alpha.1] — 2026-07-09 — IP 선별 CSV · 계정 열람 역할(admin 조정) · 카탈로그 번역

### Added
- **IP 리스트 팀/용도 선별 + CSV** — 계정 탭 IP 리스트에 **팀·용도(자산 소유자 메타) 컬럼**과
  **팀·용도 드롭다운 + 호스트/IP 검색** 필터 추가. 필터 적용 결과를 그대로 **CSV로 내보내기**
  (`hostname,ip,importance,team,category,status`, UTF-8 BOM). `/accounts/overview`의 `ip_list`가
  `team/category/importance`를 포함하도록 확장.
- **계정 거버넌스 열람 역할 — admin 조정** — 계정 탭·호스트 상세 계정 섹션·`/accounts/*`를 볼 수
  있는 역할을 admin이 직접 지정. 기본 **admin·security**, **admin은 항상 포함(lock, 자기 잠금 방지)**.
  `ui_settings.account_view_roles`에 영속. `GET/POST /accounts/view-roles` (admin 전용),
  `/auth/me`가 `account_view_roles` 반환 → 클라 게이팅. 어드민 콘솔 **권한 탭 → "계정 거버넌스
  열람 역할"** 카드에서 체크박스로 설정.

### Changed
- 계정 탭·호스트 상세 계정 섹션 게이팅을 **증적 게이팅(admin·security 고정)에서 분리**해
  설정 가능한 **`account_view_roles`** 기반으로 전환(`_canViewAccounts`).

### Fixed
- **통제 카탈로그 한↔영 번역** — 언어 토글 시 통제 트리를 새 언어로 재렌더(`onLangChange`에서
  `loadControlTree` 재호출). 카탈로그는 이미 194개 통제 `title_ko/title_en` 완비.
- **IP 리스트 상태 컬럼 정렬** — 헤더/셀 좌측 정렬 불일치 수정(전 컬럼 좌측 정렬 통일).

## [v0.15.0-alpha.1] — 2026-07-09 — 테이블 페이징 (기본 10 · 10단위 · 최대 100)

### Added
- **재사용 클라이언트 페이저** (`_pgApply`) — 큰 목록에 **기본 10개 · 10단위 선택(10~100) ·
  이전/다음 · "N–M / 전체"** 컨트롤 바. `<table><tbody>` 행 또는 카드 목록(직속 자식)을 페이지
  단위로 표시/숨김(서버 왕복 없이). 10개 이하면 바 숨김. 필터/재렌더와 함께 동작.
- 적용: **자산 — PC(Fleet)·서버(Zabbix)·취약점(Trivy)**, **계정 목록**, **인시던트**.

## [v0.14.0-alpha.1] — 2026-07-09 — 계정 거버넌스 (접근권한 검토 · 서버/PC × LDAP)

서버·PC **로컬 계정**을 수집(osquery)해 **LDAP 디렉터리 × 승인 대장**과 대조 →
퇴사자 잔존·미등록 특권·미승인 sudo·휴면 계정을 자동 검출. ISMS-P 2.5.1/2.5.5/2.5.6,
ISO 27001:2022 A.5.16/A.5.18/A.8.2 접근권한 검토 증적.

### Added
- **계정 인벤토리 인제스트** (`POST /ingest/accounts`, 토큰 인증) — osquery(Fleet) 스케줄
  쿼리 결과(`users`/`sudoers`/`logged_in_users`/`shadow`)를 호스트별로 push. 특권(uid 0·
  sudo·wheel/admin 그룹) 자동 산출. `schema/010`(`host_accounts`) 영속.
- **교차검증 서비스** (`services/account_recon.py`) — 로컬 계정 × 디렉터리 × 승인 대장 대조:
  **퇴사자 잔존**(디렉터리 비활성 매칭) · **미등록 특권**(디렉터리에 없는 특권) · **미승인
  sudo** · **휴면**(로그인 90일↑, 설정 `accounts_dormant_days`).
- **승인 대장**(`account_approvals`) — 허용 계정/sudo 등록(전역·호스트 범위). 등록된 건 이상
  검출에서 제외(예외 승인 근거=증적). `GET/POST/DELETE /accounts/approvals` (admin·security).
- **계정 탭** (admin·security 전용) — 거버넌스 finding 카드 4종 + 통합 계정 목록(서버/PC,
  필터: 유형·이상·특권) + **IP 리스트** + 승인 대장 관리 + **CSV 증적 export**(`/accounts/overview.csv`).
- **호스트 상세 계정 섹션** — '내 담당 서버' 상세 모달에 그 호스트의 로컬 계정·이상 표시(admin·security).

## [v0.13.0-alpha.1] — 2026-07-08 — 관리자 콘솔 정리 (중복 제거 · 진입점 · 톤 통일)

### Changed
- **`/admin` 중복 운영 탭 제거** — 내용이 `/ui#…` 링크뿐이던 **Compliance · Triage & Incidents**
  탭을 콘솔에서 제거(운영 뷰는 `/ui`로 일원화) → 관리자 콘솔은 **6탭**(Overview · Remediation ·
  자산/Owners · Access Control · Audit & Logs · Settings)으로 슬림화.
- **진입점 정리** — 사용자 대시보드(`/ui`) 계정 메뉴에 **관리자 콘솔** 링크(admin 전용) 추가
  (기존엔 `/ui`→`/admin` 링크가 없었음). 문서 타이틀 `MORI — 관리자 콘솔`로 정정.
- **입력 컨트롤 톤 통일** — LDAP 사용자 관리·가입 승인·감사/사용자 로그 필터의 제각각이던
  인라인 입력/셀렉트 스타일(#1e293b·radius 5~6)을 공용 `.inp-sm` 클래스로 교체 → 콘솔 베이스
  팔레트(#0b1220·radius 10·#334155)로 통일.

## [v0.12.0-alpha.1] — 2026-07-08 — LDAP 통합 인증 (선택) + 가입 승인 프로비저닝

계정 하나로 MORI·Grafana·Zabbix·Fleet 로그인. **기본 OFF**, 원하면 켜는 옵션.

### Added
- **어드민 LDAP 사용자 관리 UI** — 어드민 콘솔 → Access Control → **LDAP 사용자 관리**:
  상태 표시 + 사용자 목록/추가/삭제/비번 재설정/역할 변경(admin 전용). 엔드포인트
  `GET /admin/ldap/status`·`GET/POST /admin/ldap/users`·`.../{uid}/password`·`.../role`·
  `DELETE .../{uid}` + 헬퍼 `auth.ldap_list_users/ldap_delete_user/ldap_set_password`.
- **LDAP 계정 생성** (`auth.ldap_add_user`) — `inetOrgPerson` 를 디렉터리에 추가.
- **가입 승인 프로비저닝(승인제)** — `/signup-request` 에 로그인 아이디 필드 추가, admin 승인
  시 **역할·초기 비밀번호**를 정하면 계정이 실제로 생성된다: LDAP 활성 시 디렉터리 계정(같은
  LDAP을 보는 Grafana/Zabbix/Fleet 에서도 로그인), 비활성 시 로컬 계정. 역할은 `ui_settings`
  (`ldaprole:<uid>`)에 영속되어 **재시작 후 유지**, 초기 비밀번호는 승인 화면에 1회 표시.
- **헬퍼 스크립트** `scripts/mori-ldap-adduser.sh` — 번들/외부 LDAP 에 사용자 CLI 추가(OU 자동 생성).
- **문서** `docs/LDAP_INTEGRATION.md`(+`.en`) — 켜기/가입/CLI 추가/기존 Grafana·Zabbix 연동/끄기.

### Fixed
- **LDAP 로그인이 항상 실패하던 버그** — `ldap_verify` 가 검색 시 유효하지 않은 속성 `dn` 을
  요청해 예외 → 인증 실패로 처리되던 문제 수정(`cn` 으로 변경, DN 은 `entry_dn` 사용).
- **LDAP env 배선 불일치** — `read_auth_config` 가 무프리픽스 `LDAP_*` 를 읽어 compose 의
  `MORI_LDAP_*` 와 어긋나던 문제 수정(`MORI_LDAP_*` 우선 + 레거시 폴백). **`MORI_LDAP_ENABLED`
  을 실제로 존중**(기본 OFF). compose 바인드 비밀번호를 `LDAP_ADMIN_PASSWORD` 와 자동 일치.

## [v0.11.0-alpha.1] — 2026-07-08 — 자산 뷰 정제 · 딥링크 · 필터

### Added
- **호스트 상세 모달 외부 딥링크** — '내 담당 서버' 행 더블클릭 상세에 자산 종류별 딥링크:
  서버→**Zabbix**, PC→**Fleet**, 공통→**Grafana**(Explore, host 로그). `MORI_GRAFANA_URL`
  플레이스홀더 치환 추가. URL 미설정 소스는 자동 생략.
- **자산 테이블 필터** — Fleet·Zabbix 자산 표에 **팀별 드롭다운** + **'내 자산만'**
  체크박스(프로필 담당서버/담당자 일치). 팀 옵션은 자산 team 값에서 자동 추출.

### Changed
- **취약점 현황(Trivy) 표** — `High/Medium/Low` 카운트 컬럼을 **위험점수(1~9)** 컬럼으로
  대체(Critical·합계 유지). 위험점수 = 영향도(중요도)×발생가능성(최고 심각도).
- **'내 담당 서버' 표 간소화** — 컬럼을 `호스트명·중요도·상태·IP`로(분류 컬럼 제거, 그룹
  헤더가 이미 카테고리). 헤더/값 좌측정렬 통일.
- 통제 카탈로그 트리를 컴플라이언스 탭 상단 카드 → **'상세 분석' 접이식 섹션**으로 이동.

## [v0.10.0-alpha.1] — 2026-07-08 — Control Catalog 이행상태 편집 (M2-7)

컴플라이언스 화면을 시드 control_checks 12건이 아니라 **ISMS-P 101개 인증기준 카탈로그**로
운영. 통제별 이행 상태를 편집·영속한다.

### Added
- **control_status 편집·영속** (`schema/009_control_status.sql`) — 통제별 이행 상태
  (이행/부분이행/미이행/해당없음/미정)·담당자·예외사유·개선계획·기한. `controls`(원본,
  schema/007)와 분리된 유일 편집 테이블. StateRepository `load/save_control_status` +
  부팅 warm-load + write-through 영속 → **재시작 후에도 유지**.
- **`PUT /controls/status/{id}`** (admin·security) — 상태 편집. 상태 화이트리스트·기한
  형식·통제 존재 검증, 변경을 action-audit-log 에 기록. `GET /controls/tree` 에 `status_map`,
  `GET /controls/detail/{id}` 에 `runtime_status` 병기.
- **컴플라이언스 탭 통제 트리** — 통제 카탈로그 트리(ISMS-P 101 × ISO)를 자산 탭에서
  **컴플라이언스 탭으로 이동**, 항목에 이행 상태 배지 + 클릭 상세에 **상태 편집 폼**.
  기존 control_checks 기반 PDCA 요약은 삭제하지 않고 병행 유지.

### Note
- 의뢰서(M2-7)의 schema/006·`controls(id)` FK·`checkpoints/operation` 상세뷰는 현재
  레포 상태(006=evidence_events, controls PK=(framework,id), YAML 필드 상이)에 맞춰 적응:
  schema/009 신규 + `control_id` 단독 PK + 기존 카탈로그 서비스 재사용. 카탈로그 YAML→DB
  싱크와 CI validate(`catalog` 잡)는 이미 구축돼 있어 재사용.

## [v0.9.0-alpha.1] — 2026-07-08 — Risk UX 점수화 + DoA 수용기준 + 내 서버 조치현황

피드백 반영: 위험을 라벨(Critical/High) 대신 **점수**로, 대시보드는 최소화, 내 담당
서버는 간소화 + 더블클릭 상세로.

### Added
- **위험 수용 기준(DoA)** — 조직 단위 단일 임계 점수(1~9). admin이 위험 매트릭스
  카드에서 입력하면 그 점수 **이하 위험은 "기본 수용가능"으로 자동 분류**된다.
  경량 key-value 설정 저장소(`schema/008_settings.sql`, `ui_settings`) +
  `GET/PUT /settings/risk`(쓰기는 admin 전용) + StateRepository `load_settings`/
  `save_setting` 로 영속화. `/vulnerabilities/risk-summary` 응답에 `doa`·`accepted`·
  항목별 `doa_accept` 추가.
- **내 서버 조치현황 버킷** (`GET /dashboard/host-remediation/{hostname}`) —
  한 호스트의 미조치 항목을 **예외 만료 / 조치기한 초과 / 기타 위험** 3버킷으로 분류
  (활성 예외는 수용된 것으로 제외). '내 담당 서버' 행 더블클릭 상세 모달에 표시.

### Changed
- **위험 표기를 점수 중심으로** — 위험 매트릭스 셀·버킷 목록·배지가 `N점`을 전면에,
  등급 라벨은 보조로. DoA 이하 셀은 '기본수용'으로 음영 표시.
- **대시보드 최소화** — 위험 매트릭스 카드 **기본 접힘**('펼치기'로 상세 노출).
- **'내 담당 서버' 테이블 간소화** — 컬럼을 `호스트명·중요도·분류·상태·IP`로 축소
  (통제·리스크·이력 컬럼 제거). 상세·조치현황은 **행 더블클릭 → 상세 모달**로 이동.
- KO/EN i18n 키(`dash.risk.doa_*`, `dash.mine.*`, `dash.host.*`) 추가.

## [v0.8.0-alpha.1] — 2026-07-07 — Control Catalog (Phase 2 skeleton) + Evidence-Gap Dashboard

### Added
- **Control catalog** (`controls/`) — the Phase 2 identity pivot. ISMS-P 2023 (101) +
  ISO 27001:2022 Annex A (93) = **194 controls**, all with KO/EN titles, plus N:M
  crossmapping and common-defect cases. JSON Schema (draft-07) for control/mapping/defect,
  a stdlib+PyYAML `validate.py` (schema + cross-reference integrity), a full-skeleton
  generator, and a YAML→JSON build (`src/mori_soc/data/controls_catalog.json`, a committed
  runtime artifact so the image needs no PyYAML).
- **Catalog→DB sync** (`schema/007`, bilingual `controls`/`control_mappings`/`control_defects`)
  run best-effort on app boot (`services/control_catalog.py`).
- **Per-control evidence-pack PDF** (evidence mapper) — `GET /controls/detail/{id}` +
  `.../evidence.pdf`: joins a control to its cross-mappings, related defects, and the
  **current live evidence-gap counts**, rendered as a one-click PDF (per control in the
  tree). **58 controls** enriched to `reviewed`; crossmappings grown 7 → **61** (coverage
  lite ~24% / full ~30% — the honest ceiling for 5 technical sources; policy/HR/physical/
  privacy controls are documentary-evidence territory and are not force-mapped).
- **Catalog CI** (`.github/workflows/test.yml`) — a `catalog` job runs `controls/validate.py`
  and fails if the committed `controls_catalog.json` is stale vs the YAML.
- **Control-tree screen** — dashboard "Control catalog" card (admin·security),
  framework→domain→section tree with **auto-derived lite/full coverage %** (`GET /controls/tree`).
- **Evidence-gap "today's work queue"** dashboard card (admin·security) —
  unremediated Critical/High · exceptions expiring (D-7) · untriaged alerts · overdue ·
  controls pending · **unmapped assets (Zabbix×Fleet×Trivy reconciliation)**
  (`GET /dashboard/evidence-gaps`). Common defects link to these tiles via `mori_signal`.

- **Live evidence mapper** — clicking a control in the tree fetches per-source **live
  data** (Trivy open CVEs, Zabbix/Wazuh recent alerts + monitored hosts, Fleet assets,
  MORI incidents/risk/audit) shown inline and in the evidence-pack PDF, with a deep-link to
  the relevant tab. Turns "mapped" into "here is this much real evidence right now."
  Includes a **host↔control breakdown** (which asset holds the evidence, e.g.
  `onboard-web-01: C1·H1`) inline and in the PDF.

### Changed
- Bilingual (KO/EN) coverage extended across the catalog, `controls/README`,
  `docs/BROWNFIELD_CONNECT`, and the README roadmap (Fleet reframed as "foundation work").
- Removed the CSOP evidence-events UI card (the `/ingest`·`/evidence` APIs remain).

## [v0.7.0-alpha.1] — 2026-07-07 — CSOP Evidence Ingest + Brownfield Mode

### Added
- **CSOP evidence ingest** (`POST /ingest/evidence`): remote scanners/agents push a
  "before/after" diff envelope (`delta_type` new/fixed/reopened) — persisted verbatim as
  JSONB in `ui_evidence_events` (`schema/006`) with extracted `host_id`/`artifact_name`/
  `delta_type`/`cve`/`summary` for filtering. Accepts a single envelope or `{"events":[…]}`.
- **Evidence read API** (`GET /evidence`): newest-first list with `host`/`delta` filters,
  gated to **admin·security** roles (same visibility policy as the risk register).
- **Trivy ingest host↔image mapping**: `POST /ingest/trivy` now accepts a hostname via
  `?hostname=` / `X-MORI-Hostname` header / body `hostname`, so image scans
  (`ArtifactName=alpine:3.19`) bind to the real Zabbix/Fleet host instead of the artifact
  name. Backward-compatible (omit → previous ArtifactName derivation).
- **Brownfield mode**: bundled Zabbix/Fleet/Wazuh stacks moved behind compose profiles
  (`bundled`, and per-source `zabbix`/`fleet`/`wazuh`). `docker compose up` now starts
  **MORI core only** (api + worker + postgres + dashboards) and connects to existing
  infrastructure via `.env`. `docs/BROWNFIELD_CONNECT.md` guide added; `.env.example`
  gains a brownfield source-connection block + Fleet/Wazuh API scaffolding vars.

### Changed
- `MORI_INGEST_TOKEN` and `MORI_ADMIN_PASSWORD` are now passed through to the `mori-api`
  container (were defined but never wired) — token-based ingest works without a login
  session, and the admin password is configurable from `.env`.
- Session-auth middleware bypasses `/ingest/*` so the endpoints' own token-or-session auth
  governs remote pushes (previously the middleware blocked token pushes when auth was on).
- `mori-worker` / `mori-poller-zabbix` no longer hard-depend on the bundled `zabbix-web`
  (they retry the source each cycle) — required for pointing at an external Zabbix.

### Security
- Default `MORI_ADMIN_PASSWORD` replaced in `.env` with a strong value; `/health`
  `insecure_defaults` no longer flags it.

## [v0.6.0-alpha.1] — 2026-07-07 — Zabbix Evidence Flow + Risk Register

### Added
- **Zabbix evidence flow (verified end-to-end against the real Zabbix API)**: problem →
  `mori-worker` `problem.get` polling → PostgreSQL `alerts` → Alert Triage (`source=zabbix`)
  → Incident → CSV/PDF evidence → **resolve** (Zabbix recovery → `alert.resolved_at`).
- **Risk assessment (R-series)**: per-CVE 3×3 impact × likelihood matrix, treatment
  decision (mitigate/accept/transfer/avoid), residual risk, admin-only provenance panel,
  role-gated (admin/security). Persisted in `ui_risk_register` (`schema/004`).
  Risk Register CSV/PDF report (6th audit-evidence report).
- **Role-aware dashboard**: security hero + 24h/12h infra status with Zabbix/Wazuh deep
  links; panel editing (per-user widget on/off + drag-resize, persisted).
- **Compliance PDCA** on real ISMS-P criteria (2.x controls); weakness-rate summary.
- **Trivy HTTP ingest** (`POST /ingest/trivy`) for remote endpoints; token auth.
- **Onboarding**: `mori-endpoint-onboard.sh` (Zabbix Agent 2 + Trivy, one-command/curl),
  `mori-zabbix-template.sh` (MORI Zabbix template with LLD + macros; exported YAML),
  `mori-community-pr.sh` (assemble a zabbix/community-templates PR).
- **CI**: GitHub Actions `tests` workflow (ruff + unittest); deploy workflow hardened to
  skip gracefully when deploy secrets are absent.
- **Docs**: Zabbix agent, deploy SSH, Fleet, Wazuh, community-template PR guides;
  `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`.
- Alert `resolved_at` (`schema/005`), Zabbix ↔ Alert Triage bidirectional URL links.

### Changed
- Dashboard reads PostgreSQL **live per request** (postgres backend) — worker-ingested
  data surfaces with no API restart.
- READMEs (KO/EN) reworked: 30-second Status table; demo security notice; Zabbix marked
  **verified**, Fleet/Wazuh **Next**, Trivy **partial**.

### Removed
- Removed the public demo-server URL/credentials block and internal "resume prompt" from
  the README.

## [v0.5.0-alpha.2] — Core Structure Stabilization
- `server.py` modularized into `routes/` (16 domain modules) + `RouteContext`.
- Prepared Phase 2 PostgreSQL persistence (M2-1) foundation.

## [v0.4.0-alpha.1]
- Initial audit-ready operations UI, seed data, compliance/reporting scaffolding.
