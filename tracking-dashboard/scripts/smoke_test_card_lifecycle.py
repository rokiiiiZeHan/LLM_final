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

    database.DB_PATH = Path(tempfile.mkdtemp()) / "card_lifecycle.sqlite3"
    database.init_db()

    main = importlib.import_module("main")
    main = importlib.reload(main)
    main.run_connector = fake_run_connector
    return main, database


def fake_run_connector(connector: str, card_type: str | None = None, source_config: dict | None = None) -> dict:
    source_config = source_config or {}
    language = source_config.get("language", "Python")
    records = [
        {
            "name": f"{language}-repo-{index}",
            "description": f"{language} repository {index}",
            "stars": 100 - index * 7,
            "language": language,
            "url": f"https://example.com/{language.lower()}-{index}",
            "created_at": f"2026-06-0{index + 1}T00:00:00+00:00",
        }
        for index in range(3)
    ]
    data_spec = {
        "data_kind": "ranking",
        "title": "GitHub Trending Repositories",
        "description": "Recently created repositories ranked by star count.",
        "records": records,
        "fields": [
            {"key": "name", "label": "Repository", "role": "entity", "type": "string"},
            {"key": "stars", "label": "Stars", "role": "measure", "type": "number"},
            {"key": "description", "label": "Description", "role": "text", "type": "string"},
            {"key": "language", "label": "Language", "role": "category", "type": "string"},
            {"key": "url", "label": "URL", "role": "url", "type": "url"},
            {"key": "created_at", "label": "Created At", "role": "time", "type": "datetime"},
        ],
        "primary_entity_key": "name",
        "primary_measure_key": "stars",
        "link_key": "url",
    }
    view_spec = {
        "view_type": "composite",
        "title": "GitHub Trending Repositories",
        "description": "Ranking view",
        "primary_chart": {
            "chart_type": "bar",
            "x_key": "name",
            "y_key": "stars",
            "title": "Stars by repository",
        },
        "table": {
            "columns": ["name", "stars", "language", "url"],
            "default_sort_key": "stars",
            "default_sort_order": "desc",
        },
        "list": None,
        "summary_cards": [{"key": "top_language", "label": "Language", "value": language}],
        "warnings": [],
    }
    return {
        "status": "success",
        "connector": connector,
        "card_type": card_type or "github_weekly_trending",
        "latest_data": {
            "total_count": len(records),
            "repositories": records,
        },
        "history_points": [
            {"label": item["name"], "metric_name": "stars", "metric_value": item["stars"], "raw_data": item}
            for item in records
        ],
        "sources": [{"title": "Fake GitHub source", "url": "https://example.com"}],
        "errors": [],
        "data_spec": data_spec,
        "view_spec": view_spec,
    }


def github_payload(language: str, title: str) -> dict:
    return {
        "card_type": "github_weekly_trending",
        "title": title,
        "source_type": "verified_connector",
        "connector": "github_trending_connector",
        "source_config": {
            "language": language,
            "days": 7,
            "limit": 5,
        },
        "metrics": ["stars", "language", "created_at"],
        "visualization": {
            "chart_type": "bar",
            "x_axis": "name",
            "y_axis": "stars",
        },
        "alert_rules": [],
        "schedule": "weekly",
    }


def main() -> None:
    main_module, database = build_main()

    before_count = len(main_module.get_cards())

    parsed_body = main_module.parse_task(
        main_module.ParseTaskRequest(user_query="Track weekly Python GitHub trending repositories")
    ).model_dump()
    print("\n[parse-task result]")
    print(parsed_body)
    assert parsed_body["proposals"]
    assert parsed_body["proposals"][0]["visualization"]["confirmation_text"]

    assert len(main_module.get_cards()) == before_count

    python_body = main_module.create_card(
        main_module.CreateCardRequest(**github_payload("Python", "Python weekly trending"))
    ).model_dump()
    python_card_id = python_body["card"]["card_id"]
    python_key = python_body["card"]["canonical_key"]
    print("\n[create python card]")
    print(python_body)

    update_python_body = main_module.patch_card(
        python_card_id,
        main_module.UpdateCardRequest(
            title="Python weekly trending updated",
            source_config={"language": "Rust", "days": 7, "limit": 5},
            schedule="daily",
        ),
    ).model_dump()
    print("\n[update python card to rust]")
    print(update_python_body)
    assert update_python_body["updated"] is True
    assert update_python_body["card"]["source_config"]["language"] == "Rust"
    assert update_python_body["card"]["schedule"] == "daily"
    assert update_python_body["card"]["canonical_key"] != python_key

    js_body = main_module.create_card(
        main_module.CreateCardRequest(**github_payload("JavaScript", "JavaScript weekly trending"))
    ).model_dump()
    print("\n[create javascript card]")
    print(js_body)

    duplicate_body = main_module.patch_card(
        python_card_id,
        main_module.UpdateCardRequest(
            source_config={"language": "JavaScript", "days": 7, "limit": 5},
        ),
    ).model_dump()
    print("\n[duplicate update attempt]")
    print(duplicate_body)
    assert duplicate_body["updated"] is False
    assert duplicate_body["duplicate"] is True
    assert duplicate_body["existing_card_id"] == js_body["card"]["card_id"]

    archived_body = main_module.delete_card(python_card_id).model_dump()
    print("\n[archive python card]")
    print(archived_body)
    assert archived_body["archived"] is True

    active_body = [card.model_dump() for card in main_module.get_cards()]
    print("\n[active cards after archive]")
    print(active_body)
    assert all(card["card_id"] != python_card_id for card in active_body)

    archived_list = [card.model_dump() for card in main_module.get_cards(include_archived=True)]
    print("\n[all cards including archived]")
    print(archived_list)
    archived_entry = next(card for card in archived_list if card["card_id"] == python_card_id)
    assert archived_entry["is_archived"] is True
    assert archived_entry["archived_at"] is not None

    db_card = database.get_card(python_card_id)
    assert db_card.is_archived is True

    print("\nCard lifecycle smoke test passed.")


if __name__ == "__main__":
    main()
