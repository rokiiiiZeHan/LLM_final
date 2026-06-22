from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "evaluation"
MPL_CONFIG_DIR = EVAL_DIR / ".matplotlib"
MPL_CONFIG_DIR.mkdir(exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPL_CONFIG_DIR))

import matplotlib.pyplot as plt


def read_json(filename: str) -> dict[str, Any]:
    path = EVAL_DIR / filename
    if not path.exists():
        raise FileNotFoundError(
            f"Required evaluation file not found: {path}. "
            "Run the evaluation scripts and create the before/after result files first."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def collect_numeric_summary(section: str, summary: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key, value in summary.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            rows.append({"section": section, "metric": key, "value": value})
    return rows


def plot_planner_before_after() -> None:
    before = read_json("results_planner_before_parser_fix.json")["summary"]
    after = read_json("results_planner_after_parser_fix.json")["summary"]

    metrics = [
        "source_strategy_accuracy",
        "connector_accuracy",
        "domain_accuracy",
        "metric_intent_accuracy",
        "clarification_detection_accuracy",
        "proposal_generation_accuracy",
    ]
    labels = [
        "Source strategy",
        "Connector",
        "Domain",
        "Metric intent",
        "Clarification",
        "Proposal",
    ]
    before_values = [float(before.get(metric, 0.0)) for metric in metrics]
    after_values = [float(after.get(metric, 0.0)) for metric in metrics]

    x_positions = list(range(len(metrics)))
    width = 0.34

    plt.figure(figsize=(11, 5.8))
    plt.bar([x - width / 2 for x in x_positions], before_values, width, label="Before fix", color="#b8c9ff")
    plt.bar([x + width / 2 for x in x_positions], after_values, width, label="After fix", color="#5b7cff")

    for index, value in enumerate(before_values):
        plt.text(index - width / 2, value + 0.015, f"{value:.3f}", ha="center", va="bottom", fontsize=9)
    for index, value in enumerate(after_values):
        plt.text(index + width / 2, value + 0.015, f"{value:.3f}", ha="center", va="bottom", fontsize=9)

    plt.ylim(0, 1.08)
    plt.ylabel("Accuracy")
    plt.title("Planner Evaluation Before and After Parser Fixes")
    plt.xticks(x_positions, labels, rotation=20, ha="right")
    plt.grid(axis="y", alpha=0.18, linewidth=0.8)
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(EVAL_DIR / "planner_before_after.png", dpi=220)
    plt.close()


def plot_page_monitor_metrics() -> None:
    summary = read_json("results_page_monitor_final.json")["summary"]

    metrics = [
        "candidate_found_rate",
        "top1_hit_rate",
        "normalized_value_accuracy",
        "metric_type_accuracy",
    ]
    labels = [
        "Candidate found",
        "Top-1 hit",
        "Normalized value",
        "Metric type",
    ]
    values = [float(summary.get(metric, 0.0)) for metric in metrics]

    plt.figure(figsize=(9.2, 5.4))
    colors = ["#7fc8f8", "#90e0ef", "#ffd6a5", "#ffadad"]
    plt.bar(labels, values, color=colors, edgecolor="#ffffff", linewidth=0.8)

    for index, value in enumerate(values):
        plt.text(index, value + 0.015, f"{value:.3f}", ha="center", va="bottom", fontsize=9)

    plt.ylim(0, 1.08)
    plt.ylabel("Score")
    plt.title("Page Monitor Field Discovery Evaluation")
    plt.xticks(rotation=18, ha="right")
    plt.grid(axis="y", alpha=0.18, linewidth=0.8)
    plt.tight_layout()
    plt.savefig(EVAL_DIR / "page_monitor_metrics.png", dpi=220)
    plt.close()


def export_summary_csv() -> None:
    before_summary = read_json("results_planner_before_parser_fix.json")["summary"]
    after_summary = read_json("results_planner_after_parser_fix.json")["summary"]
    page_summary = read_json("results_page_monitor_final.json")["summary"]

    rows: list[dict[str, Any]] = []
    rows.extend(collect_numeric_summary("planner_before", before_summary))
    rows.extend(collect_numeric_summary("planner_after", after_summary))
    rows.extend(collect_numeric_summary("page_monitor", page_summary))

    output_path = EVAL_DIR / "evaluation_summary.csv"
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["section", "metric", "value"])
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    plot_planner_before_after()
    plot_page_monitor_metrics()
    export_summary_csv()
    print("Generated:")
    print(f"- {EVAL_DIR / 'planner_before_after.png'}")
    print(f"- {EVAL_DIR / 'page_monitor_metrics.png'}")
    print(f"- {EVAL_DIR / 'evaluation_summary.csv'}")


if __name__ == "__main__":
    main()
