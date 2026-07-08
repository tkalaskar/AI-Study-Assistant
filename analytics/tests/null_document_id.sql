{{ config(severity='error') }}

select 'documents' as source_table, document_id
from {{ source('rag_app', 'documents') }}
where document_id is null

union all

select 'chat_messages' as source_table, document_id
from {{ source('rag_app', 'chat_messages') }}
where document_id is null

union all

select 'retrieval_events' as source_table, document_id
from {{ source('rag_app', 'retrieval_events') }}
where document_id is null

union all

select 'llm_events' as source_table, document_id
from {{ source('rag_app', 'llm_events') }}
where document_id is null

union all

select 'user_feedback' as source_table, document_id
from {{ source('rag_app', 'user_feedback') }}
where document_id is null

