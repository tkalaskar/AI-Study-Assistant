import sys
from typing import Any

import pytest

from app.schemas import DocumentChunk
from app.services.embedding_service import MockEmbeddingService
from app.services.vector_store_service import VectorStoreError, VectorStoreService


class FakeChromaCollection:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []
        self.last_query: dict[str, Any] | None = None

    def upsert(
        self,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, str | int]],
    ) -> None:
        for item_id, document, embedding, metadata in zip(
            ids,
            documents,
            embeddings,
            metadatas,
        ):
            self.records = [record for record in self.records if record["id"] != item_id]
            self.records.append(
                {
                    "id": item_id,
                    "document": document,
                    "embedding": embedding,
                    "metadata": metadata,
                }
            )

    def query(
        self,
        query_embeddings: list[list[float]],
        n_results: int,
        where: dict[str, str],
        include: list[str],
    ) -> dict[str, list[list[Any]]]:
        self.last_query = {
            "query_embeddings": query_embeddings,
            "n_results": n_results,
            "where": where,
            "include": include,
        }
        query_embedding = query_embeddings[0]
        filtered_records = [
            record
            for record in self.records
            if record["metadata"].get("document_id") == where.get("document_id")
        ]
        scored_records = sorted(
            filtered_records,
            key=lambda record: _squared_distance(query_embedding, record["embedding"]),
        )[:n_results]

        return {
            "documents": [[record["document"] for record in scored_records]],
            "metadatas": [[record["metadata"] for record in scored_records]],
            "distances": [
                [
                    _squared_distance(query_embedding, record["embedding"])
                    for record in scored_records
                ]
            ],
        }


def _squared_distance(left: list[float], right: list[float]) -> float:
    return sum((left_value - right_value) ** 2 for left_value, right_value in zip(left, right))


def _chunk(
    chunk_id: str,
    document_id: str,
    filename: str = "lecture.pdf",
    page_number: int = 5,
    text: str = "The third normal form requires transitive dependencies to be removed.",
) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        document_id=document_id,
        filename=filename,
        page_number=page_number,
        text=text,
        start_char=0,
        end_char=len(text),
    )


def test_add_document_chunks_stores_text_embeddings_and_metadata() -> None:
    collection = FakeChromaCollection()
    vector_store = VectorStoreService(collection=collection)
    embedding_service = MockEmbeddingService(dimensions=4)
    chunks = [_chunk(chunk_id="chunk_001", document_id="doc_123")]
    embeddings = embedding_service.embed_texts([chunk.text for chunk in chunks])

    stored_count = vector_store.add_document_chunks("doc_123", chunks, embeddings)

    assert stored_count == 1
    assert collection.records == [
        {
            "id": "chunk_001",
            "document": chunks[0].text,
            "embedding": embeddings[0],
            "metadata": {
                "document_id": "doc_123",
                "filename": "lecture.pdf",
                "page_number": 5,
                "chunk_id": "chunk_001",
            },
        }
    ]


def test_search_filters_by_document_id() -> None:
    collection = FakeChromaCollection()
    vector_store = VectorStoreService(collection=collection)
    embedding_service = MockEmbeddingService(dimensions=4)
    chunks = [
        _chunk(chunk_id="doc123_chunk", document_id="doc_123", text="third normal form"),
        _chunk(chunk_id="other_chunk", document_id="doc_999", text="query planner"),
    ]
    embeddings = embedding_service.embed_texts([chunk.text for chunk in chunks])

    vector_store.add_document_chunks("doc_123", [chunks[0]], [embeddings[0]])
    vector_store.add_document_chunks("doc_999", [chunks[1]], [embeddings[1]])
    results = vector_store.search(
        document_id="doc_123",
        query_embedding=embedding_service.embed_query("third normal form"),
        top_k=5,
    )

    assert collection.last_query is not None
    assert collection.last_query["where"] == {"document_id": "doc_123"}
    assert len(results) == 1
    assert results[0].document_id == "doc_123"
    assert results[0].chunk_id == "doc123_chunk"
    assert results[0].filename == "lecture.pdf"
    assert results[0].page_number == 5


def test_add_document_chunks_rejects_mismatched_embedding_count() -> None:
    vector_store = VectorStoreService(collection=FakeChromaCollection())
    chunk = _chunk(chunk_id="chunk_001", document_id="doc_123")

    with pytest.raises(ValueError, match="same length"):
        vector_store.add_document_chunks("doc_123", [chunk], [])


def test_add_document_chunks_requires_matching_document_id() -> None:
    vector_store = VectorStoreService(collection=FakeChromaCollection())
    chunk = _chunk(chunk_id="chunk_001", document_id="doc_999")

    with pytest.raises(ValueError, match="provided document_id"):
        vector_store.add_document_chunks("doc_123", [chunk], [[0.1, 0.2]])


def test_add_document_chunks_requires_filename_metadata() -> None:
    vector_store = VectorStoreService(collection=FakeChromaCollection())
    chunk = _chunk(chunk_id="chunk_001", document_id="doc_123", filename=None)

    with pytest.raises(ValueError, match="filename"):
        vector_store.add_document_chunks("doc_123", [chunk], [[0.1, 0.2]])


def test_search_rejects_invalid_top_k() -> None:
    vector_store = VectorStoreService(collection=FakeChromaCollection())

    with pytest.raises(ValueError, match="top_k"):
        vector_store.search("doc_123", [0.1, 0.2], top_k=0)


def test_create_collection_uses_chroma_http_client_when_host_is_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeClient:
        def __init__(self, host: str, port: int) -> None:
            self.host = host
            self.port = port

        def get_or_create_collection(self, name: str) -> dict[str, str | int]:
            return {"name": name, "host": self.host, "port": self.port}

    class FakeChromaModule:
        HttpClient = FakeClient

    monkeypatch.setitem(sys.modules, "chromadb", FakeChromaModule())

    vector_store = VectorStoreService(
        collection_name="pdf_rag_chunks",
        host="chroma",
        port=8000,
    )

    assert vector_store.collection == {
        "name": "pdf_rag_chunks",
        "host": "chroma",
        "port": 8000,
    }


def test_create_collection_wraps_chroma_type_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeClient:
        def __init__(self, host: str, port: int) -> None:
            self.host = host
            self.port = port

        def get_or_create_collection(self, name: str) -> None:
            raise Exception('{"error":"KeyError(\'_type\')"}')

    class FakeChromaModule:
        HttpClient = FakeClient

    monkeypatch.setitem(sys.modules, "chromadb", FakeChromaModule())

    with pytest.raises(VectorStoreError, match="client version does not match"):
        VectorStoreService(
            collection_name="pdf_rag_chunks",
            host="chroma",
            port=8000,
        )
