{{ config(severity='error') }}

select message_id, conversation_id, document_id, role, created_at
from {{ source('rag_app', 'chat_messages') }}
where message_id is null

