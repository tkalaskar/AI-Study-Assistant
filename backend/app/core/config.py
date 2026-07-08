from functools import lru_cache
import os


class Settings:
    def __init__(self) -> None:
        self.app_name = os.getenv("APP_NAME", "PDF RAG Study Assistant API")
        self.app_env = os.getenv("APP_ENV", "development")
        self.cors_origins = [
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            ).split(",")
            if origin.strip()
        ]
        self.embedding_provider = os.getenv("EMBEDDING_PROVIDER", "mock")
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.openai_embedding_model = os.getenv(
            "OPENAI_EMBEDDING_MODEL",
            "text-embedding-3-small",
        )
        self.llm_provider = os.getenv("LLM_PROVIDER", "mock")
        self.openai_chat_model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        self.chroma_persist_directory = os.getenv("CHROMA_PERSIST_DIR", ".chroma")
        self.chroma_collection_name = os.getenv(
            "CHROMA_COLLECTION_NAME",
            "pdf_rag_chunks",
        )
        self.chroma_host = os.getenv("CHROMA_HOST")
        self.chroma_port = int(os.getenv("CHROMA_PORT", "8000"))
        self.analytics_enabled = os.getenv("ANALYTICS_ENABLED", "false").lower() in {
            "1",
            "true",
            "yes",
        }
        self.analytics_message_preview_chars = int(
            os.getenv("ANALYTICS_MESSAGE_PREVIEW_CHARS", "240")
        )
        self.database_url = os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:change_me@localhost:5432/pdf_rag",
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
