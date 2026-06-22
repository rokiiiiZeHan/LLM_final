from __future__ import annotations

import sys
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from connectors import f1_connector as f1_connector_module


def main() -> None:
    original_get = f1_connector_module.requests.get
    try:
        def always_fail(*args, **kwargs):
            raise requests.RequestException("forced failure")

        f1_connector_module.requests.get = always_fail
        result = f1_connector_module.fetch_f1_laps({"metric_intent": "driver_points", "driver_name": "Charles Leclerc"})
        assert result["latest_data"]["source_type"] == "demo_fallback", result
        assert result["warnings"], result
    finally:
        f1_connector_module.requests.get = original_get

    tracking_card_text = (ROOT / "frontend" / "src" / "components" / "TrackingCard.jsx").read_text(encoding="utf-8")
    assert 'effectiveSource === "demo_fallback"' in tracking_card_text, tracking_card_text
    assert 'return "Demo fallback"' in tracking_card_text, tracking_card_text
    print("F1 source-label smoke test passed.")


if __name__ == "__main__":
    main()
