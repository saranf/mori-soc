"""스캔 간 diff와 변경 사유 귀속(#3) — MORI 가 가장 잘하는 차별점.

두 스캔의 findings 를 비교해 신규/제거를 뽑고, 재현성 입력(commit·ruleset·model·tool) 차이로
**변경 원인**(코드 변경 / 룰셋 변경 / AI·도구 변경)을 귀속한다. 입력이 완전히 같은데(같은
input_signature) 결과가 다르면 '비결정성'으로 표시 — 감사 신뢰에 중요한 신호.
"""
import re
from typing import Any


def _rule(f: dict[str, Any]) -> str:
    return str(f.get("rule_id") or f.get("ruleId") or f.get("rule") or f.get("category") or "")


def _semantic_fingerprint(f: dict[str, Any]) -> str:
    """finding 의 **줄 번호에 의존하지 않는** 의미 지문(리뷰 #18).

    명시 심볼(symbol/sink/function/normalized)이 있으면 그걸, 없으면 메시지에서 숫자·경로를
    지운 정규화 문자열을 쓴다. PII 맥락은 data_type/table/column 을 덧붙인다.
    """
    for k in ("symbol", "sink", "function", "normalized"):
        if f.get(k):
            return str(f[k]).strip().lower()[:120]
    msg = str(f.get("message") or f.get("msg") or "")
    msg = re.sub(r"[/\\][\w./\\-]+", "PATH", msg)   # 경로 → PATH
    msg = re.sub(r"\d+", "#", msg)                    # 숫자 → #(줄·컬럼 흔들림 제거)
    ctx = str(f.get("data_type") or f.get("table") or f.get("column") or "")
    return (msg.strip().lower()[:120] + ("|" + ctx if ctx else "")).strip()


def finding_key(f: dict[str, Any]) -> str:
    """(하위호환) file|line|rule. 신규 코드는 finding_identity(줄 독립)를 쓴다."""
    line = f.get("line") if f.get("line") is not None else ""
    return f"{f.get('file') or f.get('path') or ''}|{line}|{_rule(f)}"


def finding_identity(f: dict[str, Any]) -> str:
    """**줄 독립** 안정 식별자 — file|rule|semantic_fingerprint. 코드 한 줄 삽입에도 유지된다."""
    return f"{f.get('file') or f.get('path') or ''}|{_rule(f)}|{_semantic_fingerprint(f)}"


def diff_findings(prev: list[dict[str, Any]], cur: list[dict[str, Any]]) -> dict[str, Any]:
    """이전→현재 findings diff(리뷰 #18) — 줄 독립 identity 로 매칭해 상태를 세분한다.

    added(신규)·removed(제거)·moved(줄만 이동)·modified(심각도/내용 변경)·unchanged.
    new/removed/new_count 등은 하위호환 유지(new = added).
    """
    pk = {finding_identity(f): f for f in prev}
    ck = {finding_identity(f): f for f in cur}
    added = [ck[k] for k in ck if k not in pk]
    removed = [pk[k] for k in pk if k not in ck]
    moved: list[dict[str, Any]] = []
    modified: list[dict[str, Any]] = []
    unchanged = 0
    for k in ck:
        if k not in pk:
            continue
        a, b = pk[k], ck[k]
        line_changed = str(a.get("line")) != str(b.get("line"))
        sev_changed = str(a.get("severity") or "") != str(b.get("severity") or "")
        if sev_changed:
            modified.append({**b, "prev_severity": a.get("severity"),
                             "change": "severity_changed"})
        elif line_changed:
            moved.append({**b, "prev_line": a.get("line")})
        else:
            unchanged += 1
    return {"new": added, "removed": removed, "moved": moved, "modified": modified,
            "new_count": len(added), "removed_count": len(removed),
            "moved_count": len(moved), "modified_count": len(modified),
            "unchanged_count": unchanged}


def attribute_change(prev_env: dict[str, Any], cur_env: dict[str, Any]) -> list[str]:
    """재현성 입력 차이로 변경 원인 귀속. 빈 목록이면 '동일 입력'."""
    causes: list[str] = []

    def _n(env: dict[str, Any], k: str) -> str:
        return str(env.get(k) or "")

    if _n(prev_env, "commit") != _n(cur_env, "commit"):
        causes.append("code")
    if _n(prev_env, "ruleset") != _n(cur_env, "ruleset"):
        causes.append("ruleset")
    if _n(prev_env, "model") != _n(cur_env, "model") or _n(prev_env, "tool") != _n(cur_env, "tool"):
        causes.append("ai")
    return causes


def summarize_diff(prev_env: dict[str, Any], cur_env: dict[str, Any],
                   prev_findings: list[dict[str, Any]], cur_findings: list[dict[str, Any]]) -> dict[str, Any]:
    """두 스캔의 완전한 비교 결과 — 원인·diff·비결정성 판정 포함."""
    d = diff_findings(prev_findings, cur_findings)
    causes = attribute_change(prev_env, cur_env)
    # 의미 있는 변화 = 신규·제거·심각도변경(줄만 이동한 moved 는 양성 이동이라 제외).
    changed = d["new_count"] > 0 or d["removed_count"] > 0 or d["modified_count"] > 0
    # 입력이 같은데(같은 signature) 결과가 다르면 비결정성 — 감사 신뢰상 경고.
    same_input = not causes
    nondeterministic = bool(same_input and changed)
    return {
        "prev": {k: prev_env.get(k) for k in ("commit", "scanner", "ruleset", "model", "tool", "input_signature")},
        "cur": {k: cur_env.get(k) for k in ("commit", "scanner", "ruleset", "model", "tool", "input_signature")},
        "diff": d,
        "causes": causes,               # ["code","ruleset","ai"] 부분집합, 빈값=동일 입력
        "changed": changed,
        "same_input": same_input,
        "nondeterministic": nondeterministic,
    }


# ── 스캔 소속(N2) — 작업 큐 건수와 '변경 비교'가 함께 쓰는 단일 기준 ─────────────────────
# finding(alert) id 는 내용 해시라 재스캔에서 같은 결함이 다시 나오면 같은 행이 덮어써지고
# _provenance.scan_time 이 그 스캔 시각으로 갱신된다. → "최신 스캔에 있던 finding" = 그 레포에서
# scan_time 이 가장 늦은 행들. 이전 스캔에만 있던 행은 옛 scan_time 으로 남는다(삭제 안 함).
SUPERSEDED = "superseded"   # 트리아지 상태: 새 스캔으로 대체됨(조치 완료가 아니다 — 고쳐졌는지 모른다)


def scan_of(alert: Any) -> tuple[str, str]:
    """code_review alert 의 (repo, scan_time). 출처가 없으면 빈 문자열."""
    rp = getattr(alert, "raw_payload", None)
    prov = rp.get("_provenance") if isinstance(rp, dict) else None
    prov = prov if isinstance(prov, dict) else {}
    return str(prov.get("repo") or ""), str(prov.get("scan_time") or "")


def latest_scan_findings(alerts: Any) -> list[Any]:
    """레포별 **최신 스캔**에 속한 code_review alert 만 돌려준다.

    레포를 모르는 finding 은 같은 대상의 재스캔인지 알 수 없으므로 전부 남긴다(줄이지 않는다).
    scan_time 은 서버가 찍는 UTC ISO 문자열이라 문자열 비교가 곧 시간 비교다.
    shortcut: 최신 스캔이 0건이면 행이 없어 그 전 스캔이 최신으로 보인다 — 인제스트 때
    supersede 가 그 행들을 대체 처리하므로 건수에서는 빠진다(supersede 이전 데이터만 해당).
    """
    cr = [a for a in alerts if getattr(a, "source", "") == "code_review"]
    latest: dict[str, str] = {}
    for a in cr:
        repo, ts = scan_of(a)
        if repo and ts > latest.get(repo, ""):
            latest[repo] = ts
    return [a for a in cr if not scan_of(a)[0] or scan_of(a)[1] == latest.get(scan_of(a)[0], "")]


def supersede_previous_scans(alerts: Any, triage: dict[str, dict[str, Any]], repo: str | None,
                             current_ids: set[str], *, scan_ref: str, now_iso: str) -> tuple[list[str], list[str]]:
    """새 스캔 인제스트 후 호출 — 같은 레포의 이전 스캔에만 있던 미조치 finding 을 superseded 로.

    - 사람이 이미 분류한 건(reviewing/resolved 등)은 건드리지 않는다. pending(또는 기록 없음)만 대상.
    - 이번 스캔에 다시 나온 superseded 건은 pending 으로 되살린다.
    - 삭제·자동 해결 없음. 같은 스캔을 다시 보내면 바뀌는 게 없다(멱등).
    triage 를 제자리 수정하고 (대체된 id, 되살린 id) 를 돌려준다 — 영속·감사 기록은 호출자 몫.
    """
    def _set(aid: str, status: str) -> None:
        entry = triage.setdefault(aid, {})
        prev = entry.get("status", "pending")
        entry["status"] = status
        entry["updated_at"] = now_iso
        entry["changed_by"] = "system"
        entry.setdefault("history", []).append({
            "from_status": prev, "to_status": status, "analyst": "", "note": f"code review scan {scan_ref}",
            "changed_by": "system", "changed_at": now_iso})

    reactivated = [aid for aid in sorted(current_ids) if (triage.get(aid) or {}).get("status") == SUPERSEDED]
    for aid in reactivated:
        _set(aid, "pending")
    superseded: list[str] = []
    if repo:   # 레포를 모르면 '같은 레포의 이전 스캔'이라 말할 수 없다
        for a in alerts:
            if getattr(a, "source", "") != "code_review" or scan_of(a)[0] != repo or a.alert_id in current_ids:
                continue
            if (triage.get(a.alert_id) or {}).get("status", "pending") == "pending":
                _set(a.alert_id, SUPERSEDED)
                superseded.append(a.alert_id)
    return superseded, reactivated
