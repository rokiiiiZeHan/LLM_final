from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tracking_plan_validator import validate_llm_planning_result


def valid_weather() -> dict:
    return {
        "task_spec": {
            "raw_query": "追踪石家庄天气",
            "domain": "weather",
            "object_type": "city_weather",
            "target_entity": "Shijiazhuang",
            "operation": "track_trend",
            "metric_intent": "weather_forecast",
            "time_scope": "current_and_forecast",
            "filters": {},
            "required_slots": ["latitude", "longitude"],
            "extracted_slots": {"location_name": "Shijiazhuang"},
            "confidence": 0.82,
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
                "access_method": "unknown",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "weather_forecast",
                "metric_type": "number",
                "fields": ["location_name"],
                "needs_field_discovery": False,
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
            "confidence": 0.82,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Create a weather tracking card.",
            "metadata": {},
        },
        "planner_notes": "",
        "confidence": 0.82,
    }


def valid_github() -> dict:
    result = valid_weather()
    result["task_spec"] = {
        "raw_query": "看最近一周 Python GitHub 热门项目",
        "domain": "github",
        "object_type": "repository",
        "target_entity": "Python",
        "operation": "top_n_ranking",
        "metric_intent": "stars",
        "time_scope": "7d",
        "filters": {},
        "required_slots": ["days"],
        "extracted_slots": {"language": "Python", "days": 7, "limit": 10},
        "confidence": 0.9,
        "unsupported_reason": None,
    }
    result["tracking_plan"]["source"]["connector"] = "github_trending_connector"
    result["tracking_plan"]["source"]["source_type"] = "verified_connector"
    result["tracking_plan"]["source_strategy"] = "known_connector"
    result["tracking_plan"]["view"]["preferred_view"] = "composite"
    result["tracking_plan"]["view"]["expected_data_kind"] = "ranking"
    result["tracking_plan"]["view"]["expected_view_type"] = "composite"
    result["tracking_plan"]["extraction"]["target_metric"] = "stars"
    result["tracking_plan"]["extraction"]["metric_type"] = "ranking"
    return result


def valid_page_monitor() -> dict:
    result = valid_weather()
    result["task_spec"] = {
        "raw_query": "追踪这个网页里的面包价格：https://example.com/bread",
        "domain": "shopping_price",
        "object_type": "commodity",
        "target_entity": "bread",
        "operation": "track_price",
        "metric_intent": "price",
        "time_scope": None,
        "filters": {},
        "required_slots": ["item_name"],
        "extracted_slots": {"item_name": "bread"},
        "confidence": 0.71,
        "unsupported_reason": None,
    }
    result["tracking_plan"]["status"] = "ready_for_field_discovery"
    result["tracking_plan"]["source_strategy"] = "page_monitor"
    result["tracking_plan"]["source"] = {
        "source_type": "web_page",
        "connector": None,
        "url": "https://example.com/bread",
        "access_method": "http_fetch",
        "requires_login": False,
    }
    result["tracking_plan"]["extraction"] = {
        "target_metric": "price",
        "metric_type": "money",
        "fields": [],
        "needs_field_discovery": True,
    }
    result["tracking_plan"]["view"] = {
        "preferred_view": "table",
        "expected_data_kind": "raw_page",
        "expected_view_type": "table",
    }
    return result


def main() -> None:
    weather = validate_llm_planning_result(valid_weather())
    assert weather["is_valid"] is True

    github = validate_llm_planning_result(valid_github())
    assert github["is_valid"] is True

    page_monitor = validate_llm_planning_result(valid_page_monitor())
    assert page_monitor["is_valid"] is True

    invented_connector = valid_github()
    invented_connector["tracking_plan"]["source"]["connector"] = "made_up_connector"
    assert validate_llm_planning_result(invented_connector)["is_valid"] is False

    arbitrary_code = valid_page_monitor()
    arbitrary_code["tracking_plan"]["safety"]["allow_arbitrary_code"] = True
    assert validate_llm_planning_result(arbitrary_code)["is_valid"] is False

    login_required = valid_page_monitor()
    login_required["tracking_plan"]["source"]["requires_login"] = True
    assert validate_llm_planning_result(login_required)["is_valid"] is False

    missing_task_spec = valid_weather()
    del missing_task_spec["task_spec"]
    assert validate_llm_planning_result(missing_task_spec)["is_valid"] is False

    print("Tracking plan validator smoke tests passed.")


if __name__ == "__main__":
    main()
