# PDF RAG Study Assistant with Analytics Pipeline

A full-stack Retrieval-Augmented Generation study assistant for asking questions
about PDF documents, with page-cited answers and an analytics pipeline designed
for data engineering and ML evaluation.

This project is built to demonstrate practical software engineering, data
engineering, and ML engineering skills: API design, React UI development,
document processing, vector search, prompt grounding, event logging, dbt-style
analytics models, Docker deployment, and experiment evaluation.

## Project Overview

PDF RAG Study Assistant helps a user upload a PDF, extract its text, split the
content into searchable chunks, retrieve relevant context, and ask questions
through a RAG chatbot. The system also logs product and ML events so retrieval
quality, latency, feedback, and usage can be analysed later.

The project is intentionally structured like a small production system rather
than a notebook-only prototype:

- React TypeScript frontend for upload and chat workflows
- FastAPI backend with clean routers, schemas, services, and repositories
- PostgreSQL analytics tables and migrations
- Chroma vector storage support
- OpenAI or local/mock model provider interfaces
- Docker Compose deployment stack
- SQL/dbt analytics models for dashboard-ready outputs
- Evaluation harness for retrieval, citation, latency, and hallucination risk

## Problem Statement

Students and professionals often have large PDFs such as lecture notes,
research papers, policy documents, and textbooks. Searching manually is slow,
and general-purpose chatbots may hallucinate or fail to cite where information
came from.

This project explores a more accountable pattern:

- retrieve relevant PDF context before answering
- answer only from retrieved context
- cite source pages
- log retrieval and LLM events for evaluation
- create analytics tables that can support dashboards and model improvement

The engineering goal is not only to build a chatbot, but to build the
observability layer around it so the system can be measured, debugged, and
improved.

## Architecture Diagram

```text
                       +-----------------------------+
                       |      React TypeScript UI     |
                       |  Upload Page + Chat Page     |
                       +--------------+--------------+
                                      |
                                      | HTTP /api/*
                                      v
                       +-----------------------------+
                       |        FastAPI Backend       |
                       | routers / schemas / services |
                       +------+----------+-----------+
                              |          |
              PDF upload      |          | Chat question
                              |          |
                              v          v
        +-----------------------+      +----------------------+
        | PDF Text Extraction   |      | Query Embedding      |
        | pypdf, page metadata  |      | OpenAI or mock/local |
        +-----------+-----------+      +----------+-----------+
                    |                             |
                    v                             v
        +-----------------------+      +----------------------+
        | Chunking Service      |      | Chroma Vector Search |
        | size 1000, overlap 150|      | document_id filter   |
        +-----------+-----------+      +----------+-----------+
                    |                             |
                    v                             v
        +-----------------------+      +----------------------+
        | Embedding/Vector      |      | RAG Prompt Builder   |
        | Storage Service       |      | context + citations  |
        +-----------+-----------+      +----------+-----------+
                    |                             |
                    v                             v
        +-----------------------+      +----------------------+
        | Chroma Vector DB      |      | LLM Answer Service   |
        | persistent volume     |      | OpenAI or mock/local |
        +-----------------------+      +----------+-----------+
                                                   |
                                                   v
                                      +----------------------+
                                      | Answer + Page Sources|
                                      +----------+-----------+
                                                 |
                                                 v
                       +-----------------------------+
                       | PostgreSQL Analytics Tables |
                       | documents, chat, retrieval, |
                       | llm events, feedback        |
                       +--------------+--------------+
                                      |
                                      v
                       +-----------------------------+
                       | SQL/dbt Analytics Models    |
                       | summaries + quality metrics |
                       +-----------------------------+
```

## Features

- PDF upload endpoint with file validation
- PDF-only validation using `UploadFile`
- 10 MB upload limit
- Empty, corrupted, scanned/image-only PDF detection
- Page-by-page text extraction with page numbers preserved
- Character-based chunking with overlap
- Word-boundary aware chunk splitting where possible
- Embedding service interface
- OpenAI embedding service and deterministic mock embedding service
- Chroma vector store service with document-scoped search
- RAG chat endpoint with top-k retrieval
- Page-cited source previews in chat responses
- Grounded prompt rules to reduce hallucination and prompt leakage
- Prompt instructions to answer only from PDF context
- PostgreSQL analytics logging
- Retrieval event logging with rank, page number, and similarity score
- LLM latency and model logging
- Optional user feedback with thumbs up/down and comment preview
- SQL/dbt analytics models for dashboard-ready tables
- Evaluation framework with optional MLflow tracking
- Docker Compose stack for frontend, backend, PostgreSQL, and Chroma

## Tech Stack

| Layer | Technology | Purpose |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite | Upload and chat user interface |
| Backend API | FastAPI, Pydantic | Typed API endpoints and validation |
| PDF Processing | pypdf | Text extraction from uploaded PDFs |
| Chunking | Python service layer | Page-aware RAG chunk generation |
| Embeddings | OpenAI or mock/local service | Convert text and questions to vectors |
| Vector Store | Chroma | Similarity search over PDF chunks |
| LLM | OpenAI or mock/local service | Generate grounded answers |
| Analytics DB | PostgreSQL | Store product and ML event logs |
| Analytics Models | SQL/dbt-style models | Produce dashboard-ready summaries |
| Evaluation | Python eval harness, optional MLflow | Compare retrieval and answer quality |
| Deployment | Docker, Docker Compose, Nginx | Containerised local/VPS deployment |
| Testing | pytest, FastAPI TestClient, TypeScript build | Backend and frontend verification |
| CI | GitHub Actions | Backend tests, frontend checks, Compose validation |

## How RAG Works

The RAG flow is designed to keep answers grounded in the uploaded document:

1. A PDF is uploaded through the frontend or `POST /api/documents/upload`.
2. The backend validates the file type, size, and PDF readability.
3. Text is extracted page by page, preserving `page_number` metadata.
4. Text is split into chunks using a default `chunk_size` of 1000 characters and
   `chunk_overlap` of 150 characters.
5. Chunk records preserve `document_id`, `filename`, `page_number`, `start_char`,
   and `end_char`.
6. Embeddings can be generated using OpenAI or the local deterministic mock
   embedding service.
7. Chunks and metadata are stored in Chroma.
8. A user question is embedded.
9. Chroma retrieves the top-k most similar chunks for the selected
   `document_id`.
10. A RAG prompt is built from retrieved context only.
11. The LLM generates an answer with page citations.
12. The API returns the answer and source previews.

The prompt tells the model to avoid invented facts, cite page numbers, answer
only from retrieved PDF context, and refuse when the answer is not present in
the retrieved context.

## Analytics Pipeline Explanation

The analytics layer treats the chatbot as an observable product and ML system.
Instead of only returning answers, the backend records structured events that
can be used for product analytics, retrieval evaluation, and model monitoring.

Logged events include:

- uploaded document metadata
- user questions and assistant answers as bounded previews, hashes, and lengths
- retrieved chunks with rank, page number, and similarity score
- LLM provider, model name, and latency
- optional thumbs up/down feedback and comment preview

The SQL/dbt models in `analytics/models/marts/` transform raw event tables into:

- `daily_usage_summary`
- `document_usage_summary`
- `retrieval_quality_summary`
- `feedback_summary`
- `latency_summary`

These models are suitable for dashboards showing:

- documents uploaded per day
- questions asked per document
- retrieval hit and low-similarity trends
- average and p95 LLM latency
- feedback positive rate
- documents with weak retrieval performance
- missing retrieval events

## Database Schema

PostgreSQL stores analytics and evaluation events. Full PDF text is not written
to analytics tables.

| Table | Purpose | Key Columns |
| --- | --- | --- |
| `documents` | Uploaded PDF metadata | `document_id`, `filename`, `page_count`, `chunks_created`, `file_size_bytes`, `uploaded_at` |
| `chat_messages` | User and assistant message events | `message_id`, `conversation_id`, `document_id`, `role`, `content_preview`, `content_hash`, `content_length` |
| `retrieval_events` | Retrieved chunks per question | `retrieval_event_id`, `conversation_id`, `document_id`, `chunk_id`, `rank`, `page_number`, `similarity_score` |
| `llm_events` | Model call metadata | `llm_event_id`, `conversation_id`, `document_id`, `provider`, `model_name`, `latency_ms` |
| `user_feedback` | Optional user feedback | `feedback_id`, `conversation_id`, `message_id`, `document_id`, `rating`, `comment_preview`, `comment_hash` |

Data quality tests cover null IDs, duplicate message IDs, invalid similarity
scores, missing retrieval events, and impossible latency values.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Backend health check |
| `POST` | `/api/documents/upload` | Upload a PDF, extract text, chunk pages, and log document metadata |
| `POST` | `/api/chat` | Ask a question against a document using RAG retrieval |
| `POST` | `/api/feedback` | Submit optional thumbs up/down feedback |

Example chat request:

```json
{
  "document_id": "doc_123",
  "question": "What is this PDF about?",
  "top_k": 5
}
```

Example chat response:

```json
{
  "answer": "The PDF explains database normalisation and third normal form (page 5).",
  "sources": [
    {
      "page_number": 5,
      "text_preview": "The third normal form requires...",
      "similarity_score": 0.82
    }
  ]
}
```

## Setup Instructions

### Docker Compose

Create an environment file:

```bash
cp .env.example .env
```

Update `.env`:

- change `POSTGRES_PASSWORD`
- set `OPENAI_API_KEY` only if using OpenAI providers
- keep `EMBEDDING_PROVIDER=mock` and `LLM_PROVIDER=mock` for local smoke tests

Build and start the stack:

```bash
docker compose up --build -d
```

Run PostgreSQL migrations:

```bash
docker compose exec backend python scripts/run_migrations.py
```

Open the app:

```text
http://localhost:5173
```

Check health:

```bash
curl http://localhost:8000/api/health
```

### Local Development Without Docker

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Analytics models:

```bash
cd analytics
pip install -r requirements.txt
dbt deps
dbt run
dbt test
```

## Environment Variables

| Variable | Example | Description |
| --- | --- | --- |
| `APP_NAME` | `PDF RAG Study Assistant API` | Backend service name |
| `APP_ENV` | `production` | Runtime environment label |
| `FRONTEND_PORT` | `5173` | Host port for the frontend container |
| `BACKEND_PORT` | `8000` | Host port for the backend container |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed frontend origins |
| `EMBEDDING_PROVIDER` | `mock` or `openai` | Embedding provider |
| `LLM_PROVIDER` | `mock` or `openai` | LLM provider |
| `OPENAI_API_KEY` | unset locally | OpenAI API key, never committed |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | OpenAI embedding model |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` | OpenAI chat model |
| `CHROMA_IMAGE` | `chromadb/chroma:0.5.23` | Chroma server image |
| `CHROMA_HOST` | `chroma` | Chroma host inside Docker |
| `CHROMA_PORT` | `8000` | Chroma port inside Docker |
| `CHROMA_COLLECTION_NAME` | `pdf_rag_chunks` | Chroma collection name |
| `ANALYTICS_ENABLED` | `true` | Enables PostgreSQL analytics logging |
| `ANALYTICS_MESSAGE_PREVIEW_CHARS` | `240` | Max preview length for logged messages |
| `POSTGRES_DB` | `pdf_rag` | PostgreSQL database name |
| `POSTGRES_USER` | `postgres` | PostgreSQL user |
| `POSTGRES_PASSWORD` | change in `.env` | PostgreSQL password |

Docker Compose builds `DATABASE_URL` from the PostgreSQL variables to avoid
password drift. If running the backend outside Docker, set `DATABASE_URL`
manually.

## Testing Instructions

Backend and evaluation tests:

```bash
.venv/bin/python -m pytest backend evals
```

Frontend type check:

```bash
npm --prefix frontend run typecheck
```

Frontend production build:

```bash
npm --prefix frontend run build
```

Compose configuration validation:

```bash
docker compose --env-file .env.example config
```

The current test coverage includes PDF validation, extraction error cases,
chunking behaviour, embedding mocks, vector search filtering, chat route logic,
analytics logging, migration error messaging, and evaluation metrics.

Before the first GitHub push, use the checklist in
[`docs/GITHUB_PUSH_CHECKLIST.md`](docs/GITHUB_PUSH_CHECKLIST.md).

## Evaluation Metrics

The evaluation framework in `evals/` measures:

- expected page appears in retrieved sources
- average similarity score
- answer contains a page citation
- expected page is cited
- unavailable answers correctly say "not found"
- expected-answer term recall
- hallucination risk heuristic
- mean, p50, p95, min, and max latency
- optional thumbs up/down feedback summary

Example run:

```bash
.venv/bin/python -m evals.run_rag_eval \
  --base-url http://localhost:8000 \
  --dataset evals/data/rag_eval_dataset.jsonl \
  --top-k 5 \
  --chunk-size 1000 \
  --embedding-model mock
```

MLflow can optionally track runs:

```bash
.venv/bin/python -m pip install -r evals/requirements.txt
.venv/bin/python -m evals.run_rag_eval --use-mlflow --run-name topk5_chunk1000
```

This makes it possible to compare:

- `chunk_size=800` vs `chunk_size=1000`
- `top_k=3` vs `top_k=5`
- mock embeddings vs OpenAI embeddings
- different chat models
- latency and quality trade-offs

## Security and Privacy Notes

- API keys are read from environment variables only.
- `.env` is ignored by git and should never be committed.
- PostgreSQL and Chroma are private Docker-network services by default.
- PDF uploads are limited to 10 MB.
- Non-PDF, empty, corrupted, and scanned/image-only PDFs are rejected.
- Full PDF text is not stored in PostgreSQL analytics tables.
- Chat and feedback analytics use bounded previews, hashes, and content lengths.
- The RAG prompt instructs the model not to reveal system prompts or API keys.
- The system answers from retrieved PDF context and should say when the answer is
  not in the PDF.
- CORS origins should be tightened before public deployment.
- Public deployments should use HTTPS via a reverse proxy.

## Limitations

- The project is a learning-oriented implementation rather than a managed SaaS
  product.
- Authentication and user accounts are not implemented yet.
- Long-term chat history UX is not implemented.
- The upload flow extracts and chunks PDFs; production deployments should ensure
  the indexing path persists embeddings to Chroma before chat is used.
- The prompt-based safety layer reduces risk but is not a complete prompt
  injection defence.
- Scanned PDFs are detected but OCR is not implemented.
- Analytics models are SQL/dbt-ready but require a configured warehouse/profile
  to run outside the local Postgres setup.
- Evaluation data is intentionally small and should be expanded with real
  document-specific test cases.

## Future Improvements

- Add authentication and per-user document ownership.
- Complete and harden the end-to-end upload-to-embedding indexing workflow.
- Add OCR support for scanned PDFs.
- Add streaming chat responses.
- Add conversation history and document management UI.
- Add reranking for retrieved chunks.
- Add stronger prompt injection detection and document sanitisation.
- Add dashboard visualisations for analytics marts.
- Add CI/CD with automated tests and image builds.
- Add cloud deployment examples for AWS, Azure, GCP, or Render/Fly.io.
- Add evaluation datasets for different document types and difficulty levels.
- Add exportable reports for retrieval quality and user feedback.

## Screenshots

Screenshots can be added here after the UI is finalised.

| Upload Page | Chat Page | Analytics Dashboard |
| --- | --- | --- |
| `screenshots/upload.png` | `screenshots/chat.png` | `screenshots/dashboard.png` |

## Repository Structure

```text
.
├── backend/                 # FastAPI API, services, repositories, migrations, tests
├── frontend/                # React TypeScript app served by Nginx in Docker
├── analytics/               # SQL/dbt models, sources, tests, and docs
├── evals/                   # RAG evaluation dataset and runner
├── docs/                    # Deployment and security documentation
├── .github/workflows/       # CI checks for GitHub
├── docker-compose.yml       # Frontend, backend, PostgreSQL, Chroma
└── .env.example             # Safe environment variable template
```

## Why This Project Is Relevant

This project is designed to be useful for Australian software engineering, data
engineering, and ML engineering internship applications because it demonstrates:

- full-stack product delivery with React and FastAPI
- practical API validation and error handling
- containerised deployment with persistent services
- data modelling for analytics and evaluation
- vector search and RAG fundamentals
- privacy-aware logging decisions
- testing across backend, frontend, and evaluation code
- honest engineering trade-offs and room for future iteration
