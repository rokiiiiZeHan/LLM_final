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

from connectors.f1_connector import build_f1_data_spec
from connectors.flight_price_connector import build_flight_price_data_spec
from connectors.github_trending_connector import build_github_data_spec
from connectors.weather_connector import build_weather_data_spec
from view_planner import build_view_spec


def main() -> None:
    github_view = build_view_spec(
        build_github_data_spec(
            [
                {
                    "name": "openai/example",
                    "description": "Example repository",
                    "stars": 1234,
                    "language": "Python",
                    "url": "https://github.com/openai/example",
                    "created_at": "2026-06-01T00:00:00Z",
                }
            ]
        )
    )
    print("\n[github view_spec]")
    print(github_view)
    assert github_view["view_type"] == "composite"
    assert github_view["primary_chart"]["chart_type"] == "bar"
    assert github_view["primary_chart"]["y_key"] == "stars"
    assert set(["name", "description", "stars", "language", "url"]).issubset(set(github_view["table"]["columns"]))

    weather_view = build_view_spec(
        build_weather_data_spec(
            {
                "time": ["2026-06-01", "2026-06-02"],
                "temperature_2m_max": [31.2, 30.8],
                "temperature_2m_min": [25.4, 25.0],
                "precipitation_sum": [0.5, 12.1],
            }
        )
    )
    print("\n[weather view_spec]")
    print(weather_view)
    assert weather_view["view_type"] == "line_chart"
    assert weather_view["primary_chart"]["chart_type"] == "line"
    assert weather_view["primary_chart"]["x_key"] == "date"

    f1_view = build_view_spec(
        build_f1_data_spec(
            [
                {"lap_number": 11, "lap_duration": 88.2, "driver_number": 16, "session_key": "latest"},
                {"lap_number": 12, "lap_duration": 87.9, "driver_number": 16, "session_key": "latest"},
            ],
            driver_number=16,
            session_key="latest",
        )
    )
    print("\n[f1 view_spec]")
    print(f1_view)
    assert f1_view["primary_chart"]["chart_type"] == "line"

    flight_view = build_view_spec(
        build_flight_price_data_spec(
            [{"date": "2026-05-01", "price": 2580}, {"date": "2026-05-02", "price": 2520}],
            "CNY",
        )
    )
    print("\n[flight view_spec]")
    print(flight_view)
    assert flight_view["primary_chart"]["chart_type"] == "line"

    fallback_view = build_view_spec(
        {
            "data_kind": "unknown",
            "title": "Unknown",
            "description": "No obvious structure",
            "records": [{"foo": "bar", "baz": 1}],
            "fields": [
                {"key": "foo", "label": "Foo", "role": "text", "type": "string", "importance": 1, "sortable": False, "default_sort": None},
                {"key": "baz", "label": "Baz", "role": "identifier", "type": "number", "importance": 2, "sortable": True, "default_sort": None},
            ],
            "primary_entity_key": None,
            "primary_measure_key": None,
            "time_key": None,
            "link_key": None,
        }
    )
    print("\n[fallback view_spec]")
    print(fallback_view)
    assert fallback_view["view_type"] == "table"
    assert fallback_view["warnings"]

    print("\nAll view planner smoke tests passed.")


if __name__ == "__main__":
    main()
