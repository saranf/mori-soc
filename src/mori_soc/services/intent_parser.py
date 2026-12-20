from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from mori_soc.api.contracts import QueryRequest, QueryScope

from .query_catalog import get_template_query

# 질의 예시 — id → 기본(한국어) 문장. {host} · {source} 는 **이 환경에 실제로 있는** 호스트 · 소스로 채운다
# (guide_example_items). 화면은 id 로 번역 문장(i18n ``…nlq_ex.<id>``)을 찾고, 같은 자리표시자를 채운다.
EXAMPLE_TEMPLATES: dict[str, str] = {
    "offline": "오프라인 호스트 보여줘",
    "alerts": "최근 24시간 {source} high alert 요약",
    "timeline": "{host} 타임라인 보여줘",
    "activity": "{host} 호스트 최근 활동 보여줘",
    "fleet_checkin": "fleet 체크인 안 한 호스트 보여줘",
    "fleet_query": "{host} 호스트 fleet query 결과 보여줘",
    "top_vuln": "취약점 많은 호스트 top 5",
    "new_vulns": "최근 7일 {source} high 취약점 보여줘",
    "risky": "위험한 호스트 보여줘",
    "collection": "수집 오류 보여줘",
}
# 데이터가 없어도 뜻이 통하는 예시(호스트 · 소스 이름이 들어가지 않는다) — store 없이 부를 때의 목록.
_ALWAYS = ("offline", "top_vuln", "risky", "collection")
_ALERT_SOURCES = ("wazuh", "zabbix")
_VULN_SOURCES = ("trivy", "fleet")


def _host_token(name: str) -> str:
    """예시 문장에 넣을 호스트명 — 해석기가 그대로 읽는 모양이면 그대로, 공백 · 특수문자가 있으면 따옴표로 감싼다."""
    plain = re.fullmatch(r"[A-Za-z0-9._-]+", name) and _looks_like_hostname(name) and not _is_reserved_word(name)
    return name if plain else f"'{name}'"


def guide_example_items(store: Any = None) -> list[dict[str, Any]]:
    """이 환경에서 실제로 동작하는 질의 예시 — ``[{id, params, text}]`` (text = 자리표시자를 채운 한국어 문장).

    예전 예시는 host-1 · mbp-01 · wazuh 처럼 환경에 없는 대상을 가리켰다. 호스트가 들어가는 예시는 수집된 호스트가
    있을 때만, 소스가 들어가는 예시는 그 소스가 보고 중일 때만 싣는다. ``store`` 가 없으면 이름이 필요 없는 예시만.
    """
    picked: list[tuple[str, dict[str, str]]] = []
    host = fleet_host = alert_source = vuln_source = None
    fleet_reporting = False
    if store is not None:
        from mori_soc.services.metrics import (
            canonical_hosts,
            hosts_by_source,
            is_scan_artifact,
            source_rows,
        )
        hosts = [h for h in canonical_hosts(store) if h.hostname and not is_scan_artifact(h.hostname)]
        activity: dict[str, int] = {}
        for a in store.alerts:
            if a.host_id:
                activity[a.host_id] = activity.get(a.host_id, 0) + 1
        hosts.sort(key=lambda h: (-activity.get(h.host_id, 0), h.hostname.lower()))
        host = hosts[0].hostname if hosts else None
        by_source = hosts_by_source(store)
        reporting = {r["source"] for r in source_rows(store) if r["status"] != "inactive" or r["host_count"] > 0}
        fleet_reporting = "fleet" in reporting
        fleet_host = next((h.hostname for h in hosts if h.host_id in by_source.get("fleet", ())), None)
        alert_sources = {a.source for a in store.alerts}
        alert_source = next((s for s in _ALERT_SOURCES if s in reporting or s in alert_sources), None)
        vuln_sources = {v.source for v in store.vulnerabilities}
        vuln_source = next((s for s in _VULN_SOURCES if s in vuln_sources), None)
    picked.append(("offline", {}))
    if alert_source:
        picked.append(("alerts", {"source": alert_source}))
    if host:
        picked.append(("timeline", {"host": _host_token(host)}))
        picked.append(("activity", {"host": _host_token(host)}))
    if fleet_reporting:
        picked.append(("fleet_checkin", {}))
    if fleet_host:
        picked.append(("fleet_query", {"host": _host_token(fleet_host)}))
    picked.append(("top_vuln", {}))
    if vuln_source:
        picked.append(("new_vulns", {"source": vuln_source}))
    picked += [(i, {}) for i in ("risky", "collection")]
    return [{"id": i, "params": params, "text": EXAMPLE_TEMPLATES[i].format(**params)} for i, params in picked]


# store 없이 쓰는 기본 목록(이름이 필요 없는 예시만) — 페이지를 그릴 때 데이터가 아직 없으면 이것을 쓴다.
QUERY_GUIDE_EXAMPLES = tuple(EXAMPLE_TEMPLATES[i] for i in _ALWAYS)


@dataclass(slots=True)
class InterpretationResult:
    request: QueryRequest
    matched_rules: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    recognized: bool = True
    guide_examples: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "intent": self.request.intent,
            "scope": asdict(self.request.scope),
            "filters": dict(self.request.filters),
            "matched_rules": list(self.matched_rules),
            "warnings": list(self.warnings),
            "recognized": self.recognized,
            "guide_examples": list(self.guide_examples),
        }


class NaturalLanguageQueryParser:
    def interpret(self, text: str) -> InterpretationResult:
        question = text.strip()
        if not question:
            raise ValueError("text must be a non-empty string")

        lowered = question.lower()
        matched_rules: list[str] = []
        filters: dict[str, object] = {}
        host_id = _extract_host_id(lowered, matched_rules)
        hostname = _extract_hostname(question, matched_rules)
        time_range = _extract_time_range(lowered, matched_rules)
        severity = _extract_severity(lowered, matched_rules)
        source = _extract_source(lowered, matched_rules)
        limit = _extract_limit(lowered, matched_rules)
        if limit is not None:
            filters["limit"] = limit

        intent, recognized = _select_intent(lowered, matched_rules, has_host_scope=bool(host_id or hostname))
        template = get_template_query(intent)
        scope = QueryScope(
            time_range=time_range or (template.default_window if template else "24h"),
            host_id=host_id,
            hostname=hostname,
            severity=severity,
            source=source,
        )

        warnings: list[str] = []
        if not recognized:
            warnings.append("질문 의도를 정확히 해석하지 못했습니다. 아래 가이드 예시처럼 질문해 주세요.")
        if template and "host_id" in template.required_filters and not (host_id or hostname):
            warnings.append("selected intent usually works best with host_id or hostname")

        return InterpretationResult(
            request=QueryRequest(intent=intent, scope=scope, filters=filters),
            matched_rules=matched_rules,
            warnings=warnings,
            recognized=recognized,
            guide_examples=list(QUERY_GUIDE_EXAMPLES),
        )


def _select_intent(lowered: str, matched_rules: list[str], *, has_host_scope: bool) -> tuple[str, bool]:
    if _contains_any(lowered, ("fleet", "플릿", "osquery")) and _contains_any(
        lowered,
        ("체크인", "checkin", "check-in", "last seen", "마지막 체크인", "미체크인"),
    ) and _contains_any(lowered, ("안", "없", "누락", "오래", "missing", "stale", "gap")):
        matched_rules.append("intent:fleet_checkin_gap")
        return "fleet_checkin_gap", True

    if _contains_any(lowered, ("fleet", "플릿", "osquery")) and _contains_any(
        lowered,
        ("query", "쿼리", "결과", "result"),
    ):
        matched_rules.append("intent:host_fleet_queries")
        return "host_fleet_queries", True

    if _contains_any(lowered, ("wazuh", "와주", "와즈")) and _contains_any(
        lowered,
        ("alert", "경보", "탐지", "이벤트"),
    ):
        if has_host_scope:
            matched_rules.append("intent:host_wazuh_alerts")
            return "host_wazuh_alerts", True
        matched_rules.append("intent:alert_summary(wazuh)")
        return "alert_summary", True

    rules = (
        (("오프라인", "offline", "unavailable", "down", "응답 없", "연결 안", "다운", "죽은"), "offline_hosts", "intent:offline_hosts"),
        (("타임라인", "timeline", "최근 활동", "활동 이력", "이력", "history", "무슨 일"), "host_timeline", "intent:host_timeline"),
        (("미매핑", "unmapped", "매핑 안 된", "연결 안 된 자산", "누락 자산"), "unmapped_assets", "intent:unmapped_assets"),
        (("로그인 실패", "login failure", "auth failed", "인증 실패", "failed password", "brute force"), "login_failure_spike", "intent:login_failure_spike"),
        (("수집 오류", "collection error", "collector error", "sync error", "동기화 실패", "동기화 오류", "timeout", "체크 실패"), "collection_errors", "intent:collection_errors"),
        (("위험", "risky", "불안정", "문제 많은", "리스크 높은", "위험도 높은"), "risky_hosts", "intent:risky_hosts"),
    )
    for keywords, intent, rule in rules:
        if _contains_any(lowered, keywords):
            matched_rules.append(rule)
            return intent, True

    if _contains_any(lowered, ("취약점", "취약한", "취약", "vulnerability", "vulnerable", "vuln", "cve", "트리비", "trivy")):
        if _contains_any(lowered, ("top", "상위", "랭킹", "많은 호스트", "취약점 많은", "most")):
            matched_rules.append("intent:top_vulnerable_hosts")
            return "top_vulnerable_hosts", True
        matched_rules.append("intent:new_high_vulns")
        return "new_high_vulns", True

    if _contains_any(lowered, ("alert", "경보", "탐지", "이벤트")) and _contains_any(
        lowered,
        ("요약", "summary", "현황", "정리", "보여줘"),
    ):
        matched_rules.append("intent:alert_summary(generic)")
        return "alert_summary", True

    matched_rules.append("intent:alert_summary(fallback)")
    return "alert_summary", False


def _extract_host_id(lowered: str, matched_rules: list[str]) -> str | None:
    match = re.search(r"\bhost-[a-z0-9_-]+\b", lowered)
    if not match:
        return None
    matched_rules.append("scope:host_id")
    return match.group(0)


def _extract_hostname(question: str, matched_rules: list[str]) -> str | None:
    quoted = re.search(r"['\"]([^'\"]+)['\"]", question)
    if quoted:
        matched_rules.append("scope:hostname(quoted)")
        return quoted.group(1).strip() or None
    explicit = re.search(r"(?:hostname|호스트명)\s*[:=]?\s*([A-Za-z0-9._-]+)", question, re.IGNORECASE)
    if explicit:
        matched_rules.append("scope:hostname(explicit)")
        return explicit.group(1)
    contextual_patterns = (
        (r"(?:호스트|host)(?:\s*[:=]\s*|\s+)([A-Za-z0-9._-]+)", "scope:hostname(context-prefix)"),
        (r"([A-Za-z0-9._-]+)\s+(?:호스트|host)\b", "scope:hostname(context-suffix)"),
        (r"([A-Za-z0-9._-]+)\s*(?:타임라인|timeline|최근 활동|활동 이력|이력|history)", "scope:hostname(activity)"),
    )
    for pattern, rule in contextual_patterns:
        # 문맥으로 뽑은 후보는 예약어(top · high · trivy · 7d …)가 아니어야 한다 — "취약점 많은 호스트 top 5" 의 top 이
        # 호스트명이 되던 것. 첫 후보가 예약어면 같은 패턴의 다음 후보를 본다. 따옴표 · hostname= 로 준 이름은 그대로 믿는다.
        for match in re.finditer(pattern, question, re.IGNORECASE):
            candidate = match.group(1)
            if _looks_like_host_id(candidate) or _is_reserved_word(candidate):
                continue
            if _looks_like_hostname(candidate):
                matched_rules.append(rule)
                return candidate
    return None


def _extract_time_range(lowered: str, matched_rules: list[str]) -> str | None:
    candidates = (
        (("1h", "1시간", "최근 1시간", "지난 1시간", "한시간"), "1h"),
        (("24h", "24시간", "지난 하루", "최근 하루", "오늘", "금일"), "24h"),
        (("7d", "7일", "최근 7일", "지난 7일", "일주일", "일주일간"), "7d"),
        (("30d", "30일", "최근 30일", "한달", "최근 한달", "지난 한달"), "30d"),
    )
    for keywords, value in candidates:
        if _contains_any(lowered, keywords):
            matched_rules.append(f"scope:time_range={value}")
            return value
    return None


def _extract_severity(lowered: str, matched_rules: list[str]) -> str | None:
    severities = []
    if _contains_any(lowered, ("critical", "치명", "크리티컬", "중대")):
        severities.append("critical")
    if _contains_any(lowered, ("high", "높은", "고위험", "심각")):
        severities.append("high")
    if _contains_any(lowered, ("medium", "중간", "보통")):
        severities.append("medium")
    if not severities:
        return None
    matched_rules.append("scope:severity")
    return ",".join(dict.fromkeys(severities))


def _extract_source(lowered: str, matched_rules: list[str]) -> str | None:
    source_aliases = {
        "wazuh": ("wazuh", "와주", "와즈"),
        "fleet": ("fleet", "플릿", "osquery"),
        "zabbix": ("zabbix", "자빅스"),
        "trivy": ("trivy", "트리비"),
    }
    for source, keywords in source_aliases.items():
        if _contains_any(lowered, keywords):
            matched_rules.append(f"scope:source={source}")
            return source
    return None


def _extract_limit(lowered: str, matched_rules: list[str]) -> int | None:
    patterns = (
        r"(?:top|상위)\s*([0-9]+)",
        r"(?:top|상위)[^0-9]{0,20}([0-9]+)\s*(?:개|대|host|hosts)?",
    )
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            matched_rules.append("filters:limit")
            return int(match.group(1))
    return None


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _looks_like_hostname(value: str) -> bool:
    if not value or re.fullmatch(r"[0-9]+", value):
        return False
    return bool(re.search(r"[A-Za-z]", value) or any(char in value for char in ("-", ".", "_")))


def _looks_like_host_id(value: str) -> bool:
    return bool(re.fullmatch(r"host-[A-Za-z0-9_-]+", value))


# 호스트명이 아닌 질의어 — 문맥 패턴("호스트 X" · "X host")이 이런 단어를 호스트명으로 집지 않게 한다.
_NOT_HOSTNAMES = frozenset({
    "top", "most", "all", "any", "every", "each", "list", "show", "the", "a", "an", "of", "for", "in", "on", "by", "with",
    "per", "and", "or", "to", "from", "new", "recent", "last", "latest", "count", "summary", "status", "name", "names",
    "critical", "high", "medium", "low", "info", "wazuh", "fleet", "zabbix", "trivy", "osquery", "loki", "ldap",
    "alert", "alerts", "query", "queries", "result", "results", "timeline", "history", "activity", "offline", "online",
    "unknown", "stale", "risky", "vuln", "vulns", "vulnerability", "vulnerabilities", "vulnerable", "cve", "cves",
    "host", "hosts", "hostname", "checkin", "check-in", "gap",
})


def _is_reserved_word(value: str) -> bool:
    """질의어 · 기간(7d · 24h) · 순위(top5) 표현인가 — 호스트명 후보에서 뺀다."""
    word = value.strip().lower()
    return word in _NOT_HOSTNAMES or bool(re.fullmatch(r"\d+\s*[hdmw]|top\d+", word))


__all__ = ["EXAMPLE_TEMPLATES", "InterpretationResult", "NaturalLanguageQueryParser", "QUERY_GUIDE_EXAMPLES",
           "guide_example_items"]