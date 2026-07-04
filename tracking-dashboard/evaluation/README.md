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

## Capability Retrieval Experiment

`evaluate_capability_retrieval.py` is an independent exploratory experiment for future connector and capability scaling. It is not connected to the main tracking-card flow, does not replace the DeepSeek Planner, and does not replace or bypass `CapabilityMatcher`.

The experiment checks whether sentence-transformer embedding retrieval can bring the expected capability into a top-k candidate set before a future planner decision. It reports top-1 accuracy, top-3 recall, top-5 recall, MRR, candidate reduction ratio, and an estimated prompt reduction ratio based on capability text length. The prompt reduction number is only a rough prompt-size estimate, not API billing proof.

The current version includes hard negative capabilities such as future sports, finance, shopping, news, and course-deadline capabilities. These hard negatives exist only in `capability_documents.json` for retrieval stress testing. They do not mean the current system supports those connectors, and they are not part of the real connector registry or runtime capability matcher.

Use this experiment as a restrained top-k retrieval feasibility analysis for a future setting with many more connectors and capabilities. A lower top-1 score after adding hard negatives is expected: related but similar capabilities can confuse pure embedding retrieval, so final routing still needs planner reasoning, schema validation, and capability gatekeeping.

This experiment does not train a model, fine-tune a model, call DeepSeek, or run embedding loss.

Example:

```bash
& "E:\2026semester\LLM_final\tracking-dashboard\backend\.venv\Scripts\python.exe" evaluation\evaluate_capability_retrieval.py --top-k 5 --output evaluation\results_capability_retrieval.json
```

Output:
- `evaluation/results_capability_retrieval.json`
- `evaluation/capability_retrieval_metrics.png`
- `evaluation/capability_retrieval_failures.csv`

## Fixtures

HTML fixtures live in `evaluation/fixtures/` and are fully offline. They are suitable for report screenshots and repeatable demos.

## Report Usage

Recommended use in the course report:
- include the summary metrics from `results_planner.json`
- include the summary metrics from `results_page_monitor.json`
- include `failure_cases` as system limitations or future work
