CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    page_count INTEGER NOT NULL CHECK (page_count >= 0),
    chunks_created INTEGER NOT NULL CHECK (chunks_created >= 0),
    file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes >= 0),
    content_type TEXT,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chat_messages (
    message_id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL,
    document_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content_preview TEXT,
    content_hash TEXT NOT NULL,
    content_length INTEGER NOT NULL CHECK (content_length >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS retrieval_events (
    retrieval_event_id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL,
    document_id TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    rank INTEGER NOT NULL CHECK (rank >= 1),
    page_number INTEGER NOT NULL CHECK (page_number >= 1),
    similarity_score DOUBLE PRECISION NOT NULL CHECK (
        similarity_score >= 0.0 AND similarity_score <= 1.0
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS llm_events (
    llm_event_id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL,
    document_id TEXT NOT NULL,
    provider TEXT,
    model_name TEXT NOT NULL,
    latency_ms INTEGER NOT NULL CHECK (latency_ms >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_feedback (
    feedback_id UUID PRIMARY KEY,
    conversation_id UUID,
    message_id UUID,
    document_id TEXT NOT NULL,
    rating TEXT NOT NULL CHECK (rating IN ('up', 'down')),
    comment_preview TEXT,
    comment_hash TEXT,
    comment_length INTEGER CHECK (comment_length IS NULL OR comment_length >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_documents_uploaded_at ON documents (uploaded_at);
CREATE INDEX IF NOT EXISTS idx_chat_messages_document_id ON chat_messages (document_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_conversation_id
    ON chat_messages (conversation_id);
CREATE INDEX IF NOT EXISTS idx_retrieval_events_document_id
    ON retrieval_events (document_id);
CREATE INDEX IF NOT EXISTS idx_retrieval_events_conversation_id
    ON retrieval_events (conversation_id);
CREATE INDEX IF NOT EXISTS idx_llm_events_document_id ON llm_events (document_id);
CREATE INDEX IF NOT EXISTS idx_user_feedback_document_id ON user_feedback (document_id);

