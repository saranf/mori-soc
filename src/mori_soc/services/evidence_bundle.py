"""Signed Evidence Bundle — 내보낸 증적 패키지의 무결성 매니페스트(정리·제품화 C4).

증적 ZIP 을 내보낼 때 각 파일의 sha256 과 번들 해시를 담은 **매니페스트**를 함께 넣는다.
서명 키가 있으면 서명을 붙여 **tamper-evident**(내보낸 뒤 수정하면 검증 실패)로 만든다. 키가 없으면 정직하게
`signed: false`(해시만) — 운영 모드는 그런 번들을 내주지 않는다(api.http_helpers.bundle_signing).

서명 방식 두 가지:
- **Ed25519**(``MORI_EVIDENCE_SIGNING_PRIVATE_KEY``, 권장) — 받는 사람은 **공개 키만**으로 검증한다. 서명 키를 넘겨줄
  필요가 없어, 심사원이 검증할 수 있어도 번들을 새로 만들어 서명할 수는 없다.
- **HMAC-SHA256**(``MORI_EVIDENCE_SIGNING_KEY``, 예전 방식) — 검증하려면 같은 비밀 키가 필요하다(검증자 = 위조 가능자).
둘 다 있으면 Ed25519 를 쓴다.

모리다움 — 과대표현 금지: 이건 tamper-evident 이지 storage-immutable(WORM)이 아니다.
순수 함수 — I/O·환경 접근 없음(키는 호출자가 주입).
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from mori_soc.services.hashing import CANONICALIZATION
from mori_soc.services.hashing import sha256_hex as _sha256

# 무결성 매니페스트 파일명 — 번들 콘텐츠의 'manifest.json'(내용)과 대소문자만 다르면 macOS/
# Windows(대소문자 무시)에서 압축 해제 시 충돌·덮어씀. 소문자·비충돌 이름으로 고정(리뷰 #2).
MANIFEST_NAME = "integrity-manifest.json"
HASH_ALGO = "sha256"
SIG_ALGO = "hmac-sha256"
SIG_ALGO_ED25519 = "ed25519"
# signing_config_from_env 가 돌려주는 "서명 재료" 문자열의 접두사 — 이 접두사가 있으면 Ed25519 개인 키다
ED25519_PREFIX = "ed25519:"


def _ed25519_private(material: str) -> Any:
    """Ed25519 개인 키 읽기 — PEM(PKCS8) 또는 32바이트 seed 의 base64. 못 읽으면 ValueError."""
    import base64

    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:  # pragma: no cover - 런타임 의존성(pyproject)
        raise ValueError("cryptography 패키지가 없어 Ed25519 서명을 쓸 수 없습니다") from exc
    text = material.strip().replace("\\n", "\n")
    if "BEGIN" in text:
        key = serialization.load_pem_private_key(text.encode("utf-8"), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError("MORI_EVIDENCE_SIGNING_PRIVATE_KEY 는 Ed25519 키여야 합니다")
        return key
    try:
        seed = base64.b64decode(text, validate=True)
    except Exception as exc:
        raise ValueError("MORI_EVIDENCE_SIGNING_PRIVATE_KEY 를 읽을 수 없습니다(PEM 또는 base64 32바이트)") from exc
    if len(seed) != 32:
        raise ValueError("MORI_EVIDENCE_SIGNING_PRIVATE_KEY 는 32바이트여야 합니다(base64)")
    return Ed25519PrivateKey.from_private_bytes(seed)


def _ed25519_public_b64(private: Any) -> str:
    import base64

    from cryptography.hazmat.primitives import serialization
    raw = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def public_key_fingerprint(public_key_b64: str) -> str:
    """공개 키 지문 — sha256(원시 32바이트)의 앞 16자. 조직이 따로 알려 준 지문과 눈으로 맞춰 보는 값."""
    import base64
    try:
        return hashlib.sha256(base64.b64decode(public_key_b64.strip(), validate=True)).hexdigest()[:16]
    except Exception:
        return ""


def generate_ed25519_keypair() -> tuple[str, str]:
    """새 Ed25519 키 쌍 → (개인 키 seed base64, 공개 키 base64). 개인 키는 .env 에만 둔다."""
    import base64

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    private = Ed25519PrivateKey.generate()
    seed = private.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                 serialization.NoEncryption())
    return base64.b64encode(seed).decode("ascii"), _ed25519_public_b64(private)


def _canonical(obj: Any) -> bytes:
    """캐노니컬 JSON(compact) — services.hashing 단일 소스에 위임(공통화 C1)."""
    from mori_soc.services.hashing import canonical_json
    return canonical_json(obj, compact=True)


def _manifest_from_entries(
    entries: dict[str, dict[str, Any]], *, generated_at: str, key_id: str = "",
    secret: str = "", extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """이미 계산된 (이름→{sha256,bytes}) 엔트리로 서명 매니페스트를 만든다(원시 바이트 불필요).

    스트리밍 경로(BundleWriter)와 dict 경로(build_signed_manifest)가 공유 — 메모리 절약.
    """
    entries = {name: entries[name] for name in sorted(entries)}
    core: dict[str, Any] = {
        "canonicalization": CANONICALIZATION, "hash_algorithm": HASH_ALGO,
        "generated_at": generated_at, "files": entries,
    }
    if extra:
        core["meta"] = extra
    bundle_hash = _sha256(_canonical(core["files"]))
    core["bundle_hash"] = bundle_hash
    manifest = dict(core)
    if secret.startswith(ED25519_PREFIX):
        import base64
        private = _ed25519_private(secret[len(ED25519_PREFIX):])
        public = _ed25519_public_b64(private)
        manifest["signed"] = True
        manifest["signature_algorithm"] = SIG_ALGO_ED25519
        # key_id 를 따로 정하지 않았으면 공개 키 지문 — 어느 키로 서명했는지 번들만 보고 안다
        manifest["key_id"] = key_id if key_id and key_id != "default" else public_key_fingerprint(public)
        manifest["public_key"] = public
        manifest["public_key_fingerprint"] = public_key_fingerprint(public)
        manifest["signature"] = base64.b64encode(private.sign(_canonical(core))).decode("ascii")
    elif secret:
        signature = hmac.new(secret.encode("utf-8"), _canonical(core), hashlib.sha256).hexdigest()
        manifest["signed"] = True
        manifest["signature_algorithm"] = SIG_ALGO
        manifest["key_id"] = key_id or "default"
        manifest["signature"] = signature
    else:
        manifest["signed"] = False
        manifest["note"] = ("서명 키 미설정 — 해시만 포함(tamper-evident 아님). "
                            "MORI_EVIDENCE_SIGNING_PRIVATE_KEY(Ed25519) 또는 MORI_EVIDENCE_SIGNING_KEY 설정 시 서명.")
    return manifest


def build_signed_manifest(
    files: dict[str, bytes], *, generated_at: str, key_id: str = "", secret: str = "",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """dict API(작은 번들용): {파일명:바이트} → 서명 매니페스트. 큰 번들은 BundleWriter(스트리밍)."""
    entries = {name: {"sha256": _sha256(data), "bytes": len(data)} for name, data in files.items()}
    return _manifest_from_entries(entries, generated_at=generated_at, key_id=key_id,
                                  secret=secret, extra=extra)


class BundleWriter:
    """ZIP 에 파일을 **스트리밍**하며 무결성 엔트리만 누적(원시 바이트 미보관 → 메모리 절약, M2).

    194개 통제 PDF 를 files dict 로 전부 들고 있던 것을 add() 즉시 write+해시로 바꾼다.
    사용: w=BundleWriter(zf, secret=..); for..: w.add(name, pdf_bytes); w.finalize(generated_at=..).
    """

    def __init__(self, zf: Any, *, secret: str = "", key_id: str = "default") -> None:
        self._zf = zf
        self._secret = secret
        self._key_id = key_id
        self._entries: dict[str, dict[str, Any]] = {}

    def add(self, name: str, data: bytes) -> None:
        if name == MANIFEST_NAME:
            raise ValueError(f"reserved name: {MANIFEST_NAME}")
        self._zf.writestr(name, data)
        self._entries[name] = {"sha256": _sha256(data), "bytes": len(data)}  # 바이트는 여기서 버림

    def finalize(self, *, generated_at: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        manifest = _manifest_from_entries(self._entries, generated_at=generated_at,
                                          key_id=self._key_id, secret=self._secret, extra=extra)
        self._zf.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
        return manifest


def verify_signed_manifest(
    manifest: dict[str, Any], files: dict[str, bytes], *, secret: str = "", public_key: str = "",
) -> dict[str, Any]:
    """매니페스트로 번들 파일 무결성/서명을 검증한다(내보낸 뒤 수정 감지).

    반환: {ok, files_ok, signature_ok, mismatched:[...], key_source}. 검증 재료(secret · public_key)가 없거나
    미서명 매니페스트면 signature_ok=None(해시 무결성만 확인).
    Ed25519 번들은 ``public_key``(조직이 따로 알려 준 공개 키, base64)로 검증한다 — key_source="provided".
    공개 키를 주지 않으면 번들 안의 공개 키로 서명만 맞춰 본다(key_source="embedded"): 번들이 그 키로 서명된 것은
    맞지만 **그 키가 조직의 것인지는 증명하지 못한다** — 지문을 조직이 알려 준 값과 맞춰 봐야 한다.
    """
    entries = manifest.get("files") or {}
    mismatched: list[str] = []
    for name, meta in entries.items():
        data = files.get(name)
        if data is None or _sha256(data) != meta.get("sha256"):
            mismatched.append(name)
    for name in files:
        if name not in entries and name != MANIFEST_NAME:
            mismatched.append(name)   # 매니페스트에 없는 추가 파일도 변조로 본다
    files_ok = not mismatched

    signature_ok: bool | None = None
    key_source = ""
    signed_keys = ("canonicalization", "hash_algorithm", "generated_at", "files", "meta", "bundle_hash")
    if manifest.get("signed") and manifest.get("signature_algorithm") == SIG_ALGO_ED25519:
        import base64
        embedded = str(manifest.get("public_key", ""))
        key_source = "provided" if public_key else "embedded"
        use = (public_key or embedded).strip()
        try:
            from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                Ed25519PublicKey,
            )
            core = {k: manifest[k] for k in signed_keys if k in manifest}
            Ed25519PublicKey.from_public_bytes(base64.b64decode(use, validate=True)).verify(
                base64.b64decode(str(manifest.get("signature", "")), validate=True), _canonical(core))
            signature_ok = True
        except Exception:   # 키 · 서명 형식 오류, 서명 불일치, 라이브러리 없음 — 모두 "확인 실패"
            signature_ok = False
    elif manifest.get("signed") and secret:
        # 서명 대상 core 를 매니페스트에서 재구성(캐노니컬 JSON 은 키 순서 무관).
        core = {k: manifest[k] for k in signed_keys if k in manifest}
        expected = hmac.new(secret.encode("utf-8"), _canonical(core), hashlib.sha256).hexdigest()
        signature_ok = hmac.compare_digest(expected, str(manifest.get("signature", "")))
    elif (secret or public_key) and not manifest.get("signed"):
        signature_ok = False   # 키를 쥔 검증자에게 'signed:false' 는 서명 제거(다운그레이드) 변조다
    elif public_key:
        signature_ok = False   # 공개 키를 줬는데 번들이 Ed25519 서명이 아니다 — 기대한 서명 방식이 아님

    return {"ok": files_ok and (signature_ok is not False),
            "files_ok": files_ok, "signature_ok": signature_ok, "mismatched": mismatched,
            "key_source": key_source}


def signing_config_from_env() -> tuple[str, str]:
    """서명 재료·key_id 를 env 에서 읽는다(라우트 공통 경계). 미설정이면 ('','default') → 미서명.

    Ed25519 개인 키(MORI_EVIDENCE_SIGNING_PRIVATE_KEY)가 있으면 ``ed25519:<키>`` 를 돌려준다 — 받는 쪽
    (_manifest_from_entries)이 접두사로 방식을 고른다. 없으면 예전 HMAC 키.
    """
    import os
    key_id = os.getenv("MORI_EVIDENCE_SIGNING_KEY_ID", "default").strip() or "default"
    private = os.getenv("MORI_EVIDENCE_SIGNING_PRIVATE_KEY", "").strip()
    if private:
        return ED25519_PREFIX + private, key_id
    return os.getenv("MORI_EVIDENCE_SIGNING_KEY", "").strip(), key_id


def bundle_headers(manifest: dict[str, Any]) -> dict[str, str]:
    """번들 응답에 붙이는 머리말 — 내려받기 기록(api.export_audit)이 이 값을 원장에 적는다.

    원장에 번들 해시가 남아 있어야, 나중에 누가 들고 온 zip 이 그때 내보낸 그 번들인지 맞춰 볼 수 있다.
    """
    return {"X-MORI-Bundle-Hash": str(manifest.get("bundle_hash", "")),
            "X-MORI-Bundle-Signed": "true" if manifest.get("signed") else "false",
            "X-MORI-Bundle-Key-Id": str(manifest.get("key_id", "")) if manifest.get("signed") else ""}


def bundle_ledger_note(manifest: dict[str, Any]) -> str:
    """원장 상세에 덧붙이는 한 토막 — ``sha256=<번들 해시> signed=ed25519 key=<key_id>`` / ``signed=no``."""
    signed = (f"signed={manifest.get('signature_algorithm', '')} key={manifest.get('key_id', '')}"
              if manifest.get("signed") else "signed=no")
    return f"sha256={manifest.get('bundle_hash', '')} {signed}"


def write_bundle_with_manifest(
    zf: Any, files: dict[str, bytes], *, generated_at: str, secret: str = "",
    key_id: str = "default", extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """ZIP 에 파일들 + 서명 매니페스트(MANIFEST.json)를 쓴다. 모든 증적 ZIP 공통(C4)."""
    for name, data in files.items():
        zf.writestr(name, data)
    manifest = build_signed_manifest(files, generated_at=generated_at, key_id=key_id,
                                     secret=secret, extra=extra)
    zf.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    return manifest


__all__ = ["MANIFEST_NAME", "BundleWriter", "build_signed_manifest", "verify_signed_manifest",
           "signing_config_from_env", "write_bundle_with_manifest"]
