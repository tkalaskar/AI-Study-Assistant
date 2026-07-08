from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_analytics_service
from app.api.routes.chat import (
    get_embedding_service,
    get_llm_service,
    get_vector_store_service,
)
from app.main import app
from app.schemas import VectorSearchResult
from app.services.analytics_service import AnalyticsService
from app.services.rag_service import build_chat_sources
from test_documents_upload import _build_pdf

client = TestClient(app)


class FakeAnalyticsRepository:
    def __init__(self) -> None:
        self.documents: list[dict] = []
        self.chat_messages: list[dict] = []
        self.retrieval_events: list[dict] = []
        self.llm_events: list[dict] = []
        self.feedback: list[dict] = []

    def upsert_document(self, record: dict) -> None:
        self.documents.append(record)

    def insert_chat_message(self, record: dict) -> str:
        self.chat_messages.append(record)
        return record["message_id"]

    def insert_retrieval_events(self, records: list[dict]) -> None:
        self.retrieval_events.extend(records)

    def insert_llm_event(self, record: dict) -> str:
        self.llm_events.append(record)
        return record["llm_event_id"]

    def insert_user_feedback(self, record: dict) -> str:
        self.feedback.append(record)
        return record["feedback_id"]


class FakeAnalyticsService:
    def __init__(self) -> None:
        self.uploaded_documents: list[dict] = []
        self.chat_interactions: list[dict] = []
        self.feedback: list[dict] = []

    def log_uploaded_document(self, **kwargs) -> None:
        self.uploaded_documents.append(kwargs)

    def log_chat_interaction(self, **kwargs):
        self.chat_interactions.append(kwargs)

    def log_user_feedback(self, **kwargs) -> str:
        self.feedback.append(kwargs)
        return "feedback_123"


class FakeEmbeddingService:
    def embed_query(self, text: str) -> list[float]:
        return [0.1, 0.2]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2] for _ in texts]


class FakeVectorStore:
    def search(
        self,
        document_id: str,
        query_embedding: list[float],
        top_k: int = 5,
    ) -> list[VectorSearchResult]:
        return [
            VectorSearchResult(
                chunk_id="chunk_001",
                document_id=document_id,
                filename="lecture.pdf",
                page_number=5,
                text="The third normal form requires removing transitive dependencies.",
                distance=0.25,
            )
        ]


class FakeLLMService:
    provider = "mock"
    model_name = "mock-llm"

    def generate_answer(self, prompt: str) -> str:
        return "Third normal form removes transitive dependencies (page 5)."


@pytest.fixture(autouse=True)
def clear_dependency_overrides() -> None:
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def test_analytics_service_logs_metadata_without_full_pdf_text() -> None:
    repository = FakeAnalyticsRepository()
    service = AnalyticsService(repository=repository, message_preview_chars=48)
    chunks = [
        VectorSearchResult(
            chunk_id="chunk_001",
            document_id="doc_123",
            filename="lecture.pdf",
            page_number=5,
            text="The third normal form requires removing transitive dependencies.",
            distance=0.25,
        )
    ]
    sources = build_chat_sources(chunks)
    question = "My api_key=sk-secret123 appears in notes. What is 3NF?"
    answer = "Third normal form removes transitive dependencies."

    service.log_uploaded_document(
        document_id="doc_123",
        filename="lecture.pdf",
        page_count=8,
        chunks_created=14,
        file_size_bytes=4096,
        content_type="application/pdf",
    )
    service.log_chat_interaction(
        document_id="doc_123",
        question=question,
        answer=answer,
        retrieved_chunks=chunks,
        sources=sources,
        llm_provider="mock",
        llm_model_name="mock-llm",
        llm_latency_ms=42,
    )

    assert repository.documents == [
        {
            "document_id": "doc_123",
            "filename": "lecture.pdf",
            "page_count": 8,
            "chunks_created": 14,
            "file_size_bytes": 4096,
            "content_type": "application/pdf",
        }
    ]
    assert "text" not in repository.documents[0]
    assert len(repository.chat_messages) == 2
    assert repository.chat_messages[0]["role"] == "user"
    assert "sk-secret123" not in repository.chat_messages[0]["content_preview"]
    assert "[REDACTED]" in repository.chat_messages[0]["content_preview"]
    assert repository.chat_messages[0]["content_hash"] == sha256(
        question.encode("utf-8")
    ).hexdigest()
    assert repository.chat_messages[0]["content_length"] == len(question)
    assert repository.retrieval_events[0]["rank"] == 1
    assert repository.retrieval_events[0]["page_number"] == 5
    assert repository.retrieval_events[0]["similarity_score"] == 0.8
    assert "text" not in repository.retrieval_events[0]
    assert repository.llm_events[0]["model_name"] == "mock-llm"
    assert repository.llm_events[0]["latency_ms"] == 42


def test_analytics_service_logs_user_feedback_with_redacted_comment() -> None:
    repository = FakeAnalyticsRepository()
    service = AnalyticsService(repository=repository, message_preview_chars=80)

    feedback_id = service.log_user_feedback(
        document_id="doc_123",
        rating="down",
        comment="Contact me at student@example.com; the answer missed page 7.",
        conversation_id="conversation_123",
        message_id="message_123",
    )

    assert feedback_id == repository.feedback[0]["feedback_id"]
    assert repository.feedback[0]["rating"] == "down"
    assert "student@example.com" not in repository.feedback[0]["comment_preview"]
    assert "[REDACTED]" in repository.feedback[0]["comment_preview"]


def test_upload_route_logs_uploaded_document_metadata() -> None:
    analytics = FakeAnalyticsService()
    app.dependency_overrides[get_analytics_service] = lambda: analytics
    pdf_bytes = _build_pdf(["Analytics upload test"])

    response = client.post(
        "/api/documents/upload",
        files={"file": ("lecture.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    assert len(analytics.uploaded_documents) == 1
    assert analytics.uploaded_documents[0]["filename"] == "lecture.pdf"
    assert analytics.uploaded_documents[0]["page_count"] == 1
    assert analytics.uploaded_documents[0]["chunks_created"] == 1
    assert analytics.uploaded_documents[0]["file_size_bytes"] == len(pdf_bytes)
    assert "text_preview" not in analytics.uploaded_documents[0]


def test_chat_route_logs_question_answer_retrieval_and_llm_metadata() -> None:
    analytics = FakeAnalyticsService()
    app.dependency_overrides[get_analytics_service] = lambda: analytics
    app.dependency_overrides[get_embedding_service] = lambda: lambda: FakeEmbeddingService()
    app.dependency_overrides[get_vector_store_service] = lambda: lambda: FakeVectorStore()
    app.dependency_overrides[get_llm_service] = lambda: lambda: FakeLLMService()

    response = client.post(
        "/api/chat",
        json={
            "document_id": "doc_123",
            "question": "What does third normal form require?",
        },
    )

    assert response.status_code == 200
    assert len(analytics.chat_interactions) == 1
    interaction = analytics.chat_interactions[0]
    assert interaction["document_id"] == "doc_123"
    assert interaction["question"] == "What does third normal form require?"
    assert "transitive dependencies" in interaction["answer"]
    assert interaction["retrieved_chunks"][0].chunk_id == "chunk_001"
    assert interaction["sources"][0].page_number == 5
    assert interaction["sources"][0].similarity_score == 0.8
    assert interaction["llm_provider"] == "mock"
    assert interaction["llm_model_name"] == "mock-llm"
    assert isinstance(interaction["llm_latency_ms"], int)


def test_feedback_route_logs_optional_feedback() -> None:
    analytics = FakeAnalyticsService()
    app.dependency_overrides[get_analytics_service] = lambda: analytics

    response = client.post(
        "/api/feedback",
        json={
            "document_id": "doc_123",
            "rating": "up",
            "comment": "Helpful answer.",
            "conversation_id": "conversation_123",
            "message_id": "message_123",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"feedback_id": "feedback_123", "status": "logged"}
    assert analytics.feedback == [
        {
            "document_id": "doc_123",
            "rating": "up",
            "comment": "Helpful answer.",
            "conversation_id": "conversation_123",
            "message_id": "message_123",
        }
    ]

