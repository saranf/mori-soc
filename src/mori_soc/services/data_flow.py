"""개인정보 처리흐름표/흐름도 서비스 — ISMS-P 3.x 증적.

MORI 는 코드를 읽지 않는다("증적 층"). 스캔(고객 CI Semgrep)이 보낸 findings 중
PII/secret 성격을 골라 흐름표 "후보 행"으로 시드하고, 담당자가 저장위치·목적·
보관·파기를 채운다. 흐름표는 수집→저장→이용→파기 흐름도(SVG)로 렌더되고 3.x
통제 증적으로 승격된다. 이 모듈은 순수 함수만 담는다(저장은 state_repo).
"""
from __future__ import annotations

import html
import re
from typing import Any

# 개인정보 처리 단계(흐름도 열 순서) — ISMS-P 3.1 수집 → 저장 → 3.2 이용/제공 → 3.4 파기.
STAGES = ("수집", "저장", "이용", "파기")

# 흐름표 한 행의 필드(빈 값 허용 — 담당자가 점진적으로 채움).
FLOW_FIELDS = (
    "item", "category", "subject", "collection_source", "storage_location", "storage_table",
    "storage_column", "encryption", "purpose", "retention", "destruction", "third_party", "overseas", "note",
)

# 우려사항 → ISMS-P 통제 ID(카탈로그 실재 ID). 레퍼런스 상세도의 '붉은 우려사항' 매핑.
CONCERN_CONTROLS = {"enc": "2.7.1", "third_party": "3.3.1", "overseas": "3.3.4", "dispose": "3.4.1"}
_SENSITIVE_CATS = ("고유식별정보", "금융정보", "민감정보")

# 저장 암호화 표식 — 알고리즘/힌트 탐지(코드 근거 기반, 없으면 '미확인'으로 두고 단정 안 함).
_ENC_ALGO = re.compile(
    r"(?i)\b(aes[-_]?\d{0,3}(?:[-_]?(?:gcm|cbc|ctr))?|rsa|chacha20|argon2(?:id)?|bcrypt|scrypt|pbkdf2|"
    r"sha-?(?:256|512))\b")
_ENC_HINT = re.compile(r"(?i)(encrypt|cipher|암호화|blind[\s_-]?index|[a-z]+enc\b|[a-z]+hash\b|hashed)")

# 서비스 시크릿(API키·토큰·자격증명)은 정보주체의 "개인정보"가 아니다 → 흐름표에서 제외.
# (보안 findings 로는 code_review 가 별도로 잡는다.) 개인정보 vs secret 을 명확히 분리.
_SECRET_SIGNAL = re.compile(
    r"\b(secret|credential|api[_-]?key|private[_-]?key|access[_-]?token|refresh[_-]?token|"
    r"client[_-]?secret|bearer|aws[_-]?(access|secret)|jwt[_-]?secret)\b",
    re.IGNORECASE,
)

# 개인정보 항목 사전: (단어경계 정규식, 항목 라벨, 민감도 구분). 단어경계로 부분문자열
# 오탐(monkey→key, discard→card, headphone→phone, IP address→주소)을 막는다.
# 구분(category): 고유식별정보 > 금융정보 > 민감정보 > 일반개인정보 (민감도 우선순위).
_PII_ITEMS: tuple[tuple[str, str, str], ...] = (
    (r"(?i)\b(resident_?reg(_?num)?|residentnumber|rrn|ssn|jumin)\b|주민등록번호|주민번호", "주민등록번호", "고유식별정보"),
    (r"(?i)\bpassport(_?(no|number))?\b|여권번호|여권", "여권번호", "고유식별정보"),
    (r"(?i)\b(driver_?license|license_?no|driving_?license)\b|운전면허(번호)?", "운전면허번호", "고유식별정보"),
    (r"(?i)\b(card_?(number|no)|creditcard|pan)\b|카드번호|신용카드", "카드번호", "금융정보"),
    (r"(?i)\b(account_?(number|no)|bank_?account|iban)\b|계좌번호", "계좌번호", "금융정보"),
    (r"(?i)\b(health|medical|diagnosis|disease|prescription)\b|건강정보|질병|진료|처방", "건강정보", "민감정보"),
    (r"(?i)\b(religion|political|ideology)\b|종교|정치성향|사상", "사상·신념", "민감정보"),
    (r"(?i)\bemail(_?address)?\b|이메일|메일주소", "이메일", "일반개인정보"),
    (r"(?i)\b(phone|mobile|tel|telephone|msisdn|cellphone)\b|휴대폰|전화번호|연락처", "전화번호", "일반개인정보"),
    (r"(?i)\b(birth_?date|birthday|birthdate|dob)\b|생년월일|생일", "생년월일", "일반개인정보"),
    (r"(?i)\bgender\b|성별", "성별", "일반개인정보"),
    (r"(?i)(?<!ip )(?<!mac )(?<!web )(?<!url )\b(home_?address|street_?address|shipping_?address|road_?address|postal_?address)\b|(?<![a-z])주소|배송지", "주소", "일반개인정보"),
    (r"(?i)\b(full_?name|first_?name|last_?name)\b|성명|고객명|성함", "이름", "일반개인정보"),
)
_CATEGORY_RANK = {"고유식별정보": 4, "금융정보": 3, "민감정보": 2, "일반개인정보": 1, "": 0}
_PII_ITEMS_C = tuple((re.compile(rx), label, cat) for rx, label, cat in _PII_ITEMS)
# 개인정보 신호 = 항목 사전 중 하나라도 매칭되거나, 명시적 개인정보 카테고리 rule.
_PII_SIGNAL = re.compile(r"(?i)\b(pii|personal[_-]?data|personal[_-]?info|privacy|gdpr)\b|개인정보")

# 어드민이 러프하게 늘릴 수 있는 PII 필드 기본셋 — (semgrep pattern-regex, 항목 라벨).
# 스캔이 리터럴 값뿐 아니라 필드/스키마 식별자까지 잡도록(이름·성별·생년월일·주소 등).
DEFAULT_PII_FIELDS: tuple[tuple[str, str], ...] = (
    (r"(?i)\bemail\b|이메일", "이메일"),
    (r"(?i)\b(phone|mobile|tel)\b|휴대폰|전화번호", "전화번호"),
    (r"(?i)\b(resident_?reg_?num|residentnumber|rrn|ssn|jumin)\b|주민등록번호", "주민등록번호"),
    (r"(?i)\b(card_?number|creditcard)\b|카드번호", "카드번호"),
    (r"(?i)\b(account_?number|bank_?account)\b|계좌번호", "계좌번호"),
    (r"(?i)\b(birth_?date|birthday|dob)\b|생년월일", "생년월일"),
    (r"(?i)\bgender\b|성별", "성별"),
    (r"(?i)\b(address|shipping_?address)\b|주소|배송지", "주소"),
    (r"(?i)\bpassport\b|여권", "여권번호"),
    (r"(?i)\b(full_?name)\b|성명|고객명", "이름"),
)


def _pii_hay(finding: dict[str, Any]) -> str:
    return " ".join(str(finding.get(k) or "") for k in
                    ("rule_id", "ruleId", "category", "rule", "title", "message", "description", "snippet"))


def _matched_items(finding: dict[str, Any]) -> list[tuple[str, str]]:
    """finding 에서 매칭된 (항목 라벨, 구분) 리스트 — 단어경계 기준."""
    hay = _pii_hay(finding)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for pat, label, cat in _PII_ITEMS_C:
        if pat.search(hay) and label not in seen:
            seen.add(label)
            out.append((label, cat))
    return out


def is_pii_finding(finding: dict[str, Any]) -> bool:
    """finding 이 (서비스 시크릿이 아닌) 개인정보 관련인지. secret 은 흐름표에서 제외."""
    hay = _pii_hay(finding)
    items = _matched_items(finding)
    # 구체 항목이 잡히면 개인정보로 확정(시크릿 신호가 있어도 이메일/카드 등은 개인정보).
    if items:
        return True
    # 항목은 못 잡았지만 명시적 개인정보 rule 이고, 순수 시크릿 신호가 아니면 포함.
    return bool(_PII_SIGNAL.search(hay)) and not _SECRET_SIGNAL.search(hay)


def infer_item(finding: dict[str, Any]) -> str:
    """finding 에서 개인정보 항목을 추론(없으면 빈 문자열). 단어경계로 오탐 최소화."""
    return ", ".join(label for label, _ in _matched_items(finding)[:3])


def infer_category(finding: dict[str, Any]) -> str:
    """매칭된 항목 중 가장 민감한 구분(고유식별>금융>민감>일반)을 반환. 없으면 빈 문자열."""
    cats = [cat for _, cat in _matched_items(finding)]
    return max(cats, key=lambda c: _CATEGORY_RANK.get(c, 0), default="")


# 파일 경로로 개인정보 처리 단계를 추정 — MORI 는 코드를 안 읽으니 경로 단서로 best-effort.
_COLLECT_HINTS = ("signup", "sign-up", "sign_up", "register", "registration", "join", "login",
                  "sign-in", "signin", "/form", "checkout", "contact", "subscribe", "apply",
                  "onboard", "survey", "profile", "mypage", "account", "input", "enroll", "order")
_STORE_HINTS = ("seed", "migration", "migrate", "schema", "prisma", "/model", "entity", "repository",
                "dao", ".sql", "/db/", "database", "fixtures", "/store", "insert")
_USE_HINTS = ("/api/", "route", "handler", "service", "controller", "usecase", "use-case", "process",
              "send", "mailer", "sms", "notif", "export", "report", "analytic", "payment", "/lib/")
_DISPOSE_HINTS = ("erase", "/destroy", "purge", "withdraw", "탈퇴", "파기", "deletion", "expire")


# 스니펫/메시지에서 DB 테이블·모델명을 뽑는다 — Prisma·SQL·TypeORM·Sequelize 흔한 패턴.
_TABLE_PATTERNS = (
    re.compile(r"\bmodel\s+([A-Za-z_]\w*)", re.I),                 # Prisma: model User {
    re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?[\"'`\[]?([A-Za-z_]\w*)", re.I),  # SQL
    re.compile(r"@Entity\([^)]*\)\s*(?:export\s+)?(?:abstract\s+)?class\s+([A-Za-z_]\w*)", re.I),  # TypeORM
    re.compile(r"table\s*[:=]\s*[\"'`]([A-Za-z_]\w*)", re.I),      # sequelize/knex tableName
    re.compile(r"@Table\([^)]*name\s*[:=]\s*[\"'`]([A-Za-z_]\w*)", re.I),
)


# 스니펫/코드 근거가 담길 수 있는 키(무료 SARIF·유료 Claude 양쪽 형태 모두 커버).
_CODE_KEYS = ("snippet", "code", "lines", "context", "message", "description", "title")


def _code_hay(finding: dict[str, Any]) -> str:
    parts: list[str] = []
    for k in _CODE_KEYS:
        v = finding.get(k)
        if isinstance(v, (list, tuple)):
            v = " ".join(str(x) for x in v)
        elif isinstance(v, dict):  # SARIF snippet={"text": ...} 등
            v = str(v.get("text") or v.get("lines") or "")
        if v:
            parts.append(str(v))
    return " ".join(parts)


# 테이블/모델 정의 블록 추출(컬럼을 그 안에서만 찾기 위함).
_BLOCK_PATTERNS = (
    re.compile(r"model\s+[A-Za-z_]\w*\s*\{(.*?)\}", re.I | re.S),                     # Prisma
    re.compile(r"create\s+table[^(]*\((.*)\)\s*;?", re.I | re.S),                     # SQL (greedy: VARCHAR(n) 내부 괄호 대응)
    re.compile(r"@Entity\([^)]*\)\s*(?:export\s+)?(?:abstract\s+)?class\s+[A-Za-z_]\w*\s*\{(.*?)\}", re.I | re.S),  # TypeORM
)


def _table_block(hay: str) -> str:
    """model/CREATE TABLE/@Entity 정의의 본문(컬럼이 들어있는 부분)을 반환. 없으면 빈 문자열."""
    for pat in _BLOCK_PATTERNS:
        m = pat.search(hay)
        if m:
            return m.group(1)
    return ""


def infer_table(finding: dict[str, Any]) -> str:
    """finding 스니펫/메시지에서 DB 테이블(모델)명을 추정. 없으면 빈 문자열."""
    hay = _code_hay(finding)
    for pat in _TABLE_PATTERNS:
        m = pat.search(hay)
        if m:
            return m.group(1)
    return ""


def infer_columns(finding: dict[str, Any]) -> list[str]:
    """스니펫의 테이블/모델 블록에서 **개인정보 컬럼(필드)명**을 추출.

    ``_PII_ITEMS`` 패턴이 곧 컬럼 식별자(email·phone·rrn…)를 매칭하므로, 블록 안에서
    매칭된 토큰=실제 컬럼명이다. 테이블 블록이 없으면 스니펫 전체에서 찾는다(폴백).
    식별자형(영문/underscore) 토큰만 취해 한글 라벨·잡음은 제외한다.
    """
    hay = _code_hay(finding)
    if not hay:
        return []
    scope = _table_block(hay) or hay
    cols: list[str] = []
    seen: set[str] = set()
    for pat, _label, _cat in _PII_ITEMS_C:
        for m in pat.finditer(scope):
            tok = (m.group(0) or "").strip()
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok) and tok.lower() not in seen:
                seen.add(tok.lower())
                cols.append(tok)
    return cols[:8]


def build_file_overview(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """흐름표 행들을 **파일(=테이블/업무) 단위**로 묶어 '개인정보 파일 개요' 표를 만든다.

    레퍼런스(ISMS-P 개인정보 파일 개요)의 열: 파일명 · 정보주체 수 · 개인정보 항목(필수/선택)
    · 제3자 제공 · 처리 목적. 항목·제3자·목적은 스캔/행에서 **자동 집계**하고, 정보주체 수와
    필수/선택 구분은 **담당자 입력**(행의 subject_count·requirement 필드)을 반영하되 비면 비워 둔다.

    필수/선택 미지정 행은 항목을 '필수'로 본다(개인정보는 기본 필수라는 보수적 가정 — 담당자가 조정).
    그룹 키: file_name > business > table > '(미분류)'.
    """
    def _clean(v: Any) -> str:
        return str(v or "").strip()

    def _real(v: str) -> bool:
        return bool(v) and v not in ("없음", "-", "n/a", "N/A")

    groups: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for r in rows:
        key = _clean(r.get("file_name")) or _clean(r.get("business")) or _clean(r.get("table")) or "(미분류)"
        g = groups.get(key)
        if g is None:
            g = {"file_name": key, "required": [], "optional": [],
                 "third_party": [], "purposes": [], "subject_count": "", "tables": []}
            groups[key] = g
            order.append(key)
        item = _clean(r.get("item"))
        if item:
            bucket = "optional" if _clean(r.get("requirement")) == "선택" else "required"
            other = "required" if bucket == "optional" else "optional"
            if item not in g[bucket] and item not in g[other]:
                g[bucket].append(item)
        tbl = _clean(r.get("table"))
        if tbl and tbl not in g["tables"]:
            g["tables"].append(tbl)
        tp = _clean(r.get("third_party"))
        if _real(tp) and tp not in g["third_party"]:
            g["third_party"].append(tp)
        pu = _clean(r.get("purpose"))
        if pu and pu not in g["purposes"]:
            g["purposes"].append(pu)
        sc = _clean(r.get("subject_count"))
        if sc and not g["subject_count"]:
            g["subject_count"] = sc

    out: list[dict[str, Any]] = []
    for key in order:
        g = groups[key]
        out.append({
            "file_name": g["file_name"],
            "table": ", ".join(g["tables"]),
            "subject_count": g["subject_count"],
            "required_items": ", ".join(g["required"]),
            "optional_items": ", ".join(g["optional"]),
            "third_party": ", ".join(g["third_party"]) or "없음",
            "purpose": ", ".join(g["purposes"]),
        })
    return out


def build_processing_tasks(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """흐름표 행을 **개인정보 처리업무 단위**로 자동 묶어 초안을 만든다(#6).

    수기 관리대장을 새로 쓰는 도구가 아니라, 코드·DB 에서 찾은 항목을 처리업무로 묶어 **초안**을
    제공한다(모리다움 — 후보 제공, 담당자 확정). 각 처리업무: 정보주체·항목·시스템/저장·수집 코드·
    파기 코드·이용 목적·관련 통제(3.1 수집·3.2 이용·3.4 파기)·확인 상태.
    그룹 키: business > table > '(미분류)'. 확인 상태는 행 source 로 자동/승인 구분.
    """
    def _c(v: Any) -> str:
        return str(v or "").strip()

    def _add(lst: list[str], v: str) -> None:
        if v and v not in lst:
            lst.append(v)

    groups: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for r in rows:
        key = _c(r.get("business")) or _c(r.get("table")) or _c(r.get("storage_table")) or "(미분류)"
        g = groups.get(key)
        if g is None:
            g = {"task": key, "subjects": [], "items": [], "systems": [], "collect": [],
                 "dispose": [], "purposes": [], "sources": set(), "confirmed": False,
                 "assignees": []}
            groups[key] = g
            order.append(key)
        _add(g["subjects"], _c(r.get("subject")))
        _add(g["items"], _c(r.get("item")))
        _add(g["systems"], _c(r.get("table")) or _c(r.get("storage_location")))
        _add(g["collect"], _c(r.get("collection_source")))
        _add(g["dispose"], _c(r.get("destruction")))
        _add(g["purposes"], _c(r.get("purpose")))
        g["sources"].add(_c(r.get("source")))
        _add(g["assignees"], _c(r.get("assignee")))
        if _c(r.get("review_status")) == "confirmed":
            g["confirmed"] = True

    out: list[dict[str, Any]] = []
    for key in order:
        g = groups[key]
        controls: list[str] = []
        if g["collect"]:
            controls.append("3.1.1")
        if g["purposes"]:
            controls.append("3.2.1")
        if g["dispose"]:
            controls.append("3.4.1")
        # 확인 상태: 담당자가 확정(review_status=confirmed)했거나 manual 행이면 담당자 승인.
        confirmed = g["confirmed"] or "manual" in g["sources"]
        confirm = "담당자 승인" if confirmed else "자동 후보(검토 필요)"
        out.append({
            "task": g["task"],
            "subjects": ", ".join(g["subjects"]),
            "items": ", ".join(g["items"]),
            "system": ", ".join(g["systems"]),
            "collect_code": ", ".join(g["collect"]),
            "dispose_code": ", ".join(g["dispose"]),
            "purpose": ", ".join(g["purposes"]),
            "controls": " · ".join(controls),
            "assignee": ", ".join(g["assignees"]),
            "confirm_status": confirm,
        })
    return out


# 수탁사(처리위탁) 추정 힌트 — 인프라·메시징·결제 등 '처리' 성격 외부 서비스.
_PROCESSOR_HINTS = (
    "aws", "amazon", "gcp", "google cloud", "azure", "cloud", "s3", "ec2", "rds",
    "twilio", "sendgrid", "mailgun", "mailchimp", "ses", "sns", "slack",
    "kakao", "naver cloud", "ncloud", "nhn", "toss", "iamport", "portone", "stripe", "paypal",
    "cafe24", "gabia", "가비아", "카페24", "sms", "알리고", "aligo", "solapi",
    "위탁", "수탁", "outsourc", "processor", "vendor",
)
# 국외이전 추정 힌트 — 해외 리전·해외 사업자.
_OVERSEAS_HINTS = (
    "aws", "amazon", "gcp", "google", "azure", "stripe", "paypal", "sendgrid",
    "twilio", "mailgun", "mailchimp", "slack", "global", "overseas", "국외",
    "us-", "eu-", "ap-northeast", "ap-southeast", "us-east", "us-west",
)


def classify_external_recipients(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """외부 수신자를 **위탁·제3자 제공·국외이전 후보**로 구분한다(#7).

    모리다움 — AI/규칙이 **법적 구분을 확정하지 않는다**. 코드·설정상 외부 전송 근거를
    추출해 검토 대상(후보)으로 만들고, 최종 구분은 개인정보 담당자가 확인한다.
    third_party·overseas 필드 값을 수신자로 모아, 힌트로 후보 유형만 제안한다.
    """
    def _c(v: Any) -> str:
        return str(v or "").strip()

    def _real(v: str) -> bool:
        return bool(v) and v not in ("없음", "-", "n/a", "N/A")

    groups: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    def _rec(name: str) -> dict[str, Any]:
        g = groups.get(name)
        if g is None:
            g = {"recipient": name, "items": [], "purposes": [], "overseas": [], "has_third_party": False}
            groups[name] = g
            order.append(name)
        return g

    for r in rows:
        item = _c(r.get("item"))
        purpose = _c(r.get("purpose"))
        tp = _c(r.get("third_party"))
        ov = _c(r.get("overseas"))
        # 제3자/위탁 후보: third_party 필드에 실제 수신자가 있는 경우.
        if _real(tp):
            g = _rec(tp)
            g["has_third_party"] = True
            if item and item not in g["items"]:
                g["items"].append(item)
            if purpose and purpose not in g["purposes"]:
                g["purposes"].append(purpose)
            if _real(ov) and ov not in g["overseas"]:
                g["overseas"].append(ov)
        # 국외이전 후보: overseas 필드만 있고 수신자명이 별도로 없으면 overseas 값을 수신자로.
        elif _real(ov):
            g = _rec(ov)
            if item and item not in g["items"]:
                g["items"].append(item)
            if purpose and purpose not in g["purposes"]:
                g["purposes"].append(purpose)
            if ov not in g["overseas"]:
                g["overseas"].append(ov)

    out: list[dict[str, Any]] = []
    for name in order:
        g = groups[name]
        low = name.lower()
        types: list[str] = []
        is_overseas = bool(g["overseas"]) or any(h in low for h in _OVERSEAS_HINTS)
        is_processor = any(h in low for h in _PROCESSOR_HINTS)
        if is_processor:
            types.append("위탁 후보")
        elif g["has_third_party"]:
            types.append("제3자 제공 후보")
        if is_overseas:
            types.append("국외이전 후보")
        if not types:
            types.append("구분 필요")
        out.append({
            "recipient": g["recipient"],
            "candidate_types": " · ".join(types),
            "items": ", ".join(g["items"]),
            "purpose": ", ".join(g["purposes"]),
            "overseas": ", ".join(g["overseas"]),
            "basis": "코드·설정상 외부 전송 후보",
            "confirm": "담당자 확인 필요",
        })
    return out


# 처리방침 '즉시 파기' 류 표현 — 보유기간 불일치 판단 힌트.
_IMMEDIATE_HINTS = ("즉시", "지체 없이", "지체없이", "바로", "0일", "즉시 파기", "즉시파기")


def _norm_term(s: str) -> str:
    return str(s or "").strip().lower().replace(" ", "")


def compare_policy_to_flow(
    policy_items: list[str], policy_retention: str, rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """처리방침이 **주장한** 수집항목·보유기간과 **코드·DB 현실**을 비교한다(#8).

    모리다움 — 문서를 관리하는 게 아니라, 문서가 주장한 통제와 기술 현실의 일치 여부를
    **증거로 확인**한다. 결과는 확정이 아니라 **불일치 후보**(담당자 검토 대상).

    - only_in_code: 코드·DB 에서 발견됐으나 처리방침에 없는 항목(미고지 후보).
    - only_in_policy: 처리방침엔 있으나 코드에서 못 찾은 항목(과다 고지 또는 미탐 후보).
    - retention_mismatch: 처리방침 보유기간과 코드상 보유기간이 다른 후보.
    """
    code_items: dict[str, str] = {}
    code_retentions: list[tuple[str, str]] = []
    for r in rows:
        it = str(r.get("item") or "").strip()
        if it:
            code_items.setdefault(_norm_term(it), it)
        ret = str(r.get("retention") or "").strip()
        if ret and ret not in ("없음", "-", "n/a", "N/A"):
            code_retentions.append((it, ret))

    pol: dict[str, str] = {}
    for p in policy_items or []:
        ps = str(p or "").strip()
        if ps:
            pol.setdefault(_norm_term(ps), ps)

    only_in_code = [code_items[k] for k in code_items if k not in pol]
    only_in_policy = [pol[k] for k in pol if k not in code_items]

    retention_mismatch: list[dict[str, str]] = []
    pr = str(policy_retention or "").strip()
    if pr:
        pr_immediate = any(h in pr for h in _IMMEDIATE_HINTS)
        seen: set[tuple[str, str]] = set()
        for it, ret in code_retentions:
            key = (it, ret)
            if key in seen:
                continue
            seen.add(key)
            npr, nret = _norm_term(pr), _norm_term(ret)
            if pr_immediate and not any(h in ret for h in _IMMEDIATE_HINTS):
                retention_mismatch.append({"item": it, "code": ret, "policy": pr})
            elif not pr_immediate and npr != nret and npr not in nret and nret not in npr:
                retention_mismatch.append({"item": it, "code": ret, "policy": pr})

    return {
        "only_in_code": only_in_code,
        "only_in_policy": only_in_policy,
        "retention_mismatch": retention_mismatch,
    }


# ISMS-P 3.x(개인정보 처리단계별 요구사항) 통제와 흐름표 근거 필드 매핑.
ISMS3X_CONTROLS = (
    ("3.1.1", "개인정보 수집·이용", "collection_source"),
    ("3.2.1", "개인정보 이용·제공", "purpose"),
    ("3.3.1", "개인정보 제3자 제공", "third_party"),
    ("3.3.4", "개인정보 국외이전", "overseas"),
    ("3.4.1", "개인정보 파기", "destruction"),
)


def build_isms3x_manifest(
    rows: list[dict[str, Any]], policy: dict[str, Any] | None, generated_at: str = "",
) -> dict[str, Any]:
    """ISMS-P 3.x 개인정보 증적을 **하나의 감사 패키지 매니페스트**로 조립한다(#10).

    모리다움 — 새 증적을 만드는 게 아니라, 이미 수집·확정된 기술 증적(흐름표·처리업무·외부
    수신자·파일 개요·처리방침 대조·담당자 확인)을 3.x 통제 단위 패키지로 **묶어** 제출 가능하게 한다.
    """
    def _c(v: Any) -> str:
        return str(v or "").strip()

    def _real(v: str) -> bool:
        return bool(v) and v not in ("없음", "-", "n/a", "N/A")

    controls: list[dict[str, Any]] = []
    for cid, name, field in ISMS3X_CONTROLS:
        n = sum(1 for r in rows if _real(_c(r.get(field))))
        controls.append({"control_id": cid, "name": name, "evidence_rows": n, "has_evidence": n > 0})

    confirmed = sum(1 for r in rows if _c(r.get("review_status")) == "confirmed")
    review = {"total": len(rows), "confirmed": confirmed, "pending": len(rows) - confirmed}

    pol = policy or {}
    diff = compare_policy_to_flow(list(pol.get("items") or []), _c(pol.get("retention")), rows)
    policy_summary = {
        "declared_items": len(pol.get("items") or []),
        "only_in_code": len(diff["only_in_code"]),
        "only_in_policy": len(diff["only_in_policy"]),
        "retention_mismatch": len(diff["retention_mismatch"]),
    }

    artifacts = [
        {"name": "개인정보 처리흐름표", "file": "data-flow.csv", "rows": len(rows)},
        {"name": "처리업무 그룹", "file": "processing-tasks.csv", "rows": len(build_processing_tasks(rows))},
        {"name": "외부 수신자 구분", "file": "external-recipients.csv",
         "rows": len(classify_external_recipients(rows))},
        {"name": "개인정보 파일 개요", "file": "file-overview.csv", "rows": len(build_file_overview(rows))},
        # 흐름표 PDF 가 "부록 A"로 가리키는 표 — DB 컬럼 ↔ 개인정보 항목
        {"name": "DB 컬럼 ↔ 개인정보 항목 (부록 A)", "file": "data-tables.csv",
         "rows": len(build_column_item_map(rows))},
    ]

    return {
        "domain": "3. 개인정보 처리단계별 요구사항 (ISMS-P)",
        "generated_at": generated_at,
        "controls": controls,
        "artifacts": artifacts,
        "review_summary": review,
        "policy_summary": policy_summary,
        "note": "기술 증적 후보 패키지 — 담당자 검토·확정을 거쳐 제출한다(법적 확정 아님).",
    }


def infer_encryption(finding: dict[str, Any]) -> str:
    """스니펫에서 저장 암호화 알고리즘/적용 여부를 추정. 근거 없으면 빈 문자열(단정 안 함)."""
    hay = _code_hay(finding)
    m = _ENC_ALGO.search(hay)
    if m:
        return m.group(0)
    if _ENC_HINT.search(hay):
        return "적용(알고리즘 미상)"
    return ""


def storage_display(row: dict[str, Any]) -> str:
    """저장 셀 표시값 — '테이블.컬럼' 우선 + **암호화 표식을 컬럼에 붙여** 함께 렌더.

    우선순위: storage_location > 테이블.컬럼 > 테이블 > 컬럼. 암호화가 있으면 '(암호화: X)' 부기.
    """
    loc = str(row.get("storage_location") or "").strip()
    if not loc:
        table = str(row.get("table") or row.get("storage_table") or "").strip()
        cols = str(row.get("storage_column") or "").strip()
        loc = (f"{table}.{cols}" if "." not in table else f"{table} ({cols})") if (table and cols) else (table or cols)
    enc = str(row.get("encryption") or "").strip()
    if loc and enc and "암호화" not in loc and "보호" not in loc:
        loc = f"{loc} (암호화: {enc})"
    return loc


def derive_concerns(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """행에서 개인정보 우려사항을 도출하고 **ISMS-P 통제 ID**를 매핑(레퍼런스 ② 붉은 우려사항).

    규칙: 민감범주 저장인데 암호화 미확인→2.7.1 / 제3자 제공→3.3.1 / 국외이전→3.3.4 /
    저장 항목인데 파기·보유기간 미기재→3.4.1. 근거 있는 것만 올린다(과대경보 방지).
    """
    def _c(v: Any) -> str:
        return str(v or "").strip()

    def _real(v: str) -> bool:
        return bool(v) and v not in ("없음", "-", "n/a", "N/A")

    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(text: str, control: str) -> None:
        key = f"{control}|{text}"
        if key not in seen:
            seen.add(key)
            out.append({"text": text, "controls": [control]})

    for r in rows:
        item = _c(r.get("item")) or "개인정보"
        cat = _c(r.get("category"))
        has_store = bool(storage_display(r))
        enc = _c(r.get("encryption"))
        if cat in _SENSITIVE_CATS and has_store and not enc:
            add(f"{item}({cat}) 저장 암호화 미확인 — 저장 시 암호화 적용·확인 필요", CONCERN_CONTROLS["enc"])
        tp = _c(r.get("third_party"))
        if _real(tp):
            add(f"{item} 제3자 제공({tp}) — 제공 동의·계약 근거 확인", CONCERN_CONTROLS["third_party"])
        ov = _c(r.get("overseas"))
        if _real(ov):
            add(f"{item} 국외이전({ov}) — 고지·동의 및 보호조치 확인", CONCERN_CONTROLS["overseas"])
        if item and has_store and not _c(r.get("destruction")) and not _c(r.get("retention")):
            add(f"{item} 보유기간·파기 절차 미기재 — 파기 정책 확인", CONCERN_CONTROLS["dispose"])
    return out


def infer_stage(file_path: str) -> str | None:
    """파일 경로로 처리 단계(수집/저장/이용/파기)를 추정. 불명확하면 None."""
    p = (file_path or "").lower()
    if not p:
        return None
    if any(h in p for h in _DISPOSE_HINTS):
        return "파기"
    if any(h in p for h in _STORE_HINTS):
        return "저장"
    if any(h in p for h in _COLLECT_HINTS):
        return "수집"
    if any(h in p for h in _USE_HINTS):
        return "이용"
    return None


def seed_rows_from_findings(findings: list[dict[str, Any]], *, repo: str = "",
                            existing_keys: set[str] | None = None) -> list[dict[str, Any]]:
    """PII findings → 흐름표 후보 행. 파일 경로로 단계(수집/저장/이용/파기)를 추정해 해당 칸에 코드 위치.

    signup·checkout·form → 수집 / prisma·seed·schema·sql → 저장 / api·service → 이용 / erase·purge → 파기.
    단계 불명확 시 억지로 "저장"으로 몰지 않고 단계·저장칸을 비워 담당자 확정에 맡긴다(근거 없는 저장 주장 방지).
    항목(개인정보 종류)을 못 잡은 finding 은 시드하지 않는다. 중복 방지 키에 line·item 포함.
    """
    existing_keys = existing_keys or set()
    out: list[dict[str, Any]] = []
    for f in findings:
        if not is_pii_finding(f):
            continue
        item = infer_item(f)
        if not item:
            continue  # 개인정보 항목을 특정 못 하면 빈 행을 만들지 않는다.
        file_ = str(f.get("file") or f.get("path") or "")
        line = f.get("line")
        rule = str(f.get("rule_id") or f.get("category") or f.get("rule") or "")
        table = infer_table(f)
        key = f"{repo}|{file_}|{line}|{item}|{table}"  # 같은 파일 내 서로 다른 항목/위치 구분
        if key in existing_keys:
            continue
        existing_keys.add(key)
        loc = f"{file_}:{line}" if file_ and line is not None else file_
        columns = infer_columns(f)
        col_str = ", ".join(columns)
        stage = infer_stage(file_)
        # DB 모델/테이블 정의(테이블·컬럼 근거)가 있으면 '저장' 단계로 확정 — 경로 힌트보다 강한 근거.
        if table or columns:
            stage = "저장"
        # 저장위치 = 테이블.컬럼(둘 다) > 테이블 > 파일:라인(저장 단계인데 근거 약할 때). 근거 없으면 공백.
        if table and col_str:
            store_loc = f"{table}.{col_str}"
        elif table:
            store_loc = f"{table} 테이블"
        elif stage == "저장":
            store_loc = loc            # 지난 갭 해소: 저장 단계인데 테이블 미추출 시 코드 위치라도 남긴다
        else:
            store_loc = ""
        store_tbl = (f"{table} ({loc})" if table else loc) if stage == "저장" else ""
        out.append({
            "item": item,
            "category": infer_category(f),
            "subject": "",
            "collection_source": loc if stage == "수집" else "",
            "storage_location": store_loc,
            "storage_table": store_tbl,
            "storage_column": col_str,
            "encryption": infer_encryption(f),   # 암호화 '상태' 표식(증적) — MORI 가 암호화하는 게 아님
            "purpose": loc if stage == "이용" else "",
            "retention": "",
            "destruction": loc if stage == "파기" else "",
            "third_party": "",
            "overseas": "",
            "note": f"[PII 스캔 시드] {rule} · {loc} · 추정단계 {stage or '미상(담당자 확정 필요)'}".strip(),
            "source": "pii_scan",
            "stage": stage or "",
            "repo": repo or "",
            "file": file_,
            "line": line,
            "rule": rule,
            "table": table,
        })
    return out


# 항상 포함되는 리터럴 값 룰(한국형) — 실제 PII 값 하드코딩 탐지.
_LITERAL_RULES = (
    ("korean-pii-rrn", "WARNING", "주민등록번호로 보이는 값이 하드코딩됨 (개인정보)",
     r"\b\d{6}[-\s]?[1-4]\d{6}\b"),
    ("korean-pii-phone", "INFO", "휴대폰번호로 보이는 값이 하드코딩됨 (개인정보)",
     r"\b01[016789][-\s]?\d{3,4}[-\s]?\d{4}\b"),
    ("korean-pii-card", "WARNING", "카드번호로 보이는 값이 하드코딩됨 (개인정보)",
     r"\b\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}\b"),
)

# DB 테이블/모델 블록 안의 PII — 스니펫에 'model X {'·'CREATE TABLE X' 를 담아
# MORI 가 저장 테이블명을 뽑도록. (저장 단계 행의 '저장위치=테이블' 근거)
_PII_FIELD_ALT = r"(email|phone|mobile|tel|gender|birth|dob|resident|rrn|ssn|jumin|card|account|passport|address|이메일|휴대폰|전화|성별|생년월일|주민|카드|계좌|여권|주소|배송지)"
_TABLE_RULES = (
    ("pii-prisma-model", "INFO", "Prisma 모델(DB 테이블)에 개인정보 필드",
     r"(?is)model\s+[A-Za-z_]\w*\s*\{[^}]*?\b" + _PII_FIELD_ALT + r"\b[^}]*?\}"),
    ("pii-sql-table", "INFO", "SQL 테이블 정의에 개인정보 컬럼",
     r"(?is)create\s+table[^;(]*\([^;]*?\b" + _PII_FIELD_ALT + r"\b[^;]*?\)"),
)


def build_pii_semgrep_rules(custom_terms: list[dict[str, str]] | None = None) -> str:
    """스캔용 Semgrep 룰(YAML) — 리터럴 값 + PII 필드명 기본셋 + 어드민 커스텀 기준.

    custom_terms: [{"term": "배송지|shippingAddr", "item": "주소"}, ...] (term=정규식, item=라벨).
    필드/커스텀 룰의 message 에 항목 라벨을 넣어 MORI 가 infer_item 으로 항목을 잡는다.
    """
    def _q(rx: str) -> str:
        # YAML single-quoted scalar — 내부 홑따옴표만 이스케이프.
        return "'" + str(rx).replace("'", "''") + "'"

    lines = ["rules:"]
    for rid, sev, msg, rx in (*_LITERAL_RULES, *_TABLE_RULES):
        lines += [f"  - id: {rid}", "    languages: [generic]", f"    severity: {sev}",
                  f'    message: "{msg}"', "    patterns:", f"      - pattern-regex: {_q(rx)}"]
    for i, (rx, item) in enumerate(DEFAULT_PII_FIELDS):
        lines += [f"  - id: pii-field-{i}", "    languages: [generic]", "    severity: INFO",
                  f'    message: "{item}(개인정보) 항목이 코드에 사용됨"', "    patterns:",
                  f"      - pattern-regex: {_q(rx)}"]
    for i, ct in enumerate(custom_terms or []):
        term = str((ct or {}).get("term") or "").strip()
        item = str((ct or {}).get("item") or "개인정보").strip() or "개인정보"
        if not term:
            continue
        lines += [f"  - id: pii-custom-{i}", "    languages: [generic]", "    severity: INFO",
                  f'    message: "{item}(개인정보·어드민 기준) 항목이 코드에 사용됨"', "    patterns:",
                  f"      - pattern-regex: {_q(term)}"]
    return "\n".join(lines) + "\n"


def _esc(v: Any) -> str:
    return html.escape(str(v or ""))


def render_data_flow_svg(rows: list[dict[str, Any]]) -> str:
    """흐름표 → 개인정보 처리흐름도(SVG). 행마다 수집→저장→이용→파기 레인 + 화살표.

    새 라이브러리 없이 문자열로 SVG 생성(무의존성 원칙). 저장위치/테이블은 저장 단계에
    표기해 "데이터가 어디에 저장되는지"를 시각화한다.
    """
    col_w, gap, row_h, pad_top, pad_left = 190, 46, 74, 64, 150
    n = max(len(rows), 1)
    width = pad_left + len(STAGES) * col_w + (len(STAGES) - 1) * gap + 30
    height = pad_top + n * (row_h + 18) + 30
    # 팔레트 6색만: 파(#0969DA)·초(#1A7F37)·노(#9A6700)·빨(#D1242F), 배경 흰(#fff), 텍스트 검(#1F2328).
    stage_stroke = {"수집": "#0969DA", "저장": "#1A7F37", "이용": "#9A6700", "파기": "#D1242F"}

    def cell_text(stage: str, r: dict[str, Any]) -> str:
        if stage == "수집":
            return _esc(r.get("collection_source")) or "—"
        if stage == "저장":
            loc = _esc(r.get("storage_location"))
            tbl = _esc(r.get("storage_table"))
            return (loc + ("<br/>" + tbl if tbl else "")) or "—"
        if stage == "이용":
            return _esc(r.get("purpose")) or "—"
        return (_esc(r.get("destruction")) or _esc(r.get("retention")) or "—")

    parts: list[str] = []
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                 f'width="100%" style="max-width:{width}px;font-family:system-ui,sans-serif">')
    parts.append('<defs><marker id="arw" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
                 '<path d="M0,0 L8,4 L0,8 Z" fill="#1F2328"/></marker></defs>')
    # 단계 헤더 — 흰 배경 + 단계색 테두리/글자(팔레트 준수)
    for i, st in enumerate(STAGES):
        x = pad_left + i * (col_w + gap)
        parts.append(f'<rect x="{x}" y="24" width="{col_w}" height="30" rx="6" '
                     f'fill="#ffffff" stroke="{stage_stroke[st]}" stroke-width="1.2"/>')
        parts.append(f'<text x="{x + col_w/2}" y="44" text-anchor="middle" font-size="14" '
                     f'font-weight="700" fill="{stage_stroke[st]}">{st}</text>')
    # 행(항목별 레인)
    for ri, r in enumerate(rows):
        y = pad_top + ri * (row_h + 18)
        item = _esc(r.get("item")) or "(항목 미기재)"
        subj = _esc(r.get("subject"))
        label = item + (f" · {subj}" if subj else "")
        parts.append(f'<text x="12" y="{y + row_h/2}" font-size="12" font-weight="600" fill="#1F2328">{label}</text>')
        for i, st in enumerate(STAGES):
            x = pad_left + i * (col_w + gap)
            parts.append(f'<rect x="{x}" y="{y}" width="{col_w}" height="{row_h}" rx="8" '
                         f'fill="#ffffff" stroke="{stage_stroke[st]}" stroke-width="1.2"/>')
            # 셀 내용(<br/> → tspan 2줄)
            txt = cell_text(st, r)
            lines = txt.split("<br/>")[:2]
            for li, ln in enumerate(lines):
                ln = (ln[:26] + "…") if len(ln) > 27 else ln
                parts.append(f'<text x="{x + col_w/2}" y="{y + 30 + li*18}" text-anchor="middle" '
                             f'font-size="11" fill="#1F2328">{ln}</text>')
            if i < len(STAGES) - 1:
                ax = x + col_w
                parts.append(f'<line x1="{ax}" y1="{y + row_h/2}" x2="{ax + gap - 6}" y2="{y + row_h/2}" '
                             f'stroke="#1F2328" stroke-width="1.6" marker-end="url(#arw)"/>')
        # 제3자/국외 배지
        extra = []
        if str(r.get("third_party") or "").strip() and str(r.get("third_party")).strip() not in ("없음", "-", "n/a"):
            extra.append("제3자제공")
        if str(r.get("overseas") or "").strip() and str(r.get("overseas")).strip() not in ("없음", "-", "n/a"):
            extra.append("국외이전")
        if extra:
            parts.append(f'<text x="{width - 16}" y="{y + row_h/2}" text-anchor="end" font-size="10" '
                         f'fill="#D1242F">{" · ".join(extra)}</text>')
    if not rows:
        parts.append(f'<text x="{width/2}" y="{pad_top + 30}" text-anchor="middle" font-size="13" '
                     f'fill="#1F2328">흐름표가 비어 있습니다 — 행을 추가하거나 PII 스캔으로 시드하세요.</text>')
    parts.append("</svg>")
    return "".join(parts)


def _swimlane_groups(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """스윔레인용 파일(테이블/업무) 그룹 — 각 단계 내용까지 집계."""
    def _c(v: Any) -> str:
        return str(v or "").strip()

    def _real(v: str) -> bool:
        return bool(v) and v not in ("없음", "-", "n/a", "N/A")

    groups: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for r in rows:
        key = _c(r.get("file_name")) or _c(r.get("business")) or _c(r.get("table")) or "(미분류)"
        g = groups.get(key)
        if g is None:
            g = {"name": key, "items": [], "collect": [], "store": [], "use": [], "dispose": [], "linked": []}
            groups[key] = g
            order.append(key)
        for field, dst in (("item", "items"), ("collection_source", "collect"), ("purpose", "use"),
                           ("third_party", "linked")):
            v = _c(r.get(field))
            if (v and v not in g[dst]) and (dst != "linked" or _real(v)):
                g[dst].append(v)
        store = storage_display(r)
        if store and store not in g["store"]:
            g["store"].append(store)
        disp = _c(r.get("destruction")) or _c(r.get("retention"))
        if disp and disp not in g["dispose"]:
            g["dispose"].append(disp)
    return [groups[k] for k in order]


def _table_column_map(rows: list[dict[str, Any]]) -> list[tuple[str, list[str]]]:
    """행들에서 **테이블 → 컬럼 리스트** 집계 — 같은 테이블은 한 줄로 병합(중복 제거).

    table 필드가 비면 storage_location('User.email' 또는 'User.email, phone')에서 테이블·컬럼을
    유도한다. 컬럼도 없으면 항목명으로 폴백. (동일 테이블이 여러 행에 걸쳐도 1회만 나온다.)
    """
    tmap: dict[str, list[str]] = {}
    order: list[str] = []
    for r in rows:
        table = str(r.get("table") or "").strip()
        cols_raw = str(r.get("storage_column") or "").strip()
        loc = str(r.get("storage_location") or "").strip()
        # 테이블 없으면 저장위치 'Table.col…' 에서 유도
        if not table and "." in loc and " " not in loc.split(".", 1)[0]:
            table, tail = loc.split(".", 1)
            table = table.strip()
            if not cols_raw:
                cols_raw = tail.strip()
        if not table:
            raw_tbl = str(r.get("storage_table") or "").strip()
            table = (raw_tbl.split() or [""])[0].split("(")[0].strip() or "(미지정 테이블)"
        cols = [c.strip() for c in cols_raw.split(",") if c.strip()] or [str(r.get("item") or "").strip()]
        if table not in tmap:
            tmap[table] = []
            order.append(table)
        for c in cols:
            if c and c not in tmap[table]:   # 같은 테이블 내 컬럼 중복 제거
                tmap[table].append(c)
    return [(t, tmap[t]) for t in order]


def build_column_item_map(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """**어느 컬럼에 어떤 개인정보 항목이 담기는지** 매칭 — (테이블, 컬럼, 개인정보 항목).

    각 행 = 하나의 개인정보 항목이므로, 그 행의 저장 위치(store 라인 'Table.col' 또는
    storage_location/table+storage_column)에서 (테이블, 컬럼)을 뽑아 항목과 짝짓는다.
    유료 Claude 가 컬럼을 '/'·',' 섞어 보내도 모두 개별 컬럼으로 분해한다. 중복 제거·정렬.
    """
    out: list[dict[str, str]] = []
    seen: set[tuple[str, str, str]] = set()

    def _emit(table: str, col: str, item: str) -> None:
        table, col = table.strip(), col.strip().split("(")[0].strip()
        if not col:
            return
        key = (table or "(미지정)", col, item)
        if key not in seen:
            seen.add(key)
            out.append({"table": key[0], "column": col, "item": item})

    for r in rows:
        item = str(r.get("item") or "").strip() or "?"
        pairs: list[tuple[str, str]] = []
        # 1) store 라인(유료): "User.emailEnc (블라인드 인덱스)" 한 줄씩
        for line in str(r.get("storage_table") or "").split("\n"):
            line = line.strip()
            if not line or line.startswith("보호:"):
                continue
            head = line.split(".", 1)[0]
            if "." in line and " " not in head and "," not in head:
                tbl, rest = line.split(".", 1)
                for col in re.split(r"[,/]", rest.split("(")[0]):
                    if col.strip():
                        pairs.append((tbl, col))
        # 2) 폴백: table 필드/ storage_location + storage_column
        if not pairs:
            tbl = str(r.get("table") or "").strip()
            loc = str(r.get("storage_location") or "").strip()
            cols = str(r.get("storage_column") or "").strip()
            if not tbl and "." in loc and "," not in loc.split(".", 1)[0] and " " not in loc.split(".", 1)[0]:
                tbl = loc.split(".", 1)[0]
                cols = cols or loc.split(".", 1)[1]
            for col in re.split(r"[,/]", cols):
                if col.strip():
                    pairs.append((tbl, col))
        for tbl, col in pairs:
            _emit(tbl, col, item)
    out.sort(key=lambda d: (d["table"], d["column"]))
    return out


def render_data_flow_overview_svg(rows: list[dict[str, Any]]) -> str:
    """총괄 개인정보 흐름도 — **표준 플로우차트**(도형 의미 + 판단 분기).

    타원(시작/끝) · 사각형(처리) · 마름모(판단, Yes/No) · 평행사변형(입출력)으로 위→아래 흐른다:
    시작 → [입력](평행사변형) → [저장 DB: 테이블.컬럼](사각형) → <제3자 제공?>(마름모)
    →Yes [연계기관 제공](평행사변형) / →No [이용](사각형) → <보유기간 경과?>(마름모)
    →Yes [파기](사각형) → 끝 / →No 이용으로 회귀. 무의존성 SVG, 팔레트 6색만.
    """
    groups = _swimlane_groups(rows)[:8]
    tcols = _table_column_map(rows)
    BLUE, GREEN, YELLOW, RED, BLACK = "#0969DA", "#1A7F37", "#9A6700", "#D1242F", "#1F2328"
    collect, use, dispose, linked = [], [], [], []
    for g in groups:
        for src, dst in ((g["collect"], collect), (g["use"], use), (g["dispose"], dispose), (g["linked"], linked)):
            for v in src:
                if v and v not in dst:
                    dst.append(v)
    db_lines = [f"{t}: {', '.join(cs)}" for t, cs in tcols] or ["(테이블 미확인)"]

    nw, cx, bx = 200, 150, 470       # 노드폭, 세로축 좌상단 x, 분기(오른쪽) x
    width = 720
    defs = ('<defs><marker id="ov" markerWidth="9" markerHeight="9" refX="7" refY="4" orient="auto">'
            '<path d="M0,0 L9,4 L0,8 Z" fill="#1F2328"/></marker>'
            '<marker id="ovr" markerWidth="9" markerHeight="9" refX="7" refY="4" orient="auto">'
            '<path d="M0,0 L9,4 L0,8 Z" fill="#D1242F"/></marker></defs>')

    def _txt(x, y, t, size=9, col=BLACK, anchor="middle", bold=False):
        w = ' font-weight="700"' if bold else ""
        return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{col}"{w}>{_esc(t)}</text>'

    def ellipse(x, y, w, h, title):
        return (f'<ellipse cx="{x + w/2}" cy="{y + h/2}" rx="{w/2}" ry="{h/2}" fill="#ffffff" stroke="{BLACK}" stroke-width="1.6"/>'
                + _txt(x + w / 2, y + h / 2 + 3, title, 11, BLACK, bold=True))

    def rect(x, y, w, h, color, title, lines=None):
        s = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="{color}" stroke-width="1.8"/>',
             _txt(x + w / 2, y + 16, title, 11, color, bold=True)]
        maxc = int((w - 16) / 5.4); ly = y + 32
        for ln in (lines or [])[:5]:
            t = _esc(ln); t = (t[:maxc] + "…") if len(t) > maxc + 1 else t
            s.append(f'<text x="{x + 9}" y="{ly}" font-size="9" fill="{BLACK}">{t}</text>'); ly += 12
        return "".join(s)

    def para(x, y, w, h, color, title, lines=None):  # 평행사변형(입출력)
        sk = 14
        pts = f"{x+sk},{y} {x+w},{y} {x+w-sk},{y+h} {x},{y+h}"
        s = [f'<polygon points="{pts}" fill="#ffffff" stroke="{color}" stroke-width="1.8"/>',
             _txt(x + w / 2, y + 16, title, 10.5, color, bold=True)]
        maxc = int((w - 26) / 5.4); ly = y + 31
        for ln in (lines or [])[:4]:
            t = _esc(ln); t = (t[:maxc] + "…") if len(t) > maxc + 1 else t
            s.append(f'<text x="{x + 15}" y="{ly}" font-size="9" fill="{BLACK}">{t}</text>'); ly += 12
        return "".join(s)

    def diamond(x, y, w, h, title):  # 마름모(판단)
        pts = f"{x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h} {x},{y+h/2}"
        return (f'<polygon points="{pts}" fill="#ffffff" stroke="{YELLOW}" stroke-width="1.8"/>'
                + _txt(x + w / 2, y + h / 2 + 3, title, 10, BLACK, bold=True))

    def vary(x, y1, y2, mid="ov"):   # 세로 화살표
        return f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2 - 4}" stroke="{"#D1242F" if mid=="ovr" else BLACK}" stroke-width="1.7" marker-end="url(#{mid})"/>'

    def hary(x1, x2, y, label="", mid="ov"):  # 가로 화살표 + 라벨
        s = [f'<line x1="{x1}" y1="{y}" x2="{x2 - 4}" y2="{y}" stroke="{"#D1242F" if mid=="ovr" else BLACK}" stroke-width="1.7" marker-end="url(#{mid})"/>']
        if label:
            s.append(_txt((x1 + x2) / 2, y - 5, label, 9, BLACK, bold=True))
        return "".join(s)

    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 760" width="100%" '
         f'style="max-width:{width}px;font-family:system-ui,sans-serif">', defs]
    if not rows:
        p.append(_txt(width / 2, 60, "흐름표가 비어 있습니다 — PII 스캔으로 시드하거나 행을 추가하세요.", 13) + "</svg>")
        return "".join(p)

    xc = cx                      # 세로축 노드 좌측 x
    cxm = xc + nw / 2            # 세로축 중심
    # 저장 노드는 '테이블명'만 간결히 — 컬럼 상세는 별도 '테이블·컬럼 매핑' 표에서 본다.
    db_tables = [t for t, _ in tcols] or ["(테이블 미확인)"]
    db_node_lines = db_tables[:4] + (["…"] if len(db_tables) > 4 else []) + ["※ 컬럼 상세: 매핑 표 참고"]
    db_h = max(56, 28 + len(db_node_lines) * 11)
    # y 좌표 누적
    y0 = 12
    y1 = y0 + 44 + 30            # 입력
    y2 = y1 + 50 + 30            # 저장(DB)
    y3 = y2 + db_h + 34          # 제3자 제공? (마름모)
    y4 = y3 + 62 + 34            # 이용
    y5 = y4 + 50 + 34            # 보유기간 경과? (마름모)
    y6 = y5 + 62 + 34            # 파기
    y7 = y6 + 50 + 30            # 끝
    # 도형
    p.append(ellipse(xc + 20, y0, nw - 40, 44, "정보주체 (고객)"))   # 흐름 시작 = 고객
    p.append(para(xc, y1, nw, 50, BLUE, "수집 (개인정보 입력)", collect[:3] or ["개인정보 제공"]))
    p.append(rect(xc, y2, nw, db_h, GREEN, "저장 (DB)", db_node_lines))
    p.append(diamond(xc, y3, nw, 62, "제3자 제공?"))
    p.append(rect(xc, y4, nw, 50, YELLOW, "이용", use[:3] or ["처리 목적"]))
    p.append(diamond(xc, y5, nw, 62, "보유기간 경과·파기사유?"))
    p.append(rect(xc, y6, nw, 50, RED, "파기", dispose[:2] or ["처리방침에 따라 파기"]))
    p.append(ellipse(xc + 30, y7, nw - 60, 44, "파기 완료"))
    # 세로 화살표(스파인)
    p.append(vary(cxm, y0 + 44, y1))
    p.append(vary(cxm, y1 + 50, y2, ) + _txt(cxm + 12, (y1 + 50 + y2) / 2, "수집", 8, BLACK, anchor="start"))
    p.append(vary(cxm, y2 + db_h, y3, ) + _txt(cxm + 12, (y2 + db_h + y3) / 2, "저장", 8, BLACK, anchor="start"))
    p.append(vary(cxm, y3 + 62, y4) + _txt(cxm + 8, (y3 + 62 + y4) / 2, "No", 8, BLACK, anchor="start"))
    p.append(vary(cxm, y4 + 50, y5) + _txt(cxm + 12, (y4 + 50 + y5) / 2, "이용", 8, BLACK, anchor="start"))
    p.append(vary(cxm, y5 + 62, y6, "ovr") + _txt(cxm + 8, (y5 + 62 + y6) / 2, "Yes", 8, RED, anchor="start"))
    p.append(vary(cxm, y6 + 50, y7))
    # 분기: 제3자 제공? →Yes→ 연계기관(오른쪽 평행사변형), 다시 스파인 복귀
    if linked:
        by = y3 + 8
        p.append(para(bx, by, 190, 54, RED, "연계기관 제공(제3자)", linked[:3]))
        p.append(hary(xc + nw, bx, y3 + 31, "Yes", "ovr"))
    else:
        p.append(_txt(xc + nw + 60, y3 + 34, "제3자 제공 없음", 9, BLACK, anchor="start"))
    # 분기: 보유기간 경과? →No→ 이용으로 회귀(오른쪽으로 돌아 위로)
    rbx = bx + 40
    p.append(f'<line x1="{xc + nw}" y1="{y5 + 31}" x2="{rbx}" y2="{y5 + 31}" stroke="{BLACK}" stroke-width="1.5"/>')
    p.append(f'<line x1="{rbx}" y1="{y5 + 31}" x2="{rbx}" y2="{y4 + 25}" stroke="{BLACK}" stroke-width="1.5"/>')
    p.append(f'<line x1="{rbx}" y1="{y4 + 25}" x2="{xc + nw + 4}" y2="{y4 + 25}" stroke="{BLACK}" stroke-width="1.5" marker-end="url(#ov)"/>')
    p.append(_txt(rbx - 40, y5 + 24, "No(계속 이용)", 8, BLACK, anchor="middle"))
    p.append("</svg>")
    return "".join(p)


# 요약용 개인정보 항목 정규화 — 표기·조합이 다른 동의어를 한 항목으로 병합해
# "이메일, 이메일" 같은 중복 카운트를 막는다(상세표는 원문 유지, 요약 집계만 정규화).
_ITEM_SYNONYMS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)e-?mail|이메일|메일"), "이메일"),
    (re.compile(r"(?i)phone|mobile|tel|휴대폰|전화|연락처"), "전화번호"),
    (re.compile(r"(?i)address|주소|배송지"), "주소"),
    (re.compile(r"(?i)birth|dob|생년월일|생일"), "생년월일"),
    (re.compile(r"(?i)resident|\brrn\b|ssn|jumin|주민등록번호|주민번호"), "주민등록번호"),
    (re.compile(r"(?i)passport|여권"), "여권번호"),
    (re.compile(r"(?i)\bcard\b|카드번호"), "카드번호"),
    (re.compile(r"(?i)account|계좌"), "계좌번호"),
    (re.compile(r"(?i)gender|성별"), "성별"),
    (re.compile(r"(?i)\bname\b|성명"), "이름"),
)
_ITEM_SPLIT = re.compile(r"[/,·|()\n]+")


def _canon_pii_item(frag: str) -> str:
    """항목 조각 하나를 표준 라벨로 정규화(매칭 없으면 공백 정리만)."""
    t = re.sub(r"\s+", " ", frag.strip())
    if not t:
        return ""
    for pat, label in _ITEM_SYNONYMS:
        if pat.search(t):
            return label
    return t


def distinct_pii_items(rows: list[dict[str, Any]]) -> list[str]:
    """요약용 개인정보 항목 목록 — 조합 항목을 분리·병합해 중복 없이(등장 순서 유지)."""
    seen: dict[str, None] = {}
    for r in rows:
        raw = str(r.get("item") or "").strip()
        if not raw:
            continue
        for frag in _ITEM_SPLIT.split(raw):
            c = _canon_pii_item(frag)
            if c and c not in seen:
                seen[c] = None
    return list(seen.keys())


def distinct_stores(rows: list[dict[str, Any]]) -> list[str]:
    """요약용 저장 위치 목록 — 공백·대소문자 정규화 후 중복 제거(등장 순서 유지)."""
    seen: dict[str, str] = {}
    for r in rows:
        raw = re.sub(r"\s+", " ", str(r.get("storage_location") or "").strip())
        if not raw:
            continue
        key = raw.lower()
        if key not in seen:
            seen[key] = raw
    return list(seen.values())


def render_data_flow_pdf(rows: list[dict[str, Any]], *, generated_at: str = "",
                         gaps: list[Any] | None = None, summary: dict[str, Any] | None = None,
                         lang: str = "ko") -> bytes:
    """개인정보 처리흐름표 PDF(감사관 제출용). reportlab 필요. 팔레트 6색만.

    가로 A4에 항목별 구분·수집→저장→이용→파기 + 제3자/국외 표 + 파기 개선 갭.
    AI(유료 fullscan) 결과의 다중라인·암호화·갭까지 담아 감사 제출 수준으로 렌더한다.
    """
    gaps = gaps or []
    summary = summary or {}
    try:
        from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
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
    import io

    from mori_soc.services.pdf import fit_text, wrap_text
    from mori_soc.services.pdf import get_pdf_font as _get_pdf_font
    from mori_soc.util import fmt_local

    BLACK, WHITE, NEUTRAL = colors.HexColor("#1F2328"), colors.white, colors.HexColor("#D8DEE4")
    BLUE, GREEN, YELLOW, RED = (colors.HexColor("#0969DA"), colors.HexColor("#1A7F37"),
                               colors.HexColor("#9A6700"), colors.HexColor("#D1242F"))
    STAGE_COLOR = {"수집": BLUE, "저장": GREEN, "이용": YELLOW, "파기": RED}

    font = _get_pdf_font()
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("pdf_h1", parent=styles["Title"], fontName=font, fontSize=15, leading=19,
                        spaceAfter=2, textColor=BLACK)
    meta = ParagraphStyle("pdf_meta", parent=styles["Normal"], fontName=font, fontSize=8.5, leading=12, textColor=BLACK)
    h2 = ParagraphStyle("pdf_h2", parent=styles["Heading2"], fontName=font, fontSize=11, leading=14,
                        spaceBefore=10, spaceAfter=4, textColor=BLACK, keepWithNext=1)   # 제목만 쪽 끝에 남지 않게
    body = ParagraphStyle("pdf_body", parent=styles["Normal"], fontName=font, fontSize=9, leading=13, textColor=BLACK)
    cell = ParagraphStyle("pdf_cell", parent=styles["Normal"], fontName=font, fontSize=8, leading=10.5, textColor=BLACK)
    hcell = ParagraphStyle("pdf_hcell", parent=cell, textColor=WHITE)  # 헤더는 흰 글자(검 배경 위)

    def esc(s: Any) -> str:
        return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def val(s: Any) -> str:
        # 다중라인(\n)을 <br/>로 — AI 결과의 여러 위치·경로가 줄바꿈으로 보이게.
        return esc(s).replace("\n", "<br/>") if str(s or "").strip() else "—"

    # ── UI 언어(ko/en) — 구조 라벨은 t(), 데이터는 pick(). (사용자 입력값은 그대로) ──
    _en = str(lang).lower() == "en"

    def t(ko: str, en: str) -> str:
        return en if _en else ko

    _STG_EN = {"수집": "Collect", "저장": "Store", "이용": "Use", "파기": "Dispose"}

    def stg(k: str) -> str:
        return _STG_EN[k] if _en else k

    # ── 총괄 스윔레인 흐름도 — 출발점=정보주체(고객). 팔레트 테두리 박스 + 화살표 ────────
    # (reportlab 은 y축이 아래→위. 한 행=개인정보 파일. 6개까지 그리고 초과분은 상세표로.)
    def _fit(s: Any, width: float, size: float) -> str:
        # 글자 수가 아니라 실제 폭으로 자른다 — 폭이 남는데 잘리거나(영문 식별자) 한글이 상자 밖으로 넘치던 것(QA 2026-12-19)
        return fit_text(str(s or ""), width, font, size)

    def _box_text(x: float, y: float, w: float, h: float, s: Any, d: Any, size: float = 7) -> None:
        """상자 가운데에 최대 두 줄 — 한 줄에 안 들어가면 줄바꿈하고, 그래도 넘치면 둘째 줄 끝에 …"""
        lines = wrap_text(str(s or "—"), w - 8, font, size, max_lines=2)
        top_y = y + h / 2 - 3 + (len(lines) - 1) * (size + 1.5) / 2
        for i, ln in enumerate(lines):
            d.add(String(x + w / 2, top_y - i * (size + 1.5), ln, fontName=font, fontSize=size,
                         fillColor=BLACK, textAnchor="middle"))

    def _flow_drawing(width: float) -> "Drawing":
        groups = _swimlane_groups(rows)[:6]
        STG = ("수집", "저장", "이용", "파기")
        subj_w, link_w, gx, row_h, rgap = 78, 74, 15, 38, 8
        n = max(len(groups), 1)
        col_w = (width - subj_w - link_w - 5 * gx) / 4
        height = 18 + n * (row_h + rgap)
        d = Drawing(width, height)
        top = height - 14

        def lab(x: float, w: float, t: str, col: Any) -> None:
            d.add(String(x + w / 2, height - 9, t, fontName=font, fontSize=7.5, fillColor=col, textAnchor="middle"))
        lab(0, subj_w, t("정보주체(고객)", "Data subject"), BLUE)
        hx = subj_w + gx
        for st in STG:
            lab(hx, col_w, stg(st), STAGE_COLOR[st]); hx += col_w + gx
        lab(hx, link_w, t("연계기관", "Recipient"), BLACK)

        subj_h = n * (row_h + rgap) - rgap
        subj_y = top - subj_h
        d.add(Rect(0, subj_y, subj_w, subj_h, rx=6, ry=6, strokeColor=BLUE, strokeWidth=1.4, fillColor=WHITE))
        d.add(String(subj_w / 2, subj_y + subj_h / 2, t("정보주체", "Subject"), fontName=font, fontSize=9, fillColor=BLACK, textAnchor="middle"))

        for ri, g in enumerate(groups):
            y = top - (ri + 1) * row_h - ri * rgap
            cx = subj_w + gx
            d.add(Line(subj_w, y + row_h / 2, cx - 3, y + row_h / 2, strokeColor=BLACK, strokeWidth=1))
            content = {"수집": g["collect"], "저장": g["store"], "이용": g["use"], "파기": g["dispose"]}
            x = cx
            for si, st in enumerate(STG):
                col = STAGE_COLOR[st]
                d.add(Rect(x, y, col_w, row_h, rx=5, ry=5, strokeColor=col, strokeWidth=1.1, fillColor=WHITE))
                _box_text(x, y, col_w, row_h, content[st][0] if content[st] else "—", d)
                if si < len(STG) - 1:
                    ax = x + col_w
                    d.add(Line(ax, y + row_h / 2, ax + gx - 3, y + row_h / 2, strokeColor=BLACK, strokeWidth=1))
                x += col_w + gx
            if g["linked"]:
                d.add(Rect(x, y, link_w, row_h, rx=5, ry=5, strokeColor=RED, strokeWidth=1.1, fillColor=WHITE))
                _box_text(x, y, link_w, row_h, g["linked"][0], d)
            d.add(String(cx, y + row_h + 1, _fit(g["name"], col_w * 2, 6), fontName=font, fontSize=6, fillColor=BLACK))
        return d

    # ── 총괄 흐름도(표준 플로우차트) — 타원·사각형·마름모·평행사변형 + Yes/No 분기 ──────────
    def _overview_drawing(width: float) -> "Drawing":
        from reportlab.graphics.shapes import Ellipse
        groups = _swimlane_groups(rows)[:8]
        tcols = _table_column_map(rows)
        collect, use, dispose, linked = [], [], [], []
        for g in groups:
            for src, dst in ((g["collect"], collect), (g["use"], use), (g["dispose"], dispose), (g["linked"], linked)):
                for v in src:
                    if v and v not in dst:
                        dst.append(v)
        # 저장 노드는 테이블명만(컬럼 상세는 별도 '테이블·컬럼 매핑' 표 페이지).
        db_tables = [tb for tb, _ in tcols] or [t("(테이블 미확인)", "(table unknown)")]
        db_node_lines = db_tables[:3] + (["…"] if len(db_tables) > 3 else [])

        nw = 150
        cx = width * 0.32          # 세로 스파인 중심
        xl = cx - nw / 2
        bx = cx + nw / 2 + 70      # 분기(오른쪽)
        db_h = min(52, max(34, 18 + len(db_node_lines) * 7))
        # y(위→아래) — reportlab 은 아래가 0 이므로 top 에서 내려가며 배치. 세로 1페이지에 압축.
        gap = 12
        heights = [34, 34, db_h, 40, 34, 40, 34, 34]   # 시작·입력·저장·판단·이용·판단·파기·끝
        total = sum(heights) + gap * (len(heights) - 1) + 10
        d = Drawing(width, total)
        ys = []
        cur = total - 10
        for h in heights:
            cur -= h
            ys.append(cur)
            cur -= gap
        y_start, y_in, y_store, y_d1, y_use, y_d2, y_disp, y_end = ys

        def title_lines(x, yy, w, h, color, title, lines, tsize=7.5):
            d.add(String(x + w / 2, yy + h - 11, title, fontName=font, fontSize=tsize, fillColor=color, textAnchor="middle"))
            ly = yy + h - 20
            for ln in (lines or [])[:4]:
                d.add(String(x + 5, ly, _fit(ln, w - 10, 6), fontName=font, fontSize=6, fillColor=BLACK)); ly -= 7.5

        def rectn(x, yy, w, h, color, title, lines=None):
            d.add(Rect(x, yy, w, h, rx=4, ry=4, strokeColor=color, strokeWidth=1.4, fillColor=WHITE))
            title_lines(x, yy, w, h, color, title, lines)

        def paran(x, yy, w, h, color, title, lines=None):
            sk = 10
            d.add(Polygon([x + sk, yy + h, x + w, yy + h, x + w - sk, yy, x, yy], strokeColor=color, strokeWidth=1.4, fillColor=WHITE))
            title_lines(x, yy, w, h, color, title, lines)

        def diamondn(x, yy, w, h, title):
            d.add(Polygon([x + w / 2, yy + h, x + w, yy + h / 2, x + w / 2, yy, x, yy + h / 2], strokeColor=YELLOW, strokeWidth=1.4, fillColor=WHITE))
            d.add(String(x + w / 2, yy + h / 2 - 2, title, fontName=font, fontSize=6.4, fillColor=BLACK, textAnchor="middle"))

        def ellipsen(x, yy, w, h, title):
            d.add(Ellipse(x + w / 2, yy + h / 2, w / 2, h / 2, strokeColor=BLACK, strokeWidth=1.4, fillColor=WHITE))
            d.add(String(x + w / 2, yy + h / 2 - 2, title, fontName=font, fontSize=7.5, fillColor=BLACK, textAnchor="middle"))

        def vdown(y1, y2, label="", color=BLACK):
            d.add(Line(cx, y1, cx, y2 + 4, strokeColor=color, strokeWidth=1.3))
            d.add(Polygon([cx, y2, cx - 2.5, y2 + 5, cx + 2.5, y2 + 5], fillColor=color, strokeColor=color))
            if label:
                d.add(String(cx + 6, (y1 + y2) / 2, label, fontName=font, fontSize=6, fillColor=color, textAnchor="start"))

        ellipsen(xl + 20, y_start, nw - 40, 40, t("정보주체 (고객)", "Data subject"))   # 흐름 시작 = 고객
        paran(xl, y_in, nw, 40, BLUE, t("수집 (개인정보 입력)", "Collect (input)"), collect[:2] or [t("개인정보 제공", "personal data")])
        rectn(xl, y_store, nw, db_h, GREEN, t("저장 (DB)", "Store (DB)"), db_node_lines)
        diamondn(xl, y_d1, nw, 46, t("제3자 제공?", "3rd-party?"))
        rectn(xl, y_use, nw, 40, YELLOW, t("이용", "Use"), use[:2] or [t("처리 목적", "purpose")])
        diamondn(xl, y_d2, nw, 46, t("보유기간 경과·파기?", "Retention over?"))
        rectn(xl, y_disp, nw, 40, RED, t("파기", "Dispose"), dispose[:1] or [t("처리방침 파기", "policy disposal")])
        ellipsen(xl + 25, y_end, nw - 50, 40, t("파기 완료", "Disposed"))
        # 스파인 화살표
        vdown(y_start, y_in + 40)
        vdown(y_in, y_store + db_h, stg("수집"))
        vdown(y_store, y_d1 + 46, stg("저장"))
        vdown(y_d1, y_use + 40, "No")
        vdown(y_use, y_d2 + 46, stg("이용"))
        vdown(y_d2, y_disp + 40, "Yes", RED)
        vdown(y_disp, y_end + 40)
        # 분기: 제3자 제공? →Yes→ 연계기관
        if linked:
            paran(bx, y_d1 + 3, 150, 42, RED, t("연계기관 제공(제3자)", "3rd-party recipient"), linked[:2])
            d.add(Line(xl + nw, y_d1 + 23, bx - 2, y_d1 + 23, strokeColor=RED, strokeWidth=1.3))
            d.add(Polygon([bx, y_d1 + 23, bx - 5, y_d1 + 20.5, bx - 5, y_d1 + 25.5], fillColor=RED, strokeColor=RED))
            d.add(String((xl + nw + bx) / 2, y_d1 + 26, "Yes", fontName=font, fontSize=6, fillColor=RED, textAnchor="middle"))
        return d

    # ── 상세 표(헤더 흰 글자) ──────────────────────────────────────────────────
    headers = ([t("개인정보 항목", "PII item"), t("구분", "Category"), stg("수집"),
                t("저장(테이블·컬럼)", "Store (table·column)"), stg("이용"), stg("파기"),
                t("제3자·국외", "3rd-party·overseas")])
    data = [[Paragraph(f"<b>{esc(h)}</b>", hcell) for h in headers]]
    for r in rows:
        store = val(r.get("storage_location"))
        tbl = val(r.get("storage_table"))
        store_cell = (store + ("<br/>" + tbl if tbl != "—" else "")) if store != "—" else tbl
        keep = val(r.get("destruction"))
        ret = val(r.get("retention"))
        dispose_cell = keep if keep != "—" else ret
        share = " / ".join(x for x in [
            (t("제3자: ", "3rd-party: ") + esc(r.get("third_party")).replace("\n", " ")) if str(r.get("third_party") or "").strip() else "",
            (t("국외: ", "overseas: ") + esc(r.get("overseas")).replace("\n", " ")) if str(r.get("overseas") or "").strip() else "",
        ] if x) or "—"
        data.append([Paragraph(v, cell) for v in (
            val(r.get("item")), val(r.get("category")), val(r.get("collection_source")),
            store_cell, val(r.get("purpose")), dispose_cell, share)])
    widths = [26 * mm, 16 * mm, 42 * mm, 46 * mm, 46 * mm, 42 * mm, 32 * mm]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), BLACK), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("GRID", (0, 0), (-1, -1), 0.4, NEUTRAL), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))

    # ── 처리 단계 설명·요약용 집계 ────────────────────────────────────────────────
    items = distinct_pii_items(rows)
    stores = distinct_stores(rows)
    n_third = sum(1 for r in rows if str(r.get("third_party") or "").strip() not in ("", "없음", "-", "n/a"))
    n_over = sum(1 for r in rows if str(r.get("overseas") or "").strip() not in ("", "없음", "-", "n/a"))
    n_ret = sum(1 for r in rows if str(r.get("retention") or r.get("destruction") or "").strip())
    enc = str(summary.get("encryption") or "").strip()

    def _distinct(field: str) -> list[str]:
        out: list[str] = []
        for r in rows:
            for v in str(r.get(field) or "").replace("\n", ",").split(","):
                v = v.strip()
                if v and v not in out:
                    out.append(v)
        return out

    def _join(lst: list[str], n: int = 8) -> str:
        if not lst:
            return "—"
        return ", ".join(lst[:n]) + ((f" +{len(lst) - n} more" if _en else f" 외 {len(lst) - n}종") if len(lst) > n else "")

    collect_srcs = _distinct("collection_source")
    purposes = _distinct("purpose")
    recipients = classify_external_recipients(rows)
    overview = build_file_overview(rows)
    concerns = derive_concerns(rows)

    buf = io.BytesIO()
    docp = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                             topMargin=13 * mm, bottomMargin=12 * mm, title=("MORI Personal Data Flow" if _en else "MORI 개인정보 처리흐름표"))
    content_w = landscape(A4)[0] - 24 * mm
    note_style = ParagraphStyle("pdf_note", parent=cell, textColor=BLACK)

    # ══ 본문(감사관용): 처리 흐름을 '어떻게 처리되는가'로 설명. 개발 상세는 부록 A ══
    story: list[Any] = [Paragraph(t("개인정보 처리흐름표 (ISMS-P 3.1 수집 · 3.2 이용/제공 · 3.4 파기)",
                                    "Personal Data Flow (ISMS-P 3.1 Collect · 3.2 Use/Provide · 3.4 Dispose)"), h1)]
    sub = (f"{len(rows)} " + t("항목", "items")) + (f" · {t('생성','generated')} {esc(fmt_local(generated_at))}" if generated_at else "") + t(" · MORI 코드 리뷰 파이프라인", " · MORI code-review pipeline")
    story.append(Paragraph(sub, meta))
    story.append(Paragraph(t(
        "이 문서는 개인정보가 <b>수집 → 저장 → 이용 → 파기</b> 각 단계에서 어떻게 처리되는지를 설명하는 "
        "ISMS-P 개인정보 처리단계 증적입니다. 개발 상세(DB 테이블·컬럼·코드 위치)는 <b>이 문서 끝의 부록 A</b>에 실었습니다. "
        "MORI 는 고객 코드를 저장하지 않고 스캔 결과만 받으며, 저장위치·이용목적·보관/파기는 담당자가 확정합니다.",
        "This document explains how personal data is processed at each stage — <b>Collect → Store → Use → Dispose</b> "
        "(ISMS-P processing-stage evidence). Development details (DB table·column·code location) are in <b>Appendix A at the end of this document</b>. "
        "MORI does not store customer code — only scan results; storage/purpose/retention are confirmed by the data officer."), body))
    story.append(Paragraph(t("총괄 개인정보 흐름도", "Overall data-flow"), h2))
    story += [_overview_drawing(content_w), Spacer(1, 6)]
    story.append(Paragraph(t("상세 흐름도 (파일별)", "Detailed flow (per file)"), h2))
    story += [_flow_drawing(content_w), Spacer(1, 4)]

    # ── 처리 단계 설명(서술) — 개발 상세 없이 '어떻게 처리되는가' ──────────────────
    story.append(Paragraph(t("처리 단계 설명", "Processing stages"), h2))
    if _en:
        steps_txt = (
            f"· <b>Collect (3.1)</b> — {len(items)} PII item(s) collected at {_join(collect_srcs)}. Items: {_join(items)}.<br/>"
            f"· <b>Store (3.2)</b> — stored across {len(stores)} location(s)"
            + (f" (encryption: {esc(enc)})" if enc else "") + ". See <b>Appendix A at the end of this document</b> for DB table·column·code location.<br/>"
            f"· <b>Use/Provide (3.2)</b> — purposes: {_join(purposes)}. 3rd-party {n_third} · overseas {n_over}.<br/>"
            f"· <b>Dispose (3.4)</b> — {n_ret}/{len(rows)} item(s) have retention·disposal defined"
            + (f" ({len(gaps)} gap(s) — see concerns below)" if gaps else "") + ".")
    else:
        steps_txt = (
            f"· <b>수집(3.1)</b> — {len(items)}종의 개인정보를 {_join(collect_srcs)} 지점에서 수집합니다. 수집 항목: {_join(items)}.<br/>"
            f"· <b>저장(3.2)</b> — 수집한 개인정보는 {len(stores)}개 저장 위치에 보관됩니다"
            + (f" (저장 암호화: {esc(enc)})" if enc else "") + ". 구체적 DB 테이블·컬럼·코드 위치는 <b>이 문서 끝의 부록 A</b> 참고.<br/>"
            f"· <b>이용/제공(3.2)</b> — 주요 처리 목적: {_join(purposes)}. 제3자 제공 {n_third}건 · 국외 이전 {n_over}건.<br/>"
            f"· <b>파기(3.4)</b> — 전체 {len(rows)}개 항목 중 {n_ret}개에 보유기간·파기 방식이 정의되어 있습니다"
            + (f" (개선 지점 {len(gaps)}건 — 아래 우려사항 참고)" if gaps else "") + ".")
    story.append(Paragraph(steps_txt, body))
    story.append(Spacer(1, 6))

    # ── 외부 수신자 구분(위탁·제3자 제공·국외이전 후보) — #7 ─────────────────────
    if recipients:
        story.append(Paragraph(t("외부 수신자 구분 (위탁 · 제3자 제공 · 국외이전 후보)",
                                 "External recipients (processor · 3rd-party · overseas candidates)"), h2))
        story.append(Paragraph(t(
            "코드·설정상 외부로 개인정보가 전송되는 수신자를 후보 유형으로 구분한 표입니다. "
            "<b>법적 구분(위탁/제3자/국외)은 개인정보 담당자가 확정</b>하며, MORI 는 검토 대상만 제시합니다.",
            "Recipients that code/config send personal data to, grouped by candidate type. "
            "<b>Legal classification (processor/3rd-party/overseas) is confirmed by the data officer</b>; MORI only surfaces candidates."), body))
        rc_head = [t("수신자","Recipient"), t("후보 유형","Candidate type"), t("항목","Items"), t("처리 목적","Purpose"), t("국외","Overseas")]
        rc_data = [[Paragraph(f"<b>{esc(h)}</b>", hcell) for h in rc_head]]
        for rc in recipients:
            rc_data.append([Paragraph(esc(rc["recipient"]) or "—", cell),
                            Paragraph(esc(rc["candidate_types"]) or "—", cell),
                            Paragraph(esc(rc["items"]) or "—", cell),
                            Paragraph(esc(rc["purpose"]) or "—", cell),
                            Paragraph(esc(rc["overseas"]) or "—", cell)])
        rc_table = Table(rc_data, colWidths=[44 * mm, 42 * mm, 60 * mm, 60 * mm, 34 * mm], repeatRows=1)
        rc_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (-1, 0), BLACK), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("GRID", (0, 0), (-1, -1), 0.4, NEUTRAL), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [rc_table, Spacer(1, 6)]
    # ── 개인정보 파일 개요(파일=테이블/업무 단위) — 레퍼런스 ③ ─────────────────────
    if overview:
        story.append(Paragraph(t("개인정보 파일 개요", "Personal data file overview"), h2))
        ov_head = [t("파일명","File"), t("정보주체 수","Subjects"), t("개인정보 항목(필수/선택)","Items (required/optional)"), t("제3자 제공","3rd-party"), t("처리 목적","Purpose")]
        ov_data = [[Paragraph(f"<b>{esc(h)}</b>", hcell) for h in ov_head]]
        _req_l, _opt_l = t("[필수]","[required]"), t("[선택]","[optional]")
        for o in overview:
            req = esc(o["required_items"]) or "—"
            opt = esc(o["optional_items"])
            items_cell = f"{_req_l} {req}" + (f"<br/>{_opt_l} {opt}" if opt else "")
            ov_data.append([Paragraph(v, cell) for v in (
                esc(o["file_name"]) or "—", esc(o["subject_count"]) or t("미기재","n/a"),
                items_cell, esc(o["third_party"]) or t("없음","none"), esc(o["purpose"]) or "—")])
        ov_widths = [40 * mm, 24 * mm, 96 * mm, 40 * mm, 50 * mm]
        ov_table = Table(ov_data, colWidths=ov_widths, repeatRows=1)
        ov_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 0), (-1, 0), BLACK), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("GRID", (0, 0), (-1, -1), 0.4, NEUTRAL), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story += [ov_table, Spacer(1, 8)]

    # ── 우려사항 및 통제 매핑(레퍼런스 ② 붉은 우려사항) ─────────────────────────────
    if concerns or gaps:
        story.append(Paragraph(t("우려사항 및 통제 매핑", "Concerns & control mapping"), h2))
        red = ParagraphStyle("pdf_gap", parent=body, textColor=RED)
        lines = [f"· {esc(c['text'])} <b>[{esc(', '.join(c['controls']))}]</b>" for c in concerns]
        lines += ["· " + esc(g) for g in gaps]
        story.append(Paragraph("<br/>".join(lines), red))
        story.append(Spacer(1, 6))

    # ── 요약(통제 정합) — ISMS-P 3.x 통제별로 정리 ────────────────────────────────
    story.append(Paragraph(t("요약 (통제 정합)", "Summary (control-aligned)"), h2))
    if _en:
        summ_txt = (
            f"· <b>[3.1 Collection·Use]</b> {len(items)} item(s) · {len(collect_srcs)} source(s)<br/>"
            f"· <b>[3.2 Use·Provide]</b> {len(purposes)} purpose(s) · 3rd-party {n_third} · overseas {n_over}<br/>"
            f"· <b>[3.3 Outsourcing]</b> {len(recipients)} external recipient candidate(s) (officer confirms legal type)<br/>"
            f"· <b>[3.4 Disposal]</b> retention·disposal defined {n_ret}/{len(rows)}"
            + (f" · {len(gaps)} gap(s)" if gaps else "") + "<br/>"
            f"· <b>[2.7/3.2 Protection]</b> storage encryption: {esc(enc) if enc else 'not stated (officer to confirm)'}")
    else:
        summ_txt = (
            f"· <b>[3.1 개인정보 수집·이용]</b> 수집 항목 {len(items)}종 · 수집 출처 {len(collect_srcs)}곳<br/>"
            f"· <b>[3.2 개인정보 이용·제공]</b> 이용 목적 {len(purposes)}종 · 제3자 제공 {n_third}건 · 국외 이전 {n_over}건<br/>"
            f"· <b>[3.3 개인정보 위탁]</b> 외부 수신자 후보 {len(recipients)}건 (법적 구분은 담당자 확정)<br/>"
            f"· <b>[3.4 개인정보 파기]</b> 보유기간·파기 정의 {n_ret}/{len(rows)} 항목"
            + (f" · 개선 지점 {len(gaps)}건" if gaps else "") + "<br/>"
            f"· <b>[2.7/3.2 개인정보 보호]</b> 저장 암호화: {esc(enc) if enc else '미기재(담당자 확인 필요)'}")
    story.append(Paragraph(summ_txt, body))
    story.append(Spacer(1, 6))
    story.append(Paragraph(t(
        "용어 · '구분' = 민감도(일반/고유식별/비밀/금융). 단계: 수집(3.1)=개인정보를 받는 지점 / 저장(3.2)=보관 위치 / "
        "이용(3.2)=사용·마스킹·제공 / 파기(3.4)=삭제·익명화. '—' 는 미기재. 무료 스캔은 후보, 유료 Claude 는 암호화·마스킹·파기 갭까지 채운다.",
        "Terms · 'Category' = sensitivity (general/unique-id/secret/financial). Stages: Collect(3.1)=intake / Store(3.2)=location / "
        "Use(3.2)=use·mask·provide / Dispose(3.4)=delete·anonymize. '—' = not stated. Free scan = candidates; paid Claude fills encryption·masking·disposal gaps."),
        note_style))

    # ══ 부록 A (별도 페이지): 개발 상세 — DB 테이블·컬럼·코드 위치 ═══════════════════
    from reportlab.platypus import PageBreak
    story.append(PageBreak())
    story.append(Paragraph(t("부록 A. 개발 상세 — DB 테이블·컬럼·코드 위치",
                             "Appendix A. Development detail — DB table·column·code location"), h2))
    story.append(Paragraph(t(
        "코드 스캔(Semgrep, 고객 CI)에서 자동 발견된 개인정보 처리 지점의 <b>기술 매핑</b>입니다. "
        "'저장(테이블·컬럼)' 열의 <b>src/…:라인</b> 은 코드 위치이며, 담당자가 실제 저장·처리를 확정합니다. "
        "(본문의 처리 설명과 분리해 개발 상세만 모았습니다.)",
        "Technical mapping of personal-data processing points auto-found by code scan (Semgrep, customer CI). "
        "In the 'Store (table·column)' column, <b>src/…:line</b> is a code location; the data officer confirms actual storage. "
        "(Development detail is separated from the processing narrative in the body.)"), body))
    story.append(Paragraph(t("<b>A-1. 처리흐름 상세 (항목별)</b>", "<b>A-1. Processing detail (per item)</b>"), note_style))
    story.append(table if rows else Paragraph(t("흐름표가 비어 있습니다 — 스캔에서 개인정보가 발견되지 않았거나 행이 미작성 상태입니다.",
                                                "Flow table is empty — no PII found in scan, or rows not yet filled."), body))
    ci_map = build_column_item_map(rows)
    if ci_map:
        story.append(Spacer(1, 6))
        story.append(Paragraph(t("<b>A-2. DB 컬럼 ↔ 개인정보 항목 매칭</b> (어느 컬럼에 어떤 개인정보가 담기는지)",
                                 "<b>A-2. DB column ↔ PII item mapping</b> (which column holds which PII)"), note_style))
        ci_head = [t("DB 테이블","DB table"), t("컬럼","Column"), t("개인정보 항목","PII item")]
        ci_data = [[Paragraph(f"<b>{esc(h)}</b>", hcell) for h in ci_head]]
        for m in ci_map:
            ci_data.append([Paragraph(esc(m["table"]), cell), Paragraph(esc(m["column"]), cell),
                            Paragraph(esc(m["item"]), cell)])
        ci_table = Table(ci_data, colWidths=[60 * mm, 110 * mm, 70 * mm], repeatRows=1)
        ci_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (-1, 0), BLACK), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("GRID", (0, 0), (-1, -1), 0.4, NEUTRAL), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ci_table)

    docp.build(story)
    return buf.getvalue()


__all__ = ["STAGES", "FLOW_FIELDS", "DEFAULT_PII_FIELDS", "is_pii_finding", "infer_item", "infer_stage",
           "infer_table", "infer_columns", "infer_encryption", "storage_display",
           "build_file_overview", "build_column_item_map", "derive_concerns", "CONCERN_CONTROLS",
           "seed_rows_from_findings", "build_pii_semgrep_rules", "render_data_flow_svg",
           "render_data_flow_overview_svg", "render_data_flow_pdf"]
