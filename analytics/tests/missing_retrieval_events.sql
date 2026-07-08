{{ config(severity='warn') }}

select
    chat_messages.conversation_id,
    chat_messages.document_id,
    min(chat_messages.created_at) as first_question_at,
    count(*) as user_question_count
from {{ source('rag_app', 'chat_messages') }} as chat_messages
left join {{ source('rag_app', 'retrieval_events') }} as retrieval_events
    on chat_messages.conversation_id = retrieval_events.conversation_id
    and chat_messages.document_id = retrieval_events.document_id
where chat_messages.role = 'user'
    and retrieval_events.retrieval_event_id is null
group by 1, 2

