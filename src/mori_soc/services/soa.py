"""SoA — ISO/IEC 27001 적용선언서 (Statement of Applicability, clause 6.1.3 d) 생성.

MORI다움: 새 데이터를 만들지 않고 **이미 있는 것**(카탈로그 iso27001 통제 + control_status 런타임 이행상태/해당없음/사유
+ 통제별 증적 기록)만 조립해 심사 필수 산출물 SoA를 낸다. 색은 팔레트(흰/검/노/빨/초/파)만 쓴다.

읽는 법(정직한 표시):
- **이행 상태**는 담당자가 통제 상태를 정했을 때만 "이행 · 부분 이행 · 미이행"이다. 아무도 정하지 않은 통제는
  "미평가"다 — 예전엔 이것이 "Planned"로 찍혀, 전 통제가 계획이 서 있는 것처럼 보였다(QA 2026-12-19).
  개선 계획이나 기한을 적어 둔 통제만 "계획됨"이다.
- **증적**은 이행 상태와 다른 축이다(ADR-0003 · check_evidence). 증적 기록이 있어도 이행 상태가 저절로 바뀌지 않는다 —
  "증적 기록" 열에 따로 적는다(최신 · 오래됨 · 없음). "증적 소스 지정"은 카탈로그에 소스가 적혀 있다는 뜻일 뿐이다.
- **근거**는 담당자가 적은 사유 → 카탈로그의 통제 의도 → ISMS-P 대응 관계 순으로 채우고, 아무것도 없으면
  "근거 미작성"이라고 적는다(예전엔 "Adopted as a baseline control." 한 문장이 반복됐다).
"""
from __future__ import annotations

import io
from typing import Any

from mori_soc.services.csv_export import safe_writer
from mori_soc.services.labels import status_label

_NOT_APPLICABLE = "해당없음"
# control_status.status(저장 값) → 이행 상태 코드. 값이 없거나 "미정"이면 not_assessed(계획·기한이 있으면 planned).
_IMPL_CODE = {"이행": "implemented", "부분이행": "partial", "미이행": "not_implemented", "해당없음": "na"}
# 이행 상태 코드 → (한국어, English)
IMPL_LABELS: dict[str, tuple[str, str]] = {
    "implemented": ("이행", "Implemented"), "partial": ("부분 이행", "Partially implemented"),
    "not_implemented": ("미이행", "Not implemented"), "planned": ("계획됨", "Planned"),
    "not_assessed": ("미평가", "Not assessed"), "na": ("해당 없음", "N/A"),
}
_NO_JUSTIFICATION = ("근거 미작성", "Justification not written")
_NOT_IN_SCOPE = ("인증 범위에 해당하지 않음", "Not applicable to the scope.")


def _en(lang: str) -> bool:
    return lang == "en"


def _mapping_notes(catalog: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """ISO 통제 id → 그 통제에 대응하는 ISMS-P 항목들(카탈로그 mappings). 근거가 비었을 때의 대체 문구."""
    out: dict[str, list[dict[str, str]]] = {}
    for m in catalog.get("mappings") or []:
        for iso in m.get("iso27001") or []:
            out.setdefault(str(iso), []).append({"isms_p": str(m.get("isms_p") or ""),
                                                 "ko": str(m.get("note_ko") or ""), "en": str(m.get("note_en") or "")})
    return out


def build_soa_rows(catalog: dict[str, Any],
                   control_status: dict[str, dict[str, Any]] | None = None,
                   evidence_by_control: dict[str, list[dict[str, Any]]] | None = None,
                   now_iso: str | None = None) -> list[dict[str, Any]]:
    """ISO 27001 통제별 SoA 행 목록(A.5.1 순 정렬).

    적용여부: status == '해당없음' → 제외(applicable False), 그 외 → 포함(True).
    evidence_by_control: 통제 id → 증적 기록(참고 기록 제외 — 지표 스냅샷 evidence.by_control). 주면 증적 상태를 싣는다.
    """
    from mori_soc.services.evidence_freshness import compute_freshness
    from mori_soc.util import now_iso as _now_iso

    status_map = control_status or {}
    evidence = evidence_by_control or {}
    notes = _mapping_notes(catalog)
    now = now_iso or _now_iso()
    rows: list[dict[str, Any]] = []
    for c in catalog.get("controls", []):
        if c.get("framework") != "iso27001":
            continue
        cid = c.get("id", "")
        st = status_map.get(cid, {}) or {}
        raw = str(st.get("status", "") or "").strip()
        applicable = raw != _NOT_APPLICABLE
        plan, due = str(st.get("improvement_plan", "") or "").strip(), str(st.get("due_date", "") or "").strip()
        impl = _IMPL_CODE.get(raw) or ("planned" if (plan or due) else "not_assessed")
        reason = str(st.get("exception_reason", "") or "").strip()
        mapped = notes.get(str(cid), [])
        if reason:
            just_ko = just_en = reason
            source = "declared"
        elif not applicable:
            just_ko, just_en = _NOT_IN_SCOPE
            source = "none"
        elif c.get("intent_ko") or c.get("intent_en"):
            just_ko = c.get("intent_ko") or c.get("intent_en") or ""
            just_en = c.get("intent_en") or c.get("intent_ko") or ""
            source = "intent"
        elif mapped:
            ids = ", ".join(m["isms_p"] for m in mapped if m["isms_p"])
            just_ko = f"ISMS-P {ids} 에 대응 — " + "; ".join(m["ko"] for m in mapped if m["ko"])
            just_en = f"Maps to ISMS-P {ids}: " + "; ".join(m["en"] for m in mapped if m["en"])
            source = "mapping"
        else:
            just_ko, just_en = _NO_JUSTIFICATION
            source = "none"
        fresh = compute_freshness(list(evidence.get(str(cid), [])), now)
        rows.append({
            "id": cid,
            "title": c.get("title_en") or c.get("title_ko") or "",
            "title_ko": c.get("title_ko") or c.get("title_en") or "",
            "title_en": c.get("title_en") or c.get("title_ko") or "",
            "applicable": applicable,
            "impl": impl,                                   # 코드 — 표시 문구는 IMPL_LABELS
            "impl_status": IMPL_LABELS[impl][1],            # 영문 문구(API 호환)
            "due_date": due,
            "justification": just_en, "justification_ko": just_ko, "justification_en": just_en,
            "justification_source": source,                 # declared | intent | mapping | none
            "owner": str(st.get("owner", "") or ""),
            "evidence_sources": c.get("evidence_sources") or [],
            "reviewed": c.get("status") == "reviewed",
            # 증적 기록(이행 상태와 다른 축): fresh = 기준일 안의 기록이 있음, stale = 기록은 있으나 오래됨, none = 없음
            "evidence_state": "none" if not fresh["count"] else ("stale" if fresh["stale"] else "fresh"),
            "evidence_records": fresh["count"],
            "evidence_last": str(fresh["last_collected"] or "")[:10],
        })
    rows.sort(key=lambda r: _sortkey(r["id"]))
    return rows


def soa_summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total": len(rows),
        "applicable": sum(1 for r in rows if r["applicable"]),
        "excluded": sum(1 for r in rows if not r["applicable"]),
        "implemented": sum(1 for r in rows if r.get("impl") == "implemented" or r.get("impl_status") == "Implemented"),
        # 적용 통제 가운데 아무도 이행 상태를 정하지 않은 수 — 0 이 될 때까지 SoA 는 초안이다
        "not_assessed": sum(1 for r in rows if r.get("impl") == "not_assessed"),
        "planned": sum(1 for r in rows if r.get("impl") == "planned"),
        # 카탈로그에 증적 소스가 적힌 통제 수(초안 포함) — metrics.DEFINITIONS["evidence_source_mapped"]
        "evidence_wired": sum(1 for r in rows if r["evidence_sources"]),
        "evidence_wired_reviewed": sum(1 for r in rows if r["evidence_sources"] and r["reviewed"]),
        # 증적 기록이 실제로 있는 통제 수(그중 기준일 안의 것) — "소스 지정"과 다른 숫자다
        "evidence_recorded": sum(1 for r in rows if r.get("evidence_records")),
        "evidence_fresh": sum(1 for r in rows if r.get("evidence_state") == "fresh"),
    }


def _impl_text(r: dict[str, Any], lang: str) -> str:
    ko, en = IMPL_LABELS.get(r.get("impl") or "not_assessed", IMPL_LABELS["not_assessed"])
    text = en if _en(lang) else ko
    if r.get("impl") == "planned" and r.get("due_date"):
        text += f" ({'due' if _en(lang) else '기한'} {r['due_date']})"
    return text


def _evidence_text(r: dict[str, Any], lang: str) -> str:
    state, n = r.get("evidence_state") or "none", int(r.get("evidence_records") or 0)
    label = status_label("evidence_state", state, lang)
    if state == "none":
        return label
    last = str(r.get("evidence_last") or "")
    if _en(lang):
        return f"{label} · {n} record{'s' if n != 1 else ''}" + (f" · latest {last}" if last else "")
    return f"{label} · {n}건" + (f" · 최근 {last}" if last else "")


_HEADERS = {
    "ko": ["통제", "제목", "적용", "이행 상태", "근거", "담당자", "증적 소스 지정", "증적 기록", "카탈로그 검토"],
    "en": ["Control", "Title", "Applicable", "Implementation", "Justification", "Owner",
           "Evidence sources (designated)", "Evidence records", "Catalogue review"],
}


def _csv_row(r: dict[str, Any], lang: str) -> list[Any]:
    en = _en(lang)
    return [
        r["id"], r.get("title_en" if en else "title_ko") or r.get("title", ""),
        status_label("bool", bool(r["applicable"]), lang), _impl_text(r, lang),
        r.get("justification_en" if en else "justification_ko") or r.get("justification", ""),
        r["owner"], ", ".join(r["evidence_sources"]), _evidence_text(r, lang),
        status_label("catalog", "reviewed" if r["reviewed"] else "draft", lang),
    ]


def soa_to_csv(rows: list[dict[str, Any]], lang: str = "ko") -> str:
    """SoA CSV (BOM 없이; 라우트에서 BOM 부착). 머리글 · 값은 ``lang`` 한 언어."""
    buf = io.StringIO()
    w = safe_writer(buf)
    w.writerow(_HEADERS["en" if _en(lang) else "ko"])
    for r in rows:
        w.writerow(_csv_row(r, lang))
    return buf.getvalue()


def summary_line(summary: dict[str, int], lang: str = "ko") -> str:
    """SoA 요약 한 줄 — 이행 · 미평가를 함께, 증적은 "소스 지정"과 "기록"을 나눠 적는다."""
    s = summary
    if _en(lang):
        return (f"Controls {s['total']} · applicable {s['applicable']} · excluded {s['excluded']} · "
                f"implemented {s['implemented']} · planned {s.get('planned', 0)} · not assessed {s.get('not_assessed', 0)} · "
                f"evidence source designated {s['evidence_wired']} · evidence recorded {s.get('evidence_recorded', 0)}")
    return (f"통제 {s['total']} · 적용 {s['applicable']} · 제외 {s['excluded']} · 이행 {s['implemented']} · "
            f"계획됨 {s.get('planned', 0)} · 미평가 {s.get('not_assessed', 0)} · "
            f"증적 소스 지정 {s['evidence_wired']} · 증적 기록 있음 {s.get('evidence_recorded', 0)}")


def soa_to_pdf(rows: list[dict[str, Any]], summary: dict[str, int] | None = None, lang: str = "ko") -> bytes:
    """SoA PDF (ISO 27001 적용선언서) — A4 가로, 표는 쪽 너비에 맞추고 끝에 작성 · 검토 · 승인 확인란."""
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, Spacer

    from mori_soc.services.pdf import (
        PALETTE,
        doc_meta_line,
        esc,
        fit_col_widths,
        get_pdf_font,
        new_doc,
        pdf_table,
        signoff_block,
    )
    from mori_soc.util import now_iso

    en = _en(lang)
    font = get_pdf_font()
    styles = getSampleStyleSheet()
    black = colors.HexColor(PALETTE["black"])
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontName=font, fontSize=15, leading=19,
                        spaceAfter=2, textColor=black, alignment=0)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName=font, fontSize=9, leading=12,
                          textColor=black)
    summary = summary or soa_summary(rows)
    title = ("Statement of Applicability (ISO/IEC 27001 Annex A)" if en
             else "적용선언서 (ISO/IEC 27001 부속서 A)")
    buf = io.BytesIO()
    doc = new_doc(buf, landscape_mode=True, margin_mm=12.0, title=title)
    story: list[Any] = [
        Paragraph(esc(title), h1),
        Paragraph(esc(doc_meta_line(now_iso(), lang=lang)), body),
        Paragraph(esc(summary_line(summary, lang)), body),
        Spacer(1, 6),
    ]
    all_headers = _HEADERS["en" if en else "ko"]
    keep = [0, 1, 2, 3, 7, 4, 5]   # 통제 · 제목 · 적용 · 이행 상태 · 증적 기록 · 근거 · 담당자
    header = [all_headers[i] for i in keep]
    table_rows = [[_csv_row(r, lang)[i] for i in keep] for r in rows]
    widths = fit_col_widths(header, table_rows, doc.width, font=font, max_share=0.36)
    story.append(pdf_table(header, table_rows, widths, font=font))
    story.append(KeepTogether([Spacer(1, 6 * mm), signoff_block(lang, total_width=doc.width, font=font)]))
    doc.build(story)
    return buf.getvalue()


def _sortkey(cid: str):
    parts = cid.replace("A.", "").split(".")
    out = []
    for p in parts:
        try:
            out.append(int(p))
        except ValueError:
            out.append(0)
    return out
