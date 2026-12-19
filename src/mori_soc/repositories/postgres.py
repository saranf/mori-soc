from __future__ import annotations

import logging
import os
import threading
from contextlib import contextmanager, nullcontext
from decimal import Decimal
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
from mori_soc.services.query_service import InMemoryQueryStore

from .base import BaseRepository, RepositorySnapshot

_log = logging.getLogger("mori_soc.repo")

try:
    import psycopg
    from psycopg.types.json import Jsonb

    PSYCOPG_AVAILABLE = True
except ImportError:  # pragma: no cover - import guard only
    psycopg = None
    Jsonb = None
    PSYCOPG_AVAILABLE = False

try:
    from psycopg_pool import ConnectionPool
except ImportError:  # pragma: no cover - 풀 없으면 매번 새 연결(예전 동작)
    ConnectionPool = None

# DSN 별 프로세스 공용 연결 풀 — 저장소 인스턴스는 요청마다 새로 만들어지므로 풀은 모듈에 둔다.
_POOLS: dict[str, Any] = {}
_POOLS_LOCK = threading.Lock()


def _pool_for(dsn: str) -> Any:
    if ConnectionPool is None:
        return None
    with _POOLS_LOCK:
        pool = _POOLS.get(dsn)
        if pool is None:
            pool = ConnectionPool(
                dsn, min_size=1, max_size=max(1, int(os.getenv("MORI_DB_POOL_MAX", "10"))),
                timeout=5.0,                                  # DB 가 죽었을 때 요청을 30초씩 붙잡지 않게
                check=ConnectionPool.check_connection,        # DB 재시작 뒤 죽은 연결을 내주지 않게
                name="mori-repo", open=True)
            _POOLS[dsn] = pool
    return pool


def snapshot_to_query_store(snapshot: RepositorySnapshot) -> InMemoryQueryStore:
    return InMemoryQueryStore(
        hosts=list(snapshot.hosts),
        alerts=list(snapshot.alerts),
        vulnerabilities=list(snapshot.vulnerabilities),
        query_results=list(snapshot.query_results),
        observations=list(snapshot.observations),
        host_aliases=list(snapshot.host_aliases),
        source_syncs=list(snapshot.source_syncs),
        control_checks=list(snapshot.control_checks),
        directory_accounts=list(snapshot.directory_accounts),
        privilege_bindings=list(snapshot.privilege_bindings),
        group_memberships=list(snapshot.group_memberships),
        account_observations=list(snapshot.account_observations),
    )


def _alert_window_days() -> int:
    try:
        return int(os.getenv("MORI_ALERT_WINDOW_DAYS", "90"))
    except ValueError:
        return 90


class PostgresRepository(BaseRepository):
    def __init__(self, dsn: str) -> None:
        if not PSYCOPG_AVAILABLE:
            raise RuntimeError("psycopg is not installed. Install psycopg to use PostgresRepository.")
        self.dsn = dsn
        self._tx = threading.local()

    @contextmanager
    def transaction(self):
        """한 수집 사이클의 save() 들을 연결 하나·커밋 하나로 묶는다(엔티티당 연결 N+1 제거, 부분 저장 방지)."""
        if getattr(self._tx, "conn", None) is not None:
            yield  # 중첩 — 바깥 트랜잭션에 합류
            return
        with self._connect() as conn:  # 정상 종료 시 commit, 예외 시 rollback
            self._tx.conn = conn
            try:
                yield
            finally:
                self._tx.conn = None

    def save(self, entity: object) -> None:
        tx_conn = getattr(self._tx, "conn", None)
        with (nullcontext(tx_conn) if tx_conn is not None else self._connect()) as conn, conn.cursor() as cur:
            if isinstance(entity, Host):
                cur.execute(
                    """
                    INSERT INTO hosts (
                        host_id, hostname, platform, primary_ip, status, risk_score, first_seen_at, last_seen_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (host_id) DO UPDATE SET
                        hostname = COALESCE(EXCLUDED.hostname, hosts.hostname),
                        platform = COALESCE(EXCLUDED.platform, hosts.platform),
                        primary_ip = COALESCE(EXCLUDED.primary_ip, hosts.primary_ip),
                        -- unknown 은 상태의 출처(status_authoritative)가 말할 때만 덮어쓴다 — 인메모리와 같은 규칙
                        status = CASE WHEN EXCLUDED.status = 'unknown' AND NOT %s::boolean
                                      THEN hosts.status ELSE EXCLUDED.status END,
                        risk_score = GREATEST(hosts.risk_score, EXCLUDED.risk_score),
                        first_seen_at = CASE
                            WHEN hosts.first_seen_at IS NULL THEN EXCLUDED.first_seen_at
                            WHEN EXCLUDED.first_seen_at IS NULL THEN hosts.first_seen_at
                            ELSE LEAST(hosts.first_seen_at, EXCLUDED.first_seen_at)
                        END,
                        last_seen_at = CASE
                            WHEN hosts.last_seen_at IS NULL THEN EXCLUDED.last_seen_at
                            WHEN EXCLUDED.last_seen_at IS NULL THEN hosts.last_seen_at
                            ELSE GREATEST(hosts.last_seen_at, EXCLUDED.last_seen_at)
                        END,
                        updated_at = now()
                    """,
                    (
                        entity.host_id,
                        entity.hostname,
                        entity.platform,
                        entity.primary_ip,
                        entity.status,
                        entity.risk_score,
                        entity.first_seen_at,
                        entity.last_seen_at,
                        entity.status_authoritative,
                    ),
                )
                return

            if isinstance(entity, HostAlias):
                cur.execute(
                    """
                    INSERT INTO host_aliases (
                        alias_id, host_id, source, alias_type, alias_value, confidence, is_primary, first_seen_at, last_seen_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (source, alias_type, alias_value) DO UPDATE SET
                        host_id = EXCLUDED.host_id,
                        confidence = EXCLUDED.confidence,
                        is_primary = EXCLUDED.is_primary,
                        first_seen_at = CASE
                            WHEN host_aliases.first_seen_at IS NULL THEN EXCLUDED.first_seen_at
                            WHEN EXCLUDED.first_seen_at IS NULL THEN host_aliases.first_seen_at
                            ELSE LEAST(host_aliases.first_seen_at, EXCLUDED.first_seen_at)
                        END,
                        last_seen_at = CASE
                            WHEN host_aliases.last_seen_at IS NULL THEN EXCLUDED.last_seen_at
                            WHEN EXCLUDED.last_seen_at IS NULL THEN host_aliases.last_seen_at
                            ELSE GREATEST(host_aliases.last_seen_at, EXCLUDED.last_seen_at)
                        END
                    """,
                    (
                        entity.alias_id,
                        entity.host_id,
                        entity.source,
                        entity.alias_type,
                        entity.alias_value,
                        entity.confidence,
                        entity.is_primary,
                        entity.first_seen_at,
                        entity.last_seen_at,
                    ),
                )
                return

            if isinstance(entity, Alert):
                cur.execute(
                    """
                    INSERT INTO alerts (
                        alert_id, source, source_event_id, host_id, severity, original_severity, rule_name, rule_id,
                        message, observed_at, resolved_at, raw_ref, raw_payload
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (alert_id) DO UPDATE SET
                        source = EXCLUDED.source,
                        source_event_id = EXCLUDED.source_event_id,
                        host_id = EXCLUDED.host_id,
                        severity = EXCLUDED.severity,
                        original_severity = EXCLUDED.original_severity,
                        rule_name = EXCLUDED.rule_name,
                        rule_id = EXCLUDED.rule_id,
                        message = EXCLUDED.message,
                        observed_at = EXCLUDED.observed_at,
                        resolved_at = EXCLUDED.resolved_at,
                        raw_ref = EXCLUDED.raw_ref,
                        raw_payload = EXCLUDED.raw_payload
                    """,
                    (
                        entity.alert_id,
                        entity.source,
                        entity.source_event_id,
                        entity.host_id,
                        entity.severity,
                        entity.original_severity,
                        entity.rule_name,
                        entity.rule_id,
                        entity.message,
                        entity.observed_at,
                        entity.resolved_at,
                        entity.raw_ref,
                        _jsonb(entity.raw_payload),
                    ),
                )
                return

            if isinstance(entity, Vulnerability):
                cur.execute(
                    """
                    INSERT INTO vulnerabilities (
                        vuln_id, host_id, source, cve, severity, package_name, installed_version, fixed_version,
                        detected_at, resolved_at, raw_ref, raw_payload, resolved_reason
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (vuln_id) DO UPDATE SET
                        host_id = EXCLUDED.host_id,
                        source = EXCLUDED.source,
                        cve = EXCLUDED.cve,
                        severity = EXCLUDED.severity,
                        package_name = EXCLUDED.package_name,
                        installed_version = EXCLUDED.installed_version,
                        fixed_version = EXCLUDED.fixed_version,
                        detected_at = LEAST(vulnerabilities.detected_at, EXCLUDED.detected_at),  -- 최초 탐지 시각 유지
                        resolved_at = EXCLUDED.resolved_at,
                        raw_ref = EXCLUDED.raw_ref,
                        raw_payload = EXCLUDED.raw_payload,
                        -- 다시 열리면 이유를 지우고, 닫힌 채면 이미 적힌 표시(중복 정리)를 수집기의 빈 값으로 덮지 않는다
                        resolved_reason = CASE WHEN EXCLUDED.resolved_at IS NULL THEN NULL
                            ELSE COALESCE(EXCLUDED.resolved_reason, vulnerabilities.resolved_reason) END
                    """,
                    (
                        entity.vuln_id,
                        entity.host_id,
                        entity.source,
                        entity.cve,
                        entity.severity,
                        entity.package_name,
                        entity.installed_version,
                        entity.fixed_version,
                        entity.detected_at,
                        entity.resolved_at,
                        entity.raw_ref,
                        _jsonb(entity.raw_payload),
                        entity.resolved_reason if entity.resolved_at else None,
                    ),
                )
                return

            if isinstance(entity, QueryResult):
                cur.execute(
                    """
                    INSERT INTO query_results (
                        query_result_id, source, host_id, query_name, query_text, result_json, observed_at, raw_ref
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (query_result_id) DO UPDATE SET
                        source = EXCLUDED.source,
                        host_id = EXCLUDED.host_id,
                        query_name = EXCLUDED.query_name,
                        query_text = EXCLUDED.query_text,
                        result_json = EXCLUDED.result_json,
                        observed_at = EXCLUDED.observed_at,
                        raw_ref = EXCLUDED.raw_ref
                    """,
                    (
                        entity.query_result_id,
                        entity.source,
                        entity.host_id,
                        entity.query_name,
                        entity.query_text,
                        _jsonb(entity.result_json),
                        entity.observed_at,
                        entity.raw_ref,
                    ),
                )
                return

            if isinstance(entity, HostObservation):
                cur.execute(
                    """
                    INSERT INTO host_observations (
                        observation_id, source, host_id, observation_type, metric_name, metric_value,
                        unit, severity, observed_at, raw_ref, raw_payload
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (observation_id) DO UPDATE SET
                        source = EXCLUDED.source,
                        host_id = EXCLUDED.host_id,
                        observation_type = EXCLUDED.observation_type,
                        metric_name = EXCLUDED.metric_name,
                        metric_value = EXCLUDED.metric_value,
                        unit = EXCLUDED.unit,
                        severity = EXCLUDED.severity,
                        observed_at = EXCLUDED.observed_at,
                        raw_ref = EXCLUDED.raw_ref,
                        raw_payload = EXCLUDED.raw_payload
                    """,
                    (
                        entity.observation_id,
                        entity.source,
                        entity.host_id,
                        entity.observation_type,
                        entity.metric_name,
                        entity.metric_value,
                        entity.unit,
                        entity.severity,
                        entity.observed_at,
                        entity.raw_ref,
                        _jsonb(entity.raw_payload),
                    ),
                )
                return

            if isinstance(entity, SourceSync):
                _ensure_source_syncs_table(cur)
                cur.execute(
                    """
                    INSERT INTO source_syncs (
                        source, status, last_sync_at, last_success_at, last_error_at, message,
                        records_collected, envelopes_normalized, entities_saved, last_error_message
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (source) DO UPDATE SET
                        status = EXCLUDED.status,
                        last_sync_at = EXCLUDED.last_sync_at,
                        last_success_at = EXCLUDED.last_success_at,
                        last_error_at = EXCLUDED.last_error_at,
                        message = EXCLUDED.message,
                        records_collected = EXCLUDED.records_collected,
                        envelopes_normalized = EXCLUDED.envelopes_normalized,
                        entities_saved = EXCLUDED.entities_saved,
                        -- 성공 주기(NULL)는 이전 실패 메시지를 지우지 않는다(B22)
                        last_error_message = COALESCE(EXCLUDED.last_error_message, source_syncs.last_error_message),
                        updated_at = now()
                    """,
                    (
                        entity.source,
                        entity.status,
                        entity.last_sync_at,
                        entity.last_success_at,
                        entity.last_error_at,
                        entity.message,
                        entity.records_collected,
                        entity.envelopes_normalized,
                        entity.entities_saved,
                        entity.last_error_message,
                    ),
                )
                return

            # ── Phase 2: 계정/권한(LDAP 동기화) · 통제 점검 — 없으면 LDAP 폴러가 TypeError 로 worker 를 죽였다
            if isinstance(entity, DirectoryAccount):
                cur.execute(
                    """
                    INSERT INTO directory_accounts (
                        account_id, username, display_name, email, department, status,
                        is_privileged, last_login_at, password_last_set, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, COALESCE(%s, now()))
                    ON CONFLICT (account_id) DO UPDATE SET
                        username = EXCLUDED.username, display_name = EXCLUDED.display_name,
                        email = EXCLUDED.email, department = EXCLUDED.department,
                        status = EXCLUDED.status, is_privileged = EXCLUDED.is_privileged,
                        last_login_at = EXCLUDED.last_login_at,
                        password_last_set = EXCLUDED.password_last_set
                    """,
                    (entity.account_id, entity.username, entity.display_name, entity.email,
                     entity.department, entity.status, entity.is_privileged, entity.last_login_at,
                     entity.password_last_set, entity.created_at),
                )
                return

            if isinstance(entity, GroupMembership):
                cur.execute(
                    """
                    INSERT INTO group_memberships (membership_id, account_id, group_name, source, synced_at)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (account_id, group_name, source) DO UPDATE SET synced_at = EXCLUDED.synced_at
                    """,
                    (entity.membership_id, entity.account_id, entity.group_name, entity.source, entity.synced_at),
                )
                return

            if isinstance(entity, PrivilegeBinding):
                cur.execute(
                    """
                    INSERT INTO privilege_bindings (
                        binding_id, account_id, privilege_type, target, granted_at, expires_at, granted_by
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (binding_id) DO UPDATE SET
                        privilege_type = EXCLUDED.privilege_type, target = EXCLUDED.target,
                        granted_at = EXCLUDED.granted_at, expires_at = EXCLUDED.expires_at,
                        granted_by = EXCLUDED.granted_by
                    """,
                    (entity.binding_id, entity.account_id, entity.privilege_type, entity.target,
                     entity.granted_at, entity.expires_at, entity.granted_by),
                )
                return

            if isinstance(entity, AccountObservation):
                # 부모 계정(directory_accounts)이 없으면 건너뛴다 — 그룹 자리표시 멤버(cn=admin 등)처럼
                # 계정이 아닌 DN 하나 때문에 FK 위반으로 수집 배치 전체가 실패하던 문제(B1) 방어.
                cur.execute(
                    """
                    INSERT INTO account_observations (
                        observation_id, account_id, observation_type, source, observed_at, detail, severity
                    )
                    SELECT %s, %s, %s, %s, %s, %s, %s
                    WHERE EXISTS (SELECT 1 FROM directory_accounts WHERE account_id = %s)
                    ON CONFLICT (observation_id) DO NOTHING
                    """,
                    (entity.observation_id, entity.account_id, entity.observation_type, entity.source,
                     entity.observed_at, entity.detail, entity.severity, entity.account_id),
                )
                if cur.rowcount == 0:
                    _log.debug("account_observation 건너뜀(부모 계정 없음 또는 중복): %s", entity.account_id)
                return

            if isinstance(entity, ControlCheckResult):
                cur.execute(
                    """
                    INSERT INTO control_check_results (
                        check_id, control_id, entity_type, entity_id, status, checked_at,
                        evidence_refs, owner, note, remediation_due_at, resolved_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (check_id) DO UPDATE SET
                        status = EXCLUDED.status, checked_at = EXCLUDED.checked_at,
                        evidence_refs = EXCLUDED.evidence_refs, owner = EXCLUDED.owner,
                        note = EXCLUDED.note, remediation_due_at = EXCLUDED.remediation_due_at,
                        resolved_at = EXCLUDED.resolved_at, updated_at = now()
                    """,
                    (entity.check_id, entity.control_id, entity.entity_type, entity.entity_id,
                     entity.status, entity.checked_at,
                     Jsonb(list(entity.evidence_refs)) if Jsonb is not None else list(entity.evidence_refs),
                     entity.owner, entity.note, entity.remediation_due_at, entity.resolved_at),
                )
                return

            raise TypeError(f"Unsupported entity type: {type(entity)!r}")

    def resolve_missing_alerts(self, source: str, open_event_ids: set[str]) -> int:
        tx_conn = getattr(self._tx, "conn", None)
        with (nullcontext(tx_conn) if tx_conn is not None else self._connect()) as conn, conn.cursor() as cur:
            # 정확한 복구 시각은 모른다 — 처음 '열려 있지 않음'을 확인한 시각으로 마감한다.
            cur.execute(
                "UPDATE alerts SET resolved_at = now() WHERE source = %s AND resolved_at IS NULL "
                "AND source_event_id IS NOT NULL AND NOT (source_event_id = ANY(%s))",
                (source, list(open_event_ids)))
            return cur.rowcount or 0

    def resolve_missing_vulnerabilities(self, source: str, scopes: dict[tuple[tuple[str, str | None], ...], set[str]]) -> int:
        tx_conn = getattr(self._tx, "conn", None)
        closed = 0
        with (nullcontext(tx_conn) if tx_conn is not None else self._connect()) as conn, conn.cursor() as cur:
            for scope, seen in scopes.items():
                if not scope:
                    continue  # 범위 없는 마감은 소스 전체를 닫는다 — 금지
                conds = " AND ".join("raw_payload->>%s IS NOT DISTINCT FROM %s" for _ in scope)
                params: list[Any] = [source]
                for key, value in scope:
                    params += [key, value]
                cur.execute(
                    "UPDATE vulnerabilities SET resolved_at = now() "
                    f"WHERE source = %s AND resolved_at IS NULL AND {conds} AND NOT (vuln_id = ANY(%s))",
                    (*params, list(seen)))
                closed += cur.rowcount or 0
        return closed

    def vulnerability_identity_rows(self, source: str = "trivy") -> list[dict[str, Any]]:
        """재스캔 중복 판정용 행(services.vuln_duplicates.identity_row 와 같은 모양) — 식별 키는 raw_payload 에서 SQL 로 뽑는다."""
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT v.vuln_id, lower(COALESCE(h.hostname, v.host_id)), v.raw_payload->>'artifact_name',
                       v.raw_payload->>'target', v.package_name, v.installed_version, v.cve, v.raw_payload->>'PkgPath',
                       v.detected_at, v.resolved_at, v.resolved_reason, COALESCE(h.hostname, v.host_id)
                FROM vulnerabilities v LEFT JOIN hosts h ON h.host_id = v.host_id
                WHERE v.source = %s
                """, (source,))
            return [{"vuln_id": r[0], "key": tuple(x or "" for x in r[1:8]), "detected_at": r[8], "resolved_at": r[9],
                     "resolved_reason": r[10], "hostname": r[11]} for r in cur.fetchall()]

    def mark_vulnerabilities_resolved_reason(self, vuln_ids: list[str], reason: str) -> int:
        """닫힌 행에 닫힌 이유를 적는다(삭제·재개 없음). 열린 행·이미 이유가 있는 행은 건드리지 않는다."""
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE vulnerabilities SET resolved_reason = %s "
                "WHERE vuln_id = ANY(%s) AND resolved_at IS NOT NULL AND resolved_reason IS NULL",
                (reason, list(vuln_ids)))
            return cur.rowcount or 0

    def resolve_missing_directory(self, seen: dict[str, set[str]]) -> int:
        tx_conn = getattr(self._tx, "conn", None)
        with (nullcontext(tx_conn) if tx_conn is not None else self._connect()) as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM group_memberships WHERE source = 'ldap' AND NOT (membership_id = ANY(%s))",
                        (list(seen["memberships"]),))
            changed = cur.rowcount or 0
            cur.execute("DELETE FROM privilege_bindings WHERE granted_by = 'ldap_sync' AND NOT (binding_id = ANY(%s))",
                        (list(seen["bindings"]),))
            changed += cur.rowcount or 0
            # 삭제된 계정은 지우지 않고 disabled 로 — 과거 증적(관찰·점검)이 계정을 참조한다.
            cur.execute("UPDATE directory_accounts SET status = 'disabled' WHERE account_id LIKE 'ldap-acct-%%' "
                        "AND status <> 'disabled' AND NOT (account_id = ANY(%s))", (list(seen["accounts"]),))
            return changed + (cur.rowcount or 0)

    def host_alias_rows(self) -> list[tuple[str, str, str]]:
        """경량 접근자 — 매퍼 시딩에 필요한 열만(전체 snapshot 회피)."""
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT host_id, source, alias_value FROM host_aliases")
            return [(r[0], r[1], r[2]) for r in cur.fetchall()]

    def source_syncs(self) -> list[SourceSync]:
        """경량 접근자(M3) — source_syncs 테이블만 조회(전체 snapshot 회피)."""
        with self._connect() as conn, conn.cursor() as cur:
            _ensure_source_syncs_table(cur)
            cur.execute(
                """
                SELECT source, status, last_sync_at, last_success_at, last_error_at, message,
                       records_collected, envelopes_normalized, entities_saved, last_error_message
                FROM source_syncs ORDER BY source
                """
            )
            return [SourceSync(source=r[0], status=r[1], last_sync_at=r[2], last_success_at=r[3],
                               last_error_at=r[4], message=r[5], records_collected=r[6],
                               envelopes_normalized=r[7], entities_saved=r[8],
                               last_error_message=r[9]) for r in cur.fetchall()]

    def snapshot(self) -> RepositorySnapshot:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT host_id, hostname, platform, primary_ip, status, risk_score, first_seen_at, last_seen_at FROM hosts ORDER BY host_id"
            )
            hosts = [Host(*row) for row in cur.fetchall()]

            cur.execute(
                """
                SELECT alias_id, host_id, source, alias_type, alias_value, confidence, is_primary, first_seen_at, last_seen_at
                FROM host_aliases ORDER BY source, alias_type, alias_value
                """
            )
            host_aliases = [
                HostAlias(
                    alias_id=row[0],
                    host_id=row[1],
                    source=row[2],
                    alias_type=row[3],
                    alias_value=row[4],
                    confidence=_to_float(row[5]),
                    is_primary=row[6],
                    first_seen_at=row[7],
                    last_seen_at=row[8],
                )
                for row in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT alert_id, source, observed_at, message, host_id, source_event_id, severity, original_severity,
                       rule_name, rule_id, raw_ref,
                       -- 화면은 원본 payload 를 code_review(파일·라인 표시)에서만 읽는다 — 나머지는 전송·파싱 생략
                       CASE WHEN source = 'code_review' THEN raw_payload END, resolved_at
                FROM alerts
                -- 해결된 옛 알림은 매 10초 스냅샷에서 뺀다(테이블은 계속 커짐). 미해결은 오래돼도 항상 포함하고,
                -- code_review 는 최신 스캔 판정·커밋 비교·내보내기가 전 이력을 읽으므로 항상 포함.
                -- MORI_ALERT_WINDOW_DAYS<=0 이면 전부.
                WHERE %s::int <= 0 OR resolved_at IS NULL OR source = 'code_review'
                   OR observed_at > now() - make_interval(days => %s::int)
                   OR resolved_at > now() - make_interval(days => %s::int)
                ORDER BY observed_at DESC, alert_id
                """,
                (_alert_window_days(),) * 3,
            )
            alerts = [
                Alert(
                    alert_id=row[0],
                    source=row[1],
                    observed_at=row[2],
                    message=row[3],
                    host_id=row[4],
                    source_event_id=row[5],
                    severity=row[6],
                    original_severity=row[7],
                    rule_name=row[8],
                    rule_id=row[9],
                    raw_ref=row[10],
                    raw_payload=_as_dict(row[11]),
                    resolved_at=row[12],
                )
                for row in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT vuln_id, host_id, detected_at, source, cve, severity, package_name, installed_version,
                       fixed_version, resolved_at, raw_ref,
                       -- raw_payload 전체는 읽지 않는다(마감은 SQL). 설치 위치 표시에 쓰는 경로 두 칸만 뽑는다
                       jsonb_strip_nulls(jsonb_build_object('target', raw_payload->>'target',
                                                            'PkgPath', raw_payload->>'PkgPath')),
                       resolved_reason
                FROM vulnerabilities ORDER BY detected_at DESC, vuln_id
                """
            )
            vulnerabilities = [
                Vulnerability(
                    vuln_id=row[0],
                    host_id=row[1],
                    detected_at=row[2],
                    source=row[3],
                    cve=row[4],
                    severity=row[5],
                    package_name=row[6],
                    installed_version=row[7],
                    fixed_version=row[8],
                    resolved_at=row[9],
                    raw_ref=row[10],
                    raw_payload=_as_dict(row[11]),
                    resolved_reason=row[12],
                )
                for row in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT query_result_id, host_id, observed_at, NULL, source, query_name, query_text, raw_ref
                FROM query_results ORDER BY observed_at DESC, query_result_id  -- result_json: 읽기 경로 미사용
                """
            )
            query_results = [
                QueryResult(
                    query_result_id=row[0],
                    host_id=row[1],
                    observed_at=row[2],
                    result_json=_as_dict(row[3]),
                    source=row[4],
                    query_name=row[5],
                    query_text=row[6],
                    raw_ref=row[7],
                )
                for row in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT observation_id, source, host_id, observation_type, metric_name, observed_at,
                       metric_value, unit, severity, raw_ref,
                       -- raw_payload 는 통째로 읽지 않는다(크다) — "언제부터 불가 · 왜"만 꺼낸다
                       CASE WHEN raw_payload ? 'unavailable_since' OR raw_payload ? 'unavailable_error'
                            THEN jsonb_build_object('unavailable_since', raw_payload->'unavailable_since',
                                                    'unavailable_error', raw_payload->'unavailable_error') END
                FROM host_observations ORDER BY observed_at DESC, observation_id
                """
            )
            observations = [
                HostObservation(
                    observation_id=row[0],
                    source=row[1],
                    host_id=row[2],
                    observation_type=row[3],
                    metric_name=row[4],
                    observed_at=row[5],
                    metric_value=row[6],
                    unit=row[7],
                    severity=row[8],
                    raw_ref=row[9],
                    raw_payload=_as_dict(row[10]),
                )
                for row in cur.fetchall()
            ]

            _ensure_source_syncs_table(cur)
            cur.execute(
                """
                SELECT source, status, last_sync_at, last_success_at, last_error_at, message,
                       records_collected, envelopes_normalized, entities_saved, last_error_message
                FROM source_syncs ORDER BY source
                """
            )
            source_syncs = [
                SourceSync(
                    source=row[0],
                    status=row[1],
                    last_sync_at=row[2],
                    last_success_at=row[3],
                    last_error_at=row[4],
                    message=row[5],
                    records_collected=row[6],
                    envelopes_normalized=row[7],
                    entities_saved=row[8],
                    last_error_message=row[9],
                )
                for row in cur.fetchall()
            ]

            # ── Phase 2 tables (control_checks / directory) — schema/002 적용된 DB만 ──
            control_checks: list[ControlCheckResult] = []
            directory_accounts: list[DirectoryAccount] = []
            privilege_bindings: list[PrivilegeBinding] = []
            group_memberships: list[GroupMembership] = []
            account_observations: list[AccountObservation] = []
            try:
                cur.execute(
                    """
                    SELECT check_id, control_id, entity_type, entity_id, status, checked_at,
                           evidence_refs, owner, note, remediation_due_at, resolved_at
                    FROM control_check_results ORDER BY checked_at DESC, check_id
                    """
                )
                control_checks = [
                    ControlCheckResult(
                        check_id=row[0],
                        control_id=row[1],
                        entity_type=row[2],
                        entity_id=row[3],
                        status=row[4],
                        checked_at=row[5],
                        evidence_refs=list(row[6] or []),
                        owner=row[7],
                        note=row[8],
                        remediation_due_at=row[9],
                        resolved_at=row[10],
                    )
                    for row in cur.fetchall()
                ]
            except psycopg.errors.UndefinedTable:
                conn.rollback()
                _log.warning("control_check_results 테이블 없음 — control_checks 를 빈 목록으로 반환"
                             "(schema/002 미적용? 부팅 시 apply_schema 로그 확인)")
            # 계정/권한 4개 테이블을 **각각 독립 try** 로 조회한다 — 한 테이블이 없어도
            # 나머지는 정상 반환(예전엔 한 트랜잭션이라 하나만 없어도 전부 빈 목록이 됐음).
            def _fetch(sql: str, mapper, label: str) -> list:
                try:
                    cur.execute(sql)
                    return [mapper(row) for row in cur.fetchall()]
                except psycopg.errors.UndefinedTable:
                    conn.rollback()
                    _log.warning("%s 테이블 없음 — 해당 목록만 비움(schema 적용 상태 확인)", label)
                    return []

            directory_accounts = _fetch(
                """
                SELECT account_id, username, display_name, email, department, status,
                       is_privileged, last_login_at, password_last_set, created_at
                FROM directory_accounts ORDER BY username
                """,
                lambda row: DirectoryAccount(
                    account_id=row[0], username=row[1], display_name=row[2], email=row[3],
                    department=row[4], status=row[5], is_privileged=row[6], last_login_at=row[7],
                    password_last_set=row[8], created_at=row[9],
                ),
                "directory_accounts",
            )
            privilege_bindings = _fetch(
                """
                SELECT binding_id, account_id, privilege_type, target, granted_at, expires_at, granted_by
                FROM privilege_bindings ORDER BY granted_at DESC NULLS LAST, binding_id
                """,
                lambda row: PrivilegeBinding(
                    binding_id=row[0], account_id=row[1], privilege_type=row[2], target=row[3],
                    granted_at=row[4], expires_at=row[5], granted_by=row[6],
                ),
                "privilege_bindings",
            )
            group_memberships = _fetch(
                """
                SELECT membership_id, account_id, group_name, source, synced_at
                FROM group_memberships ORDER BY group_name, account_id
                """,
                lambda row: GroupMembership(
                    membership_id=row[0], account_id=row[1], group_name=row[2],
                    source=row[3], synced_at=row[4],
                ),
                "group_memberships",
            )
            account_observations = _fetch(
                """
                SELECT observation_id, account_id, observation_type, source, observed_at, detail, severity
                FROM account_observations ORDER BY observed_at DESC NULLS LAST, observation_id
                """,
                lambda row: AccountObservation(
                    observation_id=row[0], account_id=row[1], observation_type=row[2],
                    source=row[3], observed_at=row[4], detail=row[5], severity=row[6],
                ),
                "account_observations",
            )

        return RepositorySnapshot(
            hosts=hosts,
            host_aliases=host_aliases,
            alerts=alerts,
            vulnerabilities=vulnerabilities,
            query_results=query_results,
            observations=observations,
            source_syncs=source_syncs,
            control_checks=control_checks,
            directory_accounts=directory_accounts,
            privilege_bindings=privilege_bindings,
            group_memberships=group_memberships,
            account_observations=account_observations,
        )

    def _connect(self):
        # with 블록 의미는 같다: 정상 종료 commit · 예외 rollback · (풀이면) 반납.
        pool = _pool_for(self.dsn)
        return pool.connection() if pool is not None else psycopg.connect(self.dsn)


def _jsonb(payload: dict[str, Any] | None):
    return Jsonb(payload or {}) if Jsonb is not None else payload or {}


def _to_float(value: Decimal | float | int) -> float:
    return float(value)


def _as_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    return dict(value)


def _ensure_source_syncs_table(cur) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS source_syncs (
            source text PRIMARY KEY,
            status text NOT NULL,
            last_sync_at timestamptz NOT NULL,
            last_success_at timestamptz,
            last_error_at timestamptz,
            message text,
            records_collected integer NOT NULL DEFAULT 0,
            envelopes_normalized integer NOT NULL DEFAULT 0,
            entities_saved integer NOT NULL DEFAULT 0,
            last_error_message text,
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT source_syncs_source_check CHECK (source IN ('fleet', 'wazuh', 'zabbix', 'host_log', 'trivy', 'code_review', 'ldap')),
            CONSTRAINT source_syncs_status_check CHECK (status IN ('success', 'error', 'running'))
        )
        """
    )
    # 031 과 같은 컬럼 — API(스키마 적용)보다 워커·폴러가 먼저 저장해도 실패하지 않게(B22)
    cur.execute("ALTER TABLE source_syncs ADD COLUMN IF NOT EXISTS last_error_message text")