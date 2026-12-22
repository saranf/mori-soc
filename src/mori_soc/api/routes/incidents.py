"""Incident routes (Task J-4b7).

Registers the incident list / create / update / note endpoints on ``ctx.app``.
Handler bodies are verbatim from the original ``create_app`` closures; only the
unpacking preamble (binding shared stores + the ``get_query_service`` /
``get_session_username`` helpers from :class:`RouteContext`) is new.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, Request

from mori_soc.api.http_helpers import require_format
from mori_soc.api.payloads import _isoformat
from mori_soc.api.routes.context import RouteContext
from mori_soc.services.csv_export import csv_streaming_response


def register_incidents(ctx: RouteContext) -> None:
    app = ctx.app
    get_query_service = ctx.get_query_service
    incidents = ctx.incidents
    asset_owners = ctx.asset_owners
    _get_session_username = ctx.get_session_username
    _persist_incident = ctx.persist_incident

    def _ledger(actor: str, action: str, incident: dict[str, Any], what: str) -> None:
        """인시던트 변경을 해시체인 원장에도 남긴다 — 이력(ui_incidents)은 고칠 수 있는 표라 그것만으로는 변조를 못 잡는다.

        노트 본문은 넣지 않는다(원장은 지울 수 없다 — 개인정보·민감 내용이 영구히 남지 않게 식별자와 길이만).
        """
        if ctx.log_action:
            ctx.log_action(actor, action, f"{str(incident.get('incident_id', ''))[:8]} {what}")

    @app.get("/incidents", tags=["Incidents"])
    def incidents_list(request: Request, date_from: str = "", date_to: str = "", search: str = "", format: str = "json") -> Any:
        ctx.require_tab(request, "incidents", detail="사고 목록은 사고 탭 권한이 있는 사용자만 볼 수 있습니다.")
        format = require_format(format, "json", "csv")
        all_items = list(incidents.values())
        # Date filtering on created_at
        if date_from:
            try:
                from_dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
                if from_dt.tzinfo is None:
                    from_dt = from_dt.replace(tzinfo=timezone.utc)
                all_items = [i for i in all_items if i.get("created_at", "") >= _isoformat(from_dt)]
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="date_from must be ISO format (YYYY-MM-DD)") from exc
        if date_to:
            try:
                to_dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
                if to_dt.tzinfo is None:
                    to_dt = to_dt.replace(tzinfo=timezone.utc)
                # Include the whole day
                to_dt = to_dt.replace(hour=23, minute=59, second=59)
                all_items = [i for i in all_items if i.get("created_at", "") <= _isoformat(to_dt)]
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="date_to must be ISO format (YYYY-MM-DD)") from exc
        # Text search: title, analyst, status
        if search:
            kw = search.lower()
            all_items = [
                i for i in all_items
                if kw in i.get("title", "").lower()
                or kw in i.get("analyst", "").lower()
                or kw in i.get("status", "").lower()
            ]
        # Enrich incidents with related host/owner info
        try:
            store = get_query_service().store
            hostnames_map = {host.host_id: host.hostname for host in store.hosts}
            alert_map = {a.alert_id: a for a in store.alerts}
        except Exception:
            hostnames_map = {}
            alert_map = {}
        enriched = []
        for inc in all_items:
            item = dict(inc)
            # Resolve related hostnames/owners from alert_ids
            related_hosts: list[str] = []
            for aid in inc.get("alert_ids", []):
                alert_obj = alert_map.get(aid)
                if alert_obj:
                    hn = hostnames_map.get(alert_obj.host_id or "", alert_obj.host_id or "")
                    if hn and hn not in related_hosts:
                        related_hosts.append(hn)
            item["related_hosts"] = related_hosts
            owners_list = []
            for hn in related_hosts:
                owner_entry = asset_owners.get(hn, {})
                label = " / ".join(p for p in [owner_entry.get("owner", ""), owner_entry.get("team", "")] if p)
                if label and label not in owners_list:
                    owners_list.append(label)
            item["related_owners"] = owners_list
            enriched.append(item)
        if format == "csv":
            # 화면과 같은 열(관련 호스트 · 자산 담당자 · 담당 분석가)을 싣는다 — 예전 CSV 엔 ID · 제목 · 시각뿐이었다(QA 2026-12-19).
            # 상태는 화면 문구, 시각은 표시 시간대.
            from mori_soc.services.labels import status_label
            from mori_soc.util import display_tz_label, fmt_local, request_lang
            lang = request_lang(request)
            en, tz = lang == "en", display_tz_label()
            header_map = {
                "incident_id": "Incident ID" if en else "인시던트 ID", "title": "Title" if en else "제목",
                "status": "Status" if en else "상태", "analyst": "Analyst" if en else "담당 분석가",
                "hosts": "Related hosts" if en else "관련 호스트", "owners": "Asset owners" if en else "자산 담당자",
                "created_at": f"Created ({tz})" if en else f"생성 ({tz})",
                "updated_at": f"Updated ({tz})" if en else f"수정 ({tz})",
                "status_updated_at": f"Status changed ({tz})" if en else f"상태 변경 ({tz})",
                "alerts": "Alerts" if en else "경보 수", "notes": "Notes" if en else "노트 수",
                "is_test": "Test (excluded from evidence)" if en else "테스트(증적 제외)",
            }
            rows_csv = [{
                "incident_id": inc.get("incident_id", ""), "title": inc.get("title", ""),
                "status": status_label("incident", inc.get("status", ""), lang),
                "analyst": inc.get("analyst", ""),
                "hosts": ", ".join(inc.get("related_hosts", [])), "owners": ", ".join(inc.get("related_owners", [])),
                "created_at": fmt_local(inc.get("created_at", "")), "updated_at": fmt_local(inc.get("updated_at", "")),
                "status_updated_at": fmt_local(inc.get("status_updated_at", "")),
                "alerts": len(inc.get("alert_ids", [])), "notes": len(inc.get("notes", [])),
                "is_test": ("Yes" if en else "예") if inc.get("is_test") else "",
            } for inc in enriched]
            return csv_streaming_response(rows_csv, header_map, "mori-incidents")
        # total = 테스트로 표시한 것을 뺀 수(집계용). 목록에는 테스트도 그대로 싣는다
        tests = sum(1 for i in enriched if i.get("is_test"))
        return {"incidents": enriched, "total": len(enriched) - tests, "test_total": tests}

    @app.post("/incidents", tags=["Incidents"])
    def incidents_create(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        ctx.require_tab(request, "incidents", detail="사고 등록은 사고 탭 권한이 있는 사용자만 할 수 있습니다.")
        title = str(payload.get("title", "")).strip()
        if not title:
            raise HTTPException(status_code=400, detail="title is required")
        now_str = _isoformat(datetime.now(tz=timezone.utc))
        analyst = str(payload.get("analyst", "")).strip() or "unknown"
        handler = str(payload.get("handler", "")).strip()
        hostname = str(payload.get("hostname", "")).strip()
        incident: dict[str, Any] = {
            "incident_id": str(uuid.uuid4()),
            "title": title,
            "status": "open",
            "status_updated_at": now_str,
            "hostname": hostname,
            "analyst": analyst,
            "handler": handler or analyst,
            "alert_ids": list(payload.get("alert_ids") or []),
            "is_test": False,
            "notes": [],
            "history": [{"event": "created", "to_status": "open", "analyst": ctx.actor(request, analyst),
                         "changed_at": now_str}],
            "created_at": now_str,
            "updated_at": now_str,
        }
        incidents[incident["incident_id"]] = incident
        _persist_incident(incident["incident_id"])
        _ledger(incident["history"][0]["analyst"], "INCIDENT_CREATE", incident, title)
        return incident

    @app.patch("/incidents/{incident_id}", tags=["Incidents"])
    def incidents_update(incident_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        ctx.require_tab(request, "incidents", detail="사고 수정은 사고 탭 권한이 있는 사용자만 할 수 있습니다.")
        incident = incidents.get(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="incident not found")
        valid_statuses = {"open", "investigating", "resolved", "closed"}
        now_str = _isoformat(datetime.now(tz=timezone.utc))
        actor = ctx.actor(request, payload.get("actor"))
        history_before = len(incident.get("history") or [])
        if "status" in payload:
            new_status = payload["status"]
            if new_status not in valid_statuses:
                raise HTTPException(status_code=400, detail=f"status must be one of: {', '.join(sorted(valid_statuses))}")
            prev_status = incident.get("status", "open")
            if new_status != prev_status:
                incident.setdefault("history", []).append({
                    "event": "status_changed",
                    "from_status": prev_status,
                    "to_status": new_status,
                    "analyst": actor,
                    "changed_at": now_str,
                })
                incident["status_updated_at"] = now_str
            incident["status"] = new_status
        if "analyst" in payload:
            new_analyst = str(payload["analyst"]).strip()
            prev_analyst = incident.get("analyst", "")
            if new_analyst and new_analyst != prev_analyst:
                incident.setdefault("history", []).append({
                    "event": "analyst_changed",
                    "from_analyst": prev_analyst,
                    "to_analyst": new_analyst,
                    "analyst": actor,
                    "changed_at": now_str,
                })
                incident["analyst"] = new_analyst
        if "handler" in payload:
            new_handler = str(payload["handler"]).strip()
            prev_handler = incident.get("handler", "")
            if new_handler and new_handler != prev_handler:
                incident.setdefault("history", []).append({
                    "event": "handler_changed",
                    "from_handler": prev_handler,
                    "to_handler": new_handler,
                    "analyst": actor,
                    "changed_at": now_str,
                })
                incident["handler"] = new_handler
        if "title" in payload:
            incident["title"] = str(payload["title"]).strip()
        if "is_test" in payload:
            # 테스트 표시는 사람이 한다(제목으로 자동 판정하지 않는다) — 증적·집계에서만 빠지고 기록은 남는다
            if not isinstance(payload["is_test"], bool):
                raise HTTPException(status_code=400, detail="is_test must be a JSON boolean")
            if payload["is_test"] != bool(incident.get("is_test")):
                incident.setdefault("history", []).append({
                    "event": "test_changed", "from_test": str(bool(incident.get("is_test"))).lower(),
                    "to_test": str(payload["is_test"]).lower(), "analyst": actor, "changed_at": now_str,
                })
                incident["is_test"] = payload["is_test"]
        if "alert_ids" in payload:
            incident["alert_ids"] = list(payload["alert_ids"] or [])
        incident["updated_at"] = now_str
        _persist_incident(incident_id)
        # 이번 요청이 이력에 더한 변경(상태·담당자·조치자)만 원장에 — 바뀐 것이 없으면 남기지 않는다.
        changes = []
        for h in (incident.get("history") or [])[history_before:]:
            kind = str(h.get("event", "")).replace("_changed", "")
            changes.append(f"{kind}: {h.get(f'from_{kind}', '') or '-'}→{h.get(f'to_{kind}', '') or '-'}")
        if changes:
            _ledger(actor, "INCIDENT_UPDATE", incident, ", ".join(changes))
        return incident

    @app.post("/incidents/{incident_id}/notes", tags=["Incidents"])
    def incidents_add_note(incident_id: str, payload: dict[str, Any], request: Request) -> dict[str, Any]:
        ctx.require_tab(request, "incidents", detail="사고 메모는 사고 탭 권한이 있는 사용자만 남길 수 있습니다.")
        incident = incidents.get(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="incident not found")
        text = str(payload.get("text", "")).strip()
        if not text:
            raise HTTPException(status_code=400, detail="text is required")
        note: dict[str, Any] = {
            "note_id": str(uuid.uuid4()),
            "text": text,
            "analyst": ctx.actor(request, payload.get("analyst")),
            "created_at": _isoformat(datetime.now(tz=timezone.utc)),
        }
        incident["notes"].append(note)
        incident["updated_at"] = note["created_at"]
        _persist_incident(incident_id)
        _ledger(note["analyst"], "INCIDENT_NOTE", incident, f"note {note['note_id'][:8]} ({len(text)}자)")
        return note


__all__ = ["register_incidents"]
