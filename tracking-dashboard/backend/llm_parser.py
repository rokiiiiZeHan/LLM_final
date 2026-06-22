from __future__ import annotations

from typing import Any

from capability_matcher import match_capability
from clarification_merger import is_cancellation_intent, looks_like_new_task, merge_clarification_answer
from connector_retriever import get_connector, retrieve_connectors
from entity_resolver import resolve_entities
from llm_client import LLMPlanningError, is_deepseek_enabled
from llm_tracking_planner import plan_with_deepseek
from page_monitor_extraction_plan import build_page_monitor_proposal
from pending_plan_store import create_pending_plan, delete_pending_plan, get_pending_plan, update_pending_plan
from schemas import CardProposal, ParseTaskResponse, VisualizationConfig
from task_planner import build_task_spec
from task_spec import TaskSpec
from task_validator import validate_proposal
from tracking_plan import TrackingPlan
from tracking_plan_validator import validate_llm_planning_result


def parse_task_with_retriever(user_query: str) -> ParseTaskResponse:
    task_spec = build_task_spec(user_query)
    retriever_candidates = retrieve_connectors(user_query, top_k=3)
    retrieved_names = [item["name"] for item in retriever_candidates]
    match_result = match_capability(task_spec)
    tracking_plan = _build_rule_tracking_plan(task_spec, match_result)

    if tracking_plan.source_strategy == "page_monitor":
        return _finalize_task_plan(
            task_spec=task_spec,
            tracking_plan=tracking_plan,
            retrieved_names=retrieved_names,
            planner_source="rule_fallback",
            llm_validation_status="rule_only",
            planner_notes=None,
            llm_confidence=None,
        )

    if match_result["status"] == "unsupported":
        f1_trend_downgrade = _f1_trend_downgrade(task_spec)
        if f1_trend_downgrade is not None:
            tracking_plan = _with_clarification(tracking_plan, [f1_trend_downgrade["question"]])
            pending_plan_id = _save_pending_plan(
                None,
                task_spec,
                tracking_plan,
                context={
                    "retrieved_connectors": retrieved_names,
                    "planner_source": "rule_fallback",
                    "llm_validation_status": "rule_only",
                    "clarification_questions": [f1_trend_downgrade["question"]],
                    "clarification_source": "f1_trend_downgrade",
                    "downgrade_to": f1_trend_downgrade["downgrade_to"],
                },
            )
            return ParseTaskResponse(
                status="needs_clarification",
                domain=task_spec.domain or "unknown",
                entity=task_spec.target_entity,
                intent=task_spec.operation or "unknown",
                message=f1_trend_downgrade["message"],
                needs_clarification=True,
                clarification_questions=[f1_trend_downgrade["question"]],
                retrieved_connectors=retrieved_names,
                planner_source="rule_fallback",
                tracking_plan=tracking_plan.model_dump(),
                llm_validation_status="rule_only",
                pending_plan_id=pending_plan_id,
                pending_task_spec=task_spec.model_dump(),
            )
        return ParseTaskResponse(
            status="unsupported",
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message=_build_unsupported_message(task_spec, match_result),
            needs_clarification=False,
            clarification_questions=[],
            retrieved_connectors=retrieved_names,
            planner_source="rule_fallback",
            tracking_plan=tracking_plan.model_dump(),
            llm_validation_status="rule_only",
            unsupported_reason=task_spec.unsupported_reason or match_result.get("reason"),
        )

    if match_result["status"] == "needs_clarification":
        questions = _build_clarification_questions(task_spec, match_result["missing_slots"])
        tracking_plan = _build_rule_tracking_plan(task_spec, match_result, clarification_questions=questions)
        pending_plan_id = _save_pending_plan(
            None,
            task_spec,
            tracking_plan,
            context={
                "retrieved_connectors": retrieved_names,
                "planner_source": "rule_fallback",
                "llm_validation_status": "rule_only",
                "missing_slots": match_result["missing_slots"],
                "clarification_questions": questions,
                "clarification_source": "matcher",
            },
        )
        return ParseTaskResponse(
            status="needs_clarification",
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message=_build_clarification_message(task_spec),
            needs_clarification=True,
            clarification_questions=questions,
            retrieved_connectors=retrieved_names,
            planner_source="rule_fallback",
            tracking_plan=tracking_plan.model_dump(),
            llm_validation_status="rule_only",
            pending_plan_id=pending_plan_id,
            pending_task_spec=task_spec.model_dump(),
        )

    proposal = _build_proposal(task_spec, match_result["connector"], match_result["card_type"])
    validation = validate_proposal(proposal)
    if not validation.is_valid:
        tracking_plan = _build_rule_tracking_plan(task_spec, match_result, clarification_questions=validation.errors)
        pending_plan_id = _save_pending_plan(
            None,
            task_spec,
            tracking_plan,
            context={
                "retrieved_connectors": retrieved_names,
                "planner_source": "rule_fallback",
                "llm_validation_status": "rule_only",
                "missing_slots": [],
                "clarification_questions": validation.errors,
                "clarification_source": "proposal_validation",
            },
        )
        return ParseTaskResponse(
            status="needs_clarification",
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message="I understood the task direction, but some required fields still need confirmation before a card can be created.",
            needs_clarification=True,
            clarification_questions=validation.errors,
            retrieved_connectors=retrieved_names,
            planner_source="rule_fallback",
            tracking_plan=tracking_plan.model_dump(),
            llm_validation_status="rule_only",
            pending_plan_id=pending_plan_id,
            pending_task_spec=task_spec.model_dump(),
        )

    return ParseTaskResponse(
        status="ready",
        domain=task_spec.domain or "unknown",
        entity=task_spec.target_entity,
        intent=task_spec.operation or "unknown",
        message=_build_success_message(task_spec),
        proposals=[proposal],
        needs_clarification=False,
        clarification_questions=[],
        retrieved_connectors=retrieved_names,
        planner_source="rule_fallback",
        tracking_plan=_build_rule_tracking_plan(task_spec, match_result, proposal=proposal).model_dump(),
        llm_validation_status="rule_only",
    )


def parse_user_task(user_query: str) -> ParseTaskResponse:
    if not is_deepseek_enabled():
        fallback = parse_task_with_retriever(user_query)
        fallback.llm_validation_status = "skipped_no_key"
        return fallback

    retriever_candidates = retrieve_connectors(user_query, top_k=3)
    retrieved_names = [item["name"] for item in retriever_candidates]

    try:
        llm_result = plan_with_deepseek(user_query)
        validation = validate_llm_planning_result(llm_result)
        if not validation["is_valid"]:
            fallback = parse_task_with_retriever(user_query)
            fallback.retrieved_connectors = retrieved_names
            fallback.llm_validation_status = "invalid_fallback"
            fallback.llm_error = "; ".join(validation["errors"])
            return fallback

        return _finalize_task_plan(
            task_spec=validation["task_spec"],
            tracking_plan=validation["tracking_plan"],
            retrieved_names=retrieved_names,
            planner_source="deepseek",
            llm_validation_status="valid",
            planner_notes=validation.get("planner_notes"),
            llm_confidence=validation.get("confidence"),
        )
    except LLMPlanningError as exc:
        fallback = parse_task_with_retriever(user_query)
        fallback.retrieved_connectors = retrieved_names
        fallback.llm_validation_status = "api_error_fallback"
        fallback.llm_error = str(exc)
        return fallback
    except Exception as exc:
        fallback = parse_task_with_retriever(user_query)
        fallback.retrieved_connectors = retrieved_names
        fallback.llm_validation_status = "unexpected_fallback"
        fallback.llm_error = f"{exc.__class__.__name__}: {exc}"
        return fallback


def clarify_pending_task(
    pending_plan_id: str,
    answer: str | None = None,
    selected_candidate_id: str | None = None,
) -> ParseTaskResponse:
    pending_plan = get_pending_plan(pending_plan_id)
    if pending_plan is None:
        return ParseTaskResponse(
            status="expired",
            domain="unknown",
            entity=None,
            intent="unknown",
            message="This clarification session has expired. Please restate the full tracking request.",
            needs_clarification=False,
            clarification_questions=[],
            planner_source="rule_fallback",
        )

    if is_cancellation_intent(answer):
        _clear_pending_plan(pending_plan_id)
        return ParseTaskResponse(
            status="cancelled",
            domain=pending_plan["task_spec"].get("domain") or "unknown",
            entity=pending_plan["task_spec"].get("target_entity"),
            intent=pending_plan["task_spec"].get("operation") or "unknown",
            message="Current pending tracking plan has been cancelled.",
            needs_clarification=False,
            clarification_questions=[],
            planner_source=(pending_plan.get("context") or {}).get("planner_source", "rule_fallback"),
        )

    if answer and not selected_candidate_id and looks_like_new_task(answer):
        return ParseTaskResponse(
            status="needs_restart",
            domain=pending_plan["task_spec"].get("domain") or "unknown",
            entity=pending_plan["task_spec"].get("target_entity"),
            intent=pending_plan["task_spec"].get("operation") or "unknown",
            message="This looks like a new tracking request. Use the main input to start a new task, or cancel the current plan first.",
            needs_clarification=True,
            clarification_questions=pending_plan.get("context", {}).get("clarification_questions", []),
            planner_source=(pending_plan.get("context") or {}).get("planner_source", "rule_fallback"),
            pending_plan_id=pending_plan_id,
            pending_task_spec=pending_plan["task_spec"],
            tracking_plan=pending_plan["tracking_plan"],
        )

    updated_task_spec, updated_tracking_plan, merge_context = merge_clarification_answer(
        pending_plan["task_spec"],
        pending_plan["tracking_plan"],
        answer,
        selected_candidate_id,
        context=pending_plan.get("context"),
    )

    task_spec = TaskSpec.model_validate(updated_task_spec)
    tracking_plan = TrackingPlan.model_validate(updated_tracking_plan)
    context = dict(pending_plan.get("context") or {})
    context.update(merge_context)

    return _finalize_task_plan(
        task_spec=task_spec,
        tracking_plan=tracking_plan,
        retrieved_names=context.get("retrieved_connectors", []),
        planner_source=context.get("planner_source", "rule_fallback"),
        llm_validation_status=context.get("llm_validation_status", "clarification"),
        planner_notes=context.get("planner_notes"),
        llm_confidence=context.get("llm_confidence"),
        pending_plan_id=pending_plan_id,
        pending_context=context,
    )


def _finalize_task_plan(
    task_spec: TaskSpec,
    tracking_plan: TrackingPlan,
    retrieved_names: list[str],
    planner_source: str,
    llm_validation_status: str,
    planner_notes: str | None,
    llm_confidence: float | None,
    pending_plan_id: str | None = None,
    pending_context: dict[str, Any] | None = None,
) -> ParseTaskResponse:
    resolver_result = resolve_entities(task_spec.model_dump(), tracking_plan.model_dump())
    task_spec, tracking_plan = _apply_resolver_updates(task_spec, tracking_plan, resolver_result)

    if tracking_plan.source_strategy == "page_monitor":
        if resolver_result["status"] in {"ambiguous", "unresolved"}:
            tracking_plan = _with_clarification(tracking_plan, resolver_result["clarification_questions"])
            return _build_pending_response(
                task_spec=task_spec,
                tracking_plan=tracking_plan,
                retrieved_names=retrieved_names,
                planner_source=planner_source,
                llm_validation_status=llm_validation_status,
                planner_notes=planner_notes,
                llm_confidence=llm_confidence,
                message=tracking_plan.confirmation_text
                or "This looks like a page monitoring task, but a public URL is still required.",
                questions=resolver_result["clarification_questions"],
                resolver_result=resolver_result,
                clarification_source="resolver",
                pending_plan_id=pending_plan_id,
                pending_context=pending_context,
            )

        tracking_plan = tracking_plan.model_copy(update={"status": "ready_for_field_discovery"})
        return _build_page_monitor_response(
            task_spec=task_spec,
            tracking_plan=tracking_plan,
            retrieved_names=retrieved_names,
            planner_notes=planner_notes,
            llm_confidence=llm_confidence,
            resolver_result=resolver_result,
            planner_source=planner_source,
            llm_validation_status=llm_validation_status,
            pending_plan_id=pending_plan_id,
            pending_context=pending_context,
        )

    if resolver_result["status"] in {"ambiguous", "unresolved"}:
        tracking_plan = _with_clarification(tracking_plan, resolver_result["clarification_questions"])
        return _build_pending_response(
            task_spec=task_spec,
            tracking_plan=tracking_plan,
            retrieved_names=retrieved_names,
            planner_source=planner_source,
            llm_validation_status=llm_validation_status,
            planner_notes=planner_notes,
            llm_confidence=llm_confidence,
            message=_build_resolution_message(task_spec, resolver_result),
            questions=resolver_result["clarification_questions"],
            resolver_result=resolver_result,
            clarification_source="resolver",
            pending_plan_id=pending_plan_id,
            pending_context=pending_context,
        )

    match_result = match_capability(task_spec)
    if match_result["status"] == "unsupported":
        f1_trend_downgrade = _f1_trend_downgrade(task_spec)
        if f1_trend_downgrade is not None:
            tracking_plan = _with_clarification(tracking_plan, [f1_trend_downgrade["question"]])
            tracking_plan.view.preferred_view = None
            tracking_plan.view.expected_data_kind = None
            tracking_plan.view.expected_view_type = None
            tracking_plan.confirmation_text = f1_trend_downgrade["question"]
            return _build_pending_response(
                task_spec=task_spec,
                tracking_plan=tracking_plan,
                retrieved_names=retrieved_names,
                planner_source=planner_source,
                llm_validation_status=llm_validation_status,
                planner_notes=planner_notes,
                llm_confidence=llm_confidence,
                message=f1_trend_downgrade["message"],
                questions=[f1_trend_downgrade["question"]],
                resolver_result=resolver_result,
                clarification_source="f1_trend_downgrade",
                pending_plan_id=pending_plan_id,
                pending_context={**(pending_context or {}), "downgrade_to": f1_trend_downgrade["downgrade_to"]},
            )
        _clear_pending_plan(pending_plan_id)
        tracking_plan = _with_status(tracking_plan, "unsupported")
        return ParseTaskResponse(
            status="unsupported",
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message=_build_unsupported_message(task_spec, match_result),
            needs_clarification=False,
            clarification_questions=[],
            retrieved_connectors=retrieved_names,
            planner_source=planner_source,
            tracking_plan=tracking_plan.model_dump(),
            llm_confidence=llm_confidence,
            llm_validation_status=llm_validation_status,
            unsupported_reason=task_spec.unsupported_reason or match_result.get("reason"),
            planner_notes=planner_notes,
            **_resolver_response_fields(resolver_result),
        )

    if match_result["status"] == "needs_clarification":
        questions = tracking_plan.clarification_questions or _build_clarification_questions(task_spec, match_result["missing_slots"])
        tracking_plan = _with_clarification(tracking_plan, questions)
        return _build_pending_response(
            task_spec=task_spec,
            tracking_plan=tracking_plan,
            retrieved_names=retrieved_names,
            planner_source=planner_source,
            llm_validation_status=llm_validation_status,
            planner_notes=planner_notes,
            llm_confidence=llm_confidence,
            message=tracking_plan.confirmation_text or _build_clarification_message(task_spec),
            questions=questions,
            resolver_result=resolver_result,
            clarification_source="matcher",
            pending_plan_id=pending_plan_id,
            pending_context={**(pending_context or {}), "missing_slots": match_result["missing_slots"]},
        )

    proposal = _build_proposal(task_spec, match_result["connector"], match_result["card_type"], tracking_plan=tracking_plan)
    proposal_validation = validate_proposal(proposal)
    if not proposal_validation.is_valid:
        tracking_plan = _with_clarification(tracking_plan, proposal_validation.errors)
        return _build_pending_response(
            task_spec=task_spec,
            tracking_plan=tracking_plan,
            retrieved_names=retrieved_names,
            planner_source=planner_source,
            llm_validation_status=llm_validation_status,
            planner_notes=planner_notes,
            llm_confidence=llm_confidence,
            message="I understood the task direction, but some required fields still need confirmation before a card can be created.",
            questions=proposal_validation.errors,
            resolver_result=resolver_result,
            clarification_source="proposal_validation",
            pending_plan_id=pending_plan_id,
            pending_context=pending_context,
        )

    _clear_pending_plan(pending_plan_id)
    tracking_plan = _with_status(tracking_plan, "ready")
    return ParseTaskResponse(
        status="ready",
        domain=task_spec.domain or "unknown",
        entity=task_spec.target_entity,
        intent=task_spec.operation or "unknown",
        message=_build_success_message(task_spec),
        proposals=[proposal],
        needs_clarification=False,
        clarification_questions=[],
        retrieved_connectors=retrieved_names,
        planner_source=planner_source,
        tracking_plan=tracking_plan.model_dump(),
        llm_confidence=llm_confidence,
        llm_validation_status=llm_validation_status,
        planner_notes=planner_notes,
        **_resolver_response_fields(resolver_result),
    )


def _build_pending_response(
    task_spec: TaskSpec,
    tracking_plan: TrackingPlan,
    retrieved_names: list[str],
    planner_source: str,
    llm_validation_status: str,
    planner_notes: str | None,
    llm_confidence: float | None,
    message: str,
    questions: list[str],
    resolver_result: dict[str, Any],
    clarification_source: str,
    pending_plan_id: str | None,
    pending_context: dict[str, Any] | None,
) -> ParseTaskResponse:
    next_pending_plan_id = _save_pending_plan(
        pending_plan_id,
        task_spec,
        tracking_plan,
        context={
            **(pending_context or {}),
            "retrieved_connectors": retrieved_names,
            "planner_source": planner_source,
            "llm_validation_status": llm_validation_status,
            "planner_notes": planner_notes,
            "llm_confidence": llm_confidence,
            "candidates": resolver_result.get("candidates", []),
            "clarification_questions": questions,
            "clarification_source": clarification_source,
            "missing_slots": resolver_result.get("missing_slots", []) or (pending_context or {}).get("missing_slots", []),
        },
    )
    return ParseTaskResponse(
        status="needs_clarification",
        domain=task_spec.domain or "unknown",
        entity=task_spec.target_entity,
        intent=task_spec.operation or "unknown",
        message=message,
        needs_clarification=True,
        clarification_questions=questions,
        retrieved_connectors=retrieved_names,
        planner_source=planner_source,
        tracking_plan=tracking_plan.model_dump(),
        llm_confidence=llm_confidence,
        llm_validation_status=llm_validation_status,
        planner_notes=planner_notes,
        pending_plan_id=next_pending_plan_id,
        pending_task_spec=task_spec.model_dump(),
        **_resolver_response_fields(resolver_result),
    )


def _build_page_monitor_response(
    task_spec: TaskSpec,
    tracking_plan: TrackingPlan,
    retrieved_names: list[str],
    planner_notes: str | None,
    llm_confidence: float | None,
    resolver_result: dict[str, Any],
    planner_source: str,
    llm_validation_status: str,
    pending_plan_id: str | None,
    pending_context: dict[str, Any] | None,
) -> ParseTaskResponse:
    status = tracking_plan.status or "ready_for_field_discovery"
    if status == "unsupported":
        _clear_pending_plan(pending_plan_id)
        return ParseTaskResponse(
            status="unsupported",
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message=tracking_plan.unsupported_reason or "This request is outside the supported tracking scope.",
            needs_clarification=False,
            clarification_questions=[],
            unsupported_reason=tracking_plan.unsupported_reason,
            retrieved_connectors=retrieved_names,
            planner_source=planner_source,
            tracking_plan=tracking_plan.model_dump(),
            llm_confidence=llm_confidence,
            llm_validation_status=llm_validation_status,
            planner_notes=planner_notes,
            **_resolver_response_fields(resolver_result),
        )
    if status == "ready":
        status = "ready_for_field_discovery"
    tracking_plan = tracking_plan.model_copy(
        update={
            "status": status,
            "extraction": tracking_plan.extraction.model_copy(update={"needs_field_discovery": True}),
        }
    )
    next_pending_plan_id = _save_pending_plan(
        pending_plan_id,
        task_spec,
        tracking_plan,
        context={
            **(pending_context or {}),
            "retrieved_connectors": retrieved_names,
            "planner_source": planner_source,
            "llm_validation_status": llm_validation_status,
            "planner_notes": planner_notes,
            "llm_confidence": llm_confidence,
            "candidates": resolver_result.get("candidates", []),
            "clarification_questions": tracking_plan.clarification_questions,
            "clarification_source": "page_monitor",
            "field_candidates": [],
        },
    )
    common = dict(
        domain=task_spec.domain or "unknown",
        entity=task_spec.target_entity,
        intent=task_spec.operation or "unknown",
        retrieved_connectors=retrieved_names,
        planner_source=planner_source,
        tracking_plan=tracking_plan.model_dump(),
        llm_confidence=llm_confidence,
        llm_validation_status=llm_validation_status,
        planner_notes=planner_notes,
        pending_plan_id=next_pending_plan_id,
        pending_task_spec=task_spec.model_dump(),
        **_resolver_response_fields(resolver_result),
    )

    if status == "needs_clarification":
        questions = tracking_plan.clarification_questions or ["Please provide the public URL to monitor."]
        return ParseTaskResponse(
            status="needs_clarification",
            message=tracking_plan.confirmation_text or "This looks like a page monitoring task, but a public URL is still required.",
            needs_clarification=True,
            clarification_questions=questions,
            **common,
        )

    return ParseTaskResponse(
        status=status,
        message=tracking_plan.confirmation_text or "The page monitor plan is ready. Discover fields first, then confirm card creation.",
        needs_clarification=False,
        clarification_questions=[],
        **common,
    )


def _save_pending_plan(
    pending_plan_id: str | None,
    task_spec: TaskSpec,
    tracking_plan: TrackingPlan,
    context: dict[str, Any],
) -> str:
    task_spec_payload = task_spec.model_dump()
    tracking_plan_payload = tracking_plan.model_dump()
    if pending_plan_id:
        update_pending_plan(pending_plan_id, task_spec_payload, tracking_plan_payload, context=context)
        return pending_plan_id
    return create_pending_plan(task_spec_payload, tracking_plan_payload, context=context)


def _clear_pending_plan(pending_plan_id: str | None) -> None:
    if pending_plan_id:
        delete_pending_plan(pending_plan_id)


def _build_proposal(task_spec, connector_name: str, card_type: str, tracking_plan: TrackingPlan | None = None) -> CardProposal:
    connector = get_connector(connector_name) or {}
    source_type = connector.get("source_type", "verified_connector")
    expected = _expected_view_metadata(task_spec, tracking_plan=tracking_plan)

    if connector_name == "weather_connector":
        metric_name = _weather_metric_name(task_spec.metric_intent or "temperature")
        return CardProposal(
            card_type=card_type,
            title=f"{task_spec.extracted_slots['location_name']} Weather Forecast",
            description="Track current weather conditions and the next forecast window for this location.",
            connector=connector_name,
            source_type=source_type,
            metrics=[metric_name],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="line", x_axis="date", y_axis=metric_name, **expected),
        )

    if connector_name == "github_trending_connector":
        language = task_spec.extracted_slots.get("language")
        title = "GitHub Trending Repositories"
        if language:
            title = f"GitHub Trending Repositories ({language})"
        return CardProposal(
            card_type=card_type,
            title=title,
            description="Rank recently created repositories by star count within the selected time window.",
            connector=connector_name,
            source_type=source_type,
            metrics=["stars"],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="bar", x_axis="repository", y_axis="stars", **expected),
        )

    if connector_name == "f1_connector":
        required_fields = dict(task_spec.extracted_slots)
        required_fields.setdefault("metric_intent", task_spec.metric_intent)
        metric_intent = task_spec.metric_intent or "lap_duration"

        if metric_intent in {"driver_points", "driver_standings"}:
            driver_name = task_spec.extracted_slots.get("driver_name", task_spec.target_entity or "Selected driver")
            return CardProposal(
                card_type=card_type,
                title=f"{driver_name} Driver Standings",
                description="Track current F1 driver standings and season points for the selected driver.",
                connector=connector_name,
                source_type=source_type,
                metrics=["driver_points"],
                required_fields=required_fields,
                visualization=VisualizationConfig(chart_type="bar", x_axis="driver_name", y_axis="points", **expected),
            )

        if metric_intent in {"constructor_points", "constructor_standings"}:
            constructor = task_spec.extracted_slots.get("constructor", task_spec.target_entity or "Selected constructor")
            return CardProposal(
                card_type=card_type,
                title=f"{constructor} Constructor Standings",
                description="Track current F1 constructor standings and team points.",
                connector=connector_name,
                source_type=source_type,
                metrics=["constructor_points"],
                required_fields=required_fields,
                visualization=VisualizationConfig(chart_type="bar", x_axis="constructor", y_axis="points", **expected),
            )

        if metric_intent == "race_results":
            return CardProposal(
                card_type=card_type,
                title="Latest F1 Race Results",
                description="Track the latest available F1 race result table.",
                connector=connector_name,
                source_type=source_type,
                metrics=["race_results"],
                required_fields=required_fields,
                visualization=VisualizationConfig(chart_type="bar", x_axis="driver_name", y_axis="points", **expected),
            )

        driver_name = task_spec.extracted_slots.get("driver_name", f"Driver {task_spec.extracted_slots['driver_number']}")
        return CardProposal(
            card_type=card_type,
            title=f"{driver_name} F1 Lap Tracker",
            description="Track recent lap duration data for the selected F1 driver.",
            connector=connector_name,
            source_type=source_type,
            metrics=["lap_duration"],
            required_fields=required_fields,
            visualization=VisualizationConfig(chart_type="line", x_axis="lap_number", y_axis="lap_duration", **expected),
        )

    if connector_name == "flight_price_connector":
        origin = task_spec.extracted_slots["origin"]
        destination = task_spec.extracted_slots["destination"]
        return CardProposal(
            card_type=card_type,
            title=f"{origin} to {destination} Flight Price Tracker",
            description="Track mocked flight price changes for the selected route and departure date.",
            connector=connector_name,
            source_type=source_type,
            metrics=["price"],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="line", x_axis="date", y_axis="price", **expected),
        )

    if connector_name == "news_connector":
        keyword = task_spec.extracted_slots["keywords"]
        return CardProposal(
            card_type=card_type,
            title=f"{keyword} News Summary",
            description="Track topic-related news and summarize the latest updates.",
            connector=connector_name,
            source_type=source_type,
            metrics=["latest_articles", "weekly_summary", "source_count"],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="list", **expected),
        )

    if connector_name == "page_monitor_connector":
        extraction_plan = (tracking_plan.source.source_config if tracking_plan else {}).get("extraction_plan")
        if not extraction_plan:
            raise ValueError("page_monitor_connector proposal requires extraction_plan.")
        return build_page_monitor_proposal(
            task_spec=task_spec.model_dump(),
            tracking_plan=tracking_plan.model_dump() if tracking_plan else {},
            extraction_plan=extraction_plan,
        )

    raise ValueError(f"Unsupported matched connector: {connector_name}")


def _weather_metric_name(metric_intent: str) -> str:
    if metric_intent == "humidity":
        return "relative_humidity_2m"
    if metric_intent == "precipitation":
        return "precipitation_sum"
    return "temperature_2m_max"


def _expected_view_metadata(task_spec, tracking_plan: TrackingPlan | None = None) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    if tracking_plan is not None:
        if tracking_plan.view.expected_data_kind:
            metadata["expected_data_kind"] = tracking_plan.view.expected_data_kind
        if tracking_plan.view.expected_view_type:
            metadata["expected_view_type"] = tracking_plan.view.expected_view_type
        if tracking_plan.confirmation_text:
            metadata["confirmation_text"] = tracking_plan.confirmation_text

    if metadata:
        return metadata

    if task_spec.domain == "github":
        return {
            "expected_data_kind": "ranking",
            "expected_view_type": "composite",
            "confirmation_text": "I will create a GitHub trending repositories card with ranking, description, language, and links.",
        }
    if task_spec.domain == "weather":
        return {
            "expected_data_kind": "time_series",
            "expected_view_type": "line_chart",
            "confirmation_text": "I will create a weather forecast tracking card for the selected location.",
        }
    if task_spec.domain == "f1" and task_spec.metric_intent in {"driver_points", "driver_standings", "constructor_points", "constructor_standings", "race_results"}:
        return {
            "expected_data_kind": "ranking",
            "expected_view_type": "composite",
            "confirmation_text": "I will create an F1 current standings or race results card for the selected subject.",
        }
    if task_spec.domain == "f1":
        return {
            "expected_data_kind": "time_series",
            "expected_view_type": "line_chart",
            "confirmation_text": "I will create an F1 lap tracking card for the selected driver.",
        }
    if task_spec.domain == "flight_price":
        return {
            "expected_data_kind": "price_history",
            "expected_view_type": "line_chart",
            "confirmation_text": "I will create a mock flight price tracking card for the selected route.",
        }
    if task_spec.domain == "news":
        return {
            "expected_data_kind": "document_list",
            "expected_view_type": "list",
            "confirmation_text": "I will create a news summary tracking card for the selected topic.",
        }
    return {}


def _build_success_message(task_spec: TaskSpec) -> str:
    if task_spec.domain == "weather":
        location_name = task_spec.extracted_slots.get("location_name", task_spec.target_entity or "this location")
        return f"I recognized this as a weather tracking request for {location_name}."
    if task_spec.domain == "github":
        return "I recognized this as a GitHub trending repositories tracking request."
    if task_spec.domain == "f1":
        return f"I recognized this as an F1 tracking request for {task_spec.target_entity or 'the selected driver'}."
    if task_spec.domain == "flight_price":
        return "I recognized this as a flight price tracking request."
    if task_spec.domain == "news":
        return "I recognized this as a news tracking request."
    return "I recognized this as a supported tracking request."


def _build_clarification_message(task_spec: TaskSpec) -> str:
    if task_spec.domain == "page_monitor":
        return "This page monitoring request still needs a public URL."
    if task_spec.domain == "weather":
        return "This weather tracking request still needs a location."
    if task_spec.domain == "github":
        return "This GitHub tracking request still needs enough ranking scope information."
    if task_spec.domain == "f1":
        if task_spec.metric_intent in {"driver_points_trend", "constructor_points_trend"}:
            return "The current F1 connector can fetch the latest standings snapshot, but it does not support historical points trend data yet."
        if task_spec.metric_intent in {"driver_points", "constructor_points", "points"}:
            return "This F1 tracking request still needs a driver or constructor/team target."
        return "This F1 tracking request still needs driver information."
    if task_spec.domain == "flight_price":
        return "This flight price tracking request still needs a complete route."
    if task_spec.domain == "news":
        return "This news tracking request still needs a topic keyword."
    return "More information is required before planning can continue."


def _build_clarification_questions(task_spec: TaskSpec, missing_slots: list[str]) -> list[str]:
    questions: list[str] = []
    domain = task_spec.domain or "unknown"
    raw_query = (task_spec.raw_query or "").lower()
    for slot in missing_slots:
        if domain == "page_monitor" and slot == "url":
            if "nba" in raw_query and any(token in raw_query for token in ("game", "games", "score", "scores", "scoreboard")):
                questions.append("Please provide the NBA games page URL you want to monitor, for example https://www.nba.com/games.")
            else:
                questions.append("Please provide the public page URL you want to monitor.")
        elif domain == "weather" and slot == "location_name":
            questions.append("Which city or location should be tracked?")
        elif domain == "github" and slot == "days":
            questions.append("What time window should the GitHub ranking cover?")
        elif domain == "f1" and slot == "driver_number":
            if task_spec.metric_intent in {"driver_points", "constructor_points", "points"} and not task_spec.target_entity:
                questions.append("Which F1 driver or constructor/team do you want to track points for?")
            else:
                questions.append("Which F1 driver should be tracked?")
        elif domain == "f1" and slot == "constructor":
            questions.append("Which F1 constructor should be tracked?")
        elif domain == "flight_price" and slot == "origin":
            questions.append("What is the origin airport or city?")
        elif domain == "flight_price" and slot == "destination":
            questions.append("What is the destination airport or city?")
        elif domain == "flight_price" and slot == "departure_date":
            questions.append("What is the departure date?")
        elif domain == "news" and slot == "keywords":
            questions.append("Which topic or keyword should the news summary follow?")
    return questions or ["Please provide the missing task details."]


def _build_unsupported_message(task_spec: TaskSpec, match_result: dict[str, Any]) -> str:
    if task_spec.domain == "f1" and task_spec.metric_intent in {"driver_points_trend", "constructor_points_trend"}:
        return "The current F1 connector does not support historical points trend data yet. Only the latest standings snapshot is available."
    if task_spec.domain == "sports":
        return "The current system only supports weather, GitHub trending repositories, F1 lap data, mock flight pricing, and mock news summaries."
    if task_spec.domain == "event_ticket":
        return "Event ticket price tracking is not supported by the current connector set."
    if task_spec.domain == "unknown":
        return task_spec.unsupported_reason or "This request is outside the supported tracking scope."
    return task_spec.unsupported_reason or match_result.get("reason") or "This task is not supported by the current connector set."


def _build_rule_tracking_plan(
    task_spec: TaskSpec,
    match_result: dict[str, Any],
    proposal: CardProposal | None = None,
    clarification_questions: list[str] | None = None,
) -> TrackingPlan:
    status = "needs_clarification"
    is_page_monitor = task_spec.domain == "page_monitor"
    source_strategy = "page_monitor" if is_page_monitor else ("known_connector" if task_spec.domain != "unknown" else "unknown")
    unsupported_reason = None
    confirmation_text = proposal.visualization.confirmation_text if proposal else None

    if match_result["status"] == "matched":
        status = "ready_for_field_discovery" if is_page_monitor else "ready"
    elif match_result["status"] == "unsupported":
        status = "unsupported"
        unsupported_reason = task_spec.unsupported_reason or match_result.get("reason")

    if is_page_monitor and not confirmation_text:
        confirmation_text = "I will inspect the public page and let you choose the exact field before creating a card."

    return TrackingPlan(
        task_type="tracking",
        status=status,
        source_strategy=source_strategy,
        subject=task_spec.target_entity,
        source={
            "source_type": "web_page"
            if is_page_monitor
            else (
                get_connector(match_result.get("connector") or "")["source_type"]
                if match_result.get("connector") and get_connector(match_result.get("connector"))
                else None
            ),
            "connector": "page_monitor_connector" if is_page_monitor else match_result.get("connector"),
            "url": task_spec.extracted_slots.get("url") if is_page_monitor else None,
            "source_config": dict(task_spec.extracted_slots),
            "access_method": "http_fetch" if is_page_monitor else "unknown",
            "requires_login": False,
        },
        extraction={
            "target_metric": task_spec.metric_intent,
            "metric_type": _rule_metric_type(task_spec),
            "fields": sorted(task_spec.extracted_slots.keys()),
            "needs_field_discovery": bool(is_page_monitor and match_result["status"] != "unsupported"),
            "candidate_labels": list(task_spec.extracted_slots.get("candidate_labels", [])),
        },
        schedule={"cadence": "manual", "timezone": None},
        view={
            "preferred_view": proposal.visualization.chart_type if proposal else None,
            "expected_data_kind": proposal.visualization.expected_data_kind if proposal else None,
            "expected_view_type": proposal.visualization.expected_view_type if proposal else None,
        },
        safety={
            "allow_arbitrary_code": False,
            "allow_login_required_pages": False,
            "user_confirmation_required": True,
        },
        confidence=task_spec.confidence,
        clarification_questions=clarification_questions or [],
        unsupported_reason=unsupported_reason,
        confirmation_text=confirmation_text,
        metadata={"planner_source": "rule_fallback"},
    )


def _apply_resolver_updates(
    task_spec: TaskSpec,
    tracking_plan: TrackingPlan,
    resolver_result: dict[str, Any],
) -> tuple[TaskSpec, TrackingPlan]:
    updates = dict(resolver_result.get("updates") or {})
    task_spec_payload = task_spec.model_dump()
    tracking_plan_payload = tracking_plan.model_dump()

    extracted_updates = {key: value for key, value in updates.items() if key != "candidate_labels"}
    task_spec_payload["extracted_slots"] = {**task_spec_payload.get("extracted_slots", {}), **extracted_updates}

    if task_spec_payload.get("domain") == "github":
        task_spec_payload["filters"] = {
            **task_spec_payload.get("filters", {}),
            **{key: value for key, value in updates.items() if key in {"language", "days", "limit"}},
        }

    target_entity = _resolved_target_entity(task_spec_payload)
    if target_entity:
        task_spec_payload["target_entity"] = target_entity

    tracking_plan_payload.setdefault("source", {})
    tracking_plan_payload.setdefault("extraction", {})
    tracking_plan_payload.setdefault("metadata", {})
    tracking_plan_payload["metadata"]["resolver"] = {
        "status": resolver_result.get("status"),
        "entity_type": resolver_result.get("entity_type"),
        "source": resolver_result.get("source"),
        "warnings": resolver_result.get("warnings", []),
    }

    source_config = dict(tracking_plan_payload["source"].get("source_config") or {})
    source_config.update(task_spec_payload["extracted_slots"])
    tracking_plan_payload["source"]["source_config"] = source_config

    field_names = set(tracking_plan_payload["extraction"].get("fields") or [])
    field_names.update(extracted_updates.keys())
    tracking_plan_payload["extraction"]["fields"] = sorted(field_names)

    if "candidate_labels" in updates:
        tracking_plan_payload["extraction"]["candidate_labels"] = list(updates["candidate_labels"])

    if resolver_result["status"] in {"ambiguous", "unresolved"}:
        tracking_plan_payload["status"] = "needs_clarification"
        tracking_plan_payload["clarification_questions"] = resolver_result.get("clarification_questions", [])

    return TaskSpec.model_validate(task_spec_payload), TrackingPlan.model_validate(tracking_plan_payload)


def _resolved_target_entity(task_spec_payload: dict[str, Any]) -> str | None:
    extracted_slots = task_spec_payload.get("extracted_slots", {})
    domain = task_spec_payload.get("domain")
    if domain == "page_monitor" and extracted_slots.get("subject_label"):
        return str(extracted_slots["subject_label"])
    if domain == "weather" and extracted_slots.get("location_name"):
        return str(extracted_slots["location_name"])
    if domain == "f1" and extracted_slots.get("driver_name"):
        return str(extracted_slots["driver_name"])
    if domain == "f1" and extracted_slots.get("constructor"):
        return str(extracted_slots["constructor"])
    if domain == "flight_price":
        origin = extracted_slots.get("origin")
        destination = extracted_slots.get("destination")
        if origin and destination:
            return f"{origin}-{destination}"
    return task_spec_payload.get("target_entity")


def _with_status(tracking_plan: TrackingPlan, status: str) -> TrackingPlan:
    return tracking_plan.model_copy(update={"status": status})


def _with_clarification(tracking_plan: TrackingPlan, questions: list[str]) -> TrackingPlan:
    return tracking_plan.model_copy(update={"status": "needs_clarification", "clarification_questions": questions})


def _build_resolution_message(task_spec: TaskSpec, resolver_result: dict[str, Any]) -> str:
    if resolver_result["status"] == "ambiguous":
        return "I found multiple possible matches for this tracking target and need you to choose one."
    if task_spec.domain == "weather":
        return "I recognized a weather tracking task, but I still need a clearer place to resolve the location."
    if task_spec.domain == "f1":
        return "I recognized an F1 tracking task, but I still need a clearer driver reference."
    if task_spec.domain == "flight_price":
        return "I recognized a flight tracking task, but some route details are still missing."
    return "I need one more detail before this tracking plan can continue."


def _resolver_response_fields(resolver_result: dict[str, Any]) -> dict[str, Any]:
    return {
        "resolver_status": resolver_result.get("status"),
        "resolver_candidates": resolver_result.get("candidates", []),
        "resolver_warnings": resolver_result.get("warnings", []),
    }


def _rule_metric_type(task_spec: TaskSpec) -> str:
    if task_spec.domain == "github":
        return "ranking"
    if task_spec.domain == "f1" and task_spec.metric_intent in {"driver_points_trend", "constructor_points_trend"}:
        return "ranking"
    if task_spec.domain == "f1" and task_spec.metric_intent in {"driver_points", "driver_standings", "constructor_points", "constructor_standings", "race_results"}:
        return "ranking"
    if task_spec.metric_intent == "price":
        return "money"
    if task_spec.metric_intent == "ranking":
        return "ranking"
    if task_spec.metric_intent in {"status", "stock"}:
        return "status"
    return "number"


def _f1_trend_downgrade(task_spec: TaskSpec) -> dict[str, Any] | None:
    if task_spec.domain != "f1":
        return None
    if task_spec.metric_intent == "driver_points_trend":
        return {
            "message": "当前 F1 connector 可以获取最新车手积分排名，但还没有历史积分趋势数据。",
            "question": "当前 F1 connector 可以获取最新车手积分排名，但还没有历史积分时间序列。是否先创建当前积分排名卡片？",
            "downgrade_to": {
                "operation": "track_standing",
                "metric_intent": "driver_points",
                "preferred_view": "composite",
                "expected_data_kind": "ranking",
                "expected_view_type": "composite",
                "confirmation_text": "I will track the selected driver's current standings and season points using the F1 connector.",
            },
        }
    if task_spec.metric_intent == "constructor_points_trend":
        return {
            "message": "当前 F1 connector 可以获取最新车队积分排名，但还没有历史积分趋势数据。",
            "question": "当前 F1 connector 可以获取最新车队积分排名，但还没有历史积分时间序列。是否先创建当前积分排名卡片？",
            "downgrade_to": {
                "operation": "track_standing",
                "metric_intent": "constructor_points",
                "preferred_view": "composite",
                "expected_data_kind": "ranking",
                "expected_view_type": "composite",
                "confirmation_text": "I will track the selected constructor's current standings and season points using the F1 connector.",
            },
        }
    return None
