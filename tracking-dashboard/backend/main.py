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
from schemas import (
    CreateCardRequest,
    CreateCardResponse,
    ClarifyTaskRequest,
    ClarifyTaskResponse,
    DeleteCardResponse,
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


def _fetch_card_data(connector: str, card_type: str, source_config: dict) -> tuple[dict, list[dict]]:
    result = run_connector(connector, card_type, source_config)
    if result.get("status") == "success":
        latest_data = dict(result.get("latest_data", {}))
        latest_data["_sources"] = result.get("sources", [])
        latest_data["_connector_errors"] = result.get("errors", [])
        latest_data["_data_spec"] = result.get("data_spec")
        latest_data["_view_spec"] = result.get("view_spec")
        return latest_data, result.get("history_points", [])

    latest_data = get_mock_latest_data(card_type, source_config)
    latest_data["_sources"] = result.get("sources", [])
    latest_data["_connector_errors"] = result.get("errors", [])
    latest_data["_data_spec"] = result.get("data_spec")
    latest_data["_view_spec"] = result.get("view_spec")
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
