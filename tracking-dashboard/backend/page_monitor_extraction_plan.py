from __future__ import annotations

import re
from typing import Any

from schemas import CardProposal, VisualizationConfig

from page_monitor_field_discovery import discover_fields_from_html


SUPPORTED_PAGE_MONITOR_METRIC_TYPES = {
    "money",
    "number",
    "percentage",
    "status",
    "ranking",
    "text",
    "date",
    "record_list",
    "table",
    "unknown",
}
METRIC_KEY_RE = re.compile(r"[^a-z0-9]+")
DATE_TEXT_RE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ t]\d{1,2}:\d{2}(?::\d{2})?)?$")
MONEY_TEXT_RE = re.compile(r"(?:cny|rmb|usd|eur|gbp|jpy|\$|￥|¥|€|£)", re.IGNORECASE)
STATUS_HINTS = {
    "available",
    "sold out",
    "out of stock",
    "in stock",
    "open",
    "closed",
    "live",
    "final",
    "scheduled",
    "delayed",
    "cancelled",
    "active",
    "inactive",
    "yes",
    "no",
}


def normalize_page_monitor_metric(
    target_metric: str | None,
    selected_field: dict[str, Any] | None,
) -> dict[str, str]:
    field = dict(selected_field or {})
    raw_label = str(field.get("label") or target_metric or "Web field").strip() or "Web field"
    metric_label = _display_metric_label(raw_label)
    metric_key = _metric_key_from_label(raw_label)
    metric_type = _infer_metric_type(field.get("metric_type"), field)
    return {
        "target_metric": metric_label,
        "metric_label": metric_label,
        "metric_key": metric_key,
        "metric_type": metric_type,
    }


def build_extraction_plan(
    *,
    url: str,
    target_metric: str,
    candidate_labels: list[str],
    field_candidate: dict[str, Any],
) -> dict[str, Any]:
    normalized_metric = normalize_page_monitor_metric(target_metric, field_candidate)
    metric_type = normalized_metric["metric_type"]
    selected_field = _selected_field_payload(field_candidate, metric_type)
    return {
        "url": url,
        "target_metric": normalized_metric["target_metric"],
        "metric_key": normalized_metric["metric_key"],
        "metric_type": metric_type,
        "profile": _profile_name(field_candidate),
        "field_label": field_candidate.get("label"),
        "selector_hint": field_candidate.get("selector_hint"),
        "context_hint": field_candidate.get("context"),
        "normalization": {
            "type": metric_type,
            "unit": field_candidate.get("unit"),
        },
        "candidate_labels": list(candidate_labels or []),
        "selected_field": selected_field,
        "user_confirmation_completed": True,
    }


def extract_field_with_plan(
    *,
    html: str,
    extraction_plan: dict[str, Any],
    target_metric: str,
    candidate_labels: list[str],
    url: str | None = None,
) -> dict[str, Any] | None:
    discovery = discover_fields_from_html(
        html=html,
        target_metric=target_metric,
        candidate_labels=candidate_labels or extraction_plan.get("candidate_labels") or [],
        url=url,
    )
    candidates = discovery.get("field_candidates", [])
    if not candidates:
        return None

    preferred_label = str(extraction_plan.get("field_label") or "").strip().lower()
    preferred_selector = str(extraction_plan.get("selector_hint") or "").strip().lower()
    preferred_context = str(extraction_plan.get("context_hint") or "").strip().lower()
    preferred_metric_type = str(extraction_plan.get("metric_type") or "").strip().lower()

    ranked: list[tuple[float, dict[str, Any]]] = []
    for candidate in candidates:
        score = float(candidate.get("confidence", 0.0))
        matched_by = []
        if preferred_label and preferred_label == str(candidate.get("label", "")).strip().lower():
            score += 0.4
            matched_by.append("field_label")
        if preferred_selector and preferred_selector == str(candidate.get("selector_hint", "")).strip().lower():
            score += 0.35
            matched_by.append("selector_hint")
        if preferred_context and preferred_context in str(candidate.get("context", "")).strip().lower():
            score += 0.2
            matched_by.append("context_hint")
        if preferred_metric_type and preferred_metric_type == str(candidate.get("metric_type", "")).strip().lower():
            score += 0.2
            matched_by.append("metric_type")
        enriched = dict(candidate)
        enriched["_selection_mode"] = "preferred" if matched_by else "fallback"
        enriched["_matched_by"] = matched_by
        ranked.append((score, enriched))

    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked[0][1] if ranked else None


def build_page_monitor_proposal(
    *,
    task_spec: dict[str, Any],
    tracking_plan: dict[str, Any],
    extraction_plan: dict[str, Any],
) -> CardProposal:
    source = tracking_plan.get("source") or {}
    extraction = tracking_plan.get("extraction") or {}
    target_metric = extraction_plan.get("target_metric") or extraction.get("target_metric") or task_spec.get("metric_intent") or "value"
    metric_key = extraction_plan.get("metric_key") or _metric_key_from_label(str(target_metric))
    candidate_labels = extraction.get("candidate_labels") or extraction_plan.get("candidate_labels") or []
    url = source.get("url") or extraction_plan.get("url") or ""
    metric_type = _normalize_supported_metric_type(extraction_plan.get("metric_type"))
    field_label = extraction_plan.get("field_label") or "Web field"

    chart_type = (
        "line"
        if metric_type in {"money", "number", "percentage"}
        else ("bar" if metric_type == "ranking" else ("list" if metric_type in {"record_list", "table"} else "stat"))
    )
    expected_kind = _expected_data_kind(metric_type)
    expected_view = _expected_view_type(metric_type)
    selected_field = extraction_plan.get("selected_field") or {}

    required_fields = {
        "url": url,
        "target_metric": target_metric,
        "metric_key": metric_key,
        "metric_type": metric_type,
        "candidate_labels": candidate_labels,
        "selected_field": selected_field,
        "extraction_plan": extraction_plan,
        "user_confirmation_completed": True,
    }

    title_subject = task_spec.get("target_entity") or field_label
    return CardProposal(
        card_type="page_monitor",
        title=f"{title_subject} Web Monitor",
        description="Track a selected field from a public web page without executing page scripts.",
        connector="page_monitor_connector",
        source_type="experimental_source",
        metrics=[metric_key],
        required_fields=required_fields,
        visualization=VisualizationConfig(
            chart_type=chart_type,
            x_axis="fetched_at" if chart_type == "line" else None,
            y_axis="value" if chart_type in {"line", "bar"} else None,
            expected_data_kind=expected_kind,
            expected_view_type=expected_view,
            confirmation_text=f"I will create a page monitor card for '{field_label}' from the selected public page field.",
        ),
    )


def _selected_field_payload(field_candidate: dict[str, Any], metric_type: str) -> dict[str, Any]:
    return {
        "id": field_candidate.get("id"),
        "label": field_candidate.get("label"),
        "value": field_candidate.get("value"),
        "normalized_value": field_candidate.get("normalized_value"),
        "metric_type": metric_type,
        "unit": field_candidate.get("unit"),
        "context": field_candidate.get("context"),
        "selector_hint": field_candidate.get("selector_hint"),
        "source": field_candidate.get("source"),
        "source_type": field_candidate.get("source_type"),
        "warning": field_candidate.get("warning"),
        "error_reason": field_candidate.get("error_reason"),
        "confidence": field_candidate.get("confidence"),
        "records": list(field_candidate.get("records") or []),
    }


def _metric_key_from_label(label: str) -> str:
    normalized = METRIC_KEY_RE.sub("_", label.strip().lower()).strip("_")
    return normalized or "web_field"


def _display_metric_label(label: str) -> str:
    compact = re.sub(r"[_./-]+", " ", label or "").strip()
    if not compact:
        return "Web Field"
    return " ".join(part.capitalize() for part in compact.split())


def _normalize_supported_metric_type(metric_type: Any) -> str:
    candidate = str(metric_type or "").strip().lower()
    if candidate in SUPPORTED_PAGE_MONITOR_METRIC_TYPES:
        return candidate
    return "unknown"


def _infer_metric_type(metric_type: Any, selected_field: dict[str, Any]) -> str:
    normalized = _normalize_supported_metric_type(metric_type)
    if normalized != "unknown":
        return normalized

    normalized_value = selected_field.get("normalized_value")
    value = selected_field.get("value")
    label = str(selected_field.get("label") or "").lower()
    text_value = str(value or "").strip()
    lowered_text = f"{label} {text_value}".lower()

    if any(token in label for token in {"rank", "ranking", "position", "standing"}):
        return "ranking"
    if MONEY_TEXT_RE.search(lowered_text):
        return "money"
    if isinstance(selected_field.get("records"), list) and selected_field.get("records"):
        return "record_list"
    if isinstance(normalized_value, (int, float)):
        return "number"
    if isinstance(value, (int, float)):
        return "number"
    if DATE_TEXT_RE.match(text_value):
        return "date"
    if any(hint in lowered_text for hint in STATUS_HINTS):
        return "status"
    if text_value:
        return "text"
    return "unknown"


def _expected_data_kind(metric_type: str) -> str:
    if metric_type == "money":
        return "price_history"
    if metric_type in {"number", "percentage"}:
        return "time_series"
    if metric_type == "ranking":
        return "ranking"
    if metric_type in {"record_list", "table"}:
        return "table"
    return "status"


def _expected_view_type(metric_type: str) -> str:
    if metric_type == "money":
        return "composite"
    if metric_type in {"number", "percentage"}:
        return "line_chart"
    if metric_type == "ranking":
        return "composite"
    if metric_type in {"record_list", "table"}:
        return "table"
    return "metric_cards"


def _profile_name(field_candidate: dict[str, Any]) -> str | None:
    source = str(field_candidate.get("source") or "")
    if source.startswith("site_profile:"):
        return source.split(":", 1)[1]
    return None
