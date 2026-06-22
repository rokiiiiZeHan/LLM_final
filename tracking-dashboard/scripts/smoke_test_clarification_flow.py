from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_parser
import pending_plan_store as store
from main import app


def page_monitor_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "shopping_price",
            "object_type": "commodity",
            "target_entity": "bread",
            "operation": "track_price",
            "metric_intent": "price",
            "time_scope": None,
            "filters": {},
            "required_slots": ["item_name"],
            "extracted_slots": {"item_name": "bread"},
            "confidence": 0.74,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "needs_clarification",
            "source_strategy": "page_monitor",
            "subject": "bread page price",
            "source": {
                "source_type": "web_page",
                "connector": None,
                "url": None,
                "source_config": {},
                "access_method": "http_fetch",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "price",
                "metric_type": "money",
                "fields": [],
                "needs_field_discovery": True,
                "candidate_labels": [],
            },
            "schedule": {"cadence": "manual", "timezone": None},
            "view": {
                "preferred_view": "table",
                "expected_data_kind": "raw_page",
                "expected_view_type": "table",
            },
            "safety": {
                "allow_arbitrary_code": False,
                "allow_login_required_pages": False,
                "user_confirmation_required": True,
            },
            "confidence": 0.74,
            "clarification_questions": ["Please provide the public page URL you want to monitor."],
            "unsupported_reason": None,
            "confirmation_text": "Prepare a page monitor plan.",
            "metadata": {},
        },
        "planner_notes": "page monitor missing URL",
        "confidence": 0.74,
    }


def weather_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "weather",
            "object_type": "city_weather",
            "target_entity": "Columbia",
            "operation": "track_trend",
            "metric_intent": "weather_forecast",
            "time_scope": "current_and_forecast",
            "filters": {},
            "required_slots": ["latitude", "longitude"],
            "extracted_slots": {"location_name": "Columbia"},
            "confidence": 0.81,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "needs_clarification",
            "source_strategy": "known_connector",
            "subject": "Columbia weather",
            "source": {
                "source_type": "verified_connector",
                "connector": "weather_connector",
                "url": None,
                "source_config": {},
                "access_method": "unknown",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "weather_forecast",
                "metric_type": "number",
                "fields": ["location_name"],
                "needs_field_discovery": False,
                "candidate_labels": [],
            },
            "schedule": {"cadence": "daily", "timezone": "Asia/Shanghai"},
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
            "confidence": 0.81,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Create a weather tracking card.",
            "metadata": {},
        },
        "planner_notes": "ambiguous location plan",
        "confidence": 0.81,
    }


def f1_points_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "f1",
            "object_type": "f1_driver",
            "target_entity": "Leclerc",
            "operation": "track_trend",
            "metric_intent": "driver_points_trend",
            "time_scope": "season",
            "filters": {},
            "required_slots": ["driver_number"],
            "extracted_slots": {"driver_name": "Leclerc"},
            "confidence": 0.85,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "ready",
            "source_strategy": "known_connector",
            "subject": "Leclerc season points",
            "source": {
                "source_type": "verified_connector",
                "connector": "f1_connector",
                "url": None,
                "source_config": {},
                "access_method": "unknown",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "driver_points_trend",
                "metric_type": "ranking",
                "fields": ["driver_name"],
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
            "confirmation_text": "Create an F1 tracking card.",
            "metadata": {},
        },
        "planner_notes": "f1 points trend downgrade plan",
        "confidence": 0.85,
    }


def fake_resolve_entities(task_spec: dict, tracking_plan: dict) -> dict:
    raw_value = task_spec.get("target_entity") or task_spec.get("extracted_slots", {}).get("location_name")
    if tracking_plan.get("source_strategy") == "page_monitor":
      return {
          "status": "unresolved" if not tracking_plan.get("source", {}).get("url") else "resolved",
          "entity_type": "page_monitor",
          "raw_value": raw_value,
          "selected": None,
          "candidates": [],
          "updates": {"candidate_labels": ["price", "价格"]},
          "missing_slots": ["url"] if not tracking_plan.get("source", {}).get("url") else [],
          "clarification_questions": ["Please provide the public page URL you want to monitor."]
          if not tracking_plan.get("source", {}).get("url")
          else [],
          "warnings": [],
          "source": "llm_output",
      }
    if raw_value == "Columbia":
        return {
            "status": "ambiguous",
            "entity_type": "location",
            "raw_value": raw_value,
            "selected": None,
            "candidates": [
                {
                    "id": "candidate_1",
                    "label": "Colombia",
                    "entity_type": "country",
                    "source": "geocoder",
                    "updates": {"location_name": "Colombia", "latitude": 4.57, "longitude": -74.29},
                },
                {
                    "id": "candidate_2",
                    "label": "Columbia, South Carolina",
                    "entity_type": "city",
                    "source": "geocoder",
                    "updates": {"location_name": "Columbia", "latitude": 34.0, "longitude": -81.03},
                },
            ],
            "updates": {},
            "missing_slots": [],
            "clarification_questions": ["Did you mean Colombia or Columbia, South Carolina?"],
            "warnings": [],
            "source": "geocoder",
        }
    if raw_value == "Colombia":
        return {
            "status": "resolved",
            "entity_type": "location",
            "raw_value": raw_value,
            "selected": {"location_name": "Colombia"},
            "candidates": [],
            "updates": {"location_name": "Colombia", "latitude": 4.57, "longitude": -74.29},
            "missing_slots": [],
            "clarification_questions": [],
            "warnings": [],
            "source": "geocoder",
        }
    return llm_parser.resolve_entities(task_spec, tracking_plan)


def main() -> None:
    original_is_enabled = llm_parser.is_deepseek_enabled
    original_plan_with_deepseek = llm_parser.plan_with_deepseek
    original_resolve_entities = llm_parser.resolve_entities

    client = TestClient(app)

    try:
        llm_parser.is_deepseek_enabled = lambda: True

        llm_parser.plan_with_deepseek = page_monitor_plan
        response = client.post("/api/parse-task", json={"user_query": "追踪面包价格"})
        body = response.json()
        assert body["status"] == "needs_clarification"
        assert body["pending_plan_id"]
        pending_plan_id = body["pending_plan_id"]

        response = client.post(
            "/api/clarify-task",
            json={"pending_plan_id": pending_plan_id, "answer": "https://example.com/bread"},
        )
        body = response.json()
        assert body["status"] == "ready_for_field_discovery"
        assert body["tracking_plan"]["source_strategy"] == "page_monitor"
        assert body["tracking_plan"]["source"]["url"] == "https://example.com/bread"
        assert body["tracking_plan"]["extraction"]["needs_field_discovery"] is True
        assert not body["proposals"]
        assert body["pending_plan_id"]

        llm_parser.plan_with_deepseek = weather_plan
        llm_parser.resolve_entities = fake_resolve_entities
        response = client.post("/api/parse-task", json={"user_query": "追踪哥伦比亚天气"})
        body = response.json()
        assert body["status"] == "needs_clarification"
        assert body["pending_plan_id"]
        assert body["resolver_candidates"]

        response = client.post(
            "/api/clarify-task",
            json={"pending_plan_id": body["pending_plan_id"], "selected_candidate_id": "candidate_1"},
        )
        body = response.json()
        assert body["status"] == "ready"
        assert body["proposals"]
        assert body["proposals"][0]["connector"] == "weather_connector"
        assert body["proposals"][0]["required_fields"]["latitude"] == 4.57

        llm_parser.plan_with_deepseek = f1_points_plan
        llm_parser.resolve_entities = original_resolve_entities
        response = client.post("/api/parse-task", json={"user_query": "追踪 Leclerc 积分变动情况"})
        body = response.json()
        assert body["status"] == "needs_clarification"
        assert not body["proposals"]
        assert body["clarification_questions"]

        response = client.post(
            "/api/clarify-task",
            json={"pending_plan_id": body["pending_plan_id"], "answer": "可以，先创建当前积分排名卡片"},
        )
        body = response.json()
        assert body["status"] == "ready"
        assert body["proposals"]
        assert body["proposals"][0]["visualization"]["expected_data_kind"] == "ranking"
        assert body["proposals"][0]["visualization"]["expected_view_type"] == "composite"

        expired_id = store.create_pending_plan({"raw_query": "expired"}, {"status": "needs_clarification"})
        store._PENDING_PLANS[expired_id]["expires_at"] = store._PENDING_PLANS[expired_id]["created_at"] - timedelta(seconds=1)
        response = client.post("/api/clarify-task", json={"pending_plan_id": expired_id, "answer": "anything"})
        body = response.json()
        assert body["status"] == "expired"
    finally:
        llm_parser.is_deepseek_enabled = original_is_enabled
        llm_parser.plan_with_deepseek = original_plan_with_deepseek
        llm_parser.resolve_entities = original_resolve_entities

    print("Clarification flow smoke tests passed.")


if __name__ == "__main__":
    main()
