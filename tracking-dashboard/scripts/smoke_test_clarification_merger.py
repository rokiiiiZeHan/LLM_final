from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from clarification_merger import merge_clarification_answer


def main() -> None:
    weather_task_spec = {
        "raw_query": "追踪哥伦比亚天气",
        "domain": "weather",
        "target_entity": "Columbia",
        "extracted_slots": {"location_name": "Columbia"},
    }
    weather_tracking_plan = {
        "source_strategy": "known_connector",
        "source": {"source_config": {}},
        "extraction": {},
    }
    candidate_context = {
        "candidates": [
            {
                "id": "candidate_1",
                "label": "Colombia",
                "source": "geocoder",
                "updates": {"location_name": "Colombia", "latitude": 4.57, "longitude": -74.29},
            }
        ]
    }
    merged_task_spec, merged_tracking_plan, merge_context = merge_clarification_answer(
        weather_task_spec,
        weather_tracking_plan,
        answer=None,
        selected_candidate_id="candidate_1",
        context=candidate_context,
    )
    assert merged_task_spec["target_entity"] == "Colombia"
    assert merged_task_spec["extracted_slots"]["latitude"] == 4.57
    assert merged_tracking_plan["source"]["source_config"]["longitude"] == -74.29
    assert merge_context["resolution_source"] == "user_selected_candidate"

    page_monitor_task_spec = {
        "raw_query": "追踪面包价格",
        "domain": "shopping_price",
        "extracted_slots": {"item_name": "bread"},
    }
    page_monitor_tracking_plan = {
        "source_strategy": "page_monitor",
        "source": {"url": None, "source_config": {}},
        "extraction": {"needs_field_discovery": False},
    }
    merged_task_spec, merged_tracking_plan, _ = merge_clarification_answer(
        page_monitor_task_spec,
        page_monitor_tracking_plan,
        answer="https://example.com/bread",
        selected_candidate_id=None,
        context={"missing_slots": ["url"]},
    )
    assert merged_tracking_plan["source"]["url"] == "https://example.com/bread"
    assert merged_tracking_plan["source"]["source_type"] == "web_page"
    assert merged_tracking_plan["extraction"]["needs_field_discovery"] is True

    flight_task_spec = {
        "raw_query": "追踪海南到石家庄机票",
        "domain": "flight_price",
        "extracted_slots": {"origin": "HAK", "destination": "SJW"},
    }
    flight_tracking_plan = {"source_strategy": "known_connector", "source": {"source_config": {}}}
    merged_task_spec, _, _ = merge_clarification_answer(
        flight_task_spec,
        flight_tracking_plan,
        answer="2026-08-20",
        selected_candidate_id=None,
        context={"missing_slots": ["departure_date"]},
    )
    assert merged_task_spec["extracted_slots"]["departure_date"] == "2026-08-20"

    print("Clarification merger smoke tests passed.")


if __name__ == "__main__":
    main()
