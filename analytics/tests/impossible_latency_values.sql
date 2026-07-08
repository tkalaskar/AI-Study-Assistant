{{ config(severity='error') }}

select
    llm_event_id,
    conversation_id,
    document_id,
    model_name,
    latency_ms,
    created_at
from {{ source('rag_app', 'llm_events') }}
where latency_ms is null
    or latency_ms < 0
    or latency_ms > 600000

