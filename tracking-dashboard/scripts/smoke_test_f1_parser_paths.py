from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from llm_parser import parse_task_with_retriever


def main() -> None:
    driver = parse_task_with_retriever("追踪 Leclerc 本赛季积分")
    assert driver.status == "ready", driver
    assert driver.proposals and driver.proposals[0].connector == "f1_connector", driver
    assert driver.proposals[0].metrics == ["driver_points"], driver

    constructor = parse_task_with_retriever("追踪法拉利车队积分")
    assert constructor.status == "ready", constructor
    assert constructor.proposals and constructor.proposals[0].metrics == ["constructor_points"], constructor

    race = parse_task_with_retriever("查看最近 F1 比赛结果")
    assert race.status == "ready", race
    assert race.proposals and race.proposals[0].metrics == ["race_results"], race

    print("F1 parser path smoke tests passed.")


if __name__ == "__main__":
    main()
