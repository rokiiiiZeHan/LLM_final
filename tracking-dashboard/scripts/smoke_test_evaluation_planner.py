from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
OUTPUT = ROOT / "evaluation" / "results_planner_smoke.json"


def main() -> None:
    completed = subprocess.run(
        [
            str(PYTHON),
            str(ROOT / "evaluation" / "evaluate_planner.py"),
            "--mode",
            "internal",
            "--output",
            str(OUTPUT),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    payload = json.loads(OUTPUT.read_text(encoding="utf-8"))
    assert payload["summary"]["total"] > 0, payload
    assert "source_strategy_accuracy" in payload["summary"], payload
    assert isinstance(payload["cases"], list) and payload["cases"], payload
    print("Evaluation planner smoke tests passed.")


if __name__ == "__main__":
    main()
