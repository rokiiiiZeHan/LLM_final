from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_field_discovery import discover_fields_from_html


HTML = """
<html>
  <body>
    <h1>Bread</h1>
    <div class="price">Price: CNY 19.90</div>
    <div>Stock: Available</div>
  </body>
</html>
"""


def main() -> None:
    result = discover_fields_from_html(
        html=HTML,
        target_metric="price",
        candidate_labels=["price", "价格", "售价"],
        url="https://example.com/bread",
    )
    assert result["status"] == "success", result
    candidates = result["field_candidates"]
    assert candidates, result
    first = candidates[0]
    assert "19.90" in str(first["value"]), first
    assert first["normalized_value"] == 19.9, first
    assert first["metric_type"] == "money", first
    assert first["confidence"] > 0, first
    print("Page monitor field discovery smoke tests passed.")


if __name__ == "__main__":
    main()
