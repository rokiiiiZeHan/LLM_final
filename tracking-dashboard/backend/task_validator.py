from __future__ import annotations

from typing import List

from connector_retriever import get_connector
from schemas import CardProposal, CreateCardRequest, ValidationResponse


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

    allowed_metrics = set(connector_doc["allowed_metrics"])
    invalid_metrics = [metric for metric in metrics if metric not in allowed_metrics]
    if invalid_metrics:
        errors.append(f"Unsupported metrics for {connector}: {', '.join(invalid_metrics)}.")

    missing_fields = [
        field
        for field in connector_doc["required_fields"]
        if required_fields.get(field) in (None, "")
    ]
    if missing_fields:
        errors.append(f"Missing required fields: {', '.join(missing_fields)}.")

    if source_type not in SUPPORTED_SOURCE_TYPES:
        errors.append(f'Unsupported source_type "{source_type}".')

    if chart_type not in SUPPORTED_CHARTS:
        errors.append(f'Unsupported chart_type "{chart_type}".')

    return ValidationResponse(is_valid=not errors, errors=errors)
