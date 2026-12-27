{% macro campus_date(column) -%}
    ({{ column }} at time zone '{{ var("campus_timezone") }}')::date
{%- endmacro %}

{# yyyymmdd key into dim_date; -1 is "not yet". #}
{% macro date_key(date) -%}
    coalesce(to_char({{ date }}, 'YYYYMMDD')::int, -1)
{%- endmacro %}

{% macro snapshot_at() -%}'{{ var("load_date") }}'::timestamptz{%- endmacro %}

{% macro hours_between(start, finish) -%}
    (extract(epoch from {{ finish }} - {{ start }}) / 3600.0)
{%- endmacro %}
