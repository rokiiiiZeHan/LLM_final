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


def main() -> None:
    original_validate_public_http_url = task_validator.validate_public_http_url

    try:
        task_validator.validate_public_http_url = lambda url: {"allowed": True, "normalized_url": url}

        request = CreateCardRequest(
            card_type="page_monitor",
            title="NBA Games and Scores",
            source_type="experimental_source",
            connector="page_monitor_connector",
            source_config={
                "url": "https://www.nba.com/games",
                "target_metric": "Games and Scores",
                "metric_key": "games_and_scores",
                "metric_type": "number",
                "selected_field": {
                    "label": "homeTeam.score",
                    "value": "108",
                    "normalized_value": 108,
                    "metric_type": "number",
                    "context": "games[0].homeTeam.score",
                    "selector_hint": "script:__NEXT_DATA__",
                },
                "extraction_plan": {
                    "url": "https://www.nba.com/games",
                    "target_metric": "Games and Scores",
                    "metric_key": "games_and_scores",
                    "metric_type": "number",
                    "field_label": "homeTeam.score",
                    "selector_hint": "script:__NEXT_DATA__",
                    "context_hint": "games[0].homeTeam.score",
                    "candidate_labels": ["games", "score", "homeTeam.score"],
                    "selected_field": {
                        "label": "homeTeam.score",
                        "value": "108",
                        "normalized_value": 108,
                        "metric_type": "number",
                    },
                    "user_confirmation_completed": True,
                },
                "user_confirmation_completed": True,
            },
            metrics=["games_and_scores"],
            visualization=VisualizationConfig(chart_type="line"),
            alert_rules=[],
        )

        validation = validate_create_card(request)
        assert validation.is_valid, validation
        assert not any("Unsupported metrics for page_monitor_connector" in error for error in validation.errors), validation
    finally:
        task_validator.validate_public_http_url = original_validate_public_http_url

    print("Page monitor dynamic metric validation smoke test passed.")


if __name__ == "__main__":
    main()
