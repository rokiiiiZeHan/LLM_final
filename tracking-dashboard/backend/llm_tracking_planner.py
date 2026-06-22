from __future__ import annotations

import json
import re
from typing import Any

from connector_retriever import load_registry
from llm_client import call_deepseek_json, is_deepseek_enabled


SYSTEM_PROMPT = """
You are the task planner for LLM Tracking Dashboard.
Your job is to convert a user tracking request into strict JSON.
You only plan. You do not execute tasks.
You do not call APIs, connectors, tools, or web pages.
You do not create cards.
You do not write code or execute code.
You must not invent connectors that are not present in the provided registry summary.
Known source strategies:
1. known_connector: use only when a listed connector capability can satisfy the task.
2. page_monitor: use only for a public web page tracking plan. No login, no captcha, no arbitrary code.
If the user request is not a tracking, monitoring, ranking, or price/status trend task, return unsupported.
If a known connector cannot satisfy the task but the user provided a URL, you may return page_monitor.
If a page-monitor-like task is requested without a URL, return needs_clarification and ask for the URL.
Do not force unsupported tasks into existing connectors.
Do not map event tickets, F1 tickets, or concert tickets into flight_price_connector.
Do not map F1 standings, points, result, or championship tracking into lap_duration.
Do not map constructor standings into driver_points.
Do not map race results into page_monitor when F1 connector supports them.
If the user explicitly asks for F1 points trend, points history, points change, or points over time, use operation=track_trend and metric_intent=driver_points_trend or constructor_points_trend.
Do not output line_chart just because a query mentions points.
If a weather task only gives a place name, keep the place name and let the entity resolver resolve latitude/longitude later.
Do not invent latitude/longitude or geocoding results.
For page_monitor, candidate_labels are hints only, not selectors.
If the user is asking for a joke, chat, writing, or general Q&A, return unsupported.
Return valid JSON only. Do not return markdown. Do not return prose outside JSON.
Your top-level JSON object must contain: task_spec, tracking_plan, planner_notes, confidence.
task_spec should align to:
- raw_query, domain, object_type, target_entity, operation, metric_intent, time_scope, filters, required_slots, extracted_slots, confidence, unsupported_reason
tracking_plan should align to:
- task_type, status, source_strategy, subject, source, extraction, schedule, view, safety, confidence, clarification_questions, unsupported_reason, confirmation_text, metadata
safety.allow_arbitrary_code must always be false.
safety.allow_login_required_pages must always be false.
safety.user_confirmation_required must always be true.
""".strip()


def _connector_capability_summary(registry: dict[str, Any]) -> list[dict[str, Any]]:
    summary: list[dict[str, Any]] = []
    for connector in registry.get("connectors", []):
        summary.append(
            {
                "name": connector["name"],
                "domain": connector.get("domain"),
                "source_type": connector.get("source_type"),
                "capabilities": connector.get("capabilities", []),
                "notes": connector.get("description"),
            }
        )
    return summary


def _tracking_plan_schema_summary() -> dict[str, Any]:
    return {
        "task_type": "tracking",
        "status": "needs_clarification | ready | ready_for_field_discovery | unsupported | unsupported_partial",
        "source_strategy": "known_connector | page_monitor",
        "source": {
            "source_type": "verified_connector | mock_data | web_page",
            "connector": "known connector name when using known_connector",
            "url": "public URL for page_monitor",
            "source_config": {},
            "access_method": "http_fetch | unknown",
            "requires_login": False,
        },
        "extraction": {
            "target_metric": "metric or target field",
            "metric_type": "number | money | status | text | ranking | record_list | table",
            "fields": [],
            "needs_field_discovery": False,
            "candidate_labels": [],
        },
        "schedule": {"cadence": "daily | weekly | manual | custom", "timezone": "IANA timezone or null"},
        "view": {
            "preferred_view": "line_chart | composite | table | list | metric_cards",
            "expected_data_kind": "time_series | ranking | price_history | document_list | raw_page | table",
            "expected_view_type": "frontend view type",
        },
        "safety": {
            "allow_arbitrary_code": False,
            "allow_login_required_pages": False,
            "user_confirmation_required": True,
        },
    }


def build_llm_planning_prompt(
    user_query: str,
    connector_registry: dict[str, Any],
    tracking_plan_schema_summary: dict[str, Any],
) -> list[dict[str, Any]]:
    payload = {
        "user_query": user_query,
        "connector_capabilities": _connector_capability_summary(connector_registry),
        "tracking_plan_schema_summary": tracking_plan_schema_summary,
        "page_monitor_policy": {
            "public_pages_only": True,
            "allow_login": False,
            "allow_captcha": False,
            "allow_arbitrary_code": False,
            "execution_enabled_now": False,
        },
        "examples": [
            {
                "query": "Track weather in Shijiazhuang",
                "expectation": {
                    "task_spec": {
                        "domain": "weather",
                        "object_type": "city_weather",
                        "operation": "track_trend",
                        "metric_intent": "weather_forecast",
                        "extracted_slots": {"location_name": "Shijiazhuang"},
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "weather_connector"},
                        "status": "needs_resolution_or_ready",
                    },
                },
            },
            {
                "query": "Show this week's Python GitHub trending repositories",
                "expectation": {
                    "task_spec": {
                        "domain": "github",
                        "object_type": "repository",
                        "operation": "top_n_ranking",
                        "metric_intent": "stars",
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "github_trending_connector"},
                    },
                },
            },
            {
                "query": "Track Leclerc's recent lap times",
                "expectation": {
                    "task_spec": {
                        "domain": "f1",
                        "object_type": "f1_driver",
                        "operation": "track_performance",
                        "metric_intent": "lap_duration",
                        "target_entity": "Leclerc",
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "f1_connector"},
                        "status": "ready_or_needs_resolution",
                    },
                },
            },
            {
                "query": "Track Leclerc season points",
                "expectation": {
                    "task_spec": {
                        "domain": "f1",
                        "object_type": "f1_driver",
                        "operation": "track_standing",
                        "metric_intent": "driver_points",
                        "target_entity": "Leclerc",
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "f1_connector"},
                        "status": "ready_or_needs_resolution",
                    },
                },
            },
            {
                "query": "Track Leclerc season points trend",
                "expectation": {
                    "task_spec": {
                        "domain": "f1",
                        "object_type": "f1_driver",
                        "operation": "track_trend",
                        "metric_intent": "driver_points_trend",
                        "target_entity": "Leclerc",
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "f1_connector"},
                        "status": "ready_or_needs_resolution",
                    },
                },
            },
            {
                "query": "Track Ferrari constructor points",
                "expectation": {
                    "task_spec": {
                        "domain": "f1",
                        "object_type": "f1_constructor",
                        "operation": "track_standing",
                        "metric_intent": "constructor_points",
                        "target_entity": "Ferrari",
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "f1_connector"},
                        "status": "ready_or_needs_resolution",
                    },
                },
            },
            {
                "query": "Track Ferrari constructor points trend",
                "expectation": {
                    "task_spec": {
                        "domain": "f1",
                        "object_type": "f1_constructor",
                        "operation": "track_trend",
                        "metric_intent": "constructor_points_trend",
                        "target_entity": "Ferrari",
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "f1_connector"},
                        "status": "ready_or_needs_resolution",
                    },
                },
            },
            {
                "query": "Show the latest F1 race results",
                "expectation": {
                    "task_spec": {
                        "domain": "f1",
                        "object_type": "f1_race",
                        "operation": "track_result",
                        "metric_intent": "race_results",
                    },
                    "tracking_plan": {
                        "source_strategy": "known_connector",
                        "source": {"connector": "f1_connector"},
                        "status": "ready",
                    },
                },
            },
            {
                "query": "Track the bread price on this page: https://example.com/bread",
                "expectation": {
                    "tracking_plan": {
                        "source_strategy": "page_monitor",
                        "source": {"source_type": "web_page", "url": "https://example.com/bread"},
                        "status": "ready_for_field_discovery",
                        "extraction": {"target_metric": "price", "metric_type": "money", "needs_field_discovery": True},
                    }
                },
            },
            {
                "query": "Track bread price",
                "expectation": {
                    "tracking_plan": {
                        "source_strategy": "page_monitor",
                        "status": "needs_clarification",
                        "clarification_questions": ["Please provide the public page URL."],
                    }
                },
            },
            {
                "query": "Tell me a joke",
                "expectation": {
                    "tracking_plan": {
                        "status": "unsupported",
                    }
                },
            },
        ],
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def plan_with_deepseek(user_query: str) -> dict[str, Any]:
    if not is_deepseek_enabled():
        raise RuntimeError("DeepSeek is not enabled.")

    registry = load_registry()
    messages = build_llm_planning_prompt(user_query, registry, _tracking_plan_schema_summary())
    result = call_deepseek_json(messages, temperature=0.0)
    if "task_spec" not in result:
        result["task_spec"] = {"raw_query": user_query}
    result["task_spec"].setdefault("raw_query", user_query)
    result.setdefault("planner_notes", "")
    result.setdefault("confidence", float(result.get("tracking_plan", {}).get("confidence", 0.0)))
    return result


def extract_url_from_query(user_query: str) -> str | None:
    match = re.search(r"https?://\S+", user_query)
    return match.group(0) if match else None
