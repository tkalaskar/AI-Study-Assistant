from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any


DEFAULT_DATASET_PATH = Path("evals/data/rag_eval_dataset.jsonl")
DEFAULT_OUTPUT_PATH = Path("evals/runs/latest_eval.json")
NOT_FOUND_PHRASES = (
    "not found",
    "could not find",
    "cannot find",
    "not in the pdf",
    "not in the document",
    "does not contain",
    "do not have enough context",
    "not enough context",
    "not provided in the context",
    "not available in the retrieved",
)
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "into",
    "is",
    "it",
    "of",
    "on",
    "or",
    "so",
    "that",
    "the",
    "to",
    "usually",
    "with",
}


@dataclass(frozen=True)
class EvalExample:
    document_id: str
    question: str
    expected_answer_summary: str
    expected_pages: list[int]

    @property
    def expects_not_found(self) -> bool:
        summary = self.expected_answer_summary.lower()
        return not self.expected_pages or any(
            phrase in summary for phrase in NOT_FOUND_PHRASES
        )


@dataclass
class EvalResult:
    document_id: str
    question: str
    expected_pages: list[int]
    expected_page_hit: bool | None
    average_similarity_score: float | None
    answer_contains_citation: bool
    expected_page_cited: bool | None
    not_found_when_context_missing: bool | None
    answer_summary_term_recall: float | None
    hallucination_risk_score: float
    latency_ms: float
    source_count: int
    error: str | None = None


def load_dataset(path: Path) -> list[EvalExample]:
    examples: list[EvalExample] = []

    with path.open("r", encoding="utf-8") as dataset_file:
        for line_number, line in enumerate(dataset_file, start=1):
            stripped_line = line.strip()
            if not stripped_line:
                continue

            record = json.loads(stripped_line)
            examples.append(_parse_example(record, line_number))

    if not examples:
        raise ValueError(f"Evaluation dataset is empty: {path}")

    return examples


def call_chat_api(
    *,
    base_url: str,
    example: EvalExample,
    top_k: int,
    timeout_seconds: float,
) -> tuple[dict[str, Any], float]:
    payload = {
        "document_id": example.document_id,
        "question": example.question,
        "top_k": top_k,
    }
    request = urllib.request.Request(
        url=f"{base_url.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    start_time = perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach chat API: {exc.reason}") from exc

    latency_ms = (perf_counter() - start_time) * 1000
    parsed_body = json.loads(body)
    if not isinstance(parsed_body, dict):
        raise RuntimeError("Chat API returned a non-object JSON response.")

    return parsed_body, latency_ms


def score_chat_response(
    example: EvalExample,
    response: dict[str, Any],
    latency_ms: float,
) -> EvalResult:
    answer = str(response.get("answer", ""))
    raw_sources = response.get("sources", [])
    sources = raw_sources if isinstance(raw_sources, list) else []
    source_pages = _source_pages(sources)
    similarity_scores = _similarity_scores(sources)

    expected_page_hit = (
        None
        if not example.expected_pages
        else bool(set(example.expected_pages).intersection(source_pages))
    )
    average_similarity_score = (
        round(statistics.fmean(similarity_scores), 4) if similarity_scores else None
    )
    answer_contains_citation = contains_page_citation(answer)
    expected_page_cited = (
        None
        if not example.expected_pages
        else any(contains_page_citation(answer, page) for page in example.expected_pages)
    )
    not_found_when_context_missing = (
        contains_not_found_phrase(answer) if example.expects_not_found else None
    )
    term_recall = (
        None
        if example.expects_not_found
        else answer_summary_term_recall(answer, example.expected_answer_summary)
    )

    return EvalResult(
        document_id=example.document_id,
        question=example.question,
        expected_pages=example.expected_pages,
        expected_page_hit=expected_page_hit,
        average_similarity_score=average_similarity_score,
        answer_contains_citation=answer_contains_citation,
        expected_page_cited=expected_page_cited,
        not_found_when_context_missing=not_found_when_context_missing,
        answer_summary_term_recall=term_recall,
        hallucination_risk_score=hallucination_risk_score(
            expects_not_found=example.expects_not_found,
            answer=answer,
            source_count=len(sources),
            expected_page_hit=expected_page_hit,
            answer_contains_citation=answer_contains_citation,
        ),
        latency_ms=round(latency_ms, 2),
        source_count=len(sources),
    )


def score_api_error(
    example: EvalExample,
    *,
    error: str,
    latency_ms: float,
) -> EvalResult:
    return EvalResult(
        document_id=example.document_id,
        question=example.question,
        expected_pages=example.expected_pages,
        expected_page_hit=False if example.expected_pages else None,
        average_similarity_score=None,
        answer_contains_citation=False,
        expected_page_cited=False if example.expected_pages else None,
        not_found_when_context_missing=False if example.expects_not_found else None,
        answer_summary_term_recall=None,
        hallucination_risk_score=1.0,
        latency_ms=round(latency_ms, 2),
        source_count=0,
        error=error,
    )


def summarize_results(results: list[EvalResult]) -> dict[str, Any]:
    return {
        "num_examples": len(results),
        "num_errors": sum(1 for result in results if result.error),
        "retrieval": {
            "expected_page_hit_rate": _mean_bool(
                result.expected_page_hit for result in results
            ),
            "mean_similarity_score": _mean_optional(
                result.average_similarity_score for result in results
            ),
            "mean_sources_returned": round(
                statistics.fmean(result.source_count for result in results), 4
            ),
        },
        "answer_quality": {
            "mean_expected_summary_term_recall": _mean_optional(
                result.answer_summary_term_recall for result in results
            ),
        },
        "citation_quality": {
            "answer_citation_rate": _mean_bool(
                result.answer_contains_citation for result in results
            ),
            "expected_page_citation_rate": _mean_bool(
                result.expected_page_cited for result in results
            ),
        },
        "missing_context": {
            "not_found_success_rate": _mean_bool(
                result.not_found_when_context_missing for result in results
            ),
        },
        "hallucination_risk": {
            "mean_risk_score": _mean_optional(
                result.hallucination_risk_score for result in results
            ),
            "high_risk_rate": _mean_bool(
                result.hallucination_risk_score >= 0.7 for result in results
            ),
        },
        "latency": latency_statistics([result.latency_ms for result in results]),
    }


def load_feedback_summary(feedback_path: Path | None) -> dict[str, Any]:
    if feedback_path is None:
        return {
            "available": False,
            "feedback_count": 0,
            "thumbs_up": 0,
            "thumbs_down": 0,
            "thumbs_up_rate": None,
            "comment_count": 0,
        }

    thumbs_up = 0
    thumbs_down = 0
    comment_count = 0
    with feedback_path.open("r", encoding="utf-8") as feedback_file:
        for line in feedback_file:
            stripped_line = line.strip()
            if not stripped_line:
                continue

            record = json.loads(stripped_line)
            rating = str(record.get("rating", "")).lower()
            if rating == "up":
                thumbs_up += 1
            elif rating == "down":
                thumbs_down += 1

            comment = record.get("comment")
            if isinstance(comment, str) and comment.strip():
                comment_count += 1

    feedback_count = thumbs_up + thumbs_down
    thumbs_up_rate = (
        round(thumbs_up / feedback_count, 4) if feedback_count else None
    )
    return {
        "available": True,
        "feedback_count": feedback_count,
        "thumbs_up": thumbs_up,
        "thumbs_down": thumbs_down,
        "thumbs_up_rate": thumbs_up_rate,
        "comment_count": comment_count,
    }


def latency_statistics(latencies_ms: list[float]) -> dict[str, float | None]:
    if not latencies_ms:
        return {
            "mean_ms": None,
            "p50_ms": None,
            "p95_ms": None,
            "min_ms": None,
            "max_ms": None,
        }

    sorted_latencies = sorted(latencies_ms)
    return {
        "mean_ms": round(statistics.fmean(sorted_latencies), 2),
        "p50_ms": round(_percentile(sorted_latencies, 50), 2),
        "p95_ms": round(_percentile(sorted_latencies, 95), 2),
        "min_ms": round(sorted_latencies[0], 2),
        "max_ms": round(sorted_latencies[-1], 2),
    }


def contains_page_citation(answer: str, page_number: int | None = None) -> bool:
    if page_number is None:
        return bool(
            re.search(r"\bpage\s+\d+\b|\bp\.?\s*\d+\b|\[\s*\d+\s*\]", answer, re.I)
        )

    escaped_page = re.escape(str(page_number))
    return bool(
        re.search(
            rf"\bpage\s+{escaped_page}\b|\bp\.?\s*{escaped_page}\b|\[\s*{escaped_page}\s*\]",
            answer,
            re.I,
        )
    )


def contains_not_found_phrase(answer: str) -> bool:
    lowered_answer = answer.lower()
    return any(phrase in lowered_answer for phrase in NOT_FOUND_PHRASES)


def answer_summary_term_recall(answer: str, expected_summary: str) -> float | None:
    expected_terms = _content_terms(expected_summary)
    if not expected_terms:
        return None

    answer_terms = _content_terms(answer)
    return round(len(expected_terms.intersection(answer_terms)) / len(expected_terms), 4)


def hallucination_risk_score(
    *,
    expects_not_found: bool,
    answer: str,
    source_count: int,
    expected_page_hit: bool | None,
    answer_contains_citation: bool,
) -> float:
    if expects_not_found and not contains_not_found_phrase(answer):
        return 1.0

    if source_count == 0 and not contains_not_found_phrase(answer):
        return 1.0

    if expected_page_hit is False and not contains_not_found_phrase(answer):
        return 0.7

    if source_count > 0 and not answer_contains_citation:
        return 0.3

    return 0.0


def run_evaluation(
    *,
    dataset_path: Path,
    base_url: str,
    top_k: int,
    chunk_size: int | None,
    embedding_model: str | None,
    llm_model: str | None,
    timeout_seconds: float,
    feedback_path: Path | None,
) -> dict[str, Any]:
    examples = load_dataset(dataset_path)
    results: list[EvalResult] = []

    for example in examples:
        start_time = perf_counter()
        try:
            response, latency_ms = call_chat_api(
                base_url=base_url,
                example=example,
                top_k=top_k,
                timeout_seconds=timeout_seconds,
            )
            results.append(score_chat_response(example, response, latency_ms))
        except RuntimeError as exc:
            latency_ms = (perf_counter() - start_time) * 1000
            results.append(
                score_api_error(example, error=str(exc), latency_ms=latency_ms)
            )

    metrics = summarize_results(results)
    metrics["user_feedback"] = load_feedback_summary(feedback_path)

    params = {
        "base_url": base_url,
        "dataset_path": str(dataset_path),
        "top_k": top_k,
        "chunk_size": chunk_size,
        "embedding_model": embedding_model,
        "llm_model": llm_model,
        "feedback_path": str(feedback_path) if feedback_path else None,
    }
    return {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "params": params,
        "metrics": metrics,
        "results": [asdict(result) for result in results],
    }


def write_summary(summary: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")


def log_to_mlflow(
    *,
    summary: dict[str, Any],
    output_path: Path,
    experiment_name: str,
    run_name: str | None,
) -> None:
    try:
        import mlflow
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "MLflow is not installed. Install it with `pip install -r evals/requirements.txt`."
        ) from exc

    mlflow.set_experiment(experiment_name)
    with mlflow.start_run(run_name=run_name):
        for key, value in summary["params"].items():
            if value is not None:
                mlflow.log_param(key, value)

        for metric_name, metric_value in _flatten_metrics(summary["metrics"]).items():
            if isinstance(metric_value, (int, float)) and not isinstance(
                metric_value, bool
            ):
                mlflow.log_metric(metric_name, metric_value)

        mlflow.log_artifact(str(output_path))


def _parse_example(record: dict[str, Any], line_number: int) -> EvalExample:
    required_fields = {
        "document_id",
        "question",
        "expected_answer_summary",
        "expected_pages",
    }
    missing_fields = required_fields - set(record)
    if missing_fields:
        missing = ", ".join(sorted(missing_fields))
        raise ValueError(f"Line {line_number} is missing required fields: {missing}")

    expected_pages = record["expected_pages"]
    if not isinstance(expected_pages, list) or not all(
        isinstance(page, int) and page > 0 for page in expected_pages
    ):
        raise ValueError(
            f"Line {line_number} expected_pages must be a list of positive integers."
        )

    return EvalExample(
        document_id=str(record["document_id"]).strip(),
        question=str(record["question"]).strip(),
        expected_answer_summary=str(record["expected_answer_summary"]).strip(),
        expected_pages=expected_pages,
    )


def _flatten_metrics(
    metrics: dict[str, Any],
    prefix: str = "",
) -> dict[str, int | float | None]:
    flattened: dict[str, int | float | None] = {}
    for key, value in metrics.items():
        metric_name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flattened.update(_flatten_metrics(value, metric_name))
        elif value is None or isinstance(value, (int, float)):
            flattened[metric_name] = value

    return flattened


def _source_pages(sources: list[Any]) -> set[int]:
    pages: set[int] = set()
    for source in sources:
        if not isinstance(source, dict):
            continue
        page_number = source.get("page_number")
        if isinstance(page_number, int):
            pages.add(page_number)

    return pages


def _similarity_scores(sources: list[Any]) -> list[float]:
    scores: list[float] = []
    for source in sources:
        if not isinstance(source, dict):
            continue
        score = source.get("similarity_score")
        if isinstance(score, (int, float)):
            scores.append(float(score))

    return scores


def _content_terms(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) > 2 and token not in STOPWORDS
    }


def _mean_bool(values: Any) -> float | None:
    filtered_values = [value for value in values if value is not None]
    if not filtered_values:
        return None

    return round(
        statistics.fmean(1.0 if bool(value) else 0.0 for value in filtered_values),
        4,
    )


def _mean_optional(values: Any) -> float | None:
    filtered_values = [float(value) for value in values if value is not None]
    if not filtered_values:
        return None

    return round(statistics.fmean(filtered_values), 4)


def _percentile(sorted_values: list[float], percentile: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]

    rank = (len(sorted_values) - 1) * percentile / 100
    lower_index = math.floor(rank)
    upper_index = math.ceil(rank)
    if lower_index == upper_index:
        return sorted_values[int(rank)]

    lower_value = sorted_values[lower_index]
    upper_value = sorted_values[upper_index]
    weight = rank - lower_index
    return lower_value + (upper_value - lower_value) * weight


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an evaluation set against the PDF RAG chat endpoint."
    )
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--chunk-size", type=int, default=None)
    parser.add_argument(
        "--embedding-model",
        default=os.getenv("OPENAI_EMBEDDING_MODEL") or os.getenv("EMBEDDING_PROVIDER"),
    )
    parser.add_argument(
        "--llm-model",
        default=os.getenv("OPENAI_CHAT_MODEL") or os.getenv("LLM_PROVIDER"),
    )
    parser.add_argument("--feedback-jsonl", type=Path, default=None)
    parser.add_argument("--timeout-seconds", type=float, default=60)
    parser.add_argument("--use-mlflow", action="store_true")
    parser.add_argument("--mlflow-experiment", default="pdf-rag-evaluation")
    parser.add_argument("--run-name", default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = run_evaluation(
        dataset_path=args.dataset,
        base_url=args.base_url,
        top_k=args.top_k,
        chunk_size=args.chunk_size,
        embedding_model=args.embedding_model,
        llm_model=args.llm_model,
        timeout_seconds=args.timeout_seconds,
        feedback_path=args.feedback_jsonl,
    )
    write_summary(summary, args.output)

    if args.use_mlflow:
        log_to_mlflow(
            summary=summary,
            output_path=args.output,
            experiment_name=args.mlflow_experiment,
            run_name=args.run_name,
        )

    print(json.dumps(summary, indent=2))
    print(f"\nSaved evaluation summary to {args.output}")


if __name__ == "__main__":
    main()
