from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


def get_mock_latest_data(card_type: str, source_config: Dict[str, Any] | None = None) -> Dict[str, Any]:
    source_config = source_config or {}

    if card_type == "f1_season_performance":
        driver = source_config.get("driver", "Charles Leclerc")
        return {
            "driver": driver,
            "season": source_config.get("season", "2026"),
            "race_results": [
                {"race": "Bahrain GP", "position": 5, "points": 10},
                {"race": "Saudi Arabian GP", "position": 3, "points": 25},
                {"race": "Australian GP", "position": 4, "points": 37},
                {"race": "Japanese GP", "position": 6, "points": 45},
                {"race": "Chinese GP", "position": 2, "points": 63},
            ],
            "latest_position": "P2",
            "current_points": 63,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    if card_type == "f1_news":
        return {
            "keyword": source_config.get("driver", "Charles Leclerc"),
            "latest_news": [
                {"title": "Ferrari confirms setup changes for the next race.", "source": "Mock F1 Feed"},
                {"title": "Leclerc says qualifying pace has improved recently.", "source": "Mock F1 Feed"},
            ],
            "weekly_count": 2,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    if card_type == "flight_price_tracker":
        origin = source_config.get("origin", "SIN")
        destination = source_config.get("destination", "TYO")
        return {
            "route": f"{origin}-{destination}",
            "departure_date": source_config.get("departure_date", "2026-07-15"),
            "price_history": [
                {"date": "2026-05-01", "price": 2580},
                {"date": "2026-05-02", "price": 2520},
                {"date": "2026-05-03", "price": 2490},
                {"date": "2026-05-04", "price": 2420},
                {"date": "2026-05-05", "price": 2380},
            ],
            "current_lowest_price": 2380,
            "currency": "CNY",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    if card_type == "flight_buying_advice":
        return {
            "current_price": 2380,
            "budget_line": source_config.get("budget_line", 2500),
            "recent_change": "-7.8%",
            "suggestion": "watch",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    if card_type == "news_summary":
        keyword = source_config.get("keywords", "OpenAI")
        return {
            "keyword": keyword,
            "articles": [
                {"title": "OpenAI announces new developer tools", "source": "Example News"},
                {"title": "AI regulation discussion continues", "source": "Example Tech"},
            ],
            "article_count": 2,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    return {
        "message": "No mock data available for this card type.",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def history_points(card_type: str, latest_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    if "race_results" in latest_data:
        return [
            {
                "label": item["race"],
                "metric_name": "points",
                "metric_value": item["points"],
                "raw_data": item,
            }
            for item in latest_data["race_results"]
        ]

    if "price_history" in latest_data:
        return [
            {
                "label": item["date"],
                "metric_name": "price",
                "metric_value": item["price"],
                "raw_data": item,
            }
            for item in latest_data["price_history"]
        ]

    if "articles" in latest_data:
        return [
            {
                "label": latest_data.get("keyword", "keyword"),
                "metric_name": "article_count",
                "metric_value": latest_data["article_count"],
                "raw_data": latest_data,
            }
        ]

    if "latest_news" in latest_data:
        return [
            {
                "label": latest_data.get("keyword", "driver"),
                "metric_name": "weekly_count",
                "metric_value": latest_data["weekly_count"],
                "raw_data": latest_data,
            }
        ]

    return []


def generate_mock_summary(card_type: str, latest_data: Dict[str, Any]) -> str:
    if card_type == "f1_season_performance":
        return "最近五站成绩整体稳定，积分持续增长，最近一站取得 P2，表现有明显上升趋势。"

    if card_type == "f1_news":
        return "本周相关新闻主要集中在赛车调校和排位赛表现，整体舆论偏积极。"

    if card_type == "flight_price_tracker":
        return "最近五天机票价格持续下降，当前价格低于近期均值，可以继续观察短期变化。"

    if card_type == "flight_buying_advice":
        return "当前价格低于预算线，但尚未明显触底。若行程固定，可以设置低价提醒后继续观察。"

    if card_type == "news_summary":
        return "本周该关键词相关新闻数量较少，暂时没有特别重大的趋势变化。"

    return "暂无足够数据生成总结。"
