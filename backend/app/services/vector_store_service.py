from collections.abc import Mapping, Sequence
from typing import Any

from app.core.config import get_settings
from app.schemas import DocumentChunk, VectorSearchResult
from app.services.embedding_service import EmbeddingVector


class VectorStoreError(RuntimeError):
    pass


class VectorStoreService:
    def __init__(
        self,
        collection: Any | None = None,
        collection_name: str | None = None,
        persist_directory: str | None = None,
        host: str | None = None,
        port: int | None = None,
    ) -> None:
        settings = get_settings()
        self.collection_name = collection_name or settings.chroma_collection_name
        self.persist_directory = persist_directory or settings.chroma_persist_directory
        self.host = host if host is not None else settings.chroma_host
        self.port = port or settings.chroma_port
        self.collection = collection or self._create_collection()

    def add_document_chunks(
        self,
        document_id: str,
        chunks: Sequence[DocumentChunk | Mapping[str, Any]],
        embeddings: Sequence[EmbeddingVector],
    ) -> int:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length.")

        if not chunks:
            return 0

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, str | int]] = []
        embedding_values: list[EmbeddingVector] = []

        for chunk, embedding in zip(chunks, embeddings):
            normalized_chunk = self._normalize_chunk(chunk)

            if normalized_chunk.document_id != document_id:
                raise ValueError("All chunks must match the provided document_id.")

            if not normalized_chunk.filename:
                raise ValueError("Chunk filename is required for vector metadata.")

            ids.append(normalized_chunk.chunk_id)
            documents.append(normalized_chunk.text)
            embedding_values.append(list(embedding))
            metadatas.append(
                {
                    "document_id": normalized_chunk.document_id,
                    "filename": normalized_chunk.filename,
                    "page_number": normalized_chunk.page_number,
                    "chunk_id": normalized_chunk.chunk_id,
                }
            )

        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embedding_values,
            metadatas=metadatas,
        )
        return len(ids)

    def search(
        self,
        document_id: str,
        query_embedding: EmbeddingVector,
        top_k: int = 5,
    ) -> list[VectorSearchResult]:
        if top_k <= 0:
            raise ValueError("top_k must be greater than 0.")

        response = self.collection.query(
            query_embeddings=[list(query_embedding)],
            n_results=top_k,
            where={"document_id": document_id},
            include=["documents", "metadatas", "distances"],
        )

        documents = self._first_result_list(response, "documents")
        metadatas = self._first_result_list(response, "metadatas")
        distances = self._first_result_list(response, "distances")

        results: list[VectorSearchResult] = []

        for index, metadata in enumerate(metadatas):
            if not metadata:
                continue

            results.append(
                VectorSearchResult(
                    chunk_id=str(metadata["chunk_id"]),
                    document_id=str(metadata["document_id"]),
                    filename=str(metadata["filename"]),
                    page_number=int(metadata["page_number"]),
                    text=str(documents[index]),
                    distance=float(distances[index]) if index < len(distances) else None,
                )
            )

        return results

    def _create_collection(self) -> Any:
        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError(
                "Install the chromadb package to use VectorStoreService."
            ) from exc

        try:
            if self.host:
                client = chromadb.HttpClient(host=self.host, port=self.port)
                return client.get_or_create_collection(name=self.collection_name)

            client = chromadb.PersistentClient(path=self.persist_directory)
            return client.get_or_create_collection(name=self.collection_name)
        except Exception as exc:
            raise VectorStoreError(self._format_chroma_error(exc)) from exc

    @staticmethod
    def _format_chroma_error(exc: Exception) -> str:
        message = str(exc)

        if "KeyError('_type')" in message or '"_type"' in message:
            return (
                "Chroma returned a collection configuration error. This usually "
                "means the backend chromadb client version does not match the "
                "Chroma server image, or the Chroma volume was created by an "
                "incompatible version. Rebuild the backend image and keep "
                "backend/requirements.txt chromadb pinned to the same version as "
                "CHROMA_IMAGE. If the error persists, recreate only the Chroma "
                "volume."
            )

        return f"Could not initialize Chroma vector store: {message}"

    @staticmethod
    def _normalize_chunk(chunk: DocumentChunk | Mapping[str, Any]) -> DocumentChunk:
        if isinstance(chunk, DocumentChunk):
            return chunk

        return DocumentChunk(**dict(chunk))

    @staticmethod
    def _first_result_list(response: Mapping[str, Any], field_name: str) -> list[Any]:
        values = response.get(field_name) or []

        if not values:
            return []

        return list(values[0])
