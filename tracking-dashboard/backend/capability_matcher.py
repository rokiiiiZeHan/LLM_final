from __future__ import annotations

from typing import Any

from connector_retriever import load_registry
from task_spec import TaskSpec


MATCH_THRESHOLD = 0.7


def match_capability(task_spec: TaskSpec, registry: dict | None = None) -> dict[str, Any]:
    registry_data = registry or load_registry()

    if task_spec.domain == "unknown":
        return {
            "status": "unsupported",
            "connector": None,
            "card_type": None,
            "score": 0.0,
            "reason": task_spec.unsupported_reason or "Unable to determine the intended task domain.",
            "missing_slots": [],
            "task_spec": task_spec.model_dump(),
            "matched_capability": None,
        }

    best_match: dict[str, Any] | None = None

    for connector in registry_data["connectors"]:
        for capability in connector.get("capabilities", []):
            result = _evaluate_capability(task_spec, connector, capability)
            if best_match is None or result["score"] > best_match["score"]:
                best_match = result

    if best_match is None:
        return {
            "status": "unsupported",
            "connector": None,
            "card_type": None,
            "score": 0.0,
            "reason": task_spec.unsupported_reason or "No connector advertises support for this task domain.",
            "missing_slots": [],
            "task_spec": task_spec.model_dump(),
            "matched_capability": None,
        }

    if best_match["status"] == "matched" and best_match["score"] >= MATCH_THRESHOLD:
        return best_match

    if best_match["status"] == "needs_clarification":
        return best_match

    return {
        "status": "unsupported",
        "connector": best_match.get("connector"),
        "card_type": best_match.get("card_type"),
        "score": best_match["score"],
        "reason": task_spec.unsupported_reason or best_match["reason"],
        "missing_slots": [],
        "task_spec": task_spec.model_dump(),
        "matched_capability": best_match.get("matched_capability"),
    }


def _evaluate_capability(task_spec: TaskSpec, connector: dict[str, Any], capability: dict[str, Any]) -> dict[str, Any]:
    score = 0.0

    if task_spec.domain != capability.get("domain"):
        return _unsupported_result(task_spec, capability, connector, 0.0, "Domain mismatch.")
    score += 0.35

    if task_spec.object_type != capability.get("object_type"):
        return _unsupported_result(task_spec, capability, connector, score, "Object type mismatch.")
    score += 0.25

    supported_operations = set(capability.get("supported_operations", []))
    if task_spec.operation not in supported_operations:
        return _unsupported_result(task_spec, capability, connector, score, "Operation is not supported by this capability.")
    score += 0.20

    supported_metric_intents = set(capability.get("supported_metric_intents", []))
    if task_spec.metric_intent not in supported_metric_intents:
        return _unsupported_result(task_spec, capability, connector, score, "Metric intent is not supported by this capability.")
    score += 0.15

    missing_slots = [
        slot for slot in capability.get("required_slots", []) if task_spec.extracted_slots.get(slot) in (None, "")
    ]
    if missing_slots:
        return {
            "status": "needs_clarification",
            "connector": connector["name"],
            "card_type": capability.get("output_card_types", [None])[0],
            "score": round(score, 4),
            "reason": "The task matches an existing capability but required slots are missing.",
            "missing_slots": _normalize_missing_slots(task_spec, missing_slots),
            "task_spec": task_spec.model_dump(),
            "matched_capability": capability,
        }

    score += 0.05
    return {
        "status": "matched",
        "connector": connector["name"],
        "card_type": capability.get("output_card_types", [None])[0],
        "score": round(score, 4),
        "reason": "TaskSpec matches connector capability.",
        "missing_slots": [],
        "task_spec": task_spec.model_dump(),
        "matched_capability": capability,
    }


def _normalize_missing_slots(task_spec: TaskSpec, missing_slots: list[str]) -> list[str]:
    if task_spec.domain == "weather" and {"latitude", "longitude"} & set(missing_slots):
        return ["location_name"]
    return missing_slots


def _unsupported_result(
    task_spec: TaskSpec,
    capability: dict[str, Any],
    connector: dict[str, Any],
    score: float,
    reason: str,
) -> dict[str, Any]:
    return {
        "status": "unsupported",
        "connector": connector["name"],
        "card_type": capability.get("output_card_types", [None])[0],
        "score": round(score, 4),
        "reason": reason,
        "missing_slots": [],
        "task_spec": task_spec.model_dump(),
        "matched_capability": capability,
    }
