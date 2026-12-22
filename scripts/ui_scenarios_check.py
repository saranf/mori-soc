#!/usr/bin/env python3
"""UI 시나리오 헤드리스 점검 (#redesign-georu) — 떠 있는 데모에 로그인해 개편 화면을 실제로 눌러 본다.

시나리오 (사용자 대시보드 /ui, 탭은 switchTab(id) 로 전환):
  1. 알림 분류(triage): KPI 필터 4개 · 표 · 검색 · 처리 모달(열기 → 포커스 → Esc 닫기)
  2. 인시던트: KPI 필터 · 표 · 상세 모달 · 새 인시던트 모달(빈 제목 → 경고, 생성 안 됨)
  3. 영어: mori_lang=en 에서 표 머리(th) · KPI 글자(.ui-kpi .k)에 한글 없음
  4. 테마: mori_theme=teal → <html data-theme="teal"> · --gr-primary = #1B7C83
  5. /design/components: 200 · .ui-badge 렌더 · 페이지 오류 없음
  6. 앱 셸(데스크톱 1440): 메뉴 버튼마다 .active · aria-current · 패널 · 상단 제목 동기화, admin 링크(/admin#…), ☰ 숨김
  7. 딥링크: /admin#logs · /ui#incidents 로 바로 해당 탭, /admin 에서 location.hash 바꾸면(hashchange) 탭 전환
  8. 모바일(390x844): 서랍은 화면 밖 → ☰ 열기(shell-open · aria-expanded · 포커스) → Esc 닫기(포커스 복귀) → 메뉴 누르면 닫히고 전환, 하단 탭 바 유지
  9. 영어: mori_lang=en 에서 /ui · /admin 의 #shell_title · .sn-label · .shell-sec 에 한글 없음
 10. 가이드: role=tablist · 탭 N개(보이는 가이드 수) · aria-selected 하나 · ↓ 키로 다음 탭(포커스 · 본문) · .ui-prose,
     zabbix_setup 은 pre.ui-code ≥1 · pre 안 h2/h3 없음, 본문에 style 속성 · <script> 없음
 11. 마크다운 안전(G1): renderMarkdownLite — <script> · javascript: 링크 · 펜스 안 '# ' · style= · 표(table.ui-table)
 12. 콘솔 이력 로그(/admin#logs): .ui-table 행 · 행 클릭 → 슬라이드 패널 `log`(↓/↑ 다음/이전 · Esc · 본 행으로 초점), 분류 칩 .ui-chip(인라인 style 없음), 잘림 안내
 13. 콘솔 조치(/admin#remediation): KPI aria-pressed · 표 행 · 치명 KPI → 심각도 배지 모두 critical → 다시 누르면 해제
 14. 콘솔 자산(/admin#assets): 표 행 · 수정 → dialog#owner_edit_modal(#own_hostname readOnly) → Esc,
     삭제 → MoriUI 확인(dialog.ui-modal.danger) → Esc → DELETE 없음 · window.confirm/prompt 호출 없음
 15. 영어(4단계): mori_lang=en 에서 /admin #logs · #remediation · #assets 의 th · KPI 글자, /ui 가이드 탭 목록에 한글 없음
 16. 계정 빈 상태(데모 실제 데이터, 가로채기 없음): #acc_kpis KPI 타일 · #acc_sub_tabs role=tablist · [role=tab] 4개 ·
     aria-selected 하나 · → 키로 다음 탭(포커스 · tabpanel), 패널마다 .ui-table 또는 빈 상태/안내, 'undefined'/'null'/'NaN' 글자 없음
 17. 계정 가짜 데이터(/accounts/* 가로채기 — GET 은 가짜 JSON, 쓰기는 로컬에서 응답 · 기록): XSS(window.__xss 없음 · 주입 img 없음),
     이상 배지(.ui-badge), 이상 KPI aria-pressed + 거르기 → 다시 누르면 해제, 검색, 쪽 넘김(>10행),
     빈 username 등록 → 경고 · 요청 없음, 승인 → 쓰기 1건(POST …/approve) · 대화상자 없음,
     거절/삭제 → dialog.ui-modal.danger → 취소/Esc → 요청 없음, window.confirm/prompt/alert 호출 없음
 18. 계정 영어: mori_lang=en (17 과 같은 가짜 데이터) 에서 #tab_accounts 의 th · KPI 글자 · 탭 이름 · 배지에 한글 없음
 19. 대시보드 홈(admin): 상태 띠 KPI 3개 · "증적 공백" 숫자 == GET /dashboard/evidence-gaps 의 total, .ui-stepper li 5개 ·
     aria-current=step 은 미완료가 있으면 1개, 히어로 KPI 4개가 모두 <button>, 위험 TOP 행 수 == min(6, items) · 행 클릭 → 위험 평가 모달,
     "매우높음 위험" → 위험 구간 모달, [패널 편집] aria-expanded · 체크 16개 · 한 번 누르면 POST /dashboard/preferences 1번(가로채서
     200 — 실제 저장 없음), 인프라 12h → aria-pressed · 글자색 ≠ 바탕색, 인라인 hex · onclick 0개,
     첫 로드에 /dashboard/evidence-gaps 1번 · /vulnerabilities/risk-summary 1번
 20. 대시보드 홈 역할: /auth/me 응답의 role · allowed_tabs 만 바꿔 클라이언트 게이팅 확인(서버 세션은 admin 그대로, 계정을 만들지 않음).
     security = admin 과 같음 + '관리 콘솔' 숨김. monitor · auditor · helpdesk · user = 띠 · 레일 · 작업 큐 · 계정 요약 숨김,
     히어로 KPI 3개, 위험 등급 배지 0개, [위험 매트릭스] 숨김, evidence-gaps · risk-summary · accounts/overview 요청 0번,
     메뉴에 없는 탭으로 가는 타일은 <div>(눌러지지 않음)
 21. 대시보드 홈 영어: 패널을 모두 켠 상태(GET /dashboard/preferences 응답만 바꿈)에서 KPI 글자 · th · 단계 표시 · 체크 이름 · 배지 ·
     섹션 제목 · 상태 줄에 한글 없음, 보조 표 3개(.ui-table) + 타임라인 + 수집기 배지, 요약 카드 → 상세 모달(.ui-modal) → Esc
 22. 콘솔 현황(7단계): KPI 7개(<button>) → 첫 KPI → 패널 #overview_modal 표 → ↓ 다음 카드 → Esc, 진단은 패널 `diag`, 온보딩 단계 5 · 지금 1 · 커넥터 표,
     진단 펼침 → 수집기 표 행 = source_coverage 수 · collector:stale ≥1, 데이터 현황 첫 KPI ≠ 0(B2), GET /dashboard 요청 0번(B1), 요약 띠 · 타일 없음
 23. 콘솔 설정(7단계): 하위 탭 4개(aria-selected · hidden · → 키), 카드 체크 7개 한국어(B9) · 가이드 체크 8개, 가이드 select 8개(B8) ·
     /guides/* 는 lang=ko(B7) · 고친 뒤 다른 가이드 → 확인 → Esc → 되돌림, webhook(GET 만 가짜) 주소 가림(D8) · XSS 없음 ·
     삭제 → 확인 → Esc → DELETE 없음, 질의 가이드 → 예시 → 모달 닫힘 · 질문 채움, window.alert/confirm/prompt 0번
 24. 콘솔 영어(7단계): mori_lang=en 에서 현황 · 설정의 th · KPI · 하위 탭 · 체크 · 버튼 · 라벨 · aria-label 에 한글 없음
 25. 자산 탭 그려짐(8단계 B1 회귀): PC · 서버 · 취약점 표 행 수 = GET /assets, 상태 줄 오류 없음, 팀 · 분류 선택 항목 수
 26. 자산 걸러내기: 하위 탭(구역 하나만 · 옮긴 뒤 aria-selected · 화살표), 호스트명 · 내 자산만 · 상태 · 심각도 · 탐지일, 내 서버 + 묶음 기준 5종
 27. 호스트 상세 → 담당자 수정: 조치현황 건수 = /dashboard/host-remediation, 서버는 분류 · 중요도 줄 보임 · 예외 줄 숨김, PC 는 숨김, [취소] 는 자식만 닫음
 28. 취약점 목록 → 조치 계획 · 예외 · 일괄: 구역 전환 · 0건 일괄 disabled · 체크 2건 · 쓰기 0
 29. 위험 매트릭스 → 위험 구간 → 위험성 평가: 9점 칸 숫자 = matrix[0][2], 평가 모달 재계산, 산정 근거(admin), 0건 칸은 안 눌림
 30. CSV 미리보기(서버 · 취약점) · 가져오기(빈 내용 → 요청 없음)
 31. 자산 역할(가짜 /auth/me): monitor = 매트릭스 · 위험등급 열 · [평가] · 로컬 계정 · 가져오기 숨김, security = DoA 읽기 전용 · 산정 근거 숨김
 32. 콘솔 권한(7단계 묶음 ②, 가입 요청 · LDAP 가로채기): 하위 탭 4개 · 대기 건수 3, 이름 · 메일 · 부서 · 사유 · uid · 초기 비밀번호의
     XSS 가 글자로만 보임, 승인 모달(역할 6종 · security 고르면 경고 + 버튼 글자) → PATCH 본문 → 결과 모달(Esc 로 안 닫힘),
     거절 → 위험 확인 → Esc → 쓰기 없음, LDAP 본인 · 내장 계정 행 잠금 · 검색 · 역할 변경 취소 → 되돌림 · 비밀번호 모달 검증 ·
     내장 uid 추가 막힘 · 삭제 확인 → DELETE 1번(가로챔), 탭 권한 행렬 6행 · admin 행 잠금 · 저장 → 확인 → 취소 → POST 0, 사용자 탭 편집 모달
 33. 콘솔 권한 security(가짜 /auth/me): 하위 탭 2개(가입 요청 · 탭 권한), 승인 역할에 admin 없음(D2), LDAP · 열람 역할 · 계정 수집 요청 0번
 34. 콘솔 권한 영어: 하위 탭 · th · 제목 · 버튼 · 라벨 · 배지 · 검색 placeholder · 승인 모달에 한글 없음
 35. 자산 저장 흐름(8단계, 쓰기는 page.route 가 로컬 응답): 조치 계획 본문 3필드 · M4 유지, 일괄 2건 = PUT 2번, 예외 해제 확인 [취소]→DELETE 0 · [확인]→1,
     위험 평가 본문 8필드 · 목록 호스트 유지(B4), 담당자 저장에 숨긴 줄 키 없음(B17 · PC 는 분류 · 중요도도), DoA {doa}, 새로고침 {source} + 결과 띠
 36. 자산 가짜 데이터: XSS(호스트명 · 담당자 · CVE · 패키지 · 계획 · 사유 · vuln_id), 25행 쪽 넘김 · 선택 유지 · 모두 선택 = 25, 조치 상태 배지,
     risk-summary 500 → 위험점수 '-', /assets 503 → 실패 띠 + [다시 시도] · 옛 표 유지
 37. 자산 영어: 하위 탭 · KPI · th · 버튼 · 선택지 · 매트릭스 · 모달 5종(위험 구간 제목 'Very high') · 상태 배지 'Online' 에 한글 없음(데이터 값 제외)
 38. 심사 준비 숫자 고정(9단계 S0): 링 = round(pass/total_checks×100)% · KPI 미조치 · 기한초과 = API · 미조치 행 수 = pending_count ·
     커버리지 lite/full/검토 완료 글자 = API · 초안 꼬리표 수 = reviewed 아닌 통제 수 (개편 전후 모두 통과해야 함)
 39. 심사 준비 할 일(S1): 하위 탭 6개 · 선택 1 · → / End / Home 키, 도넛 role=img, 미조치 첫 행 = API 첫 행 · 출처 칩 4 ·
     기한 지남 배지 수 = overdue_count(B4) · 쪽 넘김 · 정렬, 미조치 합계 타일 → dialog#pdca_do_modal → Esc, CSV 미리보기,
     히어로 · KPI · 할 일 패널 인라인 style · on* 0, 그린 뒤 하위 탭 · 모달이 /compliance/pdca 를 다시 받지 않음
 40. 심사 준비 역할(S2, 가짜 /auth/me): monitor · auditor = 탭 2개 · SoA · 카탈로그 숨김 · 증적 API(/compliance/soa · /controls/ ·
     /privacy/ · /gaps/ · /evidence) 요청 0번, security = 탭 6개 · 관리 바 · 수정/삭제 없음(can_edit=false 가짜) · 상태 폼 보임,
     admin = 관리 바 · 수정/삭제 단추 보임
 41. 심사 준비 카탈로그(S3, 쓰기는 page.route 가 로컬 응답): 행 펼침 aria-expanded · 상태 select label · 저장 → PUT 1번 · 본문 5필드 ·
     status 한국어 원문 · 행 배지 control:부분이행 · 트리 다시 받지 않음, 증적 모달(가짜 기록: <img onerror> · javascript: 참조) →
     글자로만 · https 만 링크, 삭제 → 위험 확인 → Esc → DELETE 0, 빈 제목 → 요청 0 · aria-invalid, 기록 → POST 1 · 상세 다시 받음(B12),
     통제 삭제 확인 → Esc → DELETE 0, window.alert/confirm/prompt 0
 42. 심사 준비 증적 점검(S4, 가짜 GET): 신선도 배지 5종, 감사 표본은 세그먼트만으로 POST 0 · [표본 뽑기] 뒤 1번 · 본문 조건 그대로,
     Gap 3구획 배지 · XSS 없음, 월별 변경 label · 달 바꿈 → ?month= · 상태 코드 번역
 43. 심사 준비 개인정보 · 코드 리뷰(S5, 가짜 GET · 쓰기 가로챔): 흐름표 배지 2종 · SVG · 요약 KPI · XSS 없음, [확인] → POST {action:'confirm'},
     담당자만 바꿈 → POST {assignee}, 하위 탭 6개(처리업무 · 외부 수신자 · 대조 · 패키지 · 기준) 오가도 흐름표 유지 · 서버 note 보임,
     빈 처리방침은 대조 결과 없음, 리셋 확인(행 수) → Esc → 요청 0, 스캔 이력 scan:varies 1 · 이전 실행 접이 · javascript: 링크 0 ·
     악성 repo 로 scan-diff?repo= 정확히, 토큰 type=password · 요청 뒤 비움, 인라인 style · on* 0
 44. 심사 준비 영어(S6): mori_lang=en, 탭 6개 · 세그먼트 · 개인정보 하위 탭을 돌며 KPI · th · 배지 · 탭 · 단추 · summary · label · 제목에 한글 없음(데이터 값 제외)
 45. 슬라이드 패널(공용 부품 2차, /design/components): [상세] → .ui-panel.is-open(마크업 aside 는 div 로 바뀜) · role=dialog · aria-modal · 제목에 초점 ·
     ↓ 로 다음 항목(제목 바뀜) · Esc 닫힘 → 연 단추로 초점 복귀 · inert, 폭 손잡이 ← → +40px → 새로 열어도(새로고침 뒤) 같은 폭(localStorage),
     guard: 칸을 고치고 Esc → 확인창(dialog.ui-modal.danger) · 패널 유지 → 확인창 Esc 는 확인창만 닫음 → 다시 Esc → [버리고 닫기] → 닫힘,
     모달이 열려 있으면 패널을 열지 않음, 390px 에서는 전체 폭, 독 막대에 패널 단추(aria-pressed) · 질의 자리 · 도움말
 46. 패널 + 셸(/ui · /admin): MoriUI.panel.define 로 만든 패널의 딤 왼쪽 = LNB 오른쪽(펼침 240 · 접힘 64), 독 단추 생김,
     다른 탭으로 가면 패널이 닫힘(같은 탭 다시 그리기는 그대로)
 47. 계정 메뉴(/ui · /admin 공용 한 벌): 같은 마크업(아바타 · 이름 · ▾), 누름 → aria-expanded=true · 메뉴 안 초점 · 역할 칩,
     ↓ 로 다음 항목, Esc → 닫힘 · 단추로 초점, 바깥 누름 → 닫힘, 테마 메뉴를 열면 계정 메뉴가 닫힘, 언어 KO/EN 누름은 메뉴를 닫지 않음
 60. 콘솔 패널(Phase B): 진단 독(점 = 오래됨 · aria-pressed · Esc · 초점 복귀) · 도움말 서랍(용어) · 온보딩 접힘 기억 + 다음 할 일 띠 ·
     설정 하위 탭별 독 자리(가이드 = 미리보기, 개발 도구 = 요청 · 응답) · 미리보기 마크다운(.ui-prose · <script> 없음)
 61. 콘솔 행렬(Phase B, 가로채기): 칸(40px) 누르기 · 바뀐 칸 테두리 + 점 · [되돌리기] 확인(Esc 취소 → 그대로) · 저장 확인 배지 · 영향 인원 ·
     첫 열 sticky · 사용자별 탭 3열 · 계정 정책 세그먼트 · [되돌리기] 같은 조건
 62. 콘솔 모바일(390): 자산 · 감사 로그 · 가입 요청 표 = 카드 목록(가로 넘침 0), 로그 행 → 전체 폭 패널
 63. 콘솔 읽기 전용(helpdesk 가짜 /auth/me): 자산 쓰기 단추 · 동작 열 없음(UI 만)
 48. 미리보기 맥락(R10): /design/components 의 부품 계산 스타일(.ui-btn · .ui-table th · .ui-badge · .ui-alert · .ui-empty)이
     ?ctx=ui · ?ctx=admin(실제 쪽 CSS 포함)에서도 같다 — 다르면 legacy 누수
 50. /ui 슬라이드 패널(Phase B): 알림 분류 행 → `alert` 패널(aria-current) · ↓ 다음 경보 · 고친 메모 guard(계속 고치기 / 버리기) · [저장 후 다음],
     인시던트 ↓, 취약점 패널 [조치 ▾] 메뉴(Esc 는 메뉴만) → M6 모달이 패널 위 한 층(Esc: 모달 → 패널)
 51. 독 [질의](FAB 없음, 모든 탭) → NLQ 패널 · [예시 ▾] 팝오버(↓ Enter 로 채움 · Esc 는 메뉴만), 독 [도움말] · [집계 기준 자세히] → 서랍의 그 절,
     홈 [패널 편집] · 업데이트 시각은 상단 바(홈에서만)
 52. 390px: 알림 분류 · 위험 TOP 카드 목록(행 grid · [처리] 화면 안), 행 → 전체 폭 패널
 53. 영어: 경보 · 호스트 · NLQ(예시 포함) · 도움말 패널에 한글 없음(데이터 값 제외)

MORI_LOCAL_SRC=1 이면 /ui · /admin · /design/components 와 /static/* 아래 **작업 트리에 있는 파일 모두**(새로 생긴 JS 포함)를
작업 트리 것으로 바꿔 준다(서버를 다시 만들기 전에 미리 확인하는 용도. 작업 트리에 없는 정적 파일과 API 는 떠 있는 서버에서 받는다).

데이터를 바꾸지 않는다 (저장 · 상태 변경 · 생성 버튼은 누르지 않거나, 빈 제목 검증만 확인).
POST/PUT/PATCH/DELETE 요청(로그인 · 탭 전환 감사 로그 제외)이 나가면 실패로 친다.
계정 시나리오(17 · 18)의 쓰기는 page.route 가 브라우저 안에서 응답하므로 서버에 닿지 않는다 — 그 요청만 예외로 세고(기록과 대조),
가로채지 못한 쓰기는 그대로 실패다.

실행 (플레이라이트 이미지 — 브라우저 포함, python 바인딩만 설치):
  docker run --rm --add-host=host.docker.internal:host-gateway -v "$PWD":/app -w /app \\
    -e MORI_BASE_URL=http://host.docker.internal:18000 -e MORI_USER=admin -e MORI_PASSWORD=1234 \\
    mcr.microsoft.com/playwright/python:v1.47.0-jammy \\
    bash -c 'pip install -q playwright==1.47.0; python scripts/ui_scenarios_check.py'

종료코드 0 = 모든 시나리오 통과, 1 = 하나라도 실패 (pageerror · 예상 밖 console error · 단언 실패).
계정은 데모 계정만 쓴다 (운영 계정 · 비밀번호를 넣지 말 것).
"""
from __future__ import annotations

import json
import os
import re
import sys
import traceback
from urllib.parse import urlsplit

from _headless_common import BASE, PASSWORD, STATIC_JS, USER
from playwright.sync_api import sync_playwright

HOST = BASE.split("://", 1)[1].split("/", 1)[0].split(":")[0]
HANGUL = re.compile(r"[가-힣]")
TIMEOUT = 15000

# 데모에 외부 소스(Wazuh/Zabbix 등)가 없을 때 생기는 네트워크 실패는 예상된 것 — 앱 JS 오류만 잡는다
_EXPECTED_CONSOLE = re.compile(
    r"Failed to load resource|net::ERR_|the server responded with a status of (4\d\d|5\d\d)",
    re.I,
)


_ALLOWED_POST = ("/admin/action-audit-log",)
LOCAL_SRC = os.getenv("MORI_LOCAL_SRC", "").strip().lower() in ("1", "true", "yes", "on")
_STATIC_DIR = STATIC_JS.parent      # /static/<경로> → 작업 트리 src/mori_soc/api/static/<경로> (파일이 있으면 무엇이든)
_MIME = {".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml",
         ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json", ".woff2": "font/woff2"}


def _install_local_src(page, theme: str | None) -> None:
    """작업 트리의 템플릿 · 정적 파일로 바꿔 끼운다 (MORI_LOCAL_SRC=1). API 요청은 건드리지 않는다."""
    sys.path.insert(0, str(_STATIC_DIR.parents[2]))
    from mori_soc.api.templates.dashboard import render_user_dashboard_html
    from mori_soc.api.templates.design_preview import render_design_preview_html

    def _static(route) -> None:
        f = _STATIC_DIR / urlsplit(route.request.url).path[len("/static/"):]
        if f.is_file():
            route.fulfill(status=200, content_type=_MIME.get(f.suffix, "application/octet-stream"), body=f.read_bytes())
        else:
            route.continue_()

    kw = {"theme": theme} if theme else {}
    page.route(lambda u: urlsplit(u).path.startswith("/static/"), _static)
    page.route(lambda u: urlsplit(u).path == "/ui", lambda route: route.fulfill(
        status=200, content_type="text/html; charset=utf-8",
        body=render_user_dashboard_html(show_admin=True, show_accounts=True, **kw)))
    from urllib.parse import parse_qs

    def _design(route) -> None:   # ?ctx=ui|admin 도 작업 트리 템플릿으로 (R10 맥락 미리보기)
        q = parse_qs(urlsplit(route.request.url).query)
        route.fulfill(status=200, content_type="text/html; charset=utf-8",
                      body=render_design_preview_html(ctx=(q.get("ctx") or [""])[0], **kw))
    page.route(lambda u: urlsplit(u).path == "/design/components", _design)
    # 7단계 — 관리자 콘솔도 작업 트리 템플릿으로 (데모 계정은 admin 이라 계정 메뉴도 켠다)
    from mori_soc.api.templates.console import render_query_console_html
    page.route(lambda u: urlsplit(u).path == "/admin", lambda route: route.fulfill(
        status=200, content_type="text/html; charset=utf-8",
        body=render_query_console_html(show_admin=True, show_accounts=True, **kw)))


class Check(AssertionError):
    pass


def expect(cond: bool, msg: str) -> None:
    if not cond:
        raise Check(msg)


class Session:
    """시나리오 하나 = 새 브라우저 컨텍스트 (localStorage · 쿠키 격리) + 로그인."""

    def __init__(self, browser, lang: str = "ko", theme: str | None = None,
                 viewport: tuple[int, int] = (1440, 900)):
        # bypass_csp: playwright 의 wait_for_function(문자열 조건)은 페이지 안에서 eval 을 써서 CSP 에 막힌다.
        # 앱 자체의 CSP 위반은 시나리오 64(csp) 가 CSP 를 켠 채로 따로 본다.
        self.ctx = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]}, locale="ko-KR",
                                       bypass_csp=True)
        cookies = [{"name": "mori_lang", "value": lang, "domain": HOST, "path": "/"}]
        if theme:
            cookies.append({"name": "mori_theme", "value": theme, "domain": HOST, "path": "/"})
        self.ctx.add_cookies(cookies)
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(TIMEOUT)
        self.errors: list[str] = []
        self.local_writes = None      # 가로챈(서버에 안 닿는) 쓰기 판별 함수 — _AccountsMock.install 이 넣는다
        self.local_write_seen = 0
        self.page.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        self.page.on("console", self._on_console)
        self.page.on("request", self._on_request)
        r = self.page.request.post(f"{BASE}/auth/login", data={"username": USER, "password": PASSWORD})
        expect(r.ok, f"login failed: HTTP {r.status}")
        if LOCAL_SRC:
            _install_local_src(self.page, theme)

    def _on_console(self, m) -> None:
        if m.type == "error" and not _EXPECTED_CONSOLE.search(m.text):
            self.errors.append(f"console.error: {m.text}")

    def _on_request(self, req) -> None:
        # 탭 전환 감사 로그(logUserAction)는 앱이 원래 남기는 기록 — 데이터 변경으로 보지 않는다
        if req.method in ("GET", "HEAD", "OPTIONS") or req.url.endswith(_ALLOWED_POST):
            return
        if self.local_writes and self.local_writes(req):
            self.local_write_seen += 1   # page.route 가 로컬에서 응답 — 시나리오 끝에 기록 수와 대조
            return
        self.errors.append(f"mutating request sent: {req.method} {req.url}")

    def open_ui(self, hash_: str = "") -> None:
        self.page.goto(f"{BASE}/ui{hash_}", wait_until="networkidle")
        self.page.wait_for_function("typeof switchTab === 'function' && !!window.MoriUI")

    def open_admin(self, hash_: str = "") -> None:
        self.page.goto(f"{BASE}/admin{hash_}", wait_until="networkidle")
        self.page.wait_for_function("typeof switchAdminTab === 'function' && !!document.getElementById('shell_side')")

    def tab(self, name: str) -> None:
        self.page.evaluate(f"switchTab('{name}')")

    def close(self) -> None:
        self.ctx.close()

    def assert_clean(self) -> None:
        expect(not self.errors, "; ".join(self.errors[:8]))


def _wait_table(page, sel: str) -> None:
    """표가 그려질 때까지 (불러오는 중 스켈레톤이 아닌 <table> 또는 빈/실패 상태)."""
    page.wait_for_function(
        """(sel) => { const el = document.querySelector(sel);
          return !!el && !!el.querySelector('table, .ui-empty, .ui-alert') && !el.querySelector('.ui-skeleton'); }""",
        arg=sel,
    )
    expect(page.locator(f"{sel} table").count() == 1,
           f"{sel}: no <table> rendered (inner: {page.inner_text(sel)[:160]!r})")


def _data_rows(page, sel: str):
    return page.locator(f"{sel} tbody tr[data-i]")


def _expect_value(page, sel: str, want: str, msg: str, timeout: int = 3000) -> None:
    """select · input 값이 want 가 될 때까지 기다린 뒤 단언한다.

    Esc 를 누르면 <dialog> 는 open 을 곧바로 떼지만 close 이벤트는 다음 태스크에 오므로, '열린 대화상자 없음'
    만 기다리면 앱이 close 에서 값을 되돌리기 전에 읽게 된다(경합) — 값 자체를 기다린다.
    """
    try:
        page.wait_for_function("([s, v]) => { const e = document.querySelector(s); return !!e && e.value === v; }",
                               arg=[sel, want], timeout=timeout)
    except Exception:  # noqa: BLE001 — 시간 초과면 아래 단언이 실제 값을 보여 준다
        pass
    got = page.eval_on_selector(sel, "e => e.value")
    expect(got == want, f"{msg} (value = {got!r}, expected {want!r})")


def _press_escape_closes(page, dialog_sel: str) -> None:
    """Esc 로 닫힘 — <dialog>(open) · 슬라이드 패널(.ui-panel.is-open, Phase B) 둘 다."""
    page.keyboard.press("Escape")
    page.wait_for_function("(s) => { const e = document.querySelector(s); return !(e.open || e.classList.contains('is-open')); }", arg=dialog_sel)


# Phase B — 읽기 · 행 상세 모달이 슬라이드 패널이 됐다(같은 id). 열림 = <dialog>.open 또는 .ui-panel.is-open
_OPEN_JS = "(id) => { const e = document.getElementById(id); return !!e && !!(e.open || e.classList.contains('is-open')); }"


def _wait_open(page, el_id: str) -> None:
    page.wait_for_function(_OPEN_JS, arg=el_id)


def _vuln_act(page, mode: str, nth: int = 0) -> None:
    """취약점 패널 행의 [조치 ▾] → 메뉴 항목(plan | exception). Phase B — 행마다 단추 둘 대신 메뉴 하나"""
    page.locator("#vuln_list_modal_body [data-vuln-menu]").nth(nth).click()
    page.locator(f'#vuln_act_menu [data-vuln-act="{mode}"]').click()


# ── 1. 알림 분류 ────────────────────────────────────────
def scenario_triage(browser) -> None:
    s = Session(browser)
    try:
        s.open_ui()
        s.tab("triage")
        page = s.page
        page.wait_for_function("document.querySelectorAll('#triage_summary [data-tfilter]').length >= 4")
        kpis = page.locator("#triage_summary button.ui-kpi[data-tfilter]")
        keys = [kpis.nth(i).get_attribute("data-tfilter") for i in range(kpis.count())]
        expect(keys == ["", "pending", "reviewing", "resolved"], f"#triage_summary data-tfilter keys = {keys}")

        _wait_table(page, "#triage_table")
        rows = _data_rows(page, "#triage_table")
        total = rows.count()
        expect(total > 0, "#triage_table: no data rows (demo should have alerts)")
        expect(page.locator("#triage_table tbody .ui-badge").count() > 0, "#triage_table: no .ui-badge in rows")

        # KPI 필터: 미확인 → 상태 열 배지가 모두 pending (구 'new' 허용)
        pending = page.locator('#triage_summary [data-tfilter="pending"]')
        pending.click()
        pending = page.locator('#triage_summary [data-tfilter="pending"]')  # 요약은 다시 그려짐
        expect(pending.get_attribute("aria-pressed") == "true",
               f'pending KPI aria-pressed = {pending.get_attribute("aria-pressed")!r} after click')
        # 상태 열 = 머리글 순서상 위치 (심각도 열의 '소스 해소' 배지와 구분)
        statuses = page.evaluate(
            """() => {
              const ths = [...document.querySelectorAll('#triage_table thead th')];
              const idx = ths.length - 2;  // 마지막은 '처리' 버튼 열
              return [...document.querySelectorAll('#triage_table tbody tr[data-i]')].map((tr) => {
                const b = tr.children[idx] && tr.children[idx].querySelector('.ui-badge');
                return b ? b.getAttribute('data-status') : null; });
            }"""
        )
        want = int((pending.locator(".v").text_content() or "0").strip() or 0)
        # 표는 쪽 나눔(기본 10행)이라 행 수 = min(KPI 값, 쪽 크기) — 비어 있지만 않으면 된다
        expect(want == 0 or len(statuses) > 0,
               f"pending filter: KPI says {want}, table shows {len(statuses)} rows")
        bad = [x for x in statuses if x not in ("triage:pending", "triage:new")]
        expect(not bad, f"pending filter: status badges not pending: {bad[:5]} (of {len(statuses)})")
        pending.click()
        pending = page.locator('#triage_summary [data-tfilter="pending"]')
        expect(pending.get_attribute("aria-pressed") == "false", "pending KPI did not reset on second click")
        expect((page.text_content("#triage_count") or "").strip() == "",
               f"#triage_count after reset = {page.text_content('#triage_count')!r} (expected empty)")

        # 검색: 첫 행의 호스트 이름으로 거른다
        host = page.evaluate(
            "() => (document.querySelector('#triage_table tbody tr[data-i] strong') || {}).textContent || ''"
        ).strip()
        expect(bool(host) and host != "-", f"first triage row has no hostname ({host!r})")
        page.fill("#triage_search", host)
        page.wait_for_function("/\\d+\\s*\\/\\s*\\d+/.test(document.getElementById('triage_count').textContent)")
        cnt = (page.text_content("#triage_count") or "").strip()
        m = re.fullmatch(r"(\d+)\s*/\s*(\d+)", cnt)
        expect(bool(m), f"#triage_count = {cnt!r} (expected 'n / m')")
        n, tot = int(m.group(1)), int(m.group(2))
        expect(1 <= n <= tot, f"#triage_count {cnt!r}: n out of range")
        page.fill("#triage_search", "zz-no-such-host-zz")
        page.wait_for_function("document.getElementById('triage_count').textContent.trim().startsWith('0')")
        expect(_data_rows(page, "#triage_table").count() == 0, "search for nonsense still shows rows")
        page.fill("#triage_search", "")
        page.wait_for_function("document.getElementById('triage_count').textContent.trim() === ''")

        # 행 클릭 → 처리 패널 `alert` (Phase B — 슬라이드 패널, 저장 · 상태 변경 없음). 초점은 패널 제목(↑/↓ 가 먹는 자리)
        _data_rows(page, "#triage_table").first.click()
        _wait_open(page, "triage_modal")
        expect(page.locator("div#triage_modal.ui-panel.is-open[role=dialog]").count() == 1, "#triage_modal is not an open .ui-panel")
        focused = page.evaluate("document.activeElement && document.activeElement.id")
        expect(focused == "triage_modal_title", f"focus after open = #{focused} (expected the panel title #triage_modal_title)")
        expect(page.locator('#triage_table tbody tr[aria-current="true"]').count() == 1, "opened alert row is not marked aria-current")
        _press_escape_closes(page, "#triage_modal")
        s.assert_clean()
    finally:
        s.close()


# ── 2. 인시던트 ─────────────────────────────────────────
def scenario_incidents(browser) -> None:
    s = Session(browser)
    try:
        s.open_ui()
        s.tab("incidents")
        page = s.page
        page.wait_for_function("document.querySelectorAll('#incident_summary [data-ifilter]').length >= 2")
        _wait_table(page, "#incidents_list")

        rows = _data_rows(page, "#incidents_list")
        if rows.count():
            rows.first.click()
            _wait_open(page, "incident_modal")
            expect(page.locator("div#incident_modal.ui-panel.is-open").count() == 1, "#incident_modal is not an open .ui-panel")
            page.wait_for_selector("#incident_modal .ui-desc")
            expect(page.locator("#incident_modal dl.ui-desc dt").count() > 0, "#incident_modal .ui-desc has no rows")
            _press_escape_closes(page, "#incident_modal")
        else:
            print("  (incidents: no rows — detail modal skipped)")

        page.click("#inc_new_btn")
        _wait_open(page, "incident_create_modal")
        page.fill("#inc_title", "")
        page.click("#create_incident")
        page.wait_for_selector("#incident_status .ui-alert")
        expect(page.evaluate("document.getElementById('incident_create_modal').open"),
               "create modal closed after empty-title submit")
        tone = page.get_attribute("#incident_status .ui-alert", "class") or ""
        expect("warning" in tone, f"#incident_status alert class = {tone!r} (expected warning)")
        _press_escape_closes(page, "#incident_create_modal")
        s.assert_clean()
    finally:
        s.close()


# ── 3. 영어 ─────────────────────────────────────────────
def scenario_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        s.open_ui()
        page = s.page
        page.reload(wait_until="networkidle")
        page.wait_for_function("typeof switchTab === 'function' && !!window.MoriUI")
        offenders: list[str] = []
        for tab, kpi_sel, table_sel in (("triage", "#triage_summary", "#triage_table"),
                                        ("incidents", "#incident_summary", "#incidents_list")):
            s.tab(tab)
            page.wait_for_function("(s) => document.querySelectorAll(s + ' .ui-kpi').length > 0", arg=kpi_sel)
            _wait_table(page, table_sel)
            texts = page.evaluate(
                "([k, t]) => [...document.querySelectorAll(k + ' .ui-kpi .k'), ...document.querySelectorAll(t + ' th')]"
                ".map((e) => e.textContent.trim())",
                [kpi_sel, table_sel],
            )
            offenders += [f"{tab}: {x!r}" for x in texts if HANGUL.search(x)]
        expect(not offenders, f"Hangul in EN th/KPI labels: {offenders[:10]}")
        s.assert_clean()
    finally:
        s.close()


# ── 4. 테마 ─────────────────────────────────────────────
def scenario_theme(browser) -> None:
    s = Session(browser, theme="teal")
    try:
        s.open_ui()
        page = s.page
        theme = page.evaluate("document.documentElement.dataset.theme")
        expect(theme == "teal", f"<html data-theme> = {theme!r} (expected 'teal')")
        primary = page.evaluate(
            "getComputedStyle(document.documentElement).getPropertyValue('--gr-primary').trim().toUpperCase()"
        )
        expect(primary == "#1B7C83", f"--gr-primary = {primary!r} (expected '#1B7C83')")
        s.assert_clean()
    finally:
        s.close()


# ── 5. 부품 미리보기 ───────────────────────────────────
def scenario_components(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        resp = page.goto(f"{BASE}/design/components", wait_until="networkidle")
        expect(resp is not None and resp.status == 200, f"/design/components HTTP {resp.status if resp else None}")
        page.wait_for_timeout(500)
        n = page.locator(".ui-badge").count()
        expect(n > 0, "/design/components: no .ui-badge rendered")
        s.assert_clean()
    finally:
        s.close()


# ── 앱 셸 공통 ─────────────────────────────────────────
def _shell_state(page, nav_sel: str, attr: str) -> dict:
    """지금 활성 메뉴 버튼 · 상단 제목 · 활성 패널."""
    return page.evaluate(
        """([nav, attr]) => {
          const act = [...document.querySelectorAll(nav + ' button.active')];
          const b = act[0];
          return {
            active: act.map((x) => x.getAttribute(attr)),
            current: [...document.querySelectorAll(nav + ' button[aria-current="page"]')].map((x) => x.getAttribute(attr)),
            label: b ? (b.querySelector('.sn-label') || {}).textContent.trim() : null,
            title: (document.getElementById('shell_title') || {}).textContent.trim(),
          };
        }""",
        [nav_sel, attr],
    )


def _expect_tab(page, nav_sel: str, attr: str, tab: str, panel_sel: str) -> None:
    st = _shell_state(page, nav_sel, attr)
    expect(st["active"] == [tab], f"{nav_sel} button.active [{attr}] = {st['active']} (expected [{tab!r}])")
    expect(st["current"] == [tab], f'{nav_sel} [aria-current="page"] = {st["current"]} (expected [{tab!r}])')
    expect(page.locator(panel_sel).count() == 1, f"{panel_sel} not found (panel for {tab!r} not active)")
    expect(page.locator(panel_sel).is_visible(), f"{panel_sel} is active but not visible")
    expect(bool(st["label"]) and st["title"] == st["label"],
           f"#shell_title = {st['title']!r} (expected .sn-label {st['label']!r}) on tab {tab!r}")


def _side_rect(page) -> dict:
    return page.evaluate("(() => { const r = document.getElementById('shell_side').getBoundingClientRect();"
                         " return {left: r.left, right: r.right}; })()")


# ── 6. 셸 데스크톱 ──────────────────────────────────────
def scenario_shell_desktop(browser) -> None:
    s = Session(browser)
    try:
        s.open_ui()
        page = s.page
        btns = page.locator("#main_tabs_nav button[data-tab]")
        tabs = [btns.nth(i).get_attribute("data-tab") for i in range(btns.count()) if btns.nth(i).is_visible()]
        expect(len(tabs) >= 2, f"#main_tabs_nav visible buttons = {tabs}")
        for tab in tabs:
            page.click(f'#main_tabs_nav button[data-tab="{tab}"]')
            _expect_tab(page, "#main_tabs_nav", "data-tab", tab, f"#tab_{tab}.tab-panel.active")

        page.wait_for_function("!document.getElementById('shell_other').hidden")  # admin 만 — dashboard.js 가 켬
        expect(page.locator("#shell_other").is_visible(), "#shell_other not visible for admin")
        hrefs = page.eval_on_selector_all("#shell_other a", "els => els.map((a) => a.getAttribute('href'))")
        expect(bool(hrefs) and all(re.fullmatch(r"/admin#[a-z_]+", h or "") for h in hrefs),
               f"#shell_other a[href] = {hrefs} (expected /admin#<tab>)")
        expect("/admin#overview" in hrefs, f"#shell_other has no /admin#overview link: {hrefs}")
        expect(not page.locator("#shell_burger").is_visible(), "#shell_burger visible at 1440px")
        s.assert_clean()
    finally:
        s.close()


# ── 7. 딥링크 ──────────────────────────────────────────
def scenario_deep_link(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        s.open_admin("#logs")
        page.wait_for_function("!!document.querySelector('#admin_tabs_nav [data-atab=logs].active')")
        _expect_tab(page, "#admin_tabs_nav", "data-atab", "logs", "#atab_logs.atab-panel.active")
        hrefs = page.eval_on_selector_all("#shell_other a", "els => els.map((a) => a.getAttribute('href'))")
        expect(bool(hrefs) and all(re.fullmatch(r"/ui#[a-z_]+", h or "") for h in hrefs),
               f"/admin #shell_other a[href] = {hrefs} (expected /ui#<tab>)")

        page.evaluate("location.hash = 'access'")
        page.wait_for_function("!!document.querySelector('#admin_tabs_nav [data-atab=access].active')")
        _expect_tab(page, "#admin_tabs_nav", "data-atab", "access", "#atab_access.atab-panel.active")

        s.open_ui("#incidents")
        page.wait_for_function("!!document.querySelector('#main_tabs_nav [data-tab=incidents].active')")
        _expect_tab(page, "#main_tabs_nav", "data-tab", "incidents", "#tab_incidents.tab-panel.active")
        s.assert_clean()
    finally:
        s.close()


# ── 8. 모바일 서랍 ─────────────────────────────────────
def scenario_shell_mobile(browser) -> None:
    s = Session(browser, viewport=(390, 844))
    try:
        s.open_ui()
        page = s.page
        r = _side_rect(page)
        expect(r["right"] <= 0, f"#shell_side closed rect right = {r['right']} (expected <= 0, off-canvas)")
        expect(page.locator("#shell_burger").is_visible(), "#shell_burger not visible at 390px")
        expect(page.locator(".bottom-nav").is_visible(), ".bottom-nav not visible at 390px")

        page.click("#shell_burger")
        page.wait_for_function("document.getElementById('shell_side').getBoundingClientRect().left >= 0")
        expect(page.evaluate("document.body.classList.contains('shell-open')"), "body lacks .shell-open after burger click")
        exp = page.get_attribute("#shell_burger", "aria-expanded")
        expect(exp == "true", f"#shell_burger aria-expanded = {exp!r} after open (expected 'true')")
        expect(page.locator("#shell_backdrop").is_visible(), "#shell_backdrop not visible while drawer open")
        inside = page.evaluate("document.getElementById('shell_side').contains(document.activeElement)")
        expect(inside, f"focus after open is outside #shell_side: "
                       f"{page.evaluate('document.activeElement && document.activeElement.outerHTML.slice(0, 80)')}")

        page.keyboard.press("Escape")
        page.wait_for_function("document.getElementById('shell_side').getBoundingClientRect().right <= 0")
        expect(not page.evaluate("document.body.classList.contains('shell-open')"), "body still .shell-open after Escape")
        exp = page.get_attribute("#shell_burger", "aria-expanded")
        expect(exp == "false", f"#shell_burger aria-expanded = {exp!r} after Escape (expected 'false')")
        focused = page.evaluate("document.activeElement && document.activeElement.id")
        expect(focused == "shell_burger", f"focus after Escape = #{focused} (expected #shell_burger)")

        page.click("#shell_burger")
        page.wait_for_function("document.getElementById('shell_side').getBoundingClientRect().left >= 0")
        cur = _shell_state(page, "#main_tabs_nav", "data-tab")["active"]
        target = "incidents" if cur != ["incidents"] else "triage"
        page.click(f'#main_tabs_nav button[data-tab="{target}"]')
        page.wait_for_function("document.getElementById('shell_side').getBoundingClientRect().right <= 0")
        expect(not page.evaluate("document.body.classList.contains('shell-open')"),
               "body still .shell-open after clicking a nav button")
        _expect_tab(page, "#main_tabs_nav", "data-tab", target, f"#tab_{target}.tab-panel.active")
        expect(page.locator(".bottom-nav").is_visible(), ".bottom-nav not visible after drawer use")
        s.assert_clean()
    finally:
        s.close()


# ── 9. 셸 영어 ─────────────────────────────────────────
def scenario_shell_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page
        offenders: list[str] = []
        for path, opener in (("/ui", s.open_ui), ("/admin", s.open_admin)):
            opener()
            page.wait_for_timeout(300)  # i18n 적용 · syncTitle(load) 뒤
            texts = page.evaluate(
                """() => [['#shell_title', document.getElementById('shell_title')],
                          ...[...document.querySelectorAll('#shell_side .sn-label, #shell_side .shell-sec')].map((e) => ['.' + e.className.split(' ')[0], e])]
                   .map(([k, e]) => [k, e ? e.textContent.trim() : '<missing>'])"""
            )
            offenders += [f"{path} {k}: {t!r}" for k, t in texts if HANGUL.search(t) or t == "<missing>"]
        expect(not offenders, f"Hangul in EN shell labels: {offenders[:10]}")
        s.assert_clean()
    finally:
        s.close()


# ── 10. 가이드 ─────────────────────────────────────────
_GUIDE_BODY_READY = """() => { const b = document.getElementById('guide_content_body');
  return !!b && b.children.length > 0 && !b.querySelector('.ui-skeleton'); }"""


def _guide_state(page) -> dict:
    return page.evaluate(
        """() => {
          const tabs = [...document.querySelectorAll('#guide_sub_tabs [role="tab"]')];
          return {
            ids: tabs.map((b) => b.id),
            selected: tabs.filter((b) => b.getAttribute('aria-selected') === 'true').map((b) => b.id),
            focused: document.activeElement && document.activeElement.id,
            title: (document.getElementById('guide_content_title') || {}).textContent || '',
            html: (document.getElementById('guide_content_body') || {}).innerHTML || '',
          };
        }"""
    )


def _guide_body_hygiene(page, label: str) -> None:
    bad = page.evaluate(
        """() => { const b = document.getElementById('guide_content_body');
          return { styled: [...b.querySelectorAll('[style]')].map((e) => e.tagName + '[style=' + e.getAttribute('style') + ']').slice(0, 5),
                   scripts: b.querySelectorAll('script').length,
                   prose: !!b.closest('.ui-prose') }; }"""
    )
    expect(bad["prose"], f"{label}: #guide_content_body is not inside .ui-prose")
    expect(not bad["styled"], f"{label}: elements with style attribute in #guide_content_body: {bad['styled']}")
    expect(bad["scripts"] == 0, f"{label}: {bad['scripts']} <script> elements in #guide_content_body")


def scenario_guides(browser) -> None:
    s = Session(browser)
    try:
        s.open_ui()
        s.tab("guides")
        page = s.page
        role = page.get_attribute("#guide_sub_tabs", "role")
        expect(role == "tablist", f"#guide_sub_tabs role = {role!r} (expected 'tablist')")
        visible = page.evaluate("typeof _visibleGuideIds === 'function' ? _visibleGuideIds().length : null")
        expect(isinstance(visible, int) and visible >= 1, f"_visibleGuideIds().length = {visible!r} (expected >= 1)")
        page.wait_for_function("document.querySelectorAll('#guide_sub_tabs [role=\"tab\"]').length > 0")
        page.wait_for_function(_GUIDE_BODY_READY)
        st = _guide_state(page)
        expect(len(st["ids"]) == visible,
               f"#guide_sub_tabs [role=tab] count = {len(st['ids'])} (expected {visible} visible guides)")
        nbtn = page.locator("#guide_sub_tabs button[role='tab']").count()
        expect(nbtn == len(st["ids"]), f"#guide_sub_tabs: {len(st['ids'])} [role=tab] but {nbtn} are <button>")
        expect(len(st["selected"]) == 1, f'#guide_sub_tabs aria-selected="true" = {st["selected"]} (expected exactly one)')
        _guide_body_hygiene(page, f"guide {st['selected'][0]}")

        # ↓ 키: 다음 탭으로 선택 · 포커스 · 본문
        cur = st["selected"][0]
        page.focus(f"#{cur}")
        page.keyboard.press("ArrowDown")
        i = st["ids"].index(cur)
        want = st["ids"][(i + 1) % len(st["ids"])]
        page.wait_for_function(_GUIDE_BODY_READY)
        if len(st["ids"]) > 1:
            page.wait_for_function("(h) => document.getElementById('guide_content_body').innerHTML !== h", arg=st["html"])
        st2 = _guide_state(page)
        expect(st2["selected"] == [want], f"after ArrowDown on #{cur}: aria-selected = {st2['selected']} (expected [{want!r}])")
        expect(st2["focused"] == want, f"after ArrowDown on #{cur}: focus = #{st2['focused']} (expected #{want})")
        expect(len(st["ids"]) == 1 or st2["html"] != st["html"],
               f"after ArrowDown: #guide_content_body did not change (still {st['title']!r})")
        _guide_body_hygiene(page, f"guide {want}")

        if "guide_tab_zabbix_setup" in st["ids"]:
            if st2["selected"] != ["guide_tab_zabbix_setup"]:
                before = st2["html"]
                page.click("#guide_tab_zabbix_setup")
                page.wait_for_function("(h) => { const b = document.getElementById('guide_content_body');"
                                       " return b.innerHTML !== h && b.children.length > 0 && !b.querySelector('.ui-skeleton'); }",
                                       arg=before)
            z = page.evaluate(
                """() => { const b = document.getElementById('guide_content_body');
                  return { pre: b.querySelectorAll('pre.ui-code').length, headInPre: b.querySelectorAll('pre h2, pre h3').length }; }"""
            )
            expect(z["pre"] >= 1, f"zabbix_setup: #guide_content_body pre.ui-code count = {z['pre']} (expected >= 1)")
            expect(z["headInPre"] == 0, f"zabbix_setup: {z['headInPre']} h2/h3 inside <pre>")
            _guide_body_hygiene(page, "guide zabbix_setup")
        else:
            print("  (guides: zabbix_setup not visible — code-block check skipped)")
        s.assert_clean()
    finally:
        s.close()


# ── 11. 마크다운 안전 ───────────────────────────────────
def scenario_markdown_safety(browser) -> None:
    s = Session(browser)
    try:
        s.open_ui()
        page = s.page
        kind = page.evaluate("typeof renderMarkdownLite")
        expect(kind == "function", f"typeof renderMarkdownLite = {kind!r} on /ui (expected global function)")
        r = page.evaluate(
            """() => {
              const render = (md) => { const html = renderMarkdownLite(md); const d = document.createElement('div'); d.innerHTML = html; return [html, d]; };
              const out = {};
              let [h, d] = render('<script>alert(1)</script>');
              out.script = d.querySelectorAll('script').length; out.scriptHtml = h;
              [h, d] = render('[x](javascript:alert(1))');
              out.jsLinks = [...d.querySelectorAll('a')].map((a) => a.getAttribute('href') || '').filter((u) => /^\\s*javascript:/i.test(u));
              // 검토에서 나온 우회: 앞에 제어 문자(브라우저가 지우고 javascript: 로 해석) · 역슬래시(바깥 사이트) · 주소 안 코드
              out.badLinks = [];
              for (const md of ['[x](\\u0001javascript:alert(1))', '[x](\\tjavascript:alert(1))', '[x](\\\\\\\\example.org/p)', '[x](/\\\\evil.com)', '[x](//evil.com)', '[x](data:text/html,x)', '[x](`a`)']) {
                const [, dd] = render(md);
                for (const a of dd.querySelectorAll('a')) {
                  const u = new URL(a.getAttribute('href') || '', location.href);
                  if (u.origin !== location.origin || !/^https?:$/.test(u.protocol) || /[<>]/.test(a.getAttribute('href'))) out.badLinks.push(md + ' -> ' + a.getAttribute('href'));
                }
              }
              out.okLinks = ['[a](https://example.com/x)', '[a](/ui#triage)', '[a](#top)', '[a](./doc.md)'].map((md) => render(md)[1].querySelectorAll('a').length);
              out.jsHtml = h;
              [h, d] = render('```bash\\n# not heading\\necho hi\\n```');
              out.fencePre = d.querySelectorAll('pre').length; out.fenceH2 = d.querySelectorAll('h1, h2, h3').length; out.fenceHtml = h;
              [h, d] = render('| a | b |\\n|---|---|\\n| 1 | 2 |');
              out.table = d.querySelectorAll('table.ui-table').length; out.tableHtml = h;
              const big = ['# T', '## S', '- [x] done', '> quote', '`code`', '**b** _i_', '[ok](https://example.com)',
                           '<img src=x onerror=alert(1)>', '| a |\\n|---|\\n| 1 |', '```\\nx\\n```'].join('\\n\\n');
              [h, d] = render(big);
              out.styleAny = [out.scriptHtml, out.jsHtml, out.fenceHtml, out.tableHtml, h].filter((x) => /style\\s*=/i.test(x)).length;
              out.onAttr = [...d.querySelectorAll('*')].filter((e) => [...e.attributes].some((a) => /^on/i.test(a.name))).length;
              out.img = d.querySelectorAll('img').length;
              return out;
            }"""
        )
        expect(r["script"] == 0, f"renderMarkdownLite('<script>…'): {r['script']} <script> elements ({r['scriptHtml'][:120]!r})")
        expect(not r["jsLinks"], f"renderMarkdownLite('[x](javascript:…)'): <a href> = {r['jsLinks']} ({r['jsHtml'][:120]!r})")
        expect(not r["badLinks"], f"renderMarkdownLite 위험한 링크 통과: {r['badLinks']}")
        expect(r["okLinks"] == [1, 1, 1, 1], f"renderMarkdownLite 정상 링크가 안 만들어짐: {r['okLinks']}")
        expect(r["fencePre"] >= 1 and r["fenceH2"] == 0,
               f"fenced '# not heading': pre={r['fencePre']} headings={r['fenceH2']} ({r['fenceHtml'][:160]!r})")
        expect(r["table"] == 1, f"markdown table: table.ui-table count = {r['table']} ({r['tableHtml'][:160]!r})")
        expect(r["styleAny"] == 0, f"renderMarkdownLite output contains 'style=' in {r['styleAny']} cases")
        expect(r["onAttr"] == 0 and r["img"] == 0, f"raw <img onerror> passed through: on*={r['onAttr']} img={r['img']}")
        s.assert_clean()
    finally:
        s.close()


# ── 콘솔 공통 ──────────────────────────────────────────
def _wait_grid(page, sel: str) -> None:
    """MoriUI.table 이 그려질 때까지 — 표 · 빈 상태 · 실패 중 하나."""
    page.wait_for_function(
        """(sel) => { const el = document.querySelector(sel);
          return !!el && !!el.querySelector('table, .ui-empty, .ui-alert') && !el.querySelector('.ui-skeleton'); }""",
        arg=sel,
    )
    expect(page.locator(f"{sel} table.ui-table").count() == 1,
           f"{sel}: no table.ui-table rendered (inner: {page.inner_text(sel)[:160]!r})")


def _open_modals(page) -> int:
    return page.evaluate("document.querySelectorAll('dialog[open]').length")


# ── 12. 콘솔 이력 로그 ─────────────────────────────────
def scenario_console_logs(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        total_srv = None

        def _on_resp(resp):
            nonlocal total_srv
            if "/admin/logs" in resp.url and resp.request.method == "GET" and resp.ok:
                try:
                    d = resp.json()
                    total_srv = (int(d.get("total", len(d.get("logs") or []))), len(d.get("logs") or []))
                except Exception:  # noqa: BLE001
                    pass
        page.on("response", _on_resp)
        s.open_admin("#logs")
        page.wait_for_function("!!document.querySelector('#admin_tabs_nav [data-atab=logs].active')")
        _wait_grid(page, "#ulog_list")
        rows = _data_rows(page, "#ulog_list")
        expect(rows.count() >= 1, "#ulog_list: no data rows (demo should have log entries)")

        chips = page.evaluate(
            """() => [...document.querySelectorAll('#ulog_list tbody tr[data-i]')].map((tr) => {
                 const c = tr.children[1]; const ch = c && c.querySelector('.ui-chip');
                 return ch ? { cls: ch.className, style: ch.getAttribute('style'),
                               styled: c.querySelectorAll('[style]').length } : null; })"""
        )
        missing = sum(1 for c in chips if c is None)
        expect(missing == 0, f"#ulog_list category column: {missing}/{len(chips)} rows without .ui-chip")
        bad = [c for c in chips if c and (c["style"] or c["styled"] or re.search(r"\bt-\w+", c["cls"]))]
        expect(not bad, f"#ulog_list category chips with inline style / status tone: {bad[:3]}")

        # Phase B — 행 → 슬라이드 패널 `log` (모달 아님) · 제목에 초점 · ↓/↑ 로 다음/이전 행 · Esc → 닫힘 · 본 행으로 초점
        rows.first.click()
        _wait_panel(page, "log", True)
        expect(_open_modals(page) == 0, "log detail opened a modal (expected slide panel)")
        expect(page.locator("#ulog_panel dl.ui-desc dt").count() > 0, "log detail panel: no dl.ui-desc rows")
        st = _panel_state(page, "log")
        expect(st["focusIn"], f"log panel: focus not inside panel ({st})")
        t1 = page.text_content("#ulog_panel .p-title") or ""
        if rows.count() >= 2:
            page.focus("#ulog_panel .p-title")
            page.keyboard.press("ArrowDown")
            page.wait_for_function("(t) => document.querySelector('#ulog_panel .p-title').textContent !== t", arg=t1)
            cur = page.evaluate("document.querySelector('#ulog_list tbody tr.is-current')?.getAttribute('data-i')")
            expect(cur == "1", f"ArrowDown: current row data-i = {cur!r} (expected '1')")
            page.keyboard.press("ArrowUp")
            page.wait_for_function("(t) => document.querySelector('#ulog_panel .p-title').textContent === t", arg=t1)
        page.keyboard.press("Escape")
        _wait_panel(page, "log", False)
        page.wait_for_timeout(100)
        foc = page.evaluate("(() => { const a = document.activeElement; return !!a && a.matches('#ulog_list tbody tr[data-i]') ? a.getAttribute('data-i') : (a && a.outerHTML.slice(0, 80)); })()")
        expect(foc == "0", f"focus after Esc = {foc!r} (expected the viewed row data-i=0)")

        expect(total_srv is not None, "did not observe a successful GET /admin/logs response")
        total, shown = total_srv
        notice_visible = page.evaluate(
            "(() => { const n = document.getElementById('ulog_notice');"
            " return !!n && !!n.querySelector('.ui-alert') && n.getBoundingClientRect().height > 0; })()"
        )
        if total > shown:
            expect(notice_visible, f"#ulog_notice not visible though server total={total} > shown={shown}")
        else:
            expect(not notice_visible, f"#ulog_notice visible though server total={total} == shown={shown}")
        s.assert_clean()
    finally:
        s.close()


# ── 13. 콘솔 조치 ──────────────────────────────────────
def _sev_badges(page) -> list:
    return page.evaluate(
        "() => [...document.querySelectorAll('#admin_vuln_actions tbody tr[data-i] .ui-badge[data-status^=\"severity:\"]')]"
        ".map((b) => b.getAttribute('data-status'))"
    )


def scenario_console_remediation(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        s.open_admin("#remediation")
        page.wait_for_function("!!document.querySelector('#admin_tabs_nav [data-atab=remediation].active')")
        page.wait_for_function("document.querySelectorAll('#admin_rem_kpis button.ui-kpi').length > 0")
        _wait_grid(page, "#admin_vuln_actions")
        kp = page.evaluate(
            "() => [...document.querySelectorAll('#admin_rem_kpis button.ui-kpi')]"
            ".map((b) => [b.getAttribute('data-rf'), b.getAttribute('aria-pressed')])"
        )
        nopress = [k for k, a in kp if a not in ("true", "false")]
        expect(not nopress, f"#admin_rem_kpis buttons without aria-pressed: {nopress} (all: {kp})")
        expect(kp and kp[0][0] == "critical", f"#admin_rem_kpis first KPI data-rf = {kp[0][0] if kp else None!r} (expected 'critical')")
        expect(all(a == "false" for _, a in kp), f"#admin_rem_kpis initially pressed: {kp}")
        n_all = _data_rows(page, "#admin_vuln_actions").count()
        expect(n_all >= 1, "#admin_vuln_actions: no data rows (demo should have Critical/High vulns)")

        page.locator('#admin_rem_kpis [data-rf="critical"]').click()
        crit = page.locator('#admin_rem_kpis [data-rf="critical"]')
        expect(crit.get_attribute("aria-pressed") == "true",
               f"critical KPI aria-pressed = {crit.get_attribute('aria-pressed')!r} after click")
        want = int((crit.locator(".v").text_content() or "0").strip() or 0)
        badges = _sev_badges(page)
        expect(want == 0 or len(badges) > 0, f"critical filter: KPI says {want}, table shows {len(badges)} severity badges")
        bad = [b for b in badges if not (b.startswith("severity:CRITICAL") or b.startswith("severity:critical"))]
        expect(not bad, f"critical filter: non-critical severity badges {bad[:5]} (of {len(badges)})")

        page.locator('#admin_rem_kpis [data-rf="critical"]').click()
        crit = page.locator('#admin_rem_kpis [data-rf="critical"]')
        expect(crit.get_attribute("aria-pressed") == "false", "critical KPI did not reset on second click")
        n_back = _data_rows(page, "#admin_vuln_actions").count()
        expect(n_back == n_all, f"#admin_vuln_actions rows after reset = {n_back} (expected {n_all})")
        cnt = (page.text_content("#rem_count") or "").strip() if page.locator("#rem_count").count() else ""
        expect(cnt == "", f"#rem_count after reset = {cnt!r} (expected empty)")
        s.assert_clean()
    finally:
        s.close()


# ── 14. 콘솔 자산 ──────────────────────────────────────
_NATIVE_STUB = """
  window.__nativeCalls = [];
  window.confirm = function (m) { window.__nativeCalls.push(['confirm', String(m)]); return false; };
  window.prompt = function (m) { window.__nativeCalls.push(['prompt', String(m)]); return null; };
  window.alert = function (m) { window.__nativeCalls.push(['alert', String(m)]); };
"""


def scenario_console_assets(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        s.open_admin("#assets")
        page.wait_for_function("!!document.querySelector('#admin_tabs_nav [data-atab=assets].active')")
        _wait_grid(page, "#owners_list")
        expect(_data_rows(page, "#owners_list").count() >= 1, "#owners_list: no data rows (demo should have assets)")

        page.locator("#owners_list [data-own-act='edit']").first.click()
        _wait_open(page, "owner_edit_modal")
        ro = page.evaluate("document.getElementById('own_hostname').readOnly")
        expect(ro is True, f"#own_hostname readOnly = {ro!r} in edit modal (expected true)")
        _press_escape_closes(page, "#owner_edit_modal")

        # Phase B — 행 동작은 [수정] + ⋯ 메뉴(범위 태그 · 삭제). 메뉴: aria-expanded · Esc 로 닫고 단추로 초점
        more = page.locator("#owners_list [data-own-more]").first
        more.click()
        page.wait_for_function("document.querySelector('#owners_list [data-own-more]').getAttribute('aria-expanded') === 'true'")
        page.keyboard.press("Escape")
        page.wait_for_function("document.querySelector('#owners_list [data-own-more]').getAttribute('aria-expanded') === 'false'")
        expect(page.evaluate("document.activeElement === document.querySelector('#owners_list [data-own-more]')"), "Esc did not return focus to ⋯")
        more.click()
        host = page.locator("#owners_list [data-own-act='delete']").first.get_attribute("data-host")
        page.locator("#owners_list [data-own-act='delete']").first.click()
        page.wait_for_function("!!document.querySelector('dialog.ui-modal.danger[open]')")
        dtext = page.inner_text("dialog.ui-modal.danger[open]")
        expect(bool(host) and host in dtext, f"delete confirm dialog does not name host {host!r}: {dtext[:120]!r}")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal.danger')")
        page.wait_for_timeout(400)  # 혹시 나갈 DELETE 를 기다림
        calls = page.evaluate("window.__nativeCalls || []")
        expect(not calls, f"native window.confirm/prompt/alert called: {calls[:3]}")
        expect(_data_rows(page, "#owners_list").count() >= 1, "#owners_list emptied after cancelled delete")
        s.assert_clean()
    finally:
        s.close()


# ── 15. 영어 (4단계) ───────────────────────────────────
def scenario_step4_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page
        offenders: list[str] = []
        for tab, kpi_sels, table_sels in (("logs", [], ["#ulog_list"]),
                                          ("remediation", ["#admin_rem_kpis"], ["#admin_vuln_actions", "#admin_action_plans"]),
                                          ("assets", ["#scope_cov_box"], ["#owners_list"])):
            s.open_admin(f"#{tab}")
            page.wait_for_function(f"!!document.querySelector('#admin_tabs_nav [data-atab={tab}].active')")
            for t_sel in table_sels:
                _wait_grid(page, t_sel)
            for k_sel in kpi_sels:
                page.wait_for_function("(s) => document.querySelectorAll(s + ' .ui-kpi').length > 0", arg=k_sel)
            texts = page.evaluate(
                "([ks, ts]) => [...ks.flatMap((k) => [...document.querySelectorAll(k + ' .ui-kpi .k')].map((e) => [k + ' .k', e])),"
                " ...ts.flatMap((t) => [...document.querySelectorAll(t + ' th')].map((e) => [t + ' th', e]))]"
                ".map(([k, e]) => [k, e.textContent.trim()])",
                [kpi_sels, table_sels],
            )
            offenders += [f"#{tab} {k}: {t!r}" for k, t in texts if HANGUL.search(t)]
        s.open_ui()
        s.tab("guides")
        page.wait_for_function("document.querySelectorAll('#guide_sub_tabs [role=\"tab\"]').length > 0")
        labels = page.eval_on_selector_all("#guide_sub_tabs [role='tab']", "els => els.map((e) => e.textContent.trim())")
        offenders += [f"/ui #guide_sub_tabs: {t!r}" for t in labels if HANGUL.search(t)]
        expect(not offenders, f"Hangul in EN step-4 labels: {offenders[:10]}")
        s.assert_clean()
    finally:
        s.close()


# ── 계정 거버넌스 공통 (16–18) ─────────────────────────
_ACC_TABS = ["list", "trail", "approvals", "ip"]
_ACC_BOXES = {"list": "#acc_table", "trail": "#acc_trail", "approvals": "#acc_approvals", "ip": "#acc_ip_list"}
_ACC_FINDINGS = ["leaver", "orphan_priv", "builtin_admin", "unapproved_sudo", "dormant"]
_ACC_RAW = re.compile(r"\b(undefined|null|NaN)\b")
_XSS = '"><img src=x onerror=window.__xss=1>'
_EVIL_USER = "o'brien" + _XSS
_EVIL_HOST = "pc-o'hara" + _XSS
_ACC_SETTLED = """(boxes) => boxes.every((sel) => { const el = document.querySelector(sel);
  return !!el && !!el.querySelector('.ui-table, .ui-empty, .ui-alert') && !el.querySelector('.ui-skeleton'); })"""


def _acc_fake_overview() -> dict:
    """GET /accounts/overview 모양 (services/account_recon.reconcile + ip_list · dormant_days)."""
    def acc(host, htype, user, priv=False, sudo=False, in_dir=True, age=3, findings=(), disabled=False):
        return {"host_key": host, "host_type": htype, "username": user, "uid": 1000,
                "is_privileged": priv, "is_sudo": sudo, "disabled": disabled, "in_directory": in_dir,
                "last_login": None if age is None else "2026-01-01T00:00:00+00:00", "login_age_days": age,
                "pwd_last_change": "2025-06-01T00:00:00+00:00", "groups": ["sudo"] if sudo else [],
                "findings": list(findings)}
    a, b = "srv-web-01", _EVIL_HOST
    accounts = [
        acc(a, "server", "root", priv=True, sudo=True, in_dir=False, age=1, findings=("orphan_priv", "unapproved_sudo")),
        acc(a, "server", "deploy", priv=True, sudo=True, in_dir=False, age=2, findings=("unapproved_sudo",)),
        acc(a, "server", "alice", age=5),
        acc(a, "server", "bob", age=200, findings=("dormant",)),
        acc(a, "server", "carol", age=400, findings=("leaver", "dormant"), disabled=True),
        acc(a, "server", "dave", findings=("leaver",)),
        acc(a, "server", _EVIL_USER, priv=True, in_dir=False, findings=("orphan_priv",)),
        acc(a, "server", "erin", age=None),
        acc(b, "pc", "frank"),
        acc(b, "pc", "grace", age=120, findings=("dormant",)),
        acc(b, "pc", "heidi", priv=True, sudo=True, findings=("unapproved_sudo",)),
        acc(b, "pc", "ivan", findings=("leaver",)),
        acc(b, "pc", "judy", age=95, findings=("dormant",)),
        acc(b, "pc", "mallory"),
    ]
    counts = {k: sum(1 for x in accounts if k in x["findings"]) for k in _ACC_FINDINGS}
    findings = {k: [{"host_key": x["host_key"], "host_type": x["host_type"], "username": x["username"],
                     "is_privileged": x["is_privileged"], "is_sudo": x["is_sudo"],
                     "login_age_days": x["login_age_days"]} for x in accounts if k in x["findings"]]
                for k in _ACC_FINDINGS}
    summary = {"hosts": 2, "servers": 1, "pcs": 1, "accounts": len(accounts),
               "privileged": sum(1 for x in accounts if x["is_privileged"]), "directory": 9,
               "flagged": sum(1 for x in accounts if x["findings"])}
    ip_list = [
        {"hostname": a, "primary_ip": "10.0.0.11", "host_id": "h-1", "status": "online",
         "team": "infra", "category": "web", "importance": "high"},
        {"hostname": _EVIL_HOST, "primary_ip": "10.0.0.12", "host_id": "h-2", "status": "offline",
         "team": "te'am" + _XSS, "category": "c'at" + _XSS, "importance": ""},
        {"hostname": "srv-db-01", "primary_ip": "10.0.0.13", "host_id": "h-3", "status": "",
         "team": "", "category": "", "importance": ""},
    ]
    return {"accounts": accounts, "findings": findings, "counts": counts, "summary": summary,
            "ip_list": ip_list, "dormant_days": 90}


def _acc_fake_approvals() -> list:
    def ap(id_, status, user, kind, host="", reason="", approver="", requested_by=""):
        return {"id": id_, "scope": "host" if host else "global", "host_key": host, "username": user, "kind": kind,
                "reason": reason, "approver": approver, "expires": "", "created_at": "2026-11-01T00:00:00+00:00",
                "status": status, "requested_by": requested_by}
    return [
        ap("ap-approved-1", "approved", "deploy", "sudo", host="srv-web-01", reason="배포 자동화", approver="admin"),
        ap("ap-pending-1", "pending", "heidi", "sudo", host=_EVIL_HOST, reason="it's needed" + _XSS, requested_by="infra'1" + _XSS),
        ap("ap-pending-2", "pending", _EVIL_USER, "account", reason="svc", requested_by="infra2"),
        ap("ap-rejected-1", "rejected", "mallory", "account", reason="no", approver="sec'1" + _XSS),
    ]


def _acc_fake_trail() -> dict:
    """GET /accounts/access-trail 모양 (loki_client.parse_access_entries)."""
    entries = []
    for i in range(12):
        entries.append({"time": f"2026-11-28 09:{i:02d}:00", "user": _EVIL_USER if i == 0 else f"user{i}",
                        "event": ["login", "sudo", "session_opened", "session_closed"][i % 4],
                        "detail": ("cmd'" + _XSS) if i == 1 else "",
                        "host": _EVIL_HOST if i == 2 else "srv-web-01",
                        "source_ip": f"10.0.1.{i}", "result": ["success", "fail", ""][i % 3]})
    return {"available": True, "entries": entries, "shown": len(entries),
            "selector": '{job="auth"}', "grafana_url": "http://grafana.invalid/explore"}


class _AccountsMock:
    """/accounts/* 를 브라우저 안에서 응답 — GET 은 가짜 JSON, 쓰기는 기록하고 가짜 상태만 바꾼다 (서버에 안 닿음)."""

    def __init__(self) -> None:
        self.overview = _acc_fake_overview()
        self.approvals = _acc_fake_approvals()
        self.trail = _acc_fake_trail()
        self.writes: list[tuple[str, str, str | None]] = []
        self.unknown_gets: list[str] = []

    @staticmethod
    def _is_acc(url: str) -> bool:
        return urlsplit(url).path.startswith("/accounts/")

    def install(self, s: Session) -> None:
        s.local_writes = lambda req: self._is_acc(req.url)
        s.page.route(self._is_acc, self._handle)

    def _json(self, route, body, status: int = 200) -> None:
        route.fulfill(status=status, content_type="application/json", body=json.dumps(body, ensure_ascii=False))

    def _handle(self, route) -> None:
        req = route.request
        path = urlsplit(req.url).path
        if req.method == "GET":
            if path == "/accounts/overview":
                return self._json(route, self.overview)
            if path == "/accounts/approvals":
                return self._json(route, {"approvals": self.approvals, "total": len(self.approvals),   # pending = 서버 값(metrics.pending_account_approvals)
                                          "pending": sum(1 for a in self.approvals if a.get("status") == "pending")})
            if path == "/accounts/access-trail":
                return self._json(route, self.trail)
            self.unknown_gets.append(path)
            return self._json(route, {"detail": "not mocked"}, 404)
        # 쓰기 — 절대 continue 하지 않는다
        self.writes.append((req.method, path, req.post_data))
        m = re.fullmatch(r"/accounts/approvals/([^/]+)(/approve|/reject)?", path)
        rec = next((a for a in self.approvals if m and a["id"] == m.group(1)), None)
        if req.method == "POST" and path == "/accounts/approvals":
            body = json.loads(req.post_data or "{}")
            rec = {"id": f"ap-new-{len(self.approvals)}", "scope": body.get("scope", "global"),
                   "host_key": body.get("host_key", ""), "username": body.get("username", ""),
                   "kind": body.get("kind", "account"), "reason": body.get("reason", ""), "approver": USER,
                   "expires": "", "created_at": "2026-11-28T00:00:00+00:00", "status": "approved", "requested_by": ""}
            self.approvals.append(rec)
            return self._json(route, rec)
        if rec and req.method == "POST" and m.group(2) == "/approve":
            rec["status"], rec["approver"] = "approved", USER
            return self._json(route, rec)
        if rec and ((req.method == "POST" and m.group(2) == "/reject") or (req.method == "DELETE" and not m.group(2))):
            self.approvals.remove(rec)
            return self._json(route, {"ok": True, "id": rec["id"]})
        return self._json(route, {"detail": "not mocked"}, 404)


def _acc_open(s: Session) -> None:
    """계정 탭을 열고 KPI · 표 4칸이 다 그려질 때까지."""
    s.open_ui()
    page = s.page
    page.wait_for_function("typeof _canViewAccounts === 'function' && _canViewAccounts()")
    s.tab("accounts")
    page.wait_for_selector("#tab_accounts.tab-panel.active", state="visible")
    page.wait_for_function("document.querySelectorAll('#acc_kpis .ui-kpi').length > 0")
    page.wait_for_function(_ACC_SETTLED, arg=list(_ACC_BOXES.values()))


def _acc_tab_state(page) -> dict:
    return page.evaluate(
        """() => {
          const tabs = [...document.querySelectorAll('#acc_sub_tabs [role="tab"]')];
          return {
            ids: tabs.map((b) => b.id),
            selected: tabs.filter((b) => b.getAttribute('aria-selected') === 'true').map((b) => b.id),
            tabindex0: tabs.filter((b) => b.tabIndex === 0).map((b) => b.id),
            controls: tabs.map((b) => b.getAttribute('aria-controls')),
            focused: document.activeElement && document.activeElement.id,
            shown: [...document.querySelectorAll('#tab_accounts [role="tabpanel"]')]
              .filter((p) => !p.hidden && p.getBoundingClientRect().height > 0).map((p) => p.id),
          };
        }"""
    )


def _acc_expect_tab(page, key: str, how: str) -> None:
    st = _acc_tab_state(page)
    expect(st["selected"] == [f"acc_tab_{key}"],
           f'{how}: #acc_sub_tabs aria-selected="true" = {st["selected"]} (expected [\'acc_tab_{key}\'])')
    expect(st["shown"] == [f"acc_panel_{key}"],
           f"{how}: visible [role=tabpanel] = {st['shown']} (expected ['acc_panel_{key}'])")


def _acc_raw_text(page, label: str) -> None:
    """#tab_accounts 어디에도 'undefined' · 'null' · 'NaN' 글자가 없어야 한다 (숨은 패널 포함)."""
    hits = page.evaluate(
        """() => { const out = []; const w = document.createTreeWalker(document.getElementById('tab_accounts'), NodeFilter.SHOW_TEXT);
          for (let n = w.nextNode(); n; n = w.nextNode()) {
            if (/\\b(undefined|null|NaN)\\b/.test(n.nodeValue)) {
              const p = n.parentElement, box = p.closest('[id]');
              out.push((box ? '#' + box.id : '?') + ' <' + p.tagName.toLowerCase() + '>: ' + n.nodeValue.trim().slice(0, 60));
            } }
          return out; }"""
    )
    expect(not hits, f"{label}: raw undefined/null/NaN text in #tab_accounts: {hits[:5]}")


def _acc_no_xss(page, where: str) -> None:
    page.wait_for_timeout(250)  # <img onerror> 는 비동기로 터진다
    r = page.evaluate(
        "() => ({ xss: typeof window.__xss, img: document.querySelectorAll('img[src=\"x\"]').length,"
        " on: document.querySelectorAll('[onerror]').length })"
    )
    expect(r["xss"] == "undefined", f"XSS at {where}: typeof window.__xss = {r['xss']!r} (expected 'undefined')")
    expect(r["img"] == 0 and r["on"] == 0,
           f"XSS at {where}: injected markup became elements — img[src=x]={r['img']} [onerror]={r['on']}")


def _acc_native_calls(page, where: str) -> None:
    calls = page.evaluate("window.__nativeCalls || []")
    expect(not calls, f"{where}: native window.confirm/prompt/alert called: {calls[:3]}")


# ── 16. 계정 빈 상태 (데모 실제 데이터) ────────────────
def scenario_accounts_empty(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        _acc_open(s)
        kp = page.evaluate(
            "() => [...document.querySelectorAll('#acc_kpis .ui-kpi')].map((b) => "
            "[(b.querySelector('.k') || {}).textContent || '', (b.querySelector('.v') || {}).textContent || ''])"
        )
        expect(len(kp) >= 7, f"#acc_kpis .ui-kpi count = {len(kp)} (expected >= 7: accounts · privileged · 4 findings · pending)")
        bad = [x for x in kp if not x[0].strip() or not re.fullmatch(r"\d+", x[1].strip())]
        expect(not bad, f"#acc_kpis tiles with empty label / non-numeric value: {bad[:4]}")
        fk = page.eval_on_selector_all("#acc_kpis [data-acc-filter]", "els => els.map((b) => b.getAttribute('data-acc-filter'))")
        expect(fk == ["", "privileged"] + _ACC_FINDINGS, f"#acc_kpis data-acc-filter keys = {fk}")

        role = page.get_attribute("#acc_sub_tabs", "role")
        expect(role == "tablist", f"#acc_sub_tabs role = {role!r} (expected 'tablist')")
        st = _acc_tab_state(page)
        want_ids = [f"acc_tab_{k}" for k in _ACC_TABS]
        expect(st["ids"] == want_ids, f"#acc_sub_tabs [role=tab] ids = {st['ids']} (expected {want_ids})")
        expect(st["controls"] == [f"acc_panel_{k}" for k in _ACC_TABS], f"#acc_sub_tabs aria-controls = {st['controls']}")
        expect(len(st["selected"]) == 1, f'#acc_sub_tabs aria-selected="true" = {st["selected"]} (expected exactly one)')
        expect(st["tabindex0"] == st["selected"], f"#acc_sub_tabs roving tabindex=0 on {st['tabindex0']} (expected {st['selected']})")
        _acc_expect_tab(page, "list", "initial")

        # → 키: 다음 탭으로 선택 · 포커스 · 패널 (끝에서 처음으로 돈다). 패널마다 표 또는 빈 상태/안내.
        page.focus("#acc_tab_list")
        for i, key in enumerate(_ACC_TABS):
            _acc_expect_tab(page, key, f"tab {key}")
            box = _ACC_BOXES[key]
            got = page.evaluate(
                "(sel) => { const el = document.querySelector(sel); return { table: el.querySelectorAll('.ui-table').length,"
                " empty: el.querySelectorAll('.ui-empty').length, alert: el.querySelectorAll('.ui-alert').length,"
                " skel: el.querySelectorAll('.ui-skeleton').length, text: el.textContent.trim().slice(0, 80) }; }", box)
            expect(got["skel"] == 0 and (got["table"] or got["empty"] or got["alert"]),
                   f"{box}: neither .ui-table nor empty-state/notice rendered ({got})")
            expect(page.locator(f"{box} .ui-table, {box} .ui-empty, {box} .ui-alert").first.is_visible(),
                   f"{box}: table/empty-state not visible on tab {key}")
            nxt = _ACC_TABS[(i + 1) % len(_ACC_TABS)]
            page.keyboard.press("ArrowRight")
            _acc_expect_tab(page, nxt, f"ArrowRight on #acc_tab_{key}")
            f = page.evaluate("document.activeElement && document.activeElement.id")
            expect(f == f"acc_tab_{nxt}", f"ArrowRight on #acc_tab_{key}: focus = #{f} (expected #acc_tab_{nxt})")
        page.keyboard.press("ArrowLeft")
        _acc_expect_tab(page, _ACC_TABS[-1], "ArrowLeft on #acc_tab_list")
        page.keyboard.press("Home")
        _acc_expect_tab(page, "list", "Home")
        # ↓ 는 가로 탭 목록이라 필수는 아님 — 동작만 알려 준다 (WAI-ARIA: 가로 tablist 는 ←/→)
        page.keyboard.press("ArrowDown")
        if _acc_tab_state(page)["selected"] != ["acc_tab_trail"]:
            print("  (accounts: ArrowDown does not move the horizontal tablist — ArrowRight/Left/Home/End do)")
        page.keyboard.press("Home")

        _acc_raw_text(page, "empty state")
        s.assert_clean()
    finally:
        s.close()


# ── 17. 계정 가짜 데이터 ───────────────────────────────
def scenario_accounts_fake(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        mock = _AccountsMock()
        mock.install(s)
        _acc_open(s)
        accounts = mock.overview["accounts"]
        total = len(accounts)
        for box in _ACC_BOXES.values():
            expect(page.locator(f"{box} table.ui-table").count() == 1,
                   f"{box}: no table.ui-table with fake data (inner: {page.evaluate('(s) => document.querySelector(s).textContent.slice(0, 120)', box)!r})")

        # XSS — 하위 탭을 하나씩 열어 본다
        for key in _ACC_TABS:
            page.click(f"#acc_tab_{key}")
            _acc_expect_tab(page, key, f"click #acc_tab_{key}")
            expect(_data_rows(page, _ACC_BOXES[key]).count() >= 1, f"{_ACC_BOXES[key]}: no data rows with fake data")
            _acc_no_xss(page, f"sub-tab {key}")
        _acc_raw_text(page, "fake data")
        tr = page.evaluate("() => [...document.querySelectorAll('#acc_trail tbody .ui-badge')].map((b) => b.getAttribute('data-status'))")
        expect("access:success" in tr and "access:fail" in tr, f"#acc_trail result badges data-status = {sorted(set(tr))} (expected access:success + access:fail)")
        apb = page.evaluate("() => [...document.querySelectorAll('#acc_approvals tbody .ui-badge')].map((b) => b.getAttribute('data-status'))")
        expect(sorted(apb) == ["approval:approved", "approval:pending", "approval:pending", "approval:rejected"],
               f"#acc_approvals status badges = {sorted(apb)}")
        page.click("#acc_tab_list")

        # KPI 값 = 가짜 데이터
        kv = page.evaluate("() => Object.fromEntries([...document.querySelectorAll('#acc_kpis [data-acc-filter]')]"
                           ".map((b) => [b.getAttribute('data-acc-filter'), b.querySelector('.v').textContent.trim()]))")
        want_kv = {"": str(total), "privileged": str(mock.overview["summary"]["privileged"]),
                   **{k: str(mock.overview["counts"].get(k, 0)) for k in _ACC_FINDINGS}}
        expect(kv == want_kv, f"#acc_kpis values = {kv} (expected {want_kv})")
        pend = (page.text_content('#acc_kpis [data-acc-goto="approvals"] .v') or "").strip()
        expect(pend == "2", f'#acc_kpis [data-acc-goto="approvals"] value = {pend!r} (expected \'2\' pending)')

        # 표 · 이상 배지 · 쪽 넘김 (14행 > 10)
        rows = _data_rows(page, "#acc_table")
        expect(rows.count() == 10, f"#acc_table page 1 rows = {rows.count()} (expected 10 of {total})")
        nb = page.locator("#acc_table tbody .ui-badge[data-status^='account:']").count()
        expect(nb > 0, "#acc_table: no .ui-badge[data-status^='account:'] for findings")
        expect((page.text_content("#acc_count") or "").strip() == str(total),
               f"#acc_count = {page.text_content('#acc_count')!r} (expected {str(total)!r})")
        pager = page.locator("#acc_table nav.ui-pager")
        expect(pager.count() == 1 and pager.is_visible(), f"#acc_table .ui-pager not visible with {total} rows")
        page.locator("#acc_table .ui-pager .pages button[data-page='2']").first.click()
        page.wait_for_function("(document.querySelector('#acc_table tbody tr[data-i]') || {dataset: {}}).dataset.i === '10'")
        expect(_data_rows(page, "#acc_table").count() == total - 10,
               f"#acc_table page 2 rows = {_data_rows(page, '#acc_table').count()} (expected {total - 10})")
        _acc_no_xss(page, "accounts page 2")
        seen = page.evaluate("() => document.querySelector('#acc_table tbody').textContent")  # 2쪽 = 나쁜 호스트 이름 행
        expect(_XSS in seen, "#acc_table page 2: hostile hostname not shown as literal text")
        page.locator("#acc_table .ui-pager .pages button[data-page='1']").first.click()
        page.wait_for_function("document.querySelector('#acc_table tbody tr[data-i]').dataset.i === '0'")

        # 이상 KPI → aria-pressed + 그 이상만 → 다시 누르면 해제
        for kind in _ACC_FINDINGS:
            sel = f'#acc_kpis [data-acc-filter="{kind}"]'
            want = mock.overview["counts"][kind]
            page.click(sel)
            ap = page.get_attribute(sel, "aria-pressed")   # KPI 는 다시 그려진다
            expect(ap == "true", f"{sel} aria-pressed = {ap!r} after click (expected 'true')")
            pressed = page.eval_on_selector_all("#acc_kpis [aria-pressed='true']", "els => els.map((b) => b.getAttribute('data-acc-filter'))")
            expect(pressed == [kind], f"#acc_kpis pressed = {pressed} (expected [{kind!r}])")
            per_row = page.evaluate(
                "() => [...document.querySelectorAll('#acc_table tbody tr[data-i]')].map((tr) =>"
                " [...tr.querySelectorAll('.ui-badge')].map((b) => b.getAttribute('data-status')))")
            expect(len(per_row) == want, f"{kind} filter: #acc_table rows = {len(per_row)} (expected {want})")
            miss = [r for r in per_row if f"account:{kind}" not in r]
            expect(not miss, f"{kind} filter: rows without .ui-badge[data-status='account:{kind}']: {miss[:3]}")
            cnt = (page.text_content("#acc_count") or "").strip()
            expect(cnt == f"{want} / {total}", f"{kind} filter: #acc_count = {cnt!r} (expected '{want} / {total}')")
            sv = page.input_value("#acc_filter_finding")
            expect(sv == kind, f"{kind} filter: #acc_filter_finding value = {sv!r}")
            page.click(sel)
            ap = page.get_attribute(sel, "aria-pressed")
            expect(ap == "false", f"{sel} aria-pressed = {ap!r} after second click (expected 'false')")
            expect(_data_rows(page, "#acc_table").count() == 10 and (page.text_content("#acc_count") or "").strip() == str(total),
                   f"{kind} filter reset: rows = {_data_rows(page, '#acc_table').count()}, #acc_count = {page.text_content('#acc_count')!r}"
                   f" (expected 10 rows, {str(total)!r})")

        # 검색
        for q, want in (("alice", 1), ("O'BRIEN", 1), ("onerror", 7), ("srv-web", 8), ("zz-no-such-zz", 0)):
            page.fill("#acc_search", q)
            n = _data_rows(page, "#acc_table").count()
            expect(n == want, f"search {q!r}: #acc_table rows = {n} (expected {want})")
            cnt = (page.text_content("#acc_count") or "").strip()
            expect(cnt == f"{want} / {total}", f"search {q!r}: #acc_count = {cnt!r} (expected '{want} / {total}')")
        expect(page.locator("#acc_table .ui-empty").count() == 1, "search with no match: no .ui-empty in #acc_table")
        _acc_no_xss(page, "search")
        page.fill("#acc_search", "")
        expect(_data_rows(page, "#acc_table").count() == 10, "search cleared: #acc_table did not return to 10 rows")

        # 승인 대장 — 쓰기는 모두 가로챔(기록). 서버에는 아무것도 안 간다.
        page.click('#acc_kpis [data-acc-goto="approvals"]')
        _acc_expect_tab(page, "approvals", "pending KPI click")
        expect(mock.writes == [], f"writes before any action: {mock.writes}")

        # 빈 username → 경고, 요청 없음
        for val in ("", "   "):
            page.fill("#acc_appr_user", val)
            page.fill("#acc_appr_reason", "should not be sent")
            page.click("#acc_appr_add")
            page.wait_for_selector("#acc_appr_notice .ui-alert")
            cls = page.get_attribute("#acc_appr_notice .ui-alert", "class") or ""
            expect("t-warning" in cls, f"empty username {val!r}: #acc_appr_notice .ui-alert class = {cls!r} (expected t-warning)")
            page.wait_for_timeout(300)
            expect(mock.writes == [], f"empty username {val!r}: write sent {mock.writes}")
            f = page.evaluate("document.activeElement && document.activeElement.id")
            expect(f == "acc_appr_user", f"empty username {val!r}: focus = #{f} (expected #acc_appr_user)")
        page.fill("#acc_appr_reason", "")
        expect(_open_modals(page) == 0, "empty username: a dialog opened")

        # 거절 → 위험 확인 → 취소
        page.click('#acc_approvals [data-appr-act="reject"][data-appr-id="ap-pending-2"]')
        page.wait_for_function("!!document.querySelector('dialog.ui-modal.danger[open]')")
        dtext = page.inner_text("dialog.ui-modal.danger[open]")
        expect("o'brien" in dtext and "<img" in dtext, f"reject dialog does not show the username as text: {dtext[:160]!r}")
        _acc_no_xss(page, "reject dialog")
        page.locator("dialog.ui-modal.danger[open] .m-foot [data-act='0']").click()
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.wait_for_timeout(400)
        expect(mock.writes == [], f"reject cancelled but write sent: {mock.writes}")

        # 삭제 → 위험 확인 → Esc
        page.click('#acc_approvals [data-appr-act="delete"][data-appr-id="ap-approved-1"]')
        page.wait_for_function("!!document.querySelector('dialog.ui-modal.danger[open]')")
        dtext = page.inner_text("dialog.ui-modal.danger[open]")
        expect("deploy" in dtext, f"delete dialog does not name the account 'deploy': {dtext[:160]!r}")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.wait_for_timeout(400)
        expect(mock.writes == [], f"delete dismissed with Escape but write sent: {mock.writes}")
        expect(_data_rows(page, "#acc_approvals").count() == 4, "#acc_approvals rows changed after cancelled reject/delete")

        # 승인 → 쓰기 정확히 1건, 대화상자 없음
        page.click('#acc_approvals [data-appr-act="approve"][data-appr-id="ap-pending-1"]')
        page.wait_for_selector("#acc_appr_notice .ui-alert.t-success")
        expect(_open_modals(page) == 0, "approve opened a dialog (expected none)")
        page.wait_for_selector('#acc_approvals [data-appr-act="delete"][data-appr-id="ap-pending-1"]')  # 다시 불러와 승인됨
        page.wait_for_timeout(400)
        got = [(m, p) for m, p, _ in mock.writes]
        expect(got == [("POST", "/accounts/approvals/ap-pending-1/approve")],
               f"approve: writes = {got} (expected exactly [('POST', '/accounts/approvals/ap-pending-1/approve')])")
        pend = (page.text_content('#acc_kpis [data-acc-goto="approvals"] .v') or "").strip()
        expect(pend == "1", f"after approve: pending KPI = {pend!r} (expected '1')")
        _acc_no_xss(page, "after approve")

        _acc_native_calls(page, "accounts")
        expect(s.local_write_seen == len(mock.writes),
               f"intercepted writes: browser sent {s.local_write_seen}, interceptor recorded {len(mock.writes)}")
        expect(not mock.unknown_gets, f"unmocked GET /accounts/* requests: {mock.unknown_gets}")
        s.assert_clean()
    finally:
        s.close()


# ── 18. 계정 영어 ──────────────────────────────────────
def scenario_accounts_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page
        mock = _AccountsMock()
        mock.install(s)
        _acc_open(s)
        for box in _ACC_BOXES.values():
            expect(page.locator(f"{box} table.ui-table").count() == 1, f"{box}: no table.ui-table with fake data (EN)")
        texts = page.evaluate(
            """() => { const q = (sel) => [...document.querySelectorAll(sel)].map((e) => [sel, e.textContent.trim()]);
              return [...q('#tab_accounts th'), ...q('#acc_kpis .ui-kpi .k'), ...q('#acc_kpis .ui-kpi .s'),
                      ...q('#acc_sub_tabs [role="tab"]'), ...q('#tab_accounts .ui-badge')]; }"""
        )
        counts = {}
        for k, _ in texts:
            counts[k] = counts.get(k, 0) + 1
        for sel in ("#tab_accounts th", "#acc_kpis .ui-kpi .k", '#acc_sub_tabs [role="tab"]', "#tab_accounts .ui-badge"):
            expect(counts.get(sel, 0) > 0, f"EN accounts: nothing matched {sel}")
        offenders = sorted({f"{k}: {t!r}" for k, t in texts if HANGUL.search(t)})
        expect(not offenders, f"Hangul in EN accounts labels: {offenders[:12]}")
        expect(mock.writes == [] and s.local_write_seen == 0, f"EN accounts: unexpected writes {mock.writes}")
        s.assert_clean()
    finally:
        s.close()


# ── 대시보드 홈 (19–21, #redesign-georu 6단계) ─────────────────────────
_HOME_COUNTED = ("/dashboard/evidence-gaps", "/vulnerabilities/risk-summary", "/accounts/overview", "/assets", "/dashboard/summary")
# auth.py DEFAULT_ROLE_PERMISSIONS 와 같은 값 — 서버가 실제로 주는 allowed_tabs 를 흉내낸다
_ROLE_TABS = {
    "security": ["dashboard", "triage", "incidents", "assets", "compliance", "guides"],
    "monitor": ["dashboard", "triage", "assets", "compliance", "guides"],
    "auditor": ["dashboard", "compliance", "guides"],
    "helpdesk": ["dashboard", "assets", "guides"],
    "user": ["dashboard", "assets", "guides"],
}


def _home_count_requests(s: Session) -> dict:
    """홈이 부르는 API 의 GET 횟수를 센다 (open_ui 전에 붙일 것)."""
    seen: dict[str, int] = {k: 0 for k in _HOME_COUNTED}

    def _on(req) -> None:
        path = urlsplit(req.url).path
        if req.method == "GET" and path in seen:
            seen[path] += 1

    s.page.on("request", _on)
    return seen


def _home_wait(page) -> None:
    """히어로 KPI 가 그려지고 상태 줄이 '요청 중' 을 벗어날 때까지."""
    page.wait_for_selector("#tab_dashboard.tab-panel.active", state="visible")
    page.wait_for_function("document.querySelectorAll('#security_hero_body .ui-kpi').length > 0")
    page.wait_for_function("!document.querySelector('#security_hero_body .ui-skeleton')")


def _home_state(page) -> dict:
    return page.evaluate(
        """() => { const q = (s) => [...document.querySelectorAll(s)];
          const hid = (id) => { const e = document.getElementById(id); return !e || e.classList.contains('hidden') || e.hidden || getComputedStyle(e).display === 'none'; };
          return {
            strip: q('#mori_state_strip_body .ui-kpi').map((e) => [e.querySelector('.k').textContent.trim(), e.querySelector('.v').textContent.trim()]),
            steps: q('#mori_setup_rail_body .ui-stepper > li').map((li) => li.className),
            current: q('#mori_setup_rail_body .ui-stepper > li[aria-current="step"]').length,
            hero: q('#security_hero_body .ui-kpi').map((e) => e.tagName),
            hero_kpi: q('#security_hero_body .ui-kpi').map((e) => [e.querySelector('.k').textContent.trim(), e.querySelector('.v').textContent.trim(), (e.querySelector('.s') || {}).textContent || '']),
            hero_text: (document.getElementById('security_hero_body') || {}).textContent || '',
            top_rows: q('#hero_top_list tbody tr[data-i]').length,
            risk_badges: q('#tab_dashboard [data-status^="risk:"]').length,
            hidden: Object.fromEntries(['mori_state_strip', 'mori_setup_rail', 'evidence_gap_card', 'acc_gov_dash_section', 'hero_goto_risk', 'shell_other'].map((i) => [i, hid(i)])),
            inline_hex: q('#tab_dashboard [style*="#"]').length,
            inline_on: q('#tab_dashboard [onclick], #tab_dashboard [onchange], #tab_dashboard [onkeydown]').length,
          }; }"""
    )


def scenario_dashboard_home(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        seen = _home_count_requests(s)
        s.open_ui()
        _home_wait(page)
        page.wait_for_function("document.querySelectorAll('#security_hero_body .ui-kpi').length >= 5")
        page.wait_for_function("document.querySelectorAll('#evidence_gap_box .ui-kpi').length > 0")
        first = dict(seen)
        gaps = page.request.get(f"{BASE}/dashboard/evidence-gaps").json()
        risk = page.request.get(f"{BASE}/vulnerabilities/risk-summary?source=trivy").json()
        st = _home_state(page)

        # ① 홈 위계(Phase B) — 상태 띠는 숨기고 KPI 한 줄(최대 5): 증적 공백(서버 total — B1) · 심사 준비 · 매우높음 위험 · 24h 경보 · Critical
        expect(st["hidden"]["mori_state_strip"] and not st["strip"], f"old state strip still rendered: {st['strip']}")
        expect(len(st["hero_kpi"]) == 5, f"home KPI row = {len(st['hero_kpi'])} tiles (expected 5): {st['hero_kpi']}")
        gap_shown = int(re.search(r"\d+", st["hero_kpi"][0][1]).group())
        expect(gap_shown == gaps["total"], f"gap tile shows {gap_shown}, server total = {gaps['total']} (gaps={gaps['gaps']})")
        expect("→" in st["hero_kpi"][0][2], f"setup CTA is not the gap tile's sub-line link: {st['hero_kpi'][0]!r}")
        expect(page.locator("#mori_state_cta .ui-btn").count() == 0, "separate CTA button still rendered")
        # ② 셋업 단계
        expect(len(st["steps"]) == 5, f".ui-stepper li = {len(st['steps'])} (expected 5)")
        todo = [c for c in st["steps"] if "done" not in c.split()]
        expect(st["current"] == (1 if todo else 0), f"aria-current=step count = {st['current']} (steps: {st['steps']})")
        # ③ 히어로 — KPI 5개 모두 버튼, 위험 TOP (위험도 = 색 배지 · 심각도 = 색 없는 CVSS 칩, '자동 제안' 칩 없음)
        expect(st["hero"] == ["BUTTON"] * 5, f"hero KPI tags = {st['hero']} (expected 5 buttons)")
        expect(page.locator("#hero_top_list tbody [data-status^='severity:']").count() == 0, "severity is still a coloured badge in Top risks")
        expect(page.locator("#hero_top_list tbody .ui-chip").count() == min(6, len(risk.get("items") or [])), "one CVSS chip per Top-risk row")
        want_rows = min(6, len(risk.get("items") or []))
        expect(st["top_rows"] == want_rows, f"#hero_top_list rows = {st['top_rows']} (expected {want_rows})")
        expect(not st["hidden"]["hero_goto_risk"], "#hero_goto_risk hidden for admin")
        expect(not st["hidden"]["evidence_gap_card"], "#evidence_gap_card hidden for admin")
        expect(page.locator("#evidence_gap_box .ui-kpi").count() == 8, "work-queue tiles != 8")
        if want_rows:
            page.locator("#hero_top_list tbody tr[data-i]").first.click()
            page.wait_for_function("getComputedStyle(document.getElementById('risk_modal')).display !== 'none'")
            page.evaluate("closeRiskModal()")
            page.wait_for_function("getComputedStyle(document.getElementById('risk_modal')).display === 'none'")
        # ④ 위험 구간 모달
        page.locator('#security_hero_body [data-risk-level="매우높음"]').click()
        _wait_open(page, "risk_bucket_modal")
        page.evaluate("closeRiskBucketModal()")
        page.wait_for_function(f"!({_OPEN_JS})('risk_bucket_modal')")
        # ⑧ 첫 로드의 요청 수 (B9 · B10) — 위에서 직접 부른 page.request 는 세지 않는다(page 의 request 이벤트가 아님)
        expect(first["/dashboard/evidence-gaps"] == 1, f"/dashboard/evidence-gaps fetched {first['/dashboard/evidence-gaps']}x on first load (expected 1)")
        expect(first["/vulnerabilities/risk-summary"] == 1, f"/vulnerabilities/risk-summary fetched {first['/vulnerabilities/risk-summary']}x (expected 1)")

        # ⑤ 패널 편집 — 저장 요청은 가로채서 200 (실제 저장 없음)
        posts: list[str] = []

        def _prefs(route) -> None:
            if route.request.method == "POST":
                posts.append(route.request.post_data or "")
                route.fulfill(status=200, content_type="application/json", body=route.request.post_data or "{}")
            else:
                route.continue_()

        is_prefs = lambda u: urlsplit(u).path == "/dashboard/preferences"  # noqa: E731
        s.local_writes = lambda req: is_prefs(req.url)
        page.route(is_prefs, _prefs)
        page.click("#panel_edit_toggle")      # 상단 바 화면 동작(Phase B) → 슬라이드 패널 `layout`
        _wait_open(page, "panel_edit_box")
        expect(page.get_attribute("#panel_edit_toggle", "aria-expanded") == "true", "#panel_edit_toggle aria-expanded != true")
        n_checks = page.locator("#panel_edit_box input[type=checkbox]").count()
        expect(n_checks == 16, f"panel editor checkboxes = {n_checks} (expected 16 = 7 cards + 9 panels)")
        infra = page.locator('#panel_edit_sections input[data-panel-key="infra_status"]')
        was_on = infra.is_checked()
        if was_on:            # 켜져 있던 사용자면 한 번 끄고 다시 켠다 (둘 다 가로챈 요청)
            infra.click()
            page.wait_for_timeout(700)
            posts.clear()
        infra.click()
        page.wait_for_timeout(900)      # 저장은 400ms 디바운스
        expect(len(posts) == 1, f"POST /dashboard/preferences sent {len(posts)}x for one toggle (expected 1)")
        body = json.loads(posts[0])
        expect(body.get("user_dashboard", {}).get("sections", {}).get("infra_status") is True, f"saved body lacks sections.infra_status=true: {posts[0][:200]}")
        page.keyboard.press("Escape")         # 패널 닫기 → 단추 상태도 맞춘다 (뒤 홈 화면은 딤 아래라 먼저 닫는다)
        page.wait_for_function(f"!({_OPEN_JS})('panel_edit_box')")
        expect(page.get_attribute("#panel_edit_toggle", "aria-expanded") == "false", "#panel_edit_toggle did not collapse")
        # ⑥ 인프라 12h — 고른 쪽 글자가 보여야 한다 (B2)
        page.wait_for_selector("#infra_status_section", state="visible")
        page.click("#infra_win_12")
        seg = page.evaluate(
            "() => { const b = document.getElementById('infra_win_12'), c = getComputedStyle(b);"
            " return [b.getAttribute('aria-pressed'), document.getElementById('infra_win_24').getAttribute('aria-pressed'), c.color, c.backgroundColor]; }"
        )
        expect(seg[0] == "true" and seg[1] == "false", f"infra segment aria-pressed = {seg[:2]}")
        expect(seg[2] != seg[3], f"selected segment text colour == background ({seg[2]})")
        expect(page.locator("#infra_status_body .ui-kpi").count() == 4, "#infra_status_body .ui-kpi != 4")
        # ⑦ 인라인 색 · 처리기 없음
        st = _home_state(page)
        expect(st["inline_hex"] == 0, f'#tab_dashboard [style*="#"] = {st["inline_hex"]}')
        expect(st["inline_on"] == 0, f"#tab_dashboard inline on* handlers = {st['inline_on']}")
        expect(s.local_write_seen == len(posts) + (1 if was_on else 0), f"intercepted writes {s.local_write_seen} != recorded {len(posts)}")
        s.assert_clean()
    finally:
        s.close()


def _fake_me(role: str, tabs: list):
    """/auth/me 의 실제 응답에서 role · allowed_tabs 만 바꿔 돌려주는 처리기 (인자가 하나여야 한다 — 둘이면 playwright 가 request 를 넘긴다)."""
    def _me(route) -> None:
        me = route.fetch().json()
        me["role"], me["allowed_tabs"] = role, tabs
        route.fulfill(status=200, content_type="application/json", body=json.dumps(me, ensure_ascii=False))
    return _me


def _strip_risk(node) -> None:
    """서버가 admin · security 밖 역할에 싣는 모양 그대로 — 행의 risk_score=None · risk_level=''(ctx.host_risk → views._risk_of)."""
    if isinstance(node, dict):
        if "risk_score" in node:
            node["risk_score"], node["risk_level"] = None, ""
        node = list(node.values())
    for v in node if isinstance(node, list) else ():
        _strip_risk(v)


def _as_unprivileged(route) -> None:
    """로그인은 admin 이라 서버가 위험점수를 싣는다 — /auth/me 만 바꾼 역할 시나리오에서는 그 역할이 실제로 받는 응답 모양으로 맞춘다
    (서버가 실제로 빼는지는 tests/test_metric_invariants.py::test_risk_fields_do_not_reach_other_roles 가 지킨다)."""
    data = route.fetch().json()
    _strip_risk(data)
    route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))


def scenario_dashboard_roles(browser) -> None:
    for role, tabs in _ROLE_TABS.items():
        s = Session(browser)
        try:
            page = s.page

            page.route(lambda u: urlsplit(u).path == "/auth/me", _fake_me(role, tabs))
            if role != "security":
                page.route(lambda u: urlsplit(u).path in ("/dashboard/summary", "/assets"), _as_unprivileged)
            seen = _home_count_requests(s)
            s.open_ui()
            page.wait_for_function(f"_currentUserRole === '{role}'")
            _home_wait(page)
            page.wait_for_timeout(400)
            st = _home_state(page)
            if role == "security":
                expect(st["hero"] == ["BUTTON"] * 5, f"[{role}] hero KPI tags = {st['hero']}")
                expect(not st["hidden"]["evidence_gap_card"], f"[{role}] work queue hidden")
                expect(not st["hidden"]["hero_goto_risk"], f"[{role}] #hero_goto_risk hidden")
                expect(st["hidden"]["shell_other"], f"[{role}] '관리 콘솔' menu (#shell_other) visible")
                expect(seen["/dashboard/evidence-gaps"] == 1, f"[{role}] evidence-gaps fetched {seen['/dashboard/evidence-gaps']}x")
            else:
                for i in ("mori_state_strip", "mori_setup_rail", "evidence_gap_card", "acc_gov_dash_section", "hero_goto_risk", "shell_other"):
                    expect(st["hidden"][i], f"[{role}] #{i} is visible (must be hidden)")
                # Phase B — 역할별 히어로: auditor = 심사 준비 · 24h 경보(내 서버 조치율 없음), 담당 서버가 없으면 안내 + [프로필 편집]
                expect(1 <= len(st["hero"]) <= 3, f"[{role}] hero KPI tiles = {st['hero']}")
                if role == "auditor":
                    expect(not any("내 서버" in k for k, _v, _s in st["hero_kpi"]), f"[auditor] '내 서버' tiles on the auditor hero: {st['hero_kpi']}")
                elif len(st["hero"]) == 1:
                    expect(page.locator("#security_hero_body [data-open-profile]").count() == 1, f"[{role}] no-assigned-servers hero lacks [프로필 편집]")
                expect(st["risk_badges"] == 0, f"[{role}] risk-level badges on home = {st['risk_badges']}")
                for path in ("/dashboard/evidence-gaps", "/vulnerabilities/risk-summary", "/accounts/overview"):   # (auditor 는 /compliance/pdca 를 받는다 — 심사 준비 칸)
                    expect(seen[path] == 0, f"[{role}] {path} requested {seen[path]}x (must be 0)")
            expect(st["inline_hex"] == 0 and st["inline_on"] == 0, f"[{role}] inline hex {st['inline_hex']} / on* {st['inline_on']}")
            s.assert_clean()
        finally:
            s.close()


def scenario_dashboard_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page

        def _prefs(route) -> None:      # GET 응답만 바꿔 패널 · 요약 카드를 모두 켠다 (저장하지 않음)
            if route.request.method != "GET":
                return route.continue_()
            data = route.fetch().json()
            ud = data.setdefault("user_dashboard", {})
            for grp in ("cards", "sections"):
                ud[grp] = {k: True for k in (ud.get(grp) or {})}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))

        page.route(lambda u: urlsplit(u).path == "/dashboard/preferences", _prefs)
        s.open_ui()
        _home_wait(page)
        for sel in ("#source_coverage .ui-table", "#latest_status .ui-table", "#risk_summary .ui-table",
                    "#recent_activity .ui-timeline, #recent_activity .ui-empty", "#overview_cards .ui-kpi",
                    "#security_hero_body .ui-kpi", "#infra_status_body .ui-kpi", "#fleet_status_body .ui-kpi, #fleet_status_body .ui-alert"):
            page.wait_for_selector(sel, state="visible")
        expect(page.locator("#overview_cards .ui-kpi").count() == 7, "summary cards != 7 with all cards on")
        expect(page.locator('#source_coverage [data-status^="collector:"]').count() >= 1, "no collector status badge in #source_coverage")
        expect(page.locator("#source_coverage .badge, #latest_status .badge").count() == 0, "legacy .badge left in home tables")
        page.click("#panel_edit_toggle")
        page.wait_for_selector("#panel_edit_box .ui-check", state="visible")
        sels = ["#panel_edit_box .ui-check", "#panel_edit_box h3", "#panel_edit_box .p-title", "#tab_dashboard .ui-kpi .k", "#tab_dashboard .ui-kpi .s", "#tab_dashboard th", "#tab_dashboard .ui-stepper .t",
                "#tab_dashboard .ui-stepper .s", "#tab_dashboard .ui-check", "#tab_dashboard .ui-badge", "#dashboard_status",
                "#tab_dashboard section h2", "#tab_dashboard h3", "#tab_dashboard .subtext", "#tab_dashboard .ui-btn",
                "#tab_dashboard .ui-seg button", "#tab_dashboard .dash-list-head", "#tab_dashboard .dash-links > span",
                "#tab_dashboard .dash-meta", "#mori_setup_note", "#mori_setup_pct", "#recent_activity .ui-chip", "#source_coverage .ui-chip"]
        texts = page.evaluate(
            "(sels) => sels.flatMap((k) => [...document.querySelectorAll(k)].filter((e) => e.offsetParent !== null).map((e) => [k, e.textContent.trim()]))", sels)
        offenders = [f"{k}: {t[:60]!r}" for k, t in texts if HANGUL.search(t)]
        expect(len(texts) > 60, f"too few home labels collected ({len(texts)}) — selectors stale?")
        expect(not offenders, f"Hangul on EN dashboard home: {offenders[:12]}")
        page.keyboard.press("Escape")
        page.wait_for_function(f"!({_OPEN_JS})('panel_edit_box')")
        # 요약 카드 → 상세 모달 (공용 .ui-modal + 표) → Esc
        for key in ("total_hosts", "critical_vulns", "sources_reporting", "ingested_records"):
            page.click(f'#overview_cards [data-overview-key="{key}"]')
            _wait_open(page, "overview_modal")
            page.wait_for_selector("#overview_modal_body .ui-table")
            m = page.evaluate(
                "() => [document.getElementById('overview_modal').className, document.getElementById('overview_modal_title').textContent,"
                " document.getElementById('overview_modal_copy').textContent, [...document.querySelectorAll('#overview_modal th')].map((e) => e.textContent.trim()).join(' | '),"
                " document.querySelectorAll('#overview_modal [style*=\"#\"]').length, !!document.querySelector('#overview_modal .p-head .x svg')]")
            expect("ui-panel" in m[0], f"overview_modal class = {m[0]!r} (Phase B — /ui 는 슬라이드 패널)")
            expect(m[1].strip() and not HANGUL.search(m[1] + m[2] + m[3]), f"[{key}] Hangul / empty in overview modal: {m[1:4]}")
            expect(m[4] == 0 and m[5], f"[{key}] overview modal inline hex {m[4]} / close icon {m[5]}")
            _press_escape_closes(page, "#overview_modal")
        s.assert_clean()
    finally:
        s.close()


# ── 22. 콘솔 현황 (7단계) ──────────────────────────────
def _req_paths(s: Session) -> list:
    """이 세션의 요청 경로 기록 (GET 포함) — 없는 라우트 호출 · lang 쿼리 확인용."""
    seen: list = []
    s.page.on("request", lambda req: seen.append((req.method, urlsplit(req.url).path, urlsplit(req.url).query)))
    return seen


def scenario_console_overview(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        seen = _req_paths(s)
        s.open_admin()
        page.wait_for_function("document.querySelectorAll('#overview_cards button.ui-kpi').length === 7")
        # 온보딩(admin 은 보인다): 단계 5개 · 지금 1개 (데모는 5개 중 2개 완료)
        page.wait_for_function("!document.getElementById('onboarding_card').hidden && !!document.querySelector('#onb_steps .ui-stepper, #onb_steps .ui-alert')")
        steps = page.evaluate("[document.querySelectorAll('#onb_steps .ui-stepper li').length, document.querySelectorAll('#onb_steps .ui-stepper li.now').length]")
        if steps[0]:
            expect(steps[0] == 5 and steps[1] == 1, f"#onb_steps li / li.now = {steps}")
        expect(page.locator("#onb_connectors table.ui-table").count() == 1, "#onb_connectors: no table.ui-table")
        # 요약 카드 → 상세 모달(공용 표) → Esc
        # Phase B — 카드 상세는 슬라이드 패널 `overview` (↓ 로 다음 카드)
        page.locator("#overview_cards button.ui-kpi").first.click()
        _wait_panel(page, "overview", True)
        page.wait_for_selector("#overview_modal .ui-table, #overview_modal .ui-empty")
        t1 = page.text_content("#overview_modal .p-title") or ""
        page.focus("#overview_modal .p-title")
        page.keyboard.press("ArrowDown")
        page.wait_for_function("(t) => document.querySelector('#overview_modal .p-title').textContent !== t", arg=t1)
        page.keyboard.press("Escape")
        _wait_panel(page, "overview", False)
        # 진단 — 오른쪽 패널 `diag` (여는 단추 · 독) — 수집기 표 행 = source_coverage 수 · 오래됨 배지 ≥1 (D3: source_coverage 한 번으로)
        page.click("#ov_diag_open")
        _wait_panel(page, "diag", True)
        _wait_grid(page, "#admin_source_freshness")
        # 수집기 수는 고정값이 아니다(ldap 소스 추가로 6) — 화면 행 수 == GET /dashboard/summary 의 source_coverage 수
        n_src = len(page.request.get(f"{BASE}/dashboard/summary").json().get("source_coverage") or [])
        expect(n_src > 0 and _data_rows(page, "#admin_source_freshness").count() == n_src,
               f"#admin_source_freshness rows = {_data_rows(page, '#admin_source_freshness').count()} (API {n_src})")
        expect(page.locator('#admin_source_freshness [data-status="collector:stale"]').count() >= 1, "no collector:stale badge")
        page.wait_for_selector("#phase2_health .ui-kpi")
        first = (page.locator("#phase2_health .ui-kpi .v").first.text_content() or "").strip()
        expect(first not in ("", "0"), f"#phase2_health first KPI = {first!r} (B2 — total_checks)")
        # 현황을 다시 눌러도(_tabLoaded) 예외 없음 · 새로고침 버튼은 /dashboard/summary 를 다시 받는다
        page.click("#admin_reload_freshness")
        page.keyboard.press("Escape")
        _wait_panel(page, "diag", False)
        page.evaluate("switchAdminTab('logs'); switchAdminTab('overview')")
        page.wait_for_timeout(400)
        bad = [p for m, p, _q in seen if p == "/dashboard"]
        expect(not bad, f"GET /dashboard (404 route) requested {len(bad)}x (B1)")
        expect(page.locator("#admin_state_strip, #source_coverage").count() == 0, "removed strip / coverage tiles still in DOM")
        s.assert_clean()
    finally:
        s.close()


# ── 23. 콘솔 설정 (7단계) ──────────────────────────────
_FAKE_WH = [{"id": "wh1", "name": "<img src=x onerror=\"window.__xss=1\">ops", "created_at": "2026-11-01T09:00:00Z",
             "url": "https://hooks.slack.com/services/T0SECRET/B0SECRET/abcdefghijklmnopqrstA1b2"}]


def scenario_console_settings(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        seen = _req_paths(s)

        def _wh(route) -> None:         # GET 만 가짜 목록 — 쓰기는 가로채지 않는다(나가면 변이 가드가 잡는다)
            if route.request.method != "GET":
                return route.continue_()
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"webhooks": _FAKE_WH}))

        page.route(lambda u: urlsplit(u).path == "/webhooks", _wh)
        page.add_init_script("window.__native = 0; ['alert','confirm','prompt'].forEach((k) => { window[k] = () => { window.__native++; return false; }; });")
        s.open_admin("#settings")
        page.wait_for_function("!!document.querySelector('#admin_tabs_nav [data-atab=settings].active')")
        # 하위 탭 4개 — 누를 때마다 aria-selected 하나 · 해당 패널만 보임
        names = page.evaluate("[...document.querySelectorAll('#set_tabs [role=tab]')].map((t) => t.dataset.setTab)")
        expect(names == ["prefs", "notify", "guides", "dev"], f"#set_tabs = {names}")
        for n in names + ["prefs"]:
            page.click(f'#set_tabs [data-set-tab="{n}"]')
            st = page.evaluate("""() => [...document.querySelectorAll('#set_tabs [role=tab]')].map((t) =>
                [t.dataset.setTab, t.getAttribute('aria-selected'), document.getElementById(t.getAttribute('aria-controls')).hidden])""")
            expect(all((sel == "true") == (k == n) and hid == (k != n) for k, sel, hid in st), f"sub tab {n}: {st}")
        page.focus('#set_tabs [data-set-tab="prefs"]')
        page.keyboard.press("ArrowRight")
        expect(page.evaluate("document.activeElement.dataset.setTab") == "notify", "ArrowRight did not move to notify")
        # 대시보드 기본값 — 카드 7개 · 한국어 이름(B9)
        page.wait_for_function("document.querySelectorAll('#user_dashboard_cards .ui-check').length === 7")
        labels = page.evaluate("[...document.querySelectorAll('#user_dashboard_cards .ui-check')].map((e) => e.textContent.trim())")
        expect(all(HANGUL.search(t) for t in labels), f"card toggles not Korean: {labels}")
        expect(page.locator("#user_dashboard_guides .ui-check").count() == 8, "guide toggles != 8")
        # 가이드 편집 — 8종(B8) · ?lang=ko(B7) · 고친 뒤 다른 가이드 → 확인 모달 → Esc → 선택 되돌림
        page.click('#set_tabs [data-set-tab="guides"]')
        expect(page.locator("#guide_edit_select option").count() == 8, f"guide options = {page.locator('#guide_edit_select option').count()}")
        page.wait_for_function("(document.getElementById('guide_edit_title').value || '').length > 0")
        gq = [q for m, p, q in seen if p.startswith("/guides/")]
        expect(gq and all("lang=ko" in q for q in gq), f"/guides/* requests without lang=ko: {gq}")
        before = page.input_value("#guide_edit_select")
        page.fill("#guide_edit_content", "draft")
        page.select_option("#guide_edit_select", index=3)
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        _expect_value(page, "#guide_edit_select", before, "guide select not restored after cancel")
        # 알림 연동 — 주소 가림(D8) · XSS 없음 · 삭제 → 확인 모달 → Esc → DELETE 없음
        page.click('#set_tabs [data-set-tab="notify"]')
        _wait_grid(page, "#webhooks_list")
        cell = page.evaluate("document.querySelector('#webhooks_list tbody tr[data-i]').innerHTML")
        expect("abcdefghijklmnop" not in cell and "T0SECRET" not in cell, f"webhook URL not masked: {cell[:200]!r}")
        expect(not page.evaluate("window.__xss") and page.locator("#webhooks_list img").count() == 0, "webhook name XSS")
        page.click("#webhooks_list [data-wh-del]")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        # 개발 도구 — 질의 가이드 → 예시 → 모달 닫힘 · 질문 칸 채움 (질의는 실행하지 않는다: POST /query)
        page.click('#set_tabs [data-set-tab="dev"]')
        page.click("#query_guide_link")
        _wait_open(page, "query_guide_modal")
        expect(page.locator("#query_guide_x svg").count() == 1, "query guide modal: no close icon")
        page.locator("#query_guide_list [data-guide-index]").first.click()
        page.wait_for_function("!document.getElementById('query_guide_modal').open")
        expect(page.input_value("#nlp_text").strip() != "", "example did not fill #nlp_text")
        expect(page.locator("#intent option").count() > 0, "#intent catalog options empty")
        expect(page.evaluate("window.__native") == 0, "window.alert/confirm/prompt called")
        s.assert_clean()
    finally:
        s.close()


# ── 24. 콘솔 현황 · 설정 영어 (7단계) ───────────────────
def scenario_console_step7_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page
        s.open_admin()
        page.wait_for_function("document.querySelectorAll('#overview_cards button.ui-kpi').length === 7")
        page.click("#ov_diag_open")
        _wait_panel(page, "diag", True)
        _wait_grid(page, "#admin_source_freshness")
        diag = page.evaluate("[...document.querySelectorAll('#ov_diag th, #ov_diag h3, #ov_diag .p-title, #ov_diag .ui-kpi .k, #ov_diag_open, .ui-dock-btn')].map((e) => e.textContent.trim())")
        bad_d = [t for t in diag if HANGUL.search(t)]
        expect(not bad_d, f"Hangul in EN diag panel / dock: {bad_d[:8]}")
        page.keyboard.press("Escape")
        page.evaluate("switchAdminTab('settings')")
        page.wait_for_function("document.querySelectorAll('#user_dashboard_cards .ui-check').length === 7")
        sels = ["#atab_overview th", "#atab_overview .ui-kpi .k", "#atab_overview .ui-kpi .s", "#atab_overview h2", "#atab_overview h3",
                "#ov_diag .p-title", "#set_tabs [role=tab]", "#atab_settings th", "#atab_settings .ui-check", "#atab_settings legend",
                "#atab_settings h2", "#atab_settings .set-h", "#atab_settings .set-foot .ui-btn", "#atab_settings .ui-toolbar .ui-btn",
                "#atab_settings label", "#guide_edit_select option", "#dashboard_status"]
        texts = page.evaluate("(sels) => sels.flatMap((k) => [...document.querySelectorAll(k)].map((e) => [k, e.textContent.trim()]))", sels)
        offenders = [f"{k}: {t[:60]!r}" for k, t in texts if HANGUL.search(t)]
        expect(len(texts) > 40, f"too few labels collected ({len(texts)}) — selectors stale?")
        expect(not offenders, f"Hangul on EN console overview/settings: {offenders[:12]}")
        aria = page.evaluate("[document.getElementById('set_tabs').getAttribute('aria-label'), document.getElementById('overview_cards').getAttribute('aria-label')]")
        expect(not any(HANGUL.search(a or "") for a in aria), f"aria-label Hangul: {aria}")
        s.assert_clean()
    finally:
        s.close()


# ── 25 ~ 31. 자산 현황 (8단계 — docs/redesign-georu-step8-spec.md §10-2 S1 ~ S7) ────────
# 모달은 모두 <dialog class="ui-modal"> · 버튼은 data- 위임 · 행은 한 번 클릭(D1). 열림은 display 계산값으로 본다.
# 보임 판정 — 닫힌 슬라이드 패널(.ui-panel:not(.is-open))은 display 가 남아 있어도 안 보이는 것 (Phase B)
_SHOWN_JS = "(e) => !!e && getComputedStyle(e).display !== 'none' && !(e.classList.contains('ui-panel') && !e.classList.contains('is-open'))"


def _shown(page, sel: str) -> bool:
    return page.evaluate(f"(s) => ({_SHOWN_JS})(document.querySelector(s))", sel)


def _wait_shown(page, sel: str, want: bool = True) -> None:
    page.wait_for_function(f"([s, w]) => ({_SHOWN_JS})(document.querySelector(s)) === w", arg=[sel, want])


def _vis(page, sel: str) -> bool:
    """요소가 실제로 보이는가 (조상의 display:none · hidden 포함)."""
    return page.evaluate("(s) => { const e = document.querySelector(s); return !!e && e.checkVisibility(); }", sel)


def _asset_rows(page, sel: str) -> int:
    """sel 안 표의 보이는 데이터 행 수 (빈 상태 행 · 쪽 넘김으로 숨긴 행 제외)."""
    return page.evaluate(
        """(s) => [...document.querySelectorAll(s + ' tbody tr')].filter((r) =>
             getComputedStyle(r).display !== 'none' && !r.querySelector('.ui-empty, .empty')).length""", sel)


def _wait_asset_rows(page, sel: str, n: int) -> None:
    try:
        page.wait_for_function(
            """([s, n]) => [...document.querySelectorAll(s + ' tbody tr')].filter((r) =>
                 getComputedStyle(r).display !== 'none' && !r.querySelector('.ui-empty, .empty')).length === n""",
            arg=[sel, n], timeout=6000)
    except Exception:  # noqa: BLE001 — 아래 expect 가 실제 수를 보여 준다
        pass
    got = _asset_rows(page, sel)
    expect(got == n, f"{sel}: rows = {got} (expected {n})")


def _open_row(page, sel: str, text: str) -> None:
    """행 열기 — 한 번 클릭(D1)."""
    row = page.locator(f"{sel} tbody tr", has_text=text).first
    expect(row.count() == 1, f"{sel}: no row containing {text!r}")
    row.locator("td").first.click()


def _close_modal(page, mid: str) -> None:
    """<dialog> 모달 닫기 — Esc(맨 위 하나)."""
    page.keyboard.press("Escape")
    _wait_shown(page, f"#{mid}", False)


def _cancel_modal(page, mid: str) -> None:
    page.locator(f'#{mid} [data-i18n="dash.f.cancel"]').first.click()
    _wait_shown(page, f"#{mid}", False)


def _asset_btn(page, scope: str, sel: str):
    """scope 안 첫 sel 버튼 (data- 위임 속성으로 찾는다)."""
    return page.locator(f"{scope} {sel}").first


def _assets_open(s: Session, sub: str = "fleet") -> None:
    page = s.page
    s.open_ui("#assets")
    page.wait_for_selector("#tab_assets.tab-panel.active", state="visible")
    page.wait_for_function("(_assetCache.fleet || []).length > 0 || (_assetCache.zabbix || []).length > 0")
    page.wait_for_function("!/로딩 중/.test(document.getElementById('assets_status').textContent)")
    # 역할 게이트(_applyRiskGating)가 돈 뒤 — /auth/me 를 받으면 계정 단추 글자가 사용자 이름으로 바뀐다
    page.wait_for_function("() => { const b = document.getElementById('ui_user_badge'); return !b || !b.hasAttribute('data-i18n'); }")
    page.wait_for_timeout(150)
    if sub != "fleet":
        page.click(f"#asset_tab_{sub}")
        page.wait_for_function(f"currentAssetTab === '{sub}'")


def _assets_api(page) -> dict:
    return page.request.get(f"{BASE}/assets").json()


def _section_state(page) -> dict:
    return page.evaluate(
        "() => Object.fromEntries(['fleet','zabbix','trivy','mine'].map((t) => [t, !document.getElementById('assets_' + t + '_section').classList.contains('hidden')]))")


# ── 25. 자산 탭이 그려진다 (B1 회귀 방지) ─────────────
def scenario_assets_load(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        _assets_open(s)
        data = _assets_api(page)
        status = page.inner_text("#assets_status")
        expect("오류" not in status and "실패" not in status, f"#assets_status shows an error: {status!r}")
        _wait_asset_rows(page, "#fleet_table", len(data["fleet"]["hosts"]))
        page.click("#asset_tab_zabbix")
        _wait_asset_rows(page, "#zabbix_table", len(data["zabbix"]["hosts"]))
        page.click("#asset_tab_trivy")
        _wait_asset_rows(page, "#trivy_table", len(data["trivy"]["rows"]))
        teams = {h.get("team") for h in data["fleet"]["hosts"] if (h.get("team") or "").strip()}
        n_team = page.locator("#fleet_search_team option").count()
        expect(n_team == len(teams) + 1, f"#fleet_search_team options = {n_team} (expected {len(teams)} teams + 1)")
        cats = {h.get("category") for h in data["zabbix"]["hosts"] if h.get("category")}
        n_cat = page.locator("#zabbix_search_category option").count()
        expect(n_cat == len(cats) + 1, f"#zabbix_search_category options = {n_cat} (expected {len(cats)} + 1)")
        s.assert_clean()
    finally:
        s.close()


# ── 26. 하위 탭 · 걸러내기 ─────────────────────────────
def scenario_assets_filter(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        _assets_open(s)
        data = _assets_api(page)
        me = page.request.get(f"{BASE}/auth/me").json()
        z = data["zabbix"]["hosts"]
        # ① 하위 탭 — 구역 하나만 보임
        for t in ("zabbix", "trivy", "mine", "fleet"):
            page.click(f"#asset_tab_{t}")
            st = _section_state(page)
            expect([k for k, v in st.items() if v] == [t], f"after tab {t}: visible sections = {st}")
        v2 = page.locator("#asset_sub_tabs").count() == 1
        if v2:   # 옮긴 뒤 — role=tab · aria-selected · 화살표 키
            sel = page.evaluate("() => [...document.querySelectorAll('#asset_sub_tabs [role=tab]')].map((b) => b.getAttribute('aria-selected'))")
            expect(sel == ["true", "false", "false", "false"], f"aria-selected = {sel}")
            page.focus("#asset_tab_fleet")
            page.keyboard.press("ArrowRight")
            page.wait_for_function("currentAssetTab === 'zabbix'")
            expect(page.evaluate("document.activeElement.id") == "asset_tab_zabbix", "ArrowRight did not move focus to the next tab")
            page.keyboard.press("End")
            page.wait_for_function("currentAssetTab === 'mine'")
            page.click("#asset_tab_fleet")
        # ② 호스트명 검색 (서버)
        page.click("#asset_tab_zabbix")
        want = [h for h in z if "web" in h["hostname"].lower()]
        page.fill("#zabbix_search_hostname", "web")
        _wait_asset_rows(page, "#zabbix_table", len(want))
        cnt = page.inner_text("#zabbix_search_count")
        expect(f"{len(want)} / {len(z)}" in cnt, f"#zabbix_search_count = {cnt!r} (expected '{len(want)} / {len(z)}')")
        page.fill("#zabbix_search_hostname", "")
        _wait_asset_rows(page, "#zabbix_table", len(z))
        # ③ 내 자산만 (assigned_servers 또는 담당자 이름)
        mine = {x.lower() for x in me.get("assigned_servers") or []}
        name = (me.get("display_name") or "").strip().lower()
        want_mine = [h for h in z if h["hostname"].lower() in mine or (name and (h.get("owner") or "").strip().lower() == name)]
        page.check("#zabbix_search_mine")
        _wait_asset_rows(page, "#zabbix_table", len(want_mine))
        page.uncheck("#zabbix_search_mine")
        _wait_asset_rows(page, "#zabbix_table", len(z))
        # ④ 상태 (PC)
        page.click("#asset_tab_fleet")
        f = data["fleet"]["hosts"]
        page.select_option("#fleet_search_status", "offline")
        _wait_asset_rows(page, "#fleet_table", len([h for h in f if h.get("status") == "offline"]))
        page.select_option("#fleet_search_status", "")
        _wait_asset_rows(page, "#fleet_table", len(f))
        # ⑤ 심각도 · 탐지일 (취약점)
        page.click("#asset_tab_trivy")
        t = data["trivy"]["rows"]
        page.select_option("#trivy_search_severity", "critical")
        _wait_asset_rows(page, "#trivy_table", len([r for r in t if r.get("critical", 0) > 0]))
        page.select_option("#trivy_search_severity", "")
        dates = sorted((r.get("latest_detected_at") or "")[:10] for r in t if r.get("latest_detected_at"))
        if len(dates) >= 3:
            lo, hi = dates[1], dates[-2]
            page.fill("#trivy_search_date_from", lo)
            page.fill("#trivy_search_date_to", hi)
            page.dispatch_event("#trivy_search_date_to", "change")
            _wait_asset_rows(page, "#trivy_table", len([d for d in dates if lo <= d <= hi]))
            page.fill("#trivy_search_date_from", "")
            page.fill("#trivy_search_date_to", "")
            page.dispatch_event("#trivy_search_date_to", "change")
        _wait_asset_rows(page, "#trivy_table", len(t))
        # ⑥ 내 서버 + 묶음 기준 5종
        allh = f + z
        want_my = [h for h in allh if h["hostname"].lower() in mine or (name and (h.get("owner") or "").strip().lower() == name)]
        page.click("#asset_tab_mine")
        _wait_asset_rows(page, "#mine_table", len(want_my))
        for g in ("team", "importance", "status", "none", "category"):
            page.select_option("#mine_group_by", g)
            _wait_asset_rows(page, "#mine_table", len(want_my))
        s.assert_clean()
    finally:
        s.close()


def _dock_visible(page) -> bool:
    """독 막대가 실제로 보이는가 — 독에 단추가 없는 패널(행 상세 · 경보 처리)이 열린 동안은 숨는다(N10)."""
    return page.evaluate("() => { const d = document.getElementById('ui_dock'); return !!d && d.checkVisibility(); }")


def _pin_host_status(page, pins: dict) -> None:
    """/assets 응답에서 서버(Zabbix) 호스트의 status 만 고정한다 — 나머지는 서버 응답 그대로.
    데모에는 실제 Zabbix 가 없어 시드 5분 뒤 소스가 stale 이 되고 호스트 상태도 (정직하게) stale 로 바뀐다 → 배지 글자 검사가 시각에 기대지 않게."""
    def _h(route) -> None:
        if route.request.method != "GET" or "format=csv" in route.request.url:
            return route.continue_()
        data = route.fetch().json()
        seen = set()
        for h in data["zabbix"]["hosts"]:
            if h["hostname"] in pins:
                h["status"] = pins[h["hostname"]]
                seen.add(h["hostname"])
        expect(seen == set(pins), f"/assets lacks hosts to pin: {set(pins) - seen}")
        route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
    page.route(lambda u: urlsplit(u).path == "/assets", _h)


def _host_badge(page, table: str, hostname: str):
    """표에서 그 호스트 행의 상태 배지 [data-status, 글자] (행이 없으면 None)."""
    return page.evaluate("""([t, n]) => { const tr = [...document.querySelectorAll(t + ' tbody tr[data-i]')]
        .find((r) => ((r.querySelector('strong') || {}).textContent || '').trim() === n);
      const b = tr && tr.querySelector("[data-status^='host:']"); return b ? [b.getAttribute('data-status'), b.textContent.trim()] : null; }""", [table, hostname])


_HOST_FIX = "db-replica"     # 고정 응답으로 여는 호스트(상태 = stale 로 고정)
_REMED_FIX = {"hostname": _HOST_FIX, "total": 4, "buckets": {
    "exception_expired": {"count": 0, "items": []}, "overdue": {"count": 0, "items": []},
    "no_plan": {"count": 2, "items": [
        {"kind": "vuln", "id": "fx-1", "label": "CVE-2026-78410", "severity": "high", "remediation_state": "no_plan", "package_name": "libssl3",
         "installed_version": "3.0.2", "fixed_version": "3.0.13", "exception_until": "", "plan_target_date": ""},
        {"kind": "vuln", "id": "fx-2", "label": "CVE-2026-78410", "severity": "high", "remediation_state": "no_plan", "package_name": "openssl",
         "installed_version": "3.0.2", "fixed_version": "", "exception_until": "", "plan_target_date": ""}]},
    "planned": {"count": 1, "items": [
        {"kind": "vuln", "id": "fx-3", "label": "CVE-2026-00001", "severity": "critical", "remediation_state": "planned", "package_name": "curl",
         "installed_version": "8.5.0", "fixed_version": "8.6.0", "exception_until": "", "plan_target_date": "2099-01-01T00:00:00Z"}]},
    "alerts": {"count": 1, "items": [
        {"kind": "alert", "id": "fx-a", "label": "disk_usage_high", "severity": "high", "exception_until": "", "plan_target_date": ""}]}}}
_ACCT_FIX = {"host_key": _HOST_FIX, "accounts": [], "count": 0, "flagged": 0,
             "inventory_hosts": 5, "unlinked_hosts": ["a-host", "b-host", "ubuntu"], "unlinked_total": 5}
_HOST_FIX_TEXT = {
    "ko": {"stale": "오래된 데이터", "kpis": ["예외 만료", "조치기한 초과", "조치 계획 없음", "조치 예정(기한 전)", "미해결 경보"],
           "acct": "이 자산과 연결된 계정 없음 — 계정 수집 호스트명이 자산명과 다를 수 있어요(미연결 호스트: a-host, b-host, ubuntu 외 2)"},
    "en": {"stale": "Stale data", "kpis": ["Exception expired", "Overdue", "No remediation plan", "Planned (not yet due)", "Unresolved alerts"],
           "acct": "No accounts linked to this asset — the account collection hostname may differ from the asset name (unlinked hosts: a-host, b-host, ubuntu +2 more)"},
}


def _host_detail_fixture_checks(page, lang: str) -> None:
    """서버 표(#zabbix_table)가 떠 있고 _HOST_FIX 가 stale 로 고정된 상태에서 — 오래된 데이터 배지(표 · 상세, ui kit),
    조치현황 버킷 이름 · 줄마다 패키지/버전(N9), 미연결 계정 호스트 안내(N8), 상세 패널이 열린 동안 독 숨김(N10). 응답은 고정값 — 화면은 서버 필드만 옮긴다."""
    want = _HOST_FIX_TEXT[lang]
    page.route(lambda u: urlsplit(u).path == f"/dashboard/host-remediation/{_HOST_FIX}", _make_one_arg(json.dumps(_REMED_FIX)))
    page.route(lambda u: urlsplit(u).path == f"/accounts/host/{_HOST_FIX}", _make_one_arg(json.dumps(_ACCT_FIX)))
    b = _host_badge(page, "#zabbix_table", _HOST_FIX)
    expect(b == ["host:stale", want["stale"]], f"stale host badge in table = {b}")
    expect(_dock_visible(page), "dock not visible before opening the host panel")
    _open_row(page, "#zabbix_table", _HOST_FIX)
    _wait_shown(page, "#host_detail_modal")
    page.wait_for_function("() => (document.getElementById('host_detail_remed')?.textContent || '').includes('libssl3')")
    page.wait_for_function("() => !!document.querySelector('#host_detail_acct .ui-empty')")
    st = page.evaluate("""() => ({
      badge: (document.querySelector("#host_detail_body [data-status^='host:']") || {}).textContent || '',
      kpis: [...document.querySelectorAll('#host_detail_remed .ui-kpi')].map((k) => [k.querySelector('.k').textContent.trim(), k.querySelector('.v').textContent.trim()]),
      rows: [...document.querySelectorAll('#host_detail_remed .asset-remed li')].map((li) => [li.querySelector('.lbl').textContent.trim(), (li.querySelector('.mono') || {}).textContent || '']),
      acct: document.querySelector('#host_detail_acct .ui-empty').textContent.trim() })""")
    expect(st["badge"].strip() == want["stale"], f"stale badge in host detail = {st['badge']!r}")
    expect(st["kpis"] == [[k, n] for k, n in zip(want["kpis"], ["0", "0", "2", "1", "1"])], f"remediation KPIs = {st['kpis']}")
    expect(st["rows"] == [["CVE-2026-78410", "libssl3 3.0.2 → 3.0.13"], ["CVE-2026-78410", "openssl 3.0.2"],
                          ["CVE-2026-00001", "curl 8.5.0 → 8.6.0"], ["disk_usage_high", ""]], f"remediation rows = {st['rows']}")
    expect(want["acct"] in st["acct"], f"unlinked-accounts message = {st['acct']!r}")
    expect(not _dock_visible(page), "dock still visible while the host detail panel is open (covers the list)")
    _close_modal(page, "host_detail_modal")
    expect(_dock_visible(page), "dock did not come back after closing the host panel")


# ── 27. 호스트 상세 → 담당자 수정 (M9 → M3) ─────────────
def scenario_assets_host_detail(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        _pin_host_status(page, {_HOST_FIX: "stale"})   # 첫 로드 전에 고정 — /assets 는 캐시돼 나중에 걸면 안 먹는다
        _assets_open(s, "zabbix")
        remed = page.request.get(f"{BASE}/dashboard/host-remediation/db-primary").json()
        _open_row(page, "#zabbix_table", "db-primary")
        _wait_shown(page, "#host_detail_modal")
        # Phase B — 슬라이드 패널 `host`: 제목은 패널 머리(#host_detail_modal_title), 연 행은 aria-current, ↑/↓ = 표의 이전/다음 호스트
        title = page.inner_text("#host_detail_modal_title").strip()
        expect(title == "db-primary", f"#host_detail_modal_title = {title!r}")
        cur = page.evaluate("() => [...document.querySelectorAll('#zabbix_table tbody tr[aria-current=true] strong')].map((e) => e.textContent)")
        expect(cur == ["db-primary"], f"marked row = {cur}")
        names = page.evaluate("() => [...document.querySelectorAll('#zabbix_table tbody tr[data-i] strong')].map((e) => e.textContent.trim())")
        i0 = names.index("db-primary")
        if i0 + 1 < len(names):
            page.focus("#host_detail_modal_title")
            page.keyboard.press("ArrowDown")
            page.wait_for_function("(n) => document.getElementById('host_detail_modal_title').textContent.trim() === n", arg=names[i0 + 1])
            cur = page.evaluate("() => [...document.querySelectorAll('#zabbix_table tbody tr[aria-current=true] strong')].map((e) => e.textContent)")
            expect(cur == [names[i0 + 1]], f"↓ did not move the marked row: {cur}")
            page.keyboard.press("ArrowUp")
            page.wait_for_function("() => document.getElementById('host_detail_modal_title').textContent.trim() === 'db-primary'")
        page.wait_for_function("(n) => (document.getElementById('host_detail_remed')?.textContent || '').includes(n)", arg=f"{remed['total']}")
        rt = page.inner_text("#host_detail_remed")
        expect(f"미조치 {remed['total']}건" in rt, f"#host_detail_remed {rt[:120]!r} lacks '미조치 {remed['total']}건'")
        _asset_btn(page, "#host_detail_body", "[data-host-edit]").click()
        _wait_shown(page, "#owner_modal")
        expect(page.input_value("#owner_modal_owner") == "DBA", f"owner = {page.input_value('#owner_modal_owner')!r}")
        expect(page.input_value("#owner_modal_importance") == "상", f"importance = {page.input_value('#owner_modal_importance')!r}")
        expect(_vis(page, "#owner_modal_category_row") and _vis(page, "#owner_modal_importance_row"), "server: category/importance rows hidden")
        expect(not _vis(page, "#owner_modal_exception_row"), "server: exception row visible")
        _cancel_modal(page, "owner_modal")
        expect(_shown(page, "#host_detail_modal"), "host detail closed together with the owner modal")
        _close_modal(page, "host_detail_modal")
        # PC — 분류 · 중요도 줄 숨김
        page.click("#asset_tab_fleet")
        _open_row(page, "#fleet_table", "ops-win-01")
        _wait_shown(page, "#host_detail_modal")
        _asset_btn(page, "#host_detail_body", "[data-host-edit]").click()
        _wait_shown(page, "#owner_modal")
        expect(not _vis(page, "#owner_modal_category_row") and not _vis(page, "#owner_modal_importance_row"), "PC: category/importance rows visible")
        _cancel_modal(page, "owner_modal")
        _close_modal(page, "host_detail_modal")
        # 로컬 계정이 비었을 때 — 수집이 정말 없으면(서버 inventory_hosts = 0) "수집된 계정 없음", 있으면 연결 안내 (N8, 서버 값 그대로)
        acct = page.request.get(f"{BASE}/accounts/host/ops-win-01").json()
        if not acct["count"]:
            _open_row(page, "#fleet_table", "ops-win-01")
            _wait_shown(page, "#host_detail_modal")
            page.wait_for_selector("#host_detail_acct .ui-empty")
            msg = page.inner_text("#host_detail_acct .ui-empty")
            expect(("수집된 계정 없음" in msg) == (acct["inventory_hosts"] == 0), f"empty-accounts message {msg!r} vs inventory_hosts={acct['inventory_hosts']}")
            _close_modal(page, "host_detail_modal")
        # 오래된 데이터 배지 · 조치현황 패키지/버킷 · 미연결 계정 호스트 · 독 숨김 (고정 응답)
        _assets_open(s, "zabbix")
        _host_detail_fixture_checks(page, "ko")
        s.assert_clean()
    finally:
        s.close()


# ── 28. 취약점 목록 → 조치 계획 · 예외 · 일괄 (M4 → M6) ───
def scenario_assets_vuln_list(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        _assets_open(s, "trivy")
        row = next(r for r in _assets_api(page)["trivy"]["rows"] if r["hostname"] == "web-server-01")
        _open_row(page, "#trivy_table", "web-server-01")
        _wait_shown(page, "#vuln_list_modal")
        _wait_asset_rows(page, "#vuln_list_modal_body", len(row["vulns"]))
        heads = page.inner_text("#vuln_list_modal_body thead")
        expect("위험등급" in heads, f"admin: risk column missing in {heads!r}")
        _vuln_act(page, "plan")
        _wait_shown(page, "#vuln_action_modal")
        expect(_vis(page, "#vuln_plan_section") and not _vis(page, "#vuln_exception_section"), "plan mode: sections wrong")
        expect("조치 계획 작성" in page.inner_text("#vuln_action_modal_title"), f"title = {page.inner_text('#vuln_action_modal_title')!r}")
        _cancel_modal(page, "vuln_action_modal")
        expect(_shown(page, "#vuln_list_modal"), "vuln list closed with the action modal")
        _vuln_act(page, "exception")
        _wait_shown(page, "#vuln_action_modal")
        expect(_vis(page, "#vuln_exception_section") and not _vis(page, "#vuln_plan_section"), "exception mode: sections wrong")
        expect(not _vis(page, "#vuln_action_modal_clear"), "[예외 해제] visible without an exception")
        _cancel_modal(page, "vuln_action_modal")
        # 일괄 — 0건이면 버튼 disabled
        bulk_plan = _asset_btn(page, "#vuln_list_modal_body", '[data-vuln-bulk="plan"]')
        expect(bulk_plan.is_disabled(), "bulk plan enabled with 0 selected")
        cbs = page.locator("#vuln_list_modal_body .vuln_bulk_cb")
        n = min(2, cbs.count())
        for i in range(n):
            cbs.nth(i).check()
        expect(page.inner_text("#vuln_bulk_count").strip() == str(n), f"#vuln_bulk_count = {page.inner_text('#vuln_bulk_count')!r}")
        expect(page.is_checked("#vuln_bulk_all") == (n == len(row["vulns"])), "#vuln_bulk_all state wrong")
        _asset_btn(page, "#vuln_list_modal_body", '[data-vuln-bulk="exception"]').click()
        _wait_shown(page, "#vuln_action_modal")
        expect("일괄 조치 예외" in page.inner_text("#vuln_action_modal_title"), f"bulk title = {page.inner_text('#vuln_action_modal_title')!r}")
        _cancel_modal(page, "vuln_action_modal")
        _close_modal(page, "vuln_list_modal")
        _acc_native_calls(page, "vuln list")
        s.assert_clean()
    finally:
        s.close()


def _risk_matrix_ready(page) -> None:
    """위험성 매트릭스는 카드 안(D3) — 칸이 그려질 때까지."""
    page.wait_for_selector("#risk_matrix_box [data-risk-cell]")


def _risk_cell(page, imp: int, lk: int):
    return page.locator(f'#risk_matrix_box [data-risk-cell="{imp}x{lk}"]')


def _risk_modal_loaded(page) -> None:
    page.wait_for_function("/\\d/.test(document.getElementById('risk_modal_grade')?.textContent || '')")


# ── 29. 위험 매트릭스 → 위험 구간 → 위험성 평가 (M8 → M7), M4 → M7 ──
def scenario_assets_risk(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        _assets_open(s, "trivy")
        risk = page.request.get(f"{BASE}/vulnerabilities/risk-summary?source=trivy").json()
        expect(_vis(page, "#risk_matrix_card"), "admin: #risk_matrix_card hidden")
        page.wait_for_selector("#doa_input", state="attached")
        _risk_matrix_ready(page)
        n9 = risk["matrix"][0][2]
        cell = _risk_cell(page, 3, 3)
        lines = [x.strip() for x in cell.inner_text().split("\n")]
        expect(str(n9) in lines, f"9-point cell text {lines} lacks count {n9}")
        cell.click()
        _wait_shown(page, "#risk_bucket_modal")
        expect(f"({n9})" in page.inner_text("#risk_bucket_modal_title"), f"bucket title = {page.inner_text('#risk_bucket_modal_title')!r}")
        _wait_asset_rows(page, "#risk_bucket_modal_body", n9)
        _asset_btn(page, "#risk_bucket_modal_body", "[data-vuln-risk]").click()
        _wait_shown(page, "#risk_modal")
        _risk_modal_loaded(page)
        expect(page.input_value("#risk_impact") == "3" and page.input_value("#risk_likelihood") == "3",
               f"impact/likelihood = {page.input_value('#risk_impact')}/{page.input_value('#risk_likelihood')}")
        expect("9" in page.inner_text("#risk_modal_grade"), f"grade = {page.inner_text('#risk_modal_grade')!r}")
        page.wait_for_selector("#risk_provenance", state="visible")      # 산정 근거 — admin 만
        page.select_option("#risk_impact", "1")
        g = page.inner_text("#risk_modal_grade")
        expect("= 3" in g and "중간" in g, f"recalc after impact=1: {g!r}")
        _cancel_modal(page, "risk_modal")
        if _shown(page, "#risk_bucket_modal"):       # D4 — 옮긴 뒤엔 위험 구간이 열린 채 남는다
            _close_modal(page, "risk_bucket_modal")
        # 등급 칩 "높음"
        n_hi = (risk.get("by_level") or {}).get("높음", 0)
        if n_hi:
            page.locator('#risk_matrix_box [data-risk-level="높음"]').first.click()
            _wait_shown(page, "#risk_bucket_modal")
            _wait_asset_rows(page, "#risk_bucket_modal_body", n_hi)
            _close_modal(page, "risk_bucket_modal")
        # 0건 칸은 눌러지지 않는다
        if risk["matrix"][2][0] == 0:
            expect(_risk_cell(page, 1, 1).is_disabled(), "0-count cell is clickable")
        # 취약점 목록의 [평가] → M7
        _open_row(page, "#trivy_table", "web-server-01")
        _wait_shown(page, "#vuln_list_modal")
        _asset_btn(page, "#vuln_list_modal_body", "[data-vuln-risk]").click()
        _wait_shown(page, "#risk_modal")
        _risk_modal_loaded(page)
        _cancel_modal(page, "risk_modal")
        expect(_shown(page, "#vuln_list_modal"), "vuln list closed with the risk modal")
        _close_modal(page, "vuln_list_modal")
        s.assert_clean()
    finally:
        s.close()


def _csv_import_close(page) -> None:
    page.keyboard.press("Escape")      # MoriUI.modal 이 만든 <dialog>
    page.wait_for_function("() => { const e = document.getElementById('csv_import_text'); return !e || !e.checkVisibility(); }")


# ── 30. CSV 미리보기 · 가져오기 (M10 · M11) ─────────────
def scenario_assets_csv(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        posts: list[str] = []
        page.on("request", lambda r: posts.append(r.url) if r.method != "GET" and "/assets/owners" in r.url else None)
        _assets_open(s, "zabbix")
        csv = page.request.get(f"{BASE}/assets?format=csv&source=zabbix").text().lstrip("﻿").splitlines()
        _asset_btn(page, "#assets_zabbix_section", '[data-asset-act="export"]').click()
        _wait_shown(page, "#report_preview_modal")
        page.wait_for_selector("#report_preview_body table")
        n_th = page.locator("#report_preview_body thead th").count()
        expect(n_th == len(csv[0].split(",")), f"preview header cells = {n_th} (csv: {len(csv[0].split(','))})")
        _wait_asset_rows(page, "#report_preview_body", min(50, len(csv) - 1))
        href = page.get_attribute("#report_preview_download", "href") or ""
        expect("/assets?format=csv&source=zabbix" in href, f"download href = {href!r}")
        expect(not _vis(page, "#report_preview_download_pdf"), "PDF link visible on a CSV preview")
        _close_modal(page, "report_preview_modal")
        # 취약점 — 브라우저가 만든 CSV
        page.click("#asset_tab_trivy")
        n_t = len(_assets_api(page)["trivy"]["rows"])
        _asset_btn(page, "#assets_trivy_section", '[data-asset-act="export"]').click()
        _wait_shown(page, "#report_preview_modal")
        page.wait_for_selector("#report_preview_body table")
        _wait_asset_rows(page, "#report_preview_body", n_t)
        dl = page.get_attribute("#report_preview_download", "download") or ""
        expect(dl.startswith("mori-trivy-filtered-") and dl.endswith(".csv"), f"download name = {dl!r}")
        _close_modal(page, "report_preview_modal")
        # 가져오기 — 빈 내용이면 요청 없음
        page.click("#asset_tab_fleet")
        imp = _asset_btn(page, "#assets_fleet_section", '[data-asset-act="import"]')
        imp.click()
        page.wait_for_selector("#csv_import_text", state="visible")
        tpl = page.locator("a#csv_import_tpl, a.csv-tpl").first
        expect(tpl.get_attribute("href") == "/assets/owners/import-template.csv", f"template href = {tpl.get_attribute('href')!r}")
        run = page.locator("#csv_import_go")
        if not run.count():
            run = page.locator("dialog:has(#csv_import_text) .m-foot .ui-btn.primary")
        run.first.click()
        page.wait_for_function("(document.getElementById('csv_import_result')?.textContent || '').includes('비어')")
        expect(not posts, f"empty CSV import sent a request: {posts}")
        _csv_import_close(page)
        s.assert_clean()
    finally:
        s.close()


# ── 31. 역할 (가짜 /auth/me — 서버 세션은 admin 그대로) ──
def scenario_assets_roles(browser) -> None:
    for role in ("monitor", "security"):
        s = Session(browser)
        try:
            page = s.page
            acc_req: list[str] = []
            page.on("request", lambda r, seen=acc_req: seen.append(r.url) if re.fullmatch(r"/accounts/host/[^/]+", urlsplit(r.url).path) else None)
            page.route(lambda u: urlsplit(u).path == "/auth/me", _fake_me(role, _ROLE_TABS[role]))
            _assets_open(s, "trivy")
            page.wait_for_function(f"_currentUserRole === '{role}'")
            page.wait_for_timeout(300)
            if role == "monitor":
                expect(not _vis(page, "#risk_matrix_card"), f"[{role}] #risk_matrix_card visible")
                if page.locator('[data-asset-act="import"]').count():      # 옮긴 뒤(B9) — 가져오기는 admin · security 만
                    vis = page.evaluate("() => [...document.querySelectorAll('[data-asset-act=\"import\"]')].filter((b) => b.checkVisibility()).length")
                    expect(vis == 0, f"[{role}] CSV import buttons visible: {vis}")
                _open_row(page, "#trivy_table", "web-server-01")
                _wait_shown(page, "#vuln_list_modal")
                page.wait_for_selector("#vuln_list_modal_body table")
                heads = page.inner_text("#vuln_list_modal_body thead")
                expect("위험등급" not in heads, f"[{role}] risk column shown: {heads!r}")
                n_btn = page.locator('#vuln_list_modal_body [data-vuln-risk]').count()
                expect(n_btn == 0, f"[{role}] [평가] buttons = {n_btn}")
                _close_modal(page, "vuln_list_modal")
                page.click("#asset_tab_zabbix")
                _open_row(page, "#zabbix_table", "db-primary")
                _wait_shown(page, "#host_detail_modal")
                page.wait_for_function("!/로딩 중/.test(document.getElementById('host_detail_remed')?.textContent || '')")
                page.wait_for_timeout(300)
                expect(page.locator("#host_detail_acct").count() == 0, f"[{role}] #host_detail_acct present")
                expect(not acc_req, f"[{role}] /accounts/host/ requested: {acc_req}")
                _close_modal(page, "host_detail_modal")
            else:
                expect(_vis(page, "#risk_matrix_card"), f"[{role}] #risk_matrix_card hidden")
                page.wait_for_function("/DoA/.test(document.getElementById('risk_doa_ctl')?.textContent || '')")
                expect(page.locator("#doa_input").count() == 0, f"[{role}] #doa_input present (admin only)")
                _open_row(page, "#trivy_table", "web-server-01")
                _wait_shown(page, "#vuln_list_modal")
                _asset_btn(page, "#vuln_list_modal_body", "[data-vuln-risk]").click()
                _wait_shown(page, "#risk_modal")
                _risk_modal_loaded(page)
                page.wait_for_timeout(300)
                expect(not _vis(page, "#risk_provenance"), f"[{role}] provenance (admin only) visible")
                _cancel_modal(page, "risk_modal")
                _close_modal(page, "vuln_list_modal")
            s.assert_clean()
        finally:
            s.close()


# ── 32 ~ 34. 콘솔 권한 관리 (7단계 묶음 ② — docs/redesign-georu-step7-spec.md §3 · §7 S1 18 · S2) ────────
# 가입 요청 · LDAP 은 page.route 가 브라우저 안에서 응답한다(데모는 LDAP 이 꺼져 있고 가입 요청이 0건).
# 가짜 가입 요청 · LDAP uid 에 XSS 를 넣어 S1(공개 폼 → 저장형 XSS)이 닫혔는지 본다. 쓰기는 전부 가로채 기록만 — 서버에 닿지 않는다.
_XSS = "<img src=x onerror=window.__xss=1>"


def _access_fake_signups() -> list:
    return [
        {"id": "r-1", "username": "evil" + _XSS, "name": _XSS, "email": 'a"><svg onload=window.__xss=2>@x.com',
         "department": "</td><img src=x onerror=window.__xss=3>", "reason": "'); window.__xss=4; //",
         "status": "pending", "created_at": "2026-11-28T01:02:03Z", "reviewed_at": None},
        {"id": "r-2", "username": "kim", "name": "김민수", "email": "kim@example.com", "department": "인프라팀",
         "reason": "서버 점검", "status": "pending", "created_at": "2026-11-28T02:00:00Z", "reviewed_at": None},
        {"id": "r-3", "username": "lee", "name": "Lee", "email": "lee@example.com", "department": "", "reason": "",
         "status": "pending", "created_at": "2026-11-28T03:00:00Z", "reviewed_at": None},
        {"id": "r-4", "username": "done", "name": "Done", "email": "d@example.com", "department": "", "reason": "",
         "status": "approved", "created_at": "2026-11-27T03:00:00Z", "reviewed_at": "2026-11-27T04:00:00Z"},
    ]


_ACCESS_LDAP_USERS = [
    {"uid": "admin", "cn": "Admin", "mail": "admin@example.com", "role": "admin"},       # 본인(데모 로그인) · 내장
    {"uid": "security", "cn": "Sec", "mail": "sec@example.com", "role": "security"},     # 내장 계정 이름(L4)
    {"uid": "boss", "cn": "Boss", "mail": "boss@example.com", "role": "admin"},
    {"uid": "kim", "cn": "김민수", "mail": "kim@example.com", "role": "user"},
    {"uid": "o'brien" + _XSS, "cn": _XSS, "mail": "o@example.com", "role": "monitor"},
]


class _AccessMock:
    """권한 탭 API 가로채기. GET 가입 요청 · LDAP 은 가짜, 쓰기(PATCH · POST · DELETE)는 기록하고 가짜 응답."""

    _PREFIXES = ("/auth/signup-requests", "/admin/ldap/", "/admin/role-permissions", "/admin/user-tab-permissions")

    def __init__(self, ldap_enabled: bool = True) -> None:
        self.signups = _access_fake_signups()
        self.ldap_enabled = ldap_enabled
        self.writes: list[tuple[str, str, object]] = []
        self.gets: list[str] = []

    def _mine(self, url: str) -> bool:
        return urlsplit(url).path.startswith(self._PREFIXES)

    def install(self, s: Session) -> None:
        s.local_writes = lambda req: self._mine(req.url)
        s.page.route(lambda u: self._mine(u), self._handle)

    @staticmethod
    def _json(route, body, status: int = 200) -> None:
        route.fulfill(status=status, content_type="application/json", body=json.dumps(body, ensure_ascii=False))

    def _handle(self, route) -> None:
        req = route.request
        path = urlsplit(req.url).path
        if req.method == "GET":
            self.gets.append(path)
            if path == "/auth/signup-requests":
                return self._json(route, {"requests": self.signups, "total": len(self.signups)})
            if path == "/admin/ldap/status":
                return self._json(route, {"enabled": self.ldap_enabled, "url": "ldap://ldap.example:389",
                                          "base_dn": "dc=example,dc=com", "bind_dn": "", "user_attr": "uid",
                                          "roles": sorted(["admin", "security", "monitor", "auditor", "helpdesk", "user"])})
            if path == "/admin/ldap/users":
                return self._json(route, {"users": [dict(u) for u in _ACCESS_LDAP_USERS], "total": len(_ACCESS_LDAP_USERS)})
            return route.continue_()             # 역할별 · 사용자별 탭은 데모 실제 값(GET)
        try:
            body = req.post_data_json
        except Exception:  # noqa: BLE001
            body = req.post_data
        self.writes.append((req.method, path, body))
        if path.startswith("/auth/signup-requests/"):
            rid = path.rsplit("/", 1)[1]
            r = next((x for x in self.signups if x["id"] == rid), None)
            if r is None:
                return self._json(route, {"detail": "not found"}, 404)
            r["status"] = (body or {}).get("status", r["status"])
            extra = {}
            if r["status"] == "approved":
                extra = {"backend": "local", "username": r["username"], "role": (body or {}).get("role", "user"),
                         "initial_password": "pw-" + _XSS}
            return self._json(route, {**r, **extra})
        return self._json(route, {"ok": True})


def _access_open(s: Session, hash_: str = "#access") -> None:
    s.open_admin(hash_)
    s.page.wait_for_function("!!document.querySelector('#admin_tabs_nav [data-atab=access].active')")
    _wait_grid(s.page, "#signup_requests_list")


def _access_visible_tabs(page) -> list:
    return page.evaluate("() => [...document.querySelectorAll('#acc_tabs [role=tab]')].filter((t) => !t.hidden && t.offsetParent !== null).map((t) => t.id)")


def _access_no_xss(page, where: str) -> None:
    page.wait_for_timeout(250)
    r = page.evaluate("() => ({ x: typeof window.__xss, img: document.querySelectorAll('img[src=\"x\"]').length,"
                      " svg: document.querySelectorAll('svg[onload]').length, on: document.querySelectorAll('[onerror]').length })")
    expect(r["x"] == "undefined" and r["img"] == 0 and r["svg"] == 0 and r["on"] == 0, f"XSS at {where}: {r}")


# ── 32. 콘솔 권한 (admin, 쓰기 가로채기) ───────────────
def scenario_console_access(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        mock = _AccessMock()
        mock.install(s)
        _access_open(s)
        tabs = _access_visible_tabs(page)
        expect(tabs == ["acc_tab_signup", "acc_tab_users", "acc_tab_tabs", "acc_tab_policy"], f"admin sub-tabs = {tabs}")
        cnt = (page.text_content("#acc_signup_cnt") or "").strip()
        expect(cnt == "3", f"#acc_signup_cnt = {cnt!r} (expected '3' pending)")
        expect(_data_rows(page, "#signup_requests_list").count() == 3, "signup rows != 3 (pending only)")
        _access_no_xss(page, "signup table")
        txt = page.inner_text("#signup_requests_list")
        expect("<img src=x" in txt and "window.__xss=4" in txt, f"payloads not shown as text: {txt[:200]!r}")
        expect(page.locator("#signup_requests_list [onclick], #signup_requests_list [onchange]").count() == 0, "inline handlers in signup table")

        # 승인 모달 — admin 은 6종, security 를 고르면 경고 + 버튼 글자
        page.locator("#signup_requests_list [data-su=approve]").first.click()
        page.wait_for_function("!!document.querySelector('dialog.ui-modal[open] select')")
        dlg = "dialog.ui-modal[open]"
        opts = page.evaluate("(d) => [...document.querySelector(d + ' select').options].map((o) => o.value)", dlg)
        expect(sorted(opts) == sorted(["user", "helpdesk", "monitor", "auditor", "security", "admin"]), f"admin approve roles = {opts}")
        _access_no_xss(page, "approve modal")
        expect(_XSS in page.inner_text(dlg), "approve modal does not show applicant name as text")
        warn_hidden = page.evaluate("(d) => !document.querySelector(d + ' .ui-alert') || !document.querySelector(d + ' .ui-alert').offsetParent", dlg)
        expect(warn_hidden, "privileged-role warning visible for default role 'user'")
        page.select_option(f"{dlg} select", "security")
        ok_txt = page.text_content(f'{dlg} [data-act="1"]') or ""
        expect(page.locator(f"{dlg} .ui-alert.t-warning").is_visible(), "no warning for role security")
        expect(ok_txt.strip() != "승인", f"approve button label not changed for security: {ok_txt!r}")
        page.fill(f"{dlg} input[type=password]", "Init-1234")
        page.click(f'{dlg} [data-act="1"]')
        page.wait_for_function("() => [...document.querySelectorAll('dialog.ui-modal[open]')].some((d) => d.querySelector('pre.ui-code'))")
        patches = [w for w in mock.writes if w[0] == "PATCH"]
        expect(len(patches) == 1 and patches[0][1] == "/auth/signup-requests/r-1"
               and patches[0][2] == {"status": "approved", "role": "security", "password": "Init-1234"}, f"approve PATCH = {patches}")
        # 결과 모달 — 비밀번호는 글자로, Esc 로 닫히지 않는다
        pre = page.text_content("dialog.ui-modal[open] pre.ui-code") or ""
        expect(pre == "pw-" + _XSS, f"initial password text = {pre!r}")
        _access_no_xss(page, "result modal")
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        expect(page.locator("dialog.ui-modal[open] pre.ui-code").count() == 1, "result modal closed on Escape (dismissible:false)")
        page.click('dialog.ui-modal[open] [data-act="0"]')
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.wait_for_function("document.querySelectorAll('#signup_requests_list tbody tr[data-i]').length === 2")

        # 거절 → 위험 확인 → Esc → PATCH 없음
        n_w = len(mock.writes)
        page.locator("#signup_requests_list [data-su=reject]").first.click()
        page.wait_for_function("!!document.querySelector('dialog.ui-modal.danger[open]')")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.wait_for_timeout(300)
        expect(len(mock.writes) == n_w, f"reject cancelled but writes = {mock.writes[n_w:]}")

        # LDAP — 표 · 잠금 · 검색 · 역할 변경 취소 · 비밀번호 모달 검증 · 추가 가드 · 삭제(확인 → 가로챈 DELETE)
        page.click("#acc_tab_users")
        _wait_grid(page, "#ldap_users_list")
        expect(page.locator("#ldap_status_badge [data-status='service:enabled']").count() == 1, "LDAP badge not service:enabled")
        expect(_data_rows(page, "#ldap_users_list").count() == len(_ACCESS_LDAP_USERS), "LDAP rows != fake users")
        _access_no_xss(page, "LDAP table")
        locked = page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#ldap_users_list tbody tr[data-i]')].map((tr) => [
            tr.querySelector('.mono').textContent, [tr.querySelector('select[data-ldap-role]').disabled, tr.querySelector('[data-ldap=del]').disabled]]))""")
        expect(locked.get("admin") == [True, True], f"self row not locked: {locked.get('admin')}")
        expect(locked.get("security") == [True, True], f"builtin row not locked: {locked.get('security')}")
        expect(locked.get("kim") == [False, False], f"normal row locked: {locked.get('kim')}")
        page.fill("#ldap_search", "kim")
        page.wait_for_function("document.querySelectorAll('#ldap_users_list tbody tr[data-i]').length === 1")
        expect("1" in (page.text_content("#ldap_count") or ""), f"#ldap_count = {page.text_content('#ldap_count')!r}")
        sel = "#ldap_users_list select[data-ldap-role]"
        page.select_option(sel, "auditor")
        page.wait_for_function("!!document.querySelector('dialog.ui-modal[open]')")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        _expect_value(page, sel, "user", "role select not reverted after cancel")
        page.click("#ldap_users_list [data-ldap=pw]")
        page.wait_for_function("document.querySelectorAll('dialog.ui-modal[open] input[type=password]').length === 2")
        page.click('dialog.ui-modal[open] [data-act="1"]')
        expect(page.locator("dialog.ui-modal[open] .ui-alert.t-danger").count() == 1, "empty password: no error / modal closed")
        pws = page.locator("dialog.ui-modal[open] input[type=password]")
        pws.nth(0).fill("a1"); pws.nth(1).fill("b2")
        page.click('dialog.ui-modal[open] [data-act="1"]')
        expect(page.locator("dialog.ui-modal[open] input[type=password]").count() == 2, "mismatched passwords closed the modal")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.click("#ldap_new_btn")
        _wait_open(page, "ldap_add_modal")
        nopt = page.evaluate("document.querySelectorAll('#ldap_new_role option').length")
        expect(nopt == 6, f"#ldap_new_role options = {nopt}")
        page.fill("#ldap_new_uid", "admin"); page.fill("#ldap_new_pw", "x")
        page.click("#ldap_add_submit")
        expect(page.locator("#ldap_add_status .ui-alert.t-danger").count() == 1, "builtin uid add not blocked")
        _press_escape_closes(page, "#ldap_add_modal")
        expect(not [w for w in mock.writes if w[1].startswith("/admin/ldap/")], f"LDAP writes before delete: {mock.writes}")
        page.click("#ldap_users_list [data-ldap=del]")
        page.wait_for_function("!!document.querySelector('dialog.ui-modal.danger[open]')")
        page.click('dialog.ui-modal.danger[open] [data-act="1"]')
        page.wait_for_timeout(400)
        dels = [w for w in mock.writes if w[0] == "DELETE"]
        expect([d[1] for d in dels] == ["/admin/ldap/users/kim"], f"LDAP DELETE = {dels}")

        # 탭 권한(구현자 D) — 행렬 · admin 행 잠금 · 저장 → 확인 → 취소 → POST 0
        page.click("#acc_tab_tabs")
        page.wait_for_function("document.querySelectorAll('#roleperm_list .acc-matrix tbody tr').length === 6")
        admin_dis = page.evaluate("() => [...document.querySelectorAll('#roleperm_list .acc-matrix tbody tr.locked input')].every((c) => c.disabled)")
        expect(admin_dis, "admin row checkboxes not all disabled")
        expect(page.eval_on_selector("#save_roleperm", "e => e.disabled"), "#save_roleperm enabled before any change")
        page.locator("#roleperm_list input[data-role][data-tab]").first.click()
        expect(not page.eval_on_selector("#save_roleperm", "e => e.disabled"), "#save_roleperm still disabled after change")
        expect((page.text_content("#roleperm_dirty") or "").strip() != "", "#roleperm_dirty empty after change")
        n_w = len(mock.writes)
        page.click("#save_roleperm")
        page.wait_for_function("!!document.querySelector('dialog.ui-modal[open]')")
        page.click('dialog.ui-modal[open] [data-act="0"]')
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.wait_for_timeout(300)
        expect(len(mock.writes) == n_w, f"role perm save cancelled but writes = {mock.writes[n_w:]}")
        page.click("#reload_roleperm")                                          # Phase B — 바뀐 칸이 있으면 확인 뒤 되돌림
        page.wait_for_function("!!document.querySelector('dialog.ui-modal.danger[open]')")
        page.click('dialog.ui-modal.danger[open] [data-act="1"]')
        page.wait_for_function("document.getElementById('save_roleperm').disabled && document.getElementById('reload_roleperm').disabled")
        _wait_grid(page, "#usertab_list")
        page.locator("#usertab_list [data-ut=edit]").first.click()
        page.wait_for_function("!!document.querySelector('dialog.ui-modal[open]')")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")

        _acc_native_calls(page, "console access")
        expect(s.local_write_seen == len(mock.writes), f"intercepted writes {s.local_write_seen} != recorded {len(mock.writes)}")
        s.assert_clean()
    finally:
        s.close()


# ── 33. 콘솔 권한 — security 화면 (가짜 /auth/me, 서버 세션은 admin 그대로 · 쓰기 없음) ───
def scenario_console_access_security(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        mock = _AccessMock()
        mock.install(s)
        page.route(lambda u: urlsplit(u).path == "/auth/me", _fake_me("security", _ROLE_TABS["security"]))
        seen = _req_paths(s)
        _access_open(s)
        tabs = _access_visible_tabs(page)
        expect(tabs == ["acc_tab_signup", "acc_tab_tabs"], f"security sub-tabs = {tabs} (B12: LDAP · policy admin-only)")
        page.locator("#signup_requests_list [data-su=approve]").first.click()
        page.wait_for_function("!!document.querySelector('dialog.ui-modal[open] select')")
        opts = page.evaluate("() => [...document.querySelector('dialog.ui-modal[open] select').options].map((o) => o.value)")
        expect("admin" not in opts and len(opts) == 5, f"security approve roles = {opts} (D2: no admin)")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.wait_for_timeout(300)
        bad = sorted({p for m, p, q in seen if p.startswith(("/admin/ldap/", "/accounts/view-roles", "/accounts/collection"))})
        expect(not bad, f"security requested admin-only APIs: {bad}")
        expect(not mock.writes, f"writes: {mock.writes}")
        _acc_native_calls(page, "access security")
        s.assert_clean()
    finally:
        s.close()


# ── 34. 콘솔 권한 영어 ─────────────────────────────────
def scenario_console_access_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page
        mock = _AccessMock()
        mock.install(s)
        _access_open(s)
        for t in ("users", "tabs", "policy"):
            page.click(f"#acc_tab_{t}")
        _wait_grid(page, "#ldap_users_list")
        page.wait_for_function("document.querySelectorAll('#roleperm_list .acc-matrix tbody tr').length === 6")
        sels = ["#acc_tabs [role=tab]", "#atab_access th", "#atab_access h2", "#atab_access .subtext", "#atab_access .ui-btn",
                "#atab_access label", "#ldap_status_badge", "#ldap_count", "#ldap_add_modal label", "#ldap_add_modal .ui-btn",
                "#ldap_add_modal h2"]
        texts = page.evaluate("(sels) => sels.flatMap((k) => [...document.querySelectorAll(k)].map((e) => [k, e.textContent.trim()]))", sels)
        # 가짜 데이터의 한국어(이름 · 부서 · 사유)는 사용자 값 — 표 본문(td)은 보지 않는다
        offenders = [f"{k}: {t[:60]!r}" for k, t in texts if HANGUL.search(t)]
        expect(len(texts) > 30, f"too few labels collected ({len(texts)})")
        expect(not offenders, f"Hangul on EN access tab: {offenders[:12]}")
        ph = page.get_attribute("#ldap_search", "placeholder") or ""
        expect(not HANGUL.search(ph), f"#ldap_search placeholder: {ph!r}")
        page.click("#acc_tab_signup")
        page.locator("#signup_requests_list [data-su=approve]").first.click()
        page.wait_for_function("!!document.querySelector('dialog.ui-modal[open] select')")
        mt = page.evaluate("() => { const d = document.querySelector('dialog.ui-modal[open]'); return [d.querySelector('h2').textContent,"
                           " ...[...d.querySelectorAll('dt, label, .m-foot button, option')].map((e) => e.textContent)]; }")
        bad = [t for t in mt if HANGUL.search(t)]
        expect(not bad, f"Hangul in EN approve modal: {bad[:8]}")
        page.keyboard.press("Escape")
        s.assert_clean()
    finally:
        s.close()


# ── 35. 자산 저장 흐름 (8단계 S8) — 쓰기는 전부 page.route 가 브라우저 안에서 응답(서버에 닿지 않음) ──
class _AssetWriteMock:
    """자산 쓰기 API 를 가로채 200 으로 답하고 (method, path, body) 를 기록한다."""

    _WRITE = re.compile(r"^/(vulnerabilities/[^/]+/(plan|exception|risk)|assets/owners|settings/risk|assets/refresh)$")

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []

    def match(self, url: str) -> bool:
        return bool(self._WRITE.match(urlsplit(url).path))

    def install(self, s: Session) -> None:
        s.local_writes = lambda req: req.method not in ("GET", "HEAD", "OPTIONS") and self.match(req.url)
        s.page.route(lambda u: self.match(u), self._handle)

    def _handle(self, route) -> None:
        req = route.request
        if req.method in ("GET", "HEAD", "OPTIONS"):
            route.continue_()
            return
        path = urlsplit(req.url).path
        try:
            body = json.loads(req.post_data or "{}")
        except ValueError:
            body = {}
        self.calls.append((req.method, path, body))
        out = {"ok": True}
        if path == "/settings/risk":
            out = {"doa": body.get("doa", 4), "default": 4, "min": 1, "max": 9}
        elif path == "/assets/refresh":
            out = {"status": "success", "source": body.get("source"), "message": "ok"}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(out))

    def of(self, method: str, suffix: str) -> list[dict]:
        return [b for m, p, b in self.calls if m == method and p.endswith(suffix)]


def scenario_assets_saves(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        mock = _AssetWriteMock()
        mock.install(s)
        _assets_open(s, "trivy")
        row = next(r for r in _assets_api(page)["trivy"]["rows"] if r["hostname"] == "web-server-01")
        # ① 조치 계획 저장 → 본문 3필드, M6 닫힘, M4 는 열린 채 다시 그려짐 (InvalidStateError 회귀)
        _open_row(page, "#trivy_table", "web-server-01")
        _wait_shown(page, "#vuln_list_modal")
        _vuln_act(page, "plan")
        _wait_shown(page, "#vuln_action_modal")
        page.wait_for_function("!document.getElementById('vuln_action_modal_save').disabled")
        page.fill("#vuln_plan_text", "패치 예정 (시나리오)")
        page.fill("#vuln_plan_target_date", "2026-12-31")
        page.click("#vuln_action_modal_save")
        _wait_shown(page, "#vuln_action_modal", False)
        plans = mock.of("PUT", "/plan")
        expect(len(plans) == 1 and set(plans[0]) == {"plan_text", "plan_target_date", "plan_updated_by"}, f"plan PUT bodies = {plans}")
        expect(_shown(page, "#vuln_list_modal"), "vuln list closed after the plan save")
        # ② 일괄 2건 → PUT 2번 (차례로)
        page.wait_for_selector("#vuln_list_modal_body .vuln_bulk_cb")
        cbs = page.locator("#vuln_list_modal_body .vuln_bulk_cb")
        n = min(2, cbs.count())
        for i in range(n):
            cbs.nth(i).check()
        page.click('#vuln_list_modal_body [data-vuln-bulk="plan"]')
        _wait_shown(page, "#vuln_action_modal")
        page.fill("#vuln_plan_text", "일괄 계획")
        page.click("#vuln_action_modal_save")
        _wait_shown(page, "#vuln_action_modal", False)
        expect(len(mock.of("PUT", "/plan")) == 1 + n, f"bulk plan PUTs = {len(mock.of('PUT', '/plan')) - 1} (expected {n})")
        # ③ 예외 해제 — MoriUI 확인 상자: [취소] → DELETE 0, [확인] → DELETE 1, 네이티브 confirm 0번
        vid = row["vulns"][0]["vuln_id"]
        page.wait_for_load_state("networkidle")   # ② 저장 뒤 /assets 다시 받기가 끝난 다음에 — 늦게 온 응답이 아래에서 넣은 예외일을 덮으면 [예외 해제]가 안 보인다(경합)
        page.evaluate("(id) => { for (const r of _assetCache.trivy) for (const v of (r.vulns || [])) if (v.vuln_id === id) v.exception_until = '2026-12-31'; }", vid)
        page.evaluate("(id) => openVulnActionModal(id, 'exception')", vid)
        _wait_shown(page, "#vuln_action_modal")
        page.wait_for_selector("#vuln_action_modal_clear", state="visible")
        page.click("#vuln_action_modal_clear")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.click('dialog.ui-modal.danger[open] [data-act="0"]')
        page.wait_for_function("!document.querySelector('dialog.ui-modal.danger[open]')")
        expect(not mock.of("DELETE", "/exception"), "DELETE sent after cancelling the confirm")
        page.click("#vuln_action_modal_clear")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.click('dialog.ui-modal.danger[open] [data-act="1"]')
        _wait_shown(page, "#vuln_action_modal", False)
        expect(len(mock.of("DELETE", "/exception")) == 1, f"DELETE /exception = {len(mock.of('DELETE', '/exception'))}")
        # ④ 위험성 평가 저장 → 본문 8필드, 목록은 같은 호스트 그대로 (B4)
        page.locator("#vuln_list_modal_body [data-vuln-risk]").first.click()
        _wait_shown(page, "#risk_modal")
        page.wait_for_function("!document.getElementById('risk_modal_save').disabled")
        page.click("#risk_modal_save")
        _wait_shown(page, "#risk_modal", False)
        risk = mock.of("PUT", "/risk")
        want = {"impact", "likelihood", "treatment", "accept_reason", "accept_approver", "residual_level", "review_due", "assessed_by"}
        expect(len(risk) == 1 and set(risk[0]) == want, f"risk PUT bodies = {risk}")
        expect("web-server-01" in page.inner_text("#vuln_list_modal_title"), f"vuln list switched host: {page.inner_text('#vuln_list_modal_title')!r}")
        _close_modal(page, "vuln_list_modal")
        # ⑤ 담당자 저장 — 숨긴 줄의 키는 본문에 없다 (B17: 예외 기한 · 사유를 빈 값으로 덮지 않게, PC 는 분류 · 중요도도)
        for tab, host, want_keys in (("zabbix", "db-primary", {"hostname", "owner", "team", "category", "importance"}),
                                     ("fleet", "ops-win-01", {"hostname", "owner", "team"})):
            page.click(f"#asset_tab_{tab}")
            _open_row(page, f"#{tab}_table", host)
            _wait_shown(page, "#host_detail_modal")
            page.locator("#host_detail_body [data-host-edit]").click()
            _wait_shown(page, "#owner_modal")
            page.wait_for_function("!document.getElementById('owner_modal_save').disabled")
            page.fill("#owner_modal_owner", "시나리오담당")
            before = len(mock.of("POST", "/assets/owners"))
            page.click("#owner_modal_save")
            page.wait_for_timeout(400)
            owners = mock.of("POST", "/assets/owners")
            expect(len(owners) == before + 1, f"[{host}] POST /assets/owners = {len(owners) - before}")
            body = owners[-1]
            expect(set(body) <= want_keys | {"email", "scope_tags"} and {"hostname", "owner"} <= set(body), f"[{host}] owner body keys = {sorted(body)}")
            expect(not ({"exception_until", "exception_reason"} & set(body)), f"[{host}] hidden exception keys sent: {sorted(body)}")
            if tab == "fleet":
                expect(not ({"category", "importance"} & set(body)), f"[{host}] PC body carries category/importance: {sorted(body)}")
            if _shown(page, "#owner_modal"):
                _cancel_modal(page, "owner_modal")
            if _shown(page, "#host_detail_modal"):
                _close_modal(page, "host_detail_modal")
        # ⑥ DoA 저장 → {doa: n}
        page.click("#asset_tab_trivy")
        page.wait_for_selector("#doa_input")
        page.select_option("#doa_input", "5")
        page.click("#doa_save")
        page.wait_for_function("(document.getElementById('doa_status')?.textContent || '').trim().length > 0")
        expect(mock.of("PUT", "/settings/risk") == [{"doa": 5}], f"PUT /settings/risk = {mock.of('PUT', '/settings/risk')}")
        # ⑦ 새로고침 → {source:'fleet'} + 결과 띠
        page.click("#asset_tab_fleet")
        page.click('#assets_fleet_section [data-asset-act="refresh"]')
        page.wait_for_selector("#assets_notice .ui-alert")
        expect(mock.of("POST", "/assets/refresh") == [{"source": "fleet"}], f"POST /assets/refresh = {mock.of('POST', '/assets/refresh')}")
        _acc_native_calls(page, "asset saves")
        expect(s.local_write_seen == len(mock.calls), f"intercepted writes {s.local_write_seen} != recorded {len(mock.calls)}")
        s.assert_clean()
    finally:
        s.close()


# ── 36. 자산 가짜 데이터 (8단계 S9) — 쪽 넘김 · 선택 유지 · XSS · 실패 띠 ──
_XSS = "<img src=x onerror=window.__xss=1>"
_XSS_Q = "x');window.__xss=1;//"


def _assets_fake() -> dict:
    vulns = []
    for i in range(25):
        vulns.append({"vuln_id": f"v-{i}" if i else _XSS_Q, "cve": f"CVE-2026-{1000 + i}" if i else _XSS, "severity": ["critical", "high", "medium"][i % 3],
                      "package_name": _XSS if i == 1 else f"pkg{i}", "installed_version": "1.0", "fixed_version": "1.1" if i % 2 else "",
                      "detected_at": "2026-11-20T00:00:00Z", "plan_text": _XSS if i == 2 else ("계획" if i % 4 == 0 else ""),
                      "plan_target_date": "2020-01-01" if i % 8 == 0 else ("2099-01-01" if i % 4 == 0 else ""), "plan_updated_by": "",
                      "exception_until": "2099-01-01" if i % 5 == 1 else ("2020-01-01" if i % 5 == 2 else ""),
                      "exception_reason": _XSS if i % 5 == 1 else "", "exception_updated_by": "", "action_updated_at": ""})
    for v in vulns:      # 서버 값(metrics.remediation_state) — 화면은 이 칸만 읽는다. 날짜는 2020(지남) · 2099(남음) 뿐이라 문자열 비교로 충분
        if v["exception_until"]:
            v["remediation_state"] = "exception" if v["exception_until"] > "2050" else "exception_expired"
        elif v["plan_text"]:
            v["remediation_state"] = "overdue" if "" < v["plan_target_date"] < "2050" else "planned"
        else:
            v["remediation_state"] = "no_plan"
        v["remediation_host_level"] = False
    host = {"host_id": _XSS_Q, "hostname": _XSS, "asset_type": "server", "platform": "linux", "primary_ip": "10.0.0.9", "status": "online",
            "risk_score": 50, "last_seen_at": "2026-11-28T00:00:00Z", "owner": _XSS, "team": _XSS, "category": _XSS, "importance": "상",
            "exception_until": "", "exception_reason": "", "action_plan": "", "action_target_date": ""}
    row = {"host_id": _XSS_Q, "hostname": _XSS, "critical": 9, "high": 8, "medium": 8, "low": 0, "info": 0, "total": 25,
           "latest_cve": _XSS, "latest_detected_at": "2026-11-20T00:00:00Z", "action_plan": "", "action_target_date": "", "action_updated_by": "",
           "exception_until": "", "vuln_plans_count": 0, "vuln_exceptions_count": 0, "has_vuln_plans": False, "has_vuln_exceptions": False, "vulns": vulns}
    return {"generated_at": "2026-11-28T00:00:00Z", "fleet": {"hosts": [], "total": 0, "online": 0, "offline": 0},
            "zabbix": {"hosts": [host], "total": 1, "online": 1, "offline": 0},
            "trivy": {"rows": [row], "total_vulns": 25, "critical": 9, "high": 8, "affected_hosts": 1}}


def scenario_assets_fake(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        state = {"assets": 200, "risk": 500}
        fake = _assets_fake()

        def _assets(route) -> None:
            if route.request.method != "GET" or "format=csv" in route.request.url:
                route.continue_()
            elif state["assets"] != 200:
                route.fulfill(status=state["assets"], content_type="application/json", body=json.dumps({"detail": "점검 중 (가짜 503)"}))
            else:
                route.fulfill(status=200, content_type="application/json", body=json.dumps(fake, ensure_ascii=False))

        page.route(lambda u: urlsplit(u).path == "/assets", _assets)
        page.route(lambda u: urlsplit(u).path == "/vulnerabilities/risk-summary",
                   lambda route: route.fulfill(status=state["risk"], content_type="application/json", body='{"detail":"boom"}'))
        _assets_open(s, "zabbix")
        _wait_asset_rows(page, "#zabbix_table", 1)
        _acc_no_xss(page, "server table")
        _open_row(page, "#zabbix_table", "img")
        _wait_shown(page, "#host_detail_modal")
        page.wait_for_timeout(300)
        _acc_no_xss(page, "host detail")
        _close_modal(page, "host_detail_modal")
        page.click("#asset_tab_trivy")
        _wait_asset_rows(page, "#trivy_table", 1)
        # risk-summary 500 → 위험점수 칸은 '-' (가짜 점수 금지)
        page.wait_for_timeout(300)
        risk_cell = page.evaluate("() => { const r = document.querySelector('#trivy_table tbody tr'); return r ? r.children[1].textContent.trim() : null; }")
        expect(risk_cell == "-", f"risk score cell with risk-summary 500 = {risk_cell!r}")
        _acc_no_xss(page, "trivy table")
        _open_row(page, "#trivy_table", "img")
        _wait_shown(page, "#vuln_list_modal")
        _wait_asset_rows(page, "#vuln_list_modal_body", 10)                          # 25행 → 쪽 넘김 (10행씩)
        _acc_no_xss(page, "vuln list")
        page.locator("#vuln_list_modal_body .vuln_bulk_cb").first.check()
        page.locator('#vuln_list_modal_body .ui-pager [data-page="2"]').first.click()
        page.wait_for_function("document.querySelector('#vuln_list_modal_body tbody tr[data-i=\"10\"]') !== null")
        expect(page.inner_text("#vuln_bulk_count").strip() == "1", f"selection lost after paging: {page.inner_text('#vuln_bulk_count')!r}")
        page.check("#vuln_bulk_all")
        expect(page.inner_text("#vuln_bulk_count").strip() == "25", f"select-all picked {page.inner_text('#vuln_bulk_count')!r} (expected all 25)")
        page.uncheck("#vuln_bulk_all")
        expect(page.inner_text("#vuln_bulk_count").strip() == "0", "select-all off did not clear")
        states = page.evaluate("() => [...new Set([...document.querySelectorAll('#vuln_list_modal_body [data-status^=\"remediation:\"]')].map((e) => e.getAttribute('data-status')))]")
        expect(len(states) >= 2, f"remediation badges on page 2: {states}")
        _vuln_act(page, "exception")
        _wait_shown(page, "#vuln_action_modal")
        _acc_no_xss(page, "vuln action modal")
        _cancel_modal(page, "vuln_action_modal")
        _close_modal(page, "vuln_list_modal")
        page.click('#assets_trivy_section [data-asset-act="export"]')
        _wait_shown(page, "#report_preview_modal")
        page.wait_for_selector("#report_preview_body table")
        _acc_no_xss(page, "csv preview")
        _close_modal(page, "report_preview_modal")
        # /assets 503 → 실패 띠 + [다시 시도], 앞서 그린 표는 남는다
        state["assets"] = 503
        page.evaluate("loadAssets()")
        page.wait_for_selector("#assets_notice .ui-alert")
        expect(page.locator("#assets_notice button").count() >= 1, "no retry button in the failure band")
        expect(_asset_rows(page, "#trivy_table") == 1, "old rows wiped after a failed reload")
        state["assets"] = 200
        page.locator("#assets_notice button").first.click()
        page.wait_for_function("!document.querySelector('#assets_notice .ui-alert')")
        _acc_native_calls(page, "assets fake")
        s.assert_clean()
    finally:
        s.close()


# ── 37. 자산 영어 (8단계 S10) — 데이터 값(분류 · 팀 · 담당자 한국어)은 빼고 본다 ──
def _asset_hangul(page, sel: str) -> list:
    return page.evaluate(
        """(s) => [...document.querySelectorAll(s)].filter((e) => e.checkVisibility()).map((e) => e.textContent.trim())
             .filter((t) => /[가-힣]/.test(t)).slice(0, 8)""", sel)


def scenario_assets_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page
        # 호스트 상태는 고정값으로 — 데모 Zabbix 소스는 시드 5분 뒤 stale 이 되어 실데이터의 'Online' 은 시각에 기댄다. 배지의 영어 글자 검사는 그대로(더 엄격히: 정확히 일치)
        _pin_host_status(page, {"db-primary": "online", _HOST_FIX: "stale"})
        _assets_open(s)
        page.wait_for_function("document.querySelectorAll('#fleet_kpis .ui-kpi').length === 3")
        for t in ("fleet", "zabbix", "trivy", "mine"):
            page.click(f"#asset_tab_{t}")
            sel = (f"#asset_sub_tabs [role=tab], #assets_{t}_section h2, #assets_{t}_section .subtext, #assets_{t}_section .ui-kpi .k, "
                   f"#assets_{t}_section th, #assets_{t}_section .ui-btn, #assets_{t}_section option, #assets_{t}_section .tb-lbl, "
                   f"#assets_{t}_section .count, #assets_{t}_section .asset-hint, #assets_{t}_section [data-status]")
            hits = _asset_hangul(page, sel)
            expect(not hits, f"[{t}] Hangul in English UI: {hits}")
        page.click("#asset_tab_trivy")
        page.wait_for_selector("#risk_matrix_box [data-risk-cell]")
        hits = _asset_hangul(page, "#risk_matrix_box th, #risk_matrix_box .risk-cell, #risk_matrix_box .ui-chip, #risk_matrix_box p, #risk_doa_ctl, #risk_matrix_assessed")
        expect(not hits, f"risk matrix Hangul: {hits}")
        page.locator('#risk_matrix_box [data-risk-level="매우높음"]').click()
        _wait_shown(page, "#risk_bucket_modal")
        title = page.inner_text("#risk_bucket_modal_title")
        expect("Very high" in title and not HANGUL.search(title), f"bucket title = {title!r}")
        hits = _asset_hangul(page, "#risk_bucket_modal th, #risk_bucket_modal .ui-btn, #risk_bucket_modal [data-status]")
        expect(not hits, f"bucket modal Hangul: {hits}")
        page.locator("#risk_bucket_modal_body [data-vuln-risk]").first.click()
        _wait_shown(page, "#risk_modal")
        _risk_modal_loaded(page)
        hits = _asset_hangul(page, "#risk_modal h2, #risk_modal label, #risk_modal option, #risk_modal .hint, #risk_modal .ui-btn, #risk_modal_grade, #risk_provenance dt, #risk_provenance h3")
        expect(not hits, f"risk modal Hangul: {hits}")
        _cancel_modal(page, "risk_modal")
        _close_modal(page, "risk_bucket_modal")
        _open_row(page, "#trivy_table", "web-server-01")
        _wait_shown(page, "#vuln_list_modal")
        hits = _asset_hangul(page, "#vuln_list_modal h2, #vuln_list_modal th, #vuln_list_modal .ui-btn, #vuln_list_modal [data-status], #vuln_list_modal .tb-lbl, #vuln_list_modal .hint")
        expect(not hits, f"vuln list Hangul: {hits}")
        _vuln_act(page, "plan")
        _wait_shown(page, "#vuln_action_modal")
        hits = _asset_hangul(page, "#vuln_action_modal h2, #vuln_action_modal label, #vuln_action_modal .ui-btn, #vuln_action_modal_meta dt")
        expect(not hits, f"vuln action modal Hangul: {hits}")
        _cancel_modal(page, "vuln_action_modal")
        _close_modal(page, "vuln_list_modal")
        page.click("#asset_tab_zabbix")
        _open_row(page, "#zabbix_table", "db-primary")
        _wait_shown(page, "#host_detail_modal")
        page.wait_for_timeout(400)
        st = page.inner_text("#host_detail_body [data-status^='host:']") if page.locator("#host_detail_body [data-status^='host:']").count() else ""
        expect(st.strip() == "Online", f"host status badge = {st!r}")
        hits = _asset_hangul(page, "#host_detail_modal h2, #host_detail_modal h3, #host_detail_modal dt, #host_detail_modal .ui-btn, #host_detail_modal .ui-kpi .k")
        expect(not hits, f"host detail Hangul: {hits}")
        page.locator("#host_detail_body [data-host-edit]").click()
        _wait_shown(page, "#owner_modal")
        hits = _asset_hangul(page, "#owner_modal h2, #owner_modal label, #owner_modal .ui-btn, #owner_modal option")
        expect(not hits, f"owner modal Hangul: {hits}")
        _cancel_modal(page, "owner_modal")
        _close_modal(page, "host_detail_modal")
        badge = _host_badge(page, "#zabbix_table", "db-primary")
        expect(badge == ["host:online", "Online"], f"host status badge in table = {badge!r}")
        hits = _asset_hangul(page, "#zabbix_table [data-status^='host:']")
        expect(not hits, f"host status badges Hangul: {hits}")
        # 오래된 데이터(Stale data) 배지 · 조치현황 패키지/버킷 · 미연결 계정 호스트 · 독 숨김 — 영어
        _host_detail_fixture_checks(page, "en")
        s.assert_clean()
    finally:
        s.close()


# ── 38 ~. 심사 준비 (9단계 — docs/redesign-georu-step9-spec.md §10) ────────────────────────
# S0 은 개편 **전** 화면에서도 통과하는 숫자 고정 시나리오다(R1 — 숫자가 조용히 바뀌지 않았다는 증거).
# 선택자는 개편 뒤에도 남는 id · data-status 를 먼저 쓰고, 옛 마크업은 보조로만 본다.
def _cmp_api(page) -> dict:
    return page.evaluate(
        """async () => { const g = async (u) => { const r = await fetch(u); return r.ok ? r.json() : null; };
          return { pdca: await g('/compliance/pdca'), tree: await g('/controls/tree') }; }"""
    )


_CMP_PROBE = r"""() => {
  const txt = (sel) => (document.querySelector(sel)?.textContent || '').replace(/\s+/g, ' ').trim();   // 접힌 곳도 읽게 textContent
  const kpis = [...document.querySelectorAll('#pdca_cards .ui-kpi .v, #pdca_cards .metric-value')].map((e) => e.textContent.trim());
  const pend = document.querySelector('#pdca_pending_table');
  let rows = 0;
  if (pend) {
    const pager = pend.querySelector('.ui-pager');
    if (pager && !pager.hidden) { const m = (pager.querySelector('span')?.textContent || '').match(/(\d+)\s*$/); rows = m ? Number(m[1]) : -1; }
    else { const dr = pend.querySelectorAll('tbody tr[data-i]'); rows = dr.length || [...pend.querySelectorAll('tbody tr')].filter((tr) => !tr.querySelector('.ui-empty')).length; }
  }
  const box = document.querySelector('#control_tree_box');
  let drafts = box ? box.querySelectorAll('[data-status="catalog:draft"]').length : 0;
  if (box && !drafts) {   // 개편 전 마크업 — 초안 꼬리표 글자
    const lbl = (window.t ? window.t('dash.ctl.draft', 'draft') : 'draft').trim();
    drafts = [...box.querySelectorAll('span[title]')].filter((s) => s.textContent.trim() === lbl).length;
  }
  return { pct: txt('#pdca_readiness_pct'), kpis, rows, cov: txt('#control_tree_coverage'), drafts };
}"""


def _cmp_open(s: Session) -> None:
    s.open_ui()
    s.tab("compliance")
    page = s.page
    page.wait_for_selector("#tab_compliance.tab-panel.active", state="visible")
    page.wait_for_function("/%$/.test(document.getElementById('pdca_readiness_pct')?.textContent || '')")


def scenario_compliance_baseline(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        _cmp_open(s)
        api = _cmp_api(page)
        pdca, tree = api["pdca"], api["tree"]
        expect(pdca and tree, "GET /compliance/pdca · /controls/tree failed")
        page.wait_for_function(
            "(n) => (document.getElementById('control_tree_coverage')?.textContent || '').includes(n)",
            arg=f"{tree['coverage']['connected']['covered']}/{tree['coverage']['connected']['total']}")
        page.wait_for_timeout(300)
        got = page.evaluate(_CMP_PROBE)
        # ① 준비율 링 = round(pass / total_checks × 100) — 서버 pass_rate 가 아님 (D1)
        tc, sc = pdca["total_checks"], pdca["status_counts"]
        want_pct = f"{round(sc['pass'] / tc * 100)}%" if tc else "–"
        expect(got["pct"] == want_pct, f"ring {got['pct']!r} != {want_pct!r} (pass {sc['pass']} / total_checks {tc})")
        # ② KPI 첫 두 장 = 미조치 합계 · 기한 초과 (서버 값)
        expect(len(got["kpis"]) >= 2 and got["kpis"][0] == str(pdca["pending_count"]) and got["kpis"][1] == str(pdca["overdue_count"]),
               f"KPI values {got['kpis']} != pending {pdca['pending_count']} · overdue {pdca['overdue_count']}")
        # ③ 미조치 표 전체 행 수 = pending_count
        expect(got["rows"] == pdca["pending_count"], f"pending rows {got['rows']} != {pdca['pending_count']}")
        # ④ 커버리지 — 서버 connected(지금 보고 중인 소스 기준) · review 그대로. 타일은 커버리지 하나 + 검토 진행률
        cov = tree["coverage"]
        for frag in (f"{cov['connected']['pct']}%", f"{cov['connected']['covered']}/{cov['connected']['total']}",
                     f"{cov['review']['reviewed']}/{cov['review']['total']}"):
            expect(frag in got["cov"], f"coverage text missing {frag!r}: {got['cov'][:200]!r}")
        # ⑤ 초안 꼬리표 수 = status != reviewed 통제 수 (접혀 있어도 DOM 에 있음)
        n_draft = sum(1 for fw in tree["tree"] for d in fw["domains"] for sec in d["sections"] for c in sec["controls"]
                      if c.get("status") != "reviewed")
        expect(got["drafts"] == n_draft, f"draft tags {got['drafts']} != {n_draft}")
        s.assert_clean()
    finally:
        s.close()


def _cmp_tabs(page) -> dict:
    return page.evaluate(
        """() => { const tabs = [...document.querySelectorAll('#cmp_tabs [role="tab"]')];
          return { keys: tabs.map((t) => t.getAttribute('data-cmp-tab') || t.id.replace('cmp_tab_', '')),
                   selected: tabs.filter((t) => t.getAttribute('aria-selected') === 'true').map((t) => t.id),
                   focus: document.activeElement && document.activeElement.id,
                   panels: [...document.querySelectorAll('#tab_compliance [role="tabpanel"]')].filter((p) => !p.hidden).map((p) => p.id) }; }"""
    )


def _cmp_inline(page, scope: str) -> dict:
    """인라인 style · on* 처리기 수 (MoriUI.table 의 화면 낭독기용 caption style · 패널 폭 변수(--panel-w, MoriUI.panel)는 공용 부품이라 뺀다)."""
    return page.evaluate(
        """(s) => { const root = document.querySelector(s); if (!root) return { style: -1, on: -1 };
          const all = [root, ...root.querySelectorAll('*')];
          const panelVar = (e) => e.classList.contains('ui-panel') && /^(\\s*--panel-w(-def)?:[^;]*;?)+\\s*$/.test(e.getAttribute('style') || '');
          return { style: all.filter((e) => e.hasAttribute('style') && e.tagName !== 'CAPTION' && !panelVar(e)).map((e) => e.tagName + '#' + e.id + '.' + e.className).slice(0, 5),
                   on: all.filter((e) => [...e.attributes].some((a) => /^on/i.test(a.name))).map((e) => e.tagName + '#' + e.id).slice(0, 5) }; }""", scope)


def scenario_compliance_todo(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        s.open_ui()
        s.tab("compliance")
        page.wait_for_function("/%$/.test(document.getElementById('pdca_readiness_pct')?.textContent || '')")
        page.wait_for_selector("#pdca_pending_table table")
        pdca = _cmp_api(page)["pdca"]
        # 탭이 그려진 뒤로는 하위 탭 · 모달 · 미리보기가 /compliance/pdca 를 다시 받지 않는다 (B15 — 홈의 헤더도 따로 받으므로 그 뒤부터 센다)
        page.wait_for_load_state("networkidle")
        pdca_req: list[str] = []
        page.on("request", lambda r: pdca_req.append(r.url) if urlsplit(r.url).path == "/compliance/pdca" else None)
        # 하위 탭 6개(admin) · 선택 하나 · → 키로 다음 탭(포커스 · 패널)
        st = _cmp_tabs(page)
        expect(st["keys"] == ["todo", "catalog", "evidence", "privacy", "scan", "reports"], f"compliance tabs = {st['keys']}")
        expect(st["selected"] == ["cmp_tab_todo"] and st["panels"] == ["cmp_p_todo"], f"initial tab state {st}")
        page.focus("#cmp_tab_todo")
        page.keyboard.press("ArrowRight")
        st = _cmp_tabs(page)
        expect(st["selected"] == ["cmp_tab_catalog"] and st["focus"] == "cmp_tab_catalog" and st["panels"] == ["cmp_p_catalog"],
               f"ArrowRight → {st}")
        page.keyboard.press("End")
        expect(_cmp_tabs(page)["selected"] == ["cmp_tab_reports"], "End → reports")
        page.keyboard.press("Home")
        expect(_cmp_tabs(page)["selected"] == ["cmp_tab_todo"], "Home → todo")
        # 도넛 — role=img · aria-label 에 값, 인라인 style 없음(D5)
        ring = page.evaluate("() => { const r = document.getElementById('pdca_readiness_ring'); return { role: r.getAttribute('role'), label: r.getAttribute('aria-label'), svg: !!r.querySelector('svg') }; }")
        expect(ring["role"] == "img" and ring["svg"] and ring["label"], f"ring a11y {ring}")
        # 미조치 표 — 첫 행 = 서버 첫 행(기본 정렬은 서버 순서, R13), 출처 칩 4개(B9)
        rows = pdca["pending_remediations"]
        first = page.inner_text("#pdca_pending_table tbody tr[data-i='0'] td:nth-child(2)").strip()
        expect(first == rows[0]["control_id"], f"first pending row {first!r} != API {rows[0]['control_id']!r}")
        expect(page.locator("#pdca_pending_sources .ui-chip").count() == 4, "pending source chips != 4")
        # 기한 지남 배지 수 = overdue_count (B4) — 쪽당 100 으로 넓혀 모두 센다
        sel = page.locator("#pdca_pending_table .ui-pager select")
        if sel.count() and not page.evaluate("document.querySelector('#pdca_pending_table .ui-pager').hidden"):
            sel.select_option("100")
        n_over = page.locator('#pdca_pending_table [data-status="remediation:overdue"]').count()
        expect(n_over == pdca["overdue_count"], f"overdue badges {n_over} != overdue_count {pdca['overdue_count']}")
        if sel.count():
            sel.select_option("10")
        # 정렬 · 쪽 넘김 (20행 → 2쪽)
        if len(rows) > 10:
            page.click('#pdca_pending_table .ui-pager [data-page="2"]')
            page.wait_for_function("document.querySelector('#pdca_pending_table .ui-pager [aria-current=\"page\"]')?.textContent === '2'")
            page.click('#pdca_pending_table .ui-pager [data-page="1"]')
        # 정렬 — 정렬 머리가 있으면 통제 ID 로 눌러 본다(기본은 서버 순서 — 누르기 전 첫 행은 위에서 확인)
        if page.locator('#pdca_pending_table button.sort[data-sort="control_id"]').count():
            page.click('#pdca_pending_table button.sort[data-sort="control_id"]')
            ids = page.eval_on_selector_all("#pdca_pending_table tbody tr td:nth-child(2)", "els => els.map((e) => e.textContent.trim())")
            expect(ids == sorted(ids, key=lambda x: [(0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"(\d+)", x) if p]),
                   f"control ids not sorted after click: {ids[:5]}")
            expect(page.get_attribute('#pdca_pending_table th:nth-child(2)', "aria-sort") == "ascending", "aria-sort not ascending")
        # "미조치 합계" 타일 → PDCA Do 모달(<dialog>) → Esc
        page.click('#pdca_cards .ui-kpi[data-cmp="pdca-do"] >> nth=0')
        page.wait_for_selector("#pdca_do_modal.is-open")   # Phase B — 슬라이드 패널 `todo`
        page.wait_for_selector("#pdca_do_modal_body table")
        expect(page.locator("#pdca_do_modal_body tbody tr[data-i]").count() == min(25, len(rows)), "PDCA Do modal rows")
        _press_escape_closes(page, "#pdca_do_modal")
        # CSV → 미리보기(GET) → 닫기 (내려받기는 누르지 않는다)
        page.click("#pdca_pending_csv_btn")
        _wait_shown(page, "#report_preview_modal")
        page.wait_for_function("!/로딩|Loading/.test(document.getElementById('report_preview_body')?.textContent || '')")
        _close_modal(page, "report_preview_modal")
        # 인라인 style · on* 0 (할 일 패널 · 히어로 · KPI), /compliance/pdca 요청 1번
        for scope in ("#pdca_hero", "#pdca_cards", "#cmp_tabs", "#cmp_p_todo", "#pdca_do_modal"):
            got = _cmp_inline(page, scope)
            expect(not got["style"] and not got["on"], f"{scope} inline style/on*: {got}")
        expect(not pdca_req, f"/compliance/pdca re-requested {len(pdca_req)}x by sub-tabs · modals (expected 0)")
        s.assert_clean()
    finally:
        s.close()


# monitor · auditor 는 증적 API 를 한 번도 부르지 않는다 (§9 — /compliance/soa 는 지금 403 이 났다, B1)
_CMP_EVIDENCE_API = re.compile(r"^/(compliance/soa|controls/|privacy/|gaps/|evidence(?:$|[/?]))")


def _cmp_fake_tree_no_edit(route) -> None:
    d = route.fetch().json()
    d["can_edit"] = False
    route.fulfill(status=200, content_type="application/json", body=json.dumps(d, ensure_ascii=False))


def scenario_compliance_roles(browser) -> None:
    for role in ("monitor", "auditor", "security", "admin"):
        s = Session(browser)
        try:
            page = s.page
            ev_req: list[str] = []
            page.on("request", lambda r, seen=ev_req: seen.append(urlsplit(r.url).path) if _CMP_EVIDENCE_API.match(urlsplit(r.url).path) else None)
            if role != "admin":
                page.route(lambda u: urlsplit(u).path == "/auth/me", _fake_me(role, _ROLE_TABS[role]))
            if role == "security":   # 서버 세션은 admin 이라 can_edit 만 바꿔 준다 (security 는 서버가 원래 can_edit=false)
                page.route(lambda u: urlsplit(u).path == "/controls/tree", _cmp_fake_tree_no_edit)
            s.open_ui()
            page.wait_for_function(f"_currentUserRole === '{role}'")
            s.tab("compliance")
            page.wait_for_function("/%$|–/.test(document.getElementById('pdca_readiness_pct')?.textContent || '')")
            page.wait_for_selector("#cmp_tabs [role=tab]")
            page.wait_for_timeout(500)
            keys = _cmp_tabs(page)["keys"]
            if role in ("monitor", "auditor"):
                expect(keys == ["todo", "reports"], f"[{role}] tabs = {keys}")
                expect(not _vis(page, "#soa_card"), f"[{role}] #soa_card visible")
                expect(not _vis(page, "#control_tree_card"), f"[{role}] #control_tree_card visible")
                page.click("#cmp_tab_reports")
                page.wait_for_selector("#report_download_area :is(article, div, a)")
                page.wait_for_timeout(300)
                expect(not ev_req, f"[{role}] evidence API requested: {sorted(set(ev_req))}")
                # 히어로 빈 상태 CTA(통제 카탈로그로)는 볼 수 있는 역할에게만
                expect(page.locator('#pdca_hero [data-cmp="goto-catalog"]').count() == 0, f"[{role}] catalog CTA shown")
            else:
                expect(keys == ["todo", "catalog", "evidence", "privacy", "scan", "reports"], f"[{role}] tabs = {keys}")
                page.wait_for_selector("#soa_card:not(.hidden) #soa_summary .ui-kpi")
                expect(page.locator("#soa_summary .ui-kpi").count() == 7, f"[{role}] SoA KPI != 7")
                page.click("#cmp_tab_catalog")
                expect(_vis(page, "#control_tree_card"), f"[{role}] #control_tree_card hidden")
                page.wait_for_function("document.querySelectorAll('#control_tree_box .cmp-ctl, #control_tree_box [onclick^=\"toggleControlDetail\"]').length > 0")
                n_edit = page.locator('#control_tree_box [data-cmp="ctl-edit"], #control_tree_box [data-cmp="ctl-del"]').count()
                if role == "security":
                    expect(not _vis(page, "#ctl_admin_bar"), f"[{role}] #ctl_admin_bar visible (can_edit=false)")
                    expect(n_edit == 0, f"[{role}] edit/delete buttons = {n_edit}")
                else:
                    expect(_vis(page, "#ctl_admin_bar"), f"[{role}] #ctl_admin_bar hidden")
                    if page.locator("#control_tree_box .cmp-ctl").count():     # 옮긴 뒤(②) — 보이는 수정 · 삭제 단추(B3)
                        expect(n_edit > 0, f"[{role}] edit/delete buttons = 0")
                # 행 상세 → 상태 폼(admin · security 모두)
                head = page.locator('#control_tree_box [data-cmp="ctl-toggle"]')
                if head.count():
                    page.evaluate("() => { const d = document.querySelector('#control_tree_box details'); if (d) d.open = true; }")
                    head.first.click()
                    page.wait_for_selector('#control_tree_box select[id^="cst_status_"]')
            s.assert_clean()
        finally:
            s.close()


class _CmpWriteMock:
    """심사 준비 쓰기 API 를 가로채 200 으로 답하고 (method, path, body) 를 기록한다 — 서버에 닿지 않는다."""

    _WRITE = re.compile(r"^/(controls(/.*)?|privacy/.*)$")

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []

    def install(self, s: Session) -> None:
        s.local_writes = lambda req: req.method not in ("GET", "HEAD", "OPTIONS") and bool(self._WRITE.match(urlsplit(req.url).path))
        s.page.route(lambda u: bool(self._WRITE.match(urlsplit(u).path)), self._handle)

    def _handle(self, route) -> None:
        req = route.request
        if req.method in ("GET", "HEAD", "OPTIONS"):
            route.fallback()                     # GET 은 뒤에 붙인 가짜 응답(있으면) 또는 서버로
            return
        path = urlsplit(req.url).path
        try:
            body = json.loads(req.post_data or "{}")
        except ValueError:
            body = {}
        self.calls.append((req.method, path, body))
        out: dict = {"ok": True}
        if req.method == "PUT" and path.startswith("/controls/status/"):
            out = {**body, "updated_at": "2026-11-29T00:00:00Z", "updated_by": "scenario"}
        elif path.endswith("/review"):
            out = {"ok": True, "review_status": "confirmed" if body.get("action") == "confirm" else "pending"}
        elif path.endswith("/code-review/scan"):
            out = {"ok": True, "owner": "acme", "repo": "app", "workflow": body.get("workflow", "")}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(out))

    def of(self, method: str, prefix: str) -> list[tuple[str, dict]]:
        return [(p, b) for m, p, b in self.calls if m == method and p.startswith(prefix)]


_CMP_XSS_REC = [
    {"id": "ev-x1", "title": _XSS + " 회의록", "body": "본문 <script>window.__xss=1</script>", "source": "manual",
     "collected_at": "2026-11-01", "collected_by": "kim", "reference": "javascript:window.__xss=1"},
    {"id": "ev-x2", "title": "정상 링크", "body": "", "source": "manual", "collected_at": "2026-11-02", "collected_by": "lee",
     "reference": "https://example.com/doc"},
    {"id": "ev-x3", "title": "자동 스냅샷", "body": "[Zabbix] 호스트 3\nhost-a\nhost-b", "source": "auto",
     "collected_at": "2026-11-03", "collected_by": "system", "reference": ""},
    {"id": "ev-x4", "title": "네 번째", "body": "x", "source": "manual", "collected_at": "2026-11-04", "collected_by": "kim", "reference": "/docs/rel"},
]


def _cmp_catalog_open(s: Session) -> None:
    page = s.page
    s.open_ui()
    s.tab("compliance")
    page.wait_for_selector("#cmp_tabs [role=tab]")
    page.click("#cmp_tab_catalog")
    page.wait_for_selector("#control_tree_box .cmp-ctl", state="attached")   # 접힌 도메인 안이라 보이지 않을 수 있다


def scenario_compliance_catalog(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        mock = _CmpWriteMock()
        mock.install(s)
        tree_get: list[str] = []
        detail_get: list[str] = []
        page.on("request", lambda r: tree_get.append(r.url) if r.method == "GET" and urlsplit(r.url).path == "/controls/tree" else None)
        page.on("request", lambda r: detail_get.append(r.url) if r.method == "GET" and re.fullmatch(r"/controls/detail/[^/]+", urlsplit(r.url).path) else None)

        def _detail(route) -> None:              # 실제 상세 + 가짜 수기 증적(XSS · javascript: 참조)
            d = route.fetch().json()
            d["evidence_records"] = _CMP_XSS_REC
            route.fulfill(status=200, content_type="application/json", body=json.dumps(d, ensure_ascii=False))
        page.route(lambda u: re.fullmatch(r"/controls/detail/[^/]+", urlsplit(u).path) is not None, _detail)
        _cmp_catalog_open(s)
        page.wait_for_load_state("networkidle")
        n_tree = len(tree_get)
        # 도메인 펼침 → 행 머리 클릭 → aria-expanded=true → 상태 폼
        page.evaluate("() => { const d = document.querySelector('#control_tree_box details.cmp-ctl-dom, #control_tree_box details'); if (d) d.open = true; }")
        head = page.locator('#control_tree_box details[open] [data-cmp="ctl-toggle"]').first
        cid = head.get_attribute("data-ctl")
        head.click()
        expect(head.get_attribute("aria-expanded") == "true", "row head aria-expanded != true")
        k = page.evaluate("(i) => encodeURIComponent(i)", cid)
        page.wait_for_selector(f'[id="cst_status_{k}"]')
        expect(page.locator(f'label[for="cst_status_{k}"]').count() == 1, "status select has no visible <label for>")
        page.select_option(f'[id="cst_status_{k}"]', "부분이행")
        page.click(f'[data-cmp="ctl-save"][data-ctl="{cid}"]')
        page.wait_for_function("(k) => /t-success/.test(document.getElementById('cst_msg_' + k)?.className || '')", arg=k)
        puts = mock.of("PUT", "/controls/status/")
        expect(len(puts) == 1, f"PUT /controls/status = {len(puts)} (expected 1)")
        expect(set(puts[0][1]) == {"status", "owner", "due_date", "improvement_plan", "exception_reason"}, f"PUT body keys {sorted(puts[0][1])}")
        expect(puts[0][1]["status"] == "부분이행", f"PUT status {puts[0][1]['status']!r} (server value must stay Korean — R9)")
        row = page.locator(f'#control_tree_box .cmp-ctl[data-ctl="{cid}"]')
        expect(row.locator('[data-status="control:부분이행"]').count() >= 1, "row has no control:부분이행 badge after save")
        page.wait_for_timeout(300)
        expect(len(tree_get) == n_tree, f"/controls/tree re-fetched after status save ({len(tree_get) - n_tree}x)")
        # 증적 누적 보기 → <dialog> · 가짜 기록이 글자로만 · javascript: 링크 없음(B10) · 4건째는 접이
        page.click(f'#control_tree_box [data-cmp="ev-open"][data-ctl="{cid}"]')
        page.wait_for_selector("#evidence_modal.is-open .ui-timeline")   # Phase B — 슬라이드 패널 `evidence`
        _acc_no_xss(page, "evidence modal")
        expect(page.locator('#evidence_modal a[href^="javascript"]').count() == 0, "javascript: reference became a link")
        expect(page.locator('#evidence_modal a[href="https://example.com/doc"][rel~="noopener"]').count() == 1, "https reference not linked")
        expect(_XSS in page.inner_text("#evidence_modal_body"), "XSS title not shown as text")
        expect(page.locator("#evidence_modal details.ui-fold > summary").count() >= 2, "auto body · more fold missing")
        # 삭제 → 위험 확인 → Esc → DELETE 없음
        page.click('#evidence_modal [data-cmp="ev-del"][data-ev="ev-x2"]')
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal.danger[open]')")
        expect(not mock.of("DELETE", "/controls/"), f"DELETE sent after cancel: {mock.of('DELETE', '/controls/')}")
        expect(page.evaluate(_OPEN_JS, "evidence_modal"), "evidence panel closed by the confirm Esc")
        # 빈 제목 기록 → 요청 없음 · aria-invalid, 제목 넣고 기록 → POST 1번 · 상세 다시 받음(B12)
        page.click(f'#evidence_modal [data-cmp="ev-add"][data-ctl="{cid}"]')
        expect(page.get_attribute(f'[id="evr_title_{k}"]', "aria-invalid") == "true", "empty title not flagged")
        expect(not mock.of("POST", "/controls/detail/"), "POST sent with empty title")
        n_det = len(detail_get)
        page.fill(f'[id="evr_title_{k}"]', "시나리오 기록")
        page.fill(f'[id="evr_ref_{k}"]', "https://example.com/x")
        page.click(f'#evidence_modal [data-cmp="ev-add"][data-ctl="{cid}"]')
        page.wait_for_function("(n) => n", arg=True)
        page.wait_for_timeout(500)
        posts = mock.of("POST", "/controls/detail/")
        expect(len(posts) == 1 and set(posts[0][1]) == {"title", "body", "collected_at", "reference"}, f"evidence POST = {posts}")
        expect(len(detail_get) > n_det, "detail not re-fetched after recording (B12 — _refreshControlDetail)")
        page.keyboard.press("Escape")
        page.wait_for_function(f"!({_OPEN_JS})('evidence_modal')")
        # 통제 [삭제] → 위험 확인 → Esc → DELETE 없음
        dele = page.locator(f'#control_tree_box [data-cmp="ctl-del"][data-ctl="{cid}"]')
        if dele.count():
            dele.click()
            page.wait_for_selector("dialog.ui-modal.danger[open]")
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            expect(not mock.of("DELETE", "/controls/"), "control DELETE sent after cancel")
        _acc_native_calls(page, "compliance catalog")
        expect(s.local_write_seen == len(mock.calls), f"intercepted writes {s.local_write_seen} != recorded {len(mock.calls)}")
        s.assert_clean()
    finally:
        s.close()


def _cmp_json(route, payload) -> None:
    route.fulfill(status=200, content_type="application/json", body=json.dumps(payload, ensure_ascii=False))


_CMP_FRESH = {"generated_at": "2026-11-29T00:00:00Z", "controls": [
    {"control_id": "2.5.1", "status": "evidence_stale", "age_days": 120, "review_age_days": None, "count": 3, "missing": 1, "sources": ["zabbix"]},
    {"control_id": "2.6.1", "status": "review_required", "age_days": 3, "review_age_days": 200, "count": 2, "missing": 0, "sources": ["wazuh"]},
    {"control_id": "2.9.4", "status": "evidence_available", "age_days": 1, "review_age_days": None, "count": 5, "missing": 0, "sources": ["loki", "mori"]},
    {"control_id": "A.8.8", "status": "human_verified", "age_days": 2, "review_age_days": 2, "count": 9, "missing": 0, "sources": ["trivy"]},
    {"control_id": "A.5.1", "status": "no_evidence", "age_days": None, "review_age_days": None, "count": 0, "missing": 0, "sources": []},
]}
_CMP_GAPS = {"overdue": [{"control_id": "2.5.1", "title": "계정 관리 " + _XSS, "assignee": "kim", "due_date": "2026-11-01", "days_left": -28}],
             "expired_exception": [{"control_id": "A.8.8", "title": "패치 예외", "assignee": "lee", "due_date": "2026-11-20", "days_left": -9}],
             "expiring_soon": [], "counts": {}, "generated_at": "2026-11-29T00:00:00Z"}
_CMP_CHANGE = {"period_start": "2026-10-01", "period_end": "2026-10-31", "month": "2026-10", "new_evidence_count": 2,
               "new_evidence_by_control": {"2.5.1": 2}, "approvals_by_status": {"approved": 1, "superseded": 1}, "new_gap_count": 1,
               "new_gaps": [{"control_id": "2.6.1", "title": "접근 통제"}], "gap_transitions": {"candidate→remediation": 1},
               "resolved_gaps": [], "new_exceptions": []}


def scenario_compliance_evidence(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        mock = _CmpWriteMock()
        mock.install(s)
        months: list[str] = []
        page.route(lambda u: urlsplit(u).path == "/controls/evidence-freshness", lambda r: _cmp_json(r, _CMP_FRESH))
        page.route(lambda u: urlsplit(u).path == "/gaps/deadlines", lambda r: _cmp_json(r, _CMP_GAPS))

        def _chg(route) -> None:
            months.append(urlsplit(route.request.url).query)
            _cmp_json(route, _CMP_CHANGE)
        page.route(lambda u: urlsplit(u).path == "/controls/change-report", _chg)
        s.open_ui()
        s.tab("compliance")
        page.wait_for_selector("#cmp_tabs [role=tab]")
        page.click("#cmp_tab_evidence")
        # 신선도 5상태 → 배지 5종 (한 색으로 뭉치지 않음)
        page.wait_for_selector('#evidence_freshness_box [data-status^="freshness:"]')
        kinds = page.eval_on_selector_all('#evidence_freshness_box [data-status^="freshness:"]', "els => [...new Set(els.map((e) => e.dataset.status))]")
        expect(len(kinds) == 5, f"freshness badge kinds = {kinds}")
        tones = page.eval_on_selector_all('#evidence_freshness_box [data-status^="freshness:"]', "els => [...new Set(els.map((e) => e.className))]")
        expect(len(tones) >= 4, f"freshness tones collapsed: {tones}")
        # 감사 표본 — 세그먼트만 눌러서는 POST 0번, [표본 뽑기] 뒤 1번 · 본문 조건 그대로(C11)
        page.click('#cmp_ev_seg [data-view="sample"]')
        expect(page.get_attribute('#cmp_ev_seg [data-view="sample"]', "aria-pressed") == "true", "sample segment not pressed")
        page.wait_for_timeout(400)
        expect(not mock.of("POST", "/controls/audit-sample"), "audit-sample POST sent by the segment alone")
        page.click('#audit_sample_box [data-cmp="sample-run"]')
        page.wait_for_function("() => !document.querySelector('#audit_sample_box .ui-skeleton') && !!document.querySelector('#audit_sample_box .ui-desc, #audit_sample_box .ui-alert')")
        posts = mock.of("POST", "/controls/audit-sample")
        expect(len(posts) == 1, f"audit-sample POST = {len(posts)}")
        b = posts[0][1]
        expect((b.get("high_cap"), b.get("sample_rate"), b.get("order_field"), b.get("risk_field"), b.get("control_id")) == (20, 0.1, "id", "risk", "assets"),
               f"audit-sample body changed: { {k: b.get(k) for k in ('high_cap', 'sample_rate', 'order_field', 'risk_field', 'control_id')} }")
        expect(isinstance(b.get("population"), list), "population not a list")
        # Gap 3구획 · 배지 · 0건은 '없음'
        page.click('#cmp_ev_seg [data-view="gap"]')
        page.wait_for_selector("#gap_deadlines_box .cmp-gapsec")
        expect(page.locator("#gap_deadlines_box .cmp-gapsec").count() == 3, "gap sections != 3")
        for kind in ("overdue", "exception_expired", "exception_soon"):
            expect(page.locator(f'#gap_deadlines_box h4 [data-status="remediation:{kind}"]').count() == 1, f"gap section badge {kind} missing")
        _acc_no_xss(page, "gap deadlines")
        expect(not _vis(page, "#evidence_freshness_box"), "freshness box still visible on gap segment")
        # 월별 변경 — 달 바꿈 → ?month= · 상태 코드 번역(B11)
        page.click('#cmp_ev_seg [data-view="change"]')
        page.wait_for_selector("#change_report_box .ui-desc")
        expect(page.locator('label[for="chg_month"]').count() == 1, "chg_month has no label")
        page.fill("#chg_month", "2026-09")
        page.dispatch_event("#chg_month", "change")
        page.wait_for_function("(n) => n", arg=True)
        page.wait_for_timeout(500)
        expect(any("month=2026-09" in q for q in months), f"change-report month query not sent: {months}")
        txt = page.inner_text("#change_report_box")
        expect("approved" not in txt and "candidate" not in txt, f"raw status codes shown: {txt[:200]!r}")
        _acc_native_calls(page, "compliance evidence")
        s.assert_clean()
    finally:
        s.close()


_CMP_REPO_XSS = "a'b\"><img src=x onerror=window.__xss=1>"
_CMP_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><text x="2" y="14">flow</text></svg>'
_CMP_PF_FAKE = {
    "/privacy/data-flow": {"rows": [
        {"id": "f1", "item": "이메일 " + _XSS, "category": "일반", "source": "pii_scan", "collection_source": "회원가입\n폼", "storage_location": "postgres",
         "storage_table": "users", "purpose": "로그인", "destruction": "탈퇴 즉시", "third_party": "", "overseas": "", "assignee": "kim",
         "review_status": "confirmed", "reviewed_by": "kim", "reviewed_at": "2026-11-20T00:00:00Z"},
        {"id": "f2", "item": "주민번호", "category": "고유식별", "source": "manual", "collection_source": "본인확인", "storage_location": "vault",
         "storage_table": "", "purpose": "본인확인", "destruction": "", "third_party": "PG사", "overseas": "AWS us-east-1", "assignee": "",
         "review_status": "pending", "reviewed_by": "", "reviewed_at": ""}],
        "stages": [], "fields": [], "meta": {"summary": {"items": 2, "tables": 1, "encryption": "AES-256"}, "gaps": ["파기 경로 없음: 주민번호"]}},
    "/privacy/processing-tasks": {"tasks": [{"task": "회원 관리", "subjects": "회원", "items": "이메일", "system": "postgres", "collect_code": "signup()",
                                             "dispose_code": "", "controls": "3.1.1", "confirm_status": "자동 후보(검토 필요)"}]},
    "/privacy/external-recipients": {"recipients": [{"recipient": "AWS", "candidate_types": "위탁 · 국외", "items": "이메일", "purpose": "호스팅",
                                                     "overseas": "us-east-1", "confirm": "담당자 확인 필요"}]},
    "/privacy/policy-compare": {"policy": {"items": [], "retention": "", "policy_version": "", "effective_from": ""},
                                "diff": {"only_in_code": ["이메일"], "only_in_policy": [], "retention_mismatch": []}, "legal_note": "법적 판정이 아니라 검토 대상(서버)"},
    "/privacy/isms-3x-package": {"domain": "3. 개인정보 처리단계별 요구사항", "controls": [{"control_id": "3.1.1", "name": "수집", "evidence_rows": 2, "has_evidence": True},
                                 {"control_id": "3.4.1", "name": "파기", "evidence_rows": 0, "has_evidence": False}],
                                 "artifacts": [{"name": "흐름표", "file": "flow.csv", "rows": 2}], "review_summary": {"total": 2, "confirmed": 1, "pending": 1},
                                 "policy_summary": {"declared_items": 0, "only_in_code": 1, "only_in_policy": 0, "retention_mismatch": 0}, "note": "기술 증적 후보 패키지(서버)"},
    "/privacy/pii-criteria": {"defaults": [{"pattern": "email", "item": "이메일"}, {"pattern": "phone", "item": "전화번호"}], "custom": []},
    "/privacy/flow-opts": {"route_match": False, "orm_extra": True},
}
_CMP_SCAN_EVENTS = {"source": "code_review_scan", "count": 2, "events": [
    {"id": "s2", "host_id": "h", "summary": "findings 5", "received_at": "2026-11-28T10:00:00Z", "findings_count": 5, "findings_vary": True, "provenance": ["CODE", "AI"],
     "envelope": {"repo": _CMP_REPO_XSS, "commit": "abcdef1234567", "tool": "claude", "verified": False, "run_url": "javascript:window.__xss=1",
                  "input_signature": "sig1", "scanner": "x", "model": "m"}},
    {"id": "s1", "host_id": "h", "summary": "findings 3", "received_at": "2026-11-27T10:00:00Z", "findings_count": 3, "findings_vary": True, "provenance": ["CODE"],
     "envelope": {"repo": _CMP_REPO_XSS, "commit": "abcdef1234567", "tool": "claude", "verified": True, "run_url": "https://github.com/acme/app/actions/runs/1",
                  "input_signature": "sig1"}}]}


def _cmp_install_pf_scan_fakes(page, diff_q: list) -> None:
    def _fake(payload):                          # 처리기는 인자가 하나여야 한다(둘이면 playwright 가 request 를 넘긴다)
        return lambda r: _cmp_json(r, payload) if r.request.method == "GET" else r.fallback()
    for path, payload in _CMP_PF_FAKE.items():
        page.route(lambda u, p=path: urlsplit(u).path == p, _fake(payload))
    page.route(lambda u: urlsplit(u).path in ("/privacy/data-flow.svg", "/privacy/data-flow-overview.svg"),
               lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=_CMP_SVG))
    page.route(lambda u: urlsplit(u).path == "/evidence" and "code_review_scan" in urlsplit(u).query, lambda r: _cmp_json(r, _CMP_SCAN_EVENTS))

    def _diff(route) -> None:
        from urllib.parse import parse_qs
        diff_q.append(parse_qs(urlsplit(route.request.url).query).get("repo", [""])[0])
        _cmp_json(route, {"ok": True, "prev": {"commit": "abcdef1234567", "tool": "claude"}, "cur": {"commit": "abcdef1234567", "tool": "claude"},
                          "diff": {"new": 2, "removed": 0, "kept": 3}, "count_delta": 2, "causes": [], "nondeterministic": True})
    page.route(lambda u: urlsplit(u).path == "/controls/code-review/scan-diff", _diff)


def scenario_compliance_privacy_scan(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.add_init_script(_NATIVE_STUB)
        mock = _CmpWriteMock()
        mock.install(s)
        diff_q: list[str] = []
        _cmp_install_pf_scan_fakes(page, diff_q)
        s.open_ui()
        s.tab("compliance")
        page.wait_for_selector("#cmp_tabs [role=tab]")
        page.click("#cmp_tab_privacy")
        # 흐름표 2행 → 담당자 확인 배지 2종 · 분류 칩 · 흐름도 SVG
        page.wait_for_selector('#pf_rows [data-status^="flowreview:"]')
        st = page.eval_on_selector_all('#pf_rows [data-status^="flowreview:"]', "els => els.map((e) => e.dataset.status)")
        expect(sorted(st) == ["flowreview:confirmed", "flowreview:pending"], f"flow review badges {st}")
        expect(page.locator("#pf_diagram svg").count() == 1, "flow diagram svg not inserted")
        expect(page.locator("#pf_summary .ui-kpi").count() == 4, "flow summary KPIs != 4 (items · tables · encryption · gaps)")
        _acc_no_xss(page, "privacy flow")
        # [확인] → POST …/review 본문 {action:'confirm'} (가로챔)
        page.click('#pf_rows [data-cmp="pf-review"][data-id="f2"][data-act="confirm"]')
        page.wait_for_function("/t-success/.test(document.getElementById('pf_msg')?.className || '')")
        rv = mock.of("POST", "/privacy/data-flow/")
        expect(len(rv) == 1 and rv[0][0].endswith("/f2/review") and rv[0][1] == {"action": "confirm"}, f"review POST = {rv}")
        # 담당자 칸만 바꿔도 저장 + 결과 글자 (확인 뒤 흐름표를 다시 그리므로 다 그린 뒤에)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)
        page.fill('#pf_rows input[data-cmp="pf-review"][data-id="f2"]', "lee")
        page.dispatch_event('#pf_rows input[data-cmp="pf-review"][data-id="f2"]', "change")
        page.wait_for_timeout(400)
        rv = mock.of("POST", "/privacy/data-flow/")
        expect(len(rv) == 2 and rv[1][1] == {"assignee": "lee"}, f"assignee POST = {rv[-1:]}")
        # 하위 탭 6개를 오가도 흐름표가 남는다
        tabs = page.eval_on_selector_all("#pf_tabs [role=tab]", "els => els.map((e) => e.id)")
        expect(len(tabs) == 6, f"privacy sub-tabs = {tabs}")
        for tab, sel in (("tasks", '#pf_view_tasks [data-status="flowreview:pending"]'), ("ext", "#pf_view_ext .ui-chip"),
                         ("policy", "#pol_diff"), ("pkg", '#pf_view_pkg [data-status="freshness:no_evidence"]'), ("criteria", "#pf_criteria_txt")):
            page.click(f"#pf_tab_{tab}")
            page.wait_for_selector(sel)
            expect(page.get_attribute(f"#pf_tab_{tab}", "aria-selected") == "true", f"pf tab {tab} not selected")
        expect("법적 판정이 아니라 검토 대상(서버)" in page.inner_text("#pf_view_policy"), "legal_note not shown")
        expect("기술 증적 후보 패키지(서버)" in page.inner_text("#pf_view_pkg"), "package note not shown")
        expect(page.locator('label[for="pol_items"]').count() == 1 and page.locator('label[for="pf_criteria_txt"]').count() == 1, "policy/criteria labels")
        # 처리방침 항목이 비었으면 '불일치 없음' 이 아니라 '먼저 입력'
        pol_txt = page.inner_text("#pol_diff")
        expect("이메일" not in pol_txt, f"diff shown although no policy items: {pol_txt[:80]!r}")
        page.click("#pf_tab_flow")
        page.wait_for_selector('#pf_rows [data-status^="flowreview:"]')
        # 리셋 → 위험 확인(행 수 포함) → Esc → 요청 없음
        page.click('[data-cmp="pf-reset"]')
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        expect("2" in page.inner_text("dialog.ui-modal.danger[open] .m-body"), "reset confirm has no row count")
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        expect(not mock.of("POST", "/privacy/data-flow/reset"), "reset POST sent after cancel")
        # 코드 리뷰 — 같은 sig · 다른 findings → scan:varies 1개 + 이전 1회 접이, 악성 repo 는 글자로만 · 변경 비교가 그 repo 로
        page.click("#cmp_tab_scan")
        page.wait_for_selector("#cmp_scan .cmp-scan")
        expect(page.locator('#cmp_scan [data-status="scan:varies"]').count() == 1, "scan:varies badge != 1")
        expect(page.locator("#cmp_scan .cmp-scan details.ui-fold").count() == 1, "prior-run fold missing")
        expect(page.locator('#cmp_scan a[href^="javascript"]').count() == 0, "javascript: run_url became a link")
        _acc_no_xss(page, "scan history")
        page.click('#cmp_scan [data-cmp="scan-diff"] >> nth=0')
        page.wait_for_selector(".ui-panel.is-open .ui-desc")   # Phase B — 슬라이드 패널 `diff`
        expect(diff_q == [_CMP_REPO_XSS], f"scan-diff repo param {diff_q!r}")
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        # 토큰 칸 type=password · 요청 성공 뒤 비움
        expect(page.get_attribute("#scan_token", "type") == "password", "scan token not a password field")
        page.fill("#scan_url", "https://github.com/acme/app")
        page.fill("#scan_token", "ghp_scenario")
        page.click("#scan_run_btn")
        page.wait_for_function("document.getElementById('scan_token').value === ''")
        sc = mock.of("POST", "/controls/code-review/scan")
        expect(len(sc) == 1 and set(sc[0][1]) == {"repo_url", "github_token", "ref", "workflow"}, f"scan POST = {sc}")
        _acc_native_calls(page, "privacy/scan")
        for scope in ("#cmp_privacy", "#cmp_scan"):
            got = _cmp_inline(page, scope)
            expect(not got["style"] and not got["on"], f"{scope} inline style/on*: {got}")
        s.assert_clean()
    finally:
        s.close()


def scenario_compliance_english(browser) -> None:
    s = Session(browser, lang="en")
    try:
        page = s.page
        mock = _CmpWriteMock()
        mock.install(s)
        _cmp_install_pf_scan_fakes(page, [])
        page.route(lambda u: urlsplit(u).path == "/controls/evidence-freshness", lambda r: _cmp_json(r, _CMP_FRESH))
        page.route(lambda u: urlsplit(u).path == "/gaps/deadlines", lambda r: _cmp_json(r, _CMP_GAPS))
        page.route(lambda u: urlsplit(u).path == "/controls/change-report", lambda r: _cmp_json(r, _CMP_CHANGE))
        s.open_ui()
        s.tab("compliance")
        page.wait_for_function("/%$/.test(document.getElementById('pdca_readiness_pct')?.textContent || '')")
        page.wait_for_selector("#pdca_pending_table table")
        # 데이터 값(통제 제목 · 섹션 · 흐름 항목 · 서버 note)은 빼고 화면 글자만 본다
        probe = r"""(scope) => { const H = /[가-힣]/, out = [];
          const sel = '.ui-kpi .k, .ui-kpi .s, th, .ui-badge, [role=tab], .ui-btn, summary, label, h2, h3, .ui-seg button, .ui-pager, legend';
          document.querySelectorAll(scope).forEach((root) => root.querySelectorAll(sel).forEach((el) => {
            if (el.closest('[data-cmp-data], .cmp-dom, .cmp-ctl-dom > summary, .cmp-fw, #pf_rows td, .cmp-pf-svg')) return;
            if (!el.checkVisibility()) return;
            const t = (el.innerText || '').trim(); if (t && H.test(t)) out.push(el.tagName + '.' + el.className + ': ' + t.slice(0, 50)); }));
          return [...new Set(out)]; }"""
        hits = []
        for tab in ("todo", "catalog", "evidence", "privacy", "scan", "reports"):
            page.click(f"#cmp_tab_{tab}")
            page.wait_for_timeout(900)
            if tab == "evidence":
                for v in ("sample", "gap", "change", "fresh"):
                    page.click(f'#cmp_ev_seg [data-view="{v}"]')
                    page.wait_for_timeout(500)
            if tab == "privacy":
                for v in ("tasks", "ext", "policy", "pkg", "criteria", "flow"):
                    page.click(f"#pf_tab_{v}")
                    page.wait_for_timeout(400)
            hits += [f"[{tab}] {h}" for h in page.evaluate(probe, f"#pdca_hero, #pdca_cards, #cmp_tabs, #cmp_p_{tab}")]
        expect(not hits, f"Hangul in English compliance UI: {hits[:8]}")
        s.assert_clean()
    finally:
        s.close()



# ── 45~48. 공용 부품 2차 (Phase A) ─────────────────────────
def _panel_state(page, name: str) -> dict:
    return page.evaluate("""(n) => { const el = document.querySelector('.ui-panel[data-panel="' + n + '"]');
      if (!el) return null; const r = el.getBoundingClientRect(); const d = document.querySelector('.ui-panel-dim');
      return { open: el.classList.contains('is-open'), role: el.getAttribute('role'), modal: el.getAttribute('aria-modal'), inert: el.inert,
        hidden: el.getAttribute('aria-hidden'), w: Math.round(r.width), title: (el.querySelector('.p-title') || {}).textContent,
        focusIn: el.contains(document.activeElement), focusTitle: document.activeElement === el.querySelector('.p-title'),
        dimLeft: d && !d.hidden ? Math.round(d.getBoundingClientRect().left) : null, vw: innerWidth }; }""", name)


def _wait_panel(page, name: str, open_: bool) -> None:
    page.wait_for_function("([n, o]) => { const el = document.querySelector('.ui-panel[data-panel=\"' + n + '\"]');"
                           " return !!el && el.classList.contains('is-open') === o; }", arg=[name, open_])


def scenario_panel(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.goto(f"{BASE}/design/components", wait_until="networkidle")
        page.wait_for_function("!!(window.MoriUI && MoriUI.panel)")
        page.evaluate("try { Object.keys(localStorage).filter(k => k.startsWith('mori.panel.')).forEach(k => localStorage.removeItem(k)); } catch (e) {}")
        st = _panel_state(page, "demo_detail")
        expect(st and not st["open"] and st["inert"] and st["hidden"] == "true", f"closed panel state = {st}")
        page.click("#p_detail")
        _wait_panel(page, "demo_detail", True)
        st = _panel_state(page, "demo_detail")
        expect(st["role"] == "dialog" and st["modal"] == "true" and not st["inert"] and st["hidden"] is None, f"open panel a11y = {st}")
        expect(st["focusTitle"], f"focus after open is not the panel title: {st}")
        expect(st["dimLeft"] == 0, f"dim left on a page without shell = {st['dimLeft']} (expected 0)")
        t0 = st["title"]
        page.keyboard.press("ArrowDown")
        page.wait_for_function("(t) => document.querySelector('.ui-panel[data-panel=\"demo_detail\"] .p-title').textContent !== t", arg=t0)
        page.keyboard.press("ArrowUp")
        page.wait_for_function("(t) => document.querySelector('.ui-panel[data-panel=\"demo_detail\"] .p-title').textContent === t", arg=t0)
        # Tab 은 패널 안에서 돈다
        for _ in range(8):
            page.keyboard.press("Tab")
            expect(_panel_state(page, "demo_detail")["focusIn"], "Tab moved focus outside the open panel")
        # 독 막대 — 패널 단추 aria-pressed · 질의 자리 · 도움말
        dock = page.evaluate("""() => { const d = document.getElementById('ui_dock'); if (!d || d.hidden) return null;
          return { panel: (d.querySelector('[data-dock-panel="demo_detail"]') || {}).getAttribute && d.querySelector('[data-dock-panel="demo_detail"]').getAttribute('aria-pressed'),
            nlq: !!d.querySelector('[data-dock-slot="nlq"]'), help: !!d.querySelector('[data-dock-help]') }; }""")
        expect(dock == {"panel": "true", "nlq": True, "help": True}, f"dock state = {dock}")
        page.keyboard.press("Escape")
        _wait_panel(page, "demo_detail", False)
        st = _panel_state(page, "demo_detail")
        expect(st["inert"] and st["hidden"] == "true", f"closed panel not inert/aria-hidden: {st}")
        fid = page.evaluate("document.activeElement && document.activeElement.id")
        expect(fid == "p_detail", f"focus after Esc = #{fid} (expected #p_detail)")

        # 폭 기억 — 손잡이 키보드 ← = +40px, 새로고침 뒤에도 같은 폭
        page.click("#p_detail"); _wait_panel(page, "demo_detail", True)
        w0 = _panel_state(page, "demo_detail")["w"]
        page.focus(".ui-panel[data-panel='demo_detail'] .p-grip")
        page.keyboard.press("ArrowLeft"); page.keyboard.press("ArrowLeft")
        w1 = _panel_state(page, "demo_detail")["w"]
        expect(w1 == w0 + 80, f"grip ←← width {w0} → {w1} (expected +80)")
        key = page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('mori.panel.'))")
        expect(len(key) == 1 and key[0].endswith(".demo_detail.w"), f"width memory keys = {key}")
        page.reload(wait_until="networkidle"); page.wait_for_function("!!(window.MoriUI && MoriUI.panel)")
        page.click("#p_detail"); _wait_panel(page, "demo_detail", True)
        w2 = _panel_state(page, "demo_detail")["w"]
        expect(w2 == w1, f"remembered width after reload = {w2} (expected {w1})")
        page.dblclick(".ui-panel[data-panel='demo_detail'] .p-grip")
        expect(_panel_state(page, "demo_detail")["w"] == w0, "double-click on grip did not reset to default width")
        page.keyboard.press("Escape"); _wait_panel(page, "demo_detail", False)

        # guard — 고친 것이 있으면 닫기 전에 확인
        page.click("#p_edit"); _wait_panel(page, "demo_edit", True)
        page.fill("#demo_owner", "lee.sec")
        page.keyboard.press("Escape")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        expect(_panel_state(page, "demo_edit")["open"], "panel closed although the guard confirm is showing")
        page.keyboard.press("Escape")   # 확인창만 닫힘 (패널은 그대로 — 위 모달에 키 양보)
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.wait_for_timeout(150)
        expect(_panel_state(page, "demo_edit")["open"], "Esc on the confirm also closed the panel")
        page.click(".ui-panel[data-panel='demo_edit'] .p-head .x")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.click("dialog.ui-modal.danger[open] .m-foot .danger")
        _wait_panel(page, "demo_edit", False)
        fid = page.evaluate("document.activeElement && document.activeElement.id")
        expect(fid == "p_edit", f"focus after guarded close = #{fid} (expected #p_edit)")

        # 모달 안에서는 패널을 열지 않는다
        page.click("#m_info"); page.wait_for_selector("dialog.ui-modal[open]")
        ok = page.evaluate("MoriUI.panel.open('demo_detail')")
        expect(ok is False, f"panel.open inside a modal returned {ok!r} (expected false)")
        page.keyboard.press("Escape"); page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        expect(not _panel_state(page, "demo_detail")["open"], "panel opened underneath a modal")
        s.assert_clean()
    finally:
        s.close()
    # 좁은 화면: 전체 폭 · 손잡이 숨김
    m = Session(browser, viewport=(390, 844))
    try:
        page = m.page
        page.goto(f"{BASE}/design/components", wait_until="networkidle")
        page.wait_for_function("!!(window.MoriUI && MoriUI.panel)")
        page.evaluate("MoriUI.panel.open('demo_detail')")
        _wait_panel(page, "demo_detail", True)
        st = _panel_state(page, "demo_detail")
        expect(st["w"] == st["vw"], f"390px panel width = {st['w']} (expected {st['vw']})")
        expect(not page.locator(".ui-panel[data-panel='demo_detail'] .p-grip").is_visible(), "grip visible at 390px")
        m.assert_clean()
    finally:
        m.close()


def scenario_panel_shell(browser) -> None:
    for app, nav, attr in (("ui", "#main_tabs_nav", "data-tab"), ("admin", "#admin_tabs_nav", "data-atab")):
        s = Session(browser)
        try:
            page = s.page
            if app == "ui":
                s.open_ui()
            else:
                s.open_admin()
            page.wait_for_function("!!(window.MoriUI && MoriUI.panel && MoriUI.dock)")
            cur = page.evaluate("MoriUI.dock.currentTab()")
            page.evaluate("(t) => MoriUI.panel.define('qa_probe', { title: 'QA', content: '<p id=\"qa_probe_body\">probe</p>', tab: t })", cur)
            expect(page.locator("#ui_dock [data-dock-panel='qa_probe']").is_visible(), f"[{app}] dock button for a tab panel not shown")
            page.evaluate("MoriUI.panel.open('qa_probe')"); _wait_panel(page, "qa_probe", True)
            side = _side_rect(page)["right"]
            st = _panel_state(page, "qa_probe")
            expect(abs(st["dimLeft"] - round(side)) <= 1, f"[{app}] dim left {st['dimLeft']} != LNB right {side}")
            # 같은 탭 다시 그리기는 패널을 닫지 않는다
            fn = "switchTab" if app == "ui" else "switchAdminTab"
            page.evaluate(f"{fn}('{cur}')")
            page.wait_for_timeout(200)
            expect(_panel_state(page, "qa_probe")["open"], f"[{app}] re-render of the same tab closed the panel")
            # 다른 탭으로 가면 닫힘
            other = page.evaluate("([nav, attr, cur]) => [...document.querySelectorAll(nav + ' button[' + attr + ']')]"
                                  ".filter(b => b.offsetParent && b.getAttribute(attr) !== cur).map(b => b.getAttribute(attr))[0]", [nav, attr, cur])
            page.evaluate(f"{fn}('{other}')")
            _wait_panel(page, "qa_probe", False)
            # 접힌 LNB 에서는 딤이 64px 부터
            page.evaluate(f"{fn}('{cur}')")
            page.click("#shell_mini_btn")
            page.evaluate("MoriUI.panel.open('qa_probe')"); _wait_panel(page, "qa_probe", True)
            page.wait_for_timeout(250)
            st = _panel_state(page, "qa_probe")
            expect(st["dimLeft"] == 64, f"[{app}] dim left with collapsed LNB = {st['dimLeft']} (expected 64)")
            page.keyboard.press("Escape"); _wait_panel(page, "qa_probe", False)
            page.click("#shell_mini_btn")
            s.assert_clean()
        finally:
            s.close()


def _acct_state(page) -> dict:
    return page.evaluate("""() => { const b = document.getElementById('account_btn'), m = document.getElementById('account_menu');
      return { exp: b.getAttribute('aria-expanded'), open: !m.hidden && getComputedStyle(m).display !== 'none',
        focusIn: m.contains(document.activeElement), focusBtn: document.activeElement === b,
        avatar: !!b.querySelector('.acct-avatar'), name: (b.querySelector('.acct-name') || {}).textContent, caret: !!b.querySelector('.acct-caret'),
        role: (document.getElementById('acct_menu_role') || {}).textContent, roleHidden: (document.getElementById('acct_menu_role') || {}).hidden }; }""")


def scenario_account_menu(browser) -> None:
    for app in ("ui", "admin"):
        s = Session(browser)
        try:
            page = s.page
            if app == "ui":
                s.open_ui()
            else:
                s.open_admin()
            page.wait_for_function("document.getElementById('acct_menu_role') && !document.getElementById('acct_menu_role').hidden")
            st = _acct_state(page)
            expect(st["exp"] == "false" and not st["open"], f"[{app}] initial account menu = {st}")
            expect(st["avatar"] and st["caret"] and (st["name"] or "").strip() == "admin", f"[{app}] account button markup = {st}")
            page.click("#account_btn")
            st = _acct_state(page)
            expect(st["exp"] == "true" and st["open"] and st["focusIn"], f"[{app}] after click = {st}")
            expect(bool((st["role"] or "").strip()) and not st["roleHidden"], f"[{app}] role chip in menu head = {st}")
            first = page.evaluate("document.activeElement.textContent.trim()")
            page.keyboard.press("ArrowDown")
            second = page.evaluate("document.activeElement.textContent.trim()")
            expect(first != second and _acct_state(page)["focusIn"], f"[{app}] ArrowDown did not move focus ({first!r} → {second!r})")
            page.keyboard.press("Escape")
            st = _acct_state(page)
            expect(st["exp"] == "false" and not st["open"] and st["focusBtn"], f"[{app}] after Esc = {st}")
            # 바깥 누름
            page.click("#account_btn"); page.mouse.click(700, 500)
            expect(not _acct_state(page)["open"], f"[{app}] outside click did not close the account menu")
            # 언어 토글은 메뉴를 닫지 않는다 · 테마 메뉴를 열면 계정 메뉴가 닫힌다
            page.click("#account_btn")
            page.click("#account_menu .lang-toggle [data-lang='ko']")
            expect(_acct_state(page)["open"], f"[{app}] language toggle closed the account menu")
            page.click("#theme_btn")
            th = page.evaluate("[document.getElementById('theme_btn').getAttribute('aria-expanded'), document.getElementById('theme_pop').hidden]")
            expect(th == ["true", False] and not _acct_state(page)["open"], f"[{app}] theme open {th} / account still open")
            page.keyboard.press("Escape")
            expect(page.evaluate("document.getElementById('theme_pop').hidden && document.activeElement.id === 'theme_btn'"),
                   f"[{app}] theme menu Esc did not close / return focus")
            s.assert_clean()
        finally:
            s.close()


_CTX_PROBE = """() => { const pick = (sel, props) => { const el = document.querySelector(sel); if (!el) return null;
    const c = getComputedStyle(el); const o = {}; props.forEach(p => o[p] = c.getPropertyValue(p)); return o; };
  const P = ['height', 'font-size', 'font-weight', 'line-height', 'border-radius', 'padding-left', 'padding-right', 'text-transform', 'letter-spacing', 'color', 'background-color'];
  return { btn: pick('#m_info', P), primary: pick('.dp-sec .ui-btn.primary', P), th: pick('#tbl .ui-table th', P), td: pick('#tbl .ui-table td', P),
    badge: pick('#tbl .ui-badge', P), alert: pick('#alerts .ui-alert', P), empty: pick('#empty .ui-empty', P), input: pick('.ui-toolbar input', P),
    pager: pick('#tbl .ui-pager button', P), chip: pick('#chips .ui-chip', P) }; }"""


def scenario_preview_context(browser) -> None:
    s = Session(browser)
    try:
        page = s.page
        page.goto(f"{BASE}/design/components", wait_until="networkidle"); page.wait_for_timeout(400)
        base = page.evaluate(_CTX_PROBE)
        expect(all(base.values()), f"probe missing elements: {[k for k, v in base.items() if not v]}")
        for ctx in ("ui", "admin"):
            page.goto(f"{BASE}/design/components?ctx={ctx}", wait_until="networkidle"); page.wait_for_timeout(400)
            expect(page.locator(f'link[href*="/static/css/{"dashboard" if ctx == "ui" else "console"}.css"]').count() == 1,
                   f"ctx={ctx}: page CSS not loaded")
            got = page.evaluate(_CTX_PROBE)
            diff = {k: {p: (base[k][p], got[k][p]) for p in base[k] if got.get(k) and base[k][p] != got[k][p]} for k in base}
            diff = {k: v for k, v in diff.items() if v}
            expect(not diff, f"ctx={ctx}: component computed styles leak from page CSS: {diff}")
        s.assert_clean()
    finally:
        s.close()


# ── 50 ~ 53. 사용자 대시보드 Phase B — 슬라이드 패널 · 독 NLQ · 도움말 · 모바일 카드 (docs/redesign-georu-slide-panel-candidates.md §2-1 ~ 2-8) ──
def _ui_panel_state(page) -> dict:
    return page.evaluate(
        """() => { const p = document.querySelector('.ui-panel.is-open');
          return { open: window.MoriUI.panel.current(), title: p ? p.querySelector('.p-title').textContent.trim() : '',
            modals: [...document.querySelectorAll('dialog[open]')].map((d) => d.id || d.className),
            prev: !!p && !p.querySelector('.p-prev').disabled, next: !!p && !p.querySelector('.p-next').disabled,
            focus: document.activeElement ? (document.activeElement.id || document.activeElement.className) : '',
            width: p ? Math.round(p.getBoundingClientRect().width) : 0 }; }""")


def scenario_ui_panels(browser) -> None:
    """50: 알림 분류 `alert` — 행 → 패널(aria-current) · ↓ 다음 경보 · 고친 메모가 있으면 Esc/↓ 전에 확인(계속 고치기 → 그대로, 버리기 → 진행) ·
    [저장 후 다음] 단추 · 인시던트 ↓ · 취약점 패널 → [조치 ▾] → M6 모달이 패널 위 한 층(Esc 순서: 모달 → 패널) · 쓰기 0."""
    s = Session(browser)
    try:
        page = s.page
        s.open_ui()
        s.tab("triage")
        _wait_table(page, "#triage_table")
        rows = _data_rows(page, "#triage_table")
        expect(rows.count() >= 2, "need 2+ alerts for ↑/↓")
        rows.first.click()
        _wait_open(page, "triage_modal")
        st = _ui_panel_state(page)
        expect(st["open"] == "alert" and not st["prev"] and st["next"], f"alert panel nav state: {st}")
        expect(page.locator("#triage_table tbody tr[aria-current=true]").count() == 1, "no aria-current row")
        expect(not page.is_disabled("#triage_modal_save_next"), "[저장 후 다음] disabled although a next alert exists")
        t1 = st["title"]
        page.keyboard.press("ArrowDown")                         # 초점 = 패널 제목 → 다음 경보
        page.wait_for_function("(t) => document.querySelector('#triage_modal .p-title').textContent.trim() !== t", arg=t1)
        expect(page.evaluate("() => document.querySelector('#triage_table tbody tr[aria-current=true]').getAttribute('data-i')") == "1",
               "↓ did not move aria-current to row 1")
        # guard — 메모를 고치면 Esc · ↑ 전에 확인창(패널 위 모달), [계속 고치기](Esc)면 그대로
        page.fill("#triage_modal_note", "phase-b guard")
        page.keyboard.press("Escape")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.keyboard.press("Escape")                            # 확인창만 닫힘
        page.wait_for_function("!document.querySelector('dialog[open]')")
        expect(_ui_panel_state(page)["open"] == "alert", "panel closed after cancelling the guard")
        page.focus("#triage_modal_title")
        t2 = _ui_panel_state(page)["title"]
        page.keyboard.press("ArrowUp")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.click("dialog.ui-modal.danger[open] .ui-btn.danger")   # 버리고 넘어감
        page.wait_for_function("(t) => document.querySelector('#triage_modal .p-title').textContent.trim() !== t", arg=t2)
        expect(page.input_value("#triage_modal_note") != "phase-b guard", "edited note survived after discarding")
        expect(not _dock_visible(page), "dock still visible while the alert panel is open (covers the list)")   # N10
        _press_escape_closes(page, "#triage_modal")
        expect(page.locator("#triage_table tbody tr[aria-current=true]").count() == 0, "aria-current row left after closing")
        expect(_dock_visible(page), "dock did not come back after closing the alert panel")
        # N11 — 상태를 바꿔도 바로 저장하지 않는다(요청 0 · 배지 그대로) → 고친 것으로 보고 Esc 전에 확인 → [저장] 한 번 = PATCH 1건(상태 · 메모 같이).
        #        PATCH 는 여기서 가로채 로컬 응답(서버 쓰기 0) — 서버가 PATCH 1건에 이력 1건을 남기는지는 tests/test_qa_host_detail_triage.py
        patches: list = []

        def _triage_patch(route) -> None:
            patches.append(json.loads(route.request.post_data or "{}"))
            route.fulfill(status=200, content_type="application/json", body='{"alert_id": "x", "triage": {}}')

        is_triage = lambda u: re.fullmatch(r"/alerts/[^/]+/triage", urlsplit(u).path) is not None   # noqa: E731
        page.route(is_triage, _triage_patch)
        s.local_writes = lambda req: req.method == "PATCH" and is_triage(req.url)
        rows.first.click()
        _wait_open(page, "triage_modal")
        badge0 = page.get_attribute("#triage_modal_alert_info [data-status^='triage:']", "data-status")
        new = "reviewing" if page.input_value("#triage_modal_status") != "reviewing" else "resolved"
        page.select_option("#triage_modal_status", new)
        page.wait_for_timeout(500)
        expect(patches == [], f"status change saved immediately: {patches}")
        expect(page.get_attribute("#triage_modal_alert_info [data-status^='triage:']", "data-status") == badge0, "status badge changed before saving")
        hint = page.inner_text("#triage_modal .field:has(#triage_modal_status) .hint")
        expect("바로 저장" not in hint and "[저장]" in hint, f"status hint = {hint!r}")
        page.keyboard.press("Escape")                            # 상태만 고쳐도 '고친 내용' — 닫기 전에 확인
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog[open]')")
        expect(_ui_panel_state(page)["open"] == "alert" and page.input_value("#triage_modal_status") == new, "status edit lost after cancelling the guard")
        page.fill("#triage_modal_note", "n11 one save")
        page.click("#triage_modal_save")
        page.wait_for_function("!document.getElementById('triage_modal').classList.contains('is-open')")
        expect(len(patches) == 1 and patches[0]["status"] == new and patches[0]["note"] == "n11 one save", f"[저장] requests = {patches}")
        # [저장 후 다음] — 역시 1건, 다음 경보로 넘어가고 그 경보는 고친 것 없음(Esc 가 확인 없이 닫음)
        _wait_table(page, "#triage_table")
        _data_rows(page, "#triage_table").first.click()
        _wait_open(page, "triage_modal")
        t3 = _ui_panel_state(page)["title"]
        page.select_option("#triage_modal_status", "reviewing" if page.input_value("#triage_modal_status") != "reviewing" else "resolved")
        page.click("#triage_modal_save_next")
        page.wait_for_function("(t) => document.querySelector('#triage_modal .p-title').textContent.trim() !== t", arg=t3)
        expect(len(patches) == 2, f"[저장 후 다음] sent {len(patches) - 1} requests (expected 1)")
        _press_escape_closes(page, "#triage_modal")
        expect(not page.locator("dialog[open]").count(), "guard asked after save & next although nothing was edited")
        expect(s.local_write_seen == 2, f"intercepted writes = {s.local_write_seen} (expected 2)")
        page.unroute(is_triage)
        s.local_writes = None
        # 인시던트 ↓
        s.tab("incidents")
        _wait_table(page, "#incidents_list")
        if _data_rows(page, "#incidents_list").count() >= 2:
            _data_rows(page, "#incidents_list").first.click()
            _wait_open(page, "incident_modal")
            page.wait_for_selector("#incident_modal .ui-desc")
            t = _ui_panel_state(page)["title"]
            page.focus("#incident_modal_title")
            page.keyboard.press("ArrowDown")
            page.wait_for_function("(t) => document.querySelector('#incident_modal .p-title').textContent.trim() !== t", arg=t)
            expect(page.locator("#incidents_list tbody tr[aria-current=true]").count() == 1, "incident row not marked")
            _press_escape_closes(page, "#incident_modal")
        # 취약점 패널 → [조치 ▾] → M6 모달(패널 위 한 층)
        s.tab("assets")
        page.click("#asset_tab_trivy")
        _wait_table(page, "#trivy_table")
        _data_rows(page, "#trivy_table").first.locator("td").first.click()
        _wait_open(page, "vuln_list_modal")
        page.wait_for_selector("#vuln_list_modal_body [data-vuln-menu]")
        page.locator("#vuln_list_modal_body [data-vuln-menu]").first.click()
        page.wait_for_selector("#vuln_act_menu:not([hidden])")
        expect(page.evaluate("document.activeElement.getAttribute('role')") == "menuitem", "action menu did not focus its first item")
        page.keyboard.press("Escape")                            # 메뉴만 닫힘
        page.wait_for_selector("#vuln_act_menu", state="hidden")
        expect(_ui_panel_state(page)["open"] == "vulns", "Esc on the action menu closed the panel")
        _vuln_act(page, "plan")
        _wait_open(page, "vuln_action_modal")
        st = _ui_panel_state(page)
        expect(st["open"] == "vulns" and "vuln_action_modal" in st["modals"], f"M6 is not one layer above the panel: {st}")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.getElementById('vuln_action_modal').open")
        expect(_ui_panel_state(page)["open"] == "vulns", "Esc closed the panel together with the modal")
        _press_escape_closes(page, "#vuln_list_modal")
        s.assert_clean()
    finally:
        s.close()


def scenario_ui_dock(browser) -> None:
    """51: 독 [질의] 자리가 모든 탭에 있다(옛 FAB 없음) → NLQ 패널(초점 = 입력칸) · [예시 ▾] 팝오버(↓ · Enter 로 채움, Esc 는 메뉴만) ·
    [도움말]은 탭마다 서랍, 심사 준비 [집계 기준 자세히] → 서랍의 그 절 · 홈 [패널 편집]은 상단 바(홈에서만) → `layout` 패널."""
    s = Session(browser)
    try:
        page = s.page
        s.open_ui()
        expect(page.locator("#nlq_fab_btn").count() == 0, "old NLQ FAB is still rendered")
        for tab in ("dashboard", "triage", "guides"):
            s.tab(tab)
            page.wait_for_selector('#ui_dock [data-dock-slot="nlq"]', state="visible")
        s.tab("dashboard")
        page.click('#ui_dock [data-dock-slot="nlq"]')
        _wait_open(page, "nlq_fab_dialog")
        expect(page.evaluate("document.activeElement.id") == "nlq_textarea", "NLQ panel did not focus the textarea")
        expect(page.get_attribute('#ui_dock [data-dock-slot="nlq"]', "aria-pressed") == "true", "dock NLQ slot not pressed while open")
        page.click("#nlq_guide_link")
        page.wait_for_selector("#nlq_guide_list:not([hidden])")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        page.wait_for_selector("#nlq_guide_list", state="hidden")
        expect(page.input_value("#nlq_textarea").strip() != "", "picking an example did not fill the textarea")
        page.click("#nlq_guide_link")
        page.wait_for_selector("#nlq_guide_list:not([hidden])")
        page.keyboard.press("Escape")
        page.wait_for_selector("#nlq_guide_list", state="hidden")
        expect(_ui_panel_state(page)["open"] == "nlq", "Esc on the examples menu closed the NLQ panel")
        page.keyboard.press("Escape")
        page.wait_for_function(f"!({_OPEN_JS})('nlq_fab_dialog')")
        # 도움말 서랍
        page.click("#ui_dock [data-dock-help]")
        page.wait_for_function("MoriUI.panel.current() === 'help'")
        expect(page.locator(".ui-panel.is-open .help-sec").count() >= 2, "help drawer has no sections")
        page.keyboard.press("Escape")
        s.tab("compliance")
        page.wait_for_selector('[data-help-sec="criteria"]', state="visible")
        page.click('[data-help-open][data-help-sec="criteria"]')
        page.wait_for_function("MoriUI.panel.current() === 'help'")
        expect(page.locator('.ui-panel.is-open [data-help-sec="criteria"].is-target').count() == 1, "help did not jump to the criteria section")
        page.keyboard.press("Escape")
        # 홈 [패널 편집] — 상단 바, 홈에서만
        expect(page.is_hidden("#panel_edit_toggle"), "[패널 편집] visible outside the home tab")
        s.tab("dashboard")
        page.wait_for_selector("#panel_edit_toggle", state="visible")
        expect(page.is_visible("#dashboard_status"), "home update time is not in the top bar")
        s.assert_clean()
    finally:
        s.close()


def scenario_ui_mobile_cards(browser) -> None:
    """52: 390px — 알림 분류 · 홈 위험 TOP 은 카드 목록(.ui-table.cards, 행 = grid, [처리]/배지가 화면 안), 행을 누르면 전체 폭 패널, 독은 하단 막대."""
    s = Session(browser, viewport=(390, 844))
    try:
        page = s.page
        s.open_ui()
        _home_wait(page)
        if page.locator("#hero_top_list tbody tr[data-i]").count():
            expect(page.locator("#hero_top_list .ui-table.cards").count() == 1, "Top risks is not a card list at 390px")
        s.tab("triage")
        _wait_table(page, "#triage_table")
        expect(page.locator("#triage_table .ui-table.cards").count() == 1, "triage table is not a card list")
        disp = page.evaluate("getComputedStyle(document.querySelector('#triage_table tbody tr[data-i]')).display")
        expect(disp == "grid", f"triage card row display = {disp}")
        act = page.evaluate("() => { const b = document.querySelector('#triage_table tbody tr[data-i] td.c-action .ui-btn').getBoundingClientRect(); return [b.left, b.right]; }")
        expect(act[0] >= 0 and act[1] <= 390, f"[처리] off screen at 390px: {act}")
        _data_rows(page, "#triage_table").first.click()
        _wait_open(page, "triage_modal")
        expect(_ui_panel_state(page)["width"] >= 388, f"panel is not full width at 390px: {_ui_panel_state(page)['width']}")
        expect(not _dock_visible(page), "dock still floats over the full-width alert panel at 390px")   # N10 — 패널 바닥 단추를 가렸다
        _press_escape_closes(page, "#triage_modal")
        expect(_dock_visible(page), "dock did not come back at 390px")
        s.assert_clean()
    finally:
        s.close()


def scenario_ui_panels_english(browser) -> None:
    """53: 영어 — 호스트 · 취약점 · 경보 · 인시던트 · NLQ · 도움말 패널의 머리 · 단추 · 칸 이름 · 표 머리에 한글 없음(데이터 값 제외)."""
    s = Session(browser, lang="en")
    try:
        page = s.page
        sel = (".ui-panel.is-open .p-title, .ui-panel.is-open .p-foot .ui-btn, .ui-panel.is-open label, .ui-panel.is-open th, "
               ".ui-panel.is-open h3, .ui-panel.is-open .hint, .ui-panel.is-open .ui-btn")

        def hangul() -> list:
            return [t for t in page.evaluate("(q) => [...document.querySelectorAll(q)].filter((e) => e.offsetParent !== null).map((e) => e.textContent.trim())", sel) if HANGUL.search(t)]
        s.open_ui()
        s.tab("triage")
        _wait_table(page, "#triage_table")
        _data_rows(page, "#triage_table").first.click()
        _wait_open(page, "triage_modal")
        bad = hangul()
        expect(not bad, f"Hangul in EN alert panel: {bad[:8]}")
        page.keyboard.press("Escape")
        s.tab("assets")
        page.click("#asset_tab_zabbix")
        _wait_table(page, "#zabbix_table")
        _data_rows(page, "#zabbix_table").first.locator("td").first.click()
        _wait_open(page, "host_detail_modal")
        page.wait_for_function("!document.querySelector('#host_detail_remed .ui-skeleton')")
        bad = [t for t in hangul() if not re.search(r"(DB|웹|서버|팀)", t)]   # 담당자 · 분류 같은 데모 데이터 값은 제외
        expect(not bad, f"Hangul in EN host panel: {bad[:8]}")
        page.keyboard.press("Escape")
        page.click('#ui_dock [data-dock-slot="nlq"]')
        _wait_open(page, "nlq_fab_dialog")
        page.click("#nlq_guide_link")
        page.wait_for_selector("#nlq_guide_list:not([hidden])")
        bad = hangul() + [t for t in page.evaluate("[...document.querySelectorAll('#nlq_guide_list .ui-menu-item, #nlq_guide_list .ui-menu-title')].map((e) => e.textContent)") if HANGUL.search(t)]
        expect(not bad, f"Hangul in EN NLQ panel / examples: {bad[:8]}")
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")
        page.click("#ui_dock [data-dock-help]")
        page.wait_for_function("MoriUI.panel.current() === 'help'")
        txt = page.inner_text(".ui-panel.is-open")
        expect(not HANGUL.search(txt), f"Hangul in EN help drawer: {HANGUL.findall(txt)[:5]}")
        s.assert_clean()
    finally:
        s.close()


# ── 60 ~ 63. 관리 콘솔 Phase B — 슬라이드 패널 · 독 · 도움말 · 행렬 · 모바일 카드 (docs/redesign-georu-slide-panel-candidates.md §2-9 ~ 2-14) ──
def scenario_console_panels(browser) -> None:
    """60: 진단 패널(독 단추 · 점 · aria-pressed · Esc · 초점 복귀), 도움말 서랍(용어), 설정 하위 탭별 독 자리(요청 · 미리보기),
    미리보기는 마크다운을 .ui-prose 로(<script> 없음), 개발 도구 요청 패널에 #payload. 쓰기 0."""
    s = Session(browser)
    try:
        page = s.page
        s.open_admin()
        page.wait_for_function("document.querySelectorAll('#overview_cards button.ui-kpi').length === 7")
        page.wait_for_selector(".ui-dock [data-dock-panel='diag']")
        dock = page.evaluate("[...document.querySelectorAll('.ui-dock .ui-dock-btn')].map((b) => b.getAttribute('data-dock-panel') || (b.hasAttribute('data-dock-help') ? 'help' : b.getAttribute('data-dock-slot')))")
        expect("diag" in dock and "help" in dock, f"overview dock buttons = {dock}")
        page.wait_for_function("!!document.querySelector('#admin_source_freshness table')")
        stale = page.locator('#admin_source_freshness [data-status="collector:stale"]').count()
        marked = page.evaluate("document.querySelector(\".ui-dock [data-dock-panel='diag']\").hasAttribute('data-marked')")
        expect(marked == (stale > 0), f"diag dock mark = {marked} but stale badges = {stale}")
        page.click(".ui-dock [data-dock-panel='diag']")
        _wait_panel(page, "diag", True)
        expect(page.get_attribute(".ui-dock [data-dock-panel='diag']", "aria-pressed") == "true", "diag dock aria-pressed not true")
        expect(_data_rows(page, "#admin_source_freshness").count() >= 1, "diag panel: no collector rows")
        page.keyboard.press("Escape")
        _wait_panel(page, "diag", False)
        expect(page.evaluate("document.activeElement === document.querySelector(\".ui-dock [data-dock-panel='diag']\")"), "focus not returned to diag dock button")
        # 도움말 — 용어 · 배지 뜻이 서랍에 (본문 접이에서 옮김)
        page.click("#onb_gloss_btn")
        _wait_panel(page, "help", True)
        expect(page.locator(".ui-panel[data-panel='help'] li").count() >= 4, "help drawer: glossary items missing")
        page.keyboard.press("Escape")
        _wait_panel(page, "help", False)
        expect(page.locator("#onb_more [data-fold='gloss']").count() == 0, "glossary fold still in onboarding body")
        # 온보딩 접기 → '다음 할 일' 띠 · 기억(새로고침 뒤에도 접힘)
        page.click("#onb_toggle")
        expect(page.evaluate("document.getElementById('onb_body').hidden && !document.getElementById('onb_next').hidden"), "onboarding collapse did not show next strip")
        s.open_admin()
        page.wait_for_function("!document.getElementById('onboarding_card').hidden")
        expect(page.evaluate("document.getElementById('onb_body').hidden"), "onboarding collapsed state not remembered")
        page.click("#onb_toggle")
        expect(not page.evaluate("document.getElementById('onb_body').hidden"), "onboarding did not expand")
        # 설정 — 하위 탭별 독 자리
        page.evaluate("switchAdminTab('settings')")
        slots = lambda: page.evaluate("[...document.querySelectorAll('.ui-dock [data-dock-slot]')].map((b) => b.getAttribute('data-dock-slot'))")
        expect(slots() == [], f"prefs sub-tab dock slots = {slots()}")
        page.click('#set_tabs [data-set-tab="guides"]')
        page.wait_for_function("(document.getElementById('guide_edit_title').value || '').length > 0")
        expect(slots() == ["set_guides"], f"guides sub-tab dock slots = {slots()}")
        page.fill("#guide_edit_content", "## 제목\n- 하나\n<script>window.__xss=1</script>\n```\n# not a heading\n```")
        page.click("#guide_preview_open")
        _wait_panel(page, "preview", True)
        pv = page.evaluate("(() => { const a = document.getElementById('guide_preview'); return { h2: a.querySelectorAll('h2').length, li: a.querySelectorAll('li').length, pre: a.querySelectorAll('pre').length, script: a.querySelectorAll('script').length, prose: a.classList.contains('ui-prose') }; })()")
        expect(pv == {"h2": 1, "li": 1, "pre": 1, "script": 0, "prose": True}, f"guide preview render = {pv}")
        page.fill("#guide_edit_content", "### 바뀜")
        page.wait_for_function("document.querySelectorAll('#guide_preview h3').length === 1")
        page.keyboard.press("Escape")
        # Esc 는 패널만 닫는다(고친 내용 버리기 확인은 가이드 선택을 바꿀 때)
        _wait_panel(page, "preview", False)
        page.click('#set_tabs [data-set-tab="dev"]')
        expect(slots() == ["set_dev"], f"dev sub-tab dock slots = {slots()}")
        page.click(".ui-dock [data-dock-slot='set_dev']")
        _wait_panel(page, "request", True)
        expect(page.locator("#dev_request_panel #payload").count() == 1 and page.locator("#dev_request_panel #result").count() == 1, "request panel lacks #payload / #result")
        page.keyboard.press("Escape")
        _wait_panel(page, "request", False)
        expect(not page.evaluate("window.__xss"), "XSS via guide preview")
        # N10 — 독에 단추가 없는 행 상세 패널(감사 로그)이 열린 동안 독은 숨는다(목록 표를 가리지 않게), 닫으면 돌아온다
        s.open_admin("#logs")
        _wait_grid(page, "#ulog_list")
        expect(_dock_visible(page), "/admin logs: no dock")
        _data_rows(page, "#ulog_list").first.click()
        _wait_panel(page, "log", True)
        expect(not _dock_visible(page), "/admin: dock still visible while the log detail panel is open")
        page.keyboard.press("Escape")
        _wait_panel(page, "log", False)
        expect(_dock_visible(page), "/admin: dock did not come back after closing the log panel")
        s.assert_clean()
    finally:
        s.close()


def scenario_console_matrix(browser) -> None:
    """61: 탭 권한 행렬 — 칸(label 40px) 누르기로 바꿈 · 바뀐 칸 테두리+점 · [되돌리기] 는 바뀐 것이 있을 때만 → 확인(Esc=취소, 그대로) → 확인=되돌림,
    저장 확인창에 추가/제거 배지 · 영향 인원. 첫 열 sticky. 쓰기 0 (가로채기 기록과 대조)."""
    s = Session(browser)
    try:
        page = s.page
        mock = _AccessMock()
        mock.install(s)
        _access_open(s)
        page.click("#acc_tab_tabs")
        page.wait_for_function("document.querySelectorAll('#roleperm_list .acc-matrix tbody tr').length === 6")
        _wait_grid(page, "#usertab_list")
        expect(page.eval_on_selector("#reload_roleperm", "e => e.disabled"), "#reload_roleperm enabled before any change")
        cell = page.locator("#roleperm_list tbody tr:not(.locked) .acc-cell").first
        box = cell.bounding_box()
        expect(box and box["height"] >= 40, f"matrix cell hit area height = {box and box['height']}")
        page.mouse.click(box["x"] + 6, box["y"] + box["height"] - 6)            # 체크박스가 아닌 칸 모서리
        st = page.evaluate("""() => { const td = document.querySelector('#roleperm_list td.changed');
          return { changed: document.querySelectorAll('#roleperm_list td.changed').length,
                   dot: td ? getComputedStyle(td.querySelector('.acc-dot')).display : null,
                   alert: !!document.querySelector('#roleperm_dirty .ui-alert.t-warning'),
                   revert: document.getElementById('reload_roleperm').disabled, save: document.getElementById('save_roleperm').disabled,
                   sticky: getComputedStyle(document.querySelector('#roleperm_list th[scope=row]')).position }; }""")
        expect(st["changed"] == 1 and st["dot"] == "block" and st["alert"], f"dirty marker state = {st}")
        expect(not st["revert"] and not st["save"], f"revert/save not enabled after change: {st}")
        expect(st["sticky"] == "sticky", f"matrix first column position = {st['sticky']}")
        page.click("#save_roleperm")
        page.wait_for_selector("dialog.ui-modal[open] .acc-chg")
        txt = page.inner_text("dialog.ui-modal[open]")
        expect(page.locator("dialog.ui-modal[open] .acc-impact").count() >= 1, f"save confirm lacks impact count: {txt[:160]!r}")
        page.click('dialog.ui-modal[open] [data-act="0"]')
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        page.click("#reload_roleperm")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.querySelector('dialog.ui-modal[open]')")
        expect(page.locator("#roleperm_list td.changed").count() == 1, "cancelled revert discarded the change")
        page.click("#reload_roleperm")
        page.wait_for_selector("dialog.ui-modal.danger[open]")
        page.click('dialog.ui-modal.danger[open] [data-act="1"]')
        page.wait_for_function("document.querySelectorAll('#roleperm_list .acc-matrix tbody tr').length === 6 && !document.querySelector('#roleperm_list td.changed')")
        expect(page.eval_on_selector("#reload_roleperm", "e => e.disabled"), "#reload_roleperm enabled after revert")
        # 사용자별 탭 모달 — 체크 6개가 3열 그리드
        page.locator("#usertab_list [data-ut=edit]").first.click()
        page.wait_for_selector("dialog.ui-modal[open] .acc-ut-checks")
        cols = page.evaluate("getComputedStyle(document.querySelector('dialog.ui-modal[open] .acc-ut-checks')).gridTemplateColumns.split(' ').length")
        expect(cols == 3, f"user-tab modal check grid columns = {cols}")
        page.keyboard.press("Escape")
        # 계정 정책 — 수집 경로 세그먼트 · [되돌리기] 처음엔 꺼짐
        page.click("#acc_tab_policy")
        page.wait_for_function("!document.querySelector('#acctcol_source button').disabled")
        expect(page.eval_on_selector("#reload_acctcol", "e => e.disabled") and page.eval_on_selector("#reload_acctrole", "e => e.disabled"),
               "policy revert buttons enabled before change")
        page.click('#acctcol_source [data-value="script"]')
        expect(not page.eval_on_selector("#reload_acctcol", "e => e.disabled") and not page.eval_on_selector("#save_acctcol", "e => e.disabled"),
               "policy revert/save not enabled after change")
        expect(page.locator("#acctcol_hint").is_visible(), "script hint not shown for script source")
        expect(not [w for w in mock.writes if w[0] != "GET"], f"writes: {mock.writes}")
        expect(s.local_write_seen == len(mock.writes), f"intercepted writes {s.local_write_seen} != recorded {len(mock.writes)}")
        s.assert_clean()
    finally:
        s.close()


def scenario_console_mobile(browser) -> None:
    """62: 390px — 자산 · 감사 로그 · 가입 요청 표가 카드 목록(thead 숨김, 주 줄 · 동작 보임, 가로 넘침 없음), 로그 행 → 전체 폭 패널."""
    s = Session(browser, viewport=(390, 844))
    try:
        page = s.page
        mock = _AccessMock()
        mock.install(s)
        for hash_, sel in (("#assets", "#owners_list"), ("#logs", "#ulog_list"), ("#access", "#signup_requests_list")):
            s.open_admin(hash_)
            _wait_grid(page, sel)
            st = page.evaluate("""(sel) => { const t = document.querySelector(sel + ' table');
              const th = t.querySelector('thead'); const p = t.querySelector('tbody td.c-primary');
              return { cards: t.classList.contains('cards'), thead: th.getBoundingClientRect().height, primary: !!p && p.getBoundingClientRect().width > 0,
                       overflow: document.documentElement.scrollWidth - innerWidth }; }""", sel)
            expect(st["cards"] and st["thead"] <= 1 and st["primary"], f"{sel} @390: not card list {st}")
            expect(st["overflow"] <= 0, f"{hash_} @390: horizontal overflow {st['overflow']}px")
        s.open_admin("#logs")
        _wait_grid(page, "#ulog_list")
        _data_rows(page, "#ulog_list").first.click()
        _wait_panel(page, "log", True)
        st = _panel_state(page, "log")
        expect(st["w"] >= st["vw"] - 1, f"log panel @390 not full width: {st}")
        expect(not _dock_visible(page), "/admin: dock still floats over the log panel at 390px")   # N10
        page.keyboard.press("Escape")
        _wait_panel(page, "log", False)
        expect(_dock_visible(page), "/admin: dock did not come back at 390px")
        s.assert_clean()
    finally:
        s.close()


def scenario_console_readonly_assets(browser) -> None:
    """63: helpdesk(가짜 /auth/me) — 자산 표에 동작 열 · [수정] · ⋯ · [+ 새 자산] 없음 (UI 만, 서버 RBAC 그대로). 표 머리에 빈 칸 없음."""
    s = Session(browser)
    try:
        page = s.page
        page.route(lambda u: urlsplit(u).path == "/auth/me", _fake_me("helpdesk", _ROLE_TABS["helpdesk"]))
        s.open_admin("#assets")
        _wait_grid(page, "#owners_list")
        st = page.evaluate("""() => ({ edit: document.querySelectorAll('#owners_list [data-own-act], #owners_list [data-own-more]').length,
          newBtn: !document.getElementById('own_new_btn').hidden,
          emptyTh: [...document.querySelectorAll('#owners_list th')].filter((th) => !th.textContent.trim()).length })""")
        expect(st == {"edit": 0, "newBtn": False, "emptyTh": 0}, f"helpdesk assets state = {st}")
        s.assert_clean()
    finally:
        s.close()


SCENARIOS = [
    ("1 triage", scenario_triage),
    ("2 incidents", scenario_incidents),
    ("3 english", scenario_english),
    ("4 theme", scenario_theme),
    ("5 components", scenario_components),
    ("6 shell desktop", scenario_shell_desktop),
    ("7 deep link", scenario_deep_link),
    ("8 shell mobile", scenario_shell_mobile),
    ("9 shell english", scenario_shell_english),
    ("10 guides", scenario_guides),
    ("11 markdown safety", scenario_markdown_safety),
    ("12 console logs", scenario_console_logs),
    ("13 console remediation", scenario_console_remediation),
    ("14 console assets", scenario_console_assets),
    ("15 step-4 english", scenario_step4_english),
    ("16 accounts empty", scenario_accounts_empty),
    ("17 accounts fake data", scenario_accounts_fake),
    ("18 accounts english", scenario_accounts_english),
    ("19 dashboard home", scenario_dashboard_home),
    ("20 dashboard roles", scenario_dashboard_roles),
    ("21 dashboard english", scenario_dashboard_english),
    ("22 console overview", scenario_console_overview),
    ("23 console settings", scenario_console_settings),
    ("24 console step-7 english", scenario_console_step7_english),
    ("25 assets load", scenario_assets_load),
    ("26 assets filter", scenario_assets_filter),
    ("27 assets host detail", scenario_assets_host_detail),
    ("28 assets vuln list", scenario_assets_vuln_list),
    ("29 assets risk chain", scenario_assets_risk),
    ("30 assets csv", scenario_assets_csv),
    ("31 assets roles", scenario_assets_roles),
    ("32 console access", scenario_console_access),
    ("33 console access security", scenario_console_access_security),
    ("34 console access english", scenario_console_access_english),
    ("35 assets saves (mocked)", scenario_assets_saves),
    ("36 assets fake data", scenario_assets_fake),
    ("37 assets english", scenario_assets_english),
    ("38 compliance baseline (S0)", scenario_compliance_baseline),
    ("39 compliance todo (S1)", scenario_compliance_todo),
    ("40 compliance roles (S2)", scenario_compliance_roles),
    ("41 compliance catalog (S3)", scenario_compliance_catalog),
    ("42 compliance evidence (S4)", scenario_compliance_evidence),
    ("43 compliance privacy · scan (S5)", scenario_compliance_privacy_scan),
    ("44 compliance english (S6)", scenario_compliance_english),
    ("45 panel (phase A)", scenario_panel),
    ("46 panel + shell", scenario_panel_shell),
    ("47 account menu", scenario_account_menu),
    ("48 preview context (R10)", scenario_preview_context),
    ("50 ui panels (phase B)", scenario_ui_panels),
    ("51 ui dock · help (phase B)", scenario_ui_dock),
    ("52 ui mobile cards (phase B)", scenario_ui_mobile_cards),
    ("53 ui panels english (phase B)", scenario_ui_panels_english),
    ("60 console panels (phase B)", scenario_console_panels),
    ("61 console matrix (phase B)", scenario_console_matrix),
    ("62 console mobile cards (phase B)", scenario_console_mobile),
    ("63 console read-only assets (phase B)", scenario_console_readonly_assets),
]


# ── 64. CSP ─────────────────────────────────────────────
_CSP_SPY = """window.__csp = []; document.addEventListener('securitypolicyviolation',
  (e) => window.__csp.push(e.violatedDirective + ' ' + (e.blockedURI || 'inline') + ' @' + e.sourceFile + ':' + e.lineNumber));"""


def scenario_csp(browser) -> None:
    """보안 헤더 CSP 를 켠 채(bypass 없음) /ui · /admin 모든 탭 · /docs · /redoc 을 열어 securitypolicyviolation 0 건."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        ctx.add_init_script(_CSP_SPY)
        r = ctx.request.post(f"{BASE}/auth/login", data={"username": USER, "password": PASSWORD})
        expect(r.ok, f"login failed: HTTP {r.status}")
        page = ctx.new_page()
        seen: list[str] = []
        page.on("console", lambda m: seen.append(m.text) if "Content Security Policy" in m.text else None)
        expect("frame-ancestors 'none'" in (page.goto(f"{BASE}/ui", wait_until="networkidle").headers
                                            .get("content-security-policy") or ""), "/ui has no CSP header")
        for tab in ("dashboard", "triage", "incidents", "assets", "compliance", "accounts", "guides"):
            page.evaluate("(t) => switchTab(t)", tab)
            page.wait_for_timeout(400)
        seen += page.evaluate("window.__csp")
        page.goto(f"{BASE}/admin", wait_until="networkidle")
        for tab in ("overview", "remediation", "assets", "access", "logs", "settings"):
            page.evaluate("(t) => switchAdminTab(t)", tab)
            page.wait_for_timeout(400)
        seen += page.evaluate("window.__csp")
        page.goto(f"{BASE}/docs", wait_until="networkidle")
        page.wait_for_selector(".swagger-ui .opblock-tag", timeout=15000)   # CDN 스크립트 · 스타일이 실제로 실행됨
        seen += page.evaluate("window.__csp")
        page.goto(f"{BASE}/redoc", wait_until="networkidle")
        h1 = page.locator("h1").first.text_content(timeout=15000) or ""
        expect("went wrong" not in h1, "/redoc failed to render (blob worker blocked?)")
        seen += page.evaluate("window.__csp")
        expect(not seen, "CSP violations: " + " | ".join(seen[:5]))
    finally:
        ctx.close()


# ── 65. 증적 승인 화면 (쓰기는 page.route 가 로컬 응답) ──
def _make_one_arg(body: str):
    def _h(route) -> None:
        route.fulfill(status=200, content_type="application/json", body=body)
    return _h


def _record_posts(posts: list):
    """쓰기를 로컬에서 200 으로 받고 본문을 posts 에 쌓는 처리기(인자 하나)."""
    def _h(route) -> None:
        posts.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=200, content_type="application/json", body='{"ok": true}')
    return _h


def scenario_evidence_approval(browser) -> None:
    """수기 증적 패널의 증적 승인 칸: 상태별 · 역할별 단추(security 는 승인 없음), [검토] → POST target=reviewed,
    [승인] → 위험 확인 → POST target=approved, 대체됨 행은 서버 한국어 사유 대신 '→ 버전'."""
    ctl = "2.11.3"
    hist = [{"status": "superseded", "version": "aaaaaaaaaaaa", "actor": "admin", "approver": "admin",
             "supersede_reason": "대체: bbbbbbbbbbbb", "created_at": "2026-12-01T00:00:00"}]
    for role, st, want in (("security", "draft", ["reviewed"]), ("security", "reviewed", ["draft"]),
                           ("admin", "reviewed", ["approved", "draft"]), ("admin", "approved", [])):
        s = Session(browser, lang="en")
        try:
            page, posts = s.page, []
            page.route(lambda u: urlsplit(u).path == "/auth/me", _fake_me(role, _ROLE_TABS.get(role) or _ROLE_TABS["security"]))   # admin 탭 = security 탭
            body = json.dumps({"control_id": ctl, "current_status": st, "current": None, "approvals": hist})
            page.route(lambda u: urlsplit(u).path.endswith(f"/controls/evidence/{ctl}/approvals"), _make_one_arg(body))
            page.route(lambda u: urlsplit(u).path.endswith(f"/controls/evidence/{ctl}/transition"), _record_posts(posts))
            s.local_writes = lambda req: req.url.endswith("/transition")
            s.open_ui("#compliance")
            page.wait_for_function(f"_currentUserRole === '{role}'")
            page.evaluate("(id) => openEvidenceModal(id)", ctl)
            sel = "#evidence_modal_body .m-section [data-status^='ev_approval:']"
            page.wait_for_selector(sel)
            got = page.eval_on_selector_all("#evidence_modal_body [data-cmp='ev-appr']", "els => els.map(e => e.dataset.target)")
            expect(got == want, f"{role}/{st}: buttons {got} (expected {want})")
            txt = page.text_content("#evidence_modal_body .cmp-ev-list + .m-section") or ""
            expect("→ bbbbbbbbbbbb" in txt and not re.search("[가-힣]", txt), f"{role}/{st}: superseded row / hangul in EN: {txt[:120]!r}")
            if "reviewed" in want:
                page.click("[data-cmp='ev-appr'][data-target='reviewed']")
                page.wait_for_timeout(300)
                expect(posts == [{"target": "reviewed"}], f"review POST body = {posts}")
            if "approved" in want:
                page.click("[data-cmp='ev-appr'][data-target='approved']")
                page.wait_for_selector("dialog.ui-modal[open]")
                page.keyboard.press("Escape")                       # 취소 → 쓰기 없음
                page.wait_for_timeout(200)
                expect(posts == [], f"approve cancelled but POST sent: {posts}")
                page.click("[data-cmp='ev-appr'][data-target='approved']")
                page.click("dialog.ui-modal[open] .ui-btn.primary")
                page.wait_for_timeout(300)
                expect(posts == [{"target": "approved"}], f"approve POST body = {posts}")
            s.assert_clean()
        finally:
            s.close()


SCENARIOS.append(("64 csp (enforced)", scenario_csp))
SCENARIOS.append(("65 evidence approval (mocked)", scenario_evidence_approval))


def main() -> int:
    failed = 0
    # MORI_ONLY="38,39" — 번호로 일부만 돌린다(작업 중 빠른 확인용, 비우면 전부)
    only = {x.strip() for x in os.getenv("MORI_ONLY", "").split(",") if x.strip()}
    scenarios = [(n, f) for n, f in SCENARIOS if not only or n.split(" ", 1)[0] in only]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, fn in scenarios:
            try:
                fn(browser)
                print(f"PASS {name}")
            except Check as exc:
                failed += 1
                print(f"FAIL {name}: {exc}")
            except Exception as exc:  # noqa: BLE001 — 타임아웃 등도 실패로 보고
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}")
                if os.getenv("MORI_DEBUG"):
                    traceback.print_exc()
        browser.close()
    print(f"{len(scenarios) - failed}/{len(scenarios)} scenarios passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
