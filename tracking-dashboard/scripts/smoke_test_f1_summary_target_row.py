from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from connectors.connector_runner import run_connector


def main() -> None:
    result = run_connector(
        "f1_connector",
        "f1_driver_standings",
        {"metric_intent": "driver_points", "driver_name": "Charles Leclerc"},
    )
    assert result["status"] == "success", result
    latest = result["latest_data"]
    assert latest["driver_name"] == "Charles Leclerc", latest
    assert latest["team"] == "Ferrari", latest
    assert latest["points"] == latest["current_points"], latest

    summary_cards = result["view_spec"]["summary_cards"]
    summary = {item["key"]: item["value"] for item in summary_cards}
    assert summary.get("points") == latest["points"], summary_cards
    assert summary.get("team") == "Ferrari", summary_cards
    print("F1 summary target-row smoke test passed.")


if __name__ == "__main__":
    main()
