# 증적 번들 서명

MORI 가 내보내는 증적 ZIP(통제 증적 번들 · 감사 샘플 · ISMS-P 3.x 패키지)에는 `integrity-manifest.json` 이 들어 있다.
파일마다 sha256, 번들 해시, 그리고 **서명**이 적힌다. 받은 뒤 파일을 고치면 검증이 실패한다.

이것은 "고치면 드러난다"(tamper-evident)이지 "고칠 수 없다"(WORM)가 아니다.

## 규칙

| 모드 | 서명 키 없음 | 서명 키 있음 |
| --- | --- | --- |
| 운영 모드(기본) | 번들을 내주지 않는다(503) | 서명된 번들 |
| 데모 모드 | 미서명 번들(`signed: false`) | 서명된 번들 |

서명이 없는 번들은 매니페스트가 ZIP 안에 같이 있어서, 파일과 매니페스트를 함께 고쳐 쓰면 알 수 없다.
그래서 운영 모드는 미서명 번들을 내주지 않는다.

## 키 만들기 (Ed25519, 권장)

```bash
docker compose run --rm mori-api python scripts/verify_evidence_bundle.py --generate-key
```

- `MORI_EVIDENCE_SIGNING_PRIVATE_KEY=…` 줄을 `.env` 에 넣고 `docker compose up -d mori-api` 로 다시 시작한다.
  이 값은 밖으로 내보내지 않는다.
- `public key` 와 `fingerprint` 는 심사원 · 번들을 받는 사람에게 **번들과 다른 경로로** 알려 준다(메일 서명, 사내 위키 등).
  공개해도 되는 값이다.

Ed25519 는 서명하는 키(개인 키)와 검증하는 키(공개 키)가 다르다. 심사원은 검증할 수 있지만 새 번들을 만들어 서명할 수는 없다.

예전 방식인 HMAC(`MORI_EVIDENCE_SIGNING_KEY`)도 계속 쓸 수 있다. 다만 검증하려면 같은 비밀 키를 넘겨줘야 하고,
그 키를 가진 사람은 번들을 새로 서명할 수도 있다. 둘 다 설정하면 Ed25519 를 쓴다.

## 받은 번들 검증하기

MORI 서버가 없어도 된다. 저장소와 Python 만 있으면 된다(`pip install cryptography`).

```bash
PYTHONPATH=src python scripts/verify_evidence_bundle.py --public-key <공개 키> evidence-bundle.zip
```

| RESULT | 뜻 |
| --- | --- |
| `PASS (signature verified)` | 파일 해시와 서명을 내가 가진 키로 확인했다 |
| `PASS — signature matches the key INSIDE the bundle` | 서명이 번들 안의 공개 키와 맞는다. 그 키가 조직의 것인지는 모른다 — 지문을 조직이 알려 준 값과 맞춰 보거나 `--public-key` 로 다시 검증한다 |
| `PASS — hashes only, signature NOT verified` | 파일 해시만 확인했다. 매니페스트까지 다시 쓴 변조는 걸러내지 못한다 |
| `FAIL` | 변조 · 누락 · 서명 불일치 |

`--require-signature` 를 붙이면 위 표의 둘째 · 셋째 줄이 종료코드 3(실패)이 된다. 제출 전 점검이나 자동화에 쓴다.

## 원장과 맞춰 보기

- 번들을 내보낼 때마다 감사 원장에 번들 해시와 서명 여부가 남는다(`EVIDENCE_BUNDLE_ZIP … sha256=… signed=ed25519 key=…`,
  그 밖의 패키지는 `EXPORT … sha256=…`). 누가 들고 온 ZIP 이 그때 내보낸 그 번들인지 해시로 확인한다.
- 매니페스트의 `meta.audit_chain_head`(seq · hash)는 번들을 만든 시점의 원장 끝이다. 서명 대상에 들어 있다.
  그 뒤에 원장의 최신 행을 잘라 내면, 번들에 적힌 seq 의 hash 가 원장에 없거나 달라서 드러난다.

## 키를 바꿀 때

새 키를 만들어 `.env` 를 바꾸고 다시 시작한다. 예전 번들은 예전 공개 키로 검증하므로, 공개 키와 지문을 사용 기간과 함께 적어 둔다.
매니페스트의 `key_id`(따로 정하지 않으면 공개 키 지문)로 어느 키로 서명했는지 알 수 있다.
