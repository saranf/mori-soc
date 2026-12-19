"""Shared state holder for the modular route packages (Task J-4b).

``create_app`` captures ~17 in-memory stores plus a handful of helper closures
via lexical scope. To move the route handlers into domain modules we gather that
state into :class:`RouteContext`, a passive holder that ``create_app`` assembles
once. Domain routers unpack what they need via a short preamble (e.g.
``sessions = ctx.sessions``) and keep their handler bodies verbatim.

Design notes
------------
* Mutable stores (dicts / lists) are shared *by reference*: assigning the same
  object onto a ``ctx`` field means in-place mutations in any module are visible
  everywhere — identical to the original closure behaviour.
* ``admin_dashboard_preferences`` is genuinely *rebound* (not just mutated) by
  the dashboard-preferences handlers, so those handlers must write back through
  the attribute (``ctx.admin_dashboard_preferences = ...``) for the change to
  persist. ``role_permissions`` is only mutated in place.
* The helper closures (``get_query_service`` etc.) are assigned as callable
  fields rather than reimplemented, so behaviour is byte-for-byte identical to
  the originals.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Optional

from fastapi import Depends, HTTPException, Request

from mori_soc.services.metrics import MetricSnapshot, build_metric_snapshot

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mori_soc.api.auth import AuthConfig


@dataclass
class RouteContext:
    """Container for the in-memory state and helpers shared across route modules."""

    app: Any

    # ── Configuration (read-only after assembly) ──────────────────────────────
    service: Any = None
    service_factory: Any = None
    auth_config: "Optional[AuthConfig]" = None
    auth_enabled: bool = False
    insecure_defaults: list[str] = field(default_factory=list)
    security_posture: str = "unknown"
    metrics: Any = None

    # ── In-memory stores (mutated in place; shared by reference) ───────────────
    local_users: dict[str, dict[str, str]] = field(default_factory=dict)
    sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    signup_requests: list[dict[str, Any]] = field(default_factory=list)
    action_audit_log: list[dict[str, Any]] = field(default_factory=list)
    user_tab_permissions: dict[str, list[str]] = field(default_factory=dict)
    triage_store: dict[str, dict[str, Any]] = field(default_factory=dict)
    webhooks: list[dict[str, Any]] = field(default_factory=list)
    incidents: dict[str, dict[str, Any]] = field(default_factory=dict)
    asset_owners: dict[str, dict[str, Any]] = field(default_factory=dict)
    asset_audit_log: list[dict[str, Any]] = field(default_factory=list)
    action_plans: dict[str, dict[str, Any]] = field(default_factory=dict)
    vuln_actions: dict[str, dict[str, Any]] = field(default_factory=dict)
    # risk_register: vuln_id -> 위험성 평가 레코드 (R-2)
    risk_register: dict[str, dict[str, Any]] = field(default_factory=dict)
    user_profiles: dict[str, dict[str, Any]] = field(default_factory=dict)
    # settings: 조직 단위 운영 설정 key -> value string (예: risk_doa)
    settings: dict[str, str] = field(default_factory=dict)
    # control_status: control_id -> 런타임 이행 상태 레코드 (M2-7)
    control_status: dict[str, dict[str, Any]] = field(default_factory=dict)
    # host_accounts: host_key -> 로컬 계정 목록 (osquery push 인벤토리)
    host_accounts: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    # account_approvals: id -> 승인 대장 레코드 (allow-list)
    account_approvals: dict[str, dict[str, Any]] = field(default_factory=dict)
    # catalog_edits: control_id -> admin 편집/NLP 오버레이 레코드 (M2-8)
    catalog_edits: dict[str, dict[str, Any]] = field(default_factory=dict)
    # control_evidence: id -> 수기 증적 레코드 (M2-8)
    control_evidence: dict[str, dict[str, Any]] = field(default_factory=dict)
    # personal_data_flow: id -> 개인정보 처리흐름 레코드 (013)
    personal_data_flow: dict[str, dict[str, Any]] = field(default_factory=dict)
    guides: dict[str, dict[str, Any]] = field(default_factory=dict)
    user_dashboard_prefs: dict[str, dict[str, Any]] = field(default_factory=dict)

    # ── Rebindable state (reassigned, not just mutated) ───────────────────────
    admin_dashboard_preferences: dict[str, Any] = field(default_factory=dict)
    role_permissions: dict[str, list[str]] = field(default_factory=dict)

    # ── Helper closures (assigned by create_app; see module docstring) ─────────
    log_action: Optional[Callable[..., None]] = None
    verify_credentials: Optional[Callable[[str, str], bool]] = None
    get_query_service: Optional[Callable[[], Any]] = None
    user_profile: Optional[Callable[[str], dict[str, Any]]] = None
    get_session_username: Optional[Callable[[Any], Optional[str]]] = None
    vuln_exists: Optional[Callable[[str], bool]] = None
    vuln_lookup: Optional[Callable[[str], tuple[Any, str, str]]] = None
    record_vuln_audit: Optional[Callable[..., None]] = None

    # ── Persistence write-through hooks (M2-1.0d) ─────────────────────────────
    # ``state_repo`` is the StateRepository backing the 6 operational stores.
    # The ``persist_*`` closures read the just-mutated record back out of the
    # in-memory cache and write it through; ``delete_asset_owner`` removes a row.
    # With the default in-memory backend these are observably no-ops.
    state_repo: Any = None
    persist_user_profile: Optional[Callable[[str], None]] = None
    persist_asset_owner: Optional[Callable[[str], None]] = None
    delete_asset_owner: Optional[Callable[[str], None]] = None
    persist_asset_audit: Optional[Callable[[dict[str, Any]], None]] = None
    persist_vuln_action: Optional[Callable[[str], None]] = None
    persist_triage: Optional[Callable[[str], None]] = None
    persist_incident: Optional[Callable[[str], None]] = None
    persist_risk_assessment: Optional[Callable[[str], None]] = None
    persist_setting: Optional[Callable[..., None]] = None
    persist_control_status: Optional[Callable[[str], None]] = None
    persist_host_accounts: Optional[Callable[[str], None]] = None
    persist_account_approval: Optional[Callable[[str], None]] = None
    delete_account_approval: Optional[Callable[[str], None]] = None
    persist_catalog_edit: Optional[Callable[[str], None]] = None
    delete_catalog_edit: Optional[Callable[[str], None]] = None
    persist_control_evidence: Optional[Callable[[str], None]] = None
    # 데이터 정리(부팅 자동 실행 · admin API 공용): (user, apply) → 결과 dict. 해당 라우트 모듈이 등록한다.
    reclassify_unmapped_evidence: Optional[Callable[[str, bool], dict[str, Any]]] = None
    mark_duplicate_vulnerabilities: Optional[Callable[[str, bool], dict[str, Any]]] = None
    delete_control_evidence: Optional[Callable[[str], None]] = None
    persist_personal_data_flow: Optional[Callable[[str], None]] = None
    delete_personal_data_flow: Optional[Callable[[str], None]] = None

    # ── Zabbix write-back (Level 1, comment-only) ─────────────────────────────
    # Optional hook: given the resolved Alert, the persisted triage entry, and
    # the acting username, push a ``[MORI]`` comment onto the Zabbix problem
    # event and record the attempt as an evidence event. No-op / absent when
    # write-back is disabled. Must never raise into the request path.
    zabbix_writeback_comment: Optional[Callable[..., None]] = None
    # Explicit Level 3 suppress/unsuppress action; returns a structured result
    # dict ({enabled, ok, error, ...}) for the calling endpoint. admin·security
    # gated at the route. None-safe.
    zabbix_writeback_suppress: Optional[Callable[..., dict]] = None

    # host_accounts 를 저장소에서 마지막으로 다시 읽은 시각(time.monotonic) — refresh_host_accounts
    _host_accounts_read_at: float = 0.0

    def refresh_host_accounts(self, max_age: float = 60.0) -> None:
        """로컬 계정 인벤토리를 저장소에서 다시 읽는다(``max_age`` 초에 한 번).

        워커의 Fleet 수집기는 계정을 DB(host_accounts)에 직접 쓴다. API 는 부팅 때 한 번만 읽어서, 다시 시작하기
        전까지 Fleet 이 수집한 계정이 화면 · 리포트에 나오지 않았다. 못 읽거나 저장소가 비어 있으면 들고 있는 값을
        그대로 둔다. 같은 dict 를 제자리에서 고친다(다른 모듈이 이 객체의 참조를 들고 있다).
        """
        import time
        if self.state_repo is None:
            return
        now = time.monotonic()
        if self._host_accounts_read_at and now - self._host_accounts_read_at < max_age:
            return
        self._host_accounts_read_at = now
        try:
            fresh = self.state_repo.load_host_accounts()
        except Exception:
            return
        if fresh and fresh != self.host_accounts:
            self.host_accounts.clear()
            self.host_accounts.update(fresh)

    # ── 공용 세션/역할 접근(C1: 8개 라우터의 쿠키→세션→role 추출 복붙 제거) ─────────────
    def session(self, request: Any) -> "Optional[dict[str, Any]]":
        """요청 쿠키(mori_session)로 세션 레코드를 찾는다(없으면 None).

        request 가 None 이거나 cookies 속성이 없어도 안전(일부 엔드포인트는 request 선택적).
        """
        cookies = getattr(request, "cookies", None)
        token = cookies.get("mori_session", "") if cookies else ""
        # truthiness 아님: 영속 세션은 로컬 dict 가 비어 있어도 DB 에 있을 수 있다.
        sess = self.sessions.get(token) if token and self.sessions is not None else None
        # /ingest/* 는 세션 미들웨어(만료 검사)를 우회하므로 여기서도 만료를 본다.
        if sess is not None:
            import time

            from mori_soc.api.auth import _session_expired
            if _session_expired(sess, time.time()):
                self.sessions.pop(token, None)
                return None
        return sess

    def revoke_user_sessions(self, username: str) -> None:
        """username 의 모든 세션 폐기 — 역할 변경·삭제·비번 재설정 즉시 권한 회수."""
        revoke = getattr(self.sessions, "revoke_user", None)
        if revoke is not None:
            revoke(username)
            return
        for t in [t for t, r in self.sessions.items() if r.get("username") == username]:
            self.sessions.pop(t, None)

    def session_role(self, request: Any) -> Optional[str]:
        """현재 세션의 role(admin/security/…) 또는 None."""
        sess = self.session(request)
        return sess.get("role") if sess else None

    def session_username(self, request: Any) -> str:
        """현재 세션의 username(없으면 '')."""
        sess = self.session(request)
        return (sess.get("username", "") if sess else "") or ""

    def require_role(self, request: Any, allowed: "set[str] | frozenset[str]", *, detail: str) -> Optional[str]:
        """RBAC 게이트: auth 켜져 있으면 role∈allowed 아니면 403. role 반환(auth off 면 None).

        인가 로직을 한 곳으로 모아 라우터별 발산(‘not in’ vs ‘!=’·가드 누락)을 막는다.
        """
        if not self.auth_enabled:
            return None
        role = self.session_role(request)
        if role not in allowed:
            raise HTTPException(status_code=403, detail=detail)
        return role

    def allowed_tabs(self, sess: "dict[str, Any]") -> list[str]:
        """세션의 열람 가능 탭 — 유저별 설정 우선, 없으면 역할 설정/기본값(/auth/me 와 같은 규칙)."""
        from mori_soc.api.auth import DEFAULT_ROLE_PERMISSIONS
        uname, role = sess.get("username", ""), sess.get("role", "user")
        if uname in self.user_tab_permissions:
            return list(self.user_tab_permissions[uname])
        return list(self.role_permissions.get(role, DEFAULT_ROLE_PERMISSIONS.get(role, ["dashboard", "assets", "guides"])))

    def require_tab(self, request: Any, tab: str, *, detail: str) -> None:
        """그 탭을 쓸 수 있는 사용자만 그 탭의 쓰기 API 를 호출(화면 숨김만으로는 API 가 열려 있다)."""
        if not self.auth_enabled:
            return
        sess = self.session(request)
        if not sess or tab not in self.allowed_tabs(sess):
            raise HTTPException(status_code=403, detail=detail)

    def require_account_view(self, request: Any) -> None:
        """계정 거버넌스 열람 — 역할 목록은 admin 이 조정(account_view_roles). 계정 정보가 나가는 모든 경로 공용."""
        from mori_soc.api.auth import parse_account_view_roles
        if self.auth_enabled and self.session_role(request) not in parse_account_view_roles(self.settings):
            raise HTTPException(status_code=403, detail="계정 거버넌스 열람 권한이 없습니다. (admin이 역할 조정 가능)")

    def require_not_self_approval(self, created_by: str, actor: str, what: str) -> None:
        """직무분리(SoD, 리뷰 #23) — 작성자/검토자 == 승인자면 409. org 설정 governance_sod 또는
        MORI_GOVERNANCE_SOD 로 켠다(기본 off). 거버넌스·증적 승인 공용."""
        import os
        val = str((self.settings or {}).get("governance_sod", "")
                  or os.getenv("MORI_GOVERNANCE_SOD", "")).strip().lower()
        if val in ("1", "true", "yes", "on") and created_by and created_by == actor:
            raise HTTPException(status_code=409,
                                detail=f"직무분리(SoD): {what} 은(는) 작성자({created_by})와 다른 사람이 수행해야 합니다.")

    def actor(self, request: Any, claimed: Any = "") -> str:
        """기록 행위자 — 로그인 세션 사용자. 본문 actor/*_by 는 인증 off 일 때만 쓴다(위조 차단).

        인증이 켜져 있으면 본문값은 어떤 경우에도 쓰지 않는다 — 세션을 못 읽은 경우에도 "unknown" 이지 남의 이름이 아니다.
        """
        user = self.session_username(request)
        if user:
            return user
        if self.auth_enabled:
            return "unknown"
        return str(claimed or "").strip() or "unknown"

    def require_ingest_auth(self, request: Any) -> None:
        """/ingest/* 공통 인증: MORI_INGEST_TOKEN(상수시간 비교) 또는 admin/security 세션.

        /ingest/* 는 세션 미들웨어를 우회하므로 세션 폴백 경로의 CSRF(Origin) 검사도 여기서 한다.
        """
        import hmac
        import os

        token_required = os.getenv("MORI_INGEST_TOKEN", "").strip()
        if token_required:
            auth = request.headers.get("authorization", "")
            provided = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-mori-token", "").strip()
            if not hmac.compare_digest(provided.encode(), token_required.encode()):
                raise HTTPException(status_code=401, detail="invalid ingest token")
            return
        if not self.session_username(request):
            raise HTTPException(status_code=401, detail="auth required (login or set MORI_INGEST_TOKEN)")
        from mori_soc.api.auth import _origin_allowed
        origin = request.headers.get("origin", "")
        if origin and not _origin_allowed(origin, request.headers.get("host", "")):
            raise HTTPException(status_code=403, detail="CSRF: cross-origin state change blocked")
        self.require_admin_or_security(request, detail="ingest via session requires admin/security")

    def host_risk(self, request: Any, store: Any = None,
                  metrics: "Optional[MetricSnapshot]" = None) -> "Optional[dict[str, dict[str, Any]]]":
        """호스트 위험점수(hostname → 점수·등급, 열린 취약점 위험 매트릭스 점수의 최댓값) — 지표 스냅샷의 risk.host.

        위험 평가는 admin·security 전용이라 그 밖의 역할에는 None(화면은 '-'). ``metrics`` 를 주면 그 스냅샷을 쓴다.
        """
        if self.auth_enabled and self.session_role(request) not in ADMIN_SECURITY:
            return None
        return (metrics or self.metric_snapshot()).risk.host

    def merged_catalog(self) -> dict[str, Any]:
        """통제 카탈로그 병합본 — **정본은 governance**, 없으면 콘텐츠 패키지로 폴백(ADR-0001).

        읽기 순서:
          1) governance(`gov_control_definitions`) 에 통제가 있으면 그걸 구 카탈로그 모양으로
             변환해 쓴다. 정본이 하나여야 "어느 쪽이 맞나"가 사라진다.
          2) 아직 import 되지 않은 환경(신규 설치 등)이면 `controls_catalog.json` 으로 폴백한다.
             빈 governance 를 사실로 내보내 "통제 0개" 화면을 만들지 않는다.
        어느 경로든 admin/NLP 오버레이는 그대로 위에 얹는다. 구 DB 에는 쓰지 않는다(ADR-0002).
        트리·카테고리 표·성숙도·"오늘 채울 통제"가 모두 이 한 카탈로그를 본다.
        """
        from mori_soc.services.control_catalog import load_catalog, merge_edits
        from mori_soc.services.governance_catalog_adapter import load_catalog_from_repo
        base = load_catalog()
        governed = load_catalog_from_repo(self.state_repo, base_catalog=base)
        return merge_edits(governed or base, self.catalog_edits or {})

    def metric_snapshot(self, service: Any = None) -> MetricSnapshot:
        """이 요청의 지표 스냅샷(services.metrics) — 화면 숫자는 모두 여기서 읽는다.

        store 스냅샷 1개 + 운영 상태(조치·트리아지·담당자·증적·계정 호스트)를 묶는다. 계산은 도메인을
        읽을 때 한 번(카탈로그도 카테고리 표를 읽을 때만 불러온다).
        """
        import os

        from mori_soc.api.routes.settings import read_risk_doa
        from mori_soc.repositories.postgres import _alert_window_days
        self.refresh_host_accounts()   # 워커가 DB 에 쓴 계정을 반영(1분에 한 번)
        svc = service or self.get_query_service()   # type: ignore[misc]
        return build_metric_snapshot(
            svc.store, vuln_actions=self.vuln_actions, alert_triage=self.triage_store,
            asset_owners=self.asset_owners, control_evidence=self.control_evidence,
            account_hosts=list((self.host_accounts or {}).keys()), catalog=self.merged_catalog,
            host_accounts=self.host_accounts or {}, account_approvals=self.account_approvals or {},
            settings=self.settings,
            alert_window_days=_alert_window_days() if os.getenv("MORI_DATABASE_URL", "").strip() else None,
            host_plans=self.action_plans, risk_register=self.risk_register, risk_doa=read_risk_doa(self.settings),
            scan_events=self._scan_events,
        )

    def _scan_events(self) -> list[dict[str, Any]]:
        """코드 리뷰 스캔 기록(증적 이벤트) — 레포별 최신 스캔 판정용. 못 읽으면 빈 목록(행의 scan_time 으로 판정).

        shortcut: 최근 증적 이벤트 1000건 안의 스캔만 본다(scan-diff 와 같은 창), 그보다 오래된 스캔만 있는 레포는
        행 기준으로 판정된다 — 이벤트가 그보다 많아지면 저장소 조회에 delta_type 필터를 넘긴다."""
        if self.state_repo is None:
            return []
        try:
            return list(self.state_repo.load_evidence_events(limit=1000))
        except Exception:
            return []

    def require_admin_or_security(self, request: Any, *, detail: str) -> Optional[str]:
        """가장 흔한 게이트({admin, security}) 축약 — 증적·개인정보·위험 조회 계열 공용."""
        return self.require_role(request, ADMIN_SECURITY, detail=detail)

    def role_dep(self, allowed: "frozenset[str]", detail: str) -> Any:
        """require_role 을 FastAPI 의존성으로 — ``@app.get(..., dependencies=[ctx.role_dep(ADMIN, "…")])``.

        역할 집합이 고정인 엔드포인트용(본문에 따라 판단이 달라지면 핸들러 안에서 require_role 을 그대로 쓴다).
        auth off 면 통과, 아니면 같은 detail 의 403. 핸들러 본문보다(본문 필드 검증 422 보다도) 먼저 평가된다.
        """
        def _check(request: Request) -> None:
            self.require_role(request, allowed, detail=detail)

        return Depends(_check)


# 자주 쓰는 역할 묶음 (require_role · role_dep 의 allowed). frozenset 이라 실수로 고쳐도 다른 라우터에 번지지 않는다.
ADMIN: frozenset[str] = frozenset({"admin"})
ADMIN_SECURITY: frozenset[str] = frozenset({"admin", "security"})
LOG_VIEW: frozenset[str] = frozenset({"admin", "security", "auditor"})  # 감사 · 통합 로그 열람


__all__ = ["ADMIN", "ADMIN_SECURITY", "LOG_VIEW", "RouteContext"]
