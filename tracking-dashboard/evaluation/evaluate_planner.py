from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from llm_client import is_deepseek_enabled
from llm_parser import parse_task_with_retriever, parse_user_task


DEFAULT_GOLD_PATH = ROOT / "evaluation" / "gold_queries.json"
DEFAULT_OUTPUT_PATH = ROOT / "evaluation" / "results_planner.json"
METRIC_EQUIVALENCE = {
    "repository_popularity": {"repository_popularity", "stars", "star_count", "repo_stars"},
    "weather_forecast": {"weather_forecast", "temperature", "forecast", "weather"},
    "driver_points": {"driver_points", "season_points", "standings_points"},
    "constructor_points": {"constructor_points", "constructor_standings_points", "team_points"},
    "lap_duration": {"lap_duration", "lap_time", "recent_laps"},
    "price": {"price", "fare", "cost"},
    "stock": {"stock", "availability", "inventory", "status"},
    "status": {"status", "stock", "availability", "inventory"},
    "ranking": {"ranking", "rank", "position", "standing", "standings"},
    "points": {"points", "score"},
}
SOURCE_STRATEGY_ALIASES = {
    "known_connector": "known_connector",
    "connector": "known_connector",
    "page_monitor": "page_monitor",
    "web_page_monitor": "page_monitor",
    "unknown": "unknown",
    "none": "unknown",
}
CONNECTOR_ALIASES = {
    "github_trending_connector": "github_trending_connector",
    "weather_connector": "weather_connector",
    "f1_connector": "f1_connector",
    "flight_price_connector": "flight_price_connector",
    "page_monitor_connector": "page_monitor_connector",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate planner / parse-task outputs.")
    parser.add_argument("--mode", choices=["internal", "api"], default="internal")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--use-live-llm", action="store_true")
    parser.add_argument("--gold-path", default=str(DEFAULT_GOLD_PATH))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_PATH))
    args = parser.parse_args()

    _load_env_files()

    gold_cases = json.loads(Path(args.gold_path).read_text(encoding="utf-8"))
    live_llm_enabled = bool(args.use_live_llm and is_deepseek_enabled())
    live_llm_skipped = bool(args.use_live_llm and not live_llm_enabled)

    results: list[dict[str, Any]] = []
    for case in gold_cases:
        actual = run_case(case["query"], mode=args.mode, api_url=args.api_url, use_live_llm=live_llm_enabled)
        evaluation = evaluate_case(case["expected"], actual)
        results.append(
            {
                "id": case["id"],
                "query": case["query"],
                "expected": case["expected"],
                "actual": actual,
                "passed": not evaluation,
                "errors": evaluation,
            }
        )

    payload = {
        "summary": build_summary(results, live_llm_enabled=live_llm_enabled, live_llm_skipped=live_llm_skipped),
        "cases": results,
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))


def run_case(query: str, *, mode: str, api_url: str, use_live_llm: bool) -> dict[str, Any]:
    if mode == "api":
        response = requests.post(f"{api_url}/api/parse-task", json={"user_query": query}, timeout=15)
        response.raise_for_status()
        body = response.json()
    else:
        result = parse_user_task(query) if use_live_llm else parse_task_with_retriever(query)
        body = result.model_dump()

    tracking_plan = body.get("tracking_plan") or {}
    proposal_connector = body["proposals"][0]["connector"] if body.get("proposals") else None
    return {
        "status": body.get("status"),
        "domain": body.get("domain"),
        "source_strategy": tracking_plan.get("source_strategy"),
        "connector": proposal_connector or (tracking_plan.get("source") or {}).get("connector"),
        "metric_intent": (tracking_plan.get("extraction") or {}).get("target_metric"),
        "needs_clarification": bool(body.get("needs_clarification")),
        "unsupported": body.get("status") == "unsupported",
        "proposal_count": len(body.get("proposals") or []),
        "planner_source": body.get("planner_source"),
    }


def evaluate_case(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    expected_status = expected.get("expected_status")

    if expected_status == "ready_or_clarification":
        if actual["status"] not in {"ready", "needs_clarification"}:
            errors.append(f"status mismatch: expected ready_or_clarification, got {actual['status']}")
    elif expected_status == "clarification":
        if not actual["needs_clarification"]:
            errors.append("clarification expected but not triggered")
    elif expected_status == "unsupported":
        if not actual["unsupported"]:
            errors.append("unsupported expected but not detected")
    elif expected_status == "page_monitor":
        if normalize_source_strategy(actual["source_strategy"]) != "page_monitor":
            errors.append(f"page_monitor expected, got {actual['source_strategy']}")
        if actual["status"] not in {"needs_clarification", "ready_for_field_discovery", "page_monitor"}:
            errors.append(f"page_monitor status mismatch: got {actual['status']}")
    elif expected_status is not None and actual["status"] != expected_status:
        errors.append(f"status mismatch: expected {expected_status}, got {actual['status']}")

    if expected.get("expected_domain") is not None and expected["expected_domain"] != actual.get("domain"):
        errors.append(f"domain mismatch: expected {expected['expected_domain']}, got {actual.get('domain')}")

    expected_source_strategy = expected.get("expected_source_strategy")
    if expected_source_strategy is not None and not source_strategy_matches(expected_source_strategy, actual.get("source_strategy")):
        errors.append(f"source_strategy mismatch: expected {expected_source_strategy}, got {actual.get('source_strategy')}")

    expected_connector = expected.get("expected_connector")
    if expected_connector is not None and not connector_matches(expected_connector, actual.get("connector")):
        errors.append(f"connector mismatch: expected {expected_connector}, got {actual.get('connector')}")

    if expected.get("expected_metric_intent") is not None and not metric_matches(
        expected["expected_metric_intent"],
        actual.get("metric_intent"),
    ):
        errors.append(f"metric_intent mismatch: expected {expected['expected_metric_intent']}, got {actual.get('metric_intent')}")

    if expected.get("expected_metric_intent_any"):
        options = expected.get("expected_metric_intent_any") or []
        if not any(metric_matches(option, actual.get("metric_intent")) for option in options):
            errors.append(f"metric_intent mismatch: expected one of {options}, got {actual.get('metric_intent')}")

    if expected.get("expected_needs_clarification") is not None:
        if bool(expected["expected_needs_clarification"]) != actual["needs_clarification"]:
            errors.append("needs_clarification mismatch")
    if expected.get("expected_unsupported") is not None:
        if bool(expected["expected_unsupported"]) != actual["unsupported"]:
            errors.append("unsupported flag mismatch")
    return errors


def build_summary(results: list[dict[str, Any]], *, live_llm_enabled: bool, live_llm_skipped: bool) -> dict[str, Any]:
    total = len(results)
    valid_output_count = sum(1 for case in results if case["actual"].get("status"))
    source_strategy_hits = sum(1 for case in results if not has_error_prefix(case, "source_strategy"))
    connector_hits = sum(1 for case in results if not has_error_prefix(case, "connector"))
    domain_hits = sum(1 for case in results if not has_error_prefix(case, "domain"))
    metric_hits = sum(1 for case in results if not has_error_prefix(case, "metric_intent"))

    unsupported_cases = [case for case in results if case["expected"].get("expected_status") == "unsupported"]
    clarification_cases = [case for case in results if case["expected"].get("expected_status") in {"clarification", "ready_or_clarification"}]
    page_monitor_cases = [case for case in results if normalize_source_strategy(case["expected"].get("expected_source_strategy")) == "page_monitor"]
    known_connector_cases = [case for case in results if normalize_source_strategy(case["expected"].get("expected_source_strategy")) == "known_connector"]
    proposal_cases = [case for case in results if case["expected"].get("expected_status") not in {"unsupported", "clarification", "page_monitor"}]

    planner_source_counts = Counter((case["actual"].get("planner_source") or "unknown") for case in results)

    return {
        "total": total,
        "valid_output_count": valid_output_count,
        "source_strategy_accuracy": ratio(source_strategy_hits, total),
        "connector_accuracy": ratio(connector_hits, total),
        "domain_accuracy": ratio(domain_hits, total),
        "metric_intent_accuracy": ratio(metric_hits, total),
        "unsupported_detection_accuracy": ratio(sum(1 for case in unsupported_cases if not case["errors"]), len(unsupported_cases)),
        "clarification_detection_accuracy": ratio(sum(1 for case in clarification_cases if not case["errors"]), len(clarification_cases)),
        "page_monitor_detection_accuracy": ratio(sum(1 for case in page_monitor_cases if not case["errors"]), len(page_monitor_cases)),
        "known_connector_detection_accuracy": ratio(sum(1 for case in known_connector_cases if not case["errors"]), len(known_connector_cases)),
        "proposal_generation_accuracy": ratio(
            sum(1 for case in proposal_cases if case["actual"].get("proposal_count", 0) > 0 and not case["errors"]),
            len(proposal_cases),
        ),
        "failure_cases": [case["id"] for case in results if case["errors"]],
        "live_llm_enabled": live_llm_enabled,
        "live_llm_skipped": live_llm_skipped,
        "planner_source_counts": dict(planner_source_counts),
    }


def normalize_metric_intent(value: str | None) -> str | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    for canonical, aliases in METRIC_EQUIVALENCE.items():
        if lowered in aliases:
            return canonical
    return lowered


def metric_matches(expected: str | None, actual: str | None) -> bool:
    if expected is None:
        return actual is None
    return normalize_metric_intent(expected) == normalize_metric_intent(actual)


def normalize_connector(value: str | None) -> str | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    return CONNECTOR_ALIASES.get(lowered, lowered)


def connector_matches(expected: str | None, actual: str | None) -> bool:
    return normalize_connector(expected) == normalize_connector(actual)


def normalize_source_strategy(value: str | None) -> str | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    return SOURCE_STRATEGY_ALIASES.get(lowered, lowered)


def source_strategy_matches(expected: str | None, actual: str | None) -> bool:
    return normalize_source_strategy(expected) == normalize_source_strategy(actual)


def has_error_prefix(case: dict[str, Any], prefix: str) -> bool:
    return any(error.startswith(f"{prefix} mismatch") for error in case["errors"])


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def _load_env_files() -> None:
    load_dotenv(ROOT / ".env.local", override=False)
    load_dotenv(ROOT / ".env", override=False)


if __name__ == "__main__":
    main()
