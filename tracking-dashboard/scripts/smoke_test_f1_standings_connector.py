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
        {
            "metric_intent": "driver_points",
            "driver_name": "Charles Leclerc",
        },
    )
    assert result["status"] == "success", result
    assert result["data_spec"]["data_kind"] == "ranking", result
    records = result["data_spec"]["records"]
    assert records and any(record["driver_name"] == "Charles Leclerc" for record in records), result
    assert result["latest_data"]["current_points"] is not None, result
    assert result["latest_data"]["source_type"] in {"live", "demo_fallback"}, result
    if result["latest_data"]["source_type"] == "demo_fallback":
        assert result["warnings"], result
    print("F1 driver standings connector smoke tests passed.")


if __name__ == "__main__":
    main()
