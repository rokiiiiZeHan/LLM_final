from __future__ import annotations

from datetime import datetime, timezone


def connector_error_payload(connector: str, message: str, card_type: str) -> dict:
    return {
        "status": "error",
        "connector": connector,
        "card_type": card_type,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "latest_data": {},
        "history_points": [],
        "sources": [],
        "errors": [message],
    }
