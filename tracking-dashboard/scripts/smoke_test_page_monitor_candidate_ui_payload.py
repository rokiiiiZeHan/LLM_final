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
    <div class="price">Price: CNY 19.90</div>
    <div>Price target 18.50</div>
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
    candidates = result["field_candidates"]
    assert candidates, result
    confidences = [candidate["confidence"] for candidate in candidates]
    assert confidences == sorted(confidences, reverse=True), candidates
    highest = candidates[0]
    assert highest["id"].startswith("field_"), highest
    for candidate in candidates:
        assert "id" in candidate
        assert "label" in candidate
        assert "value" in candidate
        assert "context" in candidate
        assert "confidence" in candidate
    print("Page monitor candidate payload smoke tests passed.")


if __name__ == "__main__":
    main()
