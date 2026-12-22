"""지표 단일 출처 — 화면에 나오는 모든 건수는 여기서 한 번만 계산한다(docs/METRICS_MAP.md §4).

``build_metric_snapshot(store, ...)`` 가 요청 하나에 대한 ``MetricSnapshot`` 을 만든다. 스냅샷은 입력
(store · 운영 상태 dict)을 들고 있고, 도메인(``sources`` · ``hosts`` · ``evidence`` · ``pdca`` · ``gaps`` …)은
처음 읽을 때 한 번 계산해 둔다 — 라우트마다 필요한 도메인만 값을 치른다. 페이로드 빌더·라우트는 이
객체의 필드만 읽고, JS 는 그 필드를 표시만 한다. 화면 간 등식은 tests/test_metric_invariants.py 가 잠근다.

도메인을 늘릴 때: 입력이 더 필요하면 ``MetricSnapshot`` 에 기본값 있는 필드와 ``build_metric_snapshot`` 의
키워드 인자를 추가하고, ``cached_property`` 도메인 하나를 붙인다(호출자는 바뀌지 않는다). 정의 문장은
``DEFINITIONS`` 에 — ``ui.metric.<이름>`` 키로 두 페이지 i18n 사전에 실려 툴팁이 된다(api/_ui_kit.py).
"""
from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import cached_property
from typing import Any

from mori_soc.services.account_recon import reconcile
from mori_soc.services.evidence import content_hash, is_excluded_record
from mori_soc.services.risk_assessment import level_for_score, vuln_risk
from mori_soc.services.scan_diff import SUPERSEDED, latest_scan_findings, scan_of
from mori_soc.services.vuln_findings import FindingIndex, build_finding_index

# ── 정의(툴팁) — 지표 이름 → 한 줄 정의. 숫자를 읽는 법까지 적는다 ─────────────────────────────────
DEFINITIONS: dict[str, dict[str, str]] = {
    "sources_reporting": {
        "ko": "수집 기록(동기화 이력)이 있거나 호스트를 1대 이상 보고한 소스 수. 오류·오래됨 소스도 포함하고, 한 번도 돌지 않은 미설정 소스만 뺍니다. 진단 창 수집기 표에서 '미설정'이 아닌 행과 같습니다.",
        "en": "Sources that have a sync record or report at least one host. Includes failing and stale sources; only never-run (not configured) sources are left out. Same rows as the diagnostics collector table minus 'Not configured'.",
    },
    "sources_healthy": {
        "ko": "보고 중인 소스 가운데 최근 동기화가 성공(또는 수집 중)이고 소스별 기준 시간(SLA) 안에 성공한 수집기 수. 보고 중인 소스 수를 넘지 않습니다.",
        "en": "Reporting sources whose latest sync succeeded (or is running) and whose last success is within the per-source SLA. Never more than the reporting count.",
    },
    "sources_unhealthy": {
        "ko": "오류이거나 기준 시간(SLA)보다 오래된 수집기 수. 1 이상이면 진단 단추에 점이 찍힙니다.",
        "en": "Collectors that are failing or older than their SLA. One or more puts a dot on the diagnostics button.",
    },
    "ingested_records": {
        "ko": "지금 불러와 화면 계산에 쓰는 레코드 수(경보 + 취약점 + 질의 결과 + 관측). 누적 수집량이 아닙니다 — 경보는 미해결이거나 조회 창(MORI_ALERT_WINDOW_DAYS, 기본 90일) 안의 것만 불러오므로 오래된 경보가 해결되면 줄어듭니다.",
        "en": "Records currently loaded for on-screen calculations (alerts + vulnerabilities + query results + observations). Not a cumulative total: only unresolved alerts or alerts inside the load window (MORI_ALERT_WINDOW_DAYS, default 90 days) are loaded, so the number drops as old alerts are resolved.",
    },
    "hosts_total": {
        "ko": "수집된 호스트 수. 같은 호스트명은 1대로 셉니다(가장 최근에 확인된 기록 기준). PC + 서버 + 기타(이미지 스캔 대상 등)의 합입니다.",
        "en": "Collected hosts. Hosts sharing a hostname count once (most recently seen record). Equals PCs + servers + others (e.g. image scan targets).",
    },
    "hosts_online": {
        "ko": "상태가 온라인인 호스트 수. 그 호스트를 보고하는 수집 소스가 모두 기준 시간(SLA)보다 오래됐으면 온라인으로 세지 않고 '오래된 데이터'로 셉니다.",
        "en": "Hosts whose status is online. A host whose every reporting source is older than its SLA is counted as 'Stale data', not online.",
    },
    "hosts_offline": {
        "ko": "수집기가 오프라인으로 보고한 호스트 수.",
        "en": "Hosts the collector reports as offline.",
    },
    "hosts_unknown": {
        "ko": "현재 상태를 모르는 호스트 수(알 수 없음 + 오래된 데이터). 온라인 + 오프라인 + 이 값 = 전체 호스트.",
        "en": "Hosts whose current state is not known (unknown + stale data). Online + offline + this = total hosts.",
    },
    "hosts_stale": {
        "ko": "'알 수 없음' 가운데 데이터가 오래된 호스트 수 — 수집 소스가 기준 시간보다 오래됐거나 마지막 점검 결과가 오래된 경우.",
        "en": "The part of 'unknown' whose data is stale: the reporting source is past its SLA or the last check result is old.",
    },
    "gaps_total": {
        "ko": "작업 큐 6종의 합: 조치 안 된 Critical/High + 미확인 경보 + 미조치 코드 리뷰 + 미조치 통제 + 미매핑 자산 + 접속기록 미수집 서버. '조치 기한 초과'(미조치의 일부)와 '예외 만료 임박'(아직 공백 아님)은 합계에 넣지 않습니다. 심사 준비의 '미조치 합계'에 미매핑 자산·접속기록 미수집 서버를 더한 값입니다.",
        "en": "Sum of six work-queue tiles: unremediated Critical/High + untriaged alerts + pending code review + pending controls + unmapped assets + servers without an access-record source. 'Remediation overdue' (a subset of pending) and 'Exceptions expiring' (not a gap yet) are not in the total. Equals the readiness 'Total pending' plus unmapped assets and servers without an access-record source.",
    },
    "gaps_overdue": {
        "ko": "미조치 항목 가운데 기한이 지난 건수: 조치 기한이 지난 통제 점검 + 계획 기한이 지났거나 조치 예외가 만료된 Trivy Critical/High. 기한 당일(UTC)까지는 지나지 않은 것으로 봅니다. 미조치의 일부라 증적 공백 합계에 다시 더하지 않습니다.",
        "en": "Pending items past their date: control checks past the remediation due time + Trivy Critical/High whose plan date has passed or whose exception has expired. The date itself (UTC) still counts as in time. A subset of pending, so it is not added to the evidence-gap total again.",
    },
    "exceptions_expiring_7d": {
        "ko": "아직 열려 있는 취약점 가운데 조치 예외가 오늘부터 7일 안에 끝나는 건수(호스트 단위 예외가 적용된 건 포함). 아직 공백이 아니라 예고이므로 합계에 넣지 않습니다.",
        "en": "Open vulnerabilities whose remediation exception ends within 7 days from today (host-level exceptions included). A heads-up, not a gap yet, so it is not in the total.",
    },
    "pending_total": {
        "ko": "미조치 합계 = 통제 점검(실패·경고) + Trivy Critical/High(유효한 예외 제외) + 높음 이상 미확인 경보(최근 7일 + 원천에서 아직 열린 문제, 검토 중·조치 완료 제외) + 코드 리뷰(높음 이상·레포별 최신 스캔). 목록은 500건까지만 보이지만 이 숫자는 전체입니다.",
        "en": "Total pending = control checks (fail/warning) + Trivy Critical/High (active exceptions excluded) + untriaged high+ alerts (last 7 days plus problems still open at the source; in review and resolved excluded) + code review (high+, latest scan per repo). The list shows up to 500 rows; this number is the full count.",
    },
    "readiness_pct": {
        "ko": "준비율 = 통과 점검 ÷ 전체 점검(해당 없음·미점검 포함), 정수 반올림. 점검한 항목만 본 비율은 아래 '점검한 항목만 보면'에 따로 나옵니다.",
        "en": "Readiness = passed checks ÷ all checks (including N/A and not checked), rounded. The rate over checked items only is shown separately as 'of checked items'.",
    },
    "pass_rate_checked": {
        "ko": "점검한 항목만 본 통과율 = 통과 ÷ (전체 − 미점검 − 해당 없음), 소수 1자리. 점검한 항목이 없으면 값이 없습니다(0% 가 아닙니다).",
        "en": "Pass rate over checked items only = passed ÷ (all − not checked − N/A), one decimal. No value (not 0%) when nothing has been checked.",
    },
    "weakness_pct": {
        "ko": "취약률 = (실패 + 경고) ÷ 전체 점검, 정수 반올림. 30% 이상이면 위험 색입니다.",
        "en": "Weakness rate = (failed + warning) ÷ all checks, rounded. 30% or more is shown in the danger tone.",
    },
    "controls_with_evidence_records": {
        "ko": "증적 기록이 1건 이상 있는 통제 수. 참고 기록(증적 소스가 없는 통제의 자동 스냅샷 등)은 세지 않습니다. 증적 신선도 표의 행 수와 같습니다.",
        "en": "Controls with at least one evidence record. Reference records (e.g. auto snapshots on controls without an evidence source) are not counted. Same as the number of rows in the evidence freshness table.",
    },
    "evidence_records_total": {
        "ko": "증적 기록 수(참고 기록 제외).",
        "en": "Evidence records (reference records excluded).",
    },
    "evidence_reference_total": {
        "ko": "참고 기록 수 — 보관은 하지만 증적으로 세지 않는 기록.",
        "en": "Reference records: kept on file but not counted as evidence.",
    },
    "evidence_new_in_month": {
        "ko": "그 달에 생성된 증적 기록 수(참고 기록 제외).",
        "en": "Evidence records created in that month (reference records excluded).",
    },
    "coverage": {
        "ko": "커버리지 = 검토 완료 통제 가운데, 지금 이 환경에서 보고 중인 수집 소스(와 MORI 자체 기록)로 증적 소스가 지정된 통제 ÷ 전체 통제. 초안 통제는 소스가 적혀 있어도 세지 않습니다. '모두 연결하면'은 지원하는 소스를 전부 연결했을 때의 값입니다. 증적 기록이 실제로 있는지는 증적 신선도 표에서 봅니다.",
        "en": "Coverage = reviewed controls whose evidence source is one that is reporting in this environment right now (or MORI's own records) ÷ all controls. Draft controls are not counted even if a source is written. 'With every source' is the value once all supported sources are connected. Whether evidence records actually exist is shown in the evidence freshness table.",
    },
    "catalog_review": {
        "ko": "카탈로그 검토 진행률 = 검토 완료(reviewed) 통제 ÷ 전체 통제. 통제 문서를 검토한 정도이지 증적이 있다는 뜻이 아닙니다 — 커버리지와 다른 숫자입니다.",
        "en": "Catalogue review progress = reviewed controls ÷ all controls. It says how much of the catalogue has been reviewed, not that evidence exists: a different number from coverage.",
    },
    "vulns_open_all": {
        "ko": "모든 소스(Trivy · Fleet 등)의 열린 취약점 수. 1건 = 호스트 · CVE · 패키지 — 같은 패키지가 여러 경로나 버전으로 깔려 있어도 1건이고, 설치 위치는 상세에서 봅니다. 재스캔에서 사라져 닫힌 건은 세지 않고, 조치 예외가 있어도 열려 있으면 셉니다. Trivy 탭 숫자는 이 가운데 Trivy 것만입니다.",
        "en": "Open vulnerabilities from every source (Trivy, Fleet, ...). One finding = host · CVE · package: the same package installed in several paths or versions is still one finding (see its install locations in the detail). Findings closed by a rescan are not counted; excepted ones still count while open. The Trivy tab shows the Trivy part of this number.",
    },
    "vulns_open_trivy": {
        "ko": "Trivy 가 보고한 열린 취약점 수. 대시보드 'Critical 취약점'(모든 소스)의 일부라 그보다 클 수 없습니다.",
        "en": "Open vulnerabilities reported by Trivy. A part of the dashboard 'Critical vulns' (all sources), so never larger.",
    },
    "remediation_state": {
        "ko": "취약점 1건의 조치 상태. 예외일이 있으면 그날(UTC)까지 '예외 적용', 지나면 '예외 만료'. 예외가 없고 조치 계획이 있으면 '계획 있음', 계획 기한이 지났으면 '기한 지남'. 둘 다 없으면 '계획 없음'. CVE 에 적힌 값이 없으면 호스트 단위 계획·예외를 같은 규칙으로 적용합니다.",
        "en": "Remediation state of one vulnerability. With an exception date: 'Exception' through that day (UTC), then 'Exception expired'. Without one: 'Planned' if a plan exists, 'Overdue' once the plan date has passed, 'No plan' otherwise. When the CVE has no values of its own, the host-level plan/exception is applied by the same rule.",
    },
    "remediation_counts": {
        "ko": "Trivy Critical/High 열린 취약점을 조치 상태별로 센 수(서버 계산). 치명 + 높음 = 계획 없음 + 계획 있음 + 기한 지남 + 예외 적용 + 예외 만료. '기한 지남'은 계획 기한이 지난 건만이고, 예외 만료는 따로 셉니다.",
        "en": "Open Trivy Critical/High vulnerabilities counted by remediation state (server-side). Critical + High = No plan + Planned + Overdue + Exception + Exception expired. 'Overdue' is plan date passed only; expired exceptions are counted separately.",
    },
    "my_vulns_actioned": {
        "ko": "내 서버(프로필의 담당 서버 또는 담당자가 나인 자산)의 Trivy 열린 취약점 가운데 조치 계획이나 예외가 적힌 건의 비율. 대상이 0건이면 값이 없습니다(–).",
        "en": "Share of open Trivy vulnerabilities on my servers (assigned in my profile or owned by me) that have a plan or an exception. No value (–) when there is nothing to count.",
    },
    "host_risk_score": {
        "ko": "호스트 위험점수 = 그 호스트의 열린 취약점(모든 소스) 위험점수(영향도 × 발생가능성, 1~9) 가운데 최댓값. 0 = 열린 취약점 없음, - = 열람 권한 없음. 같은 호스트는 모든 표에서 같은 값입니다.",
        "en": "Host risk score = the highest risk score (impact × likelihood, 1-9) among the host's open vulnerabilities from every source. 0 = no open vulnerability, - = no permission. The same host shows the same value in every table.",
    },
    "risk_trivy": {
        "ko": "Trivy 열린 취약점(건 = 호스트 · CVE · 패키지)을 위험등급(영향도 × 발생가능성)으로 센 건수 — 호스트 수가 아닙니다. 저장된 평가가 있으면 그 값, 없으면 자동 제안값입니다. 호스트 위험점수는 모든 소스 기준이라 Fleet 취약점만 있는 호스트는 여기에 없습니다.",
        "en": "Open Trivy vulnerabilities counted by risk level (impact × likelihood), not hosts. Stored assessments win; otherwise the auto-suggested value. Host risk scores cover every source, so a host with Fleet-only vulnerabilities is not in this count.",
    },
    "risk_accepted": {
        "ko": "기본 수용 = 위험점수가 수용 기준(DoA) 이하이고 처리 방안이 '조치'로 지정되지 않은 건수. 매트릭스 칸의 '기본 수용 n'을 모두 더한 값과 같습니다.",
        "en": "Accepted by default = items scoring at or below the acceptance threshold (DoA) whose treatment is not 'mitigate'. Equals the sum of 'Accepted n' over the matrix cells.",
    },
    "alerts_high_24h": {
        "ko": "최근 24시간 운영 경보(Zabbix · Wazuh 등) 가운데 높음 이상 건수. 코드 리뷰 결함은 세지 않고, 소스에서 이미 해소됐거나 분류를 마친 경보도 발생 건수로 셉니다.",
        "en": "High-or-above operational alerts (Zabbix, Wazuh, ...) in the last 24 hours. Code review findings are not counted; alerts already resolved at the source or triaged still count as occurrences.",
    },
    "alerts_untriaged": {
        "ko": "최근 7일 운영 경보와, 더 오래됐어도 원천(Zabbix)에서 아직 열려 있는 문제 가운데 미확인(분류 전)인 건수. 타일의 큰 숫자는 높음 이상만, '전체 미확인'은 모든 심각도 — 분류 화면의 '미확인'과 같습니다. 검토 중인 경보는 세지 않습니다.",
        "en": "Operational alerts from the last 7 days, plus older problems still open at the source (Zabbix), that are still untriaged. The tile's big number is high-or-above only; 'all untriaged' covers every severity and equals 'Untriaged' on the triage screen. Alerts in review are not counted.",
    },
    "alerts_triage": {
        "ko": "분류 화면의 경보 = 최근 7일 운영 경보 + 그보다 오래됐어도 검토 중인 경보 + 원천(Zabbix)에서 아직 열려 있는 문제(발생 시각 무관). 전체 = 미확인 + 검토 중 + 조치 완료(서버 계산).",
        "en": "Alerts on the triage screen = operational alerts from the last 7 days, older ones still in review, and problems still open at the source (Zabbix) however old their start time. All = untriaged + in review + resolved (server-side).",
    },
    "alerts_by_host_24h": {
        "ko": "그 호스트의 최근 24시간 운영 경보 수 — 모든 심각도(치명·높음은 괄호 안). 대시보드 '24h 경보'는 높음 이상만이라 더 작을 수 있습니다. 같은 호스트명의 기록은 합칩니다.",
        "en": "Operational alerts on that host in the last 24 hours, every severity (critical/high in brackets). The dashboard '24h alerts' is high-or-above only, so it can be smaller. Records sharing a hostname are merged.",
    },
    "vulns_by_host": {
        "ko": "그 호스트의 열린 취약점 수(모든 소스). 같은 호스트명의 기록은 합칩니다 — 위험점수와 같은 범위입니다.",
        "en": "Open vulnerabilities on that host (every source). Records sharing a hostname are merged: the same scope as the risk score.",
    },
    "code_review_pending": {
        "ko": "레포별 최신 스캔에 있는 높음 이상 코드 리뷰 결함 가운데 조치 완료가 아닌 건수. 최신 스캔이 0건이면 0입니다. 스캔 이력의 'findings n'은 그 스캔의 전체 심각도 건수라 이 숫자보다 클 수 있습니다.",
        "en": "High-or-above code review findings in each repo's latest scan that are not resolved. Zero when the latest scan is clean. 'findings n' in the scan history is that scan's count over every severity, so it can be larger.",
    },
    "hosts_without_owner": {
        "ko": "수집된 서버·PC 가운데 담당자가 지정되지 않은 수(이미지 스캔 대상 제외). 심사 준비 진행도와 관리 콘솔 '담당자 없음'이 같은 값입니다.",
        "en": "Collected servers/PCs with no owner assigned (image scan targets excluded). The readiness rail and the console 'No owner' card show the same value.",
    },
    "assets_registered": {
        "ko": "담당자 · 중요도 · 범위 태그를 등록한 자산 수(자산 · 담당자 화면의 행 수). 수집된 자산 수와 다른 모집단입니다 — 수집됐지만 아직 등록하지 않은 자산은 '담당자 없음'에 셉니다.",
        "en": "Assets that have an owner record (owner, importance, scope tags): the rows on the assets & owners screen. A different population from collected assets: assets that are collected but not registered yet are counted under 'No owner'.",
    },
    "accounts_local_privileged": {
        "ko": "수집된 로컬 계정(호스트 × 계정) 가운데 특권 계정 수. 리포트·자산 대사의 '디렉터리 특권 계정'(LDAP/AD 계정)과는 다른 모집단입니다.",
        "en": "Privileged accounts among collected local accounts (host × account). A different population from 'directory privileged accounts' (LDAP/AD) in reports and reconciliation.",
    },
    "accounts_directory_privileged": {
        "ko": "디렉터리(LDAP/AD) 계정 가운데 특권 계정 수 — 잘 알려진 특권 그룹 소속이거나, MORI 역할이 admin 이거나, 이름이 '-admins' 로 끝나는 그룹 소속. 계정 탭의 '특권'(호스트에서 수집한 로컬 계정)과는 다른 모집단입니다.",
        "en": "Privileged accounts among directory (LDAP/AD) accounts: member of a well-known privileged group, MORI role admin, or member of a group whose name ends in '-admins'. A different population from 'Privileged' on the accounts tab (local accounts collected from hosts).",
    },
    "vulns_resolved_in_period": {
        "ko": "최근 30일 안에 해결된 취약점 수(건 = 호스트 · CVE · 패키지). 그 건이 더는 탐지되지 않게 된 것만 셉니다 — 재스캔이 옛 기록을 닫고 같은 취약점을 다시 연 것은 이어진 것이라 해결이 아닙니다. 열린 취약점 수와는 별도 항목입니다.",
        "en": "Vulnerabilities resolved in the last 30 days (finding = host · CVE · package). Only findings that are no longer detected count: a rescan that closes the old record and re-opens the same vulnerability is a continuation, not a fix. Reported separately from open vulnerabilities.",
    },
    "vulns_new_in_period": {
        "ko": "처음 탐지된 시각이 최근 30일 안인 취약점 수(건 = 호스트 · CVE · 패키지, 지금 해결됐어도 포함). 전부터 있던 취약점이 재스캔으로 다시 기록된 것은 신규가 아닙니다. 해결됐다가 다시 나타난 것은 신규로 셉니다.",
        "en": "Vulnerabilities first detected in the last 30 days (finding = host · CVE · package, including ones resolved since). A long-standing vulnerability re-recorded by a rescan is not new; one that was resolved and then came back is.",
    },
    "account_approvals_pending": {
        "ko": "승인 대장에서 아직 승인 대기(pending)인 요청 수.",
        "en": "Requests in the approval register that are still pending.",
    },
    "evidence_source_mapped": {
        "ko": "카탈로그에 증적 소스가 적힌 통제 수(초안 포함). 증적 기록이 실제로 있는지와는 다릅니다 — 그건 증적 신선도 표에서 봅니다.",
        "en": "Controls with an evidence source written in the catalog (drafts included). Not the same as having evidence records: see the evidence freshness table for that.",
    },
    "soa_not_assessed": {
        "ko": "적용선언서에서 적용 대상이지만 아무도 이행 상태를 정하지 않은 ISO 27001 통제 수. 0 이 될 때까지 적용선언서는 초안입니다. 개선 계획이나 기한을 적어 둔 통제는 '계획됨'으로 따로 셉니다.",
        "en": "ISO 27001 controls that are applicable but whose implementation status nobody has set. Until this reaches 0 the Statement of Applicability is a draft. Controls with a written improvement plan or due date count as 'planned' instead.",
    },
    "soa_evidence_recorded": {
        "ko": "증적 기록이 하나라도 있는 ISO 27001 통제 수(참고 기록 제외). '증적 소스 지정'은 카탈로그에 소스가 적힌 수라 서로 다른 숫자입니다. 증적 기록이 있어도 이행 상태는 저절로 바뀌지 않습니다.",
        "en": "ISO 27001 controls with at least one evidence record (reference records excluded). 'Evidence source designated' counts catalog entries, so the two differ. Having evidence records never changes the implementation status by itself.",
    },
    "audit_chain_count": {
        "ko": "해시체인을 검증한 행동 감사로그 행 수(DB 의 최근 10만 행, DB 가 비어 있으면 메모리 창). 통합 이력의 '총 n건'과는 다른 모집단입니다.",
        "en": "Action audit-log rows whose hash chain was verified (latest 100,000 rows in the DB, or the in-memory window when the DB is empty). A different population from the unified log's total.",
    },
    "audit_unified_total": {
        "ko": "통합 이력에서 조건에 맞는 이벤트 수 — 출처마다 최근 창(행동 로그 2,000건 등)만 합친 것이라 DB 전체 건수가 아닙니다. 해시체인 검증 건수와 비교하지 않습니다.",
        "en": "Matching events in the unified log. Each source contributes only its recent window (e.g. 2,000 action-log rows), so this is not the full DB count and is not comparable to the verified-chain count.",
    },
    "readiness_steps": {
        "ko": "심사 준비 5단계: 보고 중인 소스 1개 이상 · 담당자 없는 서버·PC 0대 · 통제 점검 결과 1건 이상 · 증적 공백 0 · 공백 0이면서 점검 실패·경고 0.",
        "en": "Five readiness steps: at least one reporting source · no server/PC without an owner · at least one control check result · zero evidence gaps · zero gaps and no failed/warning checks.",
    },
}

# 작업 큐 타일 순서와 합계 포함 여부 — 합계(gaps_total)는 in_total 타일만 더한다.
GAP_TILES: tuple[tuple[str, bool], ...] = (
    ("vuln_pending", True), ("exceptions_expiring", False), ("untriaged_alerts", True),
    ("code_review_pending", True), ("overdue", False), ("unmapped_assets", True),
    ("access_uncovered", True), ("control_pending", True),
)

# ── 소스별 stale 판단 기준 (docs/collection-standards.md) ────────────────────────────────────────
SOURCE_STALE_THRESHOLDS: dict[str, int | None] = {
    "zabbix": 300,       # 5분 (서버: 30초 주기)
    "fleet": 864000,     # 10일 (PC: 하루 1회 수집)
    "wazuh": 600,        # 10분
    "trivy": 604800,     # 7일
    "ldap": 28800,       # 8시간
    "host_log": 600,     # 10분 (기본)
    # 푸시형 · 이벤트 기반(스캔할 때만 보낸다)이라 수집 주기는 없다. 그래도 90일 넘게 스캔이 없으면 '오래됨' —
    # 다섯 달 전 스캔이 "연결됨 · 성공"으로만 보이던 것(QA 2026-12-19). 증적 '오래됨' 기준(90일)과 같은 값. B14(기준 없음)를 바꿨다.
    "code_review": 7776000,
}
DEFAULT_STALE_THRESHOLD = 600  # 기준표에 없는 소스는 10분


def stale_threshold(source: str) -> int | None:
    """소스의 '오래됨' 기준(초). ``MORI_<SOURCE>_STALE_SECONDS`` 가 있으면 그 값 — 폴러(pollers/base)와 같은 변수라
    운영자가 주기를 바꾸면 화면의 판정도 같이 바뀐다(예전엔 화면만 기준표 값이었다). 0 이하 · 숫자가 아니면 기준표."""
    raw = os.getenv(f"MORI_{source.upper()}_STALE_SECONDS", "").strip()
    if raw:
        try:
            value = int(raw)
            if value > 0:
                return value
        except ValueError:
            pass
    return SOURCE_STALE_THRESHOLDS.get(source, DEFAULT_STALE_THRESHOLD)
_DEFAULT_SOURCES = ("fleet", "wazuh", "zabbix", "trivy", "host_log")
_CHECK_STATUSES = ("pass", "fail", "warning", "not_applicable", "not_checked")


def iso_z(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def pct_int(part: int, whole: int) -> int | None:
    """정수 % (0.5 는 올림 — 화면이 예전에 쓰던 Math.round 와 같은 값). 분모 0 이면 None."""
    return int(part / whole * 100 + 0.5) if whole > 0 else None


def counts_as_evidence(rec: Mapping[str, Any]) -> bool:
    """증적 개수·신선도·월별 변경·번들·온보딩에 세는 기록인가 — 참고 기록(재분류)·무효 기록은 제외."""
    return not is_excluded_record(rec)  # type: ignore[arg-type]


def is_scan_artifact(hostname: str) -> bool:
    """호스트명이 '실제 호스트'가 아니라 **스캔 대상 아티팩트**(예: Trivy 이미지 alpine:3.19)인가.

    휴리스틱: 'name:tag' 형태(콜론 뒤가 포트 숫자가 아님). 'host:8080' 같은 host:port 는 아티팩트 아님.
    """
    name = str(hostname or "").strip()
    if ":" not in name:
        return False
    return not name.rsplit(":", 1)[1].isdigit()


def to_z(raw: Any) -> Any:
    """저장된 시각 문자열을 UTC ``…Z`` 로(I12). 날짜만(YYYY-MM-DD)·빈 값·시각이 아닌 값은 그대로 둔다."""
    if not isinstance(raw, str) or len(raw) <= 10:
        return raw
    dt = _parse_dt(raw)
    return iso_z(dt) if dt is not None else raw


_TIME_KEY = re.compile(r"(_at|_until|_time|_date|_due)$|^(generated_at|last_run|ts|timestamp)$")


def z_times(obj: Any) -> Any:
    """응답 본문의 시각 필드(``*_at`` · ``*_until`` · ``*_time`` · ``*_date`` …)를 모두 ``…Z`` 로 맞춘 사본(I12).

    저장된 기록 자체는 바꾸지 않는다(해시 대상) — 화면에 내보내는 지표 응답에만 쓴다."""
    if isinstance(obj, Mapping):
        return {k: (to_z(v) if isinstance(v, str) and _TIME_KEY.search(str(k)) else z_times(v)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [z_times(v) for v in obj]
    return obj


# ── 조치 상태 — 취약점 1건(D-08 · D-09). 날짜 경계 규칙은 day_of 하나 ─────────────────────────────
REMEDIATION_STATES = ("overdue", "no_plan", "exception_expired", "planned", "exception")   # 할 일이 위로
_SEVERITIES = ("critical", "high", "medium", "low", "info")


def day_of(raw: Any) -> date | None:
    """기한·예외일의 날짜 — 문자열 앞 10자(YYYY-MM-DD). 그 날(UTC)까지 유효하고 ``day < 오늘(UTC)`` 이면 지난 것."""
    try:
        return date.fromisoformat(str(raw or "").strip()[:10])
    except ValueError:
        return None


def effective_action(action: Mapping[str, Any] | None, host_plan: Mapping[str, Any] | None = None,
                     owner: Mapping[str, Any] | None = None) -> tuple[Mapping[str, Any], bool]:
    """취약점 1건에 적용되는 조치 기록과 '호스트 단위인가'. CVE 에 계획·예외가 적혀 있으면 그것,
    없으면 호스트 단위(조치 계획 · 담당자 레코드의 예외일)를 같은 모양으로."""
    a = action or {}
    if str(a.get("exception_until") or "").strip() or str(a.get("plan_text") or "").strip():
        return a, False
    hp = str((host_plan or {}).get("text") or "").strip()
    hx = str((owner or {}).get("exception_until") or "").strip()
    if hp or hx:
        return {"plan_text": hp, "plan_target_date": str((host_plan or {}).get("target_date") or ""),
                "exception_until": hx}, True
    return a, False


def remediation_state(action: Mapping[str, Any], today: date) -> str:
    """DEFINITIONS["remediation_state"] — exception | exception_expired | overdue | planned | no_plan."""
    exc = day_of(action.get("exception_until"))
    if exc is not None:
        return "exception" if exc >= today else "exception_expired"
    if str(action.get("plan_text") or "").strip():
        due = day_of(action.get("plan_target_date"))
        return "overdue" if due is not None and due < today else "planned"
    return "no_plan"


@dataclass(frozen=True)
class VulnMetrics:
    """열린 취약점 — **1건 = 소스 · 호스트 · CVE · 패키지**(services/vuln_findings). 아래 dict 의 키는 그 건의 대표 vuln_id."""

    open: list[Any]                              # 열린 취약점(모든 소스) — 건마다 대표 행 하나
    by_source: dict[str, dict[str, int]]         # 소스 | "all" → {critical, high, medium, low, info, total}
    by_host: dict[str, dict[str, int]]           # 호스트명(소문자) → {total, critical, high} — 같은 호스트명은 합산
    action_of: dict[str, Mapping[str, Any]]      # vuln_id → 적용되는 조치 기록(effective_action)
    host_level: frozenset[str]                   # 호스트 단위 계획·예외가 적용된 vuln_id
    state_of: dict[str, str]                     # vuln_id → remediation_state
    remediation_counts: dict[str, int]           # Trivy Critical/High: {total, critical, high, <상태 5종>}
    exceptions_expiring: int                     # 7일 안에 예외가 끝나는 열린 취약점
    stored_of: dict[str, Mapping[str, Any]] = field(default_factory=dict)        # vuln_id → 그 건에 저장된 조치 기록(없으면 {})
    locations_of: dict[str, list[dict[str, str]]] = field(default_factory=dict)  # vuln_id → 설치 위치(버전 · 경로) 목록
    rows_open: int = 0                           # 저장 행 수(설치 위치마다 1행) — 건수와 다르다, 진단용

    def locations(self, vuln_id: str) -> int:
        """그 건의 설치 위치 수(최소 1)."""
        return max(1, len(self.locations_of.get(vuln_id, ())))

    def severity(self, source: str = "all") -> dict[str, int]:
        return self.by_source.get(source) or {**dict.fromkeys(_SEVERITIES, 0), "total": 0}


# ── 경보 · 트리아지(D-07 · D-15) ────────────────────────────────────────────────────────────────
_TRIAGE_BUCKET = {"new": "pending", "acknowledged": "reviewing", "investigating": "reviewing",
                  "closed": "resolved", "false_positive": "resolved"}   # 옛 상태 이름 → 지금 3단계


def triage_bucket(entry: Mapping[str, Any] | None) -> str:
    """트리아지 기록 → 화면 버킷(pending | reviewing | resolved | superseded). 기록이 없으면 pending."""
    status = str((entry or {}).get("status") or "pending").strip() or "pending"
    return _TRIAGE_BUCKET.get(status, status)


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


# 원천이 '해결'을 알려 주는 소스. 그 밖(Wazuh · 호스트 로그)은 사건 기록이라 resolved_at 이 늘 비어 있다.
STATEFUL_ALERT_SOURCES = frozenset({"zabbix"})


def is_open_problem(alert: Any) -> bool:
    """원천에서 아직 열려 있는 문제 — 시작 시각(observed_at)이 아무리 오래돼도 '지금'의 경보다(N13)."""
    return alert.resolved_at is None and getattr(alert, "source", "") in STATEFUL_ALERT_SOURCES


def triage_view(store: Any, triage: Mapping[str, Mapping[str, Any]], now: datetime, days: int = 7) -> dict[str, Any]:
    """분류 화면의 모집단과 버킷 수 — DEFINITIONS["alerts_triage"]. 운영 경보만(코드 리뷰 제외)."""
    cutoff = now - timedelta(days=max(1, min(int(days), 90)))
    alerts, bucket_of = [], {}
    counts = {"total": 0, "pending": 0, "reviewing": 0, "resolved": 0}
    for a in store.alerts:
        if getattr(a, "source", "") == "code_review":
            continue
        b = triage_bucket(triage.get(a.alert_id))
        if _aware(a.observed_at) >= cutoff or b == "reviewing" or is_open_problem(a):
            alerts.append(a)
            bucket_of[a.alert_id] = b
            counts["total"] += 1
            if b in counts:
                counts[b] += 1
    return {"alerts": alerts, "bucket_of": bucket_of, "counts": counts}


@dataclass(frozen=True)
class AlertMetrics:
    high_24h: list[Any]                    # 최근 24시간 운영 경보 중 높음 이상
    high_12h: list[Any]
    triage: dict[str, Any]                 # triage_view(7일)
    # 아래 셋의 "7d" = 최근 7일 **또는 원천에서 아직 열린 문제**(is_open_problem) — 필드 이름은 응답 호환으로 유지
    untriaged_high_7d: list[Any]           # 높음 이상 · 미확인 — 작업 큐 타일
    untriaged_7d: int                      # 모든 심각도 · 미확인 — 분류 화면 "미확인"
    reviewing_high_7d: int                 # 높음 이상 · 검토 중(미조치 합계에는 안 들어간다)
    by_host_24h: dict[str, dict[str, int]]  # 호스트명(소문자) → {total, critical, high}


# ── 위험(D-01 · D-02 · D-12) — 식은 risk_assessment.vuln_risk 하나 ────────────────────────────────
@dataclass(frozen=True)
class RiskMetrics:
    items: list[dict[str, Any]]            # 열린 취약점 1건 = 1행(모든 소스), 점수 내림차순
    host: dict[str, dict[str, Any]]        # 호스트명 → {score, level} — 그 호스트 행들의 최댓값
    doa: int

    def summary(self, source: str = "") -> dict[str, Any]:
        """위험 매트릭스 응답 — source 를 주면 그 소스의 취약점만. cells[r][c]: r = 영향도 상→하, c = 발생가능성 하→상."""
        items = [it for it in self.items if not source or it["source"] == source]
        cells = [[{"impact": i, "likelihood": lk, "score": i * lk, "level": level_for_score(i * lk), "count": 0,
                   "accepted": 0, "within_doa": i * lk <= self.doa} for lk in (1, 2, 3)] for i in (3, 2, 1)]
        by_level = {"매우높음": 0, "높음": 0, "중간": 0, "낮음": 0}
        for it in items:
            cell = cells[3 - it["impact"]][it["likelihood"] - 1]
            cell["count"] += 1
            cell["accepted"] += it["doa_accept"]
            by_level[it["level"]] = by_level.get(it["level"], 0) + 1
        return {
            "matrix": [[c["count"] for c in row] for row in cells], "cells": cells, "by_level": by_level,
            "items": items, "total": len(items), "assessed": sum(1 for it in items if it["assessed"]),
            "doa": self.doa, "accepted": sum(1 for it in items if it["doa_accept"]),
            "level_by_score": {str(n): level_for_score(n) for n in range(1, 10)},
        }


# ── 코드 리뷰 — 레포별 최신 스캔(I9) ──────────────────────────────────────────────────────────────
def latest_code_review_findings(alerts: Iterable[Any], scan_events: Iterable[Mapping[str, Any]]) -> list[Any]:
    """레포별 **최신 스캔**에 속한 code_review 경보.

    스캔 기록(증적 이벤트 code_review_scan)이 있는 레포는 가장 늦은 기록의 finding_ids — 0건 스캔이면 빈 목록.
    기록이 없거나(옛 데이터 · 이력 삭제) 기록보다 늦은 scan_time 이 찍힌 행이 있는 레포는 행의 scan_time
    최댓값으로 판정한다(scan_diff.latest_scan_findings — 이 경우 0건 스캔은 알 수 없다).
    """
    cr = [a for a in alerts if getattr(a, "source", "") == "code_review"]
    newest_row: dict[str, str] = {}
    for a in cr:
        repo, ts = scan_of(a)
        if repo and ts > newest_row.get(repo, ""):
            newest_row[repo] = ts
    latest_ev: dict[str, tuple[str, Mapping[str, Any]]] = {}
    for e in scan_events:
        if e.get("delta_type") != "code_review_scan":
            continue
        env = e.get("envelope") or {}
        repo, ts = str(env.get("repo") or ""), str(env.get("scan_time") or e.get("received_at") or "")
        if repo and ts >= latest_ev.get(repo, ("",))[0]:
            latest_ev[repo] = (ts, e)
    out: list[Any] = []
    by_rows: list[Any] = []
    for a in cr:
        repo, ts = scan_of(a)
        hit = latest_ev.get(repo)
        if hit is None or hit[0] < newest_row.get(repo, ""):
            by_rows.append(a)
            continue
        ids = hit[1].get("finding_ids")
        if (a.alert_id in ids) if isinstance(ids, list) else ts == hit[0]:
            out.append(a)
    return out + latest_scan_findings(by_rows)


def scan_event_rows(events: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """스캔 이력 행 — findings_count 를 늘 정수로(옛 기록은 요약 문장에서 읽고, 모르면 None),
    findings_vary = 같은 입력 서명(input_signature)인데 findings 수가 다른 스캔이 있다(비결정)."""
    rows: list[dict[str, Any]] = []
    seen: dict[str, set[int]] = {}
    for e in events:
        fc = e.get("findings_count")
        if fc is None:
            m = re.search(r"findings\s+(\d+)", str(e.get("summary") or ""))
            fc = int(m.group(1)) if m else None
        row = {**e, "findings_count": None if fc is None else int(fc)}
        sig = str((e.get("envelope") or {}).get("input_signature") or "")
        if sig and row["findings_count"] is not None:
            seen.setdefault(sig, set()).add(row["findings_count"])
        rows.append(row)
    for row in rows:
        sig = str((row.get("envelope") or {}).get("input_signature") or "")
        row["findings_vary"] = len(seen.get(sig, ())) > 1
    return rows


# ── 내 서버 · 계정 ───────────────────────────────────────────────────────────────────────────────
def is_my_asset(hostname: Any, owner: Any, profile: Mapping[str, Any] | None) -> bool:
    """내 자산 = 프로필의 담당 서버(호스트명)이거나 담당자가 내 표시 이름인 자산(대소문자 무시)."""
    p = profile or {}
    name = str(hostname or "").strip().lower()
    me = str(p.get("display_name") or "").strip().lower()
    return bool(name and name in {str(s).strip().lower() for s in p.get("assigned_servers") or ()}) or bool(
        me and str(owner or "").strip().lower() == me)


def pending_account_approvals(approvals: Mapping[str, Mapping[str, Any]]) -> int:
    """DEFINITIONS["account_approvals_pending"]."""
    return sum(1 for a in approvals.values() if a.get("status") == "pending")


VULN_PERIOD_DAYS = 30            # 리포트의 "기간 내"(신규·해결) 창
LDAP_ROLE_PREFIX = "ldaprole:"   # settings 키 — LDAP 사용자의 MORI 역할(routes/auth.py · ldap_admin.py 가 쓴다)


def dormant_days(settings: Mapping[str, Any] | None) -> int:
    """휴면 계정 기준 일수(설정 accounts_dormant_days, 기본 90)."""
    try:
        return max(1, int(str((settings or {}).get("accounts_dormant_days", "90")).strip()))
    except (TypeError, ValueError):
        return 90


def directory_rows(store: Any, settings: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """디렉터리(LDAP/AD) 계정 행 — DEFINITIONS["accounts_directory_privileged"].

    특권 = 수집기 판정(잘 알려진 특권 그룹) ∨ MORI 역할 admin(settings ``ldaprole:<사용자>``) ∨ ``-admins`` 로 끝나는 그룹 소속.
    """
    cfg = settings or {}
    groups: dict[str, list[str]] = {}
    for gm in getattr(store, "group_memberships", None) or ():
        groups.setdefault(gm.account_id, []).append(gm.group_name)
    rows = []
    for d in getattr(store, "directory_accounts", None) or ():
        mine = sorted(groups.get(d.account_id, ()))
        role = str(cfg.get(LDAP_ROLE_PREFIX + str(d.username or "")) or "")
        rows.append({
            "account_id": d.account_id, "username": d.username or "", "status": d.status or "active",
            "groups": mine, "mori_role": role,
            "is_privileged": bool(d.is_privileged) or role == "admin"
            or any(str(g).strip().lower().endswith("-admins") for g in mine),
        })
    return rows


def account_governance(store: Any, host_accounts: Mapping[str, list[dict[str, Any]]],
                       approvals: Mapping[str, Mapping[str, Any]], settings: Mapping[str, Any] | None,
                       now: datetime) -> dict[str, Any]:
    """서버·PC 로컬 계정 대사(계정 탭 · 계정/권한 리포트 · 월간 리포트 공용) — account_recon.reconcile 한 번.

    승인 완료(approved)만 이상 검출 기준선에 넣는다. 대기(pending) 요청은 억제하지 않는다.
    """
    approved = [a for a in (approvals or {}).values() if a.get("status", "approved") == "approved"]
    return reconcile(dict(host_accounts or {}), directory_rows(store, settings), approved,
                     now=now, dormant_days=dormant_days(settings))


def unlinked_account_hosts(host_accounts: Mapping[str, Any], known: set[str] | None, cap: int = 3) -> dict[str, Any]:
    """계정은 수집됐지만 자산명과 이름이 맞지 않는 호스트(계정 탭의 "자산 미연결"과 같은 판정) — 호스트 상세의 빈 안내용(N8).

    known = payloads.asset_name_keys(소문자 자산명). None(자산 조회 실패)이면 미연결이라고 단정하지 않는다(빈 목록).
    unlinked_hosts 는 앞 cap 개만, 전체 수는 unlinked_total — 화면은 세지 않고 이 값만 쓴다.
    """
    keys = sorted(str(k).strip() for k in (host_accounts or {}) if str(k).strip())
    unlinked = [] if known is None else [k for k in keys if k.lower() not in known]
    return {"inventory_hosts": len(keys), "unlinked_hosts": unlinked[:cap], "unlinked_total": len(unlinked)}


# ── 수집 소스 ────────────────────────────────────────────────────────────────────────────────────
def hosts_by_source(store: Any) -> dict[str, set[str]]:
    """소스 → 그 소스 alias 가 있는 등록 호스트의 host_id 집합(고아 alias 제외). 소스·대사 공용."""
    known = {h.host_id for h in store.hosts}
    out: dict[str, set[str]] = {}
    for alias in store.host_aliases:
        if alias.host_id in known:
            out.setdefault(alias.source, set()).add(alias.host_id)
    return out


def source_rows(store: Any, now: datetime | None = None) -> list[dict[str, Any]]:
    """소스별 수집 상태 행 — 기본 5소스 ∪ alias 소스 ∪ 동기화 이력이 있는 소스.

    status: 동기화 이력이 있으면 그 상태, 없는데 호스트가 있으면 "unknown", 둘 다 없으면 "inactive"(미설정).
    reporting(보고 중) = status 가 inactive 가 아님 — 카드 숫자·목록·진단 표가 이 한 필드를 본다.
    host_count 는 같은 호스트명을 1대로 센다(같은 호스트가 host_id 를 둘 가질 수 있다).
    """
    now = now or datetime.now(tz=timezone.utc)
    names = {h.host_id: h.hostname.lower() for h in store.hosts}
    by_source = hosts_by_source(store)
    sync_map = {item.source: item for item in store.source_syncs}
    ordered = list(dict.fromkeys([*_DEFAULT_SOURCES, *by_source, *sync_map]))
    rows: list[dict[str, Any]] = []
    for source in ordered:
        hostnames = {names[h] for h in by_source.get(source, ())}
        sync = sync_map.get(source)
        threshold = stale_threshold(source)
        lag = int((now - sync.last_success_at).total_seconds()) if sync and sync.last_success_at else None
        if sync is None or threshold is None:
            is_stale = False   # 미설정(B13) · 기준이 없는 소스
        elif lag is not None:
            is_stale = lag > threshold
        else:
            is_stale = True    # 기록은 있는데 성공이 한 번도 없음
        status = sync.status if sync else ("unknown" if hostnames else "inactive")
        rows.append({
            "source": source,
            "host_count": len(hostnames),
            "scan_artifacts": sum(1 for h in hostnames if is_scan_artifact(h)),
            "status": status,
            "reporting": status != "inactive",
            "is_stale": is_stale,
            "needs_attention": is_stale or any(w in str(status).lower() for w in ("error", "fail")),
            "stale_threshold_seconds": threshold,
            "lag_seconds": lag,
            "last_sync_at": iso_z(sync.last_sync_at) if sync else None,
            "last_success_at": iso_z(sync.last_success_at) if sync else None,
            "last_error_at": iso_z(sync.last_error_at) if sync else None,
            "last_error_message": getattr(sync, "last_error_message", None) if sync else None,   # B22
            "message": sync.message if sync else None,
            "records_collected": sync.records_collected if sync else 0,
            "envelopes_normalized": sync.envelopes_normalized if sync else 0,
            "entities_saved": sync.entities_saved if sync else 0,
        })
    return rows


def reporting_sources(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """"보고 중인 소스" — DEFINITIONS["sources_reporting"]."""
    return [r for r in rows if r["status"] != "inactive" or r["host_count"] > 0]


def healthy_sources(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """"정상 수집기" — DEFINITIONS["sources_healthy"]. 보고 중인 소스의 부분집합."""
    return [r for r in reporting_sources(rows) if r["status"] in ("success", "running") and not r.get("is_stale")]


@dataclass(frozen=True)
class SourceMetrics:
    rows: list[dict[str, Any]]
    reporting: list[dict[str, Any]]
    healthy: list[dict[str, Any]]
    unhealthy: int
    ingested: dict[str, Any]   # {alerts, vulnerabilities, query_results, observations, total, alert_window_days}


# ── 호스트 ───────────────────────────────────────────────────────────────────────────────────────
_CANONICAL_PREFIXES = ("server-", "pc-", "neutral-")
HOST_KINDS = ("pc", "server", "other")


AVAILABILITY_SOURCES = frozenset({"zabbix", "fleet"})   # 호스트 online/offline 을 실제로 보고하는 수집기


def effective_host_status(store: Any, rows: list[dict[str, Any]] | None = None,
                          now: datetime | None = None) -> dict[str, str]:
    """host_id → 화면에 쓰는 상태. 수집기가 준 status 그대로이되, 온라인인데 그 호스트의 **가용성 소스**
    (AVAILABILITY_SOURCES 중 동기화 이력이 있는 것)가 모두 오래됐으면 "stale" — 지금도 온라인인지 모른다(I14).
    취약점·계정 소스(Trivy 등)가 최근이라고 가용성이 최신인 것은 아니다. 가용성 소스가 없는 호스트만
    연결된 소스 전체로 판단한다."""
    rows = rows if rows is not None else source_rows(store, now)
    tracked = {r["source"] for r in rows if r["last_sync_at"] is not None}
    stale = {r["source"] for r in rows if r["is_stale"]}
    sources: dict[str, set[str]] = {}
    for src, ids in hosts_by_source(store).items():
        if src in tracked:
            for hid in ids:
                sources.setdefault(hid, set()).add(src)
    out: dict[str, str] = {}
    for h in store.hosts:
        mine = sources.get(h.host_id)
        basis = (mine & AVAILABILITY_SOURCES) or mine if mine else None
        out[h.host_id] = "stale" if (h.status == "online" and basis and basis <= stale) else h.status
    return out


def canonical_hosts(store: Any) -> list[Any]:
    """같은 호스트명(대소문자 무시)은 1대로 — last_seen_at 이 가장 최근인 행, 같으면 접두(server-/pc-) host_id."""
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    best: dict[str, Any] = {}
    for h in store.hosts:
        key = h.hostname.lower()
        cur = best.get(key)
        if cur is None:
            best[key] = h
            continue
        ts, cur_ts = h.last_seen_at or epoch, cur.last_seen_at or epoch
        if ts > cur_ts or (ts == cur_ts and h.host_id.startswith(_CANONICAL_PREFIXES)):
            best[key] = h
    return list(best.values())


def host_kind(host_id: str, by_source: Mapping[str, set[str]]) -> str:
    """호스트 1대는 한 종류에만: Zabbix 가 보고하면 서버, 아니면 Fleet 이 보고하면 PC, 둘 다 아니면 host_id 접두."""
    if host_id in by_source.get("zabbix", ()):
        return "server"
    if host_id in by_source.get("fleet", ()):
        return "pc"
    if host_id.startswith("server-"):
        return "server"
    return "pc" if host_id.startswith("pc-") else "other"


def hosts_without_owner(store: Any, owners: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """담당자가 없는 수집 자산(스캔 대상 이미지 제외) 호스트명 — 등록 자산이 아니라 수집된 전체 기준(B8)."""
    out = set()
    for h in store.hosts:
        name = str(h.hostname or h.host_id or "")
        if not name or is_scan_artifact(name):
            continue
        if not str((owners.get(name) or {}).get("owner") or "").strip():
            out.add(name)
    return sorted(out)


def _status_counts(statuses: Iterable[str]) -> dict[str, int]:
    c = {"total": 0, "online": 0, "offline": 0, "unknown": 0, "stale": 0}
    for s in statuses:
        c["total"] += 1
        if s in ("online", "offline"):
            c[s] += 1
        else:
            c["unknown"] += 1          # 알 수 없음 ⊇ 오래된 데이터 — online + offline + unknown = total
            c["stale"] += s == "stale"
    return c


@dataclass(frozen=True)
class HostMetrics:
    canonical: list[Any]                 # 호스트명 dedup 된 Host 목록 — 모든 호스트 수의 모집단
    status_of: dict[str, str]            # host_id → effective_host_status (dedup 안 된 전체)
    kind_of: dict[str, str]              # canonical host_id → pc | server | other
    sources_of: dict[str, list[str]]     # host_id → 그 호스트를 보고하는 소스(정렬)
    counts: dict[str, int]               # {total, online, offline, unknown, stale}
    by_kind: dict[str, dict[str, int]]   # kind → 같은 모양
    without_owner: list[str]
    assets_total: int                    # 스캔 대상 이미지를 뺀 수집 자산 수

    def of_kind(self, kind: str) -> list[Any]:
        return [h for h in self.canonical if self.kind_of[h.host_id] == kind]


# ── 자산 대사 ────────────────────────────────────────────────────────────────────────────────────
HOST_LINK_PREFIX = "hostlink:"   # settings 키 — ``hostlink:<계정 수집 호스트 키(소문자)>`` = 자산 호스트명


def host_links(settings: Mapping[str, Any] | None) -> dict[str, str]:
    """관리자가 지정한 "계정 수집 호스트 = 자산" 연결 — {수집 호스트 키(소문자): 자산 호스트명}.

    계정 수집 스크립트는 그 서버의 ``hostname`` 을 보낸다(예: ``ubuntu``). 자산 이름(Zabbix 표시 이름 등)과 다르면
    이름만으로는 이어지지 않는다 — 수집 쪽을 고칠 수 없을 때 운영자가 직접 잇는다(빈 값 = 연결 해제).
    """
    return {k[len(HOST_LINK_PREFIX):].strip().lower(): str(v).strip()
            for k, v in (settings or {}).items()
            if str(k).startswith(HOST_LINK_PREFIX) and str(v or "").strip() and k[len(HOST_LINK_PREFIX):].strip()}


def asset_name_keys(store: Any, settings: Mapping[str, Any] | None = None) -> set[str]:
    """자산을 가리키는 이름들(호스트명·host_id·소스 별칭, 소문자) — 계정 수집 호스트↔자산 대사용(B16).

    ``settings`` 를 주면 관리자가 자산에 연결한 수집 호스트 키(host_links)도 넣는다 — 연결한 자산이 실제로 있을 때만.
    """
    keys = {str(h.hostname).strip().lower() for h in store.hosts if h.hostname}
    keys |= {str(h.host_id).strip().lower() for h in store.hosts}
    all_ids = {h.host_id for h in store.hosts}
    keys |= {str(a.alias_value).strip().lower() for a in store.host_aliases if a.host_id in all_ids and a.alias_value}
    keys |= {key for key, target in host_links(settings).items() if target.lower() in keys}
    return keys


def asset_hostname(store: Any, name: Any) -> str | None:
    """자산을 가리키는 이름(호스트명 · host_id · 소스 별칭, 대소문자 무시) → 그 자산의 호스트명. 없으면 None."""
    key = str(name or "").strip().lower()
    if not key:
        return None
    by_id = {h.host_id: h.hostname for h in store.hosts}
    for h in store.hosts:
        if str(h.hostname or "").strip().lower() == key or str(h.host_id).strip().lower() == key:
            return h.hostname
    for a in store.host_aliases:
        if a.host_id in by_id and str(a.alias_value or "").strip().lower() == key:
            return by_id[a.host_id]
    return None


def access_record_coverage_sets(server_ids: set[str], log_source_ids: set[str]) -> tuple[set[str], set[str]]:
    """(접속기록 소스가 붙은 서버, 안 붙은 서버) — 접속기록 커버리지 대사의 순수 로직.

    raw 로그를 들지 않고 자산 인벤토리 × 로그 소스만으로 '어느 서버가 접속기록을 안 남기나'를
    가려낸다(안전조치 제8조 / ISMS-P 2.9.4).
    """
    s = set(server_ids)
    ls = set(log_source_ids)
    return s & ls, s - ls


@dataclass(frozen=True)
class ReconciliationMetrics:
    """자산 대사 — 호스트 1대 = 같은 호스트명 1대(HostMetrics 와 같은 모집단). 집합의 원소는 대표 host_id."""
    canonical_of: dict[str, str]   # host_id → 같은 호스트명의 대표 host_id
    by_source: dict[str, set[str]]
    all_host_ids: set[str]
    covered: set[str]              # 소스가 하나라도 붙은 host_id
    no_source: set[str]            # 어떤 소스에도 매핑 안 된 host_id
    account_unmapped: list[str]    # 자산과 이름이 안 맞는 계정 수집 호스트 키
    server_ids: set[str]
    access_covered: set[str]
    access_uncovered: set[str]     # 접속기록 소스(Wazuh·Loki·호스트 로그)가 없는 서버

    @property
    def unmapped_assets(self) -> int:
        return len(self.no_source) + len(self.account_unmapped)


# ── 증적 ─────────────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class EvidenceMetrics:
    records: list[dict[str, Any]]                    # 참고 기록을 뺀 증적 기록
    reference_total: int
    by_control: dict[str, list[dict[str, Any]]]      # 통제 id 가 있는 증적 기록
    hash_mismatches: list[str]                       # 저장된 content_hash ≠ 다시 계산한 값인 기록 id(참고 기록 포함)

    @property
    def controls_with_records(self) -> int:
        return len(self.by_control)

    def integrity(self) -> dict[str, Any]:
        return {"records": len(self.records), "reference_records": self.reference_total,
                "records_with_control": sum(len(v) for v in self.by_control.values()),
                "controls_with_records": self.controls_with_records, "hash_mismatches": self.hash_mismatches}


# ── PDCA ─────────────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class PdcaMetrics:
    total_checks: int
    status_counts: dict[str, int]
    pass_rate: float | None          # DEFINITIONS["pass_rate_checked"] — 점검한 항목이 없으면 None(0% 가 아니다)
    readiness_pct: int | None        # 점검이 없으면 None(0% 가 아니다)
    weakness_pct: int | None
    status_pct: dict[str, float]
    pending: list[dict[str, Any]]    # 전체(잘리지 않은) 미조치 행 — 기한 초과 우선
    pending_sources: dict[str, int]
    phases: dict[str, int]           # plan / do / check / act

    @property
    def pending_count(self) -> int:
        return len(self.pending)

    @property
    def overdue_count(self) -> int:
        return sum(1 for p in self.pending if p["overdue"])


@dataclass(frozen=True)
class GapMetrics:
    gaps: dict[str, int]             # GAP_TILES 8종
    total: int                       # in_total 6종의 합
    untriaged_alerts_all: int        # 최근 7일 + 열린 문제 중 미확인(pending) 전체 — 타일 부제
    pending_total: int               # 심사 준비 "미조치 합계"

    @property
    def tiles(self) -> list[dict[str, Any]]:
        return [{"key": k, "count": self.gaps[k], "in_total": in_total} for k, in_total in GAP_TILES]


def _parse_dt(raw: Any) -> datetime | None:
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def category_rows(catalog: Mapping[str, Any], checks: Iterable[Any]) -> list[dict[str, Any]]:
    """카탈로그 통제를 유니버스로 섹션별 통제 수 — 통제 1개 = 대표 상태 1건(실패 > 경고 > 통과 > 미적용 > 미점검)."""
    statuses: dict[str, list[str]] = {}
    for c in checks:
        statuses.setdefault(c.control_id, []).append(c.status)

    def _agg(sts: list[str]) -> str:
        return next((s for s in ("fail", "warning", "pass", "not_applicable") if s in sts), "not_checked")

    by_cat: dict[str, dict[str, int]] = {}
    fw: dict[str, str] = {}
    dom: dict[str, str] = {}
    for cc in catalog.get("controls", []):
        cid = str(cc.get("id", ""))
        sec = cc.get("section") or cc.get("domain") or (cid.rsplit(".", 1)[0] if "." in cid else cid)
        fw.setdefault(sec, cc.get("framework", ""))
        dom.setdefault(sec, cc.get("domain") or sec)
        bucket = by_cat.setdefault(sec, {**dict.fromkeys(_CHECK_STATUSES, 0), "total": 0})
        bucket[_agg(statuses.get(cid, []))] += 1
        bucket["total"] += 1

    def _key(cat: str) -> tuple[int, list[tuple[int, Any]]]:
        # 프레임워크(ISMS-P 먼저) → 섹션 번호 자연 정렬 ("2.5"가 "2.10"보다 앞)
        head = cat.split(" ", 1)[0]
        return (0 if fw.get(cat, "") == "isms-p" else 1,
                [(0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"[.\-]", head)])

    return [{"category": cat, "framework": fw.get(cat, ""), "domain": dom.get(cat, cat), **by_cat[cat]}
            for cat in sorted(by_cat, key=_key)]


# ── 스냅샷 ───────────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class MetricSnapshot:
    """요청 하나의 지표 스냅샷. 입력은 필드, 지표는 도메인 속성(처음 읽을 때 한 번 계산)."""

    store: Any
    now: datetime
    vuln_actions: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    alert_triage: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    asset_owners: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    control_evidence: Mapping[str, dict[str, Any]] = field(default_factory=dict)
    account_hosts: tuple[str, ...] = ()
    host_accounts: Mapping[str, list[dict[str, Any]]] = field(default_factory=dict)       # host_key → 로컬 계정 목록
    account_approvals: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)      # 승인 대장
    catalog: Mapping[str, Any] | Callable[[], Mapping[str, Any]] | None = None
    settings: Mapping[str, Any] = field(default_factory=dict)
    alert_window_days: int | None = None   # 경보를 DB 에서 창으로 잘라 불러왔으면 그 일수
    host_plans: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)      # host_id → 호스트 단위 조치 계획
    risk_register: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)   # vuln_id → 저장된 위험 평가
    risk_doa: int = 4                                                              # 위험 수용 기준(DoA) 점수
    scan_events: Iterable[Mapping[str, Any]] | Callable[[], Iterable[Mapping[str, Any]]] | None = None

    @property
    def today(self) -> date:
        return self.now.astimezone(timezone.utc).date()

    @cached_property
    def _hostnames(self) -> dict[str, str]:
        return {h.host_id: h.hostname for h in self.store.hosts}

    @cached_property
    def sources(self) -> SourceMetrics:
        rows = source_rows(self.store, self.now)
        s = self.store
        ingested = {"alerts": len(s.alerts), "vulnerabilities": len(s.vulnerabilities),
                    "query_results": len(s.query_results), "observations": len(s.observations)}
        ingested["total"] = sum(ingested.values())
        ingested["alert_window_days"] = self.alert_window_days
        return SourceMetrics(rows=rows, reporting=reporting_sources(rows), healthy=healthy_sources(rows),
                             unhealthy=sum(1 for r in rows if r["needs_attention"]), ingested=ingested)

    @cached_property
    def hosts(self) -> HostMetrics:
        status_of = effective_host_status(self.store, self.sources.rows)
        canonical = canonical_hosts(self.store)
        by_source = hosts_by_source(self.store)
        kind_of = {h.host_id: host_kind(h.host_id, by_source) for h in canonical}
        sources_of: dict[str, list[str]] = {}
        for src in sorted(by_source):
            for hid in by_source[src]:
                sources_of.setdefault(hid, []).append(src)
        return HostMetrics(
            canonical=canonical, status_of=status_of, kind_of=kind_of, sources_of=sources_of,
            counts=_status_counts(status_of[h.host_id] for h in canonical),
            by_kind={k: _status_counts(status_of[h.host_id] for h in canonical if kind_of[h.host_id] == k)
                     for k in HOST_KINDS},
            without_owner=hosts_without_owner(self.store, self.asset_owners),
            assets_total=sum(1 for h in canonical if not is_scan_artifact(str(h.hostname or ""))),
        )

    @cached_property
    def is_empty(self) -> bool:
        """첫 방문(아무것도 수집 안 됨) — 보고 중인 소스 0 · 호스트 0 · 불러온 레코드 0."""
        return not self.sources.reporting and not self.store.hosts and not self.sources.ingested["total"]

    @cached_property
    def reconciliation(self) -> ReconciliationMetrics:
        store, hm = self.store, self.hosts
        rep_of = {h.hostname.lower(): h.host_id for h in hm.canonical}
        canon = {h.host_id: rep_of[h.hostname.lower()] for h in store.hosts}
        # 같은 호스트명의 host_id 들은 대표 하나로 모은다 — 옛 host_id 에만 소스가 없다고 미매핑으로 세지 않는다(D-18)
        by_source = {src: {canon[h] for h in ids} for src, ids in hosts_by_source(store).items()}
        all_ids = set(canon.values())
        covered = set().union(*by_source.values()) if by_source else set()
        known = asset_name_keys(store, self.settings)   # 관리자가 자산에 연결한 수집 호스트는 미매핑이 아니다
        # 접속기록 소스 커버리지 — 서버(자산 화면의 서버와 같은 분류) 중 접속기록 로그 소스가 안 붙은 서버(안전조치 제8조 / ISMS-P 2.9.4)
        servers = {h.host_id for h in hm.of_kind("server")}
        logged = by_source.get("wazuh", set()) | by_source.get("loki", set()) | by_source.get("host_log", set())
        access_covered, access_uncovered = access_record_coverage_sets(servers, logged)
        return ReconciliationMetrics(
            canonical_of=canon, by_source=by_source, all_host_ids=all_ids, covered=covered, no_source=all_ids - covered,
            account_unmapped=sorted({str(h) for h in self.account_hosts if str(h).strip().lower() not in known}),
            server_ids=servers, access_covered=access_covered, access_uncovered=access_uncovered,
        )

    @cached_property
    def evidence(self) -> EvidenceMetrics:
        records: list[dict[str, Any]] = []
        by_control: dict[str, list[dict[str, Any]]] = {}
        reference = 0
        mismatches: list[str] = []
        for rid, rec in (self.control_evidence or {}).items():
            if rec.get("content_hash") != content_hash(rec):
                mismatches.append(str(rec.get("id") or rid))
            if not counts_as_evidence(rec):
                reference += 1
                continue
            records.append(rec)
            cid = str(rec.get("control_id") or "")
            if cid:
                by_control.setdefault(cid, []).append(rec)
        return EvidenceMetrics(records=records, reference_total=reference, by_control=by_control,
                               hash_mismatches=sorted(mismatches))

    @cached_property
    def vulns(self) -> VulnMetrics:
        today, names = self.today, self._hostnames
        zero = {**dict.fromkeys(_SEVERITIES, 0), "total": 0}
        by_source: dict[str, dict[str, int]] = {"all": dict(zero)}
        by_host: dict[str, dict[str, int]] = {}
        action_of: dict[str, Mapping[str, Any]] = {}
        state_of: dict[str, str] = {}
        host_level: set[str] = set()
        rem = {"total": 0, "critical": 0, "high": 0, **dict.fromkeys(REMEDIATION_STATES, 0)}
        expiring, soon = 0, today + timedelta(days=7)
        fi = self.findings
        open_ = fi.open   # 건마다 대표 행 하나 — 설치 위치·재스캔으로 늘어난 행은 한 건으로 센다
        stored_of: dict[str, Mapping[str, Any]] = {}
        for v in open_:
            name = names.get(v.host_id, v.host_id)
            for bucket in (by_source["all"], by_source.setdefault(v.source, dict(zero))):
                bucket[v.severity] = bucket.get(v.severity, 0) + 1
                bucket["total"] += 1
            hb = by_host.setdefault(str(name).lower(), {"total": 0, "critical": 0, "high": 0})
            hb["total"] += 1
            if v.severity in ("critical", "high"):
                hb[v.severity] += 1
            # 조치 기록은 그 건의 어느 행에 적혔든 이어받는다(행 id 가 재스캔으로 바뀌어도 계획·예외가 남는다)
            stored_of[v.vuln_id] = fi.stored(v.vuln_id, self.vuln_actions) or {}
            action, from_host = effective_action(stored_of[v.vuln_id], self.host_plans.get(v.host_id),
                                                 self.asset_owners.get(name))
            state = remediation_state(action, today)
            action_of[v.vuln_id], state_of[v.vuln_id] = action, state
            if from_host:
                host_level.add(v.vuln_id)
            if state == "exception" and day_of(action.get("exception_until")) <= soon:   # type: ignore[operator]
                expiring += 1
            if v.source == "trivy" and v.severity in ("critical", "high"):
                rem["total"] += 1
                rem[v.severity] += 1
                rem[state] += 1
        return VulnMetrics(open=open_, by_source=by_source, by_host=by_host, action_of=action_of,
                           host_level=frozenset(host_level), state_of=state_of, remediation_counts=rem,
                           exceptions_expiring=expiring, stored_of=stored_of, locations_of=fi.locations,
                           rows_open=fi.rows_open)

    @cached_property
    def findings(self) -> FindingIndex:
        """취약점 건 · 구간 색인(services/vuln_findings) — 열린 수 · 신규 · 해결 · 조치 이어받기가 모두 이것 하나를 본다."""
        return build_finding_index(self.store.vulnerabilities, self._hostnames)

    def stored_action(self, vuln_id: str) -> Mapping[str, Any] | None:
        """그 건에 저장된 조치 기록(계획 · 예외) — 같은 건의 다른 행에 적힌 것도 이어받는다. 없으면 None."""
        return self.findings.stored(vuln_id, self.vuln_actions)

    def stored_risk(self, vuln_id: str) -> Mapping[str, Any] | None:
        """그 건에 저장된 위험평가 — 같은 건의 다른 행에 적힌 것도 이어받는다. 없으면 None."""
        return self.findings.stored(vuln_id, self.risk_register)

    @cached_property
    def vuln_identity_churn(self) -> dict[str, Any]:
        """Trivy 식별 흔들림 신호(최근 VULN_PERIOD_DAYS 일) — FindingIndex.churn. 진단 표 · 불변식 I16 이 본다."""
        return self.findings.churn("trivy", self.now - timedelta(days=VULN_PERIOD_DAYS))

    @cached_property
    def risk_stored(self) -> dict[str, Mapping[str, Any]]:
        """열린 건의 대표 vuln_id → 저장된 위험평가(있는 것만)."""
        out: dict[str, Mapping[str, Any]] = {}
        for v in self.findings.open:
            rec = self.stored_risk(v.vuln_id)
            if rec is not None:
                out[v.vuln_id] = rec
        return out

    @cached_property
    def vuln_period(self) -> dict[str, Any]:
        """최근 VULN_PERIOD_DAYS 일의 신규·해결 취약점(모든 소스) — DEFINITIONS["vulns_new_in_period" / "vulns_resolved_in_period"].

        행이 아니라 **구간**(한 건이 끊기지 않고 열려 있던 기간)을 센다 — 신규 = 구간의 시작이 기간 안, 해결 = 구간의 끝이
        기간 안. 재스캔이 옛 행을 닫고 같은 건을 새 행으로 다시 연 것은 구간이 이어진 것이라 신규도 해결도 아니다
        (표시 여부와 무관 — 예전엔 duplicate_superseded 로 표시된 행만 뺐다). new · resolved 의 원소는 구간의 대표 행 사본
        (detected_at = 구간 시작, resolved_at = 구간 끝).
        """
        since = self.now - timedelta(days=VULN_PERIOD_DAYS)
        fi = self.findings
        return {
            "days": VULN_PERIOD_DAYS, "since": since,
            "new": [e.as_row() for e in fi.episodes if e.start >= since],
            "resolved": [e.as_row() for e in fi.episodes if e.end is not None and e.end >= since],
            # 닫혔지만 해결로 세지 않은 행 — 같은 건이 이어졌거나 한 구간이 끝날 때 함께 닫힌 나머지 행
            "duplicates_excluded": fi.superseded_rows,
        }

    @cached_property
    def directory(self) -> list[dict[str, Any]]:
        """디렉터리(LDAP/AD) 계정 행(특권 판정 포함) — directory_rows."""
        return directory_rows(self.store, self.settings)

    @cached_property
    def accounts(self) -> dict[str, Any]:
        """서버·PC 로컬 계정 대사 — 계정 탭(/accounts/overview)과 같은 계산(account_governance)."""
        return account_governance(self.store, self.host_accounts, self.account_approvals, self.settings, self.now)

    def triage_view(self, days: int = 7) -> dict[str, Any]:
        return triage_view(self.store, self.alert_triage, self.now, days)

    @cached_property
    def alerts(self) -> AlertMetrics:
        now, names = self.now, self._hostnames
        since_24h, since_12h = now - timedelta(hours=24), now - timedelta(hours=12)
        view = self.triage_view(7)
        week_ago = now - timedelta(days=7)
        high_24h: list[Any] = []
        by_host: dict[str, dict[str, int]] = {}
        for a in self.store.alerts:
            if getattr(a, "source", "") == "code_review" or _aware(a.observed_at) < since_24h:
                continue
            if a.severity in ("high", "critical"):
                high_24h.append(a)
            if a.host_id:
                hb = by_host.setdefault(str(names.get(a.host_id, a.host_id)).lower(), {"total": 0, "critical": 0, "high": 0})
                hb["total"] += 1
                if a.severity in ("critical", "high"):
                    hb[a.severity] += 1
        recent = [a for a in view["alerts"] if _aware(a.observed_at) >= week_ago or is_open_problem(a)]
        bucket = view["bucket_of"]
        high = [a for a in recent if a.severity in ("critical", "high")]
        return AlertMetrics(
            high_24h=high_24h, high_12h=[a for a in high_24h if _aware(a.observed_at) >= since_12h], triage=view,
            untriaged_high_7d=[a for a in high if bucket[a.alert_id] == "pending"],
            untriaged_7d=sum(1 for a in recent if bucket[a.alert_id] == "pending"),
            reviewing_high_7d=sum(1 for a in high if bucket[a.alert_id] == "reviewing"),
            by_host_24h=by_host,
        )

    @cached_property
    def code_review_pending(self) -> list[Any]:
        """DEFINITIONS["code_review_pending"] — 레포별 최신 스캔의 높음 이상 · 조치 완료/대체가 아닌 결함."""
        cr = [a for a in self.store.alerts if getattr(a, "source", "") == "code_review"]
        if not cr:
            return []
        events = self.scan_events() if callable(self.scan_events) else (self.scan_events or ())
        return [a for a in latest_code_review_findings(cr, events)
                if a.severity in ("critical", "high")
                and triage_bucket(self.alert_triage.get(a.alert_id)) not in ("resolved", SUPERSEDED)]

    @cached_property
    def risk(self) -> RiskMetrics:
        """위험 평가 데이터 — admin·security 전용. 응답에 싣는 쪽(ctx.host_risk · risk-summary)이 역할을 확인한다."""
        names, vm = self._hostnames, self.vulns
        items: list[dict[str, Any]] = []
        stored = self.risk_stored   # 저장된 평가는 그 건의 어느 행에 적혔든 이어받는다
        for v in vm.open:
            hostname = names.get(v.host_id, v.host_id)
            r = vuln_risk(v, hostname, asset_owners=self.asset_owners, vuln_actions=vm.action_of,
                          risk_register=stored)
            impact, likelihood, score = int(r["impact"]), int(r["likelihood"]), int(r["score"])
            items.append({
                "vuln_id": v.vuln_id, "cve": getattr(v, "cve", None) or v.vuln_id, "hostname": hostname,
                "source": getattr(v, "source", ""), "severity": getattr(v, "severity", "info"),
                # 어느 패키지의 취약점인지 — 같은 CVE 가 패키지마다 한 줄이라 이것이 없으면 중복처럼 보인다
                "package_name": v.package_name or "", "installed_version": v.installed_version or "",
                "fixed_version": v.fixed_version or "", "locations": vm.locations(v.vuln_id),
                "impact": impact, "likelihood": likelihood, "score": score, "level": r["level"],
                "treatment": r["treatment"], "assessed": r["assessed"],
                # DoA 자동 수용: 점수 ≤ DoA 이고 '조치(mitigate)'로 명시되지 않은 항목
                "doa_accept": score <= self.risk_doa and r["treatment"] != "mitigate",
            })
        items.sort(key=lambda x: (-x["score"], x["cve"], x["hostname"], x["package_name"]))
        host: dict[str, dict[str, Any]] = {}
        for it in items:   # 점수 내림차순이라 처음 만난 행이 그 호스트의 최댓값
            host.setdefault(it["hostname"], {"score": it["score"], "level": it["level"]})
        return RiskMetrics(items=items, host=host, doa=self.risk_doa)

    @cached_property
    def pdca(self) -> PdcaMetrics:
        store, now = self.store, self.now
        checks = store.control_checks
        counts = dict.fromkeys(_CHECK_STATUSES, 0)
        for c in checks:
            counts[c.status] = counts.get(c.status, 0) + 1
        total = len(checks)
        checked = total - counts["not_checked"] - counts["not_applicable"]

        pending: list[dict[str, Any]] = []
        for c in checks:
            if c.status in {"fail", "warning"}:
                pending.append({
                    "check_id": c.check_id, "control_id": c.control_id, "entity_type": c.entity_type,
                    "entity_id": c.entity_id, "status": c.status, "checked_at": iso_z(c.checked_at),
                    "owner": c.owner or "", "note": c.note or "",
                    "remediation_due_at": iso_z(c.remediation_due_at) if c.remediation_due_at else None,
                    "overdue": c.remediation_due_at is not None and c.remediation_due_at < now and c.resolved_at is None,
                    "source": "control_check",
                })

        # Trivy critical/high 취약점 — 유효한 예외(호스트 단위 포함)는 수용된 것으로 보고 뺀다. 상태는 remediation_state 하나
        hostnames, vm = self._hostnames, self.vulns
        for v in vm.open:
            if v.source != "trivy" or v.severity not in {"critical", "high"}:
                continue
            state = vm.state_of[v.vuln_id]
            if state == "exception":
                continue
            action = vm.action_of[v.vuln_id]
            due = _parse_dt(action.get("plan_target_date"))
            pending.append({
                "check_id": v.vuln_id, "control_id": "A.8.8", "entity_type": "host",
                "entity_id": hostnames.get(v.host_id, v.host_id),
                "status": "fail" if v.severity == "critical" else "warning",
                "checked_at": iso_z(v.detected_at) if v.detected_at else None,
                "owner": str(action.get("plan_updated_by", "") or ""),
                "note": f"{v.cve or v.vuln_id} ({v.severity})" + (f" · {v.package_name}" if v.package_name else ""),
                "remediation_due_at": iso_z(due) if due else None,
                "remediation_state": state,
                "overdue": state in ("overdue", "exception_expired"),   # 계획 기한이 지났거나 예외가 만료됨
                "source": "trivy",
            })

        # 높음 이상 경보 — 운영 경보는 최근 7일 + 원천에서 열린 문제의 미확인만(검토 중은 분류 화면에서), 코드 리뷰(정적 결함)는
        # 레포별 최신 스캔에 있는 건을 시간 창 없이(B6 · N2 · I9)
        def _alert_row(a: Any, is_cr: bool) -> dict[str, Any]:
            triage = self.alert_triage.get(a.alert_id, {})
            repo, scan_time = scan_of(a) if is_cr else ("", "")
            return {
                **({"repo": repo, "scan_time": to_z(scan_time)} if is_cr else {}),   # 어느 스캔의 결함인지(I9)
                "check_id": a.alert_id, "control_id": "2.8.1" if is_cr else "A.5.24",
                "entity_type": "application" if is_cr else "host",
                "entity_id": hostnames.get(a.host_id or "", a.host_id or "-"),
                "status": "fail" if a.severity == "critical" else "warning",
                "checked_at": iso_z(a.observed_at), "owner": str(triage.get("analyst", "") or ""),
                "note": f"[{a.source}] {a.message}", "remediation_due_at": None, "overdue": False,
                "source": "code_review" if is_cr else "alert",
            }

        pending += [_alert_row(a, False) for a in self.alerts.untriaged_high_7d]
        pending += [_alert_row(a, True) for a in self.code_review_pending]

        pending.sort(key=lambda x: (0 if x["overdue"] else 1, x.get("remediation_due_at") or "9999"))
        sources = {k: sum(1 for p in pending if p["source"] == k)
                   for k in ("control_check", "trivy", "alert", "code_review")}
        return PdcaMetrics(
            total_checks=total, status_counts=counts,
            pass_rate=round(counts["pass"] / checked * 100, 1) if checked > 0 else None,
            readiness_pct=pct_int(counts["pass"], total),
            weakness_pct=pct_int(counts["fail"] + counts["warning"], total),
            status_pct={s: (round(counts[s] / total * 100, 1) if total else 0.0) for s in _CHECK_STATUSES},
            pending=pending, pending_sources=sources,
            phases={"plan": counts["not_checked"], "do": len(pending), "check": checked, "act": counts["pass"]},
        )

    @cached_property
    def categories(self) -> list[dict[str, Any]]:
        """심사 준비 카테고리 표 — 통제 트리와 같은(병합) 카탈로그를 유니버스로."""
        cat = self.catalog() if callable(self.catalog) else self.catalog
        if cat is None:
            from mori_soc.services.control_catalog import load_catalog
            cat = load_catalog()
        return category_rows(cat, self.store.control_checks)

    @cached_property
    def gaps(self) -> GapMetrics:
        pdca, rec = self.pdca, self.reconciliation
        gaps = {
            "vuln_pending": pdca.pending_sources["trivy"],
            "exceptions_expiring": self.vulns.exceptions_expiring,
            "untriaged_alerts": pdca.pending_sources["alert"],
            "code_review_pending": pdca.pending_sources["code_review"],
            "overdue": pdca.overdue_count,
            "control_pending": pdca.pending_sources["control_check"],
            "unmapped_assets": rec.unmapped_assets,
            "access_uncovered": len(rec.access_uncovered),
        }
        untriaged_all = self.alerts.untriaged_7d   # 분류 화면의 "미확인"과 같은 수(B9 · I4)
        return GapMetrics(gaps=gaps, total=sum(gaps[k] for k, in_total in GAP_TILES if in_total),
                          untriaged_alerts_all=untriaged_all, pending_total=pdca.pending_count)

    @cached_property
    def readiness_steps(self) -> list[dict[str, Any]]:
        """심사 준비 5단계 — DEFINITIONS["readiness_steps"]."""
        pdca, gap_total = self.pdca, self.gaps.total
        weak = pdca.status_counts["fail"] + pdca.status_counts["warning"]
        reporting, no_owner = len(self.sources.reporting), self.hosts.without_owner
        return [
            {"id": "sources", "done": reporting > 0, "count": reporting},
            {"id": "owners", "done": self.hosts.assets_total > 0 and not no_owner, "count": len(no_owner)},
            {"id": "controls", "done": pdca.total_checks > 0, "count": pdca.total_checks},
            {"id": "gaps", "done": gap_total == 0, "count": gap_total},
            {"id": "report", "done": gap_total == 0 and weak == 0, "count": weak},
        ]


def build_metric_snapshot(
    store: Any,
    *,
    now: datetime | None = None,
    vuln_actions: Mapping[str, Mapping[str, Any]] | None = None,
    alert_triage: Mapping[str, Mapping[str, Any]] | None = None,
    asset_owners: Mapping[str, Mapping[str, Any]] | None = None,
    control_evidence: Mapping[str, dict[str, Any]] | None = None,
    account_hosts: Iterable[Any] | None = None,
    host_accounts: Mapping[str, list[dict[str, Any]]] | None = None,
    account_approvals: Mapping[str, Mapping[str, Any]] | None = None,
    catalog: Mapping[str, Any] | Callable[[], Mapping[str, Any]] | None = None,
    settings: Mapping[str, Any] | None = None,
    alert_window_days: int | None = None,
    host_plans: Mapping[str, Mapping[str, Any]] | None = None,
    risk_register: Mapping[str, Mapping[str, Any]] | None = None,
    risk_doa: int = 4,
    scan_events: Iterable[Mapping[str, Any]] | Callable[[], Iterable[Mapping[str, Any]]] | None = None,
) -> MetricSnapshot:
    """store 스냅샷 1개 + 운영 상태에서 지표 스냅샷을 만든다(계산은 도메인을 읽을 때)."""
    return MetricSnapshot(
        store=store, now=now or datetime.now(tz=timezone.utc),
        vuln_actions=vuln_actions or {}, alert_triage=alert_triage or {}, asset_owners=asset_owners or {},
        control_evidence=control_evidence or {},
        account_hosts=tuple(str(h) for h in (account_hosts if account_hosts is not None else (host_accounts or ()))),
        host_accounts=host_accounts or {}, account_approvals=account_approvals or {},
        catalog=catalog, settings=settings or {}, alert_window_days=alert_window_days,
        host_plans=host_plans or {}, risk_register=risk_register or {}, risk_doa=risk_doa, scan_events=scan_events,
    )


__all__ = [
    "DEFINITIONS", "GAP_TILES", "HOST_LINK_PREFIX", "MetricSnapshot", "VULN_PERIOD_DAYS", "account_governance",
    "asset_hostname", "asset_name_keys", "build_metric_snapshot", "host_links", "stale_threshold",
    "canonical_hosts", "directory_rows", "dormant_days",
    "counts_as_evidence", "effective_host_status", "healthy_sources", "hosts_by_source",
    "day_of", "effective_action", "hosts_without_owner", "is_my_asset", "is_scan_artifact", "iso_z",
    "latest_code_review_findings", "pending_account_approvals", "remediation_state", "reporting_sources",
    "scan_event_rows", "source_rows", "to_z", "triage_bucket", "triage_view", "z_times",
]
