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
        "f1_race_results",
        {
            "metric_intent": "race_results",
        },
    )
    assert result["status"] == "success", result
    assert result["data_spec"]["data_kind"] == "ranking", result
    records = result["data_spec"]["records"]
    assert records and records[0]["driver_name"], result
    assert records[0]["points"] >= 0, result
    print("F1 race results connector smoke tests passed.")


if __name__ == "__main__":
    main()
