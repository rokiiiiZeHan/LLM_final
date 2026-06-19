from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from connectors.connector_runner import run_connector


REQUIRED_KEYS = {
    "status",
    "connector",
    "card_type",
    "fetched_at",
    "latest_data",
    "history_points",
    "sources",
    "errors",
}

TEST_CASES = [
    ("weather_connector", "weather_forecast", {"latitude": 1.3521, "longitude": 103.8198, "location_name": "Singapore"}),
    ("github_trending_connector", "github_weekly_trending", {"language": "Python", "days": 7, "limit": 5}),
    ("f1_connector", "f1_lap_tracker", {"driver_number": 16, "session_key": "latest"}),
    ("flight_price_connector", "flight_price_tracker", {"origin": "SIN", "destination": "TYO", "departure_date": "2026-07-15"}),
]


def main() -> None:
    failures = []
    for connector, card_type, source_config in TEST_CASES:
        result = run_connector(connector, card_type, source_config)
        missing_keys = sorted(REQUIRED_KEYS - set(result.keys()))
        if missing_keys:
            failures.append({"connector": connector, "missing_keys": missing_keys})

        print(f"\n=== {connector} ===")
        print(
            json.dumps(
                {
                    "status": result.get("status"),
                    "card_type": result.get("card_type"),
                    "history_points_count": len(result.get("history_points", [])),
                    "errors": result.get("errors", []),
                },
                ensure_ascii=False,
                indent=2,
            )
        )

    if failures:
        raise AssertionError(json.dumps(failures, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
