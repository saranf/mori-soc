"""LDAP 서비스 그룹(groupOfNames) 관리 — 어드민 콘솔에서 사용자별 그룹(Zabbix JIT 권한 등)을 바꾼다.

순수 함수는 항상, 실제 디렉터리 경로는 MORI_TEST_LDAP_URL(+ _BIND_DN/_BIND_PW/_BASE_DN)이 있을 때만 검증한다.
"""
from __future__ import annotations

import os
import unittest
from unittest import mock

from mori_soc.api.auth import (
    AuthConfig,
    ldap_group_base_dn,
    ldap_list_groups,
    ldap_set_user_groups,
    ldap_user_groups,
)


def _cfg(base="ou=users,dc=mori,dc=local", **kw) -> AuthConfig:
    c = AuthConfig.__new__(AuthConfig)
    vals = dict(ldap_enabled=True, ldap_url=os.getenv("MORI_TEST_LDAP_URL", "ldap://x"),
                ldap_bind_dn=os.getenv("MORI_TEST_LDAP_BIND_DN", "cn=admin,dc=mori,dc=local"),
                ldap_bind_pw=os.getenv("MORI_TEST_LDAP_BIND_PW", ""), ldap_base_dn=base, ldap_user_attr="uid")
    vals.update(kw)
    for k, v in vals.items():
        object.__setattr__(c, k, v)
    return c


class GroupBaseDnTests(unittest.TestCase):
    def test_derived_from_user_ou_parent(self) -> None:
        with mock.patch.dict(os.environ, {"MORI_LDAP_GROUP_BASE_DN": ""}):
            self.assertEqual(ldap_group_base_dn(_cfg()), "ou=groups,dc=mori,dc=local")

    def test_env_override(self) -> None:
        with mock.patch.dict(os.environ, {"MORI_LDAP_GROUP_BASE_DN": "ou=roles,dc=corp"}):
            self.assertEqual(ldap_group_base_dn(_cfg()), "ou=roles,dc=corp")


class UserGroupsTests(unittest.TestCase):
    def test_membership_is_dn_case_and_space_insensitive(self) -> None:
        groups = [
            {"cn": "zabbix-users", "members": ["UID=jdoe, ou=users,dc=mori,dc=local"]},
            {"cn": "zabbix-admins", "members": ["cn=admin,dc=mori,dc=local"]},
        ]
        self.assertEqual(ldap_user_groups(_cfg(), "jdoe", groups), ["zabbix-users"])
        self.assertEqual(ldap_user_groups(_cfg(), "other", groups), [])

    def test_invalid_uid_rejected_before_directory(self) -> None:
        self.assertEqual(ldap_set_user_groups(_cfg(), "bad uid,dc=x", ["g"])[1], "invalid uid")


@unittest.skipUnless(os.getenv("MORI_TEST_LDAP_URL"), "requires MORI_TEST_LDAP_URL (live OpenLDAP)")
class LiveDirectoryTests(unittest.TestCase):
    """사전 조건: ou=users·ou=groups, uid=jdoe(inetOrgPerson), cn=g1(member=bind DN) · cn=g2(member=jdoe 하나뿐 — 마지막 멤버 경로)."""

    def test_add_remove_and_keep_group_nonempty(self) -> None:
        cfg = _cfg(base=os.getenv("MORI_TEST_LDAP_BASE_DN", "ou=users,dc=mori,dc=local"))
        cur, err = ldap_set_user_groups(cfg, "jdoe", ["g1", "g2"])
        self.assertEqual((cur, err), (["g1", "g2"], ""))
        cur, err = ldap_set_user_groups(cfg, "jdoe", ["g2"])
        self.assertEqual((cur, err), (["g2"], ""))
        # g2 의 다른 멤버를 모두 빼도(마지막 멤버) groupOfNames 가 비지 않도록 자리표시를 넣고 성공해야 한다
        groups, _ = ldap_list_groups(cfg)
        g2 = next(g for g in groups if g["cn"] == "g2")
        self.assertTrue(g2["members"])
        cur, err = ldap_set_user_groups(cfg, "jdoe", [])
        self.assertEqual((cur, err), ([], ""))
        groups, _ = ldap_list_groups(cfg)
        self.assertTrue(all(g["members"] for g in groups))

    def test_unknown_group_rejected(self) -> None:
        cfg = _cfg(base=os.getenv("MORI_TEST_LDAP_BASE_DN", "ou=users,dc=mori,dc=local"))
        _, err = ldap_set_user_groups(cfg, "jdoe", ["nope"])
        self.assertTrue(err.startswith("unknown group"))


if __name__ == "__main__":
    unittest.main()
