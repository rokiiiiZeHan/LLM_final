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


def main() -> None:
    github_spec = build_github_data_spec(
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
    print("\n[github data_spec]")
    print(github_spec)
    assert github_spec["data_kind"] == "ranking"
    assert next(field for field in github_spec["fields"] if field["key"] == "stars")["role"] == "measure"
    assert next(field for field in github_spec["fields"] if field["key"] == "url")["role"] == "url"

    weather_spec = build_weather_data_spec(
        {
            "time": ["2026-06-01", "2026-06-02"],
            "temperature_2m_max": [31.2, 30.8],
            "temperature_2m_min": [25.4, 25.0],
            "precipitation_sum": [0.5, 12.1],
        }
    )
    print("\n[weather data_spec]")
    print(weather_spec)
    assert weather_spec["data_kind"] == "time_series"
    assert weather_spec["time_key"] == "date"
    assert weather_spec["primary_measure_key"] == "temperature_2m_max"

    f1_spec = build_f1_data_spec(
        [
            {"lap_number": 11, "lap_duration": 88.2, "driver_number": 16, "session_key": "latest"},
            {"lap_number": 12, "lap_duration": 87.9, "driver_number": 16, "session_key": "latest"},
        ],
        driver_number=16,
        session_key="latest",
    )
    print("\n[f1 data_spec]")
    print(f1_spec)
    assert f1_spec["data_kind"] == "time_series"
    assert f1_spec["primary_measure_key"] == "lap_duration"

    flight_spec = build_flight_price_data_spec(
        [{"date": "2026-05-01", "price": 2580}, {"date": "2026-05-02", "price": 2520}],
        "CNY",
    )
    print("\n[flight data_spec]")
    print(flight_spec)
    assert flight_spec["data_kind"] == "price_history"
    assert flight_spec["primary_measure_key"] == "price"

    print("\nAll data_spec smoke tests passed.")


if __name__ == "__main__":
    main()
