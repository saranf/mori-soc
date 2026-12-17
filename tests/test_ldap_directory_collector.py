"""LdapDirectoryCollector — OpenLDAP(inetOrgPerson) 호환.

기본 속성 목록이 AD 전용(sAMAccountName 등)이라 OpenLDAP 에서 ldap3 가
'invalid attribute type' 으로 검색을 거부하던 문제와, uid 를 사용자명으로 쓰지 않던 문제의 회귀 테스트.
"""
from __future__ import annotations

import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from mori_soc.collectors.base import CollectorRecord
from mori_soc.collectors.ldap_directory import LdapDirectoryCollector


def _server(attr_types):
    return SimpleNamespace(schema=SimpleNamespace(attribute_types={a: object() for a in attr_types}))


class SupportedAttrsTests(unittest.TestCase):
    def test_drops_attrs_missing_from_openldap_schema(self) -> None:
        srv = _server(["uid", "cn", "mail", "displayName", "member", "objectClass"])
        attrs = ["sAMAccountName", "uid", "cn", "displayName", "mail", "userAccountControl", "memberOf"]
        self.assertEqual(LdapDirectoryCollector._supported_attrs(srv, attrs), ["uid", "cn", "displayName", "mail"])

    def test_schema_lookup_is_case_insensitive(self) -> None:
        srv = _server(["samaccountname", "CN"])
        self.assertEqual(LdapDirectoryCollector._supported_attrs(srv, ["sAMAccountName", "cn"]),
                         ["sAMAccountName", "cn"])

    def test_without_schema_keeps_requested_attrs(self) -> None:
        for srv in (SimpleNamespace(schema=None), SimpleNamespace()):
            self.assertEqual(LdapDirectoryCollector._supported_attrs(srv, ["a", "b"]), ["a", "b"])


class UsernameTests(unittest.TestCase):
    def _normalize(self, payload):
        c = LdapDirectoryCollector("ldap://x", "cn=admin", "pw", "dc=x")
        rec = CollectorRecord(source="ldap", record_type="directory_account",
                              observed_at=datetime.now(tz=timezone.utc), external_id="fallback",
                              host_aliases=[], payload=payload)
        acct = [e for e in c.normalize(rec) if e.entity_type == "directory_account"][0]
        return acct.normalized["username"]

    def test_openldap_uses_uid_not_display_cn(self) -> None:
        self.assertEqual(self._normalize({"uid": "jdoe", "cn": "John Doe"}), "jdoe")

    def test_ad_prefers_samaccountname(self) -> None:
        self.assertEqual(self._normalize({"sAMAccountName": "JDOE", "uid": "x", "cn": "John Doe"}), "JDOE")

    def test_cn_is_last_fallback(self) -> None:
        self.assertEqual(self._normalize({"cn": "svc"}), "svc")
        self.assertEqual(self._normalize({}), "fallback")


class GroupMemberTests(unittest.TestCase):
    def test_openldap_member_links_to_uid_account(self) -> None:
        c = LdapDirectoryCollector("ldap://x", "cn=admin", "pw", "dc=x")
        now = datetime.now(tz=timezone.utc)
        acct = list(c.normalize(CollectorRecord(source="ldap", record_type="directory_account", observed_at=now,
                                                external_id="jdoe", host_aliases=[],
                                                payload={"uid": "jdoe", "cn": "John Doe"})))[0]
        obs = list(c.normalize(CollectorRecord(source="ldap", record_type="group", observed_at=now,
                                               external_id="admins", host_aliases=[],
                                               payload={"cn": "admins",
                                                        "member": ["uid=jdoe,ou=users,dc=mori,dc=local"]})))
        self.assertEqual(obs[0].normalized["account_id"], acct.normalized["account_id"])

    def test_ad_member_cn_unchanged(self) -> None:
        self.assertEqual(LdapDirectoryCollector._member_name_from_dn("CN=John Doe,OU=Users,DC=corp"), "John Doe")
        self.assertEqual(LdapDirectoryCollector._member_name_from_dn("garbage"), "garbage")


class KnownMembersTests(unittest.TestCase):
    def test_placeholder_and_out_of_scope_members_dropped(self) -> None:
        known = {LdapDirectoryCollector._dn_key("uid=jdoe,ou=users,dc=mori,dc=local")}
        members = ["cn=admin,dc=mori,dc=local", "UID=jdoe, ou=users,dc=mori,dc=local", "uid=ghost,ou=users,dc=mori,dc=local"]
        self.assertEqual(LdapDirectoryCollector._known_members(members, known), ["UID=jdoe, ou=users,dc=mori,dc=local"])

    def test_single_string_member_and_empty(self) -> None:
        known = {LdapDirectoryCollector._dn_key("uid=a,ou=users,dc=x")}
        self.assertEqual(LdapDirectoryCollector._known_members("uid=a,ou=users,dc=x", known), ["uid=a,ou=users,dc=x"])
        self.assertEqual(LdapDirectoryCollector._known_members(None, known), [])


if __name__ == "__main__":
    unittest.main()
