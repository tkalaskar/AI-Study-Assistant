from collections.abc import Callable
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_analytics_service
from app.schemas import ChatRequest, ChatResponse
from app.services.analytics_service import AnalyticsLoggingError
from app.services.embedding_service import (
    EmbeddingConfigurationError,
    EmbeddingService,
    create_embedding_service,
)
from app.services.llm_service import LLMConfigurationError, LLMService, create_llm_service
from app.services.rag_service import NO_CONTEXT_ANSWER, build_chat_sources, build_rag_prompt
from app.services.vector_store_service import VectorStoreError, VectorStoreService

router = APIRouter(prefix="/api", tags=["chat"])


def get_embedding_service() -> Callable[[], EmbeddingService]:
    return create_embedding_service


def get_vector_store_service() -> Callable[[], VectorStoreService]:
    return VectorStoreService


def get_llm_service() -> Callable[[], LLMService]:
    return create_llm_service


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    embedding_service_factory: Callable[[], EmbeddingService] = Depends(
        get_embedding_service
    ),
    vector_store_factory: Callable[[], VectorStoreService] = Depends(
        get_vector_store_service
    ),
    llm_service_factory: Callable[[], LLMService] = Depends(get_llm_service),
    analytics_service=Depends(get_analytics_service),
) -> ChatResponse:
    try:
        embedding_service = embedding_service_factory()
        vector_store = vector_store_factory()
        query_embedding = embedding_service.embed_query(request.question)
        retrieved_chunks = vector_store.search(
            document_id=request.document_id,
            query_embedding=query_embedding,
            top_k=request.top_k,
        )
    except (EmbeddingConfigurationError, VectorStoreError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not retrieved_chunks:
        try:
            analytics_service.log_chat_interaction(
                document_id=request.document_id,
                question=request.question,
                answer=NO_CONTEXT_ANSWER,
                retrieved_chunks=[],
                sources=[],
                llm_provider=None,
                llm_model_name=None,
                llm_latency_ms=None,
            )
        except AnalyticsLoggingError:
            pass
        return ChatResponse(answer=NO_CONTEXT_ANSWER, sources=[])

    prompt = build_rag_prompt(question=request.question, chunks=retrieved_chunks)

    try:
        llm_service = llm_service_factory()
        llm_start_time = perf_counter()
        answer = llm_service.generate_answer(prompt)
        llm_latency_ms = int((perf_counter() - llm_start_time) * 1000)
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    sources = build_chat_sources(retrieved_chunks)

    try:
        analytics_service.log_chat_interaction(
            document_id=request.document_id,
            question=request.question,
            answer=answer,
            retrieved_chunks=retrieved_chunks,
            sources=sources,
            llm_provider=getattr(llm_service, "provider", None),
            llm_model_name=getattr(
                llm_service,
                "model_name",
                getattr(llm_service, "model", llm_service.__class__.__name__),
            ),
            llm_latency_ms=llm_latency_ms,
        )
    except AnalyticsLoggingError:
        pass

    return ChatResponse(
        answer=answer,
        sources=sources,
    )
