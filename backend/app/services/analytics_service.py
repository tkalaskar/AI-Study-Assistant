from dataclasses import dataclass
from hashlib import sha256
import logging
import re
from uuid import uuid4

from app.core.config import get_settings
from app.schemas import ChatSource, VectorSearchResult

logger = logging.getLogger(__name__)

SECRET_PATTERNS = [
    re.compile(r"(?i)\b(api[_-]?key|password|secret|token)\s*[:=]\s*\S+"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
]


class AnalyticsLoggingError(RuntimeError):
    pass


@dataclass(frozen=True)
class ContentAudit:
    preview: str | None
    content_hash: str
    content_length: int


@dataclass(frozen=True)
class ChatAnalyticsResult:
    conversation_id: str
    user_message_id: str
    assistant_message_id: str


class AnalyticsService:
    def __init__(self, repository, message_preview_chars: int = 240) -> None:
        self.repository = repository
        self.message_preview_chars = message_preview_chars

    def log_uploaded_document(
        self,
        document_id: str,
        filename: str,
        page_count: int,
        chunks_created: int,
        file_size_bytes: int,
        content_type: str | None,
    ) -> None:
        self._safe_call(
            self.repository.upsert_document,
            {
                "document_id": document_id,
                "filename": filename,
                "page_count": page_count,
                "chunks_created": chunks_created,
                "file_size_bytes": file_size_bytes,
                "content_type": content_type,
            },
        )

    def log_chat_interaction(
        self,
        document_id: str,
        question: str,
        answer: str,
        retrieved_chunks: list[VectorSearchResult],
        sources: list[ChatSource],
        llm_provider: str | None,
        llm_model_name: str | None,
        llm_latency_ms: int | None,
    ) -> ChatAnalyticsResult:
        conversation_id = str(uuid4())
        user_message_id = str(uuid4())
        assistant_message_id = str(uuid4())
        question_audit = self._audit_content(question)
        answer_audit = self._audit_content(answer)

        self._safe_call(
            self.repository.insert_chat_message,
            {
                "message_id": user_message_id,
                "conversation_id": conversation_id,
                "document_id": document_id,
                "role": "user",
                "content_preview": question_audit.preview,
                "content_hash": question_audit.content_hash,
                "content_length": question_audit.content_length,
            },
        )
        self._safe_call(
            self.repository.insert_chat_message,
            {
                "message_id": assistant_message_id,
                "conversation_id": conversation_id,
                "document_id": document_id,
                "role": "assistant",
                "content_preview": answer_audit.preview,
                "content_hash": answer_audit.content_hash,
                "content_length": answer_audit.content_length,
            },
        )

        self._safe_call(
            self.repository.insert_retrieval_events,
            [
                {
                    "retrieval_event_id": str(uuid4()),
                    "conversation_id": conversation_id,
                    "document_id": document_id,
                    "chunk_id": chunk.chunk_id,
                    "rank": rank,
                    "page_number": chunk.page_number,
                    "similarity_score": (
                        sources[rank - 1].similarity_score
                        if rank <= len(sources)
                        else 0.0
                    ),
                }
                for rank, chunk in enumerate(retrieved_chunks, start=1)
            ],
        )

        if llm_model_name and llm_latency_ms is not None:
            self._safe_call(
                self.repository.insert_llm_event,
                {
                    "llm_event_id": str(uuid4()),
                    "conversation_id": conversation_id,
                    "document_id": document_id,
                    "provider": llm_provider,
                    "model_name": llm_model_name,
                    "latency_ms": llm_latency_ms,
                },
            )

        return ChatAnalyticsResult(
            conversation_id=conversation_id,
            user_message_id=user_message_id,
            assistant_message_id=assistant_message_id,
        )

    def log_user_feedback(
        self,
        document_id: str,
        rating: str,
        comment: str | None = None,
        conversation_id: str | None = None,
        message_id: str | None = None,
    ) -> str:
        feedback_id = str(uuid4())
        comment_audit = self._audit_content(comment or "") if comment else None
        self._safe_call(
            self.repository.insert_user_feedback,
            {
                "feedback_id": feedback_id,
                "conversation_id": conversation_id,
                "message_id": message_id,
                "document_id": document_id,
                "rating": rating,
                "comment_preview": comment_audit.preview if comment_audit else None,
                "comment_hash": comment_audit.content_hash if comment_audit else None,
                "comment_length": comment_audit.content_length if comment_audit else None,
            },
        )
        return feedback_id

    def _audit_content(self, content: str) -> ContentAudit:
        redacted_content = _redact_sensitive_content(content)
        return ContentAudit(
            preview=redacted_content[: self.message_preview_chars],
            content_hash=sha256(content.encode("utf-8")).hexdigest(),
            content_length=len(content),
        )

    def _safe_call(self, callback, *args, **kwargs):
        try:
            return callback(*args, **kwargs)
        except Exception as exc:
            logger.warning("Analytics logging failed: %s", exc)
            raise AnalyticsLoggingError(str(exc)) from exc


class NoopAnalyticsService:
    def log_uploaded_document(self, *args, **kwargs) -> None:
        return None

    def log_chat_interaction(self, *args, **kwargs) -> ChatAnalyticsResult:
        return ChatAnalyticsResult(
            conversation_id=str(uuid4()),
            user_message_id=str(uuid4()),
            assistant_message_id=str(uuid4()),
        )

    def log_user_feedback(self, *args, **kwargs) -> str:
        return str(uuid4())


def create_analytics_service():
    settings = get_settings()

    if not settings.analytics_enabled:
        return NoopAnalyticsService()

    from app.repositories.analytics_repository import AnalyticsRepository

    return AnalyticsService(
        repository=AnalyticsRepository(),
        message_preview_chars=settings.analytics_message_preview_chars,
    )


def _redact_sensitive_content(content: str) -> str:
    redacted_content = content

    for pattern in SECRET_PATTERNS:
        redacted_content = pattern.sub("[REDACTED]", redacted_content)

    return redacted_content
