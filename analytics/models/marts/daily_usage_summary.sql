{{ config(materialized='view') }}

with documents_daily as (
    select
        uploaded_at::date as usage_date,
        count(*) as documents_uploaded,
        sum(page_count) as pages_uploaded,
        sum(chunks_created) as chunks_created
    from {{ source('rag_app', 'documents') }}
    group by 1
),

chat_daily as (
    select
        created_at::date as usage_date,
        count(distinct document_id) as active_documents,
        count(distinct conversation_id) as conversations_started,
        count(*) filter (where role = 'user') as user_questions,
        count(*) filter (where role = 'assistant') as assistant_answers,
        count(*) as total_chat_messages
    from {{ source('rag_app', 'chat_messages') }}
    group by 1
),

retrieval_by_conversation as (
    select
        created_at::date as usage_date,
        conversation_id,
        count(*) as retrieved_chunks
    from {{ source('rag_app', 'retrieval_events') }}
    group by 1, 2
),

retrieval_daily as (
    select
        created_at::date as usage_date,
        count(*) as retrieval_events,
        count(distinct conversation_id) as retrieval_conversations,
        avg(similarity_score) as avg_similarity_score,
        avg(similarity_score) filter (where rank = 1) as avg_top_similarity_score
    from {{ source('rag_app', 'retrieval_events') }}
    group by 1
),

retrieval_chunks_daily as (
    select
        usage_date,
        avg(retrieved_chunks) as avg_retrieved_chunks_per_conversation
    from retrieval_by_conversation
    group by 1
),

llm_daily as (
    select
        created_at::date as usage_date,
        count(*) as llm_calls,
        avg(latency_ms) as avg_llm_latency_ms,
        percentile_cont(0.95) within group (order by latency_ms) as p95_llm_latency_ms
    from {{ source('rag_app', 'llm_events') }}
    group by 1
),

feedback_daily as (
    select
        created_at::date as usage_date,
        count(*) as feedback_count,
        count(*) filter (where rating = 'up') as thumbs_up_count,
        count(*) filter (where rating = 'down') as thumbs_down_count
    from {{ source('rag_app', 'user_feedback') }}
    group by 1
),

all_dates as (
    select usage_date from documents_daily
    union
    select usage_date from chat_daily
    union
    select usage_date from retrieval_daily
    union
    select usage_date from llm_daily
    union
    select usage_date from feedback_daily
)

select
    all_dates.usage_date,
    coalesce(documents_daily.documents_uploaded, 0) as documents_uploaded,
    coalesce(documents_daily.pages_uploaded, 0) as pages_uploaded,
    coalesce(documents_daily.chunks_created, 0) as chunks_created,
    coalesce(chat_daily.active_documents, 0) as active_documents,
    coalesce(chat_daily.conversations_started, 0) as conversations_started,
    coalesce(chat_daily.user_questions, 0) as user_questions,
    coalesce(chat_daily.assistant_answers, 0) as assistant_answers,
    coalesce(chat_daily.total_chat_messages, 0) as total_chat_messages,
    coalesce(retrieval_daily.retrieval_events, 0) as retrieval_events,
    coalesce(retrieval_daily.retrieval_conversations, 0) as retrieval_conversations,
    retrieval_daily.avg_similarity_score,
    retrieval_daily.avg_top_similarity_score,
    retrieval_chunks_daily.avg_retrieved_chunks_per_conversation,
    coalesce(llm_daily.llm_calls, 0) as llm_calls,
    llm_daily.avg_llm_latency_ms,
    llm_daily.p95_llm_latency_ms,
    coalesce(feedback_daily.feedback_count, 0) as feedback_count,
    coalesce(feedback_daily.thumbs_up_count, 0) as thumbs_up_count,
    coalesce(feedback_daily.thumbs_down_count, 0) as thumbs_down_count,
    case
        when coalesce(feedback_daily.feedback_count, 0) = 0 then null
        else feedback_daily.thumbs_up_count::double precision / feedback_daily.feedback_count
    end as feedback_positive_rate
from all_dates
left join documents_daily using (usage_date)
left join chat_daily using (usage_date)
left join retrieval_daily using (usage_date)
left join retrieval_chunks_daily using (usage_date)
left join llm_daily using (usage_date)
left join feedback_daily using (usage_date)

