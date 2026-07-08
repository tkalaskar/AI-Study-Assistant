{{ config(severity='error') }}

select
    message_id,
    count(*) as duplicate_count
from {{ source('rag_app', 'chat_messages') }}
group by 1
having count(*) > 1

