# METRICS_MAP — 화면 숫자 ↔ API 필드 ↔ 계산 함수 지도

기준: 브랜치 `cycle/v3-work` 워킹트리(코드 정독, 실행 검증 아님). **§1~§3 의 줄 번호·"오늘 상태"는 숫자 단일화 이전 기준이다 — 그 뒤 바뀐 것은 §6(해결 현황)에 적는다.** 목적: (a) 화면 간 숫자 불변식 테스트, (b) `src/mori_soc/services/metrics.py` 의 단일 `MetricSnapshot` 으로 집계 이전 — 두 작업의 입력.

## 0. 읽는 법

경로 약어(모두 `src/mori_soc/` 아래):

| 약어 | 경로 |
|---|---|
| `PL` | `api/payloads.py` |
| `RC` | `api/routes/compliance.py` |
| `RV` | `api/routes/vulnerabilities.py` |
| `RS` | `api/routes/sources.py` |
| `RA` | `api/routes/audit.py` |
| `RO` | `api/routes/onboarding.py` |
| `RAS` | `api/routes/assets.py` |
| `RAL` | `api/routes/alerts.py` |
| `RAG` | `api/routes/accounts_gov.py` |
| `SV` | `services/views.py` |
| `SR` | `services/risk_assessment.py` |
| `SD` | `services/scan_diff.py` |
| `SRP` | `services/reports.py` |
| `SCC` | `services/control_catalog.py` |
| `SO` | `services/onboarding.py` |
| `DJ` | `api/static/js/dashboard.js` |
| `CJ` | `api/static/js/console.js` |
| `OJ` | `api/static/js/overview.js` |
| `UK` | `api/static/js/ui-kit.js` |

표기: `파일:함수:줄`. 판정 — **SAME** = 같은 정의의 중복(DUPLICATE-SAME), **DIFF** = 이름은 같거나 비슷한데 정의가 다름(DUPLICATE-DIFFERENT, §2 의 `D-nn` 참조), **JS** = 브라우저가 숫자를 계산·결정(§2 의 `J-nn`).

공통 전제(여러 행에 적용):

- `store` = `get_query_service().store` 스냅샷. `store.alerts` 는 DB 로드 때 `MORI_ALERT_WINDOW_DAYS`(기본 90, `repositories/postgres.py:82-86`) 창이 걸린다: `resolved_at IS NULL` 이거나 `source='code_review'` 이거나 관측/해결 시각이 창 안인 행만(`repositories/postgres.py:541-555`). 취약점·관측·질의결과에는 창이 없다(`repositories/postgres.py:573-578` 등).
- "열린 취약점" = `vuln.resolved_at is None`.
- 호스트 `status` 는 수집기가 쓴 값 그대로(`online/offline/unknown/stale`, `models/entities.py:9`). `stale` 은 Zabbix 웹 시나리오 lastclock 이 오래됐을 때만 생긴다(`collectors/zabbix_events.py:531-546`).
- 위험 열람 권한이 없으면 `host_risk=None` → `risk_score=None`(`api/routes/context.py:244-254`).

## 1. 화면별 지표

### 1-A. 대시보드 홈 (`/ui`)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| A01 | 증적 공백 (`dash.stat.gap`) | `GET /dashboard/evidence-gaps` → `total` | `RC:_evidence_gaps_payload:284` (합계 343-345) | `vuln_pending + untriaged_alerts + code_review_pending + control_pending + unmapped_assets + access_uncovered` 6개 합. `overdue`(부분집합)·`exceptions_expiring`(공백 아님)은 제외. | `DJ:_gapTotal:430` — `total` 이 숫자가 아니면 같은 6키를 JS 가 합산("옛 서버 호환", J-01). 톤 판정 `DJ:326-327`. | readiness `steps.gaps.count`(`RC:380`) SAME(같은 함수). `RC:_live_gaps:744-781` 은 같은 계산의 복사본(합계 없음) SAME. `pending_count`(C05) 와는 DIFF(D-10 참고: 차이 = A11+A12). |
| A02 | 매우높음 위험 (`dash.hero.critical_risk`) | `GET /vulnerabilities/risk-summary?source=trivy` → `by_level["매우높음"]` | `RV:vuln_risk_summary:287` → `SR:vuln_risk:187` | **trivy 소스** 열린 취약점 중 위험점수 9(저장된 평가가 있으면 그 값, 없으면 `assess_risk` 자동 제안: 중요도×(severity+패치가용+예외만료 보정))인 **취약점 건수**. 호스트 수 아님. | `DJ:322` 읽기만. 단 요청 실패 시 `DJ:301-302` 가 `{by_level:{}}` 를 넣어 **0 으로 표시**(J-03). | 호스트 위험등급(B09 등, 모든 소스) DIFF D-01. 위험 대장 `level_distribution`(`SRP:287-357`) DIFF D-02. |
| A03 | 높음 위험 n (`dash.hero.high_risk_sub`) | 위와 같음 → `by_level["높음"]` | 위와 같음 | trivy 열린 취약점 중 점수 5~6 등급 건수. | 읽기만 | A02 와 같음 |
| A04 | 24h 경보 (`dash.hero.alerts`) | `GET /dashboard/summary` → `overview.alerts_24h` | `PL:build_dashboard_payload:88-98` | `store.alerts` 중 `observed_at ≥ now−24h` 이고 severity ∈ {high, critical}. **code_review 소스 포함, 소스에서 해소(`resolved_at`)된 것 포함, 트리아지 상태 무관.** | `DJ:313,322` — summary 가 없으면 '–' | 인프라 카드 A17·관리 콘솔 B03 SAME(같은 필드). 호스트별 `alert_count_24h`(B13) DIFF D-15. 트리아지 전체(G01) DIFF D-15. |
| A05 | Critical 취약점 (`dash.hero.crit_vulns`), 부제 "모든 소스" | `/dashboard/summary` → `overview.critical_vulns` | `PL:100` | 모든 소스의 열린 critical 취약점 수(호스트 dedup 없음, 예외 무관). | 읽기만 | 콘솔 B04 SAME. 자산 D07(trivy 만) DIFF D-04. 조치 E01(trivy 만) DIFF D-04. 리포트 `severity_distribution`(해결 포함) DIFF D-04. |
| A06 | 심사 준비 n% (`dash.stat.ready`), 부제 "점검 t개 중 통과 p개" | `GET /compliance/pdca` → `status_counts.pass`, `total_checks` | `PL:build_pdca_payload:165-171` | 서버는 카운트만 준다. | **`DJ:331`·`DJ:378` 이 `round(pass / total_checks × 100)` 계산**(J-02). | 서버 `pass_rate`(C02, 분모 = 미점검·해당없음 제외) DIFF D-05. 심사 준비 링 C01 SAME(JS 식 복사). |
| A07 | 조치 안 된 Critical/High (`dash.gap.vuln`) | evidence-gaps → `gaps.vuln_pending` | `PL:239-282` (`pending_sources.trivy`) | `source=="trivy"`, severity ∈ {critical, high}, 열림, **활성 예외 제외**(`exception_until` 을 datetime 으로 파싱해 `> now`; 날짜만 있으면 그 날 00:00 UTC 에 만료). | 읽기만(`DJ:5941`) | 조치 E01+E02 와 DIFF D-09(예외 건 포함 여부). |
| A08 | 예외 만료 D-7 이내 (`dash.gap.exc`) | `gaps.exceptions_expiring` | `RC:292-306` | `vuln_actions` **전체** 중 `now ≤ exception_until ≤ now+7d`. 해당 취약점이 아직 열려 있는지·존재하는지 확인하지 않음, 소스 무관. `total` 에 불포함. | 읽기만 | Gap 예외 임박(C22, 14일·Gap 워크플로) DIFF D-09. |
| A09 | 미트리아지 경보 (높음 이상·7일) (`dash.gap.alert`) | `gaps.untriaged_alerts` | `PL:293-322` (`pending_sources.alert`) | `source≠code_review`, severity ∈ {critical, high}, `observed_at ≥ now−7d`, 트리아지 상태가 `resolved`·`superseded` 가 **아닌** 것 → **`reviewing` 포함**. 소스 해소 여부 무관. | 읽기만 | 부제 A10·트리아지 G02 와 DIFF D-07. |
| A10 | 전체 미확인 n건 (`dash.gap.alert_all`, A09 부제) | evidence-gaps → `untriaged_alerts_all` | `RC:335-342` | `source≠code_review`, `observed_at ≥ now−7d`, 심각도 무관, 트리아지 상태 `== "pending"`(기록 없으면 pending). | 읽기만(`DJ:5943-5944`) | 트리아지 "미확인" G02(JS 계산) — 정의 SAME, 계산 위치 중복. |
| A11 | 미조치 코드 보안 리뷰 (높음 이상) (`dash.gap.code_review`) | `gaps.code_review_pending` | `PL:291-320` + `SD:latest_scan_findings:126` | `source=="code_review"`, severity ∈ {critical, high}, 레포별 최신 `scan_time` 행(레포 미상은 전부), 트리아지 상태가 `resolved`·`superseded` 아님. 시간 창 없음. | 읽기만 | 스캔 이력의 `findings_count`(J01, 전 심각도·인제스트 시점) 와 비교 불가 D-19. |
| A12 | 조치 기한 초과 (`dash.gap.overdue`) | `gaps.overdue` | `PL:233,279,343` (`overdue_count`) | 미조치 목록 중 `overdue`: 통제 점검은 `remediation_due_at < now and resolved_at is None`, trivy 는 `plan_target_date < now`(datetime 비교, 날짜만이면 당일 00:00 UTC 부터 초과). 경보·코드 리뷰는 항상 False. `total` 에 불포함(부분집합). | 읽기만 | 조치 E04·호스트 상세 D14·Gap 기한 C22 와 DIFF D-08. |
| A13 | 미매핑 자산 (자산 대사) (`dash.gap.unmapped`) | `gaps.unmapped_assets` | `PL:build_crosscheck_payload:400-405,456` | (alias 가 하나도 없는 `host_id` 수) + (계정 수집 호스트 키 중 자산 이름·host_id·alias 어느 것과도 안 맞는 수). 대사 계산이 예외면 조용히 0(`RC:319-320`). | 읽기만 | 자산 점검 리포트 `unmapped_hosts`(`SRP:99`, 계정 분 없음) DIFF D-10. |
| A14 | 접속기록 미수집 서버 (`dash.gap.access`) | `gaps.access_uncovered` | `PL:419-423,471` | (zabbix alias 가 있는 host_id ∪ `server-` 접두 host_id) 중 wazuh·loki·host_log alias 가 없는 수. | 읽기만 | 단독 |
| A15 | 미조치 통제 (`dash.gap.control`) | `gaps.control_pending` | `PL:221-235` (`pending_sources.control_check`) | `store.control_checks` 중 status ∈ {fail, warning} **점검 건수**(통제 수가 아님). | 읽기만 | 카테고리 표 C14(통제 단위) 와 단위가 다름. |
| A16 | 심사 준비 진행도 "n / 5 · p%" (`dash.setup.title`) | `GET /onboarding/readiness` → `steps[].done` (+`done`,`total`) | `RC:onboarding_readiness:360-389` | 5단계: sources(`host_count>0` 소스 ≥1), owners(자산 있고 담당자 없는 자산 0), controls(`total_checks>0`), gaps(A01==0), report(A01==0 이고 fail+warning==0). | **`DJ:484,499` — 서버 `done`/`total` 을 쓰지 않고 `steps.filter(done).length` 와 상수 `5` 로 n·% 계산**(J-04). | 단계별 count 는 A16a~d. |
| A16a | "소스 n개 연결" (`dash.setup.s1d`) | readiness `steps[sources].count` | `RC:374` | `_source_coverage` 행 중 `host_count > 0` 인 소스 수(수집 기록만 있고 호스트가 없는 ldap·code_review 등 제외). | 읽기만 | `sources_reporting`(B05) DIFF D-03. |
| A16b | "담당자 없음 n대" (`dash.setup.s2_none`) | `steps[owners].count` | `PL:hosts_without_owner:867` | `store.hosts` 중 스캔 아티팩트(`name:tag`)가 아니고 `asset_owners[hostname].owner` 가 빈 호스트명(중복 제거) 수. | 읽기만 | 콘솔 B21 SAME(같은 함수). |
| A16c | "n개 점검" (`dash.setup.s3d`) | `steps[controls].count` | `RC:378` | `pdca.total_checks` = `len(store.control_checks)`. | 읽기만 | C01·H01 SAME |
| A16d | "n건 남음" (`dash.setup.s4t`) | `steps[gaps].count` | `RC:380` | A01 과 같은 값. | 읽기만 | A01 SAME |
| A17 | 인프라: 온라인·오프라인·미상·경보 12h/24h (`dash.infra.*`) | summary → `overview.online_hosts / offline_hosts / unknown_hosts / alerts_12h / alerts_24h` | `PL:93-99` | B01 정의 참조. `alerts_12h` = A04 조건에서 창만 12h. | `DJ:renderInfraStatus:531` 창 선택만 | B01~B03 SAME |
| A18 | 요약 카드 7종(사용자 설정으로 표시) | summary → `overview.*` | `PL:92-111` | B01~B07 과 같은 필드. | `DJ:_renderOverviewCards:564` | B01~B07 SAME. 단 `sources_healthy` 부제 문구만 다름("최근 sync success 기준"). |
| A19 | 전체 PC·온라인·오프라인 / 전체 서버·… / 영향받는 호스트·전체 취약점·CRITICAL·HIGH (미니 카드) | `GET /assets` → `fleet.*`, `zabbix.*`, `trivy.*` | `PL:build_assets_payload:676-697` | D01~D09 와 같은 필드. | `DJ:loadFleetStatus:819` 읽기만 | D01~D09 SAME |
| A20 | 위험 TOP "평가 완료 a / t" (`dash.home.risk_assessed`) | risk-summary?source=trivy → `assessed`, `total` | `RV:301,313,331` | trivy 열린 취약점 수(`total`)와 그중 저장된 평가(`score` 있음)가 있는 수. | `DJ:347` — `total` 없으면 `items.length` | 자산 매트릭스 D11 SAME(같은 응답) |
| A21 | 내 서버 취약점·조치율 (`dash.hero.my_vulns` / `dash.hero.my_remediation`) — 위험 열람 권한 없는 역할 | `/assets` → `trivy.rows[].total / vuln_plans_count / vuln_exceptions_count` | `PL:658-674` | 서버는 호스트별 trivy 열린 취약점 수(전 심각도), 계획 글이 있는 건수, 예외가 있는 건수를 준다. | **`DJ:_computeMyVulnSummary:268-282`** — 내 호스트 선별(프로필 담당 서버·표시 이름 = owner), `done = min(plans+exceptions, total)`(계획과 예외가 같은 건이면 이중 계산 후 상한), `pct = round(done/total×100)`, 0건이면 100(J-05). 톤 80/50(J-06). | 서버에 대응 필드 없음(JS 전용). |
| A22 | 수집 소스 현황 표: 호스트 수·레코드 | summary → `source_coverage[].host_count / records_collected` | `PL:_source_coverage:890-938` | `host_count` = 그 소스 alias 가 있는 등록 호스트의 **소문자 hostname** 종류 수. | 읽기만 | 진단 H05 SAME. 대사·리포트의 소스별 수(host_id 기준) DIFF D-18. |
| A23 | 계정 요약 줄 "호스트 n · 계정 n · 특권 n · 디렉터리 n" + 이상 4종 타일 | `GET /accounts/overview` | §1-F | F01~F07 과 같은 필드. | `DJ:5334-5338` | F SAME |

### 1-B. 관리 콘솔 현황 (`/admin`)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| B01 | 전체 호스트 (`admin.ov.card.total_hosts`), 부제 "온라인 n · 알 수 없음 n" | `/dashboard/summary` → `overview.total_hosts / online_hosts / unknown_hosts` | `PL:81,93-97` ← `SV:latest_host_status_view:51` | `store.hosts` 를 **소문자 hostname 으로 dedup**(last_seen 최신, 동률이면 접두 host_id)한 행 수. online = `status=="online"`. unknown = `status ∉ {online, offline}` → **stale 포함**. 스캔 아티팩트(이미지) 호스트 포함. | 읽기만(`CJ:283`) | 자산 D01+D04(alias 기준, dedup 없음) DIFF D-06. 리포트 `total_hosts`=`len(store.hosts)`(`SRP:93,393`) DIFF D-06. readiness `assets`(아티팩트 제외, `RC:375`) DIFF D-06. |
| B02 | 오프라인 호스트 (`admin.ov.card.offline_hosts`) | `overview.offline_hosts` | `PL:95` | dedup 행 중 `status=="offline"`. | 읽기만 | 자산 D03·D06 DIFF D-06 |
| B03 | 높음 이상 경보 (24h) (`admin.ov.card.alerts_24h`) | `overview.alerts_24h` | `PL:88-98` | A04 와 같음. | 읽기만 | A04 SAME |
| B04 | 치명 취약점 (`admin.ov.card.critical_vulns`), 부제 "높음 n" | `overview.critical_vulns / high_vulns` | `PL:100-101` | 모든 소스 열린 critical / high 건수. | 읽기만 | A05 SAME. D-04 |
| B05 | 보고 중인 소스 (`admin.ov.card.sources_reporting`), 부제 = 소스 이름 목록 | `overview.sources_reporting`, `sources_reporting_list` | `PL:reporting_sources:879-887`, `PL:84,103-105` | `_source_coverage` 행 중 `status != "inactive"`(= `source_syncs` 행이 있음) **또는** `host_count > 0`. 오류·오래됨 소스 포함. | 읽기만 | readiness A16a·온보딩 B17·`/health`·리포트 DIFF D-03. |
| B06 | 정상 수집기 (`admin.ov.card.sources_healthy`), 부제 "보고 중 n개 가운데" | `overview.sources_healthy` | `PL:85,106` | B05 집합 중 `status == "success"` 이고 `is_stale` 아님. `is_stale` = `now − last_success_at > 소스별 임계`(`PL:_SOURCE_STALE_THRESHOLDS:842-851`; 성공 이력 없으면 stale, code_review 는 SLA 없음). | **`CJ:279-280` 톤 판정**(정상 0 → danger, 일부 → warning)(J-21). | `/health source_coverage.healthy`(`api/routes/pages.py:120-134`, success·running, 전체 행 대상) DIFF D-03. 리포트 `healthy_sources`(`SRP:216,409`, stale 무시) DIFF D-03. |
| B07 | 수집 레코드 (`admin.ov.card.ingested_records`), 부제 "경보 + 취약점 + 질의 + 관측" | `overview.ingested_records` | `PL:107-110` | `len(store.alerts) + len(store.vulnerabilities) + len(store.query_results) + len(store.observations)`. **경보는 `MORI_ALERT_WINDOW_DAYS` 창 안 것만**(전제 참조) → DB 전체 건수가 아님. 해결된 취약점 포함. | 읽기만 | 상세 모달 `overview_details.ingested_records`(`PL:_ingested_record_rows:1016`) SAME. 수집기 표 `records_collected`(H05, 수집기 누적 보고값) 와는 다른 개념. |
| B08 | 호스트 최신 상태 표: 위험점수 | summary → `latest_status[].risk_score / risk_level` | `PL:81,126` ← `SV:_risk_of:43` ← `SR:host_risk_scores:210` | 그 호스트(hostname 기준)의 **모든 소스** 열린 취약점 `vuln_risk` 점수(1~9) 최댓값. 0 = 열린 취약점 없음, null = 권한 없음. 상위 8행(정렬 `PL:_latest_status_sort_key:1160`). | 읽기만(`OJ:riskCol:39-46`) | 자산 Trivy 탭 위험점수 D10(JS, trivy 만) DIFF D-01. 위험 대장 DIFF D-02. |
| B09 | 호스트별 위험 요약: 위험점수 | summary → `risk_summary[].risk_score` | `SV:host_risk_summary_view:128` | B08 과 같은 값(hostname 키). 상위 8행. | 읽기만 | B08 SAME |
| B10 | 〃 경보 24h | `risk_summary[].alert_count_24h` | `SV:148-152` | 그 `host_id` 의 `observed_at ≥ now−24h` 경보 **전 심각도**(host_id 없는 경보 제외, code_review 포함). | 읽기만 | A04(high+) DIFF D-15 |
| B11 | 〃 치명 경보 / 높음 경보 | `critical_alert_count_24h / high_alert_count_24h` | `SV:172-173` | 위 창에서 severity 별. | 읽기만 | 호스트 합 ≠ A04(host_id 없는 경보·dedup 탈락 행 때문) |
| B12 | 〃 취약점 (치명 n · 높음 n) | `vuln_count / critical_vuln_count / high_vuln_count` | `SV:154-159,174-176` | 그 `host_id` 의 열린 취약점(모든 소스). hostname 이 같은 host_id 가 둘이면 **한 행만 남고 다른 host_id 의 건수는 버려진다**(합치지 않음, `SV:178-187`). 위험점수는 hostname 기준이라 두 host_id 를 다 본다. | `OJ:sevSub:171-174` 표시 | D-16 |
| B13 | 도입 체크리스트 "진행 done/total" (`admin.onb.progress`) | `GET /onboarding/status` → `checklist.done_count / total` | `RO:onboarding_status:61-91` → `SO:build_checklist:142` | 5 신호: 소스 연결(커넥터 중 `state=="connected"` ≥1), 경보 분류(`triage_store` 비어 있지 않음), 통제 증적(참고 기록 아닌 증적 ≥1), 개인정보 흐름 스캔, 번들 내보내기 플래그. | 읽기만(`CJ:366`) | "소스 연결" 판정이 A16a·B05 와 DIFF D-03. 이 체크리스트(5단계)와 대시보드 A16(5단계)은 이름이 비슷하지만 단계가 다른 별개 목록. |
| B14 | 오늘 채울 통제 "done/total" + 진행 막대 | `GET /onboarding/control-todo` → `done / total / percent` | `RO:94-123` → `SO:rank_control_todos:262` | `total` = **`load_catalog()`(오버레이 미병합)** 통제 수, `done` = 성숙도 `auto_evidence`(코드 리뷰·개인정보 흐름 자동증적 대상 id) 통제 수. | 읽기만(`CJ:410`) | `/controls/maturity`(`RC:727`, 병합 카탈로그) DIFF D-13. |
| B15 | 실전 전환 준비 "done/total" | `GET /onboarding/go-live` → `done_count / total` | `SO:build_go_live:228` | 5개 불리언(데모 시드 끔·운영 모드·강한 admin 비번·HTTPS·실소스 연결). | 읽기만 | 단독 |
| B16 | 커넥터 표: 상태 · 오래됨 · 마지막 동기화 · "레코드 n" | `GET /onboarding/connectors` → `connectors[].state / is_stale / last_success_at / records_collected` | `SO:build_connectors:95-137` | `state=connected` ⇔ `records_collected>0` 또는 `entities_saved>0` 또는 `last_success_at` 있음. `records_collected` = `cov.records_collected or cov.entities_saved`. | 읽기만(`CJ:345-347`) | 수집기 표 H05 `records_collected`(원값) DIFF D-17. |
| B17 | (응답에만 있음) `connectors_connected / connectors_total` | `/onboarding/status` | `RO:89-90` | 커넥터 카탈로그 중 connected 수 / 전체. 화면 미표시. | — | D-03 |
| B18 | 등록 자산 (`admin.own.kpi.total`) | `GET /assets/scope-coverage` → `total_assets` | `services/scope_coverage.py:72` | `asset_owners` 레코드 수(수집 여부 무관). | 읽기만 | B01 과 다른 모집단(등록 vs 수집) |
| B19 | 인증범위 커버리지 % (`admin.dyn.scope_cov`), 부제 "monitored / assets" | `in_scope.coverage_pct / monitored / assets` | `services/scope_coverage.py:56-70` | "인증범위 포함" 태그 자산 중 hostname 이 `store.hosts` 에 있는 비율(정수 반올림). | **`CJ:972` 90/60 임계로 등급**(J-22) | C15 커버리지와 이름만 비슷(다른 개념) |
| B20 | 미커버 자산 (`admin.own.kpi.uncovered`) | `in_scope.unmonitored` | 위와 같음 | 인증범위 태그 자산 중 수집 호스트에 없는 수. | 읽기만 | A13 과 다른 개념 |
| B21 | 담당자 없음 (`admin.own.kpi.no_owner`) | `assets_without_owner` | `RAS:69` → `PL:hosts_without_owner:867` | A16b 와 같음. | **`CJ:976` — 필드가 없으면 등록 목록에서 `!o.owner` 를 세는 다른 모집단으로 대체**(J-22) | A16b SAME(서버), 폴백은 DIFF |

### 1-C. 심사 준비 (compliance)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| C01 | 준비율 링 n% · "점검 t건 중 통과 p건 · 준비율 r%" (`dash.pdca.hero_headline`) | `GET /compliance/pdca` → `total_checks`, `status_counts.pass` | `PL:165-169` | `total_checks = len(store.control_checks)`, 상태별 건수. | **`DJ:3308` `rp = round(pass / total_checks × 100)`**(J-10) | A06 SAME(JS 식). `pass_rate` DIFF D-05 |
| C02 | "점검한 항목만 보면 r% (해당 없음 n · 미점검 n 제외)" (`dash.pdca.checked_rate`) | `pass_rate`, `status_counts.not_applicable / not_checked` | `PL:170-171` | `round(pass / (total − not_checked − not_applicable) × 100, 1)`, 분모 0이면 0.0. | 표시 조건만(`DJ:3312-3313`) | 월간 리포트 `pass_rate`(`SRP:381-382`, 분모 `max(checked,1)`) SAME(값), 코드 복사 |
| C03 | 통과 · 경고 · 실패 타일 | `status_counts.pass / warning / fail` | `PL:165-167` | 점검 건 단위 상태 수. | 읽기만 | 진단 H01 부제 SAME |
| C04 | "증적은 N개 통제에 연결돼 있어요" (`dash.pdca.hero_empty_with_ev`) — `total_checks==0` 일 때만 | `controls_with_evidence` | `RC:278-279` | `control_evidence` 중 `control_id` 가 있고 참고 기록이 아닌(`services/evidence.py:is_reference_record:29`) 레코드의 통제 id 종류 수. | 읽기만(`DJ:3324`) | 신선도 행 수 C19 SAME(I8). SoA "증적연결" C18·커버리지 C15 와 DIFF D-14(이름만 같음) |
| C05 | 미조치 합계 (`dash.dyn.pdca.pending_total_card`), 부제 "통제 c · Trivy t · 경보 a · 코드 리뷰 r" | `pending_count`, `pending_sources.*` | `PL:342,344-349` | `len(pending)` = A15 + A07 + A09 + A11 (구성상 항상 합과 같다). 목록은 500건으로 잘리지만(`RC:274-275`) 개수는 전체. | 읽기만(`DJ:3343`) | 진단 H02 SAME(같은 필드). A01 과 DIFF(= A01 − A13 − A14). |
| C06 | 기한초과 (`dash.dyn.pdca.overdue_card`), 부제 "통제+Trivy+Alert" | `overdue_count` | `PL:343` | A12 와 같음(경보는 실제로는 항상 0 기여). | 읽기만 | A12·H03 SAME. D-08 |
| C07 | 취약률 (Fail/Weakness) n% (`dash.pdca.weakness_rate`) | `status_counts.fail / warning`, `total_checks` | 서버는 카운트만 | — | **`DJ:3341-3342` `round((fail+warning)/total_checks×100)`, 30% 이상이면 danger(`DJ:3350`)**(J-11) | 서버 대응 필드 없음 |
| C08 | 출처 칩 4개 · 미조치 표 | `pending_sources`, `pending_remediations[]`(≤500), `pending_truncated` | `PL:220-324` | 정렬 = 기한 초과 우선 → 기한. | 읽기만 | — |
| C09 | PDCA Do 모달 "총 n건 조치 필요 (기한 초과 o건)" (`dash.dyn.pdca.do_subtitle`) | `pending_remediations[]` | — | — | **`DJ:2101,2107-2108` — 잘린(≤500) 목록의 `length` 와 `filter(overdue)` 로 n·o 를 다시 셈**(J-13) | C05·C06 과 500건 초과 시 DIFF D-11 |
| C10 | 상태 분포 막대 "cnt (pct%)" | `status_counts`, `total_checks` | — | — | **`DJ:3390-3393` `pct = cnt / (total_checks ‖ 1) × 100`**(J-12) | 서버 대응 필드 없음 |
| C11 | PDCA Plan / Do / Check / Act | `pdca.plan / do / check / act` | `PL:327-332` | plan = not_checked 건수, do = fail+warning 점검 + trivy + 경보 + 코드 리뷰(= C05), check = total − not_checked − not_applicable, act = pass. | 읽기만(`DJ:3400-3409`) | do == C05 SAME(구성상) |
| C12 | 카테고리 표(섹션별 pass/fail/…/total) | `categories[]` | `PL:177-217` | **`load_catalog()`(오버레이 미병합)** 통제를 유니버스로, 통제 1개 = 대표 상태 1건(fail>warning>pass>not_applicable>not_checked). | 읽기만 | 단위가 통제(상태 합 ≠ C03 의 점검 건수). 트리(C15, 병합 카탈로그)와 통제 수 DIFF D-13 |
| C13 | lite 커버리지 % (`dash.ctl.cov.lite`), 부제 "covered/total · 소스 기준" | `GET /controls/tree` → `coverage.lite.{pct,covered,total,sources}` | `SCC:_coverage:90`, `SCC:build_tree:199` | 병합 카탈로그 통제 중 `evidence_sources ∩ {zabbix, trivy, mori} ≠ ∅` 인 비율(소수 1자리). **status(draft/reviewed) 무관** — `SCC:192-193` 주석("reviewed+증적 연결 통제만 집계")과 코드가 다르다. | 읽기만(`DJ:3959`) | C14 와 소스 집합만 다름 |
| C14 | full 커버리지 % (`dash.ctl.cov.full`) | `coverage.full.*` | `SCC:200` | 위와 같되 소스 = lite + {wazuh, fleet, loki}. | 읽기만 | SoA `evidence_wired`(모든 evidence_sources) DIFF D-14 |
| C15 | 카탈로그 검토 % (`dash.ctl.cov.review`), 부제 "r/t · 초안 d" | `coverage.review.{pct,reviewed,total,draft}` | `SCC:194-206` | 병합 카탈로그 중 `status=="reviewed"` 비율. | 읽기만 | 트리 머리 숫자 C16(JS) 와 모집단 같음 |
| C16 | 트리 머리 "검토 완료 + 증적 r · 초안 증적 d / 전체 t" (`dash.ctl.head_counts`) | `/controls/tree` → `tree[...].controls[].mapped / status` | `SCC:160-167` (`mapped = bool(evidence_sources)`) | — | **`DJ:_ctlHeadCounts:3944-3948` 프레임워크·도메인별로 JS 가 셈**(J-15) | r+d 의 전체 합 = SoA `evidence_wired`(같은 카탈로그일 때) |
| C17 | SoA: 통제 · 적용 · 제외 · 이행 (`dash.soa.*`) | `GET /compliance/soa` → `summary.total / applicable / excluded / implemented` | `services/soa.py:soa_summary:59` | 통제 상태(`control_status`) 기준: 해당없음 = 제외, `impl_status=="Implemented"` = 이행. | 읽기만 | — |
| C18 | SoA: 증적연결, 부제 "그중 검토 완료 r" (`dash.soa.evidence` / `dash.soa.reviewed_sub`) | `summary.evidence_wired`, `rows[]` | `services/soa.py:65` | 카탈로그 `evidence_sources` 가 비어 있지 않은 통제 수(초안 포함, 실제 증적 레코드 유무와 무관). | **`DJ:3246` 부제 r 을 `rows.filter(reviewed && evidence_sources.length)` 로 JS 가 셈**(J-14) | C04·C13·C14 와 DIFF D-14 |
| C19 | 증적 신선도 표: 행 수, 증적 수, 최근 수집(일), 최근 검토(일), 미수집 n | `GET /controls/evidence-freshness` → `controls[].count / age_days / review_age_days / missing / stale / status` | `RC:evidence_freshness_all:440-473` → `services/evidence_freshness.py:compute_freshness:44` | 행 = 참고 기록이 아닌 증적이 1건 이상인 통제. `age_days` = 가장 최근 `generated_at`(없으면 `created_at`) 이후 일수, 90일 초과면 stale. 검토 = 현재 집합 해시에 대한 최신 승인 시각, 180일. | 읽기만(`DJ:3759-3774`) | 행 수 == C04 (I8) |
| C20 | 월별 변경: 새 증적 n · 통제별 n | `GET /controls/change-report?month=` → `new_evidence_count`, `new_evidence_by_control` | `RC:change_report:620-646` → `services/change_report.py:51-56` | 참고 기록이 아닌 증적 중 `generated_at`(없으면 `created_at`) 문자열이 `[YYYY-MM-01T00:00:00+00:00, 다음 달)` 범위(문자열 비교). | 읽기만 | 신선도 `count` 합과는 기간이 달라 비교 불가 |
| C21 | 〃 증적 승인/대체, 신규 Gap, Gap 전이, 재검증(resolved), 신규 예외 | `approvals_by_status`, `new_gap_count`, `gap_transitions`, `resolved_gaps[]`, `new_exceptions[]` | `services/change_report.py:58-79` | 기간 내 승인 스냅샷 상태별 / 생성된 Gap / history 전이. | **`DJ:3901-3902` resolved·신규 예외 수를 배열 `length` 로**(J-16) | `gap_transitions.resolved` 와 같은 값이 응답에 이미 있음 SAME |
| C22 | Gap 기한·예외: 조치 기한 초과 (n) · 예외 만료 (n) · 임박 14일 (n) | `GET /gaps/deadlines` → `overdue[] / expired_exception[] / expiring_soon[]` | `services/gap_workflow.py:evaluate_gap_deadlines:114` | Gap 워크플로 레코드의 `due_date`(날짜) 기준. 열린 Gap 이 기한 지남 / `accepted_exception` 만료 / 14일 이내. | **`DJ:3861-3863` 각 구획 건수 = `rows.length`**(J-17) | A12·A08 과 이름이 겹치나 모집단이 다름 DIFF D-08, D-09 |

### 1-D. 자산 현황 (assets)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| D01 | 전체 PC (`dash.assets.fleet_total`) · 탭 배지 | `GET /assets` → `fleet.total` | `PL:514-528,539-563,680` | fleet alias 가 있는 host_id + (alias 가 없고 `pc-` 접두) 호스트 행 수. hostname dedup 없음. | 읽기만(`DJ:2831,2860`) | B01 DIFF D-06 |
| D02 | PC 온라인 (`dash.assets.online`) | `fleet.online` | `PL:681` | 위 행 중 `status=="online"`. | 읽기만 | D-06 |
| D03 | PC 오프라인 (`dash.assets.offline`) | `fleet.offline` | `PL:682` | `status=="offline"`. **unknown·stale 은 타일이 없다**(total − online − offline 으로만 남음; 상태 선택 상자에는 있음 `api/templates/screens/assets.py:15`). | 읽기만 | D-06 |
| D04 | 전체 서버 (`dash.assets.zabbix_total`) · 탭 배지 | `zabbix.total` | `PL:519-528,567-601,686` | zabbix alias 가 있는 host_id + (alias 없고 `server-` 접두). fleet·zabbix alias 를 둘 다 가진 호스트는 **양쪽 목록에 모두** 들어가고, 둘 다 없는(trivy·wazuh 전용 등) 호스트는 어느 쪽에도 없다. | 읽기만 | D-06 |
| D05 | 서버 온라인 | `zabbix.online` | `PL:687` | `status=="online"`. | 읽기만 | D-06 |
| D06 | 서버 오프라인 | `zabbix.offline` | `PL:688` | `status=="offline"`. | 읽기만 | D-06 |
| D07 | 영향받는 호스트 (`dash.assets.trivy_affected`) · 탭 배지 | `trivy.affected_hosts` | `PL:612-616,695` | **trivy 소스** 열린 취약점이 1건 이상인 `host_id` 수. | 읽기만 | 취약점 리포트 `affected_hosts`(`SRP:277`, 모든 소스·해결 포함) DIFF D-04 |
| D08 | 전체 취약점 (`dash.assets.trivy_total`) | `trivy.total_vulns` | `PL:692` | trivy 열린 취약점 수(전 심각도). | 읽기만 | risk-summary?source=trivy `total`(D11) SAME(같은 필터, 다른 코드). B12 합(모든 소스) DIFF D-04 |
| D09 | CRITICAL · HIGH | `trivy.critical / high` | `PL:693-694` | trivy 열린 critical / high 수. | 읽기만 | A05·B04(모든 소스) DIFF D-04. 조치 E01·E02 SAME(같은 페이로드를 JS 가 다시 셈) |
| D10 | Trivy 표 호스트 위험점수 (`dash.dyn.lbl.risk_score`) | risk-summary?source=trivy → `items[].hostname / score / level` | `RV:303-327` | 서버는 취약점별 점수만 준다. | **`DJ:_setRiskSummary:2255-2266` 이 hostname 별 최대 점수를 JS 로 계산, `DJ:_hostRisk:1782`·`DJ:1840-1845` 가 사용**(J-08) | 서버 `host_risk_scores`(B08, 모든 소스) DIFF D-01 |
| D11 | 위험 매트릭스 9칸 건수 · 등급 칩 4개 · "평가 완료 a / t · 기본수용 n" | risk-summary?source=trivy → `matrix[3][3]`, `by_level`, `assessed`, `total`, `accepted`, `doa` | `RV:298-333` | trivy 열린 취약점을 (영향도, 발생가능성) 칸에 분류. `accepted` = `score ≤ doa and treatment != "mitigate"` 인 건수. | **`DJ:2454` 칸 점수 `imp×lk` 와 등급을 JS `_levelForScore:2425` 로, `DJ:2456` 칸의 "기본 수용" 표시를 `s ≤ _riskDoa` 로 판정**(J-09) | 등급 경계는 도달 가능한 점수(1,2,3,4,6,9)에서 서버 `SR:RISK_LEVELS:45` 와 SAME. 칸 표시 vs `accepted` 건수 DIFF D-12. 위험 대장 DIFF D-02 |
| D12 | PC·서버 표 위험점수 · 쿼리결과수 · 관측수 | `/assets` → `fleet.hosts[].risk_score / query_result_count`, `zabbix.hosts[].risk_score / observation_count` | `PL:553-556,589-594` | 위험점수 = B08 과 같은 서버 값(hostname 키). | 읽기만 | B08 SAME; D10 과 DIFF D-01 |
| D13 | "내 서버" 탭 배지 | — | — | — | **`DJ:1561`·`DJ:2779` fleet+zabbix 목록에서 `_isMyAsset` 로 셈**(J-19) | 서버 대응 필드 없음 |
| D14 | 호스트 상세 조치 현황: 예외 만료 n · 조치기한 초과 n · 조치 계획 없음 n · 조치 예정 n · 미해결 경보 n · total | `GET /dashboard/host-remediation/{hostname}` → `buckets.*.count`, `total` | `RC:host_remediation:203-260` | 그 **host_id 하나**의 열린 critical/high 취약점(모든 소스): 예외일 < 오늘(UTC 날짜) → 만료, 예외일 ≥ 오늘 → 제외(취약점 예외가 없으면 **호스트 담당자 레코드의 예외**도 사용), 계획일 < 오늘 → 초과, 계획 있고 기한 전 → 조치 예정(`planned`), 계획 없음 → `no_plan`. 경보는 `alerts` 버킷. 경보는 `resolved_at is None` 인 critical/high 전부(창 없음, 트리아지 무관, code_review 포함). | 읽기만 | A07·A09·A12 와 DIFF D-08, D-09 |

### 1-E. 조치 (관리 콘솔 remediation)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| E01 | 치명 (`admin.rem.kpi.critical`) | `GET /assets` → `trivy.rows[].vulns[]` | `PL:640-656` (목록만) | — | **`CJ:2479-2482` 이 critical/high 만 골라 `_remVulns` 를 만들고 `CJ:2503-2505` 가 `filter(...).length`**(J-23). 모집단 = trivy 열린 critical/high(예외 건 포함). | D09 SAME(값). A05 DIFF D-04. A07 과는 예외 건만큼 차이 D-09 |
| E02 | 높음 (`admin.rem.kpi.high`) | 위와 같음 | — | — | 위와 같음 | D09 SAME |
| E03 | 계획 없음 (`admin.rem.kpi.no_plan`) | 〃 `plan_text / exception_until` | — | — | **`UK:remState:492-497`**: 예외일 없음 + `plan_text` 없음. | 서버 대응 필드 없음 |
| E04 | 기한 지남 (`admin.rem.kpi.overdue`) | 〃 `plan_target_date` | — | — | `remState`: 예외일 없음 + `plan_text` 있음 + `plan_target_date[:10] < 오늘(브라우저 현지 날짜, `UK:today:458`)`. | A12 DIFF D-08 |
| E05 | 예외 적용 (`admin.rem.kpi.exception`) | 〃 `exception_until` | — | — | `remState`: `exception_until[:10] ≥ 오늘(현지)`. `exception_expired`·`planned` 상태는 KPI 가 없다(다섯 타일 합 ≠ 전체). | PDCA 활성 예외 판정 DIFF D-09 |
| E06 | 호스트별 계획 표의 "기한 지남" | `/assets` → `hosts[].action_target_date` | — | — | **`CJ:2491-2492` `due = slice(0,10)`, `overdue = due < today`**(J-23) | — |

### 1-F. 계정 (accounts)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| F01 | 계정 (`dash.acc.accounts`), 부제 "호스트 n" | `GET /accounts/overview` → `summary.accounts`, `summary.hosts` | `RAG:_overview:133` → `services/account_recon.py:reconcile:72,151-159` | 수집된 (호스트 × 로컬 계정) 행 수 / 계정 수집 호스트 키 수. | `DJ:5307` — `summary.accounts` 가 없으면 `accounts.length`(J-18) | 대사 `ldap_summary.total_accounts`(`PL:488`, 디렉터리 계정) 와 다른 모집단 |
| F02 | 특권 (`dash.acc.priv`) | `summary.privileged` | `services/account_recon.py:156` | 위 행 중 `is_privileged`. | 읽기만 | 대사·리포트 `privileged_accounts`(`PL:489`, `SRP:149`, 디렉터리 계정) DIFF D-21 |
| F03 | 퇴사자 계정 (leaver) | `counts.leaver` | `services/account_recon.py:121-122` | 사용자명이 디렉터리에서 비활성 상태인 행 수. | 읽기만(`DJ:5315-5319`) | — |
| F04 | 미등록 특권 (orphan_priv) | `counts.orphan_priv` | `:126-127` | 특권 + 디렉터리에 없음 + 시스템 계정 아님 + 승인(approved) 없음. | 읽기만 | — |
| F05 | 미승인 sudo (unapproved_sudo) | `counts.unapproved_sudo` | `:128-129` | sudo + sudo 승인 없음. | 읽기만 | — |
| F06 | 휴면 (dormant) | `counts.dormant` | `:130-131` | 마지막 로그인 경과일 > `accounts_dormant_days`(기본 90). 로그인 기록 없으면 제외. | 읽기만 | — |
| F07 | 승인 대기 요청 (`dash.acc.req.pending_title`) | `GET /accounts/approvals` → `approvals[]` | (목록만) | — | **`DJ:5327` `filter(status==="pending").length`**(J-18) | 서버 대응 필드 없음 |
| F08 | 요약 줄 "디렉터리 n" (`dash.acc.dir`) | `summary.directory` | `services/account_recon.py:157` | 디렉터리 계정 사용자명 종류 수. | 읽기만 | `ldap_summary.total_accounts` 와 dedup 여부만 다름 |
| F09 | 자산 미연결 배지(행 단위, `dash.acc.unlinked`) | `accounts[].asset_linked` | `RAG:139-146` → `PL:asset_name_keys:364` | 계정 수집 호스트 키가 자산 이름·host_id·alias 어느 것과도 안 맞으면 false. 건수 타일은 없음. | 읽기만(`DJ:5443`) | 호스트 단위 건수는 A13 의 일부(`account_unmapped_count`, `PL:458`) SAME(같은 `asset_name_keys`) |
| F10 | 호스트 상세의 계정 수 · 이상 수 | `GET /accounts/host/{key}` → `count`, `flagged` | `RAG:174-181` | 그 호스트 키의 계정 행 수 / findings 가 있는 행 수. | 읽기만 | `summary.flagged` 와 같은 식 |

### 1-G. 트리아지 (triage)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| G01 | 전체 (`dash.triage.sum_all`) | `GET /alerts` → `alerts[]` (`total` 도 옴) | `RAL:alerts_list:44-63` | `source≠code_review` 이고 (`observed_at ≥ now−7d`(기본 `days=7`) **또는** 트리아지 상태 `reviewing`) 인 경보. 전 심각도. | **`DJ:937` `_triageAlerts.length`**(서버 `total` 미사용)(J-07) | A04 DIFF D-15 |
| G02 | 미확인 (`dash.triage.sum_new`) | `alerts[].triage.status` | — | — | **`DJ:930,938` 버킷 `pending` 수. 버킷 표 `DJ:_TRIAGE_BUCKET:911`(new→pending 등) 가 JS 에 있다**(J-07) | A10 SAME(정의). A09 DIFF D-07 |
| G03 | 검토 중 (`dash.triage.sum_reviewing`) | 〃 | — | — | 버킷 `reviewing` 수(7일 밖이어도 포함) | 서버 대응 필드 없음 |
| G04 | 조치 완료 (`dash.triage.sum_resolved`) | 〃 | — | — | 버킷 `resolved` 수 | 서버 대응 필드 없음 |
| G05 | 검색·거르기 "n / m" | — | — | — | `DJ:991` | — |

참고: 빈 상태 문구가 "최근 24h 경보 없음"(`dash.dyn.alerts_empty`, `DJ:992`)인데 실제 창은 7일이다.

### 1-H. 진단 창 (관리 콘솔 독)

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| H01 | 전체 점검 (`admin.dyn.metric.total_checks`), 부제 "통과·실패·경고" | `/compliance/pdca` → `total_checks`, `status_counts` | `PL:165-169` | C01·C03 과 같음. | 읽기만(`CJ:2402-2404`) | SAME |
| H02 | 미조치 (`admin.dyn.metric.pending`) | `pending_count` | `PL:342` | C05 와 같음. | 읽기만(`CJ:2406`) | C05 SAME(I11) |
| H03 | 기한 초과 (`admin.dyn.metric.overdue`) | `overdue_count` | `PL:343` | C06 과 같음. | 읽기만 | SAME |
| H04 | 인시던트 (`admin.ov.health.incidents`) | `GET /incidents` → `total` | `api/routes/incidents.py:29` | 인시던트 목록 수(필터 없음 호출). | **`CJ:2408` `inc.total ‖ incidents.length`** — total 이 0 이면 배열 길이로 대체(J-25) | — |
| H05 | 수집기 표: 호스트 수(이미지 대상 n) · 마지막 성공(경과) · 기준(SLA) · 수집 · 정규화 · 저장 | summary → `source_coverage[]` | `PL:_source_coverage:890-938` | 행 = 기본 5소스(fleet·wazuh·zabbix·trivy·host_log) ∪ alias 소스 ∪ `source_syncs` 소스 **전부**(미설정 포함). | **`CJ:2432-2433` 경과 시간 = `Date.now() − last_success_at`, `CJ:2450` 독 경고점 = `is_stale` 또는 status 가 /error\|fail/ 에 맞음**(J-24) | B05 목록과 행 집합이 다름(I5) |

### 1-I. 감사 로그

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| I01 **[잠금 — §6]** | "총 n건" (`admin.dyn.col.total`) · 잘림 안내 "최근 shown건 (전체 total건)" | `GET /admin/logs` → `total`, `logs[]`(≤1000) | `RA:unified_logs:170-201`, `RA:_collect_events:110-167` | 7개 출처를 합친 이벤트 수(필터 적용 후, limit 전): 메모리 행동 로그(최근 2000건만, `api/server.py:582`) + 메모리 자산 변경 이력 + 트리아지 history + 인시던트 history·노트 + 증적 이벤트(최근 2000) + 계정 승인 + 통제 증적(참고 기록 포함, 라벨만 `reference`). | `CJ:1947` — `total` 없으면 `logs.length` | "전체"가 아니라 메모리·limit 창의 합. I02 와 DIFF D-20 |
| I02 **[잠금 — §6]** | "행동 감사로그 무결성 정상 — count건 해시체인 검증" (`admin.log.chain_ok`) | `GET /admin/audit-log/verify` → `count`, `ok`, `broken_at`, `source`, `full` | `RA:audit_log_verify:75-102` → `api/server.py:verify_audit_chain:220-245` | `count = len(entries)`. entries = DB `ui_audit_log` 의 최근 100000행(`repositories/state_postgres.py:565-575`), DB 가 비었거나 오류면 메모리 최근 창. 끊겨도 `count` 는 불러온 전체 행 수(검증에 성공한 행 수가 아님). | 읽기만(`CJ:1979`) | `/admin/action-audit-log.total`(메모리 ≤2000, `RA:41-46`) DIFF D-20 |
| I03 **[잠금 — §6]** | "보류 중인 감사 항목 n건" (`admin.log.chain_unpersisted`) | verify → `unpersisted` | `RA:98` | DB 기록 실패로 아직 체인에 못 들어간 항목 수. | 읽기만 | — |

### 1-J. 코드 리뷰 탭

| ID | 라벨 (i18n 키) | API · 필드 | 서버 계산 | 정의 | JS 추가 계산 | 중복·판정 |
|---|---|---|---|---|---|---|
| J01 | 스캔별 findings 수(요약 문장·"findings n") | `GET /evidence?delta=code_review_scan&limit=10` → `events[].findings_count`, `summary` | `RS:552`(`len(findings)`), `RS:evidence_list:959-976` | 그 스캔 인제스트 때 받은 finding 수(**전 심각도**, 트리아지 무관). 목록은 **최근 증적 이벤트 10건을 먼저 자른 뒤** `delta` 로 거른다(`RS:969-975`) → 다른 종류 이벤트가 많으면 스캔이 10건보다 적게 보인다. | **`DJ:_fc:5087-5091` — `findings_count` 가 없으면 `summary` 에서 정규식 `findings (\d+)` 로 뽑음**(J-20) | A11(높음 이상·최신 스캔·미조치) 과 비교 불가 D-19 |
| J02 | "이전 n회 · findings 변동: a → b" / "결과 다름" 배지 | 〃 `envelope.input_signature` | — | — | **`DJ:5093-5099` 같은 `input_signature` 인데 findings 수가 다르면 비결정으로 JS 가 판정, `DJ:5128-5146` 묶음·추이 문자열**(J-20) | 서버 `scan-diff.nondeterministic`(`SD:summarize_diff:99`, 신규·제거·심각도 변경 기준) 과 판정 기준 DIFF |
| J03 | 변경 비교: 신규 · 제거 · 유지 | `GET /controls/code-review/scan-diff?repo=` → `diff.new_count / removed_count / unchanged_count` | `RS:code_review_scan_diff:614-667` → `SD:diff_findings:42` | 최근 2개 스캔(또는 base/head 커밋)의 finding 을 줄 독립 식별자로 대조. `moved_count`·`modified_count` 는 응답에 있으나 화면 미표시(신규+제거+유지 ≠ 전체일 수 있음). `finding_ids` 가 없는 옛 스캔은 `exact=false`. | 읽기만(`DJ:5907-5909`) | 최신 스캔 판정은 A11 과 같은 `latest_scan_findings`(`RS:647`) |
| J04 | Δ | `count_delta` | `RS:666` | 두 스캔 이벤트의 `findings_count` 차. | 읽기만 | `new_count − removed_count` 와 같아야 하나 옛 스캔(`exact=false`)에서는 다를 수 있음 |

## 2. 불일치·중복 목록

### 2-1. DUPLICATE-DIFFERENT (사용자 영향 순)

| # | 무엇 | 차이 (코드 근거) | 화면에서 보이는 증상 | 가장 작은 수정 |
|---|---|---|---|---|
| D-01 **[해결 — §6]** | 호스트 위험점수 | 서버 `SR:host_risk_scores:210` 은 **모든 소스** 열린 취약점의 최댓값(B08·B09·D12). 자산 Trivy 탭은 `risk-summary?source=trivy`(`DJ:301`, `DJ:2290`) 응답을 `DJ:_setRiskSummary:2255` 가 hostname 별 최대로 다시 계산(trivy 만). 히어로 "매우높음 위험"(A02)도 trivy 만. Fleet 도 취약점을 만든다(`collectors/fleet_api.py:298`). | 같은 호스트가 서버 표에서는 9점, Trivy 표에서는 6점. | `/assets` 의 `trivy.rows[]` 에 서버 `risk_score/risk_level` 을 싣고 JS `byHost` 삭제. 히어로는 소스 필터 없는 값 또는 라벨에 "(Trivy)" 명시. **의심 확인됨.** |
| D-02 **[해결 — §6]** | 위험 대장 리포트 점수 | `SRP:build_risk_register_report:287-357` 이 `vuln_risk` 를 쓰지 않고 자체 복사본: `assess_risk(...)` 에 `exception_expired` 를 넘기지 않음(`SRP:330-331`), 중요도 계산도 복사(`SRP:306-308`), trivy 만(`SRP:314`). | 예외가 만료된 취약점이 화면에서는 한 등급 높고 내려받은 대장에서는 낮다. | 루프 본문을 `vuln_risk(v, hostname, asset_owners=..., vuln_actions=..., risk_register=...)` 호출로 교체(`vuln_actions` 인자 추가). **의심 확인됨.** |
| D-03 **[해결 — §6]** | "보고 중/연결된/정상 소스" | ① `PL:reporting_sources:887`(sync 행 있음 or host_count>0) ② readiness `RC:374`(host_count>0 만) ③ 온보딩 `SO:109-114`(records>0 or last_success 있음, 커넥터 카탈로그 한정) ④ `/health` `pages.py:120-134`(success·running, 전체 행) ⑤ 리포트 `SRP:216,409`(status==success, stale 무시). | 콘솔 "보고 중 4", 대시보드 레일 "소스 2개 연결", 리포트 "healthy 3". | readiness 를 `len(reporting_sources(_source_coverage(store)))` 로 교체(툴팁 `dash.setup.c1` 문구도 함께). 나머지는 `MetricSnapshot.sources_*` 로. **의심 확인됨(①≠②).** |
| D-04 **[해결 — §6]** | Critical/High 취약점 수 | 대시보드·콘솔 `PL:100-101` 모든 소스. 자산·조치 `PL:613,693-694` trivy 만. 리포트 `SRP:248-249,276` 는 해결된 것까지 포함. | 히어로 "Critical 12" → 눌러 들어간 Trivy 탭 "CRITICAL 9". | 스냅샷에 `vulns_open_by_source_severity` 하나를 두고 화면은 `all`/`trivy` 를 라벨과 함께 고른다. 당장은 `/assets` 응답에 `all_sources: {critical, high}` 추가. |
| D-05 **[해결 — §6]** | 준비율(통과율) | JS `DJ:331,378,3308` = pass / 전체 점검. 서버 `PL:171` `pass_rate` = pass / (전체 − 미점검 − 해당없음). | 큰 숫자(준비율)는 JS 계산이라 테스트 불가, 리포트의 pass_rate 와 다르다. | 서버가 `readiness_pct`(정수) 를 주고 JS 세 곳은 그 필드만 표시. |
| D-06 **[해결 — §6]** | 호스트 수·온라인/오프라인/미상 | `SV:latest_host_status_view`(hostname dedup, B01) vs `PL:build_assets_payload`(alias 기준, 두 목록 중복·누락, D01~D06) vs `SRP:93,393`(`len(store.hosts)`) vs 대사 `PL:454`(host_id 수) vs readiness `assets`(`RC:375`, 아티팩트 제외). 미상: `PL:97` 은 stale 포함, `SRP:96-97` 은 unknown·stale 분리, 자산 화면은 타일 없음. | "전체 호스트 23" ≠ "전체 PC 10 + 전체 서버 15". | `hosts_total/online/offline/unknown/stale` 을 스냅샷 한 곳에서(같은 dedup). 자산 응답에 `unknown`,`stale` 필드 추가. **stale→unknown 합산 의심 확인됨(의도된 동작, 라벨만 "알 수 없음").** |
| D-07 **[해결 — §6]** | 미트리아지/미확인 | 타일 A09 `PL:303` 은 "resolved·superseded 가 아닌 것"(reviewing 포함). 부제 A10 `RC:341`·트리아지 G02 는 `pending` 만. | 타일 5건인데 부제 "전체 미확인 3건"(부분이 전체보다 큼). | `PL:303` 조건을 `status == "pending"` 으로 맞추거나 라벨을 "미해결 경보"로. 검토 중은 별도 필드. |
| D-08 **[해결 — §6]** | "기한 초과/지남" | PDCA `PL:233,279`(통제 점검 + trivy, datetime 비교, UTC) / 조치 화면 `UK:remState:495`(trivy, `plan_text` 필요, 예외 없는 것만, **브라우저 현지 날짜**) / 호스트 상세 `RC:240`(UTC 날짜, 모든 소스) / Gap `gap_workflow.py:142`. | 작업 큐 "기한 초과 4" vs 조치 탭 "기한 지남 2". 기한 당일은 PDCA 만 초과로 본다. | 서버가 취약점별 `remediation_state`(E03~E05 의 상태) 를 계산해 `/assets` 에 싣고 `remState` 삭제; 날짜 경계는 한 함수(`date < today_utc`)로. |
| D-09 **[해결 — §6]** | 예외 활성/만료 판정 | `PL:246-257`(datetime `> now`, 날짜만이면 당일 00:00 UTC 만료) / `SR:exception_expired:175`(UTC 날짜 `< 오늘`, 당일은 유효) / `RC:228-239`(취약점 예외가 없으면 **호스트 담당자 예외** 사용) / `UK:remState:494`(현지 날짜) / `RC:292-306` 임박 계산은 취약점 존재·열림 여부 미확인. | 예외 만료일 당일에 PDCA 는 미조치로 세고 위험점수는 아직 보정 안 함. | `services/metrics.py` 에 `exception_state(action, today)` 하나. 호스트 수준 예외를 쓸지 여부를 한 곳에서 결정. |
| D-10 **[해결 — §6]** | 미매핑 자산 | 작업 큐 `PL:456` = alias 없는 호스트 + 계정 미연결 호스트. 리포트 `SRP:99` = alias 없는 호스트만. 계정 화면은 행 배지만. 심사 준비 "미조치 합계"에는 A13·A14 가 없다(A01 과의 차이). | 대시보드 "증적 공백 14" vs 심사 준비 "미조치 합계 9". | 심사 준비 카드 부제에 "자산 대사 n · 접속기록 n 은 별도" 를 서버 필드로 표시(또는 같은 6개 분해를 양쪽에). |
| D-11 **[해결 — §6]** | Do 모달 건수 | `DJ:2101,2107` 이 잘린 목록(≤500, `RC:274-275`)에서 다시 셈. | 500건 초과 시 모달 "총 500건", 카드 "미조치 합계 730". | 모달이 `d.pending_count`, `d.overdue_count` 를 쓰게 2줄 수정. |
| D-12 **[해결 — §6]** | DoA 기본 수용 | 서버 `RV:318` 은 건별(`score ≤ doa and treatment != "mitigate"`), JS `DJ:2456` 은 칸 단위(`s ≤ doa`). | 칸은 "기본 수용"인데 머리줄 기본수용 건수는 그 칸 건수보다 적다. | 서버가 `accepted_matrix[3][3]` 를 함께 주거나 칸 문구를 "DoA 이하"로. |
| D-13 **[해결 — §6]** | 카탈로그 원본 | `PL:177-178`(카테고리 표)·`RO:106`(control-todo) 은 `load_catalog()`. 트리·성숙도·SoA 는 `RC:_merged_catalog:123`(governance 정본 + 오버레이). | 통제를 추가/임포트하면 트리 통제 수와 카테고리 표·"오늘 채울 통제" 분모가 다르다. | 두 호출부에 병합 카탈로그를 인자로 넘김(`build_pdca_payload(..., catalog=)`). |
| D-14 **[해결 — §6]** | "증적 연결" 세 가지 | C04 = 증적 **레코드**가 있는 통제 수(`RC:278`). C18 = 카탈로그에 `evidence_sources` 가 적힌 통제 수(`soa.py:65`). C13/C14 = 그중 특정 소스 집합과 겹치는 수(`SCC:92`). | 같은 화면에 "증적연결 64", "증적은 12개 통제에 연결", "full 커버리지 31%". | 라벨 분리: "증적 소스 지정"(카탈로그) / "증적 기록 있음"(레코드). 스냅샷 필드명도 `controls_evidence_source_mapped` / `controls_with_evidence_records`. |
| D-15 **[해결 — §6]** | 24h 경보 | `PL:88-90` high+ · code_review 포함 · 해소 포함. `SV:148-152` 전 심각도 · host_id 있는 것만. 트리아지 `RAL:59` 7일 · code_review 제외. | "24h 경보 6" 을 눌러 간 트리아지에 해당 건이 없다(code_review 건). | `PL:88-90` 에 `source != "code_review"` 추가(운영 경보로 통일), 호스트 표 열 이름을 "경보 24h(전체)"로. |
| D-16 **[해결 — §6]** | 호스트별 취약점 수 vs 위험점수 | `SV:154-187` 건수는 host_id 한 개 것만, 점수는 hostname 전체. | 위험점수 9인데 그 행 취약점 0건. | dedup 시 같은 hostname 의 건수를 합산. |
| D-17 **[해결 — §6]** | 커넥터 "레코드 n" | `SO:109` `records_collected or entities_saved`. 수집기 표는 원값. | 커넥터 표 46, 수집기 표 "수집 0 · 저장 46". | 커넥터 카드에 두 필드를 그대로 싣기. |
| D-18 **[해결 — §6]** | 소스별 호스트 수 | `PL:_source_coverage:900-901` hostname(소문자) 종류 수. 대사 `PL:442-443`·리포트 `SRP:98` host_id 수. | 중복 host_id 가 있으면 소스 표와 리포트가 다르다. | 한 헬퍼(`hosts_by_source(store)`)로. |
| D-19 **[해결 — §6]** | 코드 리뷰 건수 | J01 = 스캔 당시 전 심각도 finding 수. A11 = 높음 이상·최신 스캔·미조치. | "findings 12" 스캔인데 작업 큐 3. | 스캔 이벤트에 `high_plus_count` 저장 또는 화면 도움말 유지(현재 `dash.ctl.diff_basis` 가 설명). |
| D-20 **[해결 — §6]** | 감사 로그 건수 | I01 통합 total(메모리·limit 창 합) / I02 체인 count(DB 최근 10만) / `action-audit-log.total`(메모리 ≤2000). | "총 2,431건" 과 "n건 해시체인 검증" 이 서로 다른 모집단. | verify 응답에 `db_rows`(= `SELECT count(*)`) 추가, 통합 total 옆에 "창 한정" 표기. |
| D-21 **[해결 — §6]** | 특권 계정 | F02 = 로컬 계정 행. 대사·리포트 = 디렉터리 계정. | 계정 탭 "특권 14", 리포트 "privileged 3". | 필드명 분리(`local_privileged_accounts` / `directory_privileged_accounts`). |

DUPLICATE-SAME(값은 같지만 코드가 두 벌 — 한쪽을 지울 대상): `RC:_live_gaps:744-781` ↔ `RC:_evidence_gaps_payload:284-346` / `DJ:_levelForScore:2425` ↔ `SR:RISK_LEVELS:45-51` / `OJ:HOST_STATUS_ORDER:28` ↔ `PL:_latest_status_sort_key:1161` / `SRP:381-382` pass_rate ↔ `PL:170-171` / `RV:296-307` trivy 열림 필터 ↔ `PL:613` / `DJ:_GAP_TOTAL_KEYS:429` ↔ `RC:344-345`.

### 2-2. JS 가 숫자를 계산·결정하는 곳

| # | 위치 | 하는 일 | 서버로 옮길 필드 |
|---|---|---|---|
| J-01 **[해결 — §6]** | `DJ:_gapTotal:430-434` | `total` 없으면 6키 합산(옛 서버 호환). 서버가 항상 `total` 을 주므로 죽은 분기. | 분기 삭제(`gaps_total`) |
| J-02 **[해결 — §6]** | `DJ:331`, `DJ:378` | 준비율 = round(pass/total×100) | `readiness_pct` |
| J-03 **[해결 — §6]** | `DJ:301-302,322` | risk-summary 실패 시 매우높음·높음을 0 으로 표시 | 실패는 '–' (값 없음과 0 구분) |
| J-04 **[해결 — §6]** | `DJ:484,499` | 진행도 n 과 % 를 상수 5 로 계산 | readiness `done`,`total`(이미 있음) |
| J-05 **[해결 — §6]** | `DJ:_computeMyVulnSummary:268-282` | 내 서버 취약점 합·조치 수·조치율 | `my_vulns_total`, `my_vulns_actioned`(사용자별) |
| J-06 **[표시 규칙으로 유지 — §6]** | `DJ:290`, `DJ:368` | 조치율 톤 임계 80/50 | 임계는 표시 규칙으로 유지 가능(값 아님) |
| J-07 **[해결 — §6]** | `DJ:911,926-940` | 트리아지 전체·미확인·검토 중·조치 완료 수, 상태→버킷 표 | `/alerts` 응답 `counts{pending,reviewing,resolved}` |
| J-08 **[해결 — §6]** | `DJ:_setRiskSummary:2255-2266`, `DJ:1782` | 호스트별 최대 위험점수 | `/assets` `trivy.rows[].risk_score` |
| J-09 **[해결 — §6]** | `DJ:2425`, `DJ:2454-2456` | 칸 점수·등급·기본 수용 판정 | `matrix_cells[{impact,likelihood,score,level,count,accepted}]` |
| J-10 **[해결 — §6]** | `DJ:3308` | 심사 준비 링 % | `readiness_pct` |
| J-11 **[해결 — §6]** | `DJ:3341-3342,3350` | 취약률 %, 30% 임계 톤 | `weakness_pct` |
| J-12 **[해결 — §6]** | `DJ:3390-3393` | 상태별 비율 | `status_pct{}` 또는 그대로(단순 비율) |
| J-13 **[해결 — §6]** | `DJ:2101,2107-2108` | Do 모달 총건수·기한초과(잘린 목록) | `pending_count`,`overdue_count`(이미 있음) |
| J-14 **[해결 — §6]** | `DJ:3246` | SoA 증적연결 중 검토 완료 수 | `summary.evidence_wired_reviewed` |
| J-15 **[해결 — §6]** | `DJ:_ctlHeadCounts:3944-3948` | 프레임워크·도메인별 검토+증적 / 초안 증적 / 전체 | 트리 노드에 `counts{reviewed_mapped,draft_mapped,total}` |
| J-16 **[해결 — §6]** | `DJ:3901-3902` | resolved·신규 예외 건수 = 배열 길이 | `gap_transitions.resolved` 등 기존 필드 사용 |
| J-17 **[해결 — §6]** | `DJ:3861-3863` | Gap 기한 구획 건수 = 배열 길이 | `counts{overdue,expired,soon}` |
| J-18 **[해결 — §6]** | `DJ:5307`, `DJ:5327` | 계정 수 폴백, 승인 대기 수 | `summary.pending_approvals` |
| J-19 **[해결 — §6]** | `DJ:1561`, `DJ:2779` | 내 자산 수 | 사용자별 필드(선택) |
| J-20 **[해결 — §6]** | `DJ:5087-5099`, `DJ:5128-5146` | findings 수 정규식 폴백, 비결정 판정, 추이 | 이벤트에 `findings_count` 항상, `nondeterministic` 서버 판정 |
| J-21 **[표시 규칙으로 유지 — §6]** | `CJ:279-280` | 정상 수집기 톤 | `sources_health_state` (값 아님 — 유지 가능) |
| J-22 **[해결 — §6]** | `CJ:972`, `CJ:976` | 커버리지 등급 임계 90/60, 담당자 없음 폴백(다른 모집단) | 폴백 삭제 |
| J-23 **[해결 — §6]** | `CJ:2479-2482,2491-2492,2503-2507`, `UK:remState:492-497` | 조치 KPI 5종 전부, 조치 상태, 계획 기한 지남 | `/assets` `trivy.remediation_counts{critical,high,no_plan,overdue,exception,exception_expired,planned}`, 건별 `remediation_state` |
| J-24 **[해결 — §6]** | `CJ:2432-2433`, `CJ:2450` | 수집 지연(초), 독 경고점 | `source_coverage[].lag_seconds`, `overview.sources_unhealthy` |
| J-25 **[해결 — §6]** | `CJ:2408` | 인시던트 수 폴백 | `total` 만 사용 |
| J-26 **[해결 — §6]** | `DJ:419-421`, `DJ:458` | 첫 방문 여부(소스 0·호스트 0·레코드 0) 판정 | `overview.is_empty` |

### 2-3. 요청받은 의심 항목 판정

| 의심 | 판정 | 근거 |
|---|---|---|
| readiness 는 `host_count>0`, 콘솔 카드는 `reporting_sources()` | **확인** | `RC:374` vs `PL:84,887` (D-03) |
| 취약점 탭은 `risk-summary?source=trivy`, 호스트 위험은 모든 열린 취약점의 최댓값 | **확인** | `DJ:301,2290,2255` vs `SR:210-232`, `context.py:251` (D-01) |
| `reports.py` 위험 대장이 만료 예외를 무시 | **확인** | `SRP:330-331` — `exception_expired` 인자 없음 (D-02) |
| 레포 최신 스캔이 0건일 때 latest-scan 로직 | **확인(부분)** | `SD:latest_scan_findings:126-140` 은 행이 있는 스캔만 안다 → 0건 스캔 뒤에는 그 전 스캔이 "최신". 인제스트의 `supersede_previous_scans`(`RS:497-500`, `SD:166-172`)가 **pending 만** superseded 로 바꾸므로 (a) supersede 도입 전 데이터, (b) 상태가 `reviewing` 인 옛 finding 은 0건 스캔 뒤에도 A11 에 남는다. 최신 스캔에 finding 이 1건이라도 있으면 같은 `reviewing` 건이 빠진다(일관되지 않음). |
| 대시보드 `_gapTotal` "옛 서버 호환" 합산 | **확인(무해한 죽은 분기)** | `DJ:430-434`; 서버는 항상 `total` 을 준다(`RC:343-345`). 키 목록이 서버와 같아 현재 값은 같다(J-01). |
| stale 호스트를 unknown 으로 셈 | **확인(의도)** | `PL:96-97`. 리포트는 분리(`SRP:96-97`), 자산 화면은 타일 없음 (D-06) |
| `MORI_ALERT_WINDOW_DAYS` 가 `ingested_records` 에 미치는 영향 | **확인** | `PL:107` `len(store.alerts)` ← `repositories/postgres.py:541-555`. 창을 줄이면 "수집 레코드" 가 줄고, 해결된 옛 경보가 빠질 때마다 숫자가 감소한다(누적 건수가 아님). A04·B10·G01 은 24h/7d 창이라 기본값 90 에서는 영향 없음. |

## 3. 불변식 후보

| # | 불변식 | 비교할 필드 | 오늘 상태 | 이유 |
|---|---|---|---|---|
| I1 **[잠금 — §6]** | 대시보드 "증적 공백" = 작업 큐 타일 합 | `evidence-gaps.total` vs Σ `gaps[k]` (k = `vuln_pending, untriaged_alerts, code_review_pending, control_pending, unmapped_assets, access_uncovered`) | **HOLDS**(6개 타일) / 8개 타일 전체 합으로는 **BROKEN(설계)** | `RC:343-345`. `overdue`·`exceptions_expiring` 은 합계 밖. 테스트는 6키로 고정하고 "8개 합이 아님"을 함께 단언. |
| I2 **[잠금 — §6]** | "미조치 합계" = 통제 + Trivy + 경보 + 코드 리뷰, 그리고 I1 과의 차 = 미매핑 자산 + 접속기록 미수집 | `pdca.pending_count` vs Σ `pdca.pending_sources.*`; `evidence-gaps.total − pdca.pending_count` vs `gaps.unmapped_assets + gaps.access_uncovered` | **HOLDS**(같은 스냅샷일 때) | `PL:342-349` 구성상 동일. 차이 식은 `RC:343-345`. 단 두 엔드포인트를 따로 부르면 시점 차로 일시 불일치 가능 → 테스트는 한 store 에 대해 두 함수를 직접 호출. 대사 예외 시 0 으로 삼킴(`RC:319-320`). |
| I3 **[잠금 — §6]** | critical/high 취약점 수: 대시보드 = 자산 = 조치 = 콘솔 카드 | `summary.overview.critical_vulns/high_vulns` vs `assets.trivy.critical/high` vs (조치: `assets.trivy.rows[].vulns[]` severity 카운트) | 대시보드 = 콘솔 **HOLDS**(같은 필드). 자산 = 조치 **HOLDS**(같은 페이로드). 대시보드 vs 자산 **BROKEN** | `PL:100` 모든 소스 vs `PL:613` trivy 만. Fleet 취약점이 1건이라도 있으면 다르다(D-04). |
| I4 **[잠금 — §6]** | 미트리아지(높음 이상·7일) ≤ 트리아지 화면 미확인 전체 | `gaps.untriaged_alerts` ≤ `untriaged_alerts_all` (= `/alerts` 에서 status pending 수) | **BROKEN** | 타일은 `reviewing` 을 포함(`PL:303`), 전체 미확인은 `pending` 만(`RC:341`). 높음 이상 경보가 검토 중이면 부분 > 전체(D-07). |
| I5 **[잠금 — §6]** | 정상 수집기 ≤ 보고 중인 소스; 목록 = 진단 수집기 표 | `overview.sources_healthy ≤ overview.sources_reporting`; `overview.sources_reporting_list` vs `source_coverage[].source` | 부등식 **HOLDS**(`PL:84-85` 부분집합). 목록 일치 **BROKEN** | 진단 표는 `source_coverage` 전체 행(미설정 포함, `CJ:579`). "미설정이 아닌 행"으로 좁혀도, sync 기록 없이 alias 만 있는 소스는 status `inactive` 인데 보고 중에 포함된다(`PL:887` 의 `or host_count > 0`). 비교는 `details.sources_reporting[].source` 로 해야 한다. |
| I6 **[잠금 — §6]** | 호스트 위험점수 = 그 호스트 취약점 매트릭스 점수의 최댓값, 모든 화면 동일 | `summary.latest_status[].risk_score` = `summary.risk_summary[].risk_score` = `assets.{fleet,zabbix}.hosts[].risk_score` = max(`risk-summary(소스 필터 없음).items[hostname].score`) | 서버 필드끼리 **HOLDS**. Trivy 탭(JS)·히어로·위험 대장과는 **BROKEN** | D-01, D-02. 불변식 테스트는 `risk-summary`(source 없이) 의 hostname 별 max 와 서버 `risk_score` 를 비교하고, `?source=trivy` 를 쓰는 JS 경로는 제거 대상. |
| I7 **[잠금 — §6]** | "담당자 없음"(대시보드 진행도) = 콘솔 자산·담당자 "담당자 없음" | `readiness.steps[owners].count` vs `scope-coverage.assets_without_owner` | **HOLDS** | 둘 다 `PL:hosts_without_owner:867`(`RC:376`, `RAS:69`). JS 폴백 `CJ:976` 은 다른 모집단이라 삭제 대상. |
| I8 **[잠금 — §6]** | "증적 연결 통제 수" = 증적이 있는 신선도 행 수; 참고 기록은 어디에도 안 셈 | `pdca.controls_with_evidence` vs `len(evidence-freshness.controls)` | **HOLDS** | `RC:278-279` 와 `RC:453-457` 이 같은 필터(`control_id` 있음 + `counts_as_evidence`). 참고 기록 제외 확인: `RC:140-141, 278, 456, 642, 1098-1100`, `evidence_approval.py:50`, `RO:69`. 예외(건수 아님): 통합 로그는 참고 기록도 `reference` 라벨로 나열(`RA:162-165`), `RC:_log_review_records:1613` 은 `source=="log_review"` 로만 거른다(재분류 대상이 아니라 실해 없음). |
| I9 **[잠금 — §6]** | 코드 리뷰 미조치 = 레포별 최신 스캔 기준 | `gaps.code_review_pending` vs (레포별 최신 `code_review_scan` 이벤트의 `finding_ids` 중 high+ 이고 트리아지 resolved 아님) | **BROKEN(경계)** | 최신 스캔이 0건이면 `latest_scan_findings` 가 그 전 스캔을 최신으로 본다(`SD:131-132`). supersede 가 pending 만 대체하므로 `reviewing` 상태·supersede 이전 데이터가 남는다(§2-3). 수정: 최신 스캔 판정을 증적 이벤트(`scan_time`/`finding_ids`)에서. |
| I10 **[라벨 분리 — §6]** | 감사 로그: 체인 검증 건수 = 행동 감사로그 DB 행 수 | `audit-log/verify.count` vs `SELECT count(*) FROM ui_audit_log` | **NOT COMPARABLE**(API 로는) / DB 기준 **HOLDS**(행 < 100000, `source=="db"`) | DB 행 수를 주는 API 필드가 없다. `action-audit-log.total` 은 메모리 창(≤2000, `server.py:582`)이라 2000건을 넘으면 다르다. DB 가 비거나 조회 실패면 조용히 메모리 창으로 대체(`RA:85-91`). 테스트는 repo 를 직접 세거나 `db_rows` 필드를 추가(D-20). |
| I11 **[잠금 — §6]** | 진단 "미조치" = 심사 준비 "미조치 합계" | `pdca.pending_count` (같은 엔드포인트·같은 필드) | **HOLDS** | `CJ:2406` 과 `DJ:3343` 이 같은 필드. 단 PDCA Do 모달은 **BROKEN**(D-11). |
| I12 **[잠금 — §6]** | 모든 시각 필드는 UTC ISO8601 `Z`; JS 는 시각 문자열을 자르지 않음 | 응답 전체 순회 | **BROKEN** | 아래 목록. |
| I13 **[잠금 — §6]** | 모든 증적: 저장된 `content_hash` == 다시 계산한 `content_hash` | `control_evidence[].content_hash` vs `services/evidence.py:content_hash(rec)` | 프로세스 안에서는 **HOLDS**, 재시작을 넘으면 **BROKEN(알려진 shortcut)** | 모든 쓰기 경로가 `stamp_evidence` 를 거친다(`RC:108`, `RS:373`, `privacy.py:541`). 재분류는 `classification` 만 바꾸고 해시 키에 없다(`evidence.py:15-22, 35-44`). 그러나 `content_hash` 는 DB 컬럼이 없어 부팅 때 다시 계산하며(`server.py:667-673`), DB 에 없는 내용 필드(`source_event_id, repo, commit, findings_count, verified, summary`)를 가진 코드 리뷰·개인정보 흐름 증적은 재시작 후 해시가 달라진다(같은 주석에 명시). `version` 은 `setdefault` 라 내용이 바뀌어도 옛 해시 접두를 유지(`evidence.py:56`). 예전 재분류 코드는 `source` 자체를 덮어써 해시가 바뀌었다(`evidence.py:25-26`). |
| I14 **[잠금 — §6]** | stale 호스트는 어떤 화면에서도 온라인으로 세지 않음 | `overview.online_hosts`, `assets.fleet.online`, `assets.zabbix.online`, 리포트 `summary.online` — 모두 `status=="online"` 만 | **HOLDS**(호스트 status 기준) | `PL:94,681,687`, `SRP:94,394`. 주의: `stale` status 는 Zabbix 웹 시나리오 경로에서만 생긴다. 수집기 자체가 오래돼도(`source_coverage.is_stale`) 호스트는 마지막 `online` 을 유지한다 → "소스가 stale 이면 그 소스의 호스트를 online 으로 세지 않는다"는 강한 형태는 **BROKEN**(구현 없음). |

I12 위반 목록

- `Z` 가 아닌 `+00:00` 로 나가는 시각(대부분 `datetime.now(tz=utc).isoformat()`): `RC:186`(증적 문서 generated_at), `RC:451,473`(신선도 generated_at), `RC:543,582`(승인 시각), `RC:658,660`(gaps/deadlines generated_at), `RC:671,712`(Gap), `RC:1022`(통제 상태 updated_at), `RC:1346,1442,1657`(증적 created_at), `RC:1514`(스냅샷 last_run), `RS:361,425,826,921`(증적 이벤트·`scan_time`), `api/routes/privacy.py:173,196,217,266,429,446,521`, `api/routes/control_governance.py:86`, `SCC:280`, `SRP:_isoformat:44-45`(모든 리포트 generated_at·호스트 last_seen), `api/auth.py:31`, `repositories/state_postgres.py:295,666,695,796,835-837,875,915,967,1188,1202`.
- 타임존 표기가 아예 없는 시각 문자열: 접속 발자취 `services/loki_client.py:180`(`"%Y-%m-%d %H:%M:%S"` UTC) → `DJ:5383` 이 그대로 표시(다른 화면은 현지 시각).
- 문자열 비교로 기간을 거르는 곳(형식이 섞이면 어긋남): `services/change_report.py:20-29`(`+00:00` 경계 문자열 vs 저장된 시각 문자열), `RA:188-193`(통합 로그 날짜 필터, 출처마다 형식 다름), `SD:138-140`(`scan_time` 문자열 비교 — 한 형식이라 현재는 안전).
- JS 가 시각/날짜 문자열을 자르는 곳: `UK:493`(`exception_until`·`plan_target_date` `slice(0,10)` 후 현지 오늘과 비교), `CJ:2491`(`action_target_date.slice(0,10)`), `DJ:1663`, `DJ:1718`, `DJ:1719`(예외일·계획일 원문 자르기), `DJ:4377`(`last_run` ISO 를 `slice(0,10)` → UTC 날짜가 보임). `slice(0,16)`·`slice(0,19)`·`substring` 으로 시각을 자르는 곳은 **없음**. `MoriUI.fmtTime(...)` 결과(현지 시각 문자열)를 자르는 `DJ:78,2931,3675,4156,4759` 는 현지 날짜라 무해. 파일 이름의 `new Date().toISOString().slice(0,10)`(`DJ:2965,2971,5799`)은 UTC 날짜.

## 4. 지표 서비스 설계 메모

`services/metrics.py::build_metric_snapshot(store, state) -> MetricSnapshot` — 한 요청에서 store 스냅샷 1개로 전부 계산, 모든 페이로드 함수는 이 객체의 필드만 읽는다. `definition` 문자열은 그대로 툴팁에 쓴다.

### 4-1. 필드 제안

**호스트**

| 필드 | 형 | 정의(툴팁) | 대체하는 현재 계산 |
|---|---|---|---|
| `hosts_total` | int | 수집된 호스트 수(같은 호스트명은 1대로) | `PL:93` + `SV:latest_host_status_view`, `SRP:93,393` |
| `hosts_online` / `hosts_offline` / `hosts_unknown` / `hosts_stale` | int | 상태별 호스트 수. stale 은 별도, 온라인에 넣지 않음 | `PL:94-97`, `SRP:94-97` |
| `hosts_by_kind` | dict[pc\|server\|other → {total, online, offline, unknown, stale}] | 자산 종류별(호스트 1대는 한 종류에만) | `PL:514-528,680-688` |
| `hosts_without_owner` | list[str] | 담당자 없는 수집 자산(이미지 스캔 대상 제외) | `PL:hosts_without_owner:867` |
| `hosts_unmapped` / `account_hosts_unlinked` | int | 어떤 소스에도 매핑 안 된 호스트 / 자산과 이름이 안 맞는 계정 수집 호스트 | `PL:403-405,456`, `SRP:99` |
| `servers_without_access_log` | int | 접속기록 소스(Wazuh·Loki·호스트 로그)가 없는 서버 | `PL:419-423` |

**경보**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `alerts_high_24h` / `alerts_high_12h` | int | 최근 24/12시간 운영 경보 중 높음 이상(코드 리뷰 제외) | `PL:88-99` |
| `alerts_untriaged_7d` | int | 최근 7일 운영 경보 중 미확인(pending) | `RC:335-342`, `DJ:930` |
| `alerts_untriaged_high_7d` | int | 위 중 높음 이상 | `PL:293-322` |
| `alerts_reviewing` / `alerts_resolved_7d` / `alerts_total_7d` | int | 트리아지 화면 버킷 수 | `DJ:926-937` |
| `alerts_by_host_24h` | dict[hostname → {total, critical, high}] | 호스트별 24시간 경보(전 심각도) | `SV:148-152` |

**취약점·조치**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `vulns_open` | dict[source\|"all" → dict[severity → int]] | 열린 취약점 수(소스·심각도별) | `PL:100-101,612-636,692-694`, `SRP:248-249` |
| `vuln_hosts_affected` | dict[source\|"all" → int] | 열린 취약점이 있는 호스트 수 | `PL:695`, `SRP:277` |
| `remediation_state` | dict[vuln_id → no_plan\|planned\|overdue\|exception\|exception_expired] | 취약점 1건의 조치 상태(날짜는 UTC 날짜, 당일까지 유효) | `UK:remState:492`, `PL:246-257,258-266`, `RC:228-243`, `SR:exception_expired:175` |
| `remediation_counts` | dict[state → int] (trivy critical/high) | 조치 상태별 건수 | `CJ:2458-2465,2503-2507` |
| `vulns_pending_high` | int | 예외가 유효하지 않은 Trivy Critical/High | `PL:239-282` |
| `exceptions_expiring_7d` | int | 7일 안에 예외가 끝나는 **열린** 취약점 | `RC:292-306` |
| `vulns_by_host` | dict[hostname → {total, critical, high}] | 호스트별 열린 취약점(같은 호스트명은 합산) | `SV:154-159` |

**위험**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `vuln_risk` | dict[vuln_id → {impact, likelihood, score, level, treatment, assessed, doa_accept}] | 취약점 1건의 위험(저장된 평가 우선, 없으면 자동 제안) | `SR:vuln_risk:187`, `RV:310-320`, `SRP:317-335` |
| `host_risk` | dict[hostname → {score, level}] | 호스트의 열린 취약점 위험점수 최댓값(모든 소스) | `SR:host_risk_scores:210`, `DJ:2255-2266` |
| `risk_matrix` | list[3][3] of {count, score, level, accepted} | 영향도×발생가능성 칸별 건수 | `RV:298,314`, `DJ:2454-2456` |
| `risk_by_level` | dict[level → int] | 위험등급별 취약점 수 | `RV:299,315`, `SRP:311,335` |
| `risk_assessed` / `risk_total` / `risk_accepted` | int | 평가 완료 / 대상 / DoA 이하 기본 수용 | `RV:301-320` |

**증적 공백(작업 큐)**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `gaps` | dict{vuln_pending, untriaged_alerts, code_review_pending, control_pending, unmapped_assets, access_uncovered} | 작업 큐 6종 | `RC:323-332`, `RC:_live_gaps` |
| `gaps_total` | int | 위 6종의 합 | `RC:343-345`, `DJ:_gapTotal` |
| `gaps_overdue` | int | 미조치 중 조치 기한이 지난 건(합계에 포함 안 됨) | `PL:343` |
| `pending_total` / `pending_by_source` | int / dict | 미조치 합계 = 통제 + Trivy + 경보 + 코드 리뷰 | `PL:342-349` |

**통제·점검**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `checks_total` / `checks_by_status` | int / dict | 통제 점검 건수·상태별 | `PL:165-169`, `SRP:379-380` |
| `readiness_pct` | int | 통과 점검 / 전체 점검 | `DJ:331,378,3308` |
| `pass_rate_checked` | float | 통과 / (전체 − 미점검 − 해당없음) | `PL:170-171`, `SRP:381-382` |
| `weakness_pct` | int | (실패 + 경고) / 전체 점검 | `DJ:3341-3342` |
| `controls_total` / `controls_reviewed` | int | 병합 카탈로그 통제 수 / 검토 완료 수 | `SCC:194-206` |
| `coverage_lite` / `coverage_full` | {covered, total, pct, sources} | 지정 소스 집합으로 증적 소스가 연결된 통제 비율 | `SCC:_coverage:90` |
| `controls_evidence_source_mapped` | int | 카탈로그에 증적 소스가 적힌 통제 수 | `soa.py:65`, `SCC:166`, `DJ:3944` |
| `readiness_steps` | list[{id, done, count}] | 심사 준비 5단계 | `RC:381-387`, `DJ:484,499` |

**증적**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `controls_with_evidence_records` | int | 증적 기록(참고 기록 제외)이 1건 이상인 통제 수 | `RC:278-279`, `RC:453-457` |
| `evidence_records_total` / `evidence_reference_total` | int | 증적 기록 수 / 참고 기록 수 | (신규 — I8 검증용) |
| `evidence_freshness` | dict[control_id → {count, age_days, stale, status}] | 통제별 최신 수집 경과일(90일 초과 = 오래됨) | `evidence_freshness.py:44` |
| `evidence_new_in_month` | int | 그 달에 생성된 증적 수 | `change_report.py:51-56` |

**수집 소스**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `sources` | list[{source, host_count, status, is_stale, lag_seconds, …}] | 소스별 수집 상태 | `PL:_source_coverage:890` |
| `sources_reporting` | list[str] | 수집 기록이 있거나 호스트를 보고한 소스 | `PL:reporting_sources:879`, `RC:374`, `SO:109-114` |
| `sources_healthy` | list[str] | 보고 중이면서 최근 동기화 성공·오래되지 않음 | `PL:85`, `pages.py:120-134`, `SRP:216,409` |
| `ingested_records` | dict{alerts, vulnerabilities, query_results, observations, total, alert_window_days} | 현재 조회 창의 저장 레코드 수(경보는 창 한정) | `PL:107-110,1016-1022` |

**계정 · 코드 리뷰 · 감사**

| 필드 | 형 | 정의 | 대체 |
|---|---|---|---|
| `accounts_local_total` / `accounts_local_privileged` / `accounts_findings{leaver,orphan_priv,unapproved_sudo,dormant}` | int / dict | 수집된 로컬 계정·특권·이상 4종 | `account_recon.py:151-159` |
| `accounts_directory_total` / `accounts_directory_privileged` | int | 디렉터리 계정 | `PL:488-489`, `SRP:149,161` |
| `account_approvals_pending` | int | 승인 대기 요청 | `DJ:5327` |
| `code_review_latest` | dict[repo → {scan_time, findings_total, high_plus_open}] | 레포별 최신 스캔(0건 스캔 포함, 증적 이벤트 기준) | `SD:latest_scan_findings:126`, `RS:647`, `DJ:5087` |
| `audit_chain` | {db_rows, verified_count, ok, broken_at, unpersisted} | 행동 감사로그 체인 | `server.py:verify_audit_chain`, `RA:75-102` |

### 4-2. 이전 순서(위험이 낮은 것부터)

1. **수집 소스** — `reporting_sources` 가 이미 한 곳. readiness(`RC:374`)만 바꾸면 D-03 의 핵심이 닫힌다. 응답 모양 불변.
2. **증적 건수** — `controls_with_evidence`·신선도·월별(순수 함수, 같은 필터). I8 테스트를 먼저 붙인 뒤 이동.
3. **증적 공백** — `_evidence_gaps_payload` 를 스냅샷으로 옮기고 `_live_gaps`·`DJ:_gapTotal` 폴백 삭제. I1·I2 테스트가 보호.
4. **PDCA 비율** — `readiness_pct`·`weakness_pct` 필드 추가(추가만) → JS 3곳·Do 모달이 필드만 표시(J-02, J-10, J-11, J-13).
5. **호스트 수** — `build_dashboard_payload` 의 overview 와 `build_assets_payload` 의 합계를 같은 dedup 으로. 자산 화면 숫자가 바뀔 수 있어 릴리스 노트 필요(D-06).
6. **취약점 수·조치 상태** — `vulns_open`·`remediation_state` 를 서버로, `UK:remState`·콘솔 KPI JS 삭제(D-04, D-08, D-09). 날짜 경계가 바뀌므로 I12 와 함께.
7. **위험** — `/assets` 에 서버 `risk_score` 싣기 → JS `byHost` 삭제 → 위험 대장을 `vuln_risk` 로(D-01, D-02). 내려받는 대장 값이 바뀌므로 마지막 쪽.
8. **트리아지·계정·코드 리뷰·감사** — 화면 전용 JS 카운트를 응답 `counts` 로(J-07, J-17, J-18, J-20). I4·I9 수정 포함.
9. **리포트(`services/reports.py`)** — 감사 산출물이라 숫자 변경의 영향이 가장 크다. 스냅샷 필드로 바꾸되 변경 전후 값을 CHANGELOG 에 기록.

### 4-3. 구현된 모양

- `services/metrics.py`: `build_metric_snapshot(store, *, now, vuln_actions, alert_triage, asset_owners, control_evidence, account_hosts, catalog, settings, alert_window_days) -> MetricSnapshot`. 스냅샷은 입력을 든 frozen dataclass 이고 도메인은 `cached_property`(처음 읽을 때 한 번 계산): `sources`(SourceMetrics) · `hosts`(HostMetrics) · `reconciliation` · `evidence`(EvidenceMetrics) · `pdca`(PdcaMetrics) · `categories` · `gaps`(GapMetrics) · `readiness_steps` · `is_empty`.
- 라우트는 `ctx.metric_snapshot(service=None)`(`api/routes/context.py`)로 받는다. 페이로드 빌더(`build_dashboard_payload` · `build_pdca_payload` · `build_crosscheck_payload` · `build_assets_payload`)는 `metrics=` 인자를 받고, 없으면 자기 인자로 스냅샷을 만든다(기존 호출·테스트 호환).
- 병합 카탈로그는 `ctx.merged_catalog()` 하나(예전 `compliance.py` 클로저) — 스냅샷에는 호출 가능한 값으로 넘겨 카테고리 표를 읽을 때만 불러온다.
- 정의 문장: `metrics.DEFINITIONS[이름] = {ko, en}` → `api/_ui_kit.py:_build_i18n` 이 `ui.metric.<이름>` 키로 두 페이지 사전에 싣는다 → JS 는 `MoriUI.t('ui.metric.<이름>', '')` 를 KPI 의 `title`(`MoriUI.kpi({title})`)로 쓴다. 현황 상세 모달의 `ui.ov.desc.sources_reporting / sources_healthy / ingested_records` 도 같은 문장이다.
- 불변식 검사: `services/metric_invariants.py:check_all(fetch, only=None) -> list[Violation]`(`fetch(path)` = 파싱된 JSON). 검사 등록은 `CHECKS`. 테스트 `tests/test_metric_invariants.py`(픽스처 `build_fixture()` · `load_fixture()` · `make_client()` · `http_fetch()`).
- part 2 에서 더한 도메인: `vulns`(VulnMetrics — 열린 취약점의 소스별 · 호스트명별 수, 건별 `state_of` / `action_of`, `remediation_counts`, `exceptions_expiring`) · `alerts`(AlertMetrics — `high_24h` · `high_12h` · `triage` · `untriaged_high_7d` · `untriaged_7d` · `reviewing_high_7d` · `by_host_24h`) · `code_review_pending` · `risk`(RiskMetrics — `items` · `host` · `summary(source)`) · `triage_view(days)`. 스냅샷 입력에 `host_plans` · `risk_register` · `risk_doa` · `scan_events` 가 늘었다.
- 규칙 함수(한 곳): `day_of`(날짜 경계) · `effective_action`(호스트 단위 계획 · 예외 적용) · `remediation_state` · `triage_bucket` · `latest_code_review_findings` · `scan_event_rows` · `is_my_asset` · `to_z` / `z_times`(응답 시각 형식).
- 리포트(`services/reports.py`)의 모든 빌더는 `metrics=` 로 같은 스냅샷을 받는다(`generate_report(report_type, service, metrics=None)`).
- 리포트 QA(N4~N7)에서 더한 도메인: `vuln_period`(최근 `VULN_PERIOD_DAYS`=30일의 신규 · 해결 취약점, 재스캔 중복 행 제외 · `duplicates_excluded`) · `directory`(디렉터리 계정 행 + 특권 판정, `directory_rows`) · `accounts`(서버 · PC 로컬 계정 대사 — 계정 탭 라우트와 같은 `account_governance`). 스냅샷 입력에 `host_accounts` · `account_approvals` 가 늘었다. 리포트의 새 표시 문구는 "한국어 / English" 한 줄(`reports.UTC_NOTE` · `NOT_CONFIGURED` · `RESOLVED_IN_PERIOD` · `SECTION_*`), CSV 의 시각 열 머리는 `(UTC)`, PDF 는 머리말에 "모든 시각 UTC / All times UTC".
- QA N12 · N13(Zabbix)에서 바뀐 정의:
  - 호스트 상태의 출처: Zabbix 호스트 레코드만 `Host.status_authoritative`(쓰기 힌트 · 저장 안 함)로 저장된 상태를 unknown 으로도 덮어쓴다. 그 밖의 소스(Trivy · Fleet 질의 · 경보)가 쓰는 unknown 은 기존 상태를 지우지 않는다(`repositories/memory.py:_save_host` · `postgres.py` hosts upsert — 같은 규칙). `effective_host_status` 와 상태 값(online · offline · unknown · stale) · I14 는 그대로.
  - Zabbix 상태 판정(`collectors/zabbix_events.py:_host_status_and_metric`): 감시 꺼짐 → offline / 에이전트(인터페이스 type 1 + `active_available`) 하나라도 불가 → offline, 아니면 하나라도 가능 → online / 에이전트 정보가 없으면 SNMP · IPMI · JMX 인터페이스 / 그것도 없으면 웹 시나리오(ok → online · failed → offline · stale) / 모두 없으면 unknown. 호스트당 관측 1건의 `metric_name` 이 그 근거다(`zabbix_agent_status` · `zabbix_interface_status` · `zabbix_web_scenario_status`) — `/assets` `zabbix.hosts[].latest_metric / latest_value`.
  - 열린 문제(`M.is_open_problem`): `source ∈ STATEFUL_ALERT_SOURCES`(= zabbix) 이고 `resolved_at` 이 없는 경보. `triage_view` 모집단 = 최근 N일 **또는** 검토 중 **또는** 열린 문제. 따라서 G01~G04 · A09(`gaps.untriaged_alerts`) · A10(`untriaged_alerts_all`) · C05 의 경보 항(`pending_sources.alert`) · `reviewing_alerts` 가 7일보다 오래된 열린 Zabbix 문제를 포함한다. 필드 이름의 `_7d` 는 호환으로 남겼다. "24h 경보"(A04 · B10) · 호스트별 24h · 월간 30일은 발생 건수라 창 그대로. I4 그대로 성립.
- 운영 점검: `scripts/mori-consistency-check.sh` → `metric_invariants.main()`(`http_fetcher` — 로그인 POST 한 번, 나머지 GET · 표준 라이브러리만). 종료 코드 0 일치 / 1 위반 / 2 접속 실패. 사용법은 `docs/GETTING_STARTED.md` §5-1.

## 5. 확인하지 못한 것

- 코드 정독만 했고 앱을 띄워 실제 응답을 비교하지 않았다. "HOLDS" 는 코드 구조상의 판단이다.
- 통제 상세(`/controls/detail/{id}`, `/checks`, 증적 팩 PDF/CSV), 개인정보 흐름(`/privacy/*`), 인시던트 탭, 거버넌스(`/governance/*`), 가이드 화면의 숫자는 요청 범위 밖이라 표에 넣지 않았다.
- 인메모리 저장소(`InMemoryQueryStore` 직접 사용, 데모 시드) 경로에서 `MORI_ALERT_WINDOW_DAYS` 에 해당하는 창이 있는지 확인하지 않았다(Postgres 경로만 읽음).
- `asset_audit_log` 메모리 사본의 상한(주석상 "최근 2000건", `RA:64`)을 쓰는 쪽 코드에서 직접 확인하지 않았다.
- 트리아지 상태에 `new/acknowledged/investigating/closed/false_positive`(`DJ:911`)가 실제 저장 데이터에 남아 있는지 모른다. 현재 API 는 `pending/reviewing/resolved` 만 받는다(`RAL:69`). 남아 있다면 A10(서버, `pending` 만)과 G02(JS, `new` 도 pending)가 어긋난다.
- `/controls/maturity`(`RC:727`)를 부르는 화면 코드를 찾지 못했다(`static/js` 에 호출 없음). 성숙도 수치는 control-todo(B14)로만 화면에 나온다.
- `/compliance/crosscheck`(`RC:1747`)를 부르는 화면 코드도 찾지 못했다. 대사 결과는 작업 큐 A13·A14 로만 보인다.
- 대시보드 기본 설정에서 요약 카드 7종(A18)이 켜져 있는지(`DEFAULT_USER_DASHBOARD_PREFERENCES`)는 확인하지 않았다.
- i18n 키는 JS 의 `tt('키', '한국어')` 호출에서 읽었고, 일부만 `api/i18n.py` 와 대조했다. 상태 라벨(`U.statusLabel(...)`)을 쓰는 타일(F03~F06, D09 등)의 정확한 키는 `api/_ui_kit.py` 를 대조하지 않았다.
- 증적 `version` 필드가 DB 에 저장·복원되는지(I13 의 `setdefault` 영향 범위)는 `state_postgres.py` 의 해당 컬럼을 읽지 않아 확정하지 못했다.

## 6. 해결 현황 — 숫자 단일화 (part 1 + part 2, 최종)

단일 출처는 모두 `src/mori_soc/services/metrics.py`(이하 `M`). 화면 간 등식은 `services/metric_invariants.py` 의 검사 17개(I1~I16 · D-05)가 보고, `tests/test_metric_invariants.py` 가 실제 HTTP 응답으로 잠근다(skip 없음). 운영 중인 인스턴스에서는 `scripts/mori-consistency-check.sh` 가 같은 검사를 돌린다.

상태 표기: **해결** = 한 곳에서 계산하고 화면은 그 필드만 표시 / **라벨 분리** = 모집단이 달라 값을 맞추지 않고 라벨 · 정의로 구분 / **표시 규칙** = 값이 아니라 색 · 정렬 · 묶음이라 JS 에 둠 / **문서화된 한계** = 알고 남긴 것.

### 6-1. DUPLICATE-DIFFERENT

| # | 상태 | 지금의 단일 출처 |
|---|---|---|
| D-01 | 해결(라벨 분리) | 호스트 위험점수 = `M.RiskMetrics.host`(그 호스트명의 **모든 소스** 열린 취약점 위험점수 최댓값). `/assets` 의 `fleet` · `zabbix` · `trivy.rows[]` 와 대시보드 `latest_status` · `risk_summary` 가 같은 값(I6). JS `byHost` 삭제. 히어로 · 매트릭스는 Trivy 범위(`risk-summary?source=trivy`)라 라벨이 "매우높음 위험 (Trivy)" / "Critical risk (Trivy)", 매트릭스 부제에 Trivy 만임을 적음. |
| D-02 | 해결 | 위험 대장 리포트가 `M.RiskMetrics.items`(= 화면의 `vuln_risk`)를 읽는다. 만료 예외의 발생가능성 상향이 대장에도 반영된다. 응답 `scope: "trivy"`. |
| D-03 | 해결 | "보고 중" = `M.reporting_sources`, "정상" = `M.healthy_sources`. readiness · `/health` · 콘솔 카드 · **리포트 `healthy_sources`**(오래된 소스는 정상이 아님)가 같은 함수. 로그 수집 리포트의 행 = 진단 수집기 표의 행(`M.source_rows` — 미설정 소스도 "미설정 / Not configured" 행, `summary.not_configured_sources`). 온보딩 커넥터 `connected` 는 다른 개념이라 라벨("연결됨")이 다르다. |
| D-04 | 해결(라벨 분리) | 열린 취약점 수 = `M.VulnMetrics.by_source`. `/assets.vulns_open{all,trivy,fleet,…}`: 대시보드 · 콘솔 카드 = `all`, Trivy 탭 · 조치 화면 = `trivy`(라벨 "Trivy 취약점" · "치명 (Trivy)"). 취약점 리포트의 합계(`total_vulnerabilities`) · 심각도 분포 · 호스트별 수와 월간 리포트 `vulnerabilities.open` 은 **열린 것만**(`scope: "open"`) — 화면 · 위험 요약과 같은 수. 닫힌 건은 "해결(기간 내)"(`resolved_in_period` / `resolved_30d`), 신규는 최초 탐지 기준(`new_in_period` / `new_30d`) = `M.MetricSnapshot.vuln_period`(최근 30일). 재스캔 중복 행(`resolved_reason = duplicate_superseded`, 037 · `scripts/cleanup_duplicate_vulnerabilities.py`)은 둘 다에서 빠지고 `duplicates_excluded` 로 건수만 나온다. I3. |
| D-05 | 해결 | `pdca.readiness_pct` = 통과 ÷ 전체 점검, `weakness_pct`, `status_pct`. `pass_rate` 는 다른 라벨의 다른 지표. |
| D-06 | 해결 | `M.MetricSnapshot.hosts`(호스트명 dedup · 호스트 1대 = 한 종류). 대시보드 · `/assets` · 자산 점검/월간 리포트(`total_hosts`) · 대사가 같은 집합. `unknown` ⊇ `stale`. I14. |
| D-07 | 해결 | 미트리아지 타일 · PDCA 경보 미조치 = `triage_bucket == "pending"` 만(높음 이상 · 7일 · 운영 경보). 검토 중은 `evidence-gaps.reviewing_alerts` 로 따로. I4. |
| D-08 | 해결 | 조치 상태는 `M.remediation_state` 하나(예외 적용 · 예외 만료 · 기한 지남 · 계획 있음 · 계획 없음). PDCA Trivy 행의 `overdue` = 기한 지남 ∪ 예외 만료, 조치 화면 KPI "기한 지남" = 기한 지남만 — 등식 `overdue 행 수 = overdue + exception_expired` 를 I3 이 본다. 통제 점검의 조치 기한은 시각(datetime) 비교 그대로. |
| D-09 | 해결 | 날짜 경계는 `M.day_of` 하나: 앞 10자를 날짜로 읽고 **그날(UTC)까지 유효**, 다음 날부터 지남. `risk_assessment.exception_expired` 도 같은 함수. CVE 에 값이 없으면 호스트 단위 계획 · 담당자 예외를 적용(`M.effective_action`) — 미조치 · 임박 · 호스트 상세 · 자산 · 위험 상향 모두 같다. |
| D-10 | 해결 | `tiles[{key,count,in_total}]` · `pending_total`. 리포트 `unmapped_hosts` 는 스냅샷의 대사(`account_hosts_unlinked` · `unmapped_assets` 를 따로 실음). |
| D-11 | 해결 | Do 모달 = `pending_count` · `overdue_count`. |
| D-12 | 해결 | `risk-summary.cells[r][c]{impact,likelihood,score,level,count,accepted,within_doa}` · `level_by_score`. 칸은 건별 판정의 합 "기본 수용 k" 를 표시 — 머리줄 `accepted` = Σ 칸 `accepted`(I6). |
| D-13 | 해결 | 카테고리 표 · control-todo · 트리가 `ctx.merged_catalog()`. |
| D-14 | 해결(라벨 분리) | C04 "증적 **기록**이 있는 통제", SoA C18 "증적 소스 지정"(카탈로그에 소스가 적힌 통제, `evidence_wired` · 검토 완료분 `evidence_wired_reviewed`), 커버리지는 검토 완료 통제만. 세 지표는 다른 모집단이고 라벨 · 정의가 다르다. |
| D-15 | 해결(라벨 분리) | "24h 경보" = `M.AlertMetrics.high_24h`(높음 이상 · **코드 리뷰 제외**). 호스트별 표의 수는 전 심각도라 열 이름이 "경보 24h (전체 심각도)". |
| D-16 | 해결 | 호스트 위험 요약 행 = 호스트명 1줄, 경보 · 취약점 수는 같은 호스트명의 host_id 전부를 합산(`M.vulns.by_host` · `alerts.by_host_24h`). |
| D-17 | 해결 | 커넥터 카드 "수집 n · 저장 s". |
| D-18 | 해결 | 소스별 호스트 집합 `M.hosts_by_source`, 대사는 호스트명으로 정규화(`ReconciliationMetrics.canonical_of`), 서버 = `hosts.of_kind("server")`. 로그 수집 리포트의 `host_count` 도 같은 집합의 서로 다른 호스트명 수(alias 행 수가 아님). |
| D-19 | 해결(라벨 분리) | 스캔 이력 "findings n" = 그 스캔의 전 심각도 수(`M.scan_event_rows.findings_count`), 작업 큐 = 최신 스캔의 높음 이상 미조치(`code_review_pending`). 정의 문장이 차이를 밝힌다. `/evidence?delta=…` 는 거른 뒤 limit. |
| D-20 | 라벨 분리 | 세 응답에 `scope`: 체인 검증 `action_audit`, 통합 이력 `unified_window`, 행동 로그 `memory_window`. 화면 문구 "행동 로그 n건 해시체인 검증" vs "통합 이력 n건 (출처별 최근 창 기준)". DB 행 수를 주는 필드는 만들지 않았다(I10). |
| D-21 | 해결(라벨 분리) | 계정 탭 "특권 (로컬 계정)" = `summary.local_privileged`, 대사 · 리포트의 디렉터리 구획 = `directory_privileged_accounts`(`M.directory_rows`: 수집기 판정 ∨ MORI 역할 admin ∨ `-admins` 로 끝나는 그룹). 계정/권한 리포트 · 월간 리포트의 로컬 계정 수치(`local_accounts` · `local_privileged` · `local_<이상 종류>`)는 계정 탭과 같은 계산(`M.account_governance` = `MetricSnapshot.accounts`). I15. |

DUPLICATE-SAME 가운데 없앤 것: `RC:_live_gaps`, `DJ:_gapTotal`, `PL:asset_name_keys` 등(part 1) · `UK:remState`(→ 서버 `remediation_state`) · `DJ:_TRIAGE_BUCKET`(→ `triage_bucket`) · `DJ:_levelForScore` 의 표(→ `level_by_score`) · `SRP` 의 위험 계산 복사본 · `RC` 호스트 상세의 날짜 판정.

### 6-2. JS 계산

| # | 상태 | 지금 읽는 서버 필드 |
|---|---|---|
| J-01 | 해결 | `evidence-gaps.total` |
| J-02 · J-10 | 해결 | `pdca.readiness_pct` |
| J-03 | 해결 | risk-summary 실패 시 '–'(0 과 구분) |
| J-04 | 해결 | readiness `done` · `total` · `pct` |
| J-05 · J-19 | 해결 | `/assets.mine{assets,vulns_total,vulns_actioned,actioned_pct,hosts[]}` · 행의 `is_mine`(`M.is_my_asset`) |
| J-06 | 표시 규칙 | 조치율 톤 80 / 50 — 값이 아니라 색 |
| J-07 | 해결 | `/alerts.counts{total,pending,reviewing,resolved}` · 행의 `triage_bucket` |
| J-08 | 해결 | `/assets` 행의 `risk_score` · `risk_level` |
| J-09 | 해결 | `risk-summary.cells` · `level_by_score` |
| J-11 | 해결 | `pdca.weakness_pct`(톤 30% 는 표시 규칙) |
| J-12 | 해결 | `pdca.status_pct{}` |
| J-13 | 해결 | `pdca.pending_count` · `overdue_count` |
| J-14 | 해결 | `soa.summary.evidence_wired_reviewed` |
| J-15 | 해결 | 트리 프레임워크 · 도메인 노드의 `counts` |
| J-16 | 해결 | `gap_transitions.resolved` · `accepted_exception` |
| J-17 | 해결 | `/gaps/deadlines.counts{overdue,expired,soon}` |
| J-18 | 해결 | `accounts/overview.summary.pending_approvals` · `local_privileged`, 승인 목록 `pending` |
| J-20 | 해결 | 스캔 이벤트의 `findings_count`(모르면 null) · `findings_vary`. 스캔을 입력(sig)별로 묶어 보여 주는 것과 추이 화살표는 표시 규칙 |
| J-21 | 표시 규칙 | 정상 수집기 톤 |
| J-22 | 해결 · 표시 규칙 | "담당자 없음" 폴백 삭제(서버 `assets_without_owner` 만). 커버리지 등급 임계 90 / 60 은 표시 규칙 |
| J-23 | 해결 | `/assets.trivy.remediation_counts` · 건별 `remediation_state` · 호스트 계획 `action_overdue` |
| J-24 | 해결 | `source_coverage[].lag_seconds` · `needs_attention` |
| J-25 | 해결 | 인시던트 `total` 만(없으면 '-') |
| J-26 | 해결 | `overview.is_empty` |

JS 에 남긴 표시 규칙(값을 만들지 않는 것): 톤 임계(J-06 · J-11 · J-21 · J-22), 정렬 순서(`REM_ORDER` · 호스트 상태 순 · 심각도 순), 표의 걸러 보기 · 쪽 나눔, 현지 시각 표시(`MoriUI.fmtTime` · `MoriUI.day`).

### 6-3. 불변식

| # | 상태 | 잠근 방식 |
|---|---|---|
| I1 | 잠금 | `check_i1`: total = `in_total` 타일 합. |
| I2 | 잠금 | `check_i2`: pending_count = Σ pending_sources, total − pending_count = 미매핑 + 접속기록. |
| I3 | 잠금 | `check_i3`: 대시보드 critical/high = `vulns_open.all` = 위험 요약 항목 수 = 취약점 리포트(`severity_distribution` · 호스트 행 합) = 월간 리포트 `vulnerabilities.open`, 리포트 합계 = 위험 요약 total, 두 리포트의 기간 내 해결 · 신규가 같음, Trivy 탭 = `vulns_open.trivy` = 행 합 = 목록 = `remediation_counts`, 상태별 수 = 건별 `remediation_state` 수, `gaps.vuln_pending` = total − exception, PDCA 기한 초과 Trivy 행 = overdue + exception_expired. |
| I4 | 잠금 | `check_i4`: 타일 ≤ 전체 미확인 = `/alerts.counts.pending`, counts = 행의 `triage_bucket` 수, `reviewing_alerts`, 24h 경보 목록에 코드 리뷰 · 보통 이하 없음. |
| I5 | 잠금 | `check_i5`. |
| I6 | 잠금 | `check_i6`: 여섯 표의 (risk_score, risk_level) = risk-summary(모든 소스) 항목의 호스트별 최댓값, 요약 행의 취약점 수 = 그 호스트명의 열린 항목 수, 매트릭스 = 칸 합, 기본 수용 = 칸 합, 등급 = `level_by_score`. admin · security 로 점검(다른 역할은 403 — 테스트 `test_risk_fields_do_not_reach_other_roles` 가 새 필드로 새지 않음을 본다). |
| I7 | 잠금 | `check_i7`: readiness 담당자 수 = 목록 길이 = `scope-coverage.assets_without_owner`. |
| I8 | 잠금 | `check_i8`. |
| I9 | 잠금 · 한계 있음 | `check_i9`: 미조치 코드 리뷰 행은 그 레포 최신 스캔 이벤트의 `finding_ids` 안에 있다(최신 스캔 0건 → 0). **문서화된 한계**: 스캔 이벤트가 없는(옛) 레포와, 이벤트보다 새 행이 있는 레포는 행의 `scan_time` 으로 판정한다. 스캔 이벤트는 최근 1000건만 본다. |
| I10 | 라벨 분리(비교 안 함) | `check_i10`: 세 응답의 `scope` 가 서로 다르고, 체인이 깨지지 않았고(`ok`), 기록 보류분이 없음(`unpersisted == 0`). **문서화된 한계**: 체인 건수와 DB 행 수의 등식은 API 로 볼 수 없다(행 수 필드 없음). |
| I11 | 잠금 | `check_i11`. |
| I12 | 잠금 · 한계 있음 | `check_i12`: 지표 응답 17개(리포트 5종 포함)의 `*_at` · `*_until` · `*_time` · `*_date` · `generated_at` · `last_run` 이 UTC `…Z`(날짜만인 값은 날짜 그대로). 서버는 응답을 낼 때만 바꾼다(`M.z_times`) — 저장된 기록은 해시 대상이라 그대로. JS 는 시각 문자열을 자르지 않는다(`MoriUI.day`). **문서화된 한계**: `/evidence`(저장 기록 원문) · `/admin/logs`(출처별 원문 시각) · 접속 발자취(`loki_client` 의 시간대 없는 문자열) · `change_report` 와 통합 로그의 문자열 기간 비교는 범위 밖. |
| I13 | 잠금 | `evidence-freshness.integrity.hash_mismatches` 가 비어 있음. |
| I14 | 잠금 | `check_i14`. 온라인 호스트의 stale 판정은 가용성 소스(`M.AVAILABILITY_SOURCES` = zabbix · fleet)의 신선도만 본다 — Trivy 등 다른 소스가 최신이어도 가용성 소스가 모두 오래됐으면 stale. 가용성 소스가 없는 호스트는 연결된 소스 전체. |
| I15 | 잠금 | `check_i15`: 계정 탭 요약(`accounts` · `privileged` · `counts`) = 계정/권한 리포트의 로컬 계정 구획(요약 · 행 수 · 행별 이상 판정) = 월간 리포트 `identity.local_*`. 디렉터리 특권 계정 수 = 리포트 행 수 = 월간 리포트. 계정 열람 역할로 점검(다른 역할의 월간 리포트에는 `local_*` 가 없다). |
| D-05 | 잠금 | `check_rates`. |

### 6-4. §2-3 의심 항목

모두 닫힘: readiness vs 콘솔 카드(같은 함수) · 취약점 탭 Trivy vs 호스트 위험 전체(서버 값 + 라벨, D-01) · 위험 대장의 만료 예외(D-02) · 최신 스캔 0건(I9 — 스캔 이벤트 기준, 위 한계) · `_gapTotal`(삭제) · stale → unknown(정의로 명시, `stale_hosts` 따로) · `ingested_records`(라벨 "불러온 레코드").

### 6-5. 새 숫자를 더할 때

1. `M` 에서 계산하고 `M.DEFINITIONS` 에 ko · en 정의를 적는다(툴팁이 된다).
2. 두 화면 이상에 나오면 `metric_invariants.py` 에 `check_*` 를 더하고 `CHECKS` 에 등록한다 — 테스트와 운영 점검 스크립트가 함께 본다.
3. JS 는 서버 필드만 표시한다. 색 · 정렬 같은 표시 규칙만 JS 에 둔다.
