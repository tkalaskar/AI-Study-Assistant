# PDF RAG Analytics Pipeline

This dbt project transforms PostgreSQL event tables from the PDF RAG chatbot into analytics marts for usage monitoring, retrieval evaluation, latency tracking, and feedback analysis.

## Run

Install dbt:

```bash
python -m pip install -r analytics/requirements.txt
```

Copy the example profile into your dbt profiles directory or adapt it:

```bash
cp analytics/profiles.example.yml ~/.dbt/profiles.yml
```

Run models and tests:

```bash
cd analytics
dbt run
dbt test
```

If your source tables are not in `public`, pass the source schema:

```bash
dbt run --vars '{"analytics_source_schema": "public"}'
```

## Source Tables

- `documents`
- `chat_messages`
- `retrieval_events`
- `llm_events`
- `user_feedback`

## Models

### daily_usage_summary

SQL: [models/marts/daily_usage_summary.sql](models/marts/daily_usage_summary.sql)

Purpose: Daily usage rollup for product activity, retrieval volume, LLM calls, latency, and feedback.

Grain: One row per `usage_date`.

Columns:

- `usage_date`
- `documents_uploaded`
- `pages_uploaded`
- `chunks_created`
- `active_documents`
- `conversations_started`
- `user_questions`
- `assistant_answers`
- `total_chat_messages`
- `retrieval_events`
- `retrieval_conversations`
- `avg_similarity_score`
- `avg_top_similarity_score`
- `avg_retrieved_chunks_per_conversation`
- `llm_calls`
- `avg_llm_latency_ms`
- `p95_llm_latency_ms`
- `feedback_count`
- `thumbs_up_count`
- `thumbs_down_count`
- `feedback_positive_rate`

Data quality tests:

- `usage_date` is not null and unique.
- Source tests catch null `document_id`, duplicate/null `message_id`, invalid similarity scores, and impossible latency values.

Example insights:

- Upload growth by day.
- Chat usage compared with document uploads.
- Days where retrieval quality drops while thumbs-down feedback rises.
- Daily latency spikes by LLM usage volume.

### document_usage_summary

SQL: [models/marts/document_usage_summary.sql](models/marts/document_usage_summary.sql)

Purpose: Document-level engagement and quality view for finding high-value or problematic PDFs.

Grain: One row per `document_id`.

Columns:

- `document_id`
- `filename`
- `uploaded_at`
- `page_count`
- `chunks_created`
- `file_size_bytes`
- `content_type`
- `conversations_started`
- `user_questions`
- `assistant_answers`
- `first_chat_at`
- `last_chat_at`
- `retrieval_events`
- `retrieval_conversations`
- `pages_retrieved`
- `avg_similarity_score`
- `avg_top_similarity_score`
- `avg_retrieved_chunks_per_conversation`
- `llm_calls`
- `avg_llm_latency_ms`
- `p95_llm_latency_ms`
- `feedback_count`
- `thumbs_up_count`
- `thumbs_down_count`
- `feedback_positive_rate`

Data quality tests:

- `document_id` is not null and unique.
- `filename` is not null.
- Source table checks catch null document IDs and invalid retrieval/latency records.

Example insights:

- Most-used PDFs.
- Documents with many questions but low retrieval similarity.
- Large PDFs that create many chunks but receive low engagement.
- Documents with negative feedback concentration.

### retrieval_quality_summary

SQL: [models/marts/retrieval_quality_summary.sql](models/marts/retrieval_quality_summary.sql)

Purpose: Retrieval quality monitoring by date and document, focused on coverage, similarity, and missing retrieval events.

Grain: One row per `usage_date` and `document_id`.

Columns:

- `usage_date`
- `document_id`
- `user_question_conversations`
- `retrieval_conversations`
- `missing_retrieval_conversations`
- `retrieved_chunks`
- `avg_chunks_per_query`
- `avg_pages_per_query`
- `avg_similarity_score`
- `avg_top_similarity_score`
- `low_similarity_chunks`

Data quality tests:

- `usage_date` and `document_id` are not null.
- `invalid_similarity_scores` fails when scores are outside `[0, 1]`.
- `missing_retrieval_events` warns when user-question conversations have no retrieval rows.

Example insights:

- Documents where retrieval fails to return context.
- Whether top-ranked chunks are becoming less relevant over time.
- Queries retrieving too few or too many chunks.
- Pages/documents that repeatedly produce low similarity scores.

### feedback_summary

SQL: [models/marts/feedback_summary.sql](models/marts/feedback_summary.sql)

Purpose: Feedback quality summary for user satisfaction and issue triage.

Grain: One row per `feedback_date` and `document_id`.

Columns:

- `feedback_date`
- `document_id`
- `feedback_count`
- `thumbs_up_count`
- `thumbs_down_count`
- `feedback_positive_rate`
- `comments_count`
- `avg_comment_length`
- `feedback_with_message_count`

Data quality tests:

- `feedback_date` and `document_id` are not null.
- Source tests validate feedback ratings are `up` or `down`.
- Source tests catch null document IDs.

Example insights:

- Documents with the lowest positive feedback rate.
- Whether comments accompany negative feedback.
- Feedback trends after retrieval or prompt changes.
- High-usage documents with little explicit feedback.

### latency_summary

SQL: [models/marts/latency_summary.sql](models/marts/latency_summary.sql)

Purpose: LLM performance monitoring by date, provider, and model.

Grain: One row per `usage_date`, `provider`, and `model_name`.

Columns:

- `usage_date`
- `provider`
- `model_name`
- `llm_calls`
- `avg_latency_ms`
- `p50_latency_ms`
- `p95_latency_ms`
- `min_latency_ms`
- `max_latency_ms`
- `slow_call_count`
- `impossible_latency_count`

Data quality tests:

- `usage_date`, `provider`, and `model_name` are not null.
- `impossible_latency_values` fails when latency is null, below 0 ms, or above 600,000 ms.

Example insights:

- Model/provider latency comparison.
- P95 latency trend after model changes.
- Slow-call volume by day.
- Detection of bad instrumentation or impossible latency events.

## Data Quality Tests

Source and singular tests cover:

- null `document_id`: [tests/null_document_id.sql](tests/null_document_id.sql)
- null `message_id`: [tests/null_message_id.sql](tests/null_message_id.sql)
- invalid similarity scores: [tests/invalid_similarity_scores.sql](tests/invalid_similarity_scores.sql)
- duplicate message IDs: [tests/duplicate_message_ids.sql](tests/duplicate_message_ids.sql)
- missing retrieval events: [tests/missing_retrieval_events.sql](tests/missing_retrieval_events.sql)
- impossible latency values: [tests/impossible_latency_values.sql](tests/impossible_latency_values.sql)

The missing retrieval events test is warning-level because no-context answers can be valid, but repeated warnings are still useful for retrieval monitoring.

## Dashboard Charts

Usage dashboard:

- Daily documents uploaded, user questions, assistant answers.
- Active documents and conversations over time.
- Uploads vs chat usage conversion.

Retrieval quality dashboard:

- Average top similarity score over time.
- Low-similarity chunks by document.
- Missing retrieval conversations by document/date.
- Average chunks per query.

Feedback dashboard:

- Feedback positive rate by document.
- Thumbs up/down trend.
- Negative feedback documents ranked by usage.
- Comments count over time.

Latency dashboard:

- Average, p50, and p95 latency by model.
- Slow-call count by date.
- Max latency outliers.
- LLM call volume vs p95 latency.

Document health dashboard:

- Top documents by user questions.
- Documents with high usage and low feedback positive rate.
- Documents with low retrieval similarity and high thumbs-down count.
- Pages retrieved per document as a proxy for context coverage.

