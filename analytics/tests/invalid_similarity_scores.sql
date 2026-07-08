{{ config(severity='error') }}

select
    retrieval_event_id,
    conversation_id,
    document_id,
    chunk_id,
    similarity_score
from {{ source('rag_app', 'retrieval_events') }}
where similarity_score is null
    or similarity_score < 0.0
    or similarity_score > 1.0

