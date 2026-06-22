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
    source_type = result["latest_data"].get("source_type")
    assert source_type in {"live", "demo_fallback"}, result
    if source_type == "demo_fallback":
        assert result["warnings"], result
    print("F1 live-or-fallback standings smoke test passed.")


if __name__ == "__main__":
    main()
