{{ config(materialized='view') }}

select
    created_at::date as feedback_date,
    document_id,
    count(*) as feedback_count,
    count(*) filter (where rating = 'up') as thumbs_up_count,
    count(*) filter (where rating = 'down') as thumbs_down_count,
    case
        when count(*) = 0 then null
        else count(*) filter (where rating = 'up')::double precision / count(*)
    end as feedback_positive_rate,
    count(*) filter (where comment_hash is not null) as comments_count,
    avg(comment_length) filter (where comment_length is not null) as avg_comment_length,
    count(*) filter (where message_id is not null) as feedback_with_message_count
from {{ source('rag_app', 'user_feedback') }}
group by 1, 2

