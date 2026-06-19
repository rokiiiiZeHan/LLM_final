from __future__ import annotations

from typing import Any

from connector_retriever import get_connector
from task_spec import TaskSpec
from tracking_plan import TrackingPlan


def validate_llm_planning_result(result: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []

    if not isinstance(result, dict):
        return {"is_valid": False, "status": "invalid", "errors": ["Planning result must be a JSON object."]}

    if "task_spec" not in result:
        errors.append("Missing task_spec.")
    if "tracking_plan" not in result:
        errors.append("Missing tracking_plan.")
    if errors:
        return {"is_valid": False, "status": "invalid", "errors": errors}

    task_spec_payload = _normalize_task_spec_payload(result["task_spec"])
    tracking_plan_payload = _normalize_tracking_plan_payload(result["tracking_plan"])

    try:
        task_spec = TaskSpec.model_validate(task_spec_payload)
    except Exception as exc:
        errors.append(f"task_spec validation failed: {exc}")
        task_spec = None

    try:
        tracking_plan = TrackingPlan.model_validate(tracking_plan_payload)
    except Exception as exc:
        errors.append(f"tracking_plan validation failed: {exc}")
        tracking_plan = None

    if errors or task_spec is None or tracking_plan is None:
        return {"is_valid": False, "status": "invalid", "errors": errors}

    if tracking_plan.safety.allow_arbitrary_code:
        errors.append("allow_arbitrary_code must be false.")
    if not tracking_plan.safety.user_confirmation_required:
        errors.append("user_confirmation_required must be true.")

    if tracking_plan.source_strategy == "known_connector":
        connector_name = tracking_plan.source.connector
        if not connector_name:
            errors.append("known_connector plan must include source.connector.")
        elif get_connector(connector_name) is None:
            errors.append(f"Unknown connector: {connector_name}")

    if tracking_plan.source_strategy == "page_monitor":
        if tracking_plan.source.url:
            if tracking_plan.source.source_type != "web_page":
                errors.append("page_monitor with URL must use source_type=web_page.")
        if tracking_plan.source.access_method not in {"http_fetch", "unknown"}:
            errors.append("page_monitor access_method must be http_fetch or unknown.")
        if tracking_plan.source.requires_login:
            errors.append("page_monitor cannot require login.")
        if tracking_plan.safety.allow_login_required_pages:
            errors.append("allow_login_required_pages must be false.")

    return {
        "is_valid": not errors,
        "status": "valid" if not errors else "invalid",
        "errors": errors,
        "task_spec": task_spec,
        "tracking_plan": tracking_plan,
        "planner_notes": result.get("planner_notes"),
        "confidence": float(result.get("confidence", tracking_plan.confidence or 0.0)),
    }


def _normalize_task_spec_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(payload or {})
    normalized["filters"] = normalized.get("filters") or {}
    normalized["required_slots"] = normalized.get("required_slots") or []
    normalized["extracted_slots"] = normalized.get("extracted_slots") or {}
    return normalized


def _normalize_tracking_plan_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(payload or {})
    normalized["source"] = dict(normalized.get("source") or {})
    normalized["extraction"] = dict(normalized.get("extraction") or {})
    normalized["schedule"] = dict(normalized.get("schedule") or {})
    normalized["view"] = dict(normalized.get("view") or {})
    normalized["safety"] = dict(normalized.get("safety") or {})
    normalized["metadata"] = normalized.get("metadata") or {}
    normalized["clarification_questions"] = normalized.get("clarification_questions") or []

    normalized["source"]["access_method"] = normalized["source"].get("access_method") or "unknown"
    normalized["source"]["source_config"] = normalized["source"].get("source_config") or {}
    normalized["source"]["requires_login"] = bool(normalized["source"].get("requires_login", False))
    normalized["extraction"]["fields"] = normalized["extraction"].get("fields") or []
    normalized["extraction"]["needs_field_discovery"] = bool(
        normalized["extraction"].get("needs_field_discovery", False)
    )
    normalized["extraction"]["candidate_labels"] = normalized["extraction"].get("candidate_labels") or []
    normalized["safety"]["allow_arbitrary_code"] = bool(normalized["safety"].get("allow_arbitrary_code", False))
    normalized["safety"]["allow_login_required_pages"] = bool(
        normalized["safety"].get("allow_login_required_pages", False)
    )
    normalized["safety"]["user_confirmation_required"] = bool(
        normalized["safety"].get("user_confirmation_required", True)
    )
    return normalized
