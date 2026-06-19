from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def main() -> None:
    previous_key = os.environ.get("DEEPSEEK_API_KEY")
    previous_model = os.environ.get("DEEPSEEK_MODEL")

    try:
        os.environ["DEEPSEEK_API_KEY"] = ""
        os.environ["DEEPSEEK_MODEL"] = "deepseek-chat"

        llm_client = importlib.import_module("llm_client")
        importlib.reload(llm_client)
        llm_parser = importlib.import_module("llm_parser")
        llm_parser = importlib.reload(llm_parser)

        response = llm_parser.parse_user_task("看最近一周 Python GitHub 热门项目")
        payload = response.model_dump()
        print(payload)
        assert payload["planner_source"] == "rule_fallback"
        assert payload["llm_validation_status"] == "skipped_no_key"
        assert payload["proposals"]
    finally:
        if previous_key is None:
            os.environ.pop("DEEPSEEK_API_KEY", None)
        else:
            os.environ["DEEPSEEK_API_KEY"] = previous_key
        if previous_model is None:
            os.environ.pop("DEEPSEEK_MODEL", None)
        else:
            os.environ["DEEPSEEK_MODEL"] = previous_model

    print("LLM planner fallback smoke test passed.")


if __name__ == "__main__":
    main()
