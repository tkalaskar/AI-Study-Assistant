{{ config(materialized='view') }}

select
    created_at::date as usage_date,
    coalesce(provider, 'unknown') as provider,
    model_name,
    count(*) as llm_calls,
    avg(latency_ms) as avg_latency_ms,
    percentile_cont(0.50) within group (order by latency_ms) as p50_latency_ms,
    percentile_cont(0.95) within group (order by latency_ms) as p95_latency_ms,
    min(latency_ms) as min_latency_ms,
    max(latency_ms) as max_latency_ms,
    count(*) filter (where latency_ms > 10000) as slow_call_count,
    count(*) filter (where latency_ms < 0 or latency_ms > 600000)
        as impossible_latency_count
from {{ source('rag_app', 'llm_events') }}
group by 1, 2, 3

