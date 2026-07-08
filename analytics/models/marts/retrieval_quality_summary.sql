{{ config(materialized='view') }}

with user_question_conversations as (
    select distinct
        created_at::date as usage_date,
        document_id,
        conversation_id
    from {{ source('rag_app', 'chat_messages') }}
    where role = 'user'
),

user_questions_by_document_date as (
    select
        usage_date,
        document_id,
        count(distinct conversation_id) as user_question_conversations
    from user_question_conversations
    group by 1, 2
),

retrieval_by_conversation as (
    select
        created_at::date as usage_date,
        document_id,
        conversation_id,
        count(*) as retrieved_chunks,
        count(distinct page_number) as distinct_pages_retrieved,
        avg(similarity_score) as avg_similarity_score,
        max(similarity_score) filter (where rank = 1) as top_similarity_score,
        count(*) filter (where similarity_score < 0.50) as low_similarity_chunks
    from {{ source('rag_app', 'retrieval_events') }}
    group by 1, 2, 3
),

retrieval_by_document_date as (
    select
        usage_date,
        document_id,
        count(distinct conversation_id) as retrieval_conversations,
        sum(retrieved_chunks) as retrieved_chunks,
        avg(retrieved_chunks) as avg_chunks_per_query,
        avg(distinct_pages_retrieved) as avg_pages_per_query,
        avg(avg_similarity_score) as avg_similarity_score,
        avg(top_similarity_score) as avg_top_similarity_score,
        sum(low_similarity_chunks) as low_similarity_chunks
    from retrieval_by_conversation
    group by 1, 2
),

all_document_dates as (
    select usage_date, document_id from user_question_conversations
    union
    select usage_date, document_id from retrieval_by_conversation
)

select
    all_document_dates.usage_date,
    all_document_dates.document_id,
    coalesce(user_questions_by_document_date.user_question_conversations, 0)
        as user_question_conversations,
    coalesce(retrieval_by_document_date.retrieval_conversations, 0)
        as retrieval_conversations,
    greatest(
        coalesce(user_questions_by_document_date.user_question_conversations, 0)
        - coalesce(retrieval_by_document_date.retrieval_conversations, 0),
        0
    )
        as missing_retrieval_conversations,
    coalesce(retrieval_by_document_date.retrieved_chunks, 0) as retrieved_chunks,
    retrieval_by_document_date.avg_chunks_per_query,
    retrieval_by_document_date.avg_pages_per_query,
    retrieval_by_document_date.avg_similarity_score,
    retrieval_by_document_date.avg_top_similarity_score,
    coalesce(retrieval_by_document_date.low_similarity_chunks, 0)
        as low_similarity_chunks
from all_document_dates
left join user_questions_by_document_date
    on all_document_dates.usage_date = user_questions_by_document_date.usage_date
    and all_document_dates.document_id = user_questions_by_document_date.document_id
left join retrieval_by_document_date
    on all_document_dates.usage_date = retrieval_by_document_date.usage_date
    and all_document_dates.document_id = retrieval_by_document_date.document_id
