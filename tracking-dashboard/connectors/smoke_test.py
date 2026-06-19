from __future__ import annotations

import json
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from connectors.connector_runner import run_connector


TEST_CASES = [
    (
        "weather_connector",
        {
            "latitude": 1.3521,
            "longitude": 103.8198,
        },
    ),
    (
        "github_trending_connector",
        {
            "language": "python",
            "days": 7,
            "limit": 5,
        },
    ),
    (
        "f1_connector",
        {
            "driver_number": 16,
            "session_key": "latest",
        },
    ),
    (
        "flight_price_connector",
        {
            "origin": "HAK",
            "destination": "SJW",
            "departure_date": "2026-08-20",
            "provider": "amadeus",
            "provider_url": os.getenv("FLIGHT_PROVIDER_URL", ""),
        },
    ),
]


def main() -> None:
    for connector_name, source_config in TEST_CASES:
        print(f"\n=== {connector_name} ===")
        if connector_name == "flight_price_connector":
            if os.getenv("AMADEUS_CLIENT_ID") and os.getenv("AMADEUS_CLIENT_SECRET"):
                source_config["provider"] = "amadeus"
            elif source_config.get("provider_url"):
                source_config["provider"] = "public_page"
            else:
                print(json.dumps({"status": "skipped", "reason": "Set AMADEUS_CLIENT_ID/AMADEUS_CLIENT_SECRET or FLIGHT_PROVIDER_URL"}, ensure_ascii=False, indent=2))
                continue
        try:
            result = run_connector(connector_name, source_config=source_config)
            summary = {
                "status": result.get("status"),
                "latest_data_keys": list(result.get("latest_data", {}).keys()),
                "history_points_count": len(result.get("history_points", [])),
                "errors": result.get("errors", []),
            }
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        except Exception as exc:
            print(json.dumps({"status": "exception", "error": str(exc)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
