# 시작하기 — MORI 설치 & 운영 (신규 사용자용)

**한국어** · [English](./GETTING_STARTED.en.md)

> 처음 MORI를 설치해서 데모로 익히고, 실제 운영으로 넘어가는 전 과정을 **한 페이지**로 정리했습니다.
> 이미 Zabbix/Wazuh/Fleet를 운영 중이고 **데이터만 MORI로 받고 싶다면** →
> [기존 스택 연결 가이드](BROWNFIELD_CONNECT.md)를 보세요.

---

## 0. MORI가 뭔가요? (30초)

MORI는 **ISMS-P / ISO 27001 증적을 자동으로 쌓아주는 "증적 층(evidence layer)"** 입니다.
- Zabbix·Wazuh·Fleet·Trivy·Loki를 **read-only로 얹어서** 자산·취약점·경보·인시던트·통제 이행을
  한 화면(`/ui`)에서 운영하고, 모든 변경을 **누가·언제·무엇을**과 함께 증적으로 남깁니다.
- "보는 층(대시보드 시각화)"은 Grafana에 위임하고, MORI는 **심사에 낼 증적**에 집중합니다.

---

## 1. 사전 준비물

| 항목 | 필요 버전 | 확인 |
| --- | --- | --- |
| Docker Engine | 24+ | `docker --version` |
| Docker Compose | v2 (`docker compose`) | `docker compose version` |
| 여유 자원 | 4 vCPU / 8GB RAM 권장 | 데모 전체 스택 기준 |
| 포트 | 18000(MORI) 등 | `.env`에서 변경 가능 |

> 그냥 MORI만 체험하려면 Docker만 있으면 됩니다. 번들 데모(Zabbix/Fleet/Wazuh 포함)까지
> 띄우려면 메모리를 넉넉히 확보하세요.

---

## 2. 설치 & 첫 실행 (한 줄)

```bash
git clone https://github.com/saranf/mori-soc.git
cd mori-soc
cp .env.example .env          # 설정 파일 생성 (그대로도 데모 동작)
./scripts/mori-start-demo.sh  # MORI 코어 기동 + 샘플 데이터 시드
```

- 브라우저에서 **http://localhost:18000/ui** 접속
- 로그인: **`admin` / `1234`** (데모 전용 — 운영 전 반드시 변경, §6 참고)

> `mori-start-demo.sh`는 **MORI 코어(api·worker·postgres)** 만 띄우고 샘플 데이터를 넣습니다.
> 번들 데모 소스(Zabbix/Fleet/Wazuh)까지 함께 보려면:
> ```bash
> docker compose --profile bundled up -d   # 전체 데모 스택
> # 또는 개별: --profile zabbix / --profile fleet / --profile wazuh
> ```

정지 / 재기동:
```bash
./scripts/mori-stop-demo.sh     # 정지
docker compose ps               # 상태 확인
docker compose logs -f mori-api # 로그
```

---

## 3. 기본 계정 & 권한(RBAC)

데모에는 역할별 계정이 준비돼 있습니다 (비밀번호 모두 `1234`, **데모 전용**).

| 계정 | 역할 | 볼 수 있는 것 |
| --- | --- | --- |
| `admin` | 관리자 | 전체 + 설정·산정 근거 |
| `security` | 보안담당자 | 위험성 평가·통제 카탈로그·증적 전체 |
| `monitor` | 서버모니터 | 모니터링·자산(읽기 위주) |
| `auditor` | 감사자 | 모니터링·변경 이력(읽기 전용) |
| `helpdesk` | 헬프데스크 | **내 담당 서버 조치현황만** |

> **위험성 평가 / 통제 카탈로그 / 증적**은 admin·security 전용입니다. 인프라·헬프데스크는
> 자기 담당 서버의 조치현황만 봅니다. (프로필 → 담당 서버 등록으로 "내 서버"필터 사용)

---

## 4. 첫 운영 한 바퀴 (심사 시나리오)

1. **대시보드** — 역할별 보안 히어로 + 24h/12h 인프라 현황(경보 타일 → 소스 딥링크)
2. **자산 현황** — Fleet(PC)·Zabbix(서버)·Trivy(취약점) 탭. 팀별·'내 자산만'필터,
   호스트별 담당자·중요도 편집(변경 이력 자동 기록)
3. **취약점 → 위험성 평가** — CVE별 **위험점수(1~9)** = 영향도(중요도)×발생가능성(심각도).
   위험 처리(조치/수용/이관/회피) 기록. admin은 **DoA(수용가능 위험 기준)** 점수를 정하면
   그 이하 위험은 자동 '기본 수용'으로 분류됩니다.
4. **컴플라이언스 → 통제 카탈로그** — '상세 분석'을 펼치면 **ISMS-P 101 × ISO 194개 인증기준**
   트리. 항목을 클릭해 **이행 상태(이행/부분이행/미이행/해당없음)·담당자·개선계획·기한**을
   편집하면 **재시작 후에도 유지**되고 변경 이력이 남습니다. 통제별 **증적 팩 PDF**도 1클릭.
5. **내 담당 서버** — 행을 **더블클릭**하면 상세 모달에서 미조치가 **예외 만료·조치기한 초과·
   기타 위험** 3버킷으로 정리되고, 자산 종류에 맞는 **Zabbix/Grafana/Fleet 딥링크**가 뜹니다.
6. **증적 export** — 자산·계정·로그·취약점·월간·**위험성 평가 대장 6종**을 CSV/PDF로 다운로드.

---

## 5. 백업 & 복구

```bash
./scripts/mori-backup.sh    # PostgreSQL 논리 백업 생성
./scripts/mori-restore.sh   # 백업에서 복구
# 정기 백업·재해복구 절차: docs/BACKUP_RESTORE.md
```

- MORI의 운영 상태(담당자·조치·Triage·인시던트·위험성 평가·통제 이행상태·설정)는 모두
  PostgreSQL에 **write-through 영속화**되어 재시작·복구 후에도 유지됩니다. (스키마 `001`~`013`,
  code_review·개인정보 흐름표 포함 — 앱 부팅 시 전 스키마 idempotent 재적용)

### 5-1. 화면 간 숫자 일치 점검

```bash
./scripts/mori-consistency-check.sh              # .env 의 포트 · 관리자 계정으로 점검 (읽기 전용)
./scripts/mori-consistency-check.sh --only I1,I3 # 일부 불변식만
```

실행 중인 인스턴스에 로그인한 뒤 GET 만으로 화면 응답을 받아, 서로 다른 화면의 같은 숫자가 실제로 같은지
(`docs/METRICS_MAP.md` §3 의 불변식 I1~I15 · D-05) 검사합니다. 아무것도 바꾸지 않고, 호스트의 `python3`(3.9+)만 있으면 됩니다.

| 출력 | 종료 코드 | 뜻 |
|---|---|---|
| `OK 17 invariants consistent (I1 … D-05)` | 0 | 모든 화면의 숫자가 일치 |
| `VIOLATION I3: overview.critical_vulns vs assets.vulns_open.all.critical: 12 != 9` (위반마다 한 줄) | 1 | 어느 화면의 어느 값이 다른지 |
| `ERROR could not reach or log in to …` | 2 | 접속 · 로그인 실패 — 점검을 못 했음 |

- 계정: `MORI_AUTH_ENABLED` 가 켜져 있으면 `.env` 의 `MORI_ADMIN_USER` / `MORI_ADMIN_PASSWORD` 로 로그인합니다. 점검 전용 계정을
  쓰려면 `MORI_CHECK_USER` / `MORI_CHECK_PASSWORD`(admin 또는 security 역할 — 위험 · 증적 응답을 읽어야 합니다). 주소는 `MORI_BASE_URL`.
- cron 예(매시 7분, 일치하면 조용히, 아니면 로그에 남김):
  ```cron
  7 * * * * cd /opt/mori && ./scripts/mori-consistency-check.sh >> /var/log/mori-consistency.log 2>&1 || logger -t mori "consistency check failed (see /var/log/mori-consistency.log)"
  ```
- **위반이 나오면**: ① 수집 중에 두 응답 사이에서 데이터가 바뀌었을 수 있으니 한 번 더 돌립니다. ② 다시 나오면 그 줄의
  불변식 id 를 `docs/METRICS_MAP.md` §6-3 에서 찾아 어떤 두 필드를 비교하는지 확인합니다. ③ `I13`(증적 해시 불일치)과
  `I10`(감사 체인 끊김 · 미기록분)은 표시 오류가 아니라 **기록 무결성** 신호이므로 바로 `/admin/audit-log/verify` 와 해당 증적을
  확인합니다. ④ 그 밖은 화면 숫자를 심사 자료로 쓰기 전에 출력 줄을 그대로 붙여 이슈로 남깁니다 — 숫자는 모두
  `services/metrics.py` 한 곳에서 계산하므로 위반은 코드 결함입니다. 알림 연동은 없습니다(종료 코드를 쓰세요).

### 5-2. 한 번 돌리는 정리 스크립트

과거 버그가 남긴 기록을 **지우지 않고 표시만** 하는 스크립트입니다. 둘 다 DB 에 직접 쓰지 않고 MORI API(admin 계정)를
불러 감사 로그에 남기며, 여러 번 돌려도 결과가 같습니다.

같은 정리를 **API 가 부팅할 때마다 자동으로** 합니다(감사 로그에 `system` 으로 기록, 로그 `[boot-cleanup]`). 그래서 배포만 하면
리포트·증적 수가 바로 맞습니다. 적용 전에 대상을 먼저 보고 싶으면 `.env` 에 `MORI_BOOT_DATA_CLEANUP=false` 를 두고 배포한 뒤
아래처럼 `--dry-run` 으로 확인하고 `--apply` 하세요.

```bash
export MORI_URL=http://127.0.0.1:18000 MORI_ADMIN_USER=admin MORI_ADMIN_PASSWORD=…
./scripts/cleanup_duplicate_vulnerabilities.py --dry-run   # 대상 건수 · 호스트별 건수만 (기본, 아무것도 안 바꿈)
./scripts/cleanup_duplicate_vulnerabilities.py --apply     # 표시 + 감사 로그 VULN_DUPLICATE_MARK
```

| 스크립트 | 무엇을 표시하나 | 결과가 보이는 곳 |
|---|---|---|
| `cleanup_duplicate_vulnerabilities.py` | 2026-12-03 이전 Trivy 재스캔이 만든 중복 취약점 행(같은 호스트 · 이미지 · 경로 · 패키지 · 버전 · CVE 의 다른 행이 그 행보다 오래 살아 있음) → `resolved_reason = duplicate_superseded` (`schema/037`) | 취약점 리포트 · 월간 리포트의 "해결(기간 내)" · "30일 신규"에서 빠지고 "재스캔중복제외"에 건수가 나옵니다. 열린 취약점 수는 그대로입니다 |
| `cleanup_unmapped_snapshots.py` | 증적 소스가 없거나 초안인 통제에 찍힌 자동 스냅샷 → 참고 기록(`classification = reference`) | 증적 개수 · 신선도 · 월별 변경 · 번들에서 빠집니다. 감사 로그 `EVIDENCE_RECLASSIFY` |

| `void_invalid_evidence.py` | 근거 없이 만들어진 증적 → 무효(`classification = void`). ① 연결된 적 없는 소스(Wazuh · Fleet · Loki 등)의 수치가 적힌 자동 스냅샷 ② 통제와 무관한 공통 운영 기록 요약이 적힌 자동 스냅샷 ③ `--repo` 로 지정한 심사 범위 밖 저장소의 코드 리뷰 | 증적 개수 · 신선도 · 월별 변경 · 번들 · 통제별 증적 목록에서 빠집니다. 원본과 해시는 그대로이고 `GET /controls/evidence/voided` 에 사유 이력과 함께 남습니다. 감사 로그 `EVIDENCE_VOID` |

**증적 무효 처리는 부팅 때 자동으로 돌지 않습니다** — 운영 DB 를 바꾸는 작업이라 확인 뒤 직접 실행합니다.

```bash
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -t control_evidence "$POSTGRES_DB" > control_evidence.before.sql   # 백업
./scripts/void_invalid_evidence.py --dry-run --repo shopping_mall_test     # 대상 건수 · 사유 · 통제 목록 · 전후 "증적 있음" 목록
./scripts/void_invalid_evidence.py --apply --repo shopping_mall_test --resnapshot
./scripts/void_invalid_evidence.py --undo                                   # 되돌리기(이력은 남음)
```

- 읽는 법: `'증적 있음' 통제: 29개 → 12개` 가 수정 전후 비교입니다. "증적이 없어지는 통제"는 근거가 미연결 소스나 공통 문구뿐이던 통제입니다. 숫자가 줄어드는 것이 정상입니다.
- `--resnapshot` 은 무효 처리한 통제 중 연결된 소스가 있는 통제만 새 규칙으로 다시 찍습니다. 새 스냅샷 본문은 연결된 소스만 근거로 적고, 빠진 소스는 "근거에서 제외한 소스"에 따로 적습니다.
- 판정은 실행 시점의 소스 연결 상태 기준입니다. 과거에 연결됐다가 지금 끊긴 소스의 스냅샷은 잡지 않습니다.
- 심사 범위 밖 저장소가 다시 증적으로 들어오지 않게 하려면 `MORI_OIDC_ALLOWED_REPOS` 를 심사 대상 저장소로 좁히세요.

- 출력 예(`--dry-run`): `대상(dry-run): 35건 → resolved_reason=duplicate_superseded (삭제 없음), 호스트 2대` / `Trivy 행: 열림 8 · 닫힘 37 (그중 이미 표시됨 0)` / 호스트별 건수.
  "닫힘 − 대상" 이 표시 뒤에도 "해결"로 남는 수입니다. 대상이 닫힌 행의 대부분이면 예상한 모습이고(재스캔 중복), 대상 0건이면 할 일이 없습니다.
- 판정 규칙 전문은 `./scripts/cleanup_duplicate_vulnerabilities.py --help`. 닫힌 뒤에 다시 나타난 취약점(조치 후 재발)과 혼자 닫힌 행(실제 해결)은 표시하지 않습니다.
- 표시 뒤 리포트 숫자는 조회 캐시(`MORI_QUERY_CACHE_TTL`, 기본 10초)가 지나면 바뀝니다. `./scripts/mori-consistency-check.sh --only I3` 으로 리포트 = 화면을 확인하세요.

---

## 6. 데모 → 운영 전환 체크리스트

`.env`에서 아래를 반드시 바꾸세요.

```bash
# 1) 관리자 비밀번호 (필수)
MORI_ADMIN_PASSWORD=<강력한 값>

# 2) 세션 인증 켜기 (비로그인 접근 차단)
MORI_AUTH_ENABLED=true

# 3) DB/서비스 비밀번호 (change_this_* 전부 교체)
MORI_DB_PASSWORD=...
ZABBIX_DB_PASSWORD=...   # 번들 소스 쓸 때만
FLEET_DB_PASSWORD=...    # 번들 소스 쓸 때만

# 4) 원격 인제스트 토큰 (Trivy/CSOP push 쓸 때)
MORI_INGEST_TOKEN=<openssl rand -hex 32 로 생성>

# 5) 데모 시드 끄기 (샘플 데이터 주입 중단)
MORI_DEMO_MODE=false
MORI_DEMO_SEED=0
```

- 자세한 서버 배포·HTTPS·운영은 [DEPLOYMENT.md](DEPLOYMENT.md) 참고.

---

## 7. 소스 콘솔 딥링크를 **내 URL**로 바꾸기

MORI 화면 곳곳의 `Zabbix ↗ / Fleet ↗ / Wazuh ↗ / Grafana ↗` 버튼은 각 소스의 웹 콘솔로
연결됩니다. 기본값은 MORI 데모 서버지만, `.env`에서 **내 서버 URL로 자유롭게 교체**할 수 있습니다.

```bash
MORI_ZABBIX_UI_URL=https://zabbix.your-corp.com    # 비우면 Zabbix 링크 숨김
MORI_FLEET_UI_URL=https://fleet.your-corp.com      # 비우면 Fleet 링크 숨김
MORI_WAZUH_UI_URL=https://wazuh.your-corp.com      # 비우면 Wazuh 링크 숨김
MORI_GRAFANA_URL=https://grafana.your-corp.com     # 비우면 Grafana 링크 숨김
```

> 소스 종류에 맞는 링크만 노출됩니다 — 서버(Zabbix)엔 Zabbix, PC(Fleet)엔 Fleet, 공통으로 Grafana.

---

## 8. 자주 겪는 문제

| 증상 | 확인 |
| --- | --- |
| `/ui`가 안 열림 | `docker compose ps`로 `mori-api` healthy 여부, `docker compose logs mori-api` |
| 로그인 후 데이터 없음 | 시드 여부 — `./scripts/mori-seed-sample-data.sh` 재실행 |
| 딥링크가 엉뚱한 서버로 감 | `.env`의 `MORI_*_UI_URL`을 내 URL로 교체(§7) |
| 포트 충돌 | `.env`의 `MORI_API_PORT` 등 변경 후 재기동 |
| 원격 push가 401/"login" | `MORI_INGEST_TOKEN` 설정 + 요청 헤더 토큰 일치 확인 |

---

## 다음 단계

- **이미 Zabbix/Wazuh/Fleet를 운영 중** → [기존 스택 연결 가이드](BROWNFIELD_CONNECT.md)
- 엔드포인트에 Zabbix Agent + Trivy 붙이기 → [ZABBIX_AGENT_ACTIVE_SETUP.md](ZABBIX_AGENT_ACTIVE_SETUP.md)
- 서버 배포·HTTPS·트러블슈팅 → [DEPLOYMENT.md](DEPLOYMENT.md)
