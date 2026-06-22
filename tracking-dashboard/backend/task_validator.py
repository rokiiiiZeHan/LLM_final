from __future__ import annotations

from typing import Any, List

from connector_retriever import get_connector
from page_monitor_extraction_plan import SUPPORTED_PAGE_MONITOR_METRIC_TYPES
from schemas import CardProposal, CreateCardRequest, ValidationResponse
from url_safety import validate_public_http_url


SUPPORTED_CHARTS = {"line", "bar", "list", "stat"}
SUPPORTED_SOURCE_TYPES = {"verified_connector", "mock_data", "experimental_source"}


def validate_proposal(proposal: CardProposal) -> ValidationResponse:
    return _validate(
        connector=proposal.connector,
        metrics=proposal.metrics,
        source_type=proposal.source_type,
        required_fields=proposal.required_fields,
        chart_type=proposal.visualization.chart_type,
    )


def validate_create_card(request: CreateCardRequest) -> ValidationResponse:
    return _validate(
        connector=request.connector,
        metrics=request.metrics,
        source_type=request.source_type,
        required_fields=request.source_config,
        chart_type=request.visualization.chart_type,
    )


def _validate(
    connector: str,
    metrics: List[str],
    source_type: str,
    required_fields: dict,
    chart_type: str,
) -> ValidationResponse:
    errors: List[str] = []
    connector_doc = get_connector(connector)

    if connector_doc is None:
        errors.append(f'Unsupported connector "{connector}".')
        return ValidationResponse(is_valid=False, errors=errors)

    if connector == "page_monitor_connector":
        errors.extend(_validate_page_monitor(required_fields))
    else:
        allowed_metrics = set(connector_doc["allowed_metrics"])
        invalid_metrics = [metric for metric in metrics if metric not in allowed_metrics]
        if invalid_metrics:
            errors.append(f"Unsupported metrics for {connector}: {', '.join(invalid_metrics)}.")

        missing_fields = [
            field
            for field in connector_doc["required_fields"]
            if _is_missing(required_fields.get(field))
        ]
        if missing_fields:
            errors.append(f"Missing required fields: {', '.join(missing_fields)}.")

    if source_type not in SUPPORTED_SOURCE_TYPES:
        errors.append(f'Unsupported source_type "{source_type}".')

    if chart_type not in SUPPORTED_CHARTS:
        errors.append(f'Unsupported chart_type "{chart_type}".')

    return ValidationResponse(is_valid=not errors, errors=errors)


def _validate_page_monitor(required_fields: dict[str, Any]) -> list[str]:
    errors: list[str] = []

    url = required_fields.get("url")
    if _is_missing(url):
        errors.append("Missing required fields: url.")
    else:
        url_validation = validate_public_http_url(str(url))
        if not url_validation.get("allowed"):
            errors.append("Unsafe URL for page_monitor_connector")

    extraction_plan = required_fields.get("extraction_plan")
    if not isinstance(extraction_plan, dict) or not extraction_plan:
        errors.append("Missing extraction_plan for page_monitor_connector")
        extraction_plan = {}

    selected_field = required_fields.get("selected_field") or extraction_plan.get("selected_field")
    if not isinstance(selected_field, dict) or _is_missing(selected_field.get("label")):
        errors.append("Missing selected field for page_monitor_connector")

    confirmation_completed = required_fields.get("user_confirmation_completed")
    if confirmation_completed is None:
        confirmation_completed = extraction_plan.get("user_confirmation_completed")
    if confirmation_completed is False:
        errors.append("User confirmation is required for page_monitor_connector")

    metric_type = (
        required_fields.get("metric_type")
        or extraction_plan.get("metric_type")
        or (selected_field.get("metric_type") if isinstance(selected_field, dict) else None)
        or "unknown"
    )
    normalized_metric_type = str(metric_type).strip().lower()
    if normalized_metric_type not in SUPPORTED_PAGE_MONITOR_METRIC_TYPES:
        errors.append(f"Unsupported metric_type for page_monitor_connector: {metric_type}")

    return errors


def _is_missing(value: Any) -> bool:
    return value in (None, "", [], {})
