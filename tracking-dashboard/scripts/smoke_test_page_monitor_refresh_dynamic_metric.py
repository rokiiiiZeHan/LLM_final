from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from connectors.connector_runner import run_connector
from connectors import page_monitor_connector as page_monitor_connector_module


HTML = """
<html>
  <body>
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


def fake_fetch_public_html(url: str, **kwargs) -> dict:
    return {
        "status": "success",
        "url": url,
        "final_url": url,
        "html": HTML,
        "text": "Lakers 108 Celtics 101 Final",
        "error": None,
    }


def main() -> None:
    original_fetch_public_html = page_monitor_connector_module.fetch_public_html

    try:
        page_monitor_connector_module.fetch_public_html = fake_fetch_public_html
        result = run_connector(
            "page_monitor_connector",
            "page_monitor",
            {
                "url": "https://www.nba.com/games",
                "target_metric": "Home Team Score",
                "metric_key": "hometeam_score",
                "metric_type": "number",
                "selected_field": {
                    "label": "homeTeam.score",
                    "value": "108",
                    "normalized_value": 108,
                    "metric_type": "number",
                    "context": "games[0].homeTeam.score",
                    "selector_hint": "script:__NEXT_DATA__",
                },
                "candidate_labels": ["score", "homeTeam.score", "awayTeam.score"],
                "extraction_plan": {
                    "url": "https://www.nba.com/games",
                    "target_metric": "Home Team Score",
                    "metric_key": "hometeam_score",
                    "metric_type": "number",
                    "field_label": "homeTeam.score",
                    "selector_hint": "script:__NEXT_DATA__",
                    "context_hint": "games[0].homeTeam.score",
                    "candidate_labels": ["score", "homeTeam.score", "awayTeam.score"],
                    "selected_field": {
                        "label": "homeTeam.score",
                        "value": "108",
                        "normalized_value": 108,
                        "metric_type": "number",
                    },
                    "user_confirmation_completed": True,
                },
            },
        )
        assert result["status"] == "success", result
        assert result["latest_data"]["metric_key"] == "hometeam_score", result
        assert result["data_spec"]["data_kind"] == "time_series", result
        assert result["view_spec"]["view_type"] == "line_chart", result
    finally:
        page_monitor_connector_module.fetch_public_html = original_fetch_public_html

    print("Page monitor refresh dynamic metric smoke tests passed.")


if __name__ == "__main__":
    main()
