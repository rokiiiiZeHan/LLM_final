from __future__ import annotations

import sys
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from card_identity import build_canonical_key
from database import (
    archive_card,
    create_card_record,
    find_active_card_by_canonical_key,
    get_card,
    init_db,
    list_cards,
    log_validation,
    update_card_data,
    update_card_record,
)
from llm_parser import clarify_pending_task, parse_user_task
from connectors.connector_runner import run_connector
from mock_connectors import generate_mock_summary, get_mock_latest_data, history_points
from page_monitor_extraction_plan import build_extraction_plan, build_page_monitor_proposal, normalize_page_monitor_metric
from page_monitor_fetcher import fetch_public_html
from page_monitor_field_discovery import discover_fields_from_html
from page_monitor_site_profiles import detect_site_profile, extract_profile_candidates
from pending_plan_store import delete_pending_plan, get_pending_plan, update_pending_plan
from schemas import (
    CancelPendingPlanRequest,
    CancelPendingPlanResponse,
    CreateCardRequest,
    CreateCardResponse,
    ClarifyTaskRequest,
    ClarifyTaskResponse,
    DeleteCardResponse,
    PageMonitorDiscoverFieldsRequest,
    PageMonitorDiscoverFieldsResponse,
    PageMonitorSelectFieldRequest,
    ParseTaskRequest,
    ParseTaskResponse,
    RefreshCardResponse,
    SummaryResponse,
    TrackingCard,
    UpdateCardRequest,
    UpdateCardResponse,
    ValidationRequest,
    ValidationResponse,
)
from task_validator import validate_create_card, validate_proposal
from tracking_plan import TrackingPlan


def _fetch_card_data(connector: str, card_type: str, source_config: dict) -> tuple[dict, list[dict]]:
    result = run_connector(connector, card_type, source_config)
    if result.get("status") == "success":
        latest_data = dict(result.get("latest_data", {}))
        view_spec = dict(result.get("view_spec") or {})
        connector_warnings = list(result.get("warnings", []) or [])
        if connector_warnings:
            view_spec["warnings"] = list(view_spec.get("warnings") or []) + connector_warnings
        latest_data["_sources"] = result.get("sources", [])
        latest_data["_connector_errors"] = result.get("errors", [])
        latest_data["_connector_warnings"] = connector_warnings
        latest_data["_data_spec"] = result.get("data_spec")
        latest_data["_view_spec"] = view_spec
        return latest_data, result.get("history_points", [])

    latest_data = get_mock_latest_data(card_type, source_config)
    view_spec = dict(result.get("view_spec") or {})
    connector_warnings = list(result.get("warnings", []) or [])
    if connector_warnings:
        view_spec["warnings"] = list(view_spec.get("warnings") or []) + connector_warnings
    latest_data["_sources"] = result.get("sources", [])
    latest_data["_connector_errors"] = result.get("errors", [])
    latest_data["_connector_warnings"] = connector_warnings
    latest_data["_data_spec"] = result.get("data_spec")
    latest_data["_view_spec"] = view_spec
    return latest_data, history_points(card_type, latest_data)


app = FastAPI(title="LLM Tracking Dashboard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/api/health")
def health_check() -> dict:
    return {"status": "ok", "message": "backend is running"}


@app.post("/api/parse-task", response_model=ParseTaskResponse)
def parse_task(request: ParseTaskRequest) -> ParseTaskResponse:
    response = parse_user_task(request.user_query)

    for proposal in response.proposals:
        validation = validate_proposal(proposal)
        log_validation(
            user_query=request.user_query,
            payload=proposal.model_dump(),
            is_valid=validation.is_valid,
            errors=validation.errors,
            repair_attempted=False,
        )

    return response


@app.post("/api/clarify-task", response_model=ClarifyTaskResponse)
def clarify_task(request: ClarifyTaskRequest) -> ClarifyTaskResponse:
    response = clarify_pending_task(
        pending_plan_id=request.pending_plan_id,
        answer=request.answer,
        selected_candidate_id=request.selected_candidate_id,
    )

    for proposal in response.proposals:
        validation = validate_proposal(proposal)
        log_validation(
            user_query=request.answer or request.selected_candidate_id or "[clarification]",
            payload=proposal.model_dump(),
            is_valid=validation.is_valid,
            errors=validation.errors,
            repair_attempted=False,
        )

    return ClarifyTaskResponse.model_validate(response.model_dump())


@app.post("/api/cancel-pending-plan", response_model=CancelPendingPlanResponse)
def cancel_pending_plan(request: CancelPendingPlanRequest) -> CancelPendingPlanResponse:
    delete_pending_plan(request.pending_plan_id)
    return CancelPendingPlanResponse(message="Current pending tracking plan has been cancelled.")


@app.post("/api/page-monitor/discover-fields", response_model=PageMonitorDiscoverFieldsResponse)
def discover_page_monitor_fields(request: PageMonitorDiscoverFieldsRequest) -> PageMonitorDiscoverFieldsResponse:
    pending_plan_id = request.pending_plan_id
    pending_plan: dict | None = None
    tracking_plan_payload: dict | None = None
    task_spec_payload: dict | None = None
    url = request.url
    target_metric = request.target_metric or "value"
    candidate_labels = list(request.candidate_labels or [])
    context: dict = {}

    if pending_plan_id:
        pending_plan = get_pending_plan(pending_plan_id)
        if pending_plan is None:
            return PageMonitorDiscoverFieldsResponse(
                status="expired",
                pending_plan_id=None,
                field_candidates=[],
                message="This page monitor planning session has expired.",
                recoverable=True,
            )
        tracking_plan_payload = pending_plan["tracking_plan"]
        task_spec_payload = pending_plan["task_spec"]
        tracking_plan = TrackingPlan.model_validate(tracking_plan_payload)
        if tracking_plan.source_strategy != "page_monitor":
            return PageMonitorDiscoverFieldsResponse(
                status="error",
                pending_plan_id=pending_plan_id,
                field_candidates=[],
                message="The current pending plan is not a page monitor task.",
                recoverable=True,
            )
        url = url or tracking_plan.source.url
        target_metric = tracking_plan.extraction.target_metric or target_metric
        candidate_labels = tracking_plan.extraction.candidate_labels or candidate_labels
        context = dict(pending_plan.get("context") or {})

    if not url:
        return PageMonitorDiscoverFieldsResponse(
            status="error",
            pending_plan_id=pending_plan_id,
            field_candidates=[],
            message="A public URL is required before field discovery can run.",
            recoverable=True,
            error_reason="invalid_url",
        )

    profile = detect_site_profile(url, "")
    fetch_result = fetch_public_html(url)
    if fetch_result.get("status") != "success":
        if profile:
            field_candidates = extract_profile_candidates(profile, url, "", target_metric, candidate_labels)
            if field_candidates:
                if pending_plan_id and tracking_plan_payload is not None:
                    context.update(
                        {
                            "field_candidates": field_candidates,
                            "last_discovery_url": url,
                        }
                    )
                    if task_spec_payload is not None:
                        update_pending_plan(pending_plan_id, task_spec_payload, tracking_plan_payload, context=context)
                return PageMonitorDiscoverFieldsResponse(
                    status="field_candidates",
                    pending_plan_id=pending_plan_id,
                    field_candidates=field_candidates,
                    message="Select the field you want to track.",
                    recoverable=True,
                    final_url=url,
                )
        return PageMonitorDiscoverFieldsResponse(
            status="error",
            pending_plan_id=pending_plan_id,
            field_candidates=[],
            message=fetch_result.get("error", "Failed to fetch the target page."),
            recoverable=True,
            error_reason=fetch_result.get("error_reason"),
            status_code=fetch_result.get("status_code"),
            final_url=fetch_result.get("final_url"),
        )

    discovery = discover_fields_from_html(
        html=fetch_result["html"],
        target_metric=target_metric,
        candidate_labels=candidate_labels,
        url=fetch_result.get("final_url") or url,
    )
    field_candidates = discovery.get("field_candidates", [])

    if pending_plan_id and tracking_plan_payload is not None:
        context.update(
            {
                "field_candidates": field_candidates,
                "last_discovery_url": fetch_result.get("final_url") or url,
            }
        )
        if task_spec_payload is not None:
            update_pending_plan(pending_plan_id, task_spec_payload, tracking_plan_payload, context=context)

    if not field_candidates:
        html_text = fetch_result.get("text") or ""
        html_source = fetch_result.get("html") or ""
        error_reason = "js_rendered_page" if len(html_text.strip()) < 40 and html_source.lower().count("<script") >= 3 else "no_field_candidates"
        message = (
            "This page appears to rely on JavaScript rendering, which is not supported in the safe page monitor mode."
            if error_reason == "js_rendered_page"
            else "No field candidates found. Try a page with visible text, tables, or static embedded data."
        )
        return PageMonitorDiscoverFieldsResponse(
            status="error",
            pending_plan_id=pending_plan_id,
            field_candidates=[],
            message=message,
            recoverable=True,
            error_reason=error_reason,
            final_url=fetch_result.get("final_url") or url,
        )

    return PageMonitorDiscoverFieldsResponse(
        status="field_candidates",
        pending_plan_id=pending_plan_id,
        field_candidates=field_candidates,
        message="Select the field you want to track.",
        recoverable=True,
        final_url=fetch_result.get("final_url") or url,
    )


@app.post("/api/page-monitor/select-field", response_model=ParseTaskResponse)
def select_page_monitor_field(request: PageMonitorSelectFieldRequest) -> ParseTaskResponse:
    pending_plan = get_pending_plan(request.pending_plan_id)
    if pending_plan is None:
        return ParseTaskResponse(
            status="expired",
            domain="page_monitor",
            entity=None,
            intent="track_status",
            message="This page monitor planning session has expired.",
            needs_clarification=False,
            clarification_questions=[],
            planner_source="rule_fallback",
        )

    task_spec_payload = pending_plan["task_spec"]
    tracking_plan_payload = pending_plan["tracking_plan"]
    context = dict(pending_plan.get("context") or {})
    field_candidates = context.get("field_candidates") or []
    selected_field = next((item for item in field_candidates if item.get("id") == request.field_id), None)
    if selected_field is None:
        return ParseTaskResponse(
            status="error",
            domain=task_spec_payload.get("domain") or "page_monitor",
            entity=task_spec_payload.get("target_entity"),
            intent=task_spec_payload.get("operation") or "track_status",
            message="The selected field is no longer available. Run field discovery again.",
            needs_clarification=False,
            clarification_questions=[],
            planner_source=context.get("planner_source", "rule_fallback"),
            pending_plan_id=request.pending_plan_id,
            tracking_plan=tracking_plan_payload,
        )

    tracking_plan = TrackingPlan.model_validate(tracking_plan_payload)
    normalized_metric = normalize_page_monitor_metric(tracking_plan.extraction.target_metric or "value", selected_field)
    extraction_plan = build_extraction_plan(
        url=tracking_plan.source.url or context.get("last_discovery_url") or "",
        target_metric=tracking_plan.extraction.target_metric or "value",
        candidate_labels=tracking_plan.extraction.candidate_labels,
        field_candidate=selected_field,
    )

    tracking_plan.source.connector = "page_monitor_connector"
    tracking_plan.source.source_config = {
        "url": tracking_plan.source.url or extraction_plan["url"],
        "target_metric": normalized_metric["target_metric"],
        "metric_key": normalized_metric["metric_key"],
        "metric_type": normalized_metric["metric_type"],
        "candidate_labels": tracking_plan.extraction.candidate_labels,
        "selected_field": extraction_plan["selected_field"],
        "extraction_plan": extraction_plan,
        "user_confirmation_completed": True,
    }
    tracking_plan.source.source_type = "web_page"
    tracking_plan.source.access_method = "http_fetch"
    tracking_plan.extraction.needs_field_discovery = False
    tracking_plan.extraction.target_metric = normalized_metric["target_metric"]
    tracking_plan.extraction.metric_type = normalized_metric["metric_type"]
    tracking_plan.status = "ready"

    proposal = build_page_monitor_proposal(
        task_spec=task_spec_payload,
        tracking_plan=tracking_plan.model_dump(),
        extraction_plan=extraction_plan,
    )
    delete_pending_plan(request.pending_plan_id)

    return ParseTaskResponse(
        status="ready",
        domain=task_spec_payload.get("domain") or "page_monitor",
        entity=task_spec_payload.get("target_entity"),
        intent=task_spec_payload.get("operation") or "track_status",
        message="The page monitor proposal is ready for confirmation.",
        proposals=[proposal],
        needs_clarification=False,
        clarification_questions=[],
        planner_source=context.get("planner_source", "rule_fallback"),
        tracking_plan=tracking_plan.model_dump(),
        llm_validation_status=context.get("llm_validation_status"),
        planner_notes=context.get("planner_notes"),
        resolver_status="resolved",
    )


@app.post("/api/validate-task", response_model=ValidationResponse)
def validate_task(request: ValidationRequest) -> ValidationResponse:
    return validate_proposal(request.proposal)


@app.post("/api/cards", response_model=CreateCardResponse)
def create_card(request: CreateCardRequest) -> CreateCardResponse:
    validation = validate_create_card(request)
    if not validation.is_valid:
        raise HTTPException(status_code=400, detail=validation.errors)

    canonical_key = build_canonical_key(request.connector, request.card_type, request.source_config)
    existing_card = find_active_card_by_canonical_key(canonical_key)
    if existing_card is not None:
        return CreateCardResponse(
            message="A matching tracking card already exists.",
            card=existing_card,
            created=False,
            duplicate=True,
            existing_card_id=existing_card.card_id,
        )

    latest_data, history_data = _fetch_card_data(request.connector, request.card_type, request.source_config)
    ai_summary = generate_mock_summary(request.card_type, latest_data)
    card = create_card_record(request, latest_data, history_data, ai_summary, canonical_key=canonical_key)

    return CreateCardResponse(
        message="Card created successfully.",
        card=card,
        created=True,
        duplicate=False,
        existing_card_id=None,
    )


@app.get("/api/cards", response_model=List[TrackingCard])
def get_cards(include_archived: bool = False) -> List[TrackingCard]:
    return list_cards(include_archived=include_archived)


@app.delete("/api/cards/{card_id}", response_model=DeleteCardResponse)
def delete_card(card_id: int) -> DeleteCardResponse:
    try:
        archive_card(card_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return DeleteCardResponse(message="Card archived successfully.", archived=True, card_id=card_id)


@app.patch("/api/cards/{card_id}", response_model=UpdateCardResponse)
def patch_card(card_id: int, request: UpdateCardRequest) -> UpdateCardResponse:
    try:
        current_card = get_card(card_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    next_source_config = request.source_config if request.source_config is not None else current_card.source_config
    next_visualization = request.visualization if request.visualization is not None else current_card.visualization
    validation = validate_create_card(
        CreateCardRequest(
            card_type=current_card.card_type,
            title=request.title if request.title is not None else current_card.title,
            source_type=current_card.source_type,
            connector=current_card.connector,
            source_config=next_source_config,
            metrics=current_card.metrics,
            visualization=next_visualization,
            alert_rules=current_card.alert_rules,
            schedule=request.schedule if request.schedule is not None else current_card.schedule,
        )
    )
    if not validation.is_valid:
        raise HTTPException(status_code=400, detail=validation.errors)

    canonical_key = build_canonical_key(current_card.connector, current_card.card_type, next_source_config)
    duplicate_card = find_active_card_by_canonical_key(canonical_key, exclude_card_id=card_id)
    if duplicate_card is not None:
        return UpdateCardResponse(
            message="Another matching tracking card already exists.",
            card=None,
            updated=False,
            duplicate=True,
            existing_card_id=duplicate_card.card_id,
        )

    updated_card = update_card_record(card_id, request, canonical_key=canonical_key)
    return UpdateCardResponse(
        message="Card updated successfully.",
        card=updated_card,
        updated=True,
        duplicate=False,
        existing_card_id=None,
    )


@app.post("/api/cards/{card_id}/refresh", response_model=RefreshCardResponse)
def refresh_card(card_id: int) -> RefreshCardResponse:
    try:
        card = get_card(card_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    latest_data, history_data = _fetch_card_data(card.connector, card.card_type, card.source_config)
    ai_summary = generate_mock_summary(card.card_type, latest_data)
    refreshed = update_card_data(card_id, latest_data, history_data, ai_summary)

    return RefreshCardResponse(message="Card refreshed successfully.", card=refreshed)


@app.post("/api/cards/{card_id}/summarize", response_model=SummaryResponse)
def summarize_card(card_id: int) -> SummaryResponse:
    try:
        card = get_card(card_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    ai_summary = generate_mock_summary(card.card_type, card.latest_data)
    refreshed = update_card_data(card_id, card.latest_data, card.history_data, ai_summary)
    return SummaryResponse(card_id=card_id, ai_summary=refreshed.ai_summary)
