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
import task_validator
from connectors import page_monitor_connector as page_monitor_connector_module
from main import app


TEST_URL = f"https://www.nba.com/games?case={uuid4()}"
HTML = """
<html>
  <body>
    <h1>NBA Games</h1>
    <script id="__NEXT_DATA__" type="application/json">
      {
        "props": {
          "pageProps": {
            "games": [
              {
                "homeTeam": {"name": "Lakers", "score": 108},
                "awayTeam": {"name": "Celtics", "score": 101},
                "statusText": "Final"
              }
            ]
          }
        }
      }
    </script>
  </body>
</html>
"""


def page_monitor_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "page_monitor",
            "object_type": "public_web_page",
            "target_entity": "NBA Games",
            "operation": "track_status",
            "metric_intent": "games and scores",
            "time_scope": None,
            "filters": {},
            "required_slots": [],
            "extracted_slots": {"url": TEST_URL},
            "confidence": 0.82,
            "unsupported_reason": None,
        },
        "tracking_plan": {
            "task_type": "tracking",
            "status": "ready_for_field_discovery",
            "source_strategy": "page_monitor",
            "subject": "NBA Games",
            "source": {
                "source_type": "web_page",
                "connector": None,
                "url": TEST_URL,
                "source_config": {"url": TEST_URL},
                "access_method": "http_fetch",
                "requires_login": False,
            },
            "extraction": {
                "target_metric": "games and scores",
                "metric_type": "number",
                "fields": [],
                "needs_field_discovery": True,
                "candidate_labels": ["games", "score", "homeTeam.score", "awayTeam.score"],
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
            "confidence": 0.82,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Prepare a page monitor plan for the selected NBA field.",
            "metadata": {},
        },
        "planner_notes": "page monitor nba",
        "confidence": 0.82,
    }


def fake_fetch_public_html(url: str, **kwargs) -> dict:
    return {
        "status": "success",
        "url": url,
        "final_url": url,
        "html": HTML,
        "text": "NBA Games Lakers 108 Celtics 101 Final",
        "error": None,
    }


def fake_resolve_entities(task_spec: dict, tracking_plan: dict) -> dict:
    return {
        "status": "resolved",
        "entity_type": "page_monitor",
        "raw_value": TEST_URL,
        "selected": {"url": TEST_URL},
        "candidates": [],
        "updates": {"url": TEST_URL, "candidate_labels": ["games", "score", "homeTeam.score", "awayTeam.score"]},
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
    original_validate_public_http_url = task_validator.validate_public_http_url

    client = TestClient(app)

    try:
        llm_parser.is_deepseek_enabled = lambda: True
        llm_parser.plan_with_deepseek = page_monitor_plan
        llm_parser.resolve_entities = fake_resolve_entities
        main_module.fetch_public_html = fake_fetch_public_html
        page_monitor_connector_module.fetch_public_html = fake_fetch_public_html
        task_validator.validate_public_http_url = lambda url: {"allowed": True, "normalized_url": url}

        response = client.post("/api/parse-task", json={"user_query": "追踪 https://www.nba.com/games 里的 games and scores"})
        body = response.json()
        assert body["status"] == "ready_for_field_discovery", body
        pending_plan_id = body["pending_plan_id"]
        assert pending_plan_id, body

        response = client.post("/api/page-monitor/discover-fields", json={"pending_plan_id": pending_plan_id})
        body = response.json()
        assert body["status"] == "field_candidates", body
        field_candidates = body["field_candidates"]
        assert field_candidates, body

        preferred = next(
            (
                candidate
                for candidate in field_candidates
                if candidate["label"] in {"homeTeam.score", "awayTeam.score", "games"}
            ),
            field_candidates[0],
        )

        response = client.post(
            "/api/page-monitor/select-field",
            json={"pending_plan_id": pending_plan_id, "field_id": preferred["id"]},
        )
        body = response.json()
        assert body["status"] == "ready", body
        proposal = body["proposals"][0]
        assert proposal["connector"] == "page_monitor_connector", proposal
        assert proposal["required_fields"]["metric_key"], proposal
        assert proposal["required_fields"]["selected_field"]["label"], proposal
        assert proposal["required_fields"]["extraction_plan"]["user_confirmation_completed"] is True, proposal

        response = client.post(
            "/api/cards",
            json={
                "card_type": proposal["card_type"],
                "title": proposal["title"],
                "source_type": proposal["source_type"],
                "connector": proposal["connector"],
                "source_config": proposal["required_fields"],
                "metrics": proposal["metrics"],
                "visualization": proposal["visualization"],
                "alert_rules": [],
            },
        )
        body = response.json()
        assert body["created"] is True, body
        card_id = body["card"]["card_id"]
        assert body["card"]["source_config"]["metric_key"], body

        response = client.post(f"/api/cards/{card_id}/refresh")
        body = response.json()
        latest_data = body["card"]["latest_data"]
        assert latest_data["metric_key"], latest_data
        assert latest_data["_data_spec"]["data_kind"] in {"time_series", "status", "ranking", "price_history"}, latest_data
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
        llm_parser.plan_with_deepseek = original_planner
        llm_parser.resolve_entities = original_resolver
        main_module.fetch_public_html = original_main_fetch
        page_monitor_connector_module.fetch_public_html = original_connector_fetch
        task_validator.validate_public_http_url = original_validate_public_http_url

    print("Page monitor NBA create flow smoke tests passed.")


if __name__ == "__main__":
    main()
