from __future__ import annotations

from connector_retriever import get_connector, retrieve_connectors
from capability_matcher import match_capability
from schemas import CardProposal, ParseTaskResponse, VisualizationConfig
from task_planner import build_task_spec
from task_validator import validate_proposal


def parse_task_with_retriever(user_query: str) -> ParseTaskResponse:
    task_spec = build_task_spec(user_query)
    retriever_candidates = retrieve_connectors(user_query, top_k=3)
    retrieved_names = [item["name"] for item in retriever_candidates]
    match_result = match_capability(task_spec)

    if match_result["status"] == "unsupported":
        message = _build_unsupported_message(task_spec, match_result)
        return ParseTaskResponse(
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message=message,
            needs_clarification=True,
            clarification_questions=[],
            retrieved_connectors=retrieved_names,
        )

    if match_result["status"] == "needs_clarification":
        return ParseTaskResponse(
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message=_build_clarification_message(task_spec),
            needs_clarification=True,
            clarification_questions=_build_clarification_questions(task_spec.domain or "unknown", match_result["missing_slots"]),
            retrieved_connectors=retrieved_names,
        )

    proposal = _build_proposal(task_spec, match_result["connector"], match_result["card_type"])
    validation = validate_proposal(proposal)
    if not validation.is_valid:
        return ParseTaskResponse(
            domain=task_spec.domain or "unknown",
            entity=task_spec.target_entity,
            intent=task_spec.operation or "unknown",
            message="\u6211\u5df2\u7ecf\u8bc6\u522b\u5230\u4efb\u52a1\u65b9\u5411\uff0c\u4f46\u521b\u5efa\u5361\u7247\u524d\u8fd8\u9700\u8981\u8865\u8db3\u5fc5\u8981\u4fe1\u606f\u3002",
            needs_clarification=True,
            clarification_questions=validation.errors,
            retrieved_connectors=retrieved_names,
        )

    return ParseTaskResponse(
        domain=task_spec.domain or "unknown",
        entity=task_spec.target_entity,
        intent=task_spec.operation or "unknown",
        message=_build_success_message(task_spec, proposal),
        proposals=[proposal],
        needs_clarification=False,
        clarification_questions=[],
        retrieved_connectors=retrieved_names,
    )


def parse_user_task(user_query: str) -> ParseTaskResponse:
    return parse_task_with_retriever(user_query)


def _build_proposal(task_spec, connector_name: str, card_type: str) -> CardProposal:
    connector = get_connector(connector_name) or {}
    source_type = connector.get("source_type", "verified_connector")
    expected = _expected_view_metadata(task_spec)

    if connector_name == "weather_connector":
        metric_name = _weather_metric_name(task_spec.metric_intent or "temperature")
        return CardProposal(
            card_type=card_type,
            title=f"{task_spec.extracted_slots['location_name']} Weather Forecast",
            description="Track current weather conditions and the next forecast window for this location.",
            connector=connector_name,
            source_type=source_type,
            metrics=[metric_name],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="line", x_axis="date", y_axis=metric_name, **expected),
        )

    if connector_name == "github_trending_connector":
        language = task_spec.extracted_slots.get("language")
        title = "GitHub Trending Repositories"
        if language:
            title = f"GitHub Trending Repositories ({language})"
        return CardProposal(
            card_type=card_type,
            title=title,
            description="Rank recently created repositories by star count within the selected time window.",
            connector=connector_name,
            source_type=source_type,
            metrics=["stars"],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="bar", x_axis="repository", y_axis="stars", **expected),
        )

    if connector_name == "f1_connector":
        driver_name = task_spec.extracted_slots.get("driver_name", f"Driver {task_spec.extracted_slots['driver_number']}")
        return CardProposal(
            card_type=card_type,
            title=f"{driver_name} F1 Lap Tracker",
            description="Track recent lap duration data for the selected F1 driver.",
            connector=connector_name,
            source_type=source_type,
            metrics=["lap_duration"],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="line", x_axis="lap_number", y_axis="lap_duration", **expected),
        )

    if connector_name == "flight_price_connector":
        origin = task_spec.extracted_slots["origin"]
        destination = task_spec.extracted_slots["destination"]
        return CardProposal(
            card_type=card_type,
            title=f"{origin} to {destination} Flight Price Tracker",
            description="Track mocked flight price changes for the selected route and departure date.",
            connector=connector_name,
            source_type=source_type,
            metrics=["price"],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="line", x_axis="date", y_axis="price", **expected),
        )

    if connector_name == "news_connector":
        keyword = task_spec.extracted_slots["keywords"]
        return CardProposal(
            card_type=card_type,
            title=f"{keyword} News Summary",
            description="Track topic-related news and summarize the latest updates.",
            connector=connector_name,
            source_type=source_type,
            metrics=["latest_articles", "weekly_summary", "source_count"],
            required_fields=dict(task_spec.extracted_slots),
            visualization=VisualizationConfig(chart_type="list", **expected),
        )

    raise ValueError(f"Unsupported matched connector: {connector_name}")


def _weather_metric_name(metric_intent: str) -> str:
    if metric_intent == "humidity":
        return "relative_humidity_2m"
    if metric_intent == "precipitation":
        return "precipitation_sum"
    return "temperature_2m_max"


def _expected_view_metadata(task_spec) -> dict:
    if task_spec.domain == "github":
        return {
            "expected_data_kind": "ranking",
            "expected_view_type": "composite",
            "confirmation_text": "我将为你创建一张 GitHub 热门项目追踪卡。系统会按 stars 对最近创建的仓库进行排名，并展示项目名称、描述、语言和链接。",
        }
    if task_spec.domain == "weather":
        return {
            "expected_data_kind": "time_series",
            "expected_view_type": "line_chart",
            "confirmation_text": "我将为你创建一张天气预报追踪卡，展示未来几天的最高温、最低温和降雨量。",
        }
    if task_spec.domain == "f1":
        return {
            "expected_data_kind": "time_series",
            "expected_view_type": "line_chart",
            "confirmation_text": "我将为你创建一张 F1 圈速追踪卡，展示指定车手最近 session 的 lap duration。",
        }
    if task_spec.domain == "flight_price":
        return {
            "expected_data_kind": "price_history",
            "expected_view_type": "line_chart",
            "confirmation_text": "我将为你创建一张模拟机票价格追踪卡。当前机票数据为 mock fallback，不代表真实票价。",
        }
    if task_spec.domain == "news":
        return {
            "expected_data_kind": "document_list",
            "expected_view_type": "list",
            "confirmation_text": "我将为你创建一张新闻追踪卡，展示相关主题的新闻条目和摘要。",
        }
    return {}


def _build_success_message(task_spec, proposal: CardProposal) -> str:
    if task_spec.domain == "weather":
        return f"\u6211\u5df2\u7ecf\u8bc6\u522b\u5230\u4f60\u60f3\u8ffd\u8e2a {task_spec.extracted_slots['location_name']} \u7684\u5929\u6c14\u3002"
    if task_spec.domain == "github":
        return "\u6211\u5df2\u7ecf\u8bc6\u522b\u5230\u8fd9\u662f GitHub \u70ed\u95e8\u4ed3\u5e93\u8ffd\u8e2a\u4efb\u52a1\u3002"
    if task_spec.domain == "f1":
        return f"\u6211\u5df2\u7ecf\u8bc6\u522b\u5230\u4f60\u60f3\u8ffd\u8e2a {task_spec.extracted_slots.get('driver_name', proposal.title)} \u7684 F1 \u8868\u73b0\u3002"
    if task_spec.domain == "flight_price":
        return "\u6211\u5df2\u7ecf\u8bc6\u522b\u5230\u8fd9\u662f\u673a\u7968\u4ef7\u683c\u8ffd\u8e2a\u4efb\u52a1\u3002"
    if task_spec.domain == "news":
        return "\u6211\u5df2\u7ecf\u8bc6\u522b\u5230\u8fd9\u662f\u65b0\u95fb\u8ffd\u8e2a\u4efb\u52a1\u3002"
    return "\u6211\u5df2\u7ecf\u8bc6\u522b\u5230\u8fd9\u662f\u4e00\u4e2a\u53d7\u652f\u6301\u7684\u8ffd\u8e2a\u4efb\u52a1\u3002"


def _build_clarification_message(task_spec) -> str:
    if task_spec.domain == "weather":
        return "\u6211\u53ef\u4ee5\u652f\u6301\u8fd9\u4e2a\u5929\u6c14\u8ffd\u8e2a\u4efb\u52a1\uff0c\u4f46\u8fd8\u9700\u8981\u4e00\u4e2a\u5730\u70b9\u3002"
    if task_spec.domain == "github":
        return "\u6211\u53ef\u4ee5\u652f\u6301\u8fd9\u4e2a GitHub \u8ffd\u8e2a\u4efb\u52a1\uff0c\u4f46\u8fd8\u9700\u8981\u8865\u8db3\u6392\u540d\u8303\u56f4\u4fe1\u606f\u3002"
    if task_spec.domain == "f1":
        return "\u6211\u53ef\u4ee5\u652f\u6301\u8fd9\u4e2a F1 \u8ffd\u8e2a\u4efb\u52a1\uff0c\u4f46\u8fd8\u9700\u8981\u8f66\u624b\u4fe1\u606f\u3002"
    if task_spec.domain == "flight_price":
        return "\u6211\u53ef\u4ee5\u652f\u6301\u8fd9\u4e2a\u673a\u7968\u4ef7\u683c\u4efb\u52a1\uff0c\u4f46\u822a\u7ebf\u4fe1\u606f\u8fd8\u4e0d\u5b8c\u6574\u3002"
    if task_spec.domain == "news":
        return "\u6211\u53ef\u4ee5\u652f\u6301\u8fd9\u4e2a\u65b0\u95fb\u4efb\u52a1\uff0c\u4f46\u8fd8\u9700\u8981\u4e3b\u9898\u5173\u952e\u8bcd\u3002"
    return "\u5728\u521b\u5efa proposal \u4e4b\u524d\uff0c\u6211\u8fd8\u9700\u8981\u66f4\u591a\u4fe1\u606f\u3002"


def _build_clarification_questions(domain: str, missing_slots: list[str]) -> list[str]:
    questions: list[str] = []
    for slot in missing_slots:
        if domain == "weather" and slot == "location_name":
            questions.append("你想追踪哪个城市或地点的天气？")
        elif domain == "github" and slot == "days":
            questions.append("你想查看最近几天或几周的 GitHub 热门项目？")
        elif domain == "f1" and slot == "driver_number":
            questions.append("你想追踪哪位 F1 车手？")
        elif domain == "flight_price" and slot == "origin":
            questions.append("出发地是哪里？")
        elif domain == "flight_price" and slot == "destination":
            questions.append("目的地是哪里？")
        elif domain == "flight_price" and slot == "departure_date":
            questions.append("出发日期是哪一天？")
        elif domain == "news" and slot == "keywords":
            questions.append("你想追踪哪个主题或关键词的新闻？")
    return questions or ["Please provide the missing task details."]


def _build_unsupported_message(task_spec, match_result: dict) -> str:
    if task_spec.domain == "sports":
        return "目前系统只支持天气、GitHub 热门仓库、F1 圈速数据和模拟机票价格追踪，暂不支持这类体育任务。"
    if task_spec.domain == "event_ticket":
        return "目前系统只支持天气、GitHub 热门仓库、F1 圈速数据和模拟机票价格追踪，暂不支持赛事门票价格追踪。"
    if task_spec.domain == "shopping_price":
        return "目前系统只支持天气、GitHub 热门仓库、F1 圈速数据和模拟机票价格追踪，暂不支持商品或食品价格追踪。"
    if task_spec.domain == "f1" and task_spec.metric_intent == "result_or_standing":
        return "当前 F1 connector 只支持圈速表现，不支持成绩、积分或 standings 追踪。"
    return (
        task_spec.unsupported_reason
        or match_result.get("reason")
        or "目前系统只支持天气、GitHub 热门仓库、F1 圈速数据和模拟机票价格追踪，暂不支持该类型任务。"
    )
