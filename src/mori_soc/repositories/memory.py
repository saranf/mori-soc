from __future__ import annotations

from dataclasses import replace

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

from .base import BaseRepository, RepositorySnapshot


class InMemoryRepository(BaseRepository):
    def __init__(self) -> None:
        self._hosts: dict[str, Host] = {}
        self._host_aliases: dict[str, HostAlias] = {}
        self._alerts: dict[str, Alert] = {}
        self._vulnerabilities: dict[str, Vulnerability] = {}
        self._query_results: dict[str, QueryResult] = {}
        self._observations: dict[str, HostObservation] = {}
        self._source_syncs: dict[str, SourceSync] = {}
        # Phase 2
        self._control_checks: dict[str, ControlCheckResult] = {}
        self._directory_accounts: dict[str, DirectoryAccount] = {}
        self._privilege_bindings: dict[str, PrivilegeBinding] = {}
        self._group_memberships: dict[str, GroupMembership] = {}
        self._account_observations: dict[str, AccountObservation] = {}

    def save(self, entity: object) -> None:
        if isinstance(entity, Host):
            self._save_host(entity)
            return
        if isinstance(entity, HostAlias):
            self._host_aliases[entity.alias_id] = entity
            return
        if isinstance(entity, Alert):
            self._alerts[entity.alert_id] = entity
            return
        if isinstance(entity, Vulnerability):
            self._vulnerabilities[entity.vuln_id] = entity
            return
        if isinstance(entity, QueryResult):
            self._query_results[entity.query_result_id] = entity
            return
        if isinstance(entity, HostObservation):
            self._observations[entity.observation_id] = entity
            return
        if isinstance(entity, SourceSync):
            self._source_syncs[entity.source] = entity
            return
        # Phase 2
        if isinstance(entity, ControlCheckResult):
            self._control_checks[entity.check_id] = entity
            return
        if isinstance(entity, DirectoryAccount):
            self._directory_accounts[entity.account_id] = entity
            return
        if isinstance(entity, PrivilegeBinding):
            self._privilege_bindings[entity.binding_id] = entity
            return
        if isinstance(entity, GroupMembership):
            self._group_memberships[entity.membership_id] = entity
            return
        if isinstance(entity, AccountObservation):
            # Postgres 와 같은 규칙: 부모 계정이 없으면 무시(B1)
            if entity.account_id in self._directory_accounts:
                self._account_observations[entity.observation_id] = entity
            return
        raise TypeError(f"Unsupported entity type: {type(entity)!r}")

    def resolve_missing_alerts(self, source: str, open_event_ids: set) -> int:
        from datetime import datetime, timezone
        now = datetime.now(tz=timezone.utc)
        closed = 0
        for aid, a in list(self._alerts.items()):
            if (a.source == source and a.resolved_at is None and a.source_event_id is not None
                    and a.source_event_id not in open_event_ids):
                self._alerts[aid] = replace(a, resolved_at=now)
                closed += 1
        return closed

    def resolve_missing_vulnerabilities(self, source: str, scopes: dict) -> int:
        from datetime import datetime, timezone
        now = datetime.now(tz=timezone.utc)
        closed = 0
        for scope, seen in scopes.items():
            if not scope:
                continue
            for vid, v in list(self._vulnerabilities.items()):
                rp = v.raw_payload or {}
                if (v.source == source and v.resolved_at is None and vid not in seen
                        and all(rp.get(k) == val for k, val in scope)):
                    self._vulnerabilities[vid] = replace(v, resolved_at=now)
                    closed += 1
        return closed

    def resolve_missing_directory(self, seen: dict) -> int:
        changed = 0
        for mid, m in list(self._group_memberships.items()):
            if m.source == "ldap" and mid not in seen["memberships"]:
                del self._group_memberships[mid]
                changed += 1
        for bid, b in list(self._privilege_bindings.items()):
            if b.granted_by == "ldap_sync" and bid not in seen["bindings"]:
                del self._privilege_bindings[bid]
                changed += 1
        for aid, a in list(self._directory_accounts.items()):
            if aid.startswith("ldap-acct-") and a.status != "disabled" and aid not in seen["accounts"]:
                self._directory_accounts[aid] = replace(a, status="disabled")
                changed += 1
        return changed

    def snapshot(self) -> RepositorySnapshot:
        return RepositorySnapshot(
            hosts=list(self._hosts.values()),
            host_aliases=list(self._host_aliases.values()),
            alerts=list(self._alerts.values()),
            vulnerabilities=list(self._vulnerabilities.values()),
            query_results=list(self._query_results.values()),
            observations=list(self._observations.values()),
            source_syncs=list(self._source_syncs.values()),
            control_checks=list(self._control_checks.values()),
            directory_accounts=list(self._directory_accounts.values()),
            privilege_bindings=list(self._privilege_bindings.values()),
            group_memberships=list(self._group_memberships.values()),
            account_observations=list(self._account_observations.values()),
        )

    def to_query_store(self):
        from mori_soc.services.query_service import InMemoryQueryStore

        snapshot = self.snapshot()
        return InMemoryQueryStore(
            hosts=snapshot.hosts,
            alerts=snapshot.alerts,
            vulnerabilities=snapshot.vulnerabilities,
            query_results=snapshot.query_results,
            observations=snapshot.observations,
            host_aliases=snapshot.host_aliases,
            source_syncs=snapshot.source_syncs,
            control_checks=snapshot.control_checks,
            directory_accounts=snapshot.directory_accounts,
            privilege_bindings=snapshot.privilege_bindings,
            group_memberships=snapshot.group_memberships,
            account_observations=snapshot.account_observations,
        )

    def _save_host(self, incoming: Host) -> None:
        existing = self._hosts.get(incoming.host_id)
        if existing is None:
            self._hosts[incoming.host_id] = incoming
            return
        merged = replace(
            existing,
            hostname=incoming.hostname or existing.hostname,
            platform=incoming.platform or existing.platform,
            primary_ip=incoming.primary_ip or existing.primary_ip,
            # unknown 은 상태의 출처(status_authoritative)가 말할 때만 덮어쓴다 — Postgres 와 같은 규칙
            status=(incoming.status if incoming.status != "unknown" or incoming.status_authoritative
                    else existing.status),
            risk_score=max(existing.risk_score, incoming.risk_score),
            first_seen_at=_min_dt(existing.first_seen_at, incoming.first_seen_at),
            last_seen_at=_max_dt(existing.last_seen_at, incoming.last_seen_at),
        )
        self._hosts[incoming.host_id] = merged


def _min_dt(left, right):
    if left is None:
        return right
    if right is None:
        return left
    return left if left <= right else right


def _max_dt(left, right):
    if left is None:
        return right
    if right is None:
        return left
    return left if left >= right else right