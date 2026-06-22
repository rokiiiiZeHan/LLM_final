from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from connectors.f1_connector import _build_lap_data_spec
from view_planner import build_view_spec


def main() -> None:
    spec = _build_lap_data_spec(
        [
            {"lap_number": 10, "lap_duration": 88.9, "driver_number": 16, "session_key": "latest"},
            {"lap_number": 11, "lap_duration": 88.2, "driver_number": 16, "session_key": "latest"},
        ],
        driver_number=16,
        session_key="latest",
    )
    assert spec.data_kind == "time_series", spec
    view = build_view_spec(spec)
    assert view["view_type"] == "line_chart", view
    print("F1 lap-duration still-time-series smoke test passed.")


if __name__ == "__main__":
    main()
