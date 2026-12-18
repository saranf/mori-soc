"""LDAP/AD Directory Collector — accounts, group memberships, privilege bindings."""

from __future__ import annotations

import hashlib
import os
import ssl
from datetime import datetime, timezone
from typing import Any, Iterable

from .base import BaseCollector, CollectorRecord, NormalizedEnvelope

# Optional dependency — collector degrades gracefully when ldap3 is absent.
try:
    from ldap3 import ALL as LDAP_ALL
    from ldap3 import SUBTREE as LDAP_SUBTREE
    from ldap3 import Connection as LdapConnection
    from ldap3 import Server as LdapServer
    from ldap3 import Tls as LdapTls

    LDAP3_AVAILABLE = True
except ImportError:  # pragma: no cover
    LDAP3_AVAILABLE = False
    LdapServer = None  # type: ignore[assignment,misc]
    LdapConnection = None  # type: ignore[assignment,misc]
    LdapTls = None  # type: ignore[assignment,misc]
    LDAP_ALL = None
    LDAP_SUBTREE = None


def ldaps_tls(url: str) -> Any:
    """ldaps:// 면 인증서 검증(CERT_REQUIRED). 사설 CA 는 MORI_LDAP_CA_FILE 로 지정."""
    if LdapTls is None or not url.lower().startswith("ldaps://"):
        return None
    return LdapTls(validate=ssl.CERT_REQUIRED, ca_certs_file=os.getenv("MORI_LDAP_CA_FILE") or None)


def ldaps_error_text(url: str, exc: BaseException) -> str:
    """LDAP 오류 문구. ldaps 인증서 검증 실패면 조치 방법(MORI_LDAP_CA_FILE)을 덧붙인다."""
    text = str(exc)
    low = text.lower()
    if str(url).lower().startswith("ldaps://") and ("certificate" in low or "ssl" in low):
        text += (" — LDAPS 서버 인증서를 검증하지 못했습니다. 사설 CA 를 쓰면 MORI_LDAP_CA_FILE 에 "
                 "CA 인증서(PEM) 파일 경로를 지정하세요 (LDAPS certificate verification failed: "
                 "set MORI_LDAP_CA_FILE to the CA certificate PEM file)")
    return text


# Well-known privileged group names (case-insensitive matching).
_PRIVILEGED_GROUPS: set[str] = {
    "domain admins",
    "enterprise admins",
    "schema admins",
    "administrators",
    "account operators",
    "server operators",
    "backup operators",
    "sudo",
    "wheel",
    "root",
}


class LdapDirectoryCollector(BaseCollector):
    """Collect user accounts, group memberships, and privilege info from LDAP/AD."""

    def __init__(
        self,
        ldap_url: str,
        bind_dn: str,
        bind_pw: str,
        base_dn: str,
        *,
        user_filter: str = "(objectClass=user)",
        group_filter: str = "(objectClass=group)",
        user_attrs: tuple[str, ...] = (
            "sAMAccountName", "uid", "cn", "displayName", "mail",
            "department", "userAccountControl", "memberOf",
            "lastLogon", "pwdLastSet", "whenCreated",
        ),
        group_attrs: tuple[str, ...] = ("cn", "member"),
        connect_timeout: int = 10,
    ) -> None:
        self._ldap_url = ldap_url
        self._bind_dn = bind_dn
        self._bind_pw = bind_pw
        self._base_dn = base_dn
        self._user_filter = user_filter
        self._group_filter = group_filter
        self._user_attrs = list(user_attrs)
        self._group_attrs = list(group_attrs)
        self._connect_timeout = connect_timeout
        # 완전한 동기화(계정 ≥1)에서 본 id — 여기 없는 LDAP 멤버십·권한은 삭제, 계정은 disabled 로 마감.
        self.synced_directory: dict[str, set[str]] | None = None
        self.sync_note: str | None = None

    @property
    def source_name(self) -> str:
        return "ldap"

    # ------------------------------------------------------------------
    # collect
    # ------------------------------------------------------------------

    def collect(self) -> Iterable[CollectorRecord]:
        if not LDAP3_AVAILABLE:
            raise RuntimeError("ldap3 package is required for LdapDirectoryCollector")

        collected_at = datetime.now(tz=timezone.utc)
        self.synced_directory = None
        self.sync_note = None
        try:
            server = LdapServer(self._ldap_url, get_info=LDAP_ALL, connect_timeout=self._connect_timeout,
                                tls=ldaps_tls(self._ldap_url))
            conn = LdapConnection(server, self._bind_dn, self._bind_pw, auto_bind=True)
        except Exception as exc:
            hinted = ldaps_error_text(self._ldap_url, exc)
            if hinted == str(exc):
                raise
            raise RuntimeError(hinted) from exc

        records: list[CollectorRecord] = []

        # ldap3 는 서버 스키마에 없는 속성을 요청하면 검색 자체를 거부한다(invalid attribute type).
        # 기본 속성 목록은 AD 기준(sAMAccountName·userAccountControl 등)이라 OpenLDAP 에선 실패했다 —
        # 서버 스키마에 있는 속성만 요청한다. AD 는 전부 존재하므로 동작 동일.
        user_attrs = self._supported_attrs(server, self._user_attrs)
        group_attrs = self._supported_attrs(server, self._group_attrs)

        # --- Users ---
        conn.search(self._base_dn, self._user_filter, search_scope=LDAP_SUBTREE, attributes=user_attrs)
        # sizeLimitExceeded 등으로 일부만 받았으면(결과 코드≠0) 안 보인 계정을 '삭제됨'으로 믿지 않는다.
        users_complete = (getattr(conn, "result", None) or {}).get("result", 0) == 0
        user_dns: set[str] = set()
        for entry in conn.entries:
            user_dns.add(self._dn_key(str(entry.entry_dn)))
            payload = self._entry_to_dict(entry)
            username = self._username(payload) or str(entry.entry_dn)
            records.append(CollectorRecord(
                source=self.source_name,
                record_type="directory_account",
                observed_at=collected_at,
                external_id=username,
                host_aliases=[],
                payload=payload,
            ))

        # --- Groups ---
        conn.search(self._base_dn, self._group_filter, search_scope=LDAP_SUBTREE, attributes=group_attrs)
        for entry in conn.entries:
            payload = self._entry_to_dict(entry)
            # 수집한 계정만 멤버로 남긴다 — groupOfNames 자리표시 멤버(cn=admin 바인드 계정 등)나
            # 검색 범위 밖 DN 을 계정으로 연결하면 account_observations FK 위반으로 주기 전체가 실패했다.
            payload["member"] = self._known_members(payload.get("member"), user_dns)
            group_name = payload.get("cn") or str(entry.entry_dn)
            records.append(CollectorRecord(
                source=self.source_name,
                record_type="group",
                observed_at=collected_at,
                external_id=group_name,
                host_aliases=[],
                payload=payload,
            ))

        conn.unbind()
        seen = self._seen_directory_ids(records)
        if not seen["accounts"]:
            # 계정 0건은 필터·권한 오류일 수 있다 — 전부 지워지는 것을 막기 위해 마감 근거로 쓰지 않는다.
            self.sync_note = "계정 0건 — 삭제·비활성 마감 건너뜀"
        elif not users_complete:
            self.sync_note = "계정 목록이 일부만 조회됨 — 삭제·비활성 마감 건너뜀"
        else:
            self.synced_directory = seen
        return records

    def _seen_directory_ids(self, records: list[CollectorRecord]) -> dict[str, set[str]]:
        """이번 동기화가 내보내는 계정·멤버십·권한 id — _normalize_account 와 같은 규칙."""
        seen: dict[str, set[str]] = {"accounts": set(), "memberships": set(), "bindings": set()}
        for record in records:
            if record.record_type != "directory_account":
                continue
            p = record.payload
            username = self._username(p) or record.external_id or "unknown"
            seen["accounts"].add(self._make_id("acct", username))
            for group_cn in self._group_cns(p):
                seen["memberships"].add(self._make_id("gm", f"{username}|{group_cn}"))
                if group_cn.lower() in _PRIVILEGED_GROUPS:
                    seen["bindings"].add(self._make_id("pb", f"{username}|{group_cn}"))
        return seen

    def _group_cns(self, payload: dict[str, Any]) -> list[str]:
        member_of = payload.get("memberOf") or []
        if isinstance(member_of, str):
            member_of = [member_of]
        return [self._cn_from_dn(dn) for dn in member_of if isinstance(dn, str)]

    # ------------------------------------------------------------------
    # normalize
    # ------------------------------------------------------------------

    def normalize(self, record: CollectorRecord) -> Iterable[NormalizedEnvelope]:
        if record.record_type == "directory_account":
            yield from self._normalize_account(record)
            return
        if record.record_type == "group":
            yield from self._normalize_group(record)
            return
        raise ValueError(f"Unsupported LDAP record_type: {record.record_type}")

    # ------------------------------------------------------------------
    # private — account normalization
    # ------------------------------------------------------------------

    def _normalize_account(self, record: CollectorRecord) -> Iterable[NormalizedEnvelope]:
        p = record.payload
        username = self._username(p) or record.external_id or "unknown"
        account_id = self._make_id("acct", username)

        uac = self._int_value(p.get("userAccountControl"))
        status = self._uac_to_status(uac)
        group_cns = self._group_cns(p)
        is_privileged = any(g.lower() in _PRIVILEGED_GROUPS for g in group_cns)

        yield NormalizedEnvelope(
            entity_type="directory_account",
            entity_id=account_id,
            observed_at=record.observed_at,
            source=self.source_name,
            raw_ref=f"ldap:user:{username}",
            normalized={
                "account_id": account_id,
                "username": username,
                "display_name": p.get("displayName") or p.get("cn"),
                "email": p.get("mail"),
                "department": p.get("department"),
                "status": status,
                "is_privileged": is_privileged,
                "last_login_at": self._ad_timestamp(p.get("lastLogon")),
                "password_last_set": self._ad_timestamp(p.get("pwdLastSet")),
                "created_at": self._iso_timestamp(p.get("whenCreated")),
            },
            raw_payload=p,
        )

        # Emit group_membership envelopes
        for group_cn in group_cns:
            membership_id = self._make_id("gm", f"{username}|{group_cn}")
            yield NormalizedEnvelope(
                entity_type="group_membership",
                entity_id=membership_id,
                observed_at=record.observed_at,
                source=self.source_name,
                raw_ref=f"ldap:membership:{username}:{group_cn}",
                normalized={
                    "membership_id": membership_id,
                    "account_id": account_id,
                    "group_name": group_cn,
                    "source": "ldap",
                },
            )

        # Emit privilege_binding for privileged groups
        for group_cn in group_cns:
            if group_cn.lower() in _PRIVILEGED_GROUPS:
                binding_id = self._make_id("pb", f"{username}|{group_cn}")
                yield NormalizedEnvelope(
                    entity_type="privilege_binding",
                    entity_id=binding_id,
                    observed_at=record.observed_at,
                    source=self.source_name,
                    raw_ref=f"ldap:privilege:{username}:{group_cn}",
                    normalized={
                        "binding_id": binding_id,
                        "account_id": account_id,
                        "privilege_type": "group_membership",
                        "target": group_cn,
                        "granted_by": "ldap_sync",
                    },
                )

    # ------------------------------------------------------------------
    # private — group normalization (member list → account_observation)
    # ------------------------------------------------------------------

    def _normalize_group(self, record: CollectorRecord) -> Iterable[NormalizedEnvelope]:
        p = record.payload
        group_cn = p.get("cn") or record.external_id or "unknown"
        members = p.get("member") or []
        if isinstance(members, str):
            members = [members]
        # We emit an account_observation for each member so we can track "group change" events.
        for member_dn in members:
            if not isinstance(member_dn, str):
                continue
            member_cn = self._member_name_from_dn(member_dn)
            obs_id = self._make_id("ao", f"{group_cn}|{member_cn}")
            yield NormalizedEnvelope(
                entity_type="account_observation",
                entity_id=obs_id,
                observed_at=record.observed_at,
                source=self.source_name,
                raw_ref=f"ldap:group_member:{group_cn}:{member_cn}",
                normalized={
                    "observation_id": obs_id,
                    "account_id": self._make_id("acct", member_cn),
                    "observation_type": "group_sync",
                    "source": "ldap",
                    "detail": f"Member of {group_cn}",
                },
            )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _supported_attrs(server: Any, attrs: list[str]) -> list[str]:
        """서버 스키마에 정의된 속성만 남긴다. 스키마를 못 읽으면 요청 목록 그대로(기존 동작)."""
        schema = getattr(server, "schema", None)
        types = getattr(schema, "attribute_types", None) if schema is not None else None
        if not types:
            return list(attrs)
        known = {str(k).lower() for k in types.keys()}
        return [a for a in attrs if a.lower() in known]

    @staticmethod
    def _username(payload: dict[str, Any]) -> str | None:
        """로그인 ID: AD 는 sAMAccountName, OpenLDAP(inetOrgPerson)는 uid. cn(표시 이름)은 최후 폴백."""
        for key in ("sAMAccountName", "uid", "cn"):
            val = payload.get(key)
            if isinstance(val, list):
                val = val[0] if val else None
            if val:
                return str(val)
        return None

    @staticmethod
    def _entry_to_dict(entry: Any) -> dict[str, Any]:
        """Convert ldap3 Entry to a plain dict."""
        result: dict[str, Any] = {}
        for attr_name in entry.entry_attributes:
            val = entry[attr_name].value
            if isinstance(val, list) and len(val) == 1:
                val = val[0]
            result[str(attr_name)] = val
        return result

    @staticmethod
    def _cn_from_dn(dn: str) -> str:
        """Extract CN from a Distinguished Name."""
        for part in dn.split(","):
            part = part.strip()
            if part.upper().startswith("CN="):
                return part[3:]
        return dn

    @staticmethod
    def _dn_key(dn: str) -> str:
        return ",".join(part.strip().lower() for part in str(dn).split(","))

    @classmethod
    def _known_members(cls, members: Any, user_dns: set[str]) -> list[str]:
        if isinstance(members, str):
            members = [members]
        return [m for m in (members or []) if isinstance(m, str) and cls._dn_key(m) in user_dns]

    @staticmethod
    def _member_name_from_dn(dn: str) -> str:
        """그룹 member DN → 계정 이름(첫 RDN 값). OpenLDAP 'uid=jdoe,ou=users,…' → 'jdoe'
        (계정 정규화의 uid 사용자명과 같은 account_id 가 되도록). AD 'CN=…' 는 기존과 동일."""
        first = dn.split(",", 1)[0].strip()
        _, sep, value = first.partition("=")
        return value.strip() if sep and value.strip() else dn

    @staticmethod
    def _make_id(prefix: str, key: str) -> str:
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        return f"ldap-{prefix}-{digest}"

    @staticmethod
    def _int_value(val: Any) -> int | None:
        if val is None:
            return None
        try:
            return int(val)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _uac_to_status(uac: int | None) -> str:
        """Convert AD userAccountControl bitmask to AccountStatus."""
        if uac is None:
            return "active"
        if uac & 0x0002:  # ACCOUNTDISABLE
            return "disabled"
        if uac & 0x0010:  # LOCKOUT
            return "locked"
        if uac & 0x800000:  # PASSWORD_EXPIRED
            return "expired"
        return "active"

    @staticmethod
    def _ad_timestamp(val: Any) -> str | None:
        """Convert AD FILETIME (100ns since 1601) to ISO string, or return None."""
        if val is None:
            return None
        if isinstance(val, datetime):  # ldap3 는 스키마를 읽으면 이미 datetime 으로 준다(0 → 1601-01-01)
            if val.year <= 1601:
                return None
            return (val if val.tzinfo else val.replace(tzinfo=timezone.utc)).isoformat()
        try:
            ticks = int(val)
            if ticks <= 0 or ticks >= 9_223_372_036_854_775_807:
                return None
            epoch_diff = 116_444_736_000_000_000  # 1601→1970 in 100ns
            ts = (ticks - epoch_diff) / 10_000_000
            return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
        except (ValueError, TypeError, OSError):
            return None

    @staticmethod
    def _iso_timestamp(val: Any) -> str | None:
        if val is None:
            return None
        if isinstance(val, datetime):
            return val.replace(tzinfo=timezone.utc).isoformat() if val.tzinfo is None else val.isoformat()
        return str(val) if val else None

