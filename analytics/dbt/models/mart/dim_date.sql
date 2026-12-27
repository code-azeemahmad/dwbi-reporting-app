{{ config(indexes=[{'columns': ['date_key'], 'unique': true}]) }}
with bounds as (
    select date_trunc('year', least(min(created_at), {{ snapshot_at() }}))::date as first_day,
        (date_trunc('year', {{ snapshot_at() }}) + interval '2 years - 1 day')::date as last_day
    from {{ ref('bv_issue_current') }}
), days as (
    select generate_series(first_day, last_day, interval '1 day')::date as day from bounds
)
select
    {{ date_key('day') }} as date_key,
    day as full_date,
    extract(year from day)::int as year,
    extract(quarter from day)::int as quarter,
    extract(month from day)::int as month,
    to_char(day, 'FMMonth') as month_name,
    to_char(day, 'YYYY-MM') as year_month,
    extract(week from day)::int as iso_week,
    extract(isodow from day)::int as day_of_week,
    to_char(day, 'FMDay') as day_name,
    extract(isodow from day) >= 6 as is_weekend,
    case when extract(month from day) in (12, 1, 2) then 'Winter'
        when extract(month from day) in (3, 4) then 'Spring'
        when extract(month from day) in (5, 6) then 'Summer'
        when extract(month from day) in (7, 8, 9) then 'Monsoon'
        else 'Autumn' end as season,
    case when extract(month from day) in (9, 10, 11, 12, 1) then 'Fall semester'
        when extract(month from day) in (2, 3, 4, 5, 6) then 'Spring semester'
        else 'Summer break' end as academic_term
from days
union all
select -1, null, null, null, null, 'Not yet', null, null, null, null, null, null, null
