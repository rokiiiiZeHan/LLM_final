from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pending_plan_store as store


def main() -> None:
    pending_plan_id = store.create_pending_plan({"raw_query": "track weather"}, {"status": "needs_clarification"})
    loaded = store.get_pending_plan(pending_plan_id)
    assert loaded is not None
    assert loaded["task_spec"]["raw_query"] == "track weather"

    store.update_pending_plan(
        pending_plan_id,
        {"raw_query": "track updated weather"},
        {"status": "needs_clarification"},
        context={"step": "updated"},
    )
    updated = store.get_pending_plan(pending_plan_id)
    assert updated is not None
    assert updated["task_spec"]["raw_query"] == "track updated weather"
    assert updated["context"]["step"] == "updated"

    store._PENDING_PLANS[pending_plan_id]["expires_at"] = store._PENDING_PLANS[pending_plan_id]["created_at"] - timedelta(
        seconds=1
    )
    assert store.get_pending_plan(pending_plan_id) is None

    second_id = store.create_pending_plan({"raw_query": "track f1"}, {"status": "needs_clarification"})
    assert store.get_pending_plan(second_id) is not None
    store.delete_pending_plan(second_id)
    assert store.get_pending_plan(second_id) is None

    print("Pending plan store smoke tests passed.")


if __name__ == "__main__":
    main()
