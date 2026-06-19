# connectors/github_trending_connector.py

from datetime import datetime, timedelta, timezone
import requests

from data_spec import DataSpec, DataFieldSpec


def build_github_data_spec(repositories: list[dict]) -> dict:
    return DataSpec(
        data_kind="ranking",
        title="GitHub Trending Repositories",
        description="Recently created repositories ranked by star count.",
        records=repositories,
        fields=[
            DataFieldSpec(key="name", label="Repository", role="entity", type="string", importance=1, sortable=True),
            DataFieldSpec(
                key="stars",
                label="Stars",
                role="measure",
                type="number",
                importance=1,
                sortable=True,
                default_sort="desc",
            ),
            DataFieldSpec(key="description", label="Description", role="text", type="string", importance=2),
            DataFieldSpec(key="language", label="Language", role="category", type="string", importance=2, sortable=True),
            DataFieldSpec(key="url", label="URL", role="url", type="url", importance=2),
            DataFieldSpec(key="created_at", label="Created At", role="time", type="datetime", importance=3, sortable=True),
        ],
        primary_entity_key="name",
        primary_measure_key="stars",
        link_key="url",
    ).model_dump()


def fetch_weekly_starred_repos(source_config: dict) -> dict:
    language = source_config.get("language")
    days = int(source_config.get("days", 7))
    limit = int(source_config.get("limit", 10))

    since_date = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()

    query_parts = [f"created:>={since_date}"]
    if language:
        query_parts.append(f"language:{language}")

    query = " ".join(query_parts)

    url = "https://api.github.com/search/repositories"
    params = {
        "q": query,
        "sort": "stars",
        "order": "desc",
        "per_page": limit
    }

    headers = {
        "Accept": "application/vnd.github+json"
    }

    response = requests.get(url, params=params, headers=headers, timeout=10)
    response.raise_for_status()
    data = response.json()

    repos = data.get("items", [])

    repositories = [
        {
            "name": repo.get("full_name"),
            "description": repo.get("description"),
            "stars": repo.get("stargazers_count"),
            "language": repo.get("language"),
            "url": repo.get("html_url"),
            "created_at": repo.get("created_at")
        }
        for repo in repos
    ]

    return {
        "status": "success",
        "connector": "github_trending_connector",
        "card_type": "github_weekly_trending",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "latest_data": {
            "query": query,
            "total_count": data.get("total_count"),
            "repositories": repositories
        },
        "history_points": [
            {
                "label": repo.get("full_name"),
                "metric_name": "stars",
                "metric_value": repo.get("stargazers_count"),
                "raw_data": {
                    "url": repo.get("html_url"),
                    "language": repo.get("language")
                }
            }
            for repo in repos
        ],
        "sources": [
            {
                "title": "GitHub REST API",
                "url": "https://docs.github.com/rest"
            }
        ],
        "errors": [],
        "data_spec": build_github_data_spec(repositories),
    }
