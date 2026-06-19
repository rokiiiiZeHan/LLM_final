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


def build_main() -> object:
    import database

    database.DB_PATH = Path(tempfile.mkdtemp()) / "view_payload.sqlite3"
    database.init_db()

    main = importlib.import_module("main")
    main = importlib.reload(main)
    main.run_connector = fake_run_connector
    return main


def fake_run_connector(connector: str, card_type: str | None = None, source_config: dict | None = None) -> dict:
    language = (source_config or {}).get("language", "Python")
    records = [
        {
            "name": f"{language}-repo-{index}",
            "description": f"{language} repository {index}",
            "stars": 120 - index * 9,
            "language": language,
            "url": f"https://example.com/{language.lower()}-{index}",
            "created_at": f"2026-06-0{index + 1}T00:00:00+00:00",
        }
        for index in range(4)
    ]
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
        "data_spec": {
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
        },
        "view_spec": {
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
            "summary_cards": [{"key": "repo_count", "label": "Repos", "value": len(records)}],
            "warnings": [],
        },
    }


def github_payload() -> dict:
    return {
        "card_type": "github_weekly_trending",
        "title": "Python weekly trending",
        "source_type": "verified_connector",
        "connector": "github_trending_connector",
        "source_config": {"language": "Python", "days": 7, "limit": 5},
        "metrics": ["stars", "language", "created_at"],
        "visualization": {"chart_type": "bar", "x_axis": "name", "y_axis": "stars"},
        "alert_rules": [],
        "schedule": "weekly",
    }


def main() -> None:
    main_module = build_main()

    created_body = main_module.create_card(main_module.CreateCardRequest(**github_payload())).model_dump()
    card_id = created_body["card"]["card_id"]
    print("\n[created github card]")
    print(created_body)

    latest_data = created_body["card"]["latest_data"]
    assert latest_data["_data_spec"]["data_kind"] == "ranking"
    assert latest_data["_view_spec"]["view_type"] != "line_chart"
    assert latest_data["_view_spec"]["primary_chart"]["chart_type"] == "bar"
    assert latest_data["_data_spec"]["records"][0]["url"].startswith("https://")

    refreshed_body = main_module.refresh_card(card_id).model_dump()
    print("\n[refreshed github card]")
    print(refreshed_body)

    refreshed_data = refreshed_body["card"]["latest_data"]
    assert refreshed_data["_data_spec"]["data_kind"] == "ranking"
    assert refreshed_data["_view_spec"]["view_type"] == "composite"
    assert refreshed_data["_data_spec"]["records"][0]["url"].startswith("https://")

    print("\nView payload smoke test passed.")


if __name__ == "__main__":
    main()
