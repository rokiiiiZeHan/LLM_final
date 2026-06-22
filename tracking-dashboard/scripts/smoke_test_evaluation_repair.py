from __future__ import annotations

import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
PLANNER_OUTPUT = ROOT / "evaluation" / "results_planner_repair_smoke.json"
PAGE_MONITOR_OUTPUT = ROOT / "evaluation" / "results_page_monitor_repair_smoke.json"


def main() -> None:
    subprocess.run(
        [
            str(PYTHON),
            str(ROOT / "evaluation" / "evaluate_planner.py"),
            "--mode",
            "internal",
            "--output",
            str(PLANNER_OUTPUT),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [
            str(PYTHON),
            str(ROOT / "evaluation" / "evaluate_page_monitor.py"),
            "--output",
            str(PAGE_MONITOR_OUTPUT),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    planner_payload = json.loads(PLANNER_OUTPUT.read_text(encoding="utf-8"))
    page_monitor_payload = json.loads(PAGE_MONITOR_OUTPUT.read_text(encoding="utf-8"))

    assert planner_payload["summary"]["page_monitor_detection_accuracy"] > 0, planner_payload["summary"]
    assert planner_payload["summary"]["unsupported_detection_accuracy"] > 0.5, planner_payload["summary"]
    assert "planner_source_counts" in planner_payload["summary"], planner_payload["summary"]

    assert page_monitor_payload["summary"]["candidate_found_rate"] >= 0.75, page_monitor_payload["summary"]
    assert "ranking_table" not in page_monitor_payload["summary"]["failure_cases"], page_monitor_payload["summary"]
    print("Evaluation repair smoke tests passed.")


if __name__ == "__main__":
    main()
