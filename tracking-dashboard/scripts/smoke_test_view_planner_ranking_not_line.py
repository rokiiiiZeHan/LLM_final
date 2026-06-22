from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from data_spec import DataFieldSpec, DataSpec
from view_planner import build_view_spec


def main() -> None:
    spec = DataSpec(
        data_kind="ranking",
        title="Driver Points",
        records=[{"driver_name": "Charles Leclerc", "points": 75, "team": "Ferrari"}],
        fields=[
            DataFieldSpec(key="driver_name", label="Driver", role="entity", type="text", importance=1),
            DataFieldSpec(key="points", label="Points", role="measure", type="number", importance=1),
            DataFieldSpec(key="team", label="Team", role="category", type="text", importance=2),
        ],
        primary_entity_key="driver_name",
        primary_measure_key="points",
    )
    view = build_view_spec(spec)
    assert view["view_type"] != "line_chart", view
    print("View planner ranking-not-line smoke test passed.")


if __name__ == "__main__":
    main()
