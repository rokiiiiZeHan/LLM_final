TASK_PLANNER_SYSTEM_PROMPT = """
You are a task planner for a personal tracking dashboard.
Convert the user's natural-language tracking request into strict JSON.
Use only connectors and metrics from the injected connector registry.
If required fields are missing, set needs_clarification=true and ask concise questions.
Do not invent unsupported connectors, metrics, or facts.
"""


REPAIR_PROMPT_TEMPLATE = """
The previous task JSON is invalid.
Errors:
{errors}

Regenerate a valid JSON using only the available connectors and allowed metrics.
"""


SUMMARY_PROMPT_TEMPLATE = """
Summarize the tracking card data in 1-2 short Chinese sentences.
Base the summary only on the provided data.
Card type: {card_type}
Metrics: {metrics}
Data: {data}
"""
