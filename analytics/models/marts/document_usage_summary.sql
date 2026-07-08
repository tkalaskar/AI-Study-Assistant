{{ config(materialized='view') }}

with chat_by_document as (
    select
        document_id,
        count(distinct conversation_id) as conversations_started,
        count(*) filter (where role = 'user') as user_questions,
        count(*) filter (where role = 'assistant') as assistant_answers,
        min(created_at) as first_chat_at,
        max(created_at) as last_chat_at
    from {{ source('rag_app', 'chat_messages') }}
    group by 1
),

retrieval_by_conversation as (
    select
        document_id,
        conversation_id,
        count(*) as retrieved_chunks
    from {{ source('rag_app', 'retrieval_events') }}
    group by 1, 2
),

retrieval_by_document as (
    select
        document_id,
        count(*) as retrieval_events,
        count(distinct conversation_id) as retrieval_conversations,
        count(distinct page_number) as pages_retrieved,
        avg(similarity_score) as avg_similarity_score,
        avg(similarity_score) filter (where rank = 1) as avg_top_similarity_score
    from {{ source('rag_app', 'retrieval_events') }}
    group by 1
),

retrieval_chunks_by_document as (
    select
        document_id,
        avg(retrieved_chunks) as avg_retrieved_chunks_per_conversation
    from retrieval_by_conversation
    group by 1
),

llm_by_document as (
    select
        document_id,
        count(*) as llm_calls,
        avg(latency_ms) as avg_llm_latency_ms,
        percentile_cont(0.95) within group (order by latency_ms) as p95_llm_latency_ms
    from {{ source('rag_app', 'llm_events') }}
    group by 1
),

feedback_by_document as (
    select
        document_id,
        count(*) as feedback_count,
        count(*) filter (where rating = 'up') as thumbs_up_count,
        count(*) filter (where rating = 'down') as thumbs_down_count
    from {{ source('rag_app', 'user_feedback') }}
    group by 1
)

select
    documents.document_id,
    documents.filename,
    documents.uploaded_at,
    documents.page_count,
    documents.chunks_created,
    documents.file_size_bytes,
    documents.content_type,
    coalesce(chat_by_document.conversations_started, 0) as conversations_started,
    coalesce(chat_by_document.user_questions, 0) as user_questions,
    coalesce(chat_by_document.assistant_answers, 0) as assistant_answers,
    chat_by_document.first_chat_at,
    chat_by_document.last_chat_at,
    coalesce(retrieval_by_document.retrieval_events, 0) as retrieval_events,
    coalesce(retrieval_by_document.retrieval_conversations, 0) as retrieval_conversations,
    coalesce(retrieval_by_document.pages_retrieved, 0) as pages_retrieved,
    retrieval_by_document.avg_similarity_score,
    retrieval_by_document.avg_top_similarity_score,
    retrieval_chunks_by_document.avg_retrieved_chunks_per_conversation,
    coalesce(llm_by_document.llm_calls, 0) as llm_calls,
    llm_by_document.avg_llm_latency_ms,
    llm_by_document.p95_llm_latency_ms,
    coalesce(feedback_by_document.feedback_count, 0) as feedback_count,
    coalesce(feedback_by_document.thumbs_up_count, 0) as thumbs_up_count,
    coalesce(feedback_by_document.thumbs_down_count, 0) as thumbs_down_count,
    case
        when coalesce(feedback_by_document.feedback_count, 0) = 0 then null
        else feedback_by_document.thumbs_up_count::double precision / feedback_by_document.feedback_count
    end as feedback_positive_rate
from {{ source('rag_app', 'documents') }} as documents
left join chat_by_document using (document_id)
left join retrieval_by_document using (document_id)
left join retrieval_chunks_by_document using (document_id)
left join llm_by_document using (document_id)
left join feedback_by_document using (document_id)

