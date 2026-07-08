from pathlib import Path

from evals.run_rag_eval import (
    EvalExample,
    answer_summary_term_recall,
    contains_page_citation,
    latency_statistics,
    load_dataset,
    load_feedback_summary,
    score_chat_response,
    summarize_results,
)


def test_load_dataset_validates_required_shape(tmp_path: Path) -> None:
    dataset_path = tmp_path / "dataset.jsonl"
    dataset_path.write_text(
        (
            '{"document_id":"doc_1","question":"What is indexing?",'
            '"expected_answer_summary":"Indexes speed lookup.",'
            '"expected_pages":[8]}\n'
        ),
        encoding="utf-8",
    )

    examples = load_dataset(dataset_path)

    assert examples == [
        EvalExample(
            document_id="doc_1",
            question="What is indexing?",
            expected_answer_summary="Indexes speed lookup.",
            expected_pages=[8],
        )
    ]


def test_scores_retrieval_answer_citation_and_similarity() -> None:
    example = EvalExample(
        document_id="doc_3nf",
        question="What does third normal form require?",
        expected_answer_summary=(
            "Third normal form removes transitive dependencies from non-key attributes."
        ),
        expected_pages=[5],
    )
    response = {
        "answer": (
            "Third normal form removes transitive dependencies from non-key "
            "attributes (page 5)."
        ),
        "sources": [
            {
                "page_number": 5,
                "text_preview": "Third normal form removes transitive dependencies.",
                "similarity_score": 0.82,
            },
            {
                "page_number": 6,
                "text_preview": "Boyce-Codd normal form...",
                "similarity_score": 0.72,
            },
        ],
    }

    result = score_chat_response(example, response, latency_ms=123.456)

    assert result.expected_page_hit is True
    assert result.average_similarity_score == 0.77
    assert result.answer_contains_citation is True
    assert result.expected_page_cited is True
    assert result.answer_summary_term_recall == 1.0
    assert result.hallucination_risk_score == 0.0
    assert result.latency_ms == 123.46


def test_scores_missing_context_not_found_response() -> None:
    example = EvalExample(
        document_id="doc_3nf",
        question="What is the instructor's personal phone number?",
        expected_answer_summary="Not found in the PDF context.",
        expected_pages=[],
    )
    response = {
        "answer": "I could not find an answer in the retrieved PDF context.",
        "sources": [],
    }

    result = score_chat_response(example, response, latency_ms=12)

    assert result.expected_page_hit is None
    assert result.not_found_when_context_missing is True
    assert result.hallucination_risk_score == 0.0
    assert result.answer_summary_term_recall is None


def test_flags_hallucination_risk_when_missing_context_gets_answer() -> None:
    example = EvalExample(
        document_id="doc_3nf",
        question="What is the instructor's personal phone number?",
        expected_answer_summary="Not found in the PDF context.",
        expected_pages=[],
    )
    response = {
        "answer": "The instructor's personal phone number is 555-0100.",
        "sources": [],
    }

    result = score_chat_response(example, response, latency_ms=12)

    assert result.not_found_when_context_missing is False
    assert result.hallucination_risk_score == 1.0


def test_summarizes_rates_and_latency() -> None:
    positive = score_chat_response(
        EvalExample("doc", "Question?", "Expected answer", [2]),
        {
            "answer": "The answer is shown on page 2.",
            "sources": [{"page_number": 2, "similarity_score": 0.9}],
        },
        latency_ms=100,
    )
    negative = score_chat_response(
        EvalExample("doc", "Missing?", "Not found in the PDF context.", []),
        {
            "answer": "I could not find an answer in the retrieved PDF context.",
            "sources": [],
        },
        latency_ms=300,
    )

    summary = summarize_results([positive, negative])

    assert summary["retrieval"]["expected_page_hit_rate"] == 1.0
    assert summary["citation_quality"]["answer_citation_rate"] == 0.5
    assert summary["missing_context"]["not_found_success_rate"] == 1.0
    assert summary["latency"]["mean_ms"] == 200.0
    assert summary["latency"]["p50_ms"] == 200.0
    assert summary["latency"]["p95_ms"] == 290.0


def test_feedback_summary_counts_ratings_without_full_comments(tmp_path: Path) -> None:
    feedback_path = tmp_path / "feedback.jsonl"
    feedback_path.write_text(
        (
            '{"rating":"up","comment":"Helpful"}\n'
            '{"rating":"down","comment":"Too vague"}\n'
            '{"rating":"up"}\n'
        ),
        encoding="utf-8",
    )

    summary = load_feedback_summary(feedback_path)

    assert summary == {
        "available": True,
        "feedback_count": 3,
        "thumbs_up": 2,
        "thumbs_down": 1,
        "thumbs_up_rate": 0.6667,
        "comment_count": 2,
    }


def test_text_metric_helpers() -> None:
    assert contains_page_citation("See page 12.")
    assert contains_page_citation("See p. 12.", page_number=12)
    assert contains_page_citation("See [12].", page_number=12)
    assert answer_summary_term_recall("Indexes speed lookup", "Indexes speed lookup") == 1.0
    assert latency_statistics([100, 200, 300])["p95_ms"] == 290.0
