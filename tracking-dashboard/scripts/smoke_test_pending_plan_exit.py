from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_parser
import pending_plan_store as store
from main import app


def unsupported_f1_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "f1",
            "object_type": "f1_driver",
            "target_entity": "Leclerc",
            "operation": "track_standing",
            "metric_intent": "driver_points",
            "time_scope": "season",
            "filters": {},
            "required_slots": ["driver_number"],
            "extracted_slots": {"driver_name": "Charles Leclerc"},
            "confidence": 0.9,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "ready",
            "source_strategy": "known_connector",
            "subject": "Leclerc points",
            "source": {
                "source_type": "verified_connector",
                "connector": "f1_connector",
                "url": None,
                "source_config": {},
                "access_method": "unknown",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "driver_points",
                "metric_type": "number",
                "fields": ["driver_name"],
                "needs_field_discovery": False,
                "candidate_labels": [],
            },
            "schedule": {"cadence": "manual", "timezone": None},
            "view": {"preferred_view": "line_chart", "expected_data_kind": "ranking", "expected_view_type": "table"},
            "safety": {
                "allow_arbitrary_code": False,
                "allow_login_required_pages": False,
                "user_confirmation_required": True,
            },
            "confidence": 0.9,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Create an F1 points card.",
            "metadata": {},
        },
        "planner_notes": "unsupported metric",
        "confidence": 0.9,
    }


def ready_weather_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "weather",
            "object_type": "city_weather",
            "target_entity": "Shijiazhuang",
            "operation": "track_trend",
            "metric_intent": "temperature",
            "time_scope": "forecast",
            "filters": {},
            "required_slots": ["latitude", "longitude"],
            "extracted_slots": {
                "location_name": "Shijiazhuang",
                "latitude": 38.0428,
                "longitude": 114.5149,
            },
            "confidence": 0.85,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "ready",
            "source_strategy": "known_connector",
            "subject": "Shijiazhuang weather",
            "source": {
                "source_type": "verified_connector",
                "connector": "weather_connector",
                "url": None,
                "source_config": {},
                "access_method": "unknown",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "temperature",
                "metric_type": "number",
                "fields": ["location_name", "latitude", "longitude"],
                "needs_field_discovery": False,
                "candidate_labels": [],
            },
            "schedule": {"cadence": "manual", "timezone": None},
            "view": {
                "preferred_view": "line_chart",
                "expected_data_kind": "time_series",
                "expected_view_type": "line_chart",
            },
            "safety": {
                "allow_arbitrary_code": False,
                "allow_login_required_pages": False,
                "user_confirmation_required": True,
            },
            "confidence": 0.85,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Create a weather card.",
            "metadata": {},
        },
        "planner_notes": "ready weather",
        "confidence": 0.85,
    }


def pending_weather_plan(query: str) -> dict:
    payload = ready_weather_plan(query)
    payload["task_spec"]["extracted_slots"] = {"location_name": "Columbia"}
    payload["task_spec"]["target_entity"] = "Columbia"
    payload["tracking_plan"]["status"] = "needs_clarification"
    payload["tracking_plan"]["source"]["source_config"] = {}
    payload["tracking_plan"]["extraction"]["fields"] = ["location_name"]
    return payload


def fake_resolve_entities(task_spec: dict, tracking_plan: dict) -> dict:
    raw = task_spec.get("target_entity")
    if raw == "Columbia":
        return {
            "status": "ambiguous",
            "entity_type": "location",
            "raw_value": "Columbia",
            "selected": None,
            "candidates": [
                {
                    "id": "candidate_1",
                    "label": "Columbia, South Carolina",
                    "entity_type": "location",
                    "source": "geocoder",
                    "updates": {"location_name": "Columbia", "latitude": 34.0, "longitude": -81.03},
                }
            ],
            "updates": {},
            "missing_slots": [],
            "clarification_questions": ["Which Columbia do you mean?"],
            "warnings": [],
            "source": "geocoder",
        }
    return {
        "status": "resolved",
        "entity_type": "location",
        "raw_value": raw,
        "selected": {"location_name": raw},
        "candidates": [],
        "updates": task_spec.get("extracted_slots", {}),
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": [],
        "source": "mock",
    }


def main() -> None:
    original_enabled = llm_parser.is_deepseek_enabled
    original_planner = llm_parser.plan_with_deepseek
    original_resolver = llm_parser.resolve_entities

    client = TestClient(app)

    try:
        llm_parser.is_deepseek_enabled = lambda: True
        llm_parser.resolve_entities = fake_resolve_entities

        llm_parser.plan_with_deepseek = unsupported_f1_plan
        response = client.post("/api/parse-task", json={"user_query": "Track Leclerc season points"})
        body = response.json()
        assert body["status"] == "unsupported", body
        assert not body.get("pending_plan_id"), body

        llm_parser.plan_with_deepseek = ready_weather_plan
        response = client.post("/api/parse-task", json={"user_query": "Track Shijiazhuang weather"})
        body = response.json()
        assert body["status"] == "ready", body
        assert body["proposals"][0]["connector"] == "weather_connector", body

        llm_parser.plan_with_deepseek = pending_weather_plan
        response = client.post("/api/parse-task", json={"user_query": "Track Columbia weather"})
        body = response.json()
        assert body["status"] == "needs_clarification", body
        pending_plan_id = body["pending_plan_id"]
        assert store.get_pending_plan(pending_plan_id) is not None

        cancel_response = client.post("/api/cancel-pending-plan", json={"pending_plan_id": pending_plan_id})
        cancel_body = cancel_response.json()
        assert cancel_body["status"] == "cancelled", cancel_body
        assert store.get_pending_plan(pending_plan_id) is None

        response = client.post("/api/parse-task", json={"user_query": "Track Columbia weather again"})
        body = response.json()
        pending_plan_id = body["pending_plan_id"]
        assert store.get_pending_plan(pending_plan_id) is not None

        response = client.post(
            "/api/clarify-task",
            json={"pending_plan_id": pending_plan_id, "answer": "算了，不创建了"},
        )
        body = response.json()
        assert body["status"] == "cancelled", body
        assert store.get_pending_plan(pending_plan_id) is None
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
        llm_parser.plan_with_deepseek = original_planner
        llm_parser.resolve_entities = original_resolver

    print("Pending plan exit smoke tests passed.")


if __name__ == "__main__":
    main()
