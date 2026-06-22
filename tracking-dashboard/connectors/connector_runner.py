from __future__ import annotations

import argparse
import json
from pathlib import Path

from view_planner import build_view_spec
from connectors.f1_connector import fetch_f1_laps
from connectors.flight_price_connector import fetch_flight_price
from connectors.github_trending_connector import fetch_weekly_starred_repos
from connectors.mock_fallback import connector_error_payload
from connectors.page_monitor_connector import run_page_monitor
from connectors.weather_connector import fetch_weather


REGISTRY_PATH = Path(__file__).resolve().parents[1] / "backend" / "connector_registry.json"


def _load_whitelist() -> dict:
    with REGISTRY_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def _allowed_connectors() -> set[str]:
    registry = _load_whitelist()
    return {item["name"] for item in registry["connectors"]}


def run_connector(connector: str, card_type: str | None = None, source_config: dict | None = None) -> dict:
    source_config = source_config or {}
    if connector not in _allowed_connectors():
        return connector_error_payload(connector, f"Connector is not whitelisted: {connector}", card_type or "")

    try:
        if connector == "weather_connector":
            result = fetch_weather(source_config)
        elif connector == "github_trending_connector":
            result = fetch_weekly_starred_repos(source_config)
        elif connector == "f1_connector":
            result = fetch_f1_laps(source_config)
        elif connector == "flight_price_connector":
            result = fetch_flight_price(source_config)
        elif connector == "page_monitor_connector":
            result = run_page_monitor(source_config)
        else:
            return connector_error_payload(connector, f"Unsupported connector: {connector}", card_type or "")
    except Exception as exc:
        return connector_error_payload(connector, str(exc), card_type or "")

    if "data_spec" in result:
        result["view_spec"] = build_view_spec(result["data_spec"])
    else:
        result["view_spec"] = {
            "view_type": "table",
            "title": None,
            "description": None,
            "primary_chart": None,
            "table": {"columns": [], "default_sort_key": None, "default_sort_order": "asc"},
            "list": None,
            "summary_cards": [],
            "warnings": ["Connector did not provide data_spec; falling back to raw table view."],
        }

    if card_type:
        result["card_type"] = card_type
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a whitelisted connector.")
    parser.add_argument("connector")
    parser.add_argument("--config", default="{}", help="JSON object string")
    args = parser.parse_args()

    result = run_connector(args.connector, source_config=json.loads(args.config))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
