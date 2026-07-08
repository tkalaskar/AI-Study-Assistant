from collections.abc import Sequence
from hashlib import sha256
from typing import Protocol

from app.core.config import get_settings


EmbeddingVector = list[float]


class EmbeddingConfigurationError(RuntimeError):
    pass


class EmbeddingService(Protocol):
    def embed_texts(self, texts: Sequence[str]) -> list[EmbeddingVector]:
        raise NotImplementedError

    def embed_query(self, text: str) -> EmbeddingVector:
        raise NotImplementedError


class MockEmbeddingService:
    def __init__(self, dimensions: int = 8) -> None:
        if dimensions <= 0:
            raise ValueError("dimensions must be greater than 0.")

        self.dimensions = dimensions

    def embed_texts(self, texts: Sequence[str]) -> list[EmbeddingVector]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> EmbeddingVector:
        return self._embed(text)

    def _embed(self, text: str) -> EmbeddingVector:
        digest = sha256(text.encode("utf-8")).digest()
        vector: EmbeddingVector = []

        for index in range(self.dimensions):
            byte = digest[index % len(digest)]
            vector.append(round((byte / 127.5) - 1.0, 6))

        return vector


class OpenAIEmbeddingService:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.openai_embedding_model

        if not self.api_key:
            raise EmbeddingConfigurationError(
                "OPENAI_API_KEY is required when using OpenAI embeddings."
            )

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise EmbeddingConfigurationError(
                "Install the openai package to use OpenAIEmbeddingService."
            ) from exc

        self._client = OpenAI(api_key=self.api_key)

    def embed_texts(self, texts: Sequence[str]) -> list[EmbeddingVector]:
        if not texts:
            return []

        response = self._client.embeddings.create(
            model=self.model,
            input=list(texts),
        )
        return [list(item.embedding) for item in response.data]

    def embed_query(self, text: str) -> EmbeddingVector:
        return self.embed_texts([text])[0]


def create_embedding_service() -> EmbeddingService:
    settings = get_settings()

    if settings.embedding_provider.lower() == "openai":
        return OpenAIEmbeddingService()

    return MockEmbeddingService()

