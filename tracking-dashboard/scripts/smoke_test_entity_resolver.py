from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import entity_resolver as resolver


def assert_resolution_shape(payload: dict) -> None:
    required_keys = {
        "status",
        "entity_type",
        "raw_value",
        "selected",
        "candidates",
        "updates",
        "missing_slots",
        "clarification_questions",
        "warnings",
        "source",
    }
    missing = required_keys - set(payload.keys())
    assert not missing, f"Resolver payload missing keys: {sorted(missing)}"


def main() -> None:
    location = resolver.resolve_location("石家庄")
    assert_resolution_shape(location)
    assert location["status"] == "resolved"
    assert location["updates"]["location_name"] == "Shijiazhuang"
    assert "latitude" in location["updates"]
    assert "longitude" in location["updates"]

    helsinki = resolver.resolve_location("Helsinki")
    assert_resolution_shape(helsinki)
    assert helsinki["status"] == "resolved"

    original_geocoder = resolver._geocode_location
    try:
        resolver._geocode_location = lambda raw_value: {
            "status": "ambiguous",
            "entity_type": "location",
            "raw_value": raw_value,
            "selected": None,
            "candidates": [
                {"location_name": "Colombia", "country": "Colombia"},
                {"location_name": "Columbia, Missouri", "country": "United States"},
            ],
            "updates": {},
            "missing_slots": [],
            "clarification_questions": ["Did you mean Colombia or Columbia, Missouri?"],
            "warnings": [],
            "source": "geocoder",
        }
        ambiguous = resolver.resolve_location("Columbia")
    finally:
        resolver._geocode_location = original_geocoder

    assert_resolution_shape(ambiguous)
    assert ambiguous["status"] == "ambiguous"
    assert ambiguous["candidates"]
    assert ambiguous["clarification_questions"]

    driver = resolver.resolve_f1_driver("Leclerc")
    assert_resolution_shape(driver)
    assert driver["status"] == "resolved"
    assert driver["updates"]["driver_number"] == 16
    assert driver["source"] == "connector_entity_index"

    flight_place = resolver.resolve_flight_place("Singapore", context={"slot": "origin"})
    assert_resolution_shape(flight_place)
    assert flight_place["status"] == "resolved"
    assert flight_place["updates"]["origin"] == "SIN"

    github_filters = resolver.resolve_github_filters({"language": "python", "days": "week"})
    assert_resolution_shape(github_filters)
    assert github_filters["status"] == "resolved"
    assert github_filters["updates"]["language"] == "Python"
    assert github_filters["updates"]["days"] == 7
    assert github_filters["updates"]["limit"] == 10

    print("Entity resolver smoke tests passed.")


if __name__ == "__main__":
    main()
