from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from schemas import CreateCardRequest, TrackingCard, UpdateCardRequest, VisualizationConfig


DB_PATH = Path(__file__).with_name("tracking_dashboard.sqlite3")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_query TEXT,
                domain TEXT,
                intent TEXT,
                connector TEXT NOT NULL,
                source_config_json TEXT NOT NULL,
                schedule TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cards (
                card_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                card_type TEXT NOT NULL,
                source_type TEXT NOT NULL,
                connector TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                display_config_json TEXT NOT NULL,
                alert_rules_json TEXT NOT NULL,
                latest_data_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(task_id) REFERENCES tasks(task_id)
            );

            CREATE TABLE IF NOT EXISTS observations (
                observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                metric_value REAL,
                label TEXT,
                raw_data_json TEXT NOT NULL,
                FOREIGN KEY(card_id) REFERENCES cards(card_id)
            );

            CREATE TABLE IF NOT EXISTS insights (
                insight_id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_id INTEGER NOT NULL,
                summary_text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(card_id) REFERENCES cards(card_id)
            );

            CREATE TABLE IF NOT EXISTS validation_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_query TEXT,
                llm_output_json TEXT NOT NULL,
                is_valid INTEGER NOT NULL,
                error_messages TEXT NOT NULL,
                repair_attempted INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_id INTEGER NOT NULL,
                condition_json TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(card_id) REFERENCES cards(card_id)
            );
            """
        )
        _ensure_column(connection, "cards", "canonical_key", "TEXT")
        _ensure_column(connection, "cards", "is_archived", "INTEGER DEFAULT 0")
        _ensure_column(connection, "cards", "archived_at", "TEXT NULL")
        _ensure_column(connection, "cards", "updated_at", "TEXT NOT NULL DEFAULT ''")


def create_card_record(
    request: CreateCardRequest,
    latest_data: Dict[str, Any],
    history_data: List[Dict[str, Any]],
    ai_summary: str,
    user_query: str = "",
    domain: str = "",
    intent: str = "",
    canonical_key: str | None = None,
) -> TrackingCard:
    now = utc_now().isoformat()
    with get_connection() as connection:
        task_cursor = connection.execute(
            """
            INSERT INTO tasks (
                user_query, domain, intent, connector, source_config_json,
                schedule, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_query,
                domain,
                intent,
                request.connector,
                json.dumps(request.source_config, ensure_ascii=False),
                request.schedule or "manual",
                "active",
                now,
                now,
            ),
        )
        task_id = int(task_cursor.lastrowid)

        card_cursor = connection.execute(
            """
            INSERT INTO cards (
                task_id, title, card_type, source_type, connector, metrics_json,
                display_config_json, alert_rules_json, latest_data_json,
                created_at, updated_at, canonical_key, is_archived, archived_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task_id,
                request.title,
                request.card_type,
                request.source_type,
                request.connector,
                json.dumps(request.metrics, ensure_ascii=False),
                request.visualization.model_dump_json(),
                json.dumps(request.alert_rules, ensure_ascii=False),
                json.dumps(latest_data, ensure_ascii=False),
                now,
                now,
                canonical_key,
                0,
                None,
            ),
        )
        card_id = int(card_cursor.lastrowid)
        _insert_observations(connection, card_id, history_data, now)
        _insert_insight(connection, card_id, ai_summary, now)

    return get_card(card_id)


def list_cards(include_archived: bool = False) -> List[TrackingCard]:
    with get_connection() as connection:
        if include_archived:
            rows = connection.execute("SELECT * FROM cards ORDER BY updated_at DESC").fetchall()
        else:
            rows = connection.execute("SELECT * FROM cards WHERE COALESCE(is_archived, 0) = 0 ORDER BY updated_at DESC").fetchall()
    return [_row_to_card(row) for row in rows]


def get_card(card_id: int) -> TrackingCard:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM cards WHERE card_id = ?", (card_id,)).fetchone()
    if row is None:
        raise KeyError(f"Card {card_id} not found")
    return _row_to_card(row)


def find_active_card_by_canonical_key(canonical_key: str, exclude_card_id: int | None = None) -> TrackingCard | None:
    with get_connection() as connection:
        if exclude_card_id is None:
            row = connection.execute(
                "SELECT * FROM cards WHERE canonical_key = ? AND COALESCE(is_archived, 0) = 0 LIMIT 1",
                (canonical_key,),
            ).fetchone()
        else:
            row = connection.execute(
                "SELECT * FROM cards WHERE canonical_key = ? AND COALESCE(is_archived, 0) = 0 AND card_id != ? LIMIT 1",
                (canonical_key, exclude_card_id),
            ).fetchone()
    return _row_to_card(row) if row else None


def update_card_data(
    card_id: int,
    latest_data: Dict[str, Any],
    history_data: List[Dict[str, Any]],
    ai_summary: str,
) -> TrackingCard:
    now = utc_now().isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE cards
            SET latest_data_json = ?, updated_at = ?
            WHERE card_id = ?
            """,
            (json.dumps(latest_data, ensure_ascii=False), now, card_id),
        )
        connection.execute("DELETE FROM observations WHERE card_id = ?", (card_id,))
        _insert_observations(connection, card_id, history_data, now)
        _insert_insight(connection, card_id, ai_summary, now)
    return get_card(card_id)


def archive_card(card_id: int) -> TrackingCard:
    now = utc_now().isoformat()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE cards
            SET is_archived = 1, archived_at = ?, updated_at = ?
            WHERE card_id = ?
            """,
            (now, now, card_id),
        )
        if cursor.rowcount == 0:
            raise KeyError(f"Card {card_id} not found")
    return get_card(card_id)


def update_card_record(
    card_id: int,
    request: UpdateCardRequest,
    canonical_key: str | None = None,
) -> TrackingCard:
    now = utc_now().isoformat()
    with get_connection() as connection:
        card_row = connection.execute("SELECT * FROM cards WHERE card_id = ?", (card_id,)).fetchone()
        if card_row is None:
            raise KeyError(f"Card {card_id} not found")

        task_row = connection.execute(
            "SELECT task_id, source_config_json, schedule FROM tasks WHERE task_id = ?",
            (card_row["task_id"],),
        ).fetchone()
        if task_row is None:
            raise KeyError(f"Task for card {card_id} not found")

        current_source_config = json.loads(task_row["source_config_json"])
        current_visualization = VisualizationConfig.model_validate_json(card_row["display_config_json"])
        next_source_config = request.source_config if request.source_config is not None else current_source_config
        next_visualization = request.visualization if request.visualization is not None else current_visualization
        next_title = request.title if request.title is not None else card_row["title"]
        next_schedule = request.schedule if request.schedule is not None else task_row["schedule"]
        next_canonical_key = canonical_key if canonical_key is not None else card_row["canonical_key"]

        connection.execute(
            """
            UPDATE cards
            SET title = ?, display_config_json = ?, canonical_key = ?, updated_at = ?
            WHERE card_id = ?
            """,
            (
                next_title,
                next_visualization.model_dump_json(),
                next_canonical_key,
                now,
                card_id,
            ),
        )
        connection.execute(
            """
            UPDATE tasks
            SET source_config_json = ?, schedule = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (
                json.dumps(next_source_config, ensure_ascii=False),
                next_schedule,
                now,
                task_row["task_id"],
            ),
        )
    return get_card(card_id)


def log_validation(user_query: str, payload: Dict[str, Any], is_valid: bool, errors: List[str], repair_attempted: bool) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO validation_logs (
                user_query, llm_output_json, is_valid, error_messages,
                repair_attempted, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_query,
                json.dumps(payload, ensure_ascii=False),
                int(is_valid),
                json.dumps(errors, ensure_ascii=False),
                int(repair_attempted),
                utc_now().isoformat(),
            ),
        )


def _insert_observations(connection: sqlite3.Connection, card_id: int, history_data: List[Dict[str, Any]], now: str) -> None:
    for item in history_data:
        connection.execute(
            """
            INSERT INTO observations (
                card_id, timestamp, metric_name, metric_value, label, raw_data_json
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                card_id,
                now,
                item.get("metric_name", "value"),
                item.get("metric_value"),
                item.get("label"),
                json.dumps(item.get("raw_data", item), ensure_ascii=False),
            ),
        )


def _insert_insight(connection: sqlite3.Connection, card_id: int, ai_summary: str, now: str) -> None:
    connection.execute(
        "INSERT INTO insights (card_id, summary_text, created_at) VALUES (?, ?, ?)",
        (card_id, ai_summary, now),
    )


def _row_to_card(row: sqlite3.Row) -> TrackingCard:
    with get_connection() as connection:
        task = connection.execute(
            "SELECT source_config_json, schedule FROM tasks WHERE task_id = ?",
            (row["task_id"],),
        ).fetchone()
        observations = connection.execute(
            "SELECT label, metric_name, metric_value, raw_data_json FROM observations WHERE card_id = ? ORDER BY observation_id",
            (row["card_id"],),
        ).fetchall()
        insight = connection.execute(
            "SELECT summary_text FROM insights WHERE card_id = ? ORDER BY insight_id DESC LIMIT 1",
            (row["card_id"],),
        ).fetchone()

    return TrackingCard(
        card_id=row["card_id"],
        task_id=row["task_id"],
        card_type=row["card_type"],
        title=row["title"],
        source_type=row["source_type"],
        connector=row["connector"],
        source_config=json.loads(task["source_config_json"]) if task else {},
        metrics=json.loads(row["metrics_json"]),
        visualization=VisualizationConfig.model_validate_json(row["display_config_json"]),
        alert_rules=json.loads(row["alert_rules_json"]),
        latest_data=json.loads(row["latest_data_json"]),
        history_data=[
            {
                "label": item["label"],
                "metric_name": item["metric_name"],
                "metric_value": item["metric_value"],
                "raw_data": json.loads(item["raw_data_json"]),
            }
            for item in observations
        ],
        ai_summary=insight["summary_text"] if insight else "",
        schedule=task["schedule"] if task else None,
        canonical_key=row["canonical_key"] if "canonical_key" in row.keys() else None,
        is_archived=bool(row["is_archived"]) if "is_archived" in row.keys() else False,
        archived_at=datetime.fromisoformat(row["archived_at"]) if ("archived_at" in row.keys() and row["archived_at"]) else None,
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _ensure_column(connection: sqlite3.Connection, table_name: str, column_name: str, column_definition: str) -> None:
    columns = {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    if column_name not in columns:
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")
