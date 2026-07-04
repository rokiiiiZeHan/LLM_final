from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "evaluation"
DEFAULT_DOCS_PATH = EVAL_DIR / "capability_documents.json"
DEFAULT_GOLD_PATH = EVAL_DIR / "capability_retrieval_gold.json"
DEFAULT_OUTPUT_PATH = EVAL_DIR / "results_capability_retrieval.json"
DEFAULT_FAILURES_PATH = EVAL_DIR / "capability_retrieval_failures.csv"
DEFAULT_CHART_PATH = EVAL_DIR / "capability_retrieval_metrics.png"
DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

MPL_CONFIG_DIR = EVAL_DIR / ".matplotlib"
MPL_CONFIG_DIR.mkdir(exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPL_CONFIG_DIR))
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(ROOT / ".cache" / "sentence-transformers"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate embedding-based capability retrieval.")
    parser.add_argument("--documents", default=str(DEFAULT_DOCS_PATH))
    parser.add_argument("--gold", default=str(DEFAULT_GOLD_PATH))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_PATH))
    parser.add_argument("--failures-output", default=str(DEFAULT_FAILURES_PATH))
    parser.add_argument("--chart-output", default=str(DEFAULT_CHART_PATH))
    args = parser.parse_args()

    if args.top_k <= 0:
        raise SystemExit("--top-k must be greater than 0")

    documents = read_json_list(Path(args.documents))
    gold_cases = read_json_list(Path(args.gold))
    validate_documents(documents)
    validate_gold_cases(gold_cases, documents)

    model = load_sentence_transformer(args.model)
    capability_texts = [capability_to_text(document) for document in documents]
    capability_embeddings = encode_texts(model, capability_texts)

    raw_queries = [case["query"] for case in gold_cases]
    normalized_queries = [normalize_query(query) for query in raw_queries]
    raw_embeddings = encode_texts(model, raw_queries)
    normalized_embeddings = encode_texts(model, normalized_queries)

    cases = []
    raw_evaluations = []
    normalized_evaluations = []
    for index, case in enumerate(gold_cases):
        raw_result = evaluate_single_query(
            query_embedding=raw_embeddings[index],
            expected_capability_id=case["expected_capability_id"],
            documents=documents,
            capability_embeddings=capability_embeddings,
            top_k=args.top_k,
        )
        normalized_result = evaluate_single_query(
            query_embedding=normalized_embeddings[index],
            expected_capability_id=case["expected_capability_id"],
            documents=documents,
            capability_embeddings=capability_embeddings,
            top_k=args.top_k,
        )
        raw_evaluations.append(raw_result)
        normalized_evaluations.append(normalized_result)
        cases.append(
            {
                "id": case["id"],
                "query": case["query"],
                "normalized_query": normalized_queries[index],
                "expected_capability_id": case["expected_capability_id"],
                "expected_connector": case.get("expected_connector"),
                "expected_metric_intent": case.get("expected_metric_intent"),
                "category": case.get("category"),
                "raw": raw_result,
                "normalized": normalized_result,
            }
        )

    full_text_length = sum(len(text) for text in capability_texts)
    raw_summary = build_summary(
        evaluations=raw_evaluations,
        cases=gold_cases,
        total_capabilities=len(documents),
        top_k=args.top_k,
        full_text_length=full_text_length,
    )
    normalized_summary = build_summary(
        evaluations=normalized_evaluations,
        cases=gold_cases,
        total_capabilities=len(documents),
        top_k=args.top_k,
        full_text_length=full_text_length,
    )

    payload = {
        "model": args.model,
        "top_k": args.top_k,
        "summary": {
            "raw": raw_summary,
            "normalized": normalized_summary,
        },
        "cases": cases,
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_failures_csv(Path(args.failures_output), cases)
    plot_metrics(Path(args.chart_output), raw_summary, normalized_summary)
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))


def read_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Required evaluation file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list")
    return data


def validate_documents(documents: list[dict[str, Any]]) -> None:
    seen = set()
    required_fields = {
        "capability_id",
        "connector",
        "domain",
        "object_type",
        "operation",
        "metric_intent",
        "description",
        "examples",
        "required_slots",
        "supported",
    }
    for document in documents:
        missing = required_fields - set(document)
        if missing:
            raise ValueError(f"Capability document is missing fields {sorted(missing)}: {document}")
        capability_id = document["capability_id"]
        if capability_id in seen:
            raise ValueError(f"Duplicate capability_id: {capability_id}")
        seen.add(capability_id)


def validate_gold_cases(gold_cases: list[dict[str, Any]], documents: list[dict[str, Any]]) -> None:
    capability_ids = {document["capability_id"] for document in documents}
    for case in gold_cases:
        expected = case.get("expected_capability_id")
        if expected not in capability_ids:
            raise ValueError(f"Gold case {case.get('id')} expects unknown capability_id: {expected}")


def load_sentence_transformer(model_name: str) -> Any:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise SystemExit(
            "Missing dependency: sentence-transformers.\n"
            "Install it in the project venv, not system Python:\n"
            "& 'E:\\2026semester\\LLM_final\\tracking-dashboard\\backend\\.venv\\Scripts\\python.exe' "
            "-m pip install sentence-transformers"
        ) from exc

    try:
        return SentenceTransformer(model_name)
    except Exception as exc:
        raise SystemExit(
            f"Failed to load embedding model '{model_name}'. "
            "If this is the first run, the model download may have failed. "
            "Check network access and make sure downloaded model cache files are not committed to git.\n"
            f"Original error: {exc}"
        ) from exc


def encode_texts(model: Any, texts: list[str]) -> list[list[float]]:
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [list(map(float, vector)) for vector in embeddings]


def capability_to_text(document: dict[str, Any]) -> str:
    examples = "; ".join(document.get("examples", []))
    required_slots = ", ".join(document.get("required_slots", []))
    supported = "supported" if document.get("supported", True) else "unsupported"
    return (
        f"Capability: {document['capability_id']}. "
        f"Connector: {document['connector']}. "
        f"Domain: {document['domain']}. "
        f"Object type: {document['object_type']}. "
        f"Operation: {document['operation']}. "
        f"Metric intent: {document['metric_intent']}. "
        f"Support status: {supported}. "
        f"Output data kind: {document.get('output_data_kind')}. "
        f"Required slots: {required_slots}. "
        f"Description: {document['description']} "
        f"Examples: {examples}"
    )


def normalize_query(query: str) -> str:
    replacements = [
        (r"https?://\S+", "<URL>"),
        (r"\b(bitcoin|btc)\b|比特币", "<CRYPTO_ASSET>"),
        (r"\biphone\b", "<PRODUCT>"),
        (r"\bapple\b", "<COMPANY>"),
        (r"\b(lakers|football)\b", "<SPORT_ENTITY>"),
        (r"\b(charles\s+leclerc|leclerc)\b|勒克莱尔", "<F1_DRIVER>"),
        (r"\b(max\s+verstappen|verstappen)\b|维斯塔潘", "<F1_DRIVER>"),
        (r"\b(lewis\s+hamilton|hamilton)\b|汉密尔顿", "<F1_DRIVER>"),
        (r"\b(mercedes-amg|mercedes)\b|梅赛德斯|奔驰", "<F1_CONSTRUCTOR>"),
        (r"\b(ferrari)\b|法拉利", "<F1_CONSTRUCTOR>"),
        (r"\b(mclaren)\b|迈凯伦", "<F1_CONSTRUCTOR>"),
        (r"\b(red\s+bull)\b|红牛", "<F1_CONSTRUCTOR>"),
        (r"\bNBA\b", "<SPORT_LEAGUE>"),
    ]
    normalized = query
    for pattern, replacement in replacements:
        normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
    return normalized


def evaluate_single_query(
    query_embedding: list[float],
    expected_capability_id: str,
    documents: list[dict[str, Any]],
    capability_embeddings: list[list[float]],
    top_k: int,
) -> dict[str, Any]:
    scored = []
    for document, capability_embedding in zip(documents, capability_embeddings):
        scored.append(
            {
                "document": document,
                "score": cosine_similarity(query_embedding, capability_embedding),
            }
        )
    scored.sort(key=lambda row: row["score"], reverse=True)

    rank = None
    for index, row in enumerate(scored, start=1):
        if row["document"]["capability_id"] == expected_capability_id:
            rank = index
            break

    top_results = []
    for row in scored[:top_k]:
        document = row["document"]
        top_results.append(
            {
                "capability_id": document["capability_id"],
                "connector": document["connector"],
                "metric_intent": document["metric_intent"],
                "score": round(row["score"], 6),
            }
        )

    return {
        "rank": rank,
        "top_k": top_results,
        "top1_correct": rank == 1,
        "top3_hit": rank is not None and rank <= min(3, top_k),
        "top5_hit": rank is not None and rank <= min(5, top_k),
    }


def cosine_similarity(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def build_summary(
    evaluations: list[dict[str, Any]],
    cases: list[dict[str, Any]],
    total_capabilities: int,
    top_k: int,
    full_text_length: int,
) -> dict[str, Any]:
    total_cases = len(evaluations)
    top1 = sum(1 for result in evaluations if result["top1_correct"])
    top3 = sum(1 for result in evaluations if result["top3_hit"])
    top5 = sum(1 for result in evaluations if result["top5_hit"])
    reciprocal_ranks = [
        0.0 if result["rank"] is None else 1.0 / float(result["rank"])
        for result in evaluations
    ]
    selected_text_estimate = full_text_length * min(top_k, total_capabilities) / total_capabilities
    return {
        "total_cases": total_cases,
        "total_capabilities": total_capabilities,
        "top1_accuracy": ratio(top1, total_cases),
        "top3_recall": ratio(top3, total_cases),
        "top5_recall": ratio(top5, total_cases),
        "mrr": round(sum(reciprocal_ranks) / total_cases, 4) if total_cases else 0.0,
        "candidate_reduction_ratio": round(1.0 - min(top_k, total_capabilities) / total_capabilities, 4),
        "estimated_prompt_reduction_ratio": round(1.0 - selected_text_estimate / full_text_length, 4)
        if full_text_length
        else 0.0,
        "failure_cases": [
            cases[index]["id"]
            for index, result in enumerate(evaluations)
            if not result["top5_hit"]
        ],
    }


def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def write_failures_csv(path: Path, cases: list[dict[str, Any]]) -> None:
    rows = []
    for case in cases:
        raw_failed = not case["raw"]["top1_correct"] or not case["raw"]["top5_hit"]
        normalized_failed = not case["normalized"]["top1_correct"] or not case["normalized"]["top5_hit"]
        if raw_failed or normalized_failed:
            rows.append(
                {
                    "id": case["id"],
                    "category": case.get("category"),
                    "query": case["query"],
                    "normalized_query": case["normalized_query"],
                    "expected_capability_id": case["expected_capability_id"],
                    "raw_rank": case["raw"]["rank"],
                    "raw_top1": case["raw"]["top_k"][0]["capability_id"] if case["raw"]["top_k"] else "",
                    "normalized_rank": case["normalized"]["rank"],
                    "normalized_top1": case["normalized"]["top_k"][0]["capability_id"]
                    if case["normalized"]["top_k"]
                    else "",
                }
            )

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "id",
                "category",
                "query",
                "normalized_query",
                "expected_capability_id",
                "raw_rank",
                "raw_top1",
                "normalized_rank",
                "normalized_top1",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def plot_metrics(path: Path, raw_summary: dict[str, Any], normalized_summary: dict[str, Any]) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit(
            "Missing dependency: matplotlib. Install it in the project venv before running this evaluation."
        ) from exc

    metrics = ["top1_accuracy", "top3_recall", "top5_recall", "mrr"]
    labels = ["Top-1", "Top-3", "Top-5", "MRR"]
    raw_values = [float(raw_summary[metric]) for metric in metrics]
    normalized_values = [float(normalized_summary[metric]) for metric in metrics]
    x_positions = list(range(len(metrics)))
    width = 0.34

    plt.figure(figsize=(9.6, 5.6))
    plt.bar([x - width / 2 for x in x_positions], raw_values, width, label="Raw", color="#74a9cf")
    plt.bar(
        [x + width / 2 for x in x_positions],
        normalized_values,
        width,
        label="Normalized",
        color="#fdae6b",
    )

    for index, value in enumerate(raw_values):
        plt.text(index - width / 2, value + 0.015, f"{value:.3f}", ha="center", va="bottom", fontsize=9)
    for index, value in enumerate(normalized_values):
        plt.text(index + width / 2, value + 0.015, f"{value:.3f}", ha="center", va="bottom", fontsize=9)

    plt.ylim(0, 1.08)
    plt.ylabel("Score")
    plt.title("Embedding Capability Retrieval Evaluation")
    plt.xticks(x_positions, labels)
    plt.grid(axis="y", alpha=0.18, linewidth=0.8)
    plt.legend(frameon=False)
    plt.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(path, dpi=220)
    plt.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
