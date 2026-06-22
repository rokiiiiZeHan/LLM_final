from __future__ import annotations

import sys
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_parser
import main as main_module
from connectors import page_monitor_connector as page_monitor_connector_module
from main import app


HTML = """
<html>
  <body>
    <h1>Bread</h1>
    <div class="price">Price: CNY 19.90</div>
    <div>Stock: Available</div>
  </body>
</html>
"""

TEST_URL = f"https://example.com/bread?case={uuid4()}"


def page_monitor_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "shopping_price",
            "object_type": "commodity",
            "target_entity": "Bread",
            "operation": "track_price",
            "metric_intent": "price",
            "time_scope": None,
            "filters": {},
            "required_slots": [],
            "extracted_slots": {},
            "confidence": 0.8,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "ready",
            "source_strategy": "page_monitor",
            "subject": "Bread price",
            "source": {
                "source_type": "web_page",
                "connector": None,
                "url": TEST_URL,
                "source_config": {},
                "access_method": "http_fetch",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "price",
                "metric_type": "money",
                "fields": [],
                "needs_field_discovery": True,
                "candidate_labels": ["price", "售价"],
            },
            "schedule": {"cadence": "manual", "timezone": None},
            "view": {
                "preferred_view": "line_chart",
                "expected_data_kind": "price_history",
                "expected_view_type": "composite",
            },
            "safety": {
                "allow_arbitrary_code": False,
                "allow_login_required_pages": False,
                "user_confirmation_required": True,
            },
            "confidence": 0.8,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Prepare a page monitor plan.",
            "metadata": {},
        },
        "planner_notes": "page monitor",
        "confidence": 0.8,
    }


def fake_fetch_public_html(url: str, **kwargs) -> dict:
    return {
        "status": "success",
        "url": url,
        "final_url": url,
        "html": HTML,
        "text": "Bread\nPrice: CNY 19.90\nStock: Available",
        "error": None,
    }


def fake_resolve_entities(task_spec: dict, tracking_plan: dict) -> dict:
    return {
        "status": "resolved",
        "entity_type": "page_monitor",
        "raw_value": tracking_plan.get("source", {}).get("url"),
        "selected": {"url": tracking_plan.get("source", {}).get("url")},
        "candidates": [],
        "updates": {"candidate_labels": tracking_plan.get("extraction", {}).get("candidate_labels", [])},
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": [],
        "source": "mock",
    }


def main() -> None:
    original_enabled = llm_parser.is_deepseek_enabled
    original_planner = llm_parser.plan_with_deepseek
    original_resolver = llm_parser.resolve_entities
    original_main_fetch = main_module.fetch_public_html
    original_connector_fetch = page_monitor_connector_module.fetch_public_html

    client = TestClient(app)

    try:
        llm_parser.is_deepseek_enabled = lambda: True
        llm_parser.plan_with_deepseek = page_monitor_plan
        llm_parser.resolve_entities = fake_resolve_entities
        main_module.fetch_public_html = fake_fetch_public_html
        page_monitor_connector_module.fetch_public_html = fake_fetch_public_html

        response = client.post("/api/parse-task", json={"user_query": "Track the bread price on https://example.com/bread"})
        body = response.json()
        assert body["status"] == "ready_for_field_discovery", body
        pending_plan_id = body["pending_plan_id"]
        assert pending_plan_id, body

        response = client.post("/api/page-monitor/discover-fields", json={"pending_plan_id": pending_plan_id})
        body = response.json()
        assert body["status"] == "field_candidates", body
        assert body["field_candidates"], body
        field_id = body["field_candidates"][0]["id"]

        response = client.post(
            "/api/page-monitor/select-field",
            json={"pending_plan_id": pending_plan_id, "field_id": field_id},
        )
        body = response.json()
        assert body["status"] == "ready", body
        proposal = body["proposals"][0]
        assert proposal["connector"] == "page_monitor_connector", proposal
        assert proposal["required_fields"]["extraction_plan"]["field_label"], proposal

        response = client.post("/api/cards", json={
            "card_type": proposal["card_type"],
            "title": proposal["title"],
            "source_type": proposal["source_type"],
            "connector": proposal["connector"],
            "source_config": proposal["required_fields"],
            "metrics": proposal["metrics"],
            "visualization": proposal["visualization"],
            "alert_rules": [],
        })
        body = response.json()
        assert body["created"] is True, body
        card_id = body["card"]["card_id"]
        assert body["card"]["source_config"]["extraction_plan"]["field_label"], body

        response = client.post(f"/api/cards/{card_id}/refresh")
        body = response.json()
        latest_data = body["card"]["latest_data"]
        assert latest_data["display_value"], latest_data
        assert latest_data["_data_spec"]["data_kind"] == "price_history", latest_data
        assert latest_data["_view_spec"]["view_type"] == "composite", latest_data
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
        llm_parser.plan_with_deepseek = original_planner
        llm_parser.resolve_entities = original_resolver
        main_module.fetch_public_html = original_main_fetch
        page_monitor_connector_module.fetch_public_html = original_connector_fetch

    print("Page monitor flow smoke tests passed.")


if __name__ == "__main__":
    main()
