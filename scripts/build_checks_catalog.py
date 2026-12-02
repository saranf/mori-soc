#!/usr/bin/env python3
"""세부점검·플레이북 콘텐츠(YAML) → 런타임 JSON 아티팩트.

`controls/_build_catalog_json.py` 와 같은 이유로 존재한다 — 런타임 이미지에 PyYAML 이
없어도 동작해야 하므로, 저작은 YAML 로 하고 런타임은 stdlib json 으로 읽는다.

읽는 곳(둘 다 지원 — v0.6 은 194개 파일을 한 번에 옮기지 않는다):
    standards/<framework>/<version>/checks/<control>.yaml
    standards/<framework>/<version>/playbooks/<control>.yaml

    python scripts/build_checks_catalog.py           # 굽고 요약 출력
    python scripts/build_checks_catalog.py --check   # 다시 구워 파일과 다르면 exit 1
"""
from __future__ import annotations

import json
import pathlib
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    print("PyYAML 이 필요합니다: pip install pyyaml", file=sys.stderr)
    sys.exit(2)

ROOT = pathlib.Path(__file__).resolve().parent.parent
STANDARDS = ROOT / "standards"
OUT = ROOT / "src" / "mori_soc" / "data" / "checks_catalog.json"


def _load(path: pathlib.Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[warn] {path.relative_to(ROOT)}: {exc}", file=sys.stderr)
        return {}
    return data if isinstance(data, dict) else {}


def collect() -> dict:
    documents: list[dict] = []
    playbooks: list[dict] = []
    manifests: list[dict] = []

    if STANDARDS.is_dir():
        for manifest_path in sorted(STANDARDS.glob("*/*/manifest.yaml")):
            manifest = _load(manifest_path)
            if not manifest:
                continue
            framework = str(manifest.get("framework") or manifest_path.parents[1].name)
            version = str(manifest.get("version") or manifest_path.parent.name)
            manifests.append({
                "framework": framework,
                "version": version,
                "content_origin": manifest.get("content_origin", "mori_summary"),
                "official_text_included": bool(manifest.get("official_text_included", False)),
                "authoring_status": manifest.get("authoring_status", ""),
            })
            base = manifest_path.parent
            for path in sorted((base / "checks").glob("*.yaml")):
                doc = _load(path)
                if doc.get("checks"):
                    doc["framework"] = framework
                    doc["version"] = version
                    documents.append(doc)
            for path in sorted((base / "playbooks").glob("*.yaml")):
                doc = _load(path)
                if doc.get("checks"):
                    doc["framework"] = framework
                    doc["version"] = version
                    playbooks.append(doc)

    checks = sum(len(d.get("checks") or []) for d in documents)
    return {
        "_comment": ("AUTO-GENERATED — 직접 편집하지 마세요. "
                     "`python scripts/build_checks_catalog.py` 로 다시 굽습니다. "
                     "정본은 standards/ 의 YAML 콘텐츠입니다."),
        "meta": {
            "manifests": manifests,
            "controls_with_checks": len(documents),
            "checks": checks,
            "playbook_controls": len(playbooks),
        },
        "documents": documents,
        "playbooks": playbooks,
    }


def main(argv: list[str]) -> int:
    data = collect()
    body = json.dumps(data, ensure_ascii=False, indent=2) + "\n"

    if "--check" in argv:
        if not OUT.exists():
            print(f"[FAIL] {OUT.relative_to(ROOT)} 가 없습니다. 먼저 생성하세요.", file=sys.stderr)
            return 1
        if OUT.read_text(encoding="utf-8") != body:
            print("[FAIL] checks_catalog.json 이 콘텐츠와 어긋납니다 — "
                  "`python scripts/build_checks_catalog.py` 로 다시 구우세요.", file=sys.stderr)
            return 1
        print("[OK] checks_catalog.json 이 콘텐츠와 일치합니다.")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    meta = data["meta"]
    print(f"wrote {OUT.relative_to(ROOT)}")
    print(f"  controls_with_checks={meta['controls_with_checks']} checks={meta['checks']} "
          f"playbook_controls={meta['playbook_controls']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
