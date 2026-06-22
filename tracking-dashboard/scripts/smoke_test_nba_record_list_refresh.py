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


def page_monitor_plan(query: str) -> dict:
    return {
        "task_spec": {
            "raw_query": query,
            "domain": "page_monitor",
            "object_type": "public_web_page",
            "target_entity": "NBA Games",
            "operation": "track_status",
            "metric_intent": "points",
            "time_scope": None,
            "filters": {},
            "required_slots": [],
            "extracted_slots": {"url": TEST_URL, "candidate_labels": ["games", "score", "homeTeam.score", "awayTeam.score"]},
            "confidence": 0.86,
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
                "target_metric": "points",
                "metric_type": "record_list",
                "fields": [],
                "needs_field_discovery": True,
                "candidate_labels": ["games", "score", "homeTeam.score", "awayTeam.score"],
            },
            "schedule": {"cadence": "manual", "timezone": None},
            "view": {
                "preferred_view": "table",
                "expected_data_kind": "table",
                "expected_view_type": "table",
            },
            "safety": {
                "allow_arbitrary_code": False,
                "allow_login_required_pages": False,
                "user_confirmation_required": True,
            },
            "confidence": 0.86,
            "clarification_questions": [],
            "unsupported_reason": None,
            "confirmation_text": "Prepare a page monitor plan for NBA daily game scores.",
            "metadata": {},
        },
        "planner_notes": "page monitor nba",
        "confidence": 0.86,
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


def blocked_fetch_public_html(url: str, **kwargs) -> dict:
    return {
        "status": "error",
        "url": url,
        "final_url": url,
        "error": "The remote site blocked this request or requires browser access.",
        "error_reason": "remote_blocked",
        "status_code": 403,
    }


def fake_scoreboard(*, allow_live_fetch=True, allow_fixture_fallback=True, **kwargs) -> dict:
    return {
        "ok": True,
        "source_type": "demo_fallback",
        "records": [
            {
                "game_id": "1",
                "game_date": "2026-06-22T19:30:00Z",
                "status": "Final",
                "home_team": "76ers",
                "away_team": "Knicks",
                "home_score": 114,
                "away_score": 144,
            }
        ],
        "warning": "Demo fallback NBA scoreboard data used because live fetch failed.",
        "error_reason": "live_json_failed",
        "source_url": "demo://nba_scoreboard",
    }


def main() -> None:
    original_enabled = llm_parser.is_deepseek_enabled
    original_planner = llm_parser.plan_with_deepseek
    original_resolver = llm_parser.resolve_entities
    original_main_fetch = main_module.fetch_public_html
    original_connector_fetch = page_monitor_connector_module.fetch_public_html
    original_validate_public_http_url = task_validator.validate_public_http_url
    import page_monitor_site_profiles as profiles

    original_profile_scoreboard = profiles.fetch_nba_scoreboard

    client = TestClient(app)
    try:
        llm_parser.is_deepseek_enabled = lambda: True
        llm_parser.plan_with_deepseek = page_monitor_plan
        llm_parser.resolve_entities = fake_resolve_entities
        main_module.fetch_public_html = blocked_fetch_public_html
        page_monitor_connector_module.fetch_public_html = blocked_fetch_public_html
        task_validator.validate_public_http_url = lambda url: {"allowed": True, "normalized_url": url}
        profiles.fetch_nba_scoreboard = fake_scoreboard

        response = client.post("/api/parse-task", json={"user_query": "追踪 https://www.nba.com/games 的比赛比分"})
        body = response.json()
        assert body["status"] == "ready_for_field_discovery", body

        response = client.post("/api/page-monitor/discover-fields", json={"pending_plan_id": body["pending_plan_id"]})
        body = response.json()
        assert body["status"] == "field_candidates", body
        assert body["field_candidates"][0]["label"] == "Daily game scores", body

        response = client.post(
            "/api/page-monitor/select-field",
            json={"pending_plan_id": body["pending_plan_id"], "field_id": body["field_candidates"][0]["id"]},
        )
        body = response.json()
        proposal = body["proposals"][0]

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
        response = client.post(f"/api/cards/{card_id}/refresh")
        body = response.json()
        latest = body["card"]["latest_data"]
        assert latest["records"], latest
        assert latest["source_type"] == "demo_fallback", latest
        assert latest["_view_spec"]["view_type"] == "table", latest
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
        llm_parser.plan_with_deepseek = original_planner
        llm_parser.resolve_entities = original_resolver
        main_module.fetch_public_html = original_main_fetch
        page_monitor_connector_module.fetch_public_html = original_connector_fetch
        task_validator.validate_public_http_url = original_validate_public_http_url
        profiles.fetch_nba_scoreboard = original_profile_scoreboard

    print("NBA record-list refresh smoke test passed.")


if __name__ == "__main__":
    main()
