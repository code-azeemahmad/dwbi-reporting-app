{# Hash key of one or more business keys; NULL when the first one is missing. #}
{% macro hash_key(columns) -%}
    case when {{ columns[0] }} is null then null else md5(
        {%- for c in columns %}coalesce({{ c }}::text, ''){% if not loop.last %} || '||' || {% endif %}{% endfor -%}
    ) end
{%- endmacro %}

{# Fingerprint of the descriptive columns: a new one means something changed. #}
{% macro hash_diff(columns) -%}
    md5(
        {%- for c in columns %}coalesce({{ c }}::text, '~'){% if not loop.last %} || '||' || {% endif %}{% endfor -%}
    )
{%- endmacro %}

{% macro load_columns(source) -%}
    '{{ var("load_date") }}'::timestamptz as load_date, '{{ source }}'::text as record_source
{%- endmacro %}

{# Hub: one row per business key, the first time any source mentions it. #}
{% macro hub(key, business_key, sources) %}
with incoming as (
    {% for model, record_source in sources %}
    select {{ key }}, {{ business_key }}, {{ loop.index }} as source_order, '{{ record_source }}'::text as record_source
    from {{ model }} where {{ key }} is not null
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
), first_seen as (
    select distinct on ({{ key }}) {{ key }}, {{ business_key }}, record_source
    from incoming order by {{ key }}, source_order
)
select {{ key }}, {{ business_key }}, '{{ var("load_date") }}'::timestamptz as load_date, record_source
from first_seen
{% if is_incremental() %}
where not exists (select 1 from {{ this }} t where t.{{ key }} = first_seen.{{ key }})
{% endif %}
{% endmacro %}

{# Link: one row per combination of hub keys. #}
{% macro link(key, hub_keys, model, record_source) %}
select distinct on ({{ key }}) {{ key }}, {{ hub_keys | join(', ') }}, {{ load_columns(record_source) }}
from {{ model }} s
where {{ key }} is not null
{% if is_incremental() %}
and not exists (select 1 from {{ this }} t where t.{{ key }} = s.{{ key }})
{% endif %}
order by {{ key }}
{% endmacro %}

{# Satellite: a new row only when the descriptive columns differ from the latest version. #}
{% macro satellite(key, columns, model, record_source) %}
with incoming as (
    select {{ key }}, {{ columns | join(', ') }}, {{ hash_diff(columns) }} as hash_diff
    from {{ model }} where {{ key }} is not null
)
{% if is_incremental() %}
, latest as (
    select distinct on ({{ key }}) {{ key }}, hash_diff
    from {{ this }} order by {{ key }}, load_date desc
)
{% endif %}
select i.*, {{ load_columns(record_source) }}
from incoming i
{% if is_incremental() %}
left join latest l on l.{{ key }} = i.{{ key }}
where l.hash_diff is distinct from i.hash_diff
{% endif %}
{% endmacro %}

{# Effectivity satellite: which link applied to the driving key, and since when. A key that
   disappears from the source gets a row with is_active = false; one that returns, a new row. #}
{% macro effectivity(driving_key, link_key, model, record_source) %}
with incoming as (
    select {{ driving_key }}, {{ link_key }}, true as is_active from {{ model }}
)
{% if is_incremental() %}
, latest as (
    select distinct on ({{ driving_key }}) {{ driving_key }}, {{ link_key }}, is_active
    from {{ this }} order by {{ driving_key }}, load_date desc
), candidates as (
    select * from incoming
    union all
    select {{ driving_key }}, {{ link_key }}, false from latest l
    where l.is_active and not exists (select 1 from incoming i where i.{{ driving_key }} = l.{{ driving_key }})
)
select c.*, {{ load_columns(record_source) }}
from candidates c left join latest l on l.{{ driving_key }} = c.{{ driving_key }}
where (l.{{ link_key }}, l.is_active) is distinct from (c.{{ link_key }}, c.is_active)
{% else %}
select i.*, {{ load_columns(record_source) }} from incoming i
{% endif %}
{% endmacro %}

{# The latest row per key of a satellite. #}
{% macro latest(model, key) -%}
    (select distinct on ({{ key }}) * from {{ model }} order by {{ key }}, load_date desc)
{%- endmacro %}
