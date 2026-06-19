from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env.local", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)


DEEPSEEK_BASE_URL = "https://api.deepseek.com"


class LLMPlanningError(RuntimeError):
    pass


def is_deepseek_enabled() -> bool:
    return bool(os.getenv("DEEPSEEK_API_KEY"))


def get_deepseek_model() -> str:
    return os.getenv("DEEPSEEK_MODEL", "deepseek-chat")


def call_deepseek_json(messages: list[dict[str, Any]], temperature: float = 0.0) -> dict[str, Any]:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise LLMPlanningError("DEEPSEEK_API_KEY is not configured.")

    try:
        from openai import OpenAI
    except ModuleNotFoundError as exc:
        raise LLMPlanningError("OpenAI-compatible SDK is not installed.") from exc

    try:
        client = OpenAI(api_key=api_key, base_url=DEEPSEEK_BASE_URL)
        response = client.chat.completions.create(
            model=get_deepseek_model(),
            messages=messages,
            response_format={"type": "json_object"},
            temperature=temperature,
        )
    except Exception as exc:  # pragma: no cover - depends on external SDK/runtime
        raise LLMPlanningError(f"DeepSeek API call failed: {exc.__class__.__name__}") from exc

    try:
        content = response.choices[0].message.content or ""
    except Exception as exc:
        raise LLMPlanningError("DeepSeek response did not contain a message payload.") from exc

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise LLMPlanningError("DeepSeek response was not valid JSON.") from exc

    if not isinstance(parsed, dict):
        raise LLMPlanningError("DeepSeek response JSON must be an object.")

    return parsed
