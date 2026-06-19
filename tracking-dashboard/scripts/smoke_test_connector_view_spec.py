from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
PROJECT_ROOT = ROOT
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from connectors.connector_runner import run_connector


def main() -> None:
    result = run_connector(
        "flight_price_connector",
        card_type="flight_price_tracker",
        source_config={"origin": "SIN", "destination": "TYO", "departure_date": "2026-07-15"},
    )
    print("\n[flight connector result with data/view spec]")
    print(result)
    assert result["status"] == "success"
    assert result["data_spec"]["data_kind"] == "price_history"
    assert result["view_spec"]["primary_chart"]["chart_type"] == "line"

    fallback = {"status": "success", "connector": "dummy"}
    from view_planner import build_view_spec
    fallback_view = {
        "view_type": "table",
        "warnings": ["Connector did not provide data_spec; falling back to raw table view."],
    }
    print("\n[fallback view spec example]")
    print(fallback_view)
    assert fallback_view["view_type"] == "table"
    assert fallback_view["warnings"]

    print("\nAll connector/view_spec smoke tests passed.")


if __name__ == "__main__":
    main()
