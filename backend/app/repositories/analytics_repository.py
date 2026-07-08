from collections.abc import Callable, Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal


SessionFactory = Callable[[], Session]


class AnalyticsRepository:
    def __init__(self, session_factory: SessionFactory = SessionLocal) -> None:
        self.session_factory = session_factory

    def upsert_document(self, record: dict[str, Any]) -> None:
        statement = text(
            """
            INSERT INTO documents (
                document_id,
                filename,
                page_count,
                chunks_created,
                file_size_bytes,
                content_type
            )
            VALUES (
                :document_id,
                :filename,
                :page_count,
                :chunks_created,
                :file_size_bytes,
                :content_type
            )
            ON CONFLICT (document_id) DO UPDATE SET
                filename = EXCLUDED.filename,
                page_count = EXCLUDED.page_count,
                chunks_created = EXCLUDED.chunks_created,
                file_size_bytes = EXCLUDED.file_size_bytes,
                content_type = EXCLUDED.content_type
            """
        )
        self._execute(statement, record)

    def insert_chat_message(self, record: dict[str, Any]) -> str:
        statement = text(
            """
            INSERT INTO chat_messages (
                message_id,
                conversation_id,
                document_id,
                role,
                content_preview,
                content_hash,
                content_length
            )
            VALUES (
                :message_id,
                :conversation_id,
                :document_id,
                :role,
                :content_preview,
                :content_hash,
                :content_length
            )
            """
        )
        self._execute(statement, record)
        return str(record["message_id"])

    def insert_retrieval_events(self, records: Sequence[dict[str, Any]]) -> None:
        if not records:
            return

        statement = text(
            """
            INSERT INTO retrieval_events (
                retrieval_event_id,
                conversation_id,
                document_id,
                chunk_id,
                rank,
                page_number,
                similarity_score
            )
            VALUES (
                :retrieval_event_id,
                :conversation_id,
                :document_id,
                :chunk_id,
                :rank,
                :page_number,
                :similarity_score
            )
            """
        )
        self._execute_many(statement, records)

    def insert_llm_event(self, record: dict[str, Any]) -> str:
        statement = text(
            """
            INSERT INTO llm_events (
                llm_event_id,
                conversation_id,
                document_id,
                provider,
                model_name,
                latency_ms
            )
            VALUES (
                :llm_event_id,
                :conversation_id,
                :document_id,
                :provider,
                :model_name,
                :latency_ms
            )
            """
        )
        self._execute(statement, record)
        return str(record["llm_event_id"])

    def insert_user_feedback(self, record: dict[str, Any]) -> str:
        statement = text(
            """
            INSERT INTO user_feedback (
                feedback_id,
                conversation_id,
                message_id,
                document_id,
                rating,
                comment_preview,
                comment_hash,
                comment_length
            )
            VALUES (
                :feedback_id,
                :conversation_id,
                :message_id,
                :document_id,
                :rating,
                :comment_preview,
                :comment_hash,
                :comment_length
            )
            """
        )
        self._execute(statement, record)
        return str(record["feedback_id"])

    def _execute(self, statement, params: dict[str, Any]) -> None:
        with self.session_factory() as session:
            session.execute(statement, params)
            session.commit()

    def _execute_many(self, statement, records: Sequence[dict[str, Any]]) -> None:
        with self.session_factory() as session:
            session.execute(statement, list(records))
            session.commit()

