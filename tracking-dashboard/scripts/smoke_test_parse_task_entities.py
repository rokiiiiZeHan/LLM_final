from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_parser


def fake_weather_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "weather",
            "object_type": "city_weather",
            "target_entity": "石家庄",
            "operation": "track_trend",
            "metric_intent": "weather_forecast",
            "time_scope": "current_and_forecast",
            "filters": {},
            "required_slots": ["latitude", "longitude"],
            "extracted_slots": {"location_name": "石家庄"},
            "confidence": 0.84,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "needs_clarification",
            "source_strategy": "known_connector",
            "subject": "石家庄 weather",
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
            "confidence": 0.84,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Create a weather tracking card.",
            "metadata": {},
        },
        "planner_notes": "fake weather plan",
        "confidence": 0.84,
    }


def fake_f1_lap_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "f1",
            "object_type": "f1_driver",
            "target_entity": "Leclerc",
            "operation": "track_performance",
            "metric_intent": "lap_duration",
            "time_scope": "recent",
            "filters": {},
            "required_slots": ["driver_number"],
            "extracted_slots": {"driver_name": "Leclerc", "session_key": "latest"},
            "confidence": 0.87,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "ready",
            "source_strategy": "known_connector",
            "subject": "Leclerc recent laps",
            "source": {
                "source_type": "verified_connector",
                "connector": "f1_connector",
                "url": None,
                "source_config": {},
                "access_method": "unknown",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "lap_duration",
                "metric_type": "number",
                "fields": ["driver_name", "session_key"],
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
            "confidence": 0.87,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Create an F1 lap tracking card.",
            "metadata": {},
        },
        "planner_notes": "fake f1 lap plan",
        "confidence": 0.87,
    }


def fake_f1_points_plan(query: str) -> dict:
    result = fake_f1_lap_plan(query)
    result["task_spec"]["operation"] = "track_standing"
    result["task_spec"]["metric_intent"] = "driver_points"
    result["tracking_plan"]["extraction"]["target_metric"] = "driver_points"
    result["tracking_plan"]["subject"] = "Leclerc season points"
    return result


def fake_page_monitor_plan(query: str, url: str | None) -> dict:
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
            "status": "ready_for_field_discovery" if url else "needs_clarification",
            "source_strategy": "page_monitor",
            "subject": "bread page price",
            "source": {
                "source_type": "web_page",
                "connector": None,
                "url": url,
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
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Prepare a page monitor plan.",
            "metadata": {},
        },
        "planner_notes": "fake page monitor plan",
        "confidence": 0.74,
    }


def main() -> None:
    original_is_enabled = llm_parser.is_deepseek_enabled
    original_plan_with_deepseek = llm_parser.plan_with_deepseek

    try:
        llm_parser.is_deepseek_enabled = lambda: True

        llm_parser.plan_with_deepseek = fake_weather_plan
        weather = llm_parser.parse_user_task("追踪石家庄天气").model_dump()
        assert weather["planner_source"] == "deepseek"
        assert weather["resolver_status"] == "resolved"
        assert weather["proposals"][0]["connector"] == "weather_connector"
        assert "latitude" in weather["proposals"][0]["required_fields"]
        assert weather["tracking_plan"]["source"]["source_config"]["location_name"] == "Shijiazhuang"

        llm_parser.plan_with_deepseek = fake_f1_lap_plan
        f1_lap = llm_parser.parse_user_task("追踪 Leclerc 最近的圈速").model_dump()
        assert f1_lap["resolver_status"] == "resolved"
        assert f1_lap["proposals"][0]["connector"] == "f1_connector"
        assert f1_lap["proposals"][0]["required_fields"]["driver_number"] == 16

        llm_parser.plan_with_deepseek = fake_f1_points_plan
        f1_points = llm_parser.parse_user_task("追踪 Leclerc 本赛季积分").model_dump()
        assert f1_points["resolver_status"] == "resolved"
        assert not f1_points["proposals"]
        assert f1_points["unsupported_reason"]

        llm_parser.plan_with_deepseek = lambda query: fake_page_monitor_plan(query, "https://example.com/bread")
        page_monitor = llm_parser.parse_user_task("追踪这个网页里的面包价格：https://example.com/bread").model_dump()
        assert page_monitor["tracking_plan"]["source_strategy"] == "page_monitor"
        assert page_monitor["tracking_plan"]["source"]["url"] == "https://example.com/bread"
        assert page_monitor["tracking_plan"]["extraction"]["needs_field_discovery"] is True
        assert page_monitor["tracking_plan"]["extraction"]["candidate_labels"]
        assert not page_monitor["proposals"]

        llm_parser.plan_with_deepseek = lambda query: fake_page_monitor_plan(query, None)
        page_monitor_missing_url = llm_parser.parse_user_task("追踪面包价格").model_dump()
        assert page_monitor_missing_url["tracking_plan"]["source_strategy"] == "page_monitor"
        assert page_monitor_missing_url["needs_clarification"] is True
        assert page_monitor_missing_url["clarification_questions"]
        assert not page_monitor_missing_url["proposals"]
    finally:
        llm_parser.is_deepseek_enabled = original_is_enabled
        llm_parser.plan_with_deepseek = original_plan_with_deepseek

    print("Parse-task entity integration smoke tests passed.")


if __name__ == "__main__":
    main()
