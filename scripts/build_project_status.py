#!/usr/bin/env python3
"""통제 카탈로그 콘텐츠에서 프로젝트 현황 숫자를 뽑아 단일 정본 JSON 으로 굽는다.

왜 필요한가 — README·문서마다 손으로 적은 숫자가 서로 어긋나 있었다(메인 README 는
58 reviewed, controls/README 는 14 reviewed). 감사 증적 제품이 자기 숫자부터 틀리면
안 되므로, **콘텐츠(``controls/*.yaml``)만을 정본**으로 삼아 여기서 한 번 세고
``src/mori_soc/data/project_status.json`` 하나에만 기록한다. 문서는 이 값을 인용한다.

    python scripts/build_project_status.py           # 굽고 요약 출력
    python scripts/build_project_status.py --check   # 다시 세서 파일과 다르면 exit 1

의존성: PyYAML 만 필요(``controls/validate.py`` 와 동일 기준).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    print("PyYAML 이 필요합니다: pip install pyyaml", file=sys.stderr)
    sys.exit(2)

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTROLS = ROOT / "controls"
STANDARDS = ROOT / "standards"  # v0.6 신규 콘텐츠 구조(있으면 함께 읽는다)
OUT = ROOT / "src" / "mori_soc" / "data" / "project_status.json"

# 프레임워크 디렉터리 → 표시용 키. 새 프레임워크가 늘면 여기만 고친다.
FRAMEWORK_DIRS = {"isms-p": "isms_p", "iso27001": "iso27001"}


def _load(path: pathlib.Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # 깨진 파일 하나가 전체 집계를 막지 않게 한다
        print(f"[warn] {path.relative_to(ROOT)}: {exc}", file=sys.stderr)
        return {}
    return data if isinstance(data, dict) else {}


def _control_files(framework: str) -> list[pathlib.Path]:
    """구 구조(``controls/<fw>/``)와 신 구조(``standards/<fw>/<ver>/controls/``)를 모두 읽는다.

    v0.6 은 194개 파일을 한 번에 옮기지 않는다 — 로더가 양쪽을 보게 해두고 이관은 v0.7.
    """
    files = sorted((CONTROLS / framework).glob("*.yaml")) if (CONTROLS / framework).is_dir() else []
    if (STANDARDS / framework).is_dir():
        files += sorted((STANDARDS / framework).glob("*/controls/*.yaml"))
    return files


def _check_files(framework: str) -> list[pathlib.Path]:
    """세부점검 파일(``standards/<fw>/<ver>/checks/*.yaml``). 아직 없으면 빈 목록."""
    if not (STANDARDS / framework).is_dir():
        return []
    return sorted((STANDARDS / framework).glob("*/checks/*.yaml"))


def _playbook_files(framework: str) -> list[pathlib.Path]:
    if not (STANDARDS / framework).is_dir():
        return []
    return sorted((STANDARDS / framework).glob("*/playbooks/*.yaml"))


def collect() -> dict:
    frameworks: dict[str, dict] = {}
    controls_total = reviewed_total = 0
    checks_total = controls_with_checks_total = playbooks_total = 0

    for fw_dir, key in FRAMEWORK_DIRS.items():
        files = _control_files(fw_dir)
        if not files:
            continue
        control_ids = set()
        reviewed = 0
        for f in files:
            doc = _load(f)
            cid = str(doc.get("id") or f.stem)
            control_ids.add(cid)
            if doc.get("status") == "reviewed":
                reviewed += 1

        # 세부점검: 한 파일이 한 통제의 checks 목록을 담는다(check_uid 기준으로 센다).
        checks = 0
        with_checks: set[str] = set()
        for f in _check_files(fw_dir):
            doc = _load(f)
            items = doc.get("checks") or []
            if not isinstance(items, list) or not items:
                continue
            checks += len(items)
            with_checks.add(str(doc.get("control") or f.stem))
        playbooks = len(_playbook_files(fw_dir))

        frameworks[key] = {
            "controls": len(control_ids),
            "reviewed": reviewed,
            "draft": len(control_ids) - reviewed,
            "checks_authored": checks,
            "controls_with_checks": len(with_checks),
            "playbooks": playbooks,
        }
        controls_total += len(control_ids)
        reviewed_total += reviewed
        checks_total += checks
        controls_with_checks_total += len(with_checks)
        playbooks_total += playbooks

    mapping_doc = _load(CONTROLS / "mappings" / "isms-p_to_iso.yaml")
    mappings = len(mapping_doc.get("mappings") or [])
    defect_dir = CONTROLS / "common_defects"
    defects = len(sorted(defect_dir.glob("*.yaml"))) if defect_dir.is_dir() else 0

    return {
        "_comment": (
            "AUTO-GENERATED — 직접 편집하지 마세요. "
            "`python scripts/build_project_status.py` 로 다시 굽습니다. "
            "정본은 controls/·standards/ 의 YAML 콘텐츠입니다."
        ),
        "frameworks": len(frameworks),
        "controls": controls_total,
        "reviewed_controls": reviewed_total,
        "draft_controls": controls_total - reviewed_total,
        "checks_authored": checks_total,
        "controls_with_checks": controls_with_checks_total,
        "controls_without_checks": controls_total - controls_with_checks_total,
        "playbooks": playbooks_total,
        "mappings": mappings,
        "common_defects": defects,
        "by_framework": frameworks,
    }



# ── 문서 숫자 동기화 ────────────────────────────────────────────────────────
# 문서 본문에 ``<!--ps:reviewed-->58<!--/ps-->`` 형태의 인라인 마커를 두고 그 안의 값만
# 여기서 덮어쓴다. prose 를 자유롭게 고쳐도 숫자는 항상 정본에서 온다 — 사람이 손으로
# 세지 않으므로 README 드리프트가 구조적으로 불가능해진다.
DOCS = ("README.md", "README.ko.md", "controls/README.md", "controls/README.en.md")
_MARKER = re.compile(r"<!--ps:([a-z_]+)-->(.*?)<!--/ps-->", re.S)


def _doc_values(status: dict) -> dict[str, str]:
    return {
        "controls": str(status["controls"]),
        "reviewed": str(status["reviewed_controls"]),
        "draft": str(status["draft_controls"]),
        "checks_authored": str(status["checks_authored"]),
        "controls_with_checks": str(status["controls_with_checks"]),
        "playbooks": str(status["playbooks"]),
        "mappings": str(status["mappings"]),
        "defects": str(status["common_defects"]),
    }


def sync_docs(status: dict, *, write: bool) -> list[str]:
    """마커 안 값을 정본으로 맞춘다. 어긋난 항목 목록을 돌려준다."""
    values = _doc_values(status)
    drift: list[str] = []
    for rel in DOCS:
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")

        def _sub(m: re.Match) -> str:
            key, cur = m.group(1), m.group(2)
            want = values.get(key)
            if want is None:
                drift.append(f"{rel}: 알 수 없는 마커 키 '{key}'")
                return m.group(0)
            if cur != want:
                drift.append(f"{rel}: ps:{key} = '{cur}' != 정본 '{want}'")
            return f"<!--ps:{key}-->{want}<!--/ps-->"

        new = _MARKER.sub(_sub, text)
        if write and new != text:
            path.write_text(new, encoding="utf-8")
    return drift


def main(argv: list[str]) -> int:
    status = collect()
    body = json.dumps(status, ensure_ascii=False, indent=2, sort_keys=False) + "\n"

    if "--check" in argv:
        if not OUT.exists():
            print(f"[FAIL] {OUT.relative_to(ROOT)} 가 없습니다. 먼저 생성하세요.", file=sys.stderr)
            return 1
        failed = False
        if OUT.read_text(encoding="utf-8") != body:
            print("[FAIL] project_status.json 이 콘텐츠와 어긋납니다 — "
                  "`python scripts/build_project_status.py` 로 다시 구우세요.", file=sys.stderr)
            failed = True
        drift = sync_docs(status, write=False)
        if drift:
            print("[FAIL] 문서 숫자가 정본과 어긋납니다:", file=sys.stderr)
            for d in drift:
                print(f"  - {d}", file=sys.stderr)
            failed = True
        if failed:
            return 1
        print("[OK] project_status.json 과 문서 숫자가 콘텐츠와 일치합니다.")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    synced = sync_docs(status, write=True)
    for d in synced:
        print(f"  synced {d}")
    print(f"  frameworks={status['frameworks']} controls={status['controls']} "
          f"reviewed={status['reviewed_controls']} draft={status['draft_controls']}")
    print(f"  checks_authored={status['checks_authored']} "
          f"controls_with_checks={status['controls_with_checks']} "
          f"playbooks={status['playbooks']}")
    print(f"  mappings={status['mappings']} common_defects={status['common_defects']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
