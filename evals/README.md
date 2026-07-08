# RAG Evaluation Framework

This folder contains a small offline evaluation set and a runner that calls the
live `POST /api/chat` endpoint.

## Dataset

`evals/data/rag_eval_dataset.jsonl` uses one JSON object per question:

- `document_id`: document to query
- `question`: user question
- `expected_answer_summary`: short reference answer or "not found" expectation
- `expected_pages`: page numbers that should appear in retrieved sources

The sample IDs are placeholders. Replace them with document IDs from PDFs you
have uploaded and indexed locally before running the evaluation.

## Metrics

The runner calculates:

- Retrieval quality: expected page hit rate, average similarity score, source count
- Answer quality: expected-summary term recall
- Citation quality: whether answers cite pages, and whether expected pages are cited
- Latency: mean, p50, p95, min, and max API latency
- User feedback: optional thumbs-up/down summary from a JSONL export
- Hallucination risk: heuristic score for unsupported answers
- Missing context: whether unavailable answers say "not found"

## Run

Start the backend first, then run:

```bash
.venv/bin/python -m evals.run_rag_eval \
  --base-url http://localhost:8000 \
  --dataset evals/data/rag_eval_dataset.jsonl \
  --top-k 5 \
  --chunk-size 1000 \
  --embedding-model mock
```

The JSON summary is written to `evals/runs/latest_eval.json`.

## Optional Feedback

If you export feedback rows from analytics as JSONL, you can include them:

```json
{"rating":"up","comment":"Helpful"}
{"rating":"down","comment":"Missing citation"}
```

Then run:

```bash
.venv/bin/python -m evals.run_rag_eval --feedback-jsonl evals/data/feedback_export.jsonl
```

## MLflow

MLflow is optional. Install it only when you want experiment tracking:

```bash
.venv/bin/python -m pip install -r evals/requirements.txt
```

Then run:

```bash
.venv/bin/python -m evals.run_rag_eval \
  --top-k 5 \
  --chunk-size 1000 \
  --embedding-model text-embedding-3-small \
  --use-mlflow \
  --run-name chunk1000_top5_text-embedding-3-small
```

## Comparing Experiments

For `chunk_size = 800` vs `1000`, re-index the same PDFs with the selected
chunking configuration, then run the evaluation with `--chunk-size` set to the
configuration label.

For `top_k = 3` vs `5`, run the same indexed dataset twice:

```bash
.venv/bin/python -m evals.run_rag_eval --top-k 3 --output evals/runs/topk3.json
.venv/bin/python -m evals.run_rag_eval --top-k 5 --output evals/runs/topk5.json
```

For embedding models, set the backend embedding provider/model, re-embed the same
documents into Chroma, then run the evaluation with `--embedding-model` set to
the model label.

Compare runs by looking for higher expected page hit rate, lower hallucination
risk, stronger citation quality, positive feedback rate, and acceptable p95
latency.
