"""상태 · 판정 값의 표시 문구(한국어 · English)와 색조 — 화면과 내려받는 파일(리포트 CSV · PDF)이 같은 표를 쓴다.

화면은 이 표를 ``ui.status.<kind>.<value>`` 번역 키로 싣고(api/_ui_kit.py), 리포트는 ``status_label`` 로 읽는다.
예전에는 화면만 이 표를 썼고, 내려받은 파일에는 ``success`` · ``online`` · ``orphan_priv|unapproved_sudo`` 같은
저장 값이 그대로 찍혔다(QA 2026-12-19). 값을 늘릴 때는 여기 한 곳만 고친다.
"""
from __future__ import annotations

from typing import Any

# kind → value → (tone, icon 또는 None=톤 기본, 한국어, English)
STATUS: dict[str, dict[str, tuple[str, str | None, str, str]]] = {
    "triage": {  # 알림 분류
        "pending": ("warning", None, "미확인", "Unreviewed"),
        "reviewing": ("info", "status_clock", "검토 중", "Reviewing"),
        "resolved": ("success", None, "조치 완료", "Resolved"),
        # 코드 리뷰 전용 · 시스템만 붙인다(사람이 고를 수 없다). 증적 승인의 '대체됨'과 다른 말로 쓴다.
        "superseded": ("neutral", None, "새 스캔으로 대체됨", "Superseded by a newer scan"),
        # 옛 값 (하위 호환)
        "new": ("warning", None, "미확인", "Unreviewed"),
        "acknowledged": ("info", "status_clock", "확인함", "Acknowledged"),
        "investigating": ("info", "status_clock", "조사 중", "Investigating"),
        "closed": ("success", None, "종결", "Closed"),
        "false_positive": ("neutral", None, "오탐", "False positive"),
    },
    "incident": {
        "open": ("warning", None, "열림", "Open"),
        "investigating": ("info", "status_clock", "조사 중", "Investigating"),
        "resolved": ("success", None, "해결", "Resolved"),
        "closed": ("neutral", None, "종결", "Closed"),
    },
    "risk": {  # 위험도 (위험 평가)
        "매우높음": ("critical", None, "매우 높음", "Very high"),
        "높음": ("danger", None, "높음", "High"),
        "중간": ("warning", None, "중간", "Medium"),
        "낮음": ("success", None, "낮음", "Low"),
    },
    "control": {  # 통제 이행 상태
        "이행": ("success", None, "이행", "Implemented"),
        "부분이행": ("warning", None, "부분 이행", "Partial"),
        "미이행": ("danger", None, "미이행", "Not implemented"),
        "해당없음": ("neutral", None, "해당 없음", "N/A"),
        "미정": ("neutral", None, "미정", "Undecided"),
    },
    "freshness": {  # 통제별 증적 신선도 · 품질
        "evidence_stale": ("danger", None, "증적 오래됨", "Evidence stale"),
        "review_required": ("warning", None, "검토 필요", "Review required"),
        "evidence_available": ("info", None, "증적 있음 (검토 전)", "Evidence available"),
        "human_verified": ("success", None, "담당자 검증", "Verified"),
        "no_evidence": ("neutral", None, "증적 없음", "No evidence"),
    },
    "check": {  # 통제 점검 결과
        "pass": ("success", None, "통과", "Pass"),
        "fail": ("danger", None, "실패", "Fail"),
        "warning": ("warning", None, "경고", "Warning"),
        "not_applicable": ("neutral", None, "해당 없음", "N/A"),
        "not_checked": ("neutral", None, "미점검", "Not checked"),
    },
    # v0.6 세부점검 판정 · 증적 — 값은 services/check_rollup.ASSESSMENT_ORDER · EVIDENCE_ORDER 그대로(테스트가 정합 강제).
    # 판정과 증적은 다른 축이다: 증적이 approved 여도 판정은 ineffective 일 수 있다.
    "check_assessment": {
        "effective": ("success", None, "유효", "Effective"),
        "operating": ("success", None, "운영 중", "Operating"),
        "implemented": ("warning", None, "구현됨", "Implemented"),
        "remediation_required": ("warning", None, "조치 필요", "Remediation required"),
        "ineffective": ("danger", None, "미흡", "Ineffective"),
        "design_deficient": ("danger", None, "설계 미비", "Design deficient"),
        "exception_approved": ("info", None, "예외 승인", "Exception approved"),
        "not_assessed": ("neutral", None, "미평가", "Not assessed"),
    },
    "check_evidence": {
        "approved": ("success", None, "승인됨", "Approved"),
        "reviewed": ("success", None, "검토됨", "Reviewed"),
        "available": ("info", None, "확보 (검토 전)", "Available"),
        "partial": ("warning", None, "부분", "Partial"),
        "stale": ("warning", None, "오래됨", "Stale"),
        "superseded": ("neutral", None, "대체됨", "Superseded"),
        "missing": ("neutral", None, "증적 없음", "No evidence"),
    },
    "host": {
        "online": ("success", None, "온라인", "Online"),
        "offline": ("danger", None, "오프라인", "Offline"),
        "unknown": ("warning", None, "알 수 없음", "Unknown"),
        "stale": ("warning", None, "오래된 데이터", "Stale data"),  # 마지막 점검 결과가 신선도 기준보다 오래됨
    },
    "account": {  # 계정 검토 발견 사항
        "leaver": ("danger", None, "퇴사자 잔존", "Leaver account"),
        "orphan_priv": ("warning", None, "미등록 특권", "Unregistered privilege"),
        # root · Administrator 처럼 OS 가 만드는 최고 권한 계정 — 정체는 알지만 특수 계정으로 등록(승인)해야 한다
        "builtin_admin": ("info", None, "기본 관리자 계정 · 등록 필요", "Built-in admin · register it"),
        "unapproved_sudo": ("warning", None, "미승인 sudo", "Unapproved sudo"),
        "dormant": ("info", None, "휴면", "Dormant"),
    },
    "severity": {  # 심각도 — 취약점(대문자) · 경보(소문자, models.entities.Severity) 공용. 소문자는 대문자로 찾는다(ui-kit.js)
        "CRITICAL": ("critical", None, "치명", "Critical"),
        "HIGH": ("danger", None, "높음", "High"),
        "MEDIUM": ("warning", None, "중간", "Medium"),
        "LOW": ("info", None, "낮음", "Low"),
        "INFO": ("neutral", None, "정보", "Info"),
        "UNKNOWN": ("neutral", None, "미분류", "Unknown"),
    },
    "remediation": {  # 취약점 조치 상태 — 콘솔 조치 탭 (값은 화면이 계산)
        "overdue": ("danger", None, "기한 지남", "Overdue"),
        "no_plan": ("warning", None, "계획 없음", "No plan"),
        "planned": ("info", "status_clock", "조치 예정", "Planned"),
        "exception": ("neutral", None, "예외 승인", "Exception"),
        "exception_expired": ("warning", None, "예외 만료", "Exception expired"),
        "exception_soon": ("warning", "status_clock", "예외 만료 임박", "Exception expiring"),  # 9단계 — Gap 예외 만료 임박
    },
    "coverage": {  # 인증범위 커버리지 — 콘솔 자산·담당자 (≥90 · ≥60 · 미만 · 대상 없음)
        "good": ("success", None, "충분", "Good"),
        "partial": ("warning", None, "부족", "Partial"),
        "poor": ("danger", None, "미흡", "Poor"),
        "none": ("neutral", None, "대상 없음", "No assets"),
    },
    "auth": {  # 로그인 이벤트 — 콘솔 감사 로그
        "LOGIN": ("success", None, "로그인", "Signed in"),
        "LOGOUT": ("neutral", None, "로그아웃", "Signed out"),
        "LOGIN_FAIL": ("danger", None, "로그인 실패", "Sign-in failed"),
        "LOGIN_LOCKED": ("critical", None, "잠김", "Locked out"),
    },
    "access": {  # 접속 발자취 결과 — 계정 탭
        "success": ("success", None, "성공", "Success"),
        "fail": ("danger", None, "실패", "Failed"),
    },
    "approval": {  # 계정 · sudo 승인 대장 — 계정 탭 (approval_status · status)
        "approved": ("success", None, "승인됨", "Approved"),
        "pending": ("warning", None, "승인 대기", "Pending approval"),
        "none": ("neutral", None, "미승인", "Not approved"),
        "rejected": ("neutral", None, "반려", "Rejected"),
    },
    "collector": {  # 수집기(소스) 동기화 상태 — 대시보드 수집 소스 현황 (source_coverage[].status + is_stale)
        "success": ("success", None, "정상", "Healthy"),
        "running": ("info", "status_clock", "수집 중", "Syncing"),
        "error": ("danger", None, "오류", "Error"),
        "unknown": ("neutral", None, "알 수 없음", "Unknown"),
        "inactive": ("neutral", None, "미설정", "Not configured"),  # 수집 기록이 한 번도 없음 — 오래됨 계산 안 함(B13)
        "stale": ("warning", None, "오래됨", "Stale"),  # is_stale=true 일 때 상태 옆에 하나 더
    },
    "signup": {  # 가입 요청
        "pending": ("warning", None, "대기", "Pending"),
        "approved": ("success", None, "승인", "Approved"),
        "rejected": ("neutral", None, "반려", "Rejected"),
    },
    # ── 7단계: 콘솔 현황 · 권한 (docs/redesign-georu-step7-spec.md §0-7) ──
    "connector": {  # 커넥터 연결 상태 — 콘솔 현황 온보딩 (/onboarding/connectors[].state)
        "connected": ("success", None, "연결됨", "Connected"),
        "configured": ("info", "status_clock", "설정됨 · 수집 대기", "Configured · awaiting data"),
        "waiting": ("neutral", None, "수신 대기", "Waiting for data"),
        "not_configured": ("warning", None, "미설정", "Not configured"),
    },
    "posture": {  # 보안 태세 — 콘솔 현황 온보딩 (/onboarding/status.security_posture)
        "hardened": ("success", None, "보안 강화됨", "Hardened"),
        "insecure": ("danger", None, "기본값 점검 필요", "Insecure defaults"),
        "unknown": ("neutral", None, "확인 안 됨", "Unknown"),
    },
    "readiness": {  # 준비 여부 — 코드 스캔 붙이기 · 실전 전환 (scan.ready · golive.ready)
        "ready": ("success", None, "준비됨", "Ready"),
        "not_ready": ("warning", None, "준비 중", "Not ready"),
    },
    "service": {  # 연동 사용 여부 — LDAP (/admin/ldap/status.enabled)
        "enabled": ("success", None, "사용 중", "Enabled"),
        "disabled": ("neutral", None, "꺼짐", "Disabled"),
    },
    "tab_override": {  # 사용자별 탭 — 개별 설정 여부 (has_override)
        "custom": ("info", None, "개별 설정", "Custom"),
        "default": ("neutral", None, "역할 기본값", "Role default"),
    },
    # ── 8단계: 자산 현황 (docs/redesign-georu-step8-spec.md §0-8) ──
    "risk_assess": {  # 위험 평가 상태 — 자산 › 취약점 (risk-summary items[].assessed · doa_accept)
        "assessed": ("success", None, "평가 완료", "Assessed"),
        "suggested": ("neutral", None, "자동 제안", "Auto-suggested"),   # 사람이 아직 평가하지 않음 — 판단 전은 색 없음
        "doa_accept": ("info", None, "기본 수용", "Auto-accepted"),      # 점수 ≤ DoA — 사람의 수용 결정이 아님
    },
    # ── 9단계: 심사 준비 (docs/redesign-georu-step9-spec.md §0-7) ──
    "ev_approval": {  # 통제 증적 승인 상태 — 증적 패널 (/controls/evidence/{id}/approvals current_status · approvals[].status)
        "draft": ("neutral", None, "검토 전", "Not reviewed"),
        "reviewed": ("info", "status_clock", "검토 완료 · 승인 대기", "Reviewed · awaiting approval"),
        "approved": ("success", None, "승인됨", "Approved"),
        "superseded": ("neutral", None, "대체됨", "Superseded"),
        "revoked": ("danger", None, "철회됨", "Revoked"),
    },
    "catalog": {  # 통제 카탈로그 검토 상태 — 초안 꼬리표는 늘 보인다 (정직한 지표)
        "draft": ("warning", None, "초안", "Draft"),
        "reviewed": ("success", None, "검토 완료", "Reviewed"),
    },
    "flowreview": {  # 개인정보 흐름 · 처리업무 담당자 확인 (review_status · confirm_status)
        "confirmed": ("success", None, "담당자 확인", "Confirmed"),
        "pending": ("warning", None, "확인 전", "Unconfirmed"),
    },
    "scan": {  # 코드 리뷰 스캔 출처 · 결과 일관성
        "verified": ("success", None, "검증됨 (OIDC)", "Verified (OIDC)"),
        "unverified": ("neutral", None, "미검증", "Unverified"),
        "varies": ("warning", None, "결과 변동 (AI)", "Result varies (AI)"),
    },
    "apikey": {  # Claude 키 연결
        "on": ("success", None, "연결됨", "Connected"),
        "off": ("neutral", None, "키 없음 · 휴리스틱", "No key · heuristic"),
    },
}


# ── 화면에는 배지가 없지만 리포트에 찍히는 값(색조 · 아이콘 없음: 한국어, English) ───────────────────────────────
TEXT: dict[str, dict[str, tuple[str, str]]] = {
    "account_status": {  # 디렉터리 · 로컬 계정 상태
        "active": ("활성", "Active"), "disabled": ("비활성", "Disabled"),
        "locked": ("잠김", "Locked"), "expired": ("만료", "Expired"),
    },
    "treatment": {  # 위험 처리 결정
        "": ("미정", "Undecided"), "mitigate": ("조치(경감)", "Mitigate"), "accept": ("수용", "Accept"),
        "transfer": ("이관", "Transfer"), "avoid": ("회피", "Avoid"),
    },
    "importance": {"상": ("상", "High"), "중": ("중", "Medium"), "하": ("하", "Low")},
    "bool": {"true": ("예", "Yes"), "false": ("아니오", "No")},
    "host_kind": {"server": ("서버", "Server"), "pc": ("PC", "PC"), "other": ("기타", "Other")},
    "verdict": {"ok": ("양호", "OK"), "attention": ("확인 필요", "Needs attention")},
    "access_log": {  # 자산 점검 — 접속기록 로그 소스(Wazuh · Loki · 호스트 로그)가 붙어 있는가(서버만)
        "covered": ("수집 중", "Collected"), "uncovered": ("미수집", "Not collected"), "na": ("해당 없음", "N/A"),
    },
    "basis_metric": {  # 자산 점검 — 상태를 정한 근거(가용성 관측의 이름)
        "zabbix_agent_status": ("Zabbix 에이전트", "Zabbix agent"),
        "zabbix_interface_status": ("Zabbix 인터페이스(SNMP·IPMI·JMX)", "Zabbix interface (SNMP/IPMI/JMX)"),
        "zabbix_web_scenario_status": ("Zabbix 웹 시나리오", "Zabbix web scenario"),
        "fleet_status": ("Fleet 체크인", "Fleet check-in"),
    },
    "basis_value": {
        "available": ("가능", "available"), "unavailable": ("불가", "unavailable"), "unknown": ("알 수 없음", "unknown"),
        "no_interface": ("인터페이스 없음", "no interface"), "not_monitored": ("감시 꺼짐", "not monitored"),
        "ok": ("정상", "ok"), "failed": ("실패", "failed"), "stale": ("오래됨", "stale"),
        "online": ("온라인", "online"), "offline": ("오프라인", "offline"),
    },
    "inspection_reason": {  # 자산 점검 — "확인 필요"의 이유
        "offline": ("오프라인", "Offline"), "status_unknown": ("상태를 알 수 없음", "Status unknown"),
        "stale": ("상태 데이터가 오래됨", "Status data is stale"), "no_source": ("수집 소스 없음", "No source"),
        "pending_remediation": ("미조치 취약점", "Unremediated vulnerabilities"),
        "untriaged_alerts": ("미확인 경보", "Untriaged alerts"), "no_owner": ("담당자 없음", "No owner"),
        "no_access_log": ("접속기록 미수집", "No access-log source"),
    },
    "evidence_state": {  # SoA · 통제 표의 증적 상태(증적 기록 유무 · 신선도)
        "fresh": ("최신", "Current"), "stale": ("오래됨", "Stale"), "none": ("없음", "None"),
    },
}


def status_label(kind: str, value: Any, lang: str = "ko", default: str | None = None) -> str:
    """저장 값 → 표시 문구. 표에 없는 값은 ``default``(없으면 값 그대로) — 모르는 값을 숨기지 않는다.

    심각도는 화면처럼 대소문자를 가리지 않고, 참/거짓은 ``bool`` 로 찾는다.
    """
    en = lang == "en"
    if isinstance(value, bool):
        key = "true" if value else "false"
    else:
        key = "" if value is None else str(value)
    hit: tuple[Any, ...] | None = None
    table = STATUS.get(kind)
    if table is not None:
        hit = table.get(key) or table.get(key.upper())
        if hit is not None:
            return str(hit[3] if en else hit[2])
    text = TEXT.get(kind)
    if text is not None:
        pair = text.get(key) or text.get(key.lower())
        if pair is not None:
            return pair[1] if en else pair[0]
    return key if default is None else default


__all__ = ["STATUS", "TEXT", "status_label"]
