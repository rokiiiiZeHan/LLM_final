from __future__ import annotations

from datetime import datetime, timezone

from data_spec import DataFieldSpec, DataSpec
from connectors.mock_fallback import connector_error_payload
from page_monitor_extraction_plan import extract_field_with_plan
from page_monitor_fetcher import fetch_public_html
from page_monitor_site_profiles import detect_site_profile, extract_profile_candidates


def run_page_monitor(source_config: dict) -> dict:
    url = source_config.get("url")
    extraction_plan = source_config.get("extraction_plan") or {}
    target_metric = source_config.get("target_metric") or extraction_plan.get("target_metric") or "Web Field"
    metric_key = source_config.get("metric_key") or extraction_plan.get("metric_key") or "web_field"
    metric_type = source_config.get("metric_type") or extraction_plan.get("metric_type") or "unknown"
    candidate_labels = source_config.get("candidate_labels") or []
    selected_field = source_config.get("selected_field") or extraction_plan.get("selected_field") or {}
    profile = extraction_plan.get("profile")

    if not url:
        return connector_error_payload("page_monitor_connector", "Missing required field: url.", "page_monitor")
    if not extraction_plan:
        return connector_error_payload(
            "page_monitor_connector",
            "Missing extraction_plan. Field discovery and user confirmation are required first.",
            "page_monitor",
        )

    inferred_profile = profile or detect_site_profile(url, "")
    fetch_result = fetch_public_html(url)
    final_url = fetch_result.get("final_url") or url
    html = fetch_result.get("html") if fetch_result.get("status") == "success" else ""

    if inferred_profile:
        field = _extract_profile_field(
            profile=inferred_profile,
            url=final_url,
            html=html,
            target_metric=target_metric,
            candidate_labels=candidate_labels,
            selected_field=selected_field,
        )
        if field is None and fetch_result.get("status") != "success":
            return connector_error_payload(
                "page_monitor_connector",
                fetch_result.get("error", "Failed to fetch page."),
                "page_monitor",
            )
    else:
        if fetch_result.get("status") != "success":
            return connector_error_payload(
                "page_monitor_connector",
                fetch_result.get("error", "Failed to fetch page."),
                "page_monitor",
            )
        field = extract_field_with_plan(
            html=html,
            extraction_plan=extraction_plan,
            target_metric=target_metric,
            candidate_labels=candidate_labels,
            url=final_url,
        )
    if field is None:
        return connector_error_payload(
            "page_monitor_connector",
            "Could not locate the selected field on the latest page content.",
            "page_monitor",
        )

    fetched_at = datetime.now(timezone.utc).isoformat()
    effective_metric_type = field.get("metric_type") or metric_type
    warnings = _build_warnings(field, selected_field)
    latest_data = {
        "fetched_at": fetched_at,
        "value": field.get("normalized_value"),
        "display_value": field.get("value"),
        "field_label": field.get("label"),
        "metric_type": effective_metric_type,
        "metric_key": metric_key,
        "metric_label": target_metric,
        "unit": field.get("unit"),
        "context": field.get("context"),
        "url": final_url,
        "source_type": field.get("source_type") or ("verified" if inferred_profile else None),
        "warning": field.get("warning"),
        "records": list(field.get("records") or []),
    }

    history_points = _build_history_points(field, latest_data, metric_key, fetched_at)
    warnings = _build_warnings(field, selected_field)
    if field.get("warning"):
        warnings.append(str(field.get("warning")))

    return {
        "status": "success",
        "connector": "page_monitor_connector",
        "card_type": "page_monitor",
        "fetched_at": fetched_at,
        "latest_data": latest_data,
        "history_points": history_points,
        "sources": [
            {
                "title": _source_title_for_field(field),
                "url": field.get("source_url") or final_url,
            }
        ],
        "errors": [],
        "warnings": warnings,
        "data_spec": _build_data_spec(latest_data, field, metric_label=target_metric, metric_key=metric_key).model_dump(),
    }


def _build_data_spec(latest_data: dict, field: dict, *, metric_label: str, metric_key: str) -> DataSpec:
    metric_type = field.get("metric_type") or latest_data.get("metric_type") or "unknown"
    data_kind = _data_kind(metric_type)
    if metric_type in {"record_list", "table"}:
        records = list(field.get("records") or latest_data.get("records") or [])
        return _build_record_list_data_spec(records, metric_label=metric_label)

    measure_role = "measure" if metric_type in {"money", "number", "percentage", "ranking"} else "status"
    value_type = "number" if metric_type in {"money", "number", "percentage", "ranking"} else ("datetime" if metric_type == "date" else "text")

    return DataSpec(
        data_kind=data_kind,
        title=metric_label or field.get("label") or "Web monitor",
        description="Latest extracted value from a public web page.",
        records=[latest_data],
        fields=[
            DataFieldSpec(key="fetched_at", label="Fetched At", role="time", type="datetime", importance=1, sortable=True),
            DataFieldSpec(
                key="value",
                label=metric_label or "Value",
                role=measure_role,
                type=value_type,
                unit=field.get("unit"),
                importance=1,
                sortable=True,
                default_sort="desc",
            ),
            DataFieldSpec(key="display_value", label="Display Value", role="text", type="text", importance=2),
            DataFieldSpec(key="field_label", label="Field", role="entity", type="text", importance=2),
            DataFieldSpec(key="metric_key", label="Metric Key", role="category", type="text", importance=3),
            DataFieldSpec(key="metric_label", label="Metric Label", role="text", type="text", importance=3),
            DataFieldSpec(key="context", label="Context", role="text", type="text", importance=3),
            DataFieldSpec(key="url", label="URL", role="url", type="url", importance=4),
        ],
        primary_entity_key="field_label",
        primary_measure_key="value" if measure_role == "measure" else None,
        time_key="fetched_at",
        link_key="url",
    )


def _metric_value(field: dict) -> float | None:
    normalized = field.get("normalized_value")
    if isinstance(normalized, (int, float)):
        return float(normalized)
    return None


def _build_history_points(field: dict, latest_data: dict, metric_key: str, fetched_at: str) -> list[dict]:
    if field.get("metric_type") in {"record_list", "table"}:
        return [
            {
                "label": fetched_at,
                "metric_name": metric_key,
                "metric_value": len(field.get("records") or []),
                "raw_data": latest_data,
            }
        ]
    return [
        {
            "label": fetched_at,
            "metric_name": metric_key,
            "metric_value": _metric_value(field),
            "raw_data": latest_data,
        }
    ]


def _build_warnings(field: dict, selected_field: dict) -> list[str]:
    warnings: list[str] = []
    if field.get("_selection_mode") == "fallback":
        warnings.append("The preferred selector was not found; the connector used a nearby matching field instead.")

    selected_label = str(selected_field.get("label") or "").strip().lower()
    latest_label = str(field.get("label") or "").strip().lower()
    if selected_label and latest_label and selected_label != latest_label:
        warnings.append(f"Selected field '{selected_field.get('label')}' was refreshed using nearby field '{field.get('label')}'.")

    return warnings


def _source_title_for_field(field: dict) -> str:
    source_type = str(field.get("source_type") or "")
    if source_type == "live_json":
        return "NBA scoreboard live JSON"
    if source_type == "demo_fallback":
        return "NBA scoreboard demo fallback"
    if source_type == "static_fixture":
        return "Static fixture"
    return "Public page monitor"


def _extract_profile_field(
    *,
    profile: str,
    url: str,
    html: str,
    target_metric: str,
    candidate_labels: list[str],
    selected_field: dict,
) -> dict | None:
    candidates = extract_profile_candidates(profile, url, html, target_metric, candidate_labels)
    if not candidates:
        return None

    selected_id = str(selected_field.get("id") or "").strip()
    selected_label = str(selected_field.get("label") or "").strip().lower()
    for candidate in candidates:
        if selected_id and str(candidate.get("id") or "").strip() == selected_id:
            return candidate
        if selected_label and str(candidate.get("label") or "").strip().lower() == selected_label:
            return candidate
    fallback = dict(candidates[0])
    fallback["_selection_mode"] = "fallback"
    return fallback


def _build_record_list_data_spec(records: list[dict], *, metric_label: str) -> DataSpec:
    if not records:
        return DataSpec(
            data_kind="table",
            title=metric_label or "Web monitor",
            description="No record list items were available on the latest fetch.",
            records=[],
            fields=[],
        )

    fields: list[DataFieldSpec] = []
    for index, key in enumerate(records[0].keys(), start=1):
        role = "entity" if key in {"home_team", "away_team", "driver_name", "constructor"} else ("measure" if "score" in key else ("url" if key.endswith("_link") else "text"))
        field_type = "url" if key.endswith("_link") else ("number" if isinstance(records[0].get(key), (int, float)) else "text")
        fields.append(
            DataFieldSpec(
                key=key,
                label=key.replace("_", " ").title(),
                role=role,
                type=field_type,
                importance=index,
                sortable=field_type == "number",
            )
        )

    primary_entity_key = "away_team" if "away_team" in records[0] else next(iter(records[0].keys()))
    return DataSpec(
        data_kind="table",
        title=metric_label or "Web monitor",
        description="Structured records extracted from a public web page profile.",
        records=records,
        fields=fields,
        primary_entity_key=primary_entity_key,
        link_key="box_score_link" if "box_score_link" in records[0] else ("game_link" if "game_link" in records[0] else None),
    )


def _data_kind(metric_type: str) -> str:
    if metric_type == "money":
        return "price_history"
    if metric_type in {"number", "percentage"}:
        return "time_series"
    if metric_type == "ranking":
        return "ranking"
    if metric_type in {"record_list", "table"}:
        return "table"
    return "status"
