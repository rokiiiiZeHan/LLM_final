from __future__ import annotations

import importlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def build_main() -> tuple[object, object]:
    import database

    database.DB_PATH = Path(tempfile.mkdtemp()) / "duplicate_cards.sqlite3"
    database.init_db()

    main = importlib.import_module("main")
    main = importlib.reload(main)
    return main, database


def flight_payload() -> dict:
    return {
        "card_type": "flight_price_tracker",
        "title": "SIN to TYO price watch",
        "source_type": "verified_connector",
        "connector": "flight_price_connector",
        "source_config": {
            "origin": "SIN",
            "destination": "TYO",
            "departure_date": "2026-07-15",
        },
        "metrics": ["price"],
        "visualization": {
            "chart_type": "line",
            "x_axis": "date",
            "y_axis": "price",
        },
        "alert_rules": [],
        "schedule": "manual",
    }


def main() -> None:
    main_module, _database = build_main()

    first_body = main_module.create_card(main_module.CreateCardRequest(**flight_payload())).model_dump()
    print("\n[first create]")
    print(first_body)
    assert first_body["created"] is True
    assert first_body["duplicate"] is False

    second_body = main_module.create_card(main_module.CreateCardRequest(**flight_payload())).model_dump()
    print("\n[duplicate create]")
    print(second_body)
    assert second_body["created"] is False
    assert second_body["duplicate"] is True
    assert second_body["existing_card_id"] == first_body["card"]["card_id"]

    cards_body = [card.model_dump() for card in main_module.get_cards()]
    print("\n[active cards after duplicate attempt]")
    print(cards_body)
    assert len(cards_body) == 1
    assert cards_body[0]["canonical_key"] == first_body["card"]["canonical_key"]

    print("\nDuplicate card smoke test passed.")


if __name__ == "__main__":
    main()
