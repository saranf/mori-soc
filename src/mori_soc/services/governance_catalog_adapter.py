"""governance → 구 카탈로그 shape 변환 (ADR-0001 의 compatibility layer).

왜 필요한가 — 통제 조회의 런타임 정본을 `controls_catalog.json` 에서 governance 모델
(`gov_*`)로 옮기되, 기존 UI·PDF·CSV·테스트가 기대하는 **JSON 모양은 그대로 유지**해야 한다.
정본만 바꾸고 표면은 안 바꾸는 것이 이 모듈의 유일한 일이다.

역할은 셋뿐이다.

    list_controls_legacy_shape(...)   통제 목록을 구 카탈로그 레코드 모양으로
    get_control_legacy_shape(...)     통제 하나를 구 카탈로그 레코드 모양으로
    catalog_status_summary(...)       카탈로그 메타(총수·프레임워크별·검토상태) 요약

전부 **순수 함수**다 — governance 레코드 목록을 받아 변환만 한다. DB·HTTP 를 몰라야
테스트가 싸고, PR2 에서 읽기 경로를 바꿔도 회귀를 즉시 잡을 수 있다.

`services/control_catalog.py` 는 이 어댑터가 자리를 잡는 만큼 얇아지고 v0.7 에 폐기한다.
구 테이블(schema 007/009/011)은 v0.7 까지 존치한다(ADR-0002).
"""
from __future__ import annotations

from typing import Any

__all__ = [
    "list_controls_legacy_shape",
    "get_control_legacy_shape",
    "catalog_status_summary",
    "build_legacy_catalog",
    "load_catalog_from_repo",
    "LEGACY_CONTROL_FIELDS",
]

# 구 카탈로그 레코드가 항상 갖던 필드. `section` 은 ISMS-P 에만 있으므로 여기 없다 —
# ISO 통제에 빈 section 을 채우면 트리 그룹이 하나 더 생겨 화면이 달라진다
# (tests/test_controls_catalog_characterization.py 가 이 계약을 고정한다).
LEGACY_CONTROL_FIELDS = ("id", "framework", "version", "domain",
                         "title_ko", "title_en", "evidence_sources", "status")

_OPTIONAL_FIELDS = ("section", "intent_ko", "intent_en")


def _framework_of(definition: dict[str, Any]) -> str:
    """metadata 에 없으면 framework_version_id(`<framework>:<version>`) 앞부분에서 유도."""
    meta = definition.get("metadata") or {}
    fw = str(meta.get("framework") or "").strip()
    if fw:
        return fw
    fv_id = str(definition.get("framework_version_id") or "")
    return fv_id.split(":", 1)[0] if ":" in fv_id else fv_id


def _version_of(definition: dict[str, Any]) -> str:
    meta = definition.get("metadata") or {}
    ver = str(meta.get("version") or "").strip()
    if ver:
        return ver
    fv_id = str(definition.get("framework_version_id") or "")
    return fv_id.split(":", 1)[1] if ":" in fv_id else ""


def _to_legacy(definition: dict[str, Any]) -> dict[str, Any]:
    meta = definition.get("metadata") or {}
    interp = definition.get("interpretations") or {}

    title_ko = str(meta.get("title_ko") or definition.get("title") or "")
    title_en = str(meta.get("title_en") or "")
    record: dict[str, Any] = {
        "id": str(definition.get("display_code") or ""),
        "framework": _framework_of(definition),
        "version": _version_of(definition),
        "domain": str(meta.get("domain") or ""),
        "title_ko": title_ko,
        "title_en": title_en,
        "evidence_sources": list(meta.get("evidence_sources") or []),
        # 검토 상태는 콘텐츠에서 저작된다. 알 수 없으면 draft — 모르는 것을 reviewed 로
        # 올려 말하지 않는다.
        "status": str(meta.get("status") or "draft"),
    }
    for key in _OPTIONAL_FIELDS:
        value = meta.get(key)
        if key.startswith("intent") and not value:
            # 카탈로그 import 는 intent 를 해석 층(mori_summary)에도 남긴다.
            value = interp.get("mori_summary") if key == "intent_ko" else ""
        if value:
            record[key] = value
    return record


def list_controls_legacy_shape(
    control_definitions: list[dict[str, Any]],
    *,
    framework: str | None = None,
) -> list[dict[str, Any]]:
    """governance ControlDefinition 목록 → 구 카탈로그 통제 레코드 목록.

    정렬은 (framework, display_code) 자연순이 아니라 **입력 순서를 보존**한다 —
    카탈로그 트리의 도메인·섹션 순서가 콘텐츠 저작 순서에 의존하기 때문이다.
    """
    out = [_to_legacy(d) for d in control_definitions]
    if framework:
        out = [c for c in out if c["framework"] == framework]
    return out


def get_control_legacy_shape(
    control_definitions: list[dict[str, Any]],
    control_id: str,
) -> dict[str, Any] | None:
    """통제 하나를 구 카탈로그 모양으로. 없으면 None.

    없을 때 예외가 아니라 None 을 돌려주는 것은 구 계약 그대로다 — 라우트가 이 규약에
    기대어 404 를 만든다.
    """
    wanted = str(control_id)
    for d in control_definitions:
        if str(d.get("display_code")) == wanted:
            return _to_legacy(d)
    return None


def catalog_status_summary(
    control_definitions: list[dict[str, Any]],
    *,
    mappings: int = 0,
    defects: int = 0,
) -> dict[str, Any]:
    """카탈로그 메타 요약 — `build_tree()['meta']` 와 같은 모양.

    `mappings`·`defects` 는 governance 가 아니라 콘텐츠 패키지에 사는 자산이라
    호출자가 넣어 준다. 세지 않은 것을 0 이 아닌 값으로 지어내지 않는다.
    """
    controls = list_controls_legacy_shape(control_definitions)
    by_framework: dict[str, int] = {}
    reviewed = 0
    for c in controls:
        by_framework[c["framework"]] = by_framework.get(c["framework"], 0) + 1
        if c["status"] == "reviewed":
            reviewed += 1
    return {
        "controls": len(controls),
        "isms_p": by_framework.get("isms-p", 0),
        "iso27001": by_framework.get("iso27001", 0),
        "reviewed": reviewed,
        "mappings": mappings,
        "defects": defects,
    }


def build_legacy_catalog(
    control_definitions: list[dict[str, Any]],
    *,
    mappings: list[dict[str, Any]] | None = None,
    defects: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """governance → 구 카탈로그 전체 문서(`{meta, controls, mappings, defects}`).

    매핑·결함은 governance 가 아니라 콘텐츠 패키지에 사는 자산이므로 호출자가 넘긴다.
    """
    maps = list(mappings or [])
    defs = list(defects or [])
    return {
        "meta": catalog_status_summary(control_definitions,
                                       mappings=len(maps), defects=len(defs)),
        "controls": list_controls_legacy_shape(control_definitions),
        "mappings": maps,
        "defects": defs,
    }


def load_catalog_from_repo(repo: Any, *, base_catalog: dict[str, Any]) -> dict[str, Any] | None:
    """governance 저장소에서 카탈로그를 구성한다. **비어 있으면 None**.

    None 을 돌려주는 것이 핵심이다 — 신규 설치처럼 governance 에 아직 아무것도 import 되지
    않은 환경에서 빈 통제 목록을 사실인 것처럼 내보내면 화면이 "통제 0개"가 된다.
    그럴 땐 호출자가 콘텐츠 패키지 카탈로그로 폴백한다. 정본 전환은 **데이터가 있을 때만**
    일어나며, 언제든 되돌릴 수 있다(ADR-0001·ADR-0002).
    """
    loader = getattr(repo, "load_governance", None)
    if loader is None:
        return None
    try:
        definitions = loader("control_definition")
    except Exception:
        # governance 조회 실패로 통제 화면 전체가 죽으면 안 된다 — 폴백에 맡긴다.
        return None
    if not definitions:
        return None
    return build_legacy_catalog(
        definitions,
        mappings=base_catalog.get("mappings"),
        defects=base_catalog.get("defects"),
    )
