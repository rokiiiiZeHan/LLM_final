from __future__ import annotations

import re
from copy import deepcopy
from typing import Any


URL_PATTERN = re.compile(r"https?://\S+", flags=re.IGNORECASE)
DATE_PATTERN = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")


def merge_clarification_answer(
    task_spec: dict,
    tracking_plan: dict,
    answer: str | None,
    selected_candidate_id: str | None,
    context: dict | None = None,
) -> tuple[dict, dict, dict]:
    updated_task_spec = deepcopy(task_spec)
    updated_tracking_plan = deepcopy(tracking_plan)
    merge_context = deepcopy(context or {})

    normalized_answer = (answer or "").strip()
    selected_candidate = _find_selected_candidate(selected_candidate_id, merge_context.get("candidates") or [])
    if selected_candidate is not None:
        _merge_candidate(updated_task_spec, updated_tracking_plan, selected_candidate)
        merge_context["resolution_source"] = "user_selected_candidate"
        merge_context["selected_candidate_id"] = selected_candidate_id
        merge_context["last_answer"] = normalized_answer
        return updated_task_spec, updated_tracking_plan, merge_context

    if normalized_answer:
        merge_context["last_answer"] = normalized_answer
        _merge_free_text_answer(updated_task_spec, updated_tracking_plan, normalized_answer, merge_context)

    return updated_task_spec, updated_tracking_plan, merge_context


def _find_selected_candidate(selected_candidate_id: str | None, candidates: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not selected_candidate_id:
        return None
    return next((candidate for candidate in candidates if candidate.get("id") == selected_candidate_id), None)


def _merge_candidate(task_spec: dict, tracking_plan: dict, candidate: dict[str, Any]) -> None:
    updates = deepcopy(candidate.get("updates") or {})
    extracted_slots = dict(task_spec.get("extracted_slots") or {})
    extracted_slots.update(updates)
    task_spec["extracted_slots"] = extracted_slots

    source_config = dict((tracking_plan.get("source") or {}).get("source_config") or {})
    source_config.update(updates)
    tracking_plan.setdefault("source", {})
    tracking_plan["source"]["source_config"] = source_config

    if candidate.get("source") == "geocoder":
        task_spec["target_entity"] = updates.get("location_name") or candidate.get("label")
    elif task_spec.get("domain") == "f1":
        task_spec["target_entity"] = updates.get("driver_name") or candidate.get("label")


def _merge_free_text_answer(task_spec: dict, tracking_plan: dict, answer: str, context: dict[str, Any]) -> None:
    domain = task_spec.get("domain")
    source_strategy = tracking_plan.get("source_strategy")
    extracted_slots = dict(task_spec.get("extracted_slots") or {})
    source_config = dict((tracking_plan.get("source") or {}).get("source_config") or {})
    missing_slots = list(context.get("missing_slots") or [])

    if source_strategy == "page_monitor" or "url" in missing_slots:
        url = _extract_url(answer)
        if url:
            tracking_plan.setdefault("source", {})
            tracking_plan["source"]["url"] = url
            tracking_plan["source"]["source_type"] = "web_page"
            tracking_plan["source"]["access_method"] = "http_fetch"
            tracking_plan.setdefault("extraction", {})
            tracking_plan["extraction"]["needs_field_discovery"] = True
            return

    if domain == "weather":
        extracted_slots["location_name"] = answer
        extracted_slots.pop("latitude", None)
        extracted_slots.pop("longitude", None)
        task_spec["target_entity"] = answer
        source_config.pop("latitude", None)
        source_config.pop("longitude", None)
    elif domain == "f1":
        extracted_slots["driver_name"] = answer
        extracted_slots.pop("driver_number", None)
        task_spec["target_entity"] = answer
        source_config.pop("driver_number", None)
    elif domain == "flight_price":
        departure_date = _extract_date(answer)
        if departure_date and "departure_date" in missing_slots:
            extracted_slots["departure_date"] = departure_date
        elif len(missing_slots) == 1 and missing_slots[0] in {"origin", "destination"}:
            extracted_slots[missing_slots[0]] = answer
    elif domain == "github":
        if "days" in missing_slots:
            lowered = answer.lower()
            if "month" in lowered or "30" in lowered or "一个月" in answer:
                extracted_slots["days"] = 30
            else:
                extracted_slots["days"] = 7
        elif "language" in missing_slots:
            extracted_slots["language"] = answer
    elif domain == "news":
        extracted_slots["keywords"] = answer

    task_spec["extracted_slots"] = extracted_slots
    source_config.update(extracted_slots)
    tracking_plan.setdefault("source", {})
    tracking_plan["source"]["source_config"] = source_config


def _extract_url(answer: str) -> str | None:
    match = URL_PATTERN.search(answer)
    return match.group(0) if match else None


def _extract_date(answer: str) -> str | None:
    match = DATE_PATTERN.search(answer)
    return match.group(1) if match else None
