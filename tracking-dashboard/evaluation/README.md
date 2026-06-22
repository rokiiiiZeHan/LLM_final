# Evaluation

This directory contains offline evaluation scripts for the LLM Tracking Dashboard.

What this evaluation does:
- It does not train any model.
- It does not run embedding loss or embedding training.
- It does not create tracking cards.
- It does not execute page JavaScript.
- It does not expand `page_monitor` beyond public static HTML discovery.

## Planner Evaluation

`evaluate_planner.py` checks whether planner / parse-task output matches expected routing and intent:
- domain detection
- source strategy detection
- connector routing
- metric intent
- unsupported detection
- clarification detection
- page_monitor detection

Example:

```bash
python evaluation/evaluate_planner.py --mode internal
python evaluation/evaluate_planner.py --mode api --api-url http://127.0.0.1:8000
python evaluation/evaluate_planner.py --mode internal --use-live-llm
```

If `--use-live-llm` is passed without a valid DeepSeek key, the script does not fail. It marks live LLM evaluation as skipped and falls back to internal rule-based planning.

Output:
- `evaluation/results_planner.json`

## Page Monitor Evaluation

`evaluate_page_monitor.py` evaluates field discovery on local HTML fixtures only:
- candidate found rate
- top-1 hit rate
- normalized value accuracy
- metric type accuracy

Example:

```bash
python evaluation/evaluate_page_monitor.py
```

Output:
- `evaluation/results_page_monitor.json`

## Fixtures

HTML fixtures live in `evaluation/fixtures/` and are fully offline. They are suitable for report screenshots and repeatable demos.

## Report Usage

Recommended use in the course report:
- include the summary metrics from `results_planner.json`
- include the summary metrics from `results_page_monitor.json`
- include `failure_cases` as system limitations or future work
