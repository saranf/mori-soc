"""공유 PDF 렌더 프리미티브 — 한글 폰트 등록 + 팔레트 테이블(정리·제품화 C5).

증적 PDF(control_catalog)·SoA(soa)·개인정보 흐름표(data_flow)·리포트(reports)가 각자 폰트 등록·
Table 스타일을 재정의하던 것을 여기 한 곳으로 모은다(공통화). 팔레트 6색만 사용.
reports.py 는 하위호환용으로 이 모듈을 re-export 한다.
"""
from __future__ import annotations

import html
from typing import Any

# 산출물 팔레트 — 6색만(흰·검·노·빨·초·파) + 중립 라인/배경. 각 PDF/SVG 빌더가 hex 를
# 재정의(슬레이트 vs 토스)해 시각 드리프트가 있었으므로 여기 단일 소스로 모은다(공통화 C5).
PALETTE = {
    "white": "#ffffff",
    "black": "#1F2328",    # 잉크(검정 텍스트)
    "neutral": "#D8DEE4",  # 그리드·라인
    "bg": "#F6F8FA",       # 옅은 배경(줄무늬)
    "blue": "#0969DA",
    "green": "#1A7F37",
    "yellow": "#9A6700",
    "red": "#D1242F",
}


def esc(value: Any) -> str:
    """PDF Paragraph/SVG 용 XML 이스케이프(공용). &<>\"' 모두 처리(html.escape)."""
    return html.escape(str(value if value is not None else ""), quote=True)


# 시스템 한글 폰트 후보(순서대로 탐색, 실패 시 Helvetica).
KOREAN_FONT_CANDIDATES = (
    ("NanumGothic", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
    ("NanumGothic", "/usr/share/fonts/nanum/NanumGothic.ttf"),
    ("NotoSansCJK", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    ("AppleGothic", "/System/Library/Fonts/Supplemental/AppleGothic.ttf"),   # macOS 개발 환경(트루타입 — 등록된다)
    ("AppleSDGothicNeo", "/System/Library/Fonts/AppleSDGothicNeo.ttc"),
)

_pdf_font_name: str | None = None


def get_pdf_font() -> str:
    """ReportLab 에 한글 폰트를 등록(최초 1회)하고 폰트명을 반환. 실패 시 Helvetica."""
    global _pdf_font_name
    if _pdf_font_name is not None:
        return _pdf_font_name
    try:
        import os as _os

        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        for name, path in KOREAN_FONT_CANDIDATES:
            if _os.path.exists(path):
                try:
                    pdfmetrics.registerFont(TTFont(name, path))
                    _pdf_font_name = name
                    return name
                except Exception:
                    continue
    except ImportError:
        pass
    _pdf_font_name = "Helvetica"
    return _pdf_font_name


def pdf_table(headers: list[Any], rows: list[list[Any]], col_widths: list[float],
              *, font: str | None = None, font_size: float = 8, h_padding: float | None = None):
    """공유 PDF 테이블 flowable — 팔레트(검정 텍스트·중립 그리드)만.

    headers/rows 는 원시값(자동 escape + Paragraph). reportlab Table 반환.
    font_size · h_padding(칸 좌우 여백, pt): 열이 많은 표는 조금 작게 · 촘촘하게 그린다(기본 8pt · 6pt).
    """
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, Table, TableStyle
    f = font or get_pdf_font()
    black = colors.HexColor(PALETTE["black"])
    cell = ParagraphStyle("pdfcell", parent=getSampleStyleSheet()["Normal"], fontName=f,
                          fontSize=font_size, leading=font_size * 1.32, textColor=black)

    data = [[Paragraph(f"<b>{esc(h)}</b>", cell) for h in headers]]
    data += [[Paragraph(esc(x), cell) for x in r] for r in rows]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), f),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        *([("LEFTPADDING", (0, 0), (-1, -1), h_padding), ("RIGHTPADDING", (0, 0), (-1, -1), h_padding)]
          if h_padding is not None else []),
        ("TEXTCOLOR", (0, 0), (-1, -1), black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PALETTE["neutral"])),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(PALETTE["neutral"])),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(PALETTE["bg"])]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


# ── 글자 폭 — 표 · 도형 안의 글자를 "글자 수"가 아니라 실제 폭으로 맞춘다 ───────────────────────────────
def text_width(text: Any, font: str | None = None, size: float = 8) -> float:
    """문자열의 실제 폭(pt). 한글은 영문보다 넓어서 글자 수로는 맞출 수 없다."""
    from reportlab.pdfbase import pdfmetrics
    return float(pdfmetrics.stringWidth(str(text if text is not None else ""), font or get_pdf_font(), size))


def fit_text(text: Any, max_width: float, font: str | None = None, size: float = 8, ellipsis: str = "…") -> str:
    """``max_width`` 안에 들어가게 자른 문자열(넘칠 때만 끝에 …). 들어가면 그대로 — 예전엔 글자 수로 잘라
    폭이 남는데도 ``PaymentMethod.t…`` 처럼 잘리거나, 한글이 상자 밖으로 넘쳤다."""
    s = str(text if text is not None else "")
    if text_width(s, font, size) <= max_width:
        return s
    lo, hi = 0, len(s)
    while lo < hi:   # 들어가는 가장 긴 앞부분(이분 탐색)
        mid = (lo + hi + 1) // 2
        if text_width(s[:mid] + ellipsis, font, size) <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return (s[:lo].rstrip() + ellipsis) if lo else ellipsis


def wrap_text(text: Any, max_width: float, font: str | None = None, size: float = 8, max_lines: int = 2) -> list[str]:
    """``max_width`` 에 맞춰 줄바꿈한 줄 목록(최대 ``max_lines`` 줄, 넘치면 마지막 줄 끝에 …).

    공백 · ``/`` · ``.`` · ``_`` · ``-`` 뒤에서 먼저 끊고, 그런 자리가 없으면 글자 단위로 끊는다(한글 · 긴 식별자)."""
    s = str(text if text is not None else "").strip()
    if not s:
        return [""]
    lines: list[str] = []
    rest = s
    while rest and len(lines) < max_lines:
        if text_width(rest, font, size) <= max_width:
            lines.append(rest)
            rest = ""
            break
        cut = 0
        for i in range(1, len(rest) + 1):
            if text_width(rest[:i], font, size) > max_width:
                break
            cut = i
        cut = max(cut, 1)
        soft = max((rest.rfind(ch, 0, cut) for ch in (" ", "/", ".", "_", "-")), default=-1)
        if soft >= max(1, cut // 2):   # 너무 앞에서 끊기지 않을 때만 부드러운 자리에서
            cut = soft + 1
        lines.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest:   # 줄 수를 다 썼는데 남았다 → 마지막 줄을 … 로 맺는다
        lines[-1] = fit_text(lines[-1] + rest, max_width, font, size)
    return lines


def fit_col_widths(headers: list[Any], rows: list[list[Any]], total_width: float, *, font: str | None = None,
                   size: float = 8, padding: float = 12.0, min_width: float = 28.0, max_share: float = 0.34,
                   sample: int = 200) -> list[float]:
    """내용에 맞춘 열 너비 — 합이 정확히 ``total_width``(표가 쪽 너비를 꽉 채운다).

    각 열의 자연 폭(머리글 · 앞 ``sample`` 행 중 가장 긴 값 + 여백)을 재고, 한 열이 ``max_share`` 를 넘지 못하게 한 뒤
    비율대로 늘리거나 줄인다. 긴 값은 셀 안에서 줄바꿈된다(pdf_table 의 Paragraph). 예전 리포트 표는 너비를 주지 않아
    좁은 표는 왼쪽에 몰리고, 긴 열(CVE 목록)은 쪽 오른쪽 밖으로 나갔다.
    """
    n = len(headers)
    if n == 0:
        return []
    f = font or get_pdf_font()
    cap = total_width * max_share

    def _token(text: str) -> float:
        """가장 긴 낱말의 폭 — 이보다 좁으면 낱말 중간에서 끊긴다(``sar/an/g`` · ``127./0.0.1``)."""
        words = [w for w in str(text).replace(",", ", ").split() if w]
        return max((text_width(w, f, size) for w in words), default=0.0)

    need: list[float] = []      # 낱말이 끊기지 않는 최소 폭
    natural: list[float] = []   # 줄바꿈 없이 다 들어가는 폭(상한 cap)
    for c in range(n):
        head = str(headers[c])
        tok, full = _token(head) * 1.07, text_width(head, f, size + 0.5)   # 머리글은 굵게 그려져 조금 넓다
        for r in rows[:sample]:
            if c < len(r) and r[c] is not None:
                cell = str(r[c])
                tok = max(tok, _token(cell))
                full = max(full, text_width(cell, f, size))
        need.append(max(min_width, min(tok, cap) + padding))
        natural.append(max(need[-1], min(full, cap) + padding))
    if sum(natural) <= total_width:           # 다 들어간다 → 비율대로 늘려 쪽 너비를 채운다
        scale = total_width / sum(natural)
        return [w * scale for w in natural]
    if sum(need) >= total_width:              # 낱말 폭만으로도 넘친다 → 어쩔 수 없이 비율대로 줄인다
        scale = total_width / sum(need)
        return [w * scale for w in need]
    # 낱말이 끊기지 않는 폭을 먼저 주고, 남는 폭을 "더 넓히고 싶은 만큼"의 비율로 나눈다(긴 글 열이 줄바꿈을 맡는다)
    spare, want = total_width - sum(need), [nat - nd for nat, nd in zip(natural, need, strict=True)]
    total_want = sum(want) or 1.0
    return [nd + spare * w / total_want for nd, w in zip(need, want, strict=True)]


def signoff_block(lang: str = "ko", *, total_width: float, font: str | None = None):
    """문서 끝의 확인란 — 작성 · 검토 · 승인(이름 · 날짜 · 서명을 손으로 적는 칸).

    심사 제출용 문서는 누가 확인했는지 적을 자리가 필요하다. MORI 가 값을 채우지 않는다 — 출력한 뒤 사람이 적는다.
    """
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, Table, TableStyle
    f = font or get_pdf_font()
    en = lang == "en"
    roles = ("Prepared by", "Reviewed by", "Approved by") if en else ("작성", "검토", "승인")
    line = "Name / Date / Signature" if en else "이름 / 날짜 / 서명"
    black = colors.HexColor(PALETTE["black"])
    head = ParagraphStyle("signhead", parent=getSampleStyleSheet()["Normal"], fontName=f, fontSize=8.5, textColor=black)
    small = ParagraphStyle("signline", parent=head, fontSize=7, textColor=black)
    data = [[Paragraph(f"<b>{esc(r)}</b>", head) for r in roles],
            [Paragraph(esc(line), small) for _ in roles]]
    t = Table(data, colWidths=[total_width / 3] * 3, rowHeights=[16, 34])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(PALETTE["neutral"])),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PALETTE["bg"])),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"), ("VALIGN", (0, 1), (-1, 1), "BOTTOM"),
    ]))
    return t


def doc_meta_line(generated_at: Any, *, lang: str = "ko", period: tuple[Any, Any] | None = None,
                  extra: list[str] | None = None) -> str:
    """문서 머리말 한 줄 — ``생성 2026-12-19 03:58 KST · 대상 기간 2026-11-19 ~ 2026-12-19 · MORI 0.6.0``.

    시각은 표시 시간대(util.display_tz). 예전 머리말은 ``report_type: … | generated_at: …440136Z`` 처럼 내부 식별자와
    마이크로초가 그대로 찍혔다.
    """
    from mori_soc.util import display_tz_label, fmt_local
    from mori_soc.version import __version__
    en = lang == "en"
    tz = display_tz_label()
    parts = [f"{'Generated' if en else '생성'} {fmt_local(generated_at)} {tz}"]
    if period and period[0] and period[1]:
        parts.append(f"{'Period' if en else '대상 기간'} {fmt_local(period[0])[:10]} ~ {fmt_local(period[1])[:10]}")
    parts += list(extra or [])
    parts.append(f"MORI {__version__}")
    return " · ".join(parts)


def new_doc(buf: Any, *, landscape_mode: bool = False, margin_mm: float = 16.0, title: str = ""):
    """공유 SimpleDocTemplate 생성 — A4·지정 여백. reportlab 필요(호출부에서 import 보장).

    각 빌더가 SimpleDocTemplate(... A4, 여백 ...) 를 재선언하던 것을 한 곳으로(공통화 C5).
    """
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate
    size = landscape(A4) if landscape_mode else A4
    m = margin_mm * mm
    return SimpleDocTemplate(buf, pagesize=size, leftMargin=m, rightMargin=m,
                             topMargin=m, bottomMargin=m, title=title)


__all__ = ["KOREAN_FONT_CANDIDATES", "PALETTE", "doc_meta_line", "esc", "fit_col_widths", "fit_text", "get_pdf_font",
           "new_doc", "pdf_table", "signoff_block", "text_width", "wrap_text"]
