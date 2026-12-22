"""통제 카탈로그(Phase 2) 로더 + 트리/커버리지 빌더 + DB 싱크.

.. deprecated:: v0.6
   **런타임 정본은 governance 모델(`gov_*`)이다**(ADR-0001). 이 모듈과
   ``mori_soc/data/controls_catalog.json`` 은 두 가지 역할로만 남는다.

   1. governance 에 아직 아무것도 import 되지 않은 환경의 **폴백**
   2. 콘텐츠 패키지(``controls/*.yaml``)를 governance 로 넣기 전의 **적재 소스**

   조회 경로는 ``services/governance_catalog_adapter`` 를 거친다. 이 모듈은 점차 얇아지고
   v0.7 에 폐기 예정이므로 **새 기능을 여기에 추가하지 않는다**. 구 테이블
   (schema 007/009/011)은 v0.7 까지 존치한다(ADR-0002).

정본은 ``controls/*.yaml``, 런타임은 패키지 내부 JSON 아티팩트
(``mori_soc/data/controls_catalog.json``, ``controls/_build_catalog_json.py`` 생성)를
stdlib json 으로 읽는다 — 이미지에 PyYAML 이 없어도 동작.

- :func:`load_catalog` — JSON 로드(캐시)
- :func:`build_tree` — framework→domain→section→controls 트리 + 커버리지(lite/full)
- :func:`sync_catalog_to_db` — schema/007 테이블로 upsert(기동 시 최선노력 호출)
"""
from __future__ import annotations

import io
import json
import pathlib
from datetime import datetime, timezone
from typing import Any

from mori_soc.services.csv_export import safe_writer

_DATA_PATH = pathlib.Path(__file__).resolve().parent.parent / "data" / "controls_catalog.json"

# lite = MORI 코어 + Zabbix + Trivy / full = + Wazuh·Fleet·Loki (README 로드맵 기준)
_LITE_SOURCES = {"zabbix", "trivy", "mori"}
_FULL_SOURCES = {"zabbix", "trivy", "mori", "wazuh", "fleet", "loki"}

_cache: dict[str, Any] | None = None


def load_catalog() -> dict[str, Any]:
    """카탈로그 JSON 을 로드(프로세스 캐시). 파일이 없으면 빈 카탈로그."""
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            _cache = {"meta": {}, "controls": [], "mappings": [], "defects": []}
    return _cache


# M2-8: 정본 카탈로그 편집 필드(오버레이 upsert 레코드가 base 통제를 덮어쓰는 키들).
_OVERLAY_FIELDS = (
    "framework", "version", "domain", "section", "title_ko", "title_en",
    "intent_ko", "intent_en", "evidence_hint_ko", "evidence_hint_en",
    "evidence_sources", "tags", "status",
)


def merge_edits(catalog: dict[str, Any], edits: dict[str, dict[str, Any]] | None) -> dict[str, Any]:
    """base 카탈로그 위에 admin 편집/NLP 오버레이(``edits``)를 병합한 새 카탈로그.

    op='delete' 는 base 통제를 숨기고, op='upsert' 는 기존 통제를 덮어쓰거나 새 통제를
    추가한다. base(``controls/*.yaml``)는 건드리지 않아 재싱크에도 오버레이가 유지된다.
    """
    if not edits:
        return catalog
    base = list(catalog.get("controls", []))
    by_id = {c.get("id"): c for c in base}
    deleted: set[str] = set()
    for cid, e in edits.items():
        if not cid:
            continue
        if e.get("op") == "delete":
            deleted.add(cid)
            continue
        merged = dict(by_id.get(cid, {}))
        merged["id"] = cid
        for f in _OVERLAY_FIELDS:
            if f in e and e.get(f) not in (None, ""):
                merged[f] = e.get(f)
        merged.setdefault("framework", "custom")
        merged["_origin"] = e.get("origin", "manual")
        merged["_edited"] = True
        by_id[cid] = merged
    controls = [c for cid, c in by_id.items() if cid not in deleted]
    return {**catalog, "controls": controls}


def _coverage(controls: list[dict], sources: set[str]) -> dict[str, Any]:
    """검토 완료(reviewed) 통제 중 ``sources`` 로 증적 소스가 지정된 통제 비율 — 초안은 소스가 적혀 있어도 세지 않는다."""
    total = len(controls)
    covered = sum(1 for c in controls
                  if str(c.get("status", "draft")) == "reviewed" and set(c.get("evidence_sources") or []) & sources)
    pct = round(covered / total * 100, 1) if total else 0.0
    # 어떤 소스 집합으로 센 숫자인지 같이 싣는다 — lite/full 두 숫자의 차이를 화면에서 설명(B19)
    return {"total": total, "covered": covered, "pct": pct, "sources": sorted(sources)}


# 통제 성숙도(#46) — 194개를 수기 라벨링하지 않고 기존 신호에서 도출한다.
# 오름차순: draft(미검토) < reviewed(검토됨) < mapped(교차프레임워크 매핑) < auto_evidence(MORI 자동증적).
_MATURITY_ORDER = ("draft", "reviewed", "mapped", "auto_evidence")


def mapped_control_ids(catalog: dict[str, Any]) -> set[str]:
    """cross-framework 매핑에 등장하는 통제 id 집합(isms_p + iso27001)."""
    ids: set[str] = set()
    for m in catalog.get("mappings", []) or []:
        if m.get("isms_p"):
            ids.add(str(m["isms_p"]))
        for x in m.get("iso27001", []) or []:
            ids.add(str(x))
    return ids


def control_maturity_level(control: dict[str, Any], mapped_ids: set[str], auto_ids: set[str]) -> str:
    """한 통제의 성숙도 레벨을 '달성한 최고 신호'로 도출.

    auto_evidence(MORI 자동증적 대상)는 검토 상태와 무관하게 최상위 — 실제로 증적이
    자동 수집되는 상태가 가장 성숙하기 때문. 그 아래로 mapped > reviewed > draft.
    """
    cid = str(control.get("id"))
    if cid in auto_ids:
        return "auto_evidence"
    if str(control.get("status")) != "reviewed":
        return "draft"
    if cid in mapped_ids:
        return "mapped"
    return "reviewed"


def maturity_summary(auto_ids: set[str] | None = None,
                     catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    """레벨별 통제 수 + 각 통제의 레벨. auto_ids = MORI 자동증적 통제 id 집합."""
    cat = catalog or load_catalog()
    mapped = mapped_control_ids(cat)
    auto = set(auto_ids or ())
    controls = cat.get("controls", []) or []
    per: list[dict[str, str]] = []
    counts = dict.fromkeys(_MATURITY_ORDER, 0)
    for c in controls:
        lvl = control_maturity_level(c, mapped, auto)
        counts[lvl] += 1
        per.append({"id": str(c.get("id")), "maturity": lvl})
    return {"order": list(_MATURITY_ORDER), "levels": counts,
            "total": len(controls), "controls": per}


def _head_counts(controls: Any) -> dict[str, int]:
    """트리 머리 숫자 — 검토 완료 + 증적 소스 / 초안인데 증적 소스 / 전체(화면이 세지 않게 서버가 싣는다)."""
    out = {"reviewed_mapped": 0, "draft_mapped": 0, "total": 0}
    for c in controls:
        out["total"] += 1
        if c["mapped"]:
            out["reviewed_mapped" if c["status"] == "reviewed" else "draft_mapped"] += 1
    return out


def build_tree(catalog: dict[str, Any] | None = None,
               connected_sources: set[str] | None = None) -> dict[str, Any]:
    """UI용 트리 + 커버리지 요약을 만든다."""
    cat = catalog or load_catalog()
    controls = cat.get("controls", [])

    frameworks: dict[str, dict[str, Any]] = {}
    for c in controls:
        fw = c.get("framework", "?")
        dom = c.get("domain", "") or "(기타)"
        sec = c.get("section", "") or dom
        fnode = frameworks.setdefault(fw, {"framework": fw, "domains": {}})
        dnode = fnode["domains"].setdefault(dom, {"domain": dom, "sections": {}})
        snode = dnode["sections"].setdefault(sec, {"section": sec, "controls": []})
        snode["controls"].append({
            "id": c.get("id"),
            "title_ko": c.get("title_ko", ""),
            "title_en": c.get("title_en", ""),
            "evidence_sources": c.get("evidence_sources") or [],
            "status": c.get("status", "draft"),
            "mapped": bool(c.get("evidence_sources")),
        })

    # dict → 정렬된 list
    def _sort_key(cid: str):
        parts = []
        for p in str(cid).replace("A.", "").split("."):
            parts.append(int(p) if p.isdigit() else p)
        return parts

    # 알려진 프레임워크 먼저, 그 외(custom·법령 임포트 등)는 뒤에 알파벳순으로.
    known = ("isms-p", "iso27001")
    ordered = [fw for fw in known if fw in frameworks] + sorted(
        fw for fw in frameworks if fw not in known)
    tree = []
    for fw in ordered:
        fnode = frameworks[fw]
        domains = []
        for dnode in fnode["domains"].values():
            sections = []
            for snode in dnode["sections"].values():
                snode["controls"].sort(key=lambda x: _sort_key(x["id"]))
                sections.append(snode)
            domains.append({"domain": dnode["domain"], "sections": sections,
                            "counts": _head_counts(c for s in sections for c in s["controls"])})
        tree.append({"framework": fw, "domains": domains,
                     "counts": _head_counts(c for d in domains for s in d["sections"] for c in s["controls"])})

    # 카탈로그 검토 진척도(정직성): reviewed vs draft. 커버리지 %는 reviewed+증적 소스 지정
    # 통제만 집계하고(_coverage), 전체 중 몇 %가 실제 검토됐는지를 별도로 노출한다.
    total = len(controls)
    reviewed = sum(1 for c in controls if str(c.get("status", "draft")) == "reviewed")
    coverage: dict[str, Any] = {
        "lite": _coverage(controls, _LITE_SOURCES),
        "full": _coverage(controls, _FULL_SOURCES),
        "review": {
            "reviewed": reviewed,
            "draft": total - reviewed,
            "total": total,
            "pct": round(reviewed / total * 100, 1) if total else 0.0,
        },
    }
    if connected_sources is not None:
        # 화면의 "커버리지" — 이 환경에서 **지금 보고 중인** 소스(+ MORI 자체 기록)로 센 값. lite · full 은 고정된 소스 묶음으로
        # 센 값이라, full 은 연결하지 않은 소스까지 쳐서 검토율과 같아지곤 했다(QA: 24.2% · 29.9% · 29.9% 가 따로 뜸).
        coverage["connected"] = _coverage(controls, set(connected_sources))
    return {"meta": cat.get("meta", {}), "coverage": coverage, "tree": tree}


# 증적 소스 → UI 라벨/딥링크 탭
_SOURCE_META: dict[str, dict[str, str]] = {
    "trivy": {"ko": "Trivy 취약점", "en": "Trivy vulnerabilities", "tab": "compliance"},
    "zabbix": {"ko": "Zabbix 경보·자산", "en": "Zabbix alerts & assets", "tab": "triage"},
    "wazuh": {"ko": "Wazuh 탐지", "en": "Wazuh detections", "tab": "triage"},
    "fleet": {"ko": "Fleet 자산", "en": "Fleet assets", "tab": "assets"},
    "loki": {"ko": "Loki 로그", "en": "Loki logs", "tab": "assets"},
    "mori": {"ko": "MORI 운영 기록", "en": "MORI operational records", "tab": "incidents"},
}


# 통제별로 근거가 되는 MORI 운영 기록 종류. 여기 없는 통제는 mori 근거가 없다("증적 없음") —
# 전체 건수 요약(인시던트 N · 감사이벤트 N)은 어느 통제의 증적도 아니다.
MORI_RECORD_KINDS: dict[str, tuple[str, ...]] = {
    "1.3.1": ("vuln_actions", "action_plans"),   # 보호대책 구현 — 취약점 조치 기록·조치 계획
    "1.4.2": ("control_status",),                # 관리체계 점검 — 통제 이행 상태 점검 기록
    "2.5.1": ("accounts", "account_approvals"),  # 사용자 계정 관리 — 수집 계정 현황 · 계정 승인 대장
    "2.5.5": ("privileged_accounts",),           # 특수 계정 및 권한 관리 — 특권 계정 · 미승인 sudo
    "2.5.6": ("account_findings", "account_approvals"),   # 접근권한 검토 — 대사 결과 · 승인(검토) 대장
    # 2.5.2(식별) · 2.5.3(인증)은 맞는 데이터(계정 유일성 · 인증 정책)를 MORI 가 수집하지 않아 매핑하지 않는다
    "2.11.1": ("incidents",),                    # 사고 예방 및 대응체계
    "2.11.5": ("incidents",),                    # 사고 대응 및 복구
    "A.5.18": ("account_approvals",),
    "A.8.2": ("account_approvals",),
    "A.5.25": ("incidents",),
    "A.5.26": ("incidents",),
}
SOURCE_CONNECTED = "connected"          # 근거로 쓸 수 있음(0건 포함)
SOURCE_NOT_COLLECTED = "not_collected"  # 소스 미연결 — 수치 없음
SOURCE_ERROR = "error"                  # 수집 오류·오래된 데이터 — 0건으로 취급하지 않음
SOURCE_NO_RECORDS = "no_records"        # mori: 이 통제와 관련된 운영 기록 없음


def source_metric(control_id: str, source: str, metrics: dict[str, Any]) -> dict[str, Any]:
    """한 통제의 한 소스 근거(요약·건수·state). mori 는 통제별 매핑 기록만 센다."""
    if source != "mori":
        return metrics.get(source) or {}
    kinds = metrics.get("mori_kinds") or {}
    parts = [kinds[k] for k in MORI_RECORD_KINDS.get(control_id, ()) if (kinds.get(k) or {}).get("count")]
    if not parts:
        return {"count": 0, "state": SOURCE_NO_RECORDS, "breakdown": [], "more": 0,
                "summary_ko": "관련 운영 기록 없음 — 증적 없음",
                "summary_en": "No related operational records — no evidence"}
    return {"count": sum(x["count"] for x in parts), "state": SOURCE_CONNECTED,
            "summary_ko": " · ".join(x.get("summary_ko") or f"{x['ko']} {x['count']}건" for x in parts),
            "summary_en": " · ".join(x.get("summary_en") or f"{x['count']} {x['en']}" for x in parts),
            "breakdown": [r for x in parts for r in x.get("breakdown") or []],
            "more": sum(x.get("more", 0) for x in parts)}


def build_control_detail(control_id: str, gaps: dict[str, Any] | None = None,
                         metrics: dict[str, Any] | None = None,
                         catalog: dict[str, Any] | None = None,
                         evidence_records: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """한 통제의 증적 상세 — 통제 + 크로스매핑 + 관련 결함 + **라이브 실증적** + **수기 증적**.

    evidence mapper: 통제를 그 증적 소스·매핑·심사 결함으로 연결하고, ``metrics``
    (소스별 실데이터 집계)를 붙여 "매핑됨"을 넘어 "지금 이만큼의 실증적이 있다"를
    보여준다. 결함의 ``mori_signal`` 은 대시보드 evidence-gaps 카운트(gaps)와 이어붙인다.
    ``catalog`` 를 주면(오버레이 병합본) 그것을, 아니면 base 카탈로그를 쓴다.
    ``evidence_records`` 는 이 통제에 문서화된 수기 증적 목록.
    """
    cat = catalog or load_catalog()
    control = next((c for c in cat.get("controls", []) if c.get("id") == control_id), None)
    if control is None:
        return None

    metrics = metrics or {}
    evidence_live: list[dict[str, Any]] = []
    for s in control.get("evidence_sources") or []:
        meta = _SOURCE_META.get(s, {})
        m = source_metric(control_id, s, metrics)
        evidence_live.append({
            "source": s, "label_ko": meta.get("ko", s), "label_en": meta.get("en", s),
            "tab": meta.get("tab", ""), "state": m.get("state", ""),
            "summary_ko": m.get("summary_ko", ""), "summary_en": m.get("summary_en", ""),
            "count": m.get("count"),
            "breakdown": m.get("breakdown") or [], "more": m.get("more", 0),
        })

    mapped: list[dict[str, Any]] = []
    by_id = {c.get("id"): c for c in cat.get("controls", [])}
    for m in cat.get("mappings", []):
        peers: list[str] = []
        if m.get("isms_p") == control_id:
            peers = list(m.get("iso27001") or [])
        elif control_id in (m.get("iso27001") or []):
            peers = [m.get("isms_p")]
        for pid in peers:
            peer = by_id.get(pid, {})
            mapped.append({
                "id": pid, "title_ko": peer.get("title_ko", ""), "title_en": peer.get("title_en", ""),
                "relation": m.get("relation", "related"),
                "note_ko": m.get("note_ko", ""), "note_en": m.get("note_en", ""),
            })

    gap_map = (gaps or {})
    defects: list[dict[str, Any]] = []
    for d in cat.get("defects", []):
        if control_id in (d.get("controls") or []):
            sig = d.get("mori_signal", "")
            defects.append({**d, "gap_count": gap_map.get(sig) if sig else None})

    manual = sorted(evidence_records or [],
                    key=lambda r: str(r.get("collected_at") or r.get("created_at") or ""), reverse=True)
    return {"control": control, "mapped_to": mapped, "defects": defects,
            "evidence_live": evidence_live, "evidence_records": manual,
            "generated_at": datetime.now(tz=timezone.utc).isoformat()}


def control_evidence_pdf(control_id: str, gaps: dict[str, Any] | None = None,
                         metrics: dict[str, Any] | None = None,
                         catalog: dict[str, Any] | None = None,
                         evidence_records: list[dict[str, Any]] | None = None,
                         lang: str = "ko") -> bytes | None:
    """통제 증적 팩 PDF (reportlab). 통제 미존재 시 None. lang(ko/en)으로 UI 언어를 따른다."""
    detail = build_control_detail(control_id, gaps=gaps, metrics=metrics,
                                  catalog=catalog, evidence_records=evidence_records)
    if detail is None:
        return None
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("reportlab not installed; PDF output unavailable") from exc
    from mori_soc.services.pdf import get_pdf_font as _get_pdf_font

    c = detail["control"]
    # UI 언어(ko/en)를 따라 단일 언어로 렌더 — 라벨은 맵, 콘텐츠는 pick 로 선택.
    _en = str(lang).lower() == "en"

    def pick(ko: Any, en: Any) -> str:
        return str((en or ko) if _en else (ko or en) or "")
    LB = {
        "intent": "Intent" if _en else "취지",
        "sources": "Evidence sources" if _en else "증적 소스",
        "not_wired": "not wired" if _en else "미연결",
        "live": "Live evidence (current)" if _en else "실증적 (현재)",
        "no_data": "no collected data" if _en else "수집 데이터 없음",
        "documented": "Documented evidence" if _en else "수기 증적",
        "xmap": "Cross-mapping" if _en else "크로스매핑",
        "defects": "Related defects" if _en else "관련 심사 결함",
        "fix": "Fix" if _en else "시정",
    }
    font = _get_pdf_font()
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontName=font, fontSize=16, leading=20, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName=font, fontSize=12, leading=16, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName=font, fontSize=9.5, leading=14)
    small = ParagraphStyle("small", parent=styles["Normal"], fontName=font, fontSize=8, leading=11, textColor=colors.grey)

    def esc(s: Any) -> str:
        return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=16 * mm, bottomMargin=14 * mm, title=f"MORI Evidence Pack {c.get('id')}")
    story: list[Any] = []
    fw = "ISMS-P 2023" if c.get("framework") == "isms-p" else "ISO 27001:2022"
    story.append(Paragraph(f"[{esc(c.get('id'))}] {esc(pick(c.get('title_ko'), c.get('title_en')))}", h1))
    story.append(Paragraph(f"{esc(pick(c.get('title_en'), c.get('title_ko')))} · {fw}", small))
    meta = " · ".join(x for x in [esc(c.get("domain")), esc(c.get("section")), f"status: {esc(c.get('status'))}"] if x)
    story.append(Paragraph(meta, small))

    if c.get("intent_ko") or c.get("intent_en"):
        story.append(Paragraph(LB["intent"], h2))
        story.append(Paragraph(esc(pick(c.get("intent_ko"), c.get("intent_en"))), body))

    story.append(Paragraph(LB["sources"], h2))
    srcs = ", ".join(c.get("evidence_sources") or []) or f"— ({LB['not_wired']})"
    story.append(Paragraph(esc(srcs), body))
    if c.get("evidence_hint_ko") or c.get("evidence_hint_en"):
        story.append(Paragraph(esc(pick(c.get("evidence_hint_ko"), c.get("evidence_hint_en"))), body))

    if detail.get("evidence_live"):
        story.append(Paragraph(LB["live"], h2))
        for e in detail["evidence_live"]:
            s = e.get("summary_ko") or f"— ({LB['no_data']})"
            story.append(Paragraph(f"• {esc(e.get('label_ko'))}: {esc(s)}", body))
            for row in (e.get("breakdown") or [])[:8]:
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {esc(row.get('label'))}: {esc(row.get('value'))}", small))
            if e.get("more"):
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;… +{esc(e.get('more'))}", small))

    if detail.get("evidence_records"):
        story.append(Paragraph(LB["documented"], h2))
        for r in detail["evidence_records"]:
            head = " · ".join(x for x in [esc(r.get("title")), esc(r.get("collected_at")),
                                          esc(r.get("collected_by"))] if x)
            story.append(Paragraph(f"• {head}", body))
            if r.get("body"):
                story.append(Paragraph(esc(r.get("body")), small))
            if r.get("reference"):
                story.append(Paragraph(f"↳ {esc(r.get('reference'))}", small))

    if detail["mapped_to"]:
        story.append(Paragraph(LB["xmap"], h2))
        rows = [["ID", "Title", "Relation"]]
        for m in detail["mapped_to"]:
            rows.append([esc(m["id"]), esc(pick(m.get("title_ko"), m.get("title_en"))), esc(m["relation"])])
        t = Table(rows, colWidths=[30 * mm, 110 * mm, 30 * mm])
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(t)

    if detail["defects"]:
        story.append(Paragraph(LB["defects"], h2))
        for d in detail["defects"]:
            gc = d.get("gap_count")
            if isinstance(gc, int):
                gc_txt = f"  · current evidence gap: {gc}" if _en else f"  · 현재 증적 공백: {gc}건"
            else:
                gc_txt = ""
            story.append(Paragraph(f"• [{esc(d.get('severity'))}] {esc(pick(d.get('title_ko'), d.get('title_en')))}{esc(gc_txt)}", body))
            fix = pick(d.get("fix_ko"), d.get("fix_en"))
            if fix:
                story.append(Paragraph(f"↳ {LB['fix']}: {esc(fix)}", small))

    story.append(Spacer(1, 10 * mm))
    _foot = (f"Generated {esc(detail['generated_at'][:19])} · MORI SOC control evidence pack "
             "(draft catalog v1 — verify against official notice)") if _en else (
             f"생성 {esc(detail['generated_at'][:19])} · MORI SOC 통제 증적 팩 "
             "(draft catalog v1 — 공식 고시 대비 검증 필요)")
    story.append(Paragraph(_foot, small))
    doc.build(story)
    return buf.getvalue()


def control_evidence_csv(control_id: str, gaps: dict[str, Any] | None = None,
                         metrics: dict[str, Any] | None = None,
                         catalog: dict[str, Any] | None = None,
                         evidence_records: list[dict[str, Any]] | None = None) -> str | None:
    """통제 증적 팩 CSV(라이브 증적 + 수기 증적 합본). 통제 미존재 시 None."""
    detail = build_control_detail(control_id, gaps=gaps, metrics=metrics,
                                  catalog=catalog, evidence_records=evidence_records)
    if detail is None:
        return None
    c = detail["control"]
    buf = io.StringIO()
    w = safe_writer(buf)
    w.writerow(["control_id", "title_ko", "title_en", "framework", "kind", "label",
                "detail", "collected_by", "collected_at", "reference"])
    cid, tko, ten = c.get("id", ""), c.get("title_ko", ""), c.get("title_en", "")
    fw = c.get("framework", "")
    for e in detail.get("evidence_live", []):
        w.writerow([cid, tko, ten, fw, "live", e.get("label_ko") or e.get("source", ""),
                    e.get("summary_ko") or "", "", "", ""])
        for row in e.get("breakdown", []) or []:
            w.writerow([cid, tko, ten, fw, "live-detail", row.get("label", ""),
                        row.get("value", ""), "", "", ""])
    for r in detail.get("evidence_records", []):
        kind = "auto" if r.get("source") == "auto" else "manual"
        w.writerow([cid, tko, ten, fw, kind, r.get("title", ""), r.get("body", ""),
                    r.get("collected_by", ""), r.get("collected_at", ""), r.get("reference", "")])
    for m in detail.get("mapped_to", []):
        w.writerow([cid, tko, ten, fw, "mapping", m.get("id", ""),
                    m.get("title_ko") or m.get("title_en") or "", "", "", m.get("relation", "")])
    return buf.getvalue()


# ── 증적 문서 (evidence document) — 통제 팩이 아니라 '증적'만 예쁘게 ──────────────
# doc 구조: {control:{id,title_ko,title_en,framework,intent_ko}, status, generated_at,
#           collector(내려받은 사람), sources:[...], inventory:[{hostname,ip,status,source}],
#           inventory_reason: "" | "no_inventory_source" | "no_hosts",
#           scan_hosts:[{hostname,open,critical,high}], live:[{label,summary}],
#           records:[{collected_at,kind,title,collected_by,reference,body}]}
# 읽는 법(QA 2026-12-19): 맨 위의 사람은 이 문서를 **내려받은 사람**이다(예전엔 "수집자"라 증적을 모은 사람처럼 읽혔다).
# 자산 목록이 비면 왜 비었는지 적는다 — 이 통제의 증적 소스가 자산 목록을 내지 않는 것인지, 수집된 호스트가 없는 것인지.

_EVDOC_TEXT: dict[str, tuple[str, str]] = {
    "doc": ("증적 문서", "Evidence document"),
    "control": ("통제", "Control"), "framework": ("프레임워크", "Framework"),
    "impl": ("이행 상태", "Implementation status"),
    "gen": ("생성", "Generated"), "exported_by": ("내려받은 사람", "Exported by"),
    "sources": ("증적 소스", "Evidence sources"),
    "inv": ("자산 목록 (수집 시점)", "Asset inventory (at collection time)"),
    "inv_total": ("총 {n}대 · 수집 시점에 소스가 보고한 자산", "{n} assets · as reported by the sources at collection time"),
    "no_inventory_source": ("이 통제의 증적 소스({src})는 자산 목록을 내지 않아요. 자산 목록은 Fleet · Zabbix 가 증적 소스인 통제에 실려요.",
                            "This control's evidence sources ({src}) do not provide an asset inventory. Inventories appear on controls whose sources include Fleet or Zabbix."),
    "no_sources": ("이 통제에는 카탈로그에 지정된 증적 소스가 없어요 — 아래 문서화된 증적만 실려요.",
                   "No evidence source is designated for this control in the catalogue; only the documented evidence below applies."),
    "no_hosts": ("증적 소스({src})가 지정돼 있지만 수집된 자산이 없어요 — 커넥터 연결과 수집 상태를 확인하세요.",
                 "Evidence sources ({src}) are designated but no assets were collected. Check the connector and its collection status."),
    "scan": ("취약점 스캔 대상 (Trivy)", "Vulnerability scan targets (Trivy)"),
    "scan_total": ("열린 취약점이 있는 호스트 {n}대 · 건 = 호스트 · CVE · 패키지", "{n} hosts with open vulnerabilities · one finding = host · CVE · package"),
    "open": ("열린 취약점", "Open findings"),
    "live": ("그 밖의 수집 현황", "Other collected status"),
    "docd": ("문서화된 증적", "Documented evidence"),
    "docd_none": ("(문서화된 증적 없음)", "(no documented evidence)"),
    "hn": ("호스트명", "Hostname"), "status": ("상태", "Status"), "source": ("소스", "Source"),
    "summary": ("요약", "Summary"),
    "date": ("일자", "Date"), "kind": ("유형", "Type"), "title": ("제목", "Title"),
    "by": ("기록자", "Recorded by"), "ref": ("참조", "Reference"), "body": ("내용", "Content"),
    "footer": ("MORI SOC 증적 문서 — 감사 대응 증적", "MORI SOC evidence document — audit evidence"),
}
_EVDOC_KIND = {"자동": ("자동", "Automatic"), "수기": ("수기", "Manual")}


def _evdoc_t(key: str, lang: str, **kw: Any) -> str:
    ko, en = _EVDOC_TEXT[key]
    text = en if str(lang).lower() == "en" else ko
    return text.format(**kw) if kw else text


def _evdoc_fw(framework: Any) -> str:
    return "ISMS-P 2023" if framework == "isms-p" else ("ISO 27001:2022" if framework == "iso27001" else str(framework or ""))


def _evdoc_inventory_note(doc: dict[str, Any], lang: str) -> str:
    """자산 목록이 빈 이유 한 줄. 예전 doc(inventory_reason 없음)은 소스 유무로 추정한다."""
    srcs = [str(x) for x in doc.get("sources") or []]
    reason = doc.get("inventory_reason") or ("no_hosts" if any(x in ("fleet", "zabbix") for x in srcs) else "no_inventory_source")
    if reason == "no_inventory_source" and not srcs:
        return _evdoc_t("no_sources", lang)
    inv_srcs = [x for x in srcs if x in ("fleet", "zabbix")] if reason == "no_hosts" else srcs
    return _evdoc_t(reason, lang, src=", ".join(inv_srcs) or "-")


def _evdoc_tables(doc: dict[str, Any], lang: str) -> dict[str, tuple[list[str], list[list[Any]]]]:
    """CSV · PDF 가 함께 쓰는 표(머리글 + 행) — 값의 표시 문구 · 시각 변환을 한 곳에서 한다."""
    from mori_soc.services.labels import status_label
    from mori_soc.util import fmt_local

    def t(key: str) -> str:
        return _evdoc_t(key, lang)
    en = str(lang).lower() == "en"
    inv = [[h.get("hostname", ""), h.get("ip", ""), status_label("host", h.get("status", ""), lang), h.get("source", "")]
           for h in doc.get("inventory", [])]
    scan = [[h.get("hostname", ""), h.get("open", 0), h.get("critical", 0), h.get("high", 0)]
            for h in doc.get("scan_hosts", [])]
    live = [[e.get("label", ""), e.get("summary", "")] for e in doc.get("live", [])]
    recs = [[fmt_local(r.get("collected_at", "")), _EVDOC_KIND.get(str(r.get("kind", "")), (r.get("kind", ""),) * 2)[1 if en else 0],
             r.get("title", ""), r.get("collected_by", ""), r.get("reference", ""), r.get("body", "")]
            for r in doc.get("records", [])]
    return {
        "inv": ([t("hn"), "IP", t("status"), t("source")], inv),
        "scan": ([t("hn"), t("open"), "Critical", "High"], scan),
        "live": ([t("source"), t("summary")], live),
        "records": ([t("date"), t("kind"), t("title"), t("by"), t("ref"), t("body")], recs),
    }


def evidence_document_csv(doc: dict[str, Any], lang: str = "ko") -> str:
    """증적 문서 CSV — 자산 목록 표 + 문서화된 증적 표(엑셀에서 여러 표로 읽힘). 머리글 · 값은 ``lang`` 한 언어."""
    from mori_soc.services.labels import status_label
    from mori_soc.util import display_tz_label, fmt_local

    def t(key: str) -> str:
        return _evdoc_t(key, lang)
    c = doc.get("control", {})
    en = str(lang).lower() == "en"
    tables = _evdoc_tables(doc, lang)
    buf = io.StringIO()
    w = safe_writer(buf)
    title = (c.get("title_en") or c.get("title_ko")) if en else (c.get("title_ko") or c.get("title_en"))
    w.writerow([f"# {t('control')}", c.get("id", ""), title or ""])
    w.writerow([f"# {t('framework')}", _evdoc_fw(c.get("framework")),
                f"{t('impl')}: {status_label('control', doc.get('status', ''), lang)}"])
    w.writerow([f"# {t('gen')}", f"{fmt_local(doc.get('generated_at') or '')} {display_tz_label()}".strip(),
                f"{t('exported_by')}: {doc.get('collector', '')}"])
    w.writerow([])
    w.writerow([f"[{t('inv')}]"])
    head, rows = tables["inv"]
    if rows:
        w.writerow(head)
        w.writerows(rows)
    else:
        w.writerow([_evdoc_inventory_note(doc, lang)])
    for key in ("scan", "live"):
        head, rows = tables[key]
        if rows:
            w.writerow([])
            w.writerow([f"[{t(key)}]"])
            w.writerow(head)
            w.writerows(rows)
    w.writerow([])
    w.writerow([f"[{t('docd')}]"])
    head, rows = tables["records"]
    if rows:
        w.writerow(head)
        w.writerows(rows)
    else:
        w.writerow([t("docd_none")])
    return buf.getvalue()


def evidence_document_pdf(doc: dict[str, Any], lang: str = "ko") -> bytes:
    """증적 문서 PDF — 자산 목록 · 스캔 대상 · 문서화 증적을 표로. lang(ko/en)으로 UI 언어를 따른다."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, Spacer
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("reportlab not installed; PDF output unavailable") from exc
    from mori_soc.services.labels import status_label
    from mori_soc.services.pdf import (
        PALETTE,
        doc_meta_line,
        esc,
        fit_col_widths,
        get_pdf_font,
        new_doc,
        pdf_table,
    )

    def t(key: str, **kw: Any) -> str:
        return _evdoc_t(key, lang, **kw)
    c = doc.get("control", {})
    _en = str(lang).lower() == "en"

    def pick(ko: Any, en: Any) -> str:
        return str((en or ko) if _en else (ko or en) or "")
    font = get_pdf_font()
    styles = getSampleStyleSheet()
    black = colors.HexColor(PALETTE["black"])
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontName=font, fontSize=15, leading=19, spaceAfter=2,
                        textColor=black, alignment=0)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName=font, fontSize=11.5, leading=15, spaceBefore=12,
                        spaceAfter=5, textColor=black, keepWithNext=1)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName=font, fontSize=9.5, leading=13, textColor=black)
    small = ParagraphStyle("small", parent=styles["Normal"], fontName=font, fontSize=8, leading=11, textColor=black)

    buf = io.BytesIO()
    docp = new_doc(buf, margin_mm=16.0, title=f"MORI Evidence {c.get('id')}")
    tables = _evdoc_tables(doc, lang)

    def _table(key: str, drop_last: bool = False) -> Any:
        head, rows = tables[key]
        if drop_last:   # 본문(내용)은 길어서 PDF 표에는 싣지 않는다 — CSV 에 있다
            head, rows = head[:-1], [r[:-1] for r in rows]
        return pdf_table(head, rows, fit_col_widths(head, rows, docp.width, font=font), font=font)

    story: list[Any] = []
    story.append(Paragraph(f"{t('doc')} · [{esc(c.get('id'))}] {esc(pick(c.get('title_ko'), c.get('title_en')))}", h1))
    sub = " · ".join(x for x in [esc(pick(c.get("title_en"), c.get("title_ko"))), _evdoc_fw(c.get("framework"))] if x)
    story.append(Paragraph(sub, small))
    extra = [f"{t('exported_by')} {doc.get('collector')}"] if doc.get("collector") else []
    extra.append(f"{t('impl')} {status_label('control', doc.get('status', ''), lang)}")
    if doc.get("sources"):
        extra.append(f"{t('sources')} {', '.join(str(x) for x in doc['sources'])}")
    story.append(Paragraph(esc(doc_meta_line(doc.get("generated_at") or "", lang=lang, extra=extra)), small))
    if c.get("intent_ko") or c.get("intent_en"):
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(esc(pick(c.get("intent_ko"), c.get("intent_en"))), body))

    story.append(Paragraph(t("inv"), h2))
    if tables["inv"][1]:
        story.append(_table("inv"))
        story.append(Paragraph(t("inv_total", n=len(tables["inv"][1])), small))
    else:
        story.append(Paragraph(esc(_evdoc_inventory_note(doc, lang)), small))

    if tables["scan"][1]:
        story.append(Paragraph(t("scan"), h2))
        story.append(_table("scan"))
        story.append(Paragraph(t("scan_total", n=len(tables["scan"][1])), small))

    if tables["live"][1]:
        story.append(Paragraph(t("live"), h2))
        story.append(_table("live"))

    story.append(Paragraph(t("docd"), h2))
    if tables["records"][1]:
        story.append(_table("records", drop_last=True))
    else:
        story.append(Paragraph(t("docd_none"), small))

    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph(t("footer"), small))
    docp.build(story)
    return buf.getvalue()


def sync_catalog_to_db(dsn: str) -> dict[str, int]:
    """카탈로그를 schema/007 테이블로 upsert. psycopg 필요. 반환: 반영 건수."""
    import psycopg
    from psycopg.types.json import Jsonb

    cat = load_catalog()
    controls = cat.get("controls", [])
    mappings = cat.get("mappings", [])
    defects = cat.get("defects", [])

    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        for c in controls:
            cur.execute(
                """
                INSERT INTO controls (framework, id, version, domain, section, title_ko, title_en,
                    intent_ko, intent_en, evidence_hint_ko, evidence_hint_en, evidence_sources,
                    mori_intents, tags, status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (framework, id) DO UPDATE SET
                    version=EXCLUDED.version, domain=EXCLUDED.domain, section=EXCLUDED.section,
                    title_ko=EXCLUDED.title_ko, title_en=EXCLUDED.title_en,
                    intent_ko=EXCLUDED.intent_ko, intent_en=EXCLUDED.intent_en,
                    evidence_hint_ko=EXCLUDED.evidence_hint_ko, evidence_hint_en=EXCLUDED.evidence_hint_en,
                    evidence_sources=EXCLUDED.evidence_sources, mori_intents=EXCLUDED.mori_intents,
                    tags=EXCLUDED.tags, status=EXCLUDED.status
                """,
                (c.get("framework", ""), c.get("id", ""), c.get("version", ""), c.get("domain", ""),
                 c.get("section", ""), c.get("title_ko", ""), c.get("title_en", ""),
                 c.get("intent_ko", ""), c.get("intent_en", ""), c.get("evidence_hint_ko", ""),
                 c.get("evidence_hint_en", ""), Jsonb(c.get("evidence_sources") or []),
                 Jsonb(c.get("mori_intents") or []), Jsonb(c.get("tags") or []), c.get("status", "draft")),
            )
        for m in mappings:
            for iso in m.get("iso27001", []) or []:
                cur.execute(
                    """
                    INSERT INTO control_mappings (isms_p_id, iso27001_id, relation, note_ko, note_en)
                    VALUES (%s,%s,%s,%s,%s)
                    ON CONFLICT (isms_p_id, iso27001_id) DO UPDATE SET
                        relation=EXCLUDED.relation, note_ko=EXCLUDED.note_ko, note_en=EXCLUDED.note_en
                    """,
                    (m.get("isms_p", ""), iso, m.get("relation", "related"),
                     m.get("note_ko", ""), m.get("note_en", "")),
                )
        for d in defects:
            cur.execute(
                """
                INSERT INTO control_defects (id, controls, title_ko, title_en, symptom_ko, symptom_en,
                    evidence_gap_ko, evidence_gap_en, mori_signal, fix_ko, fix_en, severity)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (id) DO UPDATE SET
                    controls=EXCLUDED.controls, title_ko=EXCLUDED.title_ko, title_en=EXCLUDED.title_en,
                    symptom_ko=EXCLUDED.symptom_ko, symptom_en=EXCLUDED.symptom_en,
                    evidence_gap_ko=EXCLUDED.evidence_gap_ko, evidence_gap_en=EXCLUDED.evidence_gap_en,
                    mori_signal=EXCLUDED.mori_signal, fix_ko=EXCLUDED.fix_ko, fix_en=EXCLUDED.fix_en,
                    severity=EXCLUDED.severity
                """,
                (d.get("id", ""), Jsonb(d.get("controls") or []), d.get("title_ko", ""),
                 d.get("title_en", ""), d.get("symptom_ko", ""), d.get("symptom_en", ""),
                 d.get("evidence_gap_ko", ""), d.get("evidence_gap_en", ""), d.get("mori_signal", ""),
                 d.get("fix_ko", ""), d.get("fix_en", ""), d.get("severity", "")),
            )
    return {"controls": len(controls), "mappings": len(mappings), "defects": len(defects)}


__all__ = ["load_catalog", "merge_edits", "build_tree", "build_control_detail",
           "control_evidence_pdf", "control_evidence_csv",
           "evidence_document_pdf", "evidence_document_csv", "sync_catalog_to_db"]
