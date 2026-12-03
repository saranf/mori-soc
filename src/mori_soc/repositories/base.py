from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from mori_soc.models import (
    AccountObservation,
    Alert,
    ControlCheckResult,
    DirectoryAccount,
    GroupMembership,
    Host,
    HostAlias,
    HostObservation,
    PrivilegeBinding,
    QueryResult,
    SourceSync,
    Vulnerability,
)


@dataclass(slots=True)
class RepositorySnapshot:
    hosts: list[Host] = field(default_factory=list)
    host_aliases: list[HostAlias] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    vulnerabilities: list[Vulnerability] = field(default_factory=list)
    query_results: list[QueryResult] = field(default_factory=list)
    observations: list[HostObservation] = field(default_factory=list)
    source_syncs: list[SourceSync] = field(default_factory=list)
    # Phase 2
    control_checks: list[ControlCheckResult] = field(default_factory=list)
    directory_accounts: list[DirectoryAccount] = field(default_factory=list)
    privilege_bindings: list[PrivilegeBinding] = field(default_factory=list)
    group_memberships: list[GroupMembership] = field(default_factory=list)
    account_observations: list[AccountObservation] = field(default_factory=list)


class BaseRepository(ABC):
    """Persistence contract for normalized Phase 1 entities."""

    @abstractmethod
    def save(self, entity: object) -> None:
        raise NotImplementedError

    @abstractmethod
    def snapshot(self) -> RepositorySnapshot:
        raise NotImplementedError

    def host_alias_rows(self) -> "list[tuple[str, str, str]]":
        """(host_id, source, alias_value) 목록 — 매퍼 시딩용. 기본은 snapshot() 폴백."""
        return [(a.host_id, a.source, a.alias_value) for a in self.snapshot().host_aliases]

    def resolve_missing_alerts(self, source: str, open_event_ids: "set[str]") -> int:
        """source 의 미해결 알림 중 원천에서 더 이상 열려 있지 않은 것을 resolved 로 닫는다. 기본 no-op."""
        return 0

    def resolve_missing_vulnerabilities(self, source: str, scopes: "dict[tuple[tuple[str, str | None], ...], set[str]]") -> int:
        """스캔 범위(raw_payload 키=값 쌍 — 예: Trivy (artifact_name, hostname), Fleet (host_id,))에서
        이번에 안 보인 미해결 취약점을 resolved 로 닫는다. 기본 no-op."""
        return 0

    def resolve_missing_directory(self, seen: "dict[str, set[str]]") -> int:
        """완전한 LDAP 동기화(seen: accounts/memberships/bindings id)에서 안 보인 LDAP 그룹 멤버십·
        권한 바인딩을 삭제하고 계정을 disabled 로 둔다. 기본 no-op."""
        return 0

    def transaction(self) -> Any:
        """수집 사이클 묶음 저장 컨텍스트. 기본은 no-op(인메모리). Postgres 가 단일 트랜잭션으로 오버라이드."""
        from contextlib import nullcontext
        return nullcontext()

    def source_syncs(self) -> "list[Any]":
        """폴 사이클용 경량 접근자(M3) — source_syncs 만 필요할 때 전체 snapshot() 을 피한다.

        기본은 snapshot() 폴백(호환). Postgres 등은 해당 테이블만 조회하도록 오버라이드.
        """
        return list(self.snapshot().source_syncs)