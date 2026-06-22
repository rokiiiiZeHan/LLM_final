from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import task_validator
from schemas import CreateCardRequest, VisualizationConfig
from task_validator import validate_create_card


def _base_request(source_config: dict) -> CreateCardRequest:
    return CreateCardRequest(
        card_type="page_monitor",
        title="Page Monitor Validation",
        source_type="experimental_source",
        connector="page_monitor_connector",
        source_config=source_config,
        metrics=["web_field"],
        visualization=VisualizationConfig(chart_type="stat"),
        alert_rules=[],
    )


def main() -> None:
    original_validate_public_http_url = task_validator.validate_public_http_url

    try:
        task_validator.validate_public_http_url = lambda url: {"allowed": True, "normalized_url": url}

        missing_plan = validate_create_card(
            _base_request(
                {
                    "url": "https://www.nba.com/games",
                    "target_metric": "Games and Scores",
                    "metric_type": "number",
                    "selected_field": {"label": "homeTeam.score"},
                    "user_confirmation_completed": True,
                }
            )
        )
        assert not missing_plan.is_valid, missing_plan
        assert "Missing extraction_plan for page_monitor_connector" in missing_plan.errors, missing_plan

        missing_field = validate_create_card(
            _base_request(
                {
                    "url": "https://www.nba.com/games",
                    "target_metric": "Games and Scores",
                    "metric_type": "number",
                    "extraction_plan": {"metric_type": "number", "user_confirmation_completed": True},
                    "user_confirmation_completed": True,
                }
            )
        )
        assert not missing_field.is_valid, missing_field
        assert "Missing selected field for page_monitor_connector" in missing_field.errors, missing_field

        task_validator.validate_public_http_url = lambda url: {"allowed": False, "reason": "blocked_loopback_ip"}
        unsafe_url = validate_create_card(
            _base_request(
                {
                    "url": "http://127.0.0.1:8000",
                    "target_metric": "Games and Scores",
                    "metric_type": "number",
                    "selected_field": {"label": "homeTeam.score"},
                    "extraction_plan": {
                        "metric_type": "number",
                        "selected_field": {"label": "homeTeam.score"},
                        "user_confirmation_completed": True,
                    },
                    "user_confirmation_completed": True,
                }
            )
        )
        assert not unsafe_url.is_valid, unsafe_url
        assert "Unsafe URL for page_monitor_connector" in unsafe_url.errors, unsafe_url

        known_connector = validate_create_card(
            CreateCardRequest(
                card_type="f1_season_performance",
                title="Leclerc Points",
                source_type="verified_connector",
                connector="f1_connector",
                source_config={"driver_number": 16, "metric_intent": "driver_points"},
                metrics=["unknown_metric"],
                visualization=VisualizationConfig(chart_type="line"),
                alert_rules=[],
            )
        )
        assert not known_connector.is_valid, known_connector
        assert any("Unsupported metrics for f1_connector: unknown_metric." == error for error in known_connector.errors), known_connector
    finally:
        task_validator.validate_public_http_url = original_validate_public_http_url

    print("Page monitor create validation smoke tests passed.")


if __name__ == "__main__":
    main()
