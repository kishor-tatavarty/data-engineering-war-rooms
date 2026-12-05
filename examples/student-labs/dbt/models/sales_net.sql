{{ config(materialized='incremental', unique_key='sales_line_id', incremental_strategy='merge') }}

with changed_keys as (
    select sales_line_id from raw_sales
    where change_seq <= {{ var('upper_seq') }}
    {% if is_incremental() %} and change_seq > {{ var('lower_seq') }} {% endif %}
    union
    select sales_line_id from raw_returns
    where change_seq <= {{ var('upper_seq') }}
    {% if is_incremental() %} and change_seq > {{ var('lower_seq') }} {% endif %}
),
current_sales as (
    select * from raw_sales
    where change_seq <= {{ var('upper_seq') }}
    qualify row_number() over (partition by sales_line_id order by change_seq desc) = 1
),
current_returns as (
    select * from raw_returns
    where change_seq <= {{ var('upper_seq') }}
    qualify row_number() over (partition by return_id order by change_seq desc) = 1
),
returns_by_line as (
    select sales_line_id, sum(amount) as returned
    from current_returns group by sales_line_id
)
select s.sales_line_id, s.business_date,
       s.gross - coalesce(r.returned, 0) as net
from changed_keys k
join current_sales s using (sales_line_id)
left join returns_by_line r using (sales_line_id)
