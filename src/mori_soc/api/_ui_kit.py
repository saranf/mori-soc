"""공용 UI 부품의 기준표 (docs/redesign-georu-plan.md 다음 계획 1단계).

**상태색 단일 출처.** 화면마다 따로 있던 상태→색 표(TRIAGE_STATUS_COLORS · STATUS_COLOR · _CTL_STATUS_COLOR …)를
여기 한 곳으로 모은다. 페이지에는 ``window.MORI_UI`` JSON 으로 실리고(static/js/ui-kit.js 가 읽음),
번역 키 ``ui.status.<kind>.<value>`` 도 여기서 만들어 대시보드 · 콘솔 사전에 합친다 → 표와 번역이 어긋날 수 없다.

톤 (색 = 상태, tokens.css 의 상태 토큰):
  success 완료 · warning 주의(사람이 봐야 함) · danger 위험 · critical 매우 위험(진한 바탕)
  info 진행 중 · 안내 · neutral 해당 없음 · 종결 · 판단 전
상태 배지는 언제나 **색 + 아이콘 + 글자** — 색만으로 상태를 전달하지 않는다 (색약 · 청록/초록 혼동 대비).
소스(zabbix …) · 중요도(상 · 중 · 하)는 상태가 아니므로 색 없는 칩(``MoriUI.chip``)으로 쓴다.
"""
from __future__ import annotations

import json

from mori_soc.services.metrics import DEFINITIONS as METRIC_DEFINITIONS

# georu-design icons/icons.inline.json (Tabler, MIT) — currentColor · 24px. status_neutral 만 직접 그림.
ICONS: dict[str, str] = {
    "status_success": "<path d=\"M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0\"></path><path d=\"M9 12l2 2l4 -4\"></path>",
    "status_warning": "<path d=\"M12 9v4\"></path><path d=\"M10.363 3.591l-8.106 13.534a1.914 1.914 0 0 0 1.636 2.871h16.214a1.914 1.914 0 0 0 1.636 -2.87l-8.106 -13.536a1.914 1.914 0 0 0 -3.274 0\"></path><path d=\"M12 16h.01\"></path>",
    "status_error": "<path d=\"M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0\"></path><path d=\"M10 10l4 4m0 -4l-4 4\"></path>",
    "status_info": "<path d=\"M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0\"></path><path d=\"M12 9h.01\"></path><path d=\"M11 12h1v4h1\"></path>",
    "status_clock": "<path d=\"M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0\"></path><path d=\"M12 7v5l3 3\"></path>",
    "action_search": "<path d=\"M3 10a7 7 0 1 0 14 0a7 7 0 1 0 -14 0\"></path><path d=\"M21 21l-6 -6\"></path>",
    "action_refresh": "<path d=\"M20 11a8.1 8.1 0 0 0 -15.5 -2m-.5 -4v4h4\"></path><path d=\"M4 13a8.1 8.1 0 0 0 15.5 2m.5 4v-4h-4\"></path>",
    "nav_close": "<path d=\"M18 6l-12 12\"></path><path d=\"M6 6l12 12\"></path>",
    "nav_chevron-right": "<path d=\"M9 6l6 6l-6 6\"></path>",
    "action_check": "<path d=\"M5 12l5 5l10 -10\"></path>",
    "status_bell": "<path d=\"M10 5a2 2 0 1 1 4 0a7 7 0 0 1 4 6v3a4 4 0 0 0 2 3h-16a4 4 0 0 0 2 -3v-3a7 7 0 0 1 4 -6\"></path><path d=\"M9 17v1a3 3 0 0 0 6 0v-1\"></path>",
    "nav_list": "<path d=\"M9 6l11 0\"></path><path d=\"M9 12l11 0\"></path><path d=\"M9 18l11 0\"></path><path d=\"M5 6l0 .01\"></path><path d=\"M5 12l0 .01\"></path><path d=\"M5 18l0 .01\"></path>",
    "nav_dashboard": "<path d=\"M5 4h4a1 1 0 0 1 1 1v6a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-6a1 1 0 0 1 1 -1\"></path><path d=\"M5 16h4a1 1 0 0 1 1 1v2a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-2a1 1 0 0 1 1 -1\"></path><path d=\"M15 12h4a1 1 0 0 1 1 1v6a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-6a1 1 0 0 1 1 -1\"></path><path d=\"M15 4h4a1 1 0 0 1 1 1v2a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-2a1 1 0 0 1 1 -1\"></path>",
    "people_shield": "<path d=\"M12 3a12 12 0 0 0 8.5 3a12 12 0 0 1 -8.5 15a12 12 0 0 1 -8.5 -15a12 12 0 0 0 8.5 -3\"></path><path d=\"M11 11a1 1 0 1 0 2 0a1 1 0 1 0 -2 0\"></path><path d=\"M12 12l0 2.5\"></path>",
    "infra_server": "<path d=\"M3 7a3 3 0 0 1 3 -3h12a3 3 0 0 1 3 3v2a3 3 0 0 1 -3 3h-12a3 3 0 0 1 -3 -3\"></path><path d=\"M3 15a3 3 0 0 1 3 -3h12a3 3 0 0 1 3 3v2a3 3 0 0 1 -3 3h-12a3 3 0 0 1 -3 -3l0 -2\"></path><path d=\"M7 8l0 .01\"></path><path d=\"M7 16l0 .01\"></path>",
    "data_checklist": "<path d=\"M3.5 5.5l1.5 1.5l2.5 -2.5\"></path><path d=\"M3.5 11.5l1.5 1.5l2.5 -2.5\"></path><path d=\"M3.5 17.5l1.5 1.5l2.5 -2.5\"></path><path d=\"M11 6l9 0\"></path><path d=\"M11 12l9 0\"></path><path d=\"M11 18l9 0\"></path>",
    "people_users": "<path d=\"M5 7a4 4 0 1 0 8 0a4 4 0 1 0 -8 0\"></path><path d=\"M3 21v-2a4 4 0 0 1 4 -4h4a4 4 0 0 1 4 4v2\"></path><path d=\"M16 3.13a4 4 0 0 1 0 7.75\"></path><path d=\"M21 21v-2a4 4 0 0 0 -3 -3.85\"></path>",
    "nav_book": "<path d=\"M3 19a9 9 0 0 1 9 0a9 9 0 0 1 9 0\"></path><path d=\"M3 6a9 9 0 0 1 9 0a9 9 0 0 1 9 0\"></path><path d=\"M3 6l0 13\"></path><path d=\"M12 6l0 13\"></path><path d=\"M21 6l0 13\"></path>",
    "status_activity": "<path d=\"M3 12h4l3 8l4 -16l3 8h4\"></path>",
    "action_tool": "<path d=\"M7 10h3v-3l-3.5 -3.5a6 6 0 0 1 8 8l6 6a2 2 0 0 1 -3 3l-6 -6a6 6 0 0 1 -8 -8l3.5 3.5\"></path>",
    "people_lock": "<path d=\"M5 13a2 2 0 0 1 2 -2h10a2 2 0 0 1 2 2v6a2 2 0 0 1 -2 2h-10a2 2 0 0 1 -2 -2v-6\"></path><path d=\"M11 16a1 1 0 1 0 2 0a1 1 0 0 0 -2 0\"></path><path d=\"M8 11v-4a4 4 0 1 1 8 0v4\"></path>",
    "status_history": "<path d=\"M12 8l0 4l2 2\"></path><path d=\"M3.05 11a9 9 0 1 1 .5 4m-.5 5v-5h5\"></path>",
    "action_settings": "<path d=\"M10.325 4.317c.426 -1.756 2.924 -1.756 3.35 0a1.724 1.724 0 0 0 2.573 1.066c1.543 -.94 3.31 .826 2.37 2.37a1.724 1.724 0 0 0 1.065 2.572c1.756 .426 1.756 2.924 0 3.35a1.724 1.724 0 0 0 -1.066 2.573c.94 1.543 -.826 3.31 -2.37 2.37a1.724 1.724 0 0 0 -2.572 1.065c-.426 1.756 -2.924 1.756 -3.35 0a1.724 1.724 0 0 0 -2.573 -1.066c-1.543 .94 -3.31 -.826 -2.37 -2.37a1.724 1.724 0 0 0 -1.065 -2.572c-1.756 -.426 -1.756 -2.924 0 -3.35a1.724 1.724 0 0 0 1.066 -2.573c-.94 -1.543 .826 -3.31 2.37 -2.37c1 .608 2.296 .07 2.572 -1.065\"></path><path d=\"M9 12a3 3 0 1 0 6 0a3 3 0 0 0 -6 0\"></path>",
    "nav_menu": "<path d=\"M4 6l16 0\"></path><path d=\"M4 12l16 0\"></path><path d=\"M4 18l16 0\"></path>",
    "infra_desktop": "<path d=\"M3 5a1 1 0 0 1 1 -1h16a1 1 0 0 1 1 1v10a1 1 0 0 1 -1 1h-16a1 1 0 0 1 -1 -1v-10\"></path><path d=\"M7 20h10\"></path><path d=\"M9 16v4\"></path><path d=\"M15 16v4\"></path>",
    "nav_external": "<path d=\"M12 6h-6a2 2 0 0 0 -2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-6\"></path><path d=\"M11 13l9 -9\"></path><path d=\"M15 4h5v5\"></path>",
    "status_neutral": "<path d=\"M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0\"></path><path d=\"M9 12h6\"></path>",
    # 7단계 — 복사(워크플로 · 요청 본문) · 열쇠(비밀번호) (Tabler copy · key)
    "action_copy": "<path d=\"M7 9.667a2.667 2.667 0 0 1 2.667 -2.667h8.666a2.667 2.667 0 0 1 2.667 2.667v8.666a2.667 2.667 0 0 1 -2.667 2.667h-8.666a2.667 2.667 0 0 1 -2.667 -2.667l0 -8.666\"></path><path d=\"M4.012 16.737a2.005 2.005 0 0 1 -1.012 -1.737v-10c0 -1.1 .9 -2 2 -2h10c.75 0 1.158 .385 1.5 1\"></path>",
    "action_key": "<path d=\"M16.555 3.843l3.602 3.602a2.877 2.877 0 0 1 0 4.069l-2.643 2.643a2.877 2.877 0 0 1 -4.069 0l-.301 -.301l-6.558 6.558a2 2 0 0 1 -1.239 .578l-.175 .008h-1.172a1 1 0 0 1 -.993 -.883l-.007 -.117v-1.172a2 2 0 0 1 .467 -1.284l.119 -.13l.414 -.414h2v-2h2v-2l2.144 -2.144l-.301 -.301a2.877 2.877 0 0 1 0 -4.069l2.643 -2.643a2.877 2.877 0 0 1 4.069 0\"></path><path d=\"M15 9h.01\"></path>",
    # 8단계 — CSV 내보내기 · 가져오기 (Tabler download · upload)
    "action_download": "<path d=\"M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2 -2v-2\"></path><path d=\"M7 11l5 5l5 -5\"></path><path d=\"M12 4l0 12\"></path>",
    "action_upload": "<path d=\"M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2 -2v-2\"></path><path d=\"M7 9l5 -5l5 5\"></path><path d=\"M12 4l0 12\"></path>",
    # 공용 부품 2차 (Phase A) — 슬라이드 패널 이전/다음 · 도움말 · 계정 · 로그아웃 · 빈 상태 구분 (georu-design icons + Tabler inbox · plug)
    "nav_chevron-down": "<path d=\"M6 9l6 6l6 -6\"></path>",
    "nav_chevron-up": "<path d=\"M6 15l6 -6l6 6\"></path>",
    "nav_help": "<path d=\"M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0\"></path><path d=\"M12 16v.01\"></path><path d=\"M12 13a2 2 0 0 0 .914 -3.782a1.98 1.98 0 0 0 -2.414 .483\"></path>",
    "people_user": "<path d=\"M8 7a4 4 0 1 0 8 0a4 4 0 0 0 -8 0\"></path><path d=\"M6 21v-2a4 4 0 0 1 4 -4h4a4 4 0 0 1 4 4v2\"></path>",
    "action_logout": "<path d=\"M14 8v-2a2 2 0 0 0 -2 -2h-7a2 2 0 0 0 -2 2v12a2 2 0 0 0 2 2h7a2 2 0 0 0 2 -2v-2\"></path><path d=\"M9 12h12l-3 -3\"></path><path d=\"M18 15l3 -3\"></path>",
    "data_inbox": "<path d=\"M4 6a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2l0 -12\"></path><path d=\"M4 13h3l3 3h4l3 -3h3\"></path>",
    "infra_plug": "<path d=\"M9.785 6l8.215 8.215l-2.054 2.054a5.81 5.81 0 1 1 -8.215 -8.215l2.054 -2.054\"></path><path d=\"M4 20l3.5 -3.5\"></path><path d=\"M15 4l-3.5 3.5\"></path><path d=\"M20 9l-3.5 3.5\"></path>",
}



def icon_svg(name: str, cls: str | None = None) -> str:
    """서버에서 그리는 아이콘 <svg> — ui-kit.js 의 MoriUI.icon 과 같은 속성. 없는 이름은 빈 <svg>."""
    klass = f' class="{cls}"' if cls else ""
    return (f'<svg{klass} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true" focusable="false">{ICONS.get(name, "")}</svg>')


TONE_ICON = {
    "success": "status_success", "warning": "status_warning", "danger": "status_error",
    "critical": "status_error", "info": "status_info", "neutral": "status_neutral",
}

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

TONES = ("success", "warning", "danger", "critical", "info", "neutral")

# 부품 공통 문구 (페이지 넘김 · 빈 상태 · 모달 · 표)
UI_TEXT: dict[str, tuple[str, str]] = {
    "ui.pager.prev": ("이전", "Prev"),
    "ui.pager.next": ("다음", "Next"),
    "ui.pager.size": ("쪽당", "Per page"),
    "ui.pager.range": ("{from}–{to} / 전체 {total}", "{from}–{to} of {total}"),
    "ui.pager.label": ("쪽 넘김", "Pagination"),   # 쪽 넘김 nav 이름 — 표 이름(caption)이 있으면 앞에 붙여 패널 · 본문 표가 겹쳐도 랜드마크 이름이 겹치지 않게
    "ui.empty": ("표시할 항목이 없습니다", "Nothing to show"),
    "ui.loading": ("불러오는 중…", "Loading…"),
    "ui.error": ("불러오지 못했습니다", "Couldn't load"),
    "ui.retry": ("다시 시도", "Try again"),
    "ui.close": ("닫기", "Close"),
    "ui.cancel": ("취소", "Cancel"),
    "ui.confirm": ("확인", "OK"),
    "ui.search": ("검색", "Search"),
    "ui.reset": ("초기화", "Reset"),
    "ui.sort": ("정렬", "Sort"),
    # 단계 표시(MoriUI.stepper) — 낭독 글자 · "지금" 꼬리표 (6단계)
    "ui.step.done": ("완료", "Done"),
    "ui.step.now": ("지금", "Now"),
    "ui.step.todo": ("대기", "To do"),
    # 복사 · 저장 버튼과 결과 글자 (7단계)
    "ui.copy": ("복사", "Copy"),
    "ui.copied": ("복사됨", "Copied"),
    "ui.save": ("저장", "Save"),
    "ui.saved": ("저장했습니다", "Saved"),
    "ui.saving": ("저장 중…", "Saving…"),
    # 중요도(상 · 중 · 하) — MoriUI.impLabel (자산 담당자 · 호스트 상세 공용)
    # 공용 부품 2차 (Phase A) — 슬라이드 패널 · 독 · 도움말 · 날짜 범위 · 빈 상태 · 표 카드
    "ui.panel.prev": ("이전 항목", "Previous item"),
    "ui.panel.next": ("다음 항목", "Next item"),
    "ui.panel.resize": ("패널 폭 조절", "Resize panel"),
    "ui.panel.guard_title": ("고친 내용을 버릴까요?", "Discard your changes?"),
    "ui.panel.guard_body": ("저장하지 않은 내용이 있어요. 닫으면 고친 내용이 사라집니다.", "You have unsaved changes. Closing will discard them."),
    "ui.panel.discard": ("버리고 닫기", "Discard and close"),
    "ui.panel.keep": ("계속 고치기", "Keep editing"),
    "ui.dock.aria": ("보조 패널", "Side panels"),
    "ui.help": ("도움말", "Help"),
    "ui.help.title": ("도움말 · {page}", "Help · {page}"),
    "ui.nlq": ("질의", "Ask"),
    "ui.range.from": ("시작일", "Start date"),
    "ui.range.to": ("종료일", "End date"),
    "ui.table.actions": ("동작", "Actions"),
    "ui.importance.high": ("상", "High"),
    "ui.importance.mid": ("중", "Mid"),
    "ui.importance.low": ("하", "Low"),
    # 현황 블록(static/js/overview.js — 대시보드 홈 · 콘솔 현황 공용) 표 머리 · 상세 모달 · 빈 상태
    "ui.ov.col.host": ("호스트", "Host"),
    "ui.ov.col.status": ("상태", "Status"),
    "ui.ov.col.risk_score": ("위험점수", "Risk score"),
    "ui.ov.risk_pt": ("점", "pt"),
    "ui.ov.col.last_seen": ("마지막 확인", "Last seen"),
    "ui.ov.col.last_alert": ("마지막 경보", "Last alert"),
    "ui.ov.col.time": ("시각", "Time"),
    "ui.ov.col.owner": ("담당자", "Owner"),
    "ui.ov.col.source": ("소스", "Source"),
    "ui.ov.col.severity": ("심각도", "Severity"),
    "ui.ov.col.message": ("메시지", "Message"),
    "ui.ov.col.detected": ("탐지일", "Detected"),
    "ui.ov.col.package": ("패키지", "Package"),
    "ui.ov.col.plan": ("조치 계획", "Plan"),
    "ui.ov.col.exception": ("조치 예외", "Exception"),
    "ui.ov.col.hosts": ("호스트 수", "Hosts"),
    "ui.ov.col.last_sync": ("마지막 동기화", "Last sync"),
    "ui.ov.col.entity": ("종류", "Type"),
    "ui.ov.col.count": ("건수", "Count"),
    "ui.ov.col.alerts_24h": ("경보 24h (전체 심각도)", "Alerts 24h (all severities)"),
    "ui.ov.col.crit_alerts": ("치명 경보", "Critical alerts"),
    "ui.ov.col.high_alerts": ("높음 경보", "High alerts"),
    "ui.ov.col.vulns": ("취약점", "Vulns"),
    "ui.ov.plan_unset": ("미설정", "Not set"),
    "ui.ov.exception_none": ("없음", "None"),
    # 최근 활동(entity_type 단수) · 수집 레코드 상세(복수)
    "ui.ov.entity.alert": ("경보", "Alert"),
    "ui.ov.entity.vulnerability": ("취약점", "Vulnerability"),
    "ui.ov.entity.query_result": ("질의 결과", "Query result"),
    "ui.ov.entity.observation": ("관측", "Observation"),
    "ui.ov.entity.host": ("호스트", "Host"),
    "ui.ov.entity.alerts": ("경보", "Alerts"),
    "ui.ov.entity.vulnerabilities": ("취약점", "Vulnerabilities"),
    "ui.ov.entity.query_results": ("질의 결과", "Query results"),
    "ui.ov.entity.observations": ("관측값", "Observations"),
    "ui.ov.desc.total_hosts": ("현재 알려진 전체 호스트 목록입니다.", "List of all known hosts."),
    "ui.ov.desc.offline_hosts": ("즉시 확인이 필요한 offline 호스트 목록입니다.", "List of offline hosts that need immediate attention."),
    "ui.ov.desc.alerts_24h": ("최근 24시간 운영 경보(코드 리뷰 제외) 가운데 높음 이상 목록입니다.", "High-or-above operational alerts (code review excluded) in the last 24h."),
    "ui.ov.desc.critical_vulns": ("현재 critical 취약점 목록입니다.", "List of current critical vulnerabilities."),
    "ui.ov.desc.sources_reporting": (METRIC_DEFINITIONS["sources_reporting"]["ko"], METRIC_DEFINITIONS["sources_reporting"]["en"]),
    "ui.ov.desc.sources_healthy": (METRIC_DEFINITIONS["sources_healthy"]["ko"], METRIC_DEFINITIONS["sources_healthy"]["en"]),
    "ui.ov.desc.ingested_records": (METRIC_DEFINITIONS["ingested_records"]["ko"], METRIC_DEFINITIONS["ingested_records"]["en"]),
    "ui.ov.desc.default": ("선택한 카드의 상세 데이터입니다.", "Detailed data for the selected card."),
    "ui.ov.empty.hosts": ("표시할 호스트가 없습니다.", "No hosts to display."),
    "ui.ov.empty.alerts_24h": ("최근 24시간 high / critical alert가 없습니다.", "No high / critical alerts in the last 24h."),
    "ui.ov.empty.critical_vulns": ("critical 취약점이 없습니다.", "No critical vulnerabilities."),
    "ui.ov.empty.sources": ("표시할 source 상태가 없습니다.", "No source status to display."),
    "ui.ov.empty.ingested": ("수집된 레코드가 없습니다.", "No ingested records."),
    "ui.ov.empty.host_data": ("아직 호스트 데이터가 없습니다.", "No host data yet."),
    "ui.ov.empty.risk_summary": ("아직 위험 요약 데이터가 없습니다.", "No risk summary data yet."),
    "ui.ov.empty.recent_activity": ("아직 최근 활동 데이터가 없습니다.", "No recent activity data yet."),
}


def _build_i18n() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {"ko": {}, "en": {}}
    for kind, values in STATUS.items():
        for value, (_tone, _icon, ko, en) in values.items():
            out["ko"][f"ui.status.{kind}.{value}"] = ko
            out["en"][f"ui.status.{kind}.{value}"] = en
    for key, (ko, en) in UI_TEXT.items():
        out["ko"][key] = ko
        out["en"][key] = en
    # 지표 정의(툴팁) — services.metrics.DEFINITIONS 가 단일 출처. JS 는 MoriUI.t('ui.metric.<이름>') 로 읽는다.
    for name, text in METRIC_DEFINITIONS.items():
        out["ko"][f"ui.metric.{name}"] = text["ko"]
        out["en"][f"ui.metric.{name}"] = text["en"]
    return out


UI_KIT_I18N = _build_i18n()


def ui_kit_bootstrap_json() -> str:
    """페이지에 실을 ``window.MORI_UI`` (상태표 + 아이콘). 글자는 i18n 사전에서 읽는다."""
    status = {
        kind: {value: {"tone": tone, "icon": icon or TONE_ICON[tone]} for value, (tone, icon, _ko, _en) in values.items()}
        for kind, values in STATUS.items()
    }
    return json.dumps({"status": status, "icons": ICONS}, ensure_ascii=False, separators=(",", ":"))


def ui_kit_script_tag() -> str:
    return "<script>window.MORI_UI=" + ui_kit_bootstrap_json().replace("</", "<\\/") + ";</script>"
