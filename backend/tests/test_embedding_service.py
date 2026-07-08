import pytest

from app.core.config import get_settings
from app.services.embedding_service import (
    EmbeddingConfigurationError,
    MockEmbeddingService,
    OpenAIEmbeddingService,
)


def test_mock_embedding_service_returns_deterministic_vectors() -> None:
    service = MockEmbeddingService(dimensions=4)

    first = service.embed_query("third normal form")
    second = service.embed_query("third normal form")
    different = service.embed_query("database index")

    assert first == second
    assert first != different
    assert len(first) == 4
    assert all(-1.0 <= value <= 1.0 for value in first)


def test_mock_embedding_service_embeds_batches() -> None:
    service = MockEmbeddingService(dimensions=3)

    embeddings = service.embed_texts(["alpha", "beta"])

    assert len(embeddings) == 2
    assert all(len(embedding) == 3 for embedding in embeddings)


def test_openai_embedding_service_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    get_settings.cache_clear()

    with pytest.raises(EmbeddingConfigurationError, match="OPENAI_API_KEY"):
        OpenAIEmbeddingService()

    get_settings.cache_clear()

