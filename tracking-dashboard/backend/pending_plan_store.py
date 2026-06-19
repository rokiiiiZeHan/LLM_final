from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4


PENDING_PLAN_TTL_MINUTES = 30
_PENDING_PLANS: dict[str, dict[str, Any]] = {}


def create_pending_plan(task_spec: dict, tracking_plan: dict, context: dict | None = None) -> str:
    cleanup_expired_pending_plans()
    pending_plan_id = str(uuid4())
    now = _utcnow()
    _PENDING_PLANS[pending_plan_id] = {
        "pending_plan_id": pending_plan_id,
        "task_spec": deepcopy(task_spec),
        "tracking_plan": deepcopy(tracking_plan),
        "context": deepcopy(context or {}),
        "created_at": now,
        "updated_at": now,
        "expires_at": now + timedelta(minutes=PENDING_PLAN_TTL_MINUTES),
    }
    return pending_plan_id


def get_pending_plan(pending_plan_id: str) -> dict[str, Any] | None:
    cleanup_expired_pending_plans()
    record = _PENDING_PLANS.get(pending_plan_id)
    if record is None:
        return None
    if record["expires_at"] <= _utcnow():
        delete_pending_plan(pending_plan_id)
        return None
    return deepcopy(record)


def update_pending_plan(
    pending_plan_id: str,
    task_spec: dict,
    tracking_plan: dict,
    context: dict | None = None,
) -> None:
    existing = _PENDING_PLANS.get(pending_plan_id)
    if existing is None:
        return
    now = _utcnow()
    next_context = deepcopy(existing.get("context") or {})
    next_context.update(deepcopy(context or {}))
    _PENDING_PLANS[pending_plan_id] = {
        "pending_plan_id": pending_plan_id,
        "task_spec": deepcopy(task_spec),
        "tracking_plan": deepcopy(tracking_plan),
        "context": next_context,
        "created_at": existing["created_at"],
        "updated_at": now,
        "expires_at": now + timedelta(minutes=PENDING_PLAN_TTL_MINUTES),
    }


def delete_pending_plan(pending_plan_id: str) -> None:
    _PENDING_PLANS.pop(pending_plan_id, None)


def cleanup_expired_pending_plans() -> None:
    now = _utcnow()
    expired_ids = [plan_id for plan_id, record in _PENDING_PLANS.items() if record["expires_at"] <= now]
    for plan_id in expired_ids:
        _PENDING_PLANS.pop(plan_id, None)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)
