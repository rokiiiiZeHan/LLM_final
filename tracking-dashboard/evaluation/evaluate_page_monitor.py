from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_field_discovery import discover_fields_from_html


FIXTURES_DIR = ROOT / "evaluation" / "fixtures"
DEFAULT_OUTPUT_PATH = ROOT / "evaluation" / "results_page_monitor.json"
CASES = [
    {
        "id": "bread_price",
        "fixture": "bread_price.html",
        "target_metric": "price",
        "candidate_labels": ["price", "sale price", "cost"],
        "expected_metric_type": "money",
        "expected_value_fragment": "19.90",
        "expected_normalized_value": 19.9,
    },
    {
        "id": "stock_status",
        "fixture": "stock_status.html",
        "target_metric": "status",
        "candidate_labels": ["availability", "stock", "status"],
        "expected_metric_type": "status",
        "expected_value_fragment": "Sold",
    },
    {
        "id": "ranking_table",
        "fixture": "ranking_table.html",
        "target_metric": "ranking",
        "candidate_labels": ["rank", "position", "points"],
        "expected_metric_type": "ranking",
        "expected_value_fragment": "1",
        "expected_candidate_source": "html_table",
    },
    {
        "id": "embedded_score",
        "fixture": "embedded_score.html",
        "target_metric": "score",
        "candidate_labels": ["score", "points", "homeScore", "awayScore"],
        "expected_metric_type": "number",
        "expected_value_fragment": "102",
        "expected_candidate_source": "embedded_json",
    },
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate page monitor field discovery on local fixtures.")
    parser.add_argument("--fixtures-dir", default=str(FIXTURES_DIR))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_PATH))
    args = parser.parse_args()

    fixtures_dir = Path(args.fixtures_dir)
    results: list[dict[str, Any]] = []

    for case in CASES:
        html = (fixtures_dir / case["fixture"]).read_text(encoding="utf-8")
        discovery = discover_fields_from_html(
            html=html,
            target_metric=case["target_metric"],
            candidate_labels=case["candidate_labels"],
            url=f"fixture://{case['fixture']}",
        )
        candidates = discovery.get("field_candidates", [])
        top1 = candidates[0] if candidates else None
        errors = evaluate_fixture_case(case, candidates, top1)
        results.append(
            {
                "id": case["id"],
                "fixture": case["fixture"],
                "candidate_count": len(candidates),
                "top1": top1,
                "passed": not errors,
                "errors": errors,
            }
        )

    payload = {
        "summary": build_page_monitor_summary(results),
        "cases": results,
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))


def evaluate_fixture_case(case: dict[str, Any], candidates: list[dict[str, Any]], top1: dict[str, Any] | None) -> list[str]:
    errors: list[str] = []
    if not candidates:
        return ["no candidate found"]
    if top1 is None:
        return ["top1 missing"]

    if case["expected_value_fragment"] not in str(top1.get("value", "")):
        errors.append("top1 value fragment mismatch")
    if top1.get("metric_type") != case["expected_metric_type"]:
        errors.append("top1 metric_type mismatch")
    if case.get("expected_candidate_source") and top1.get("source") != case["expected_candidate_source"]:
        errors.append("top1 source mismatch")
    expected_normalized = case.get("expected_normalized_value")
    if expected_normalized is not None and top1.get("normalized_value") != expected_normalized:
        errors.append("normalized_value mismatch")
    return errors


def build_page_monitor_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(results)
    candidate_found = sum(1 for case in results if case["candidate_count"] > 0)
    top1_hits = sum(1 for case in results if not case["errors"])
    normalized_hits = sum(1 for case in results if not any("normalized_value" in error for error in case["errors"]))
    metric_hits = sum(1 for case in results if not any("metric_type" in error for error in case["errors"]))
    return {
        "total_cases": total,
        "candidate_found_rate": ratio(candidate_found, total),
        "top1_hit_rate": ratio(top1_hits, total),
        "normalized_value_accuracy": ratio(normalized_hits, total),
        "metric_type_accuracy": ratio(metric_hits, total),
        "failure_cases": [case["id"] for case in results if case["errors"]],
    }


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


if __name__ == "__main__":
    main()
