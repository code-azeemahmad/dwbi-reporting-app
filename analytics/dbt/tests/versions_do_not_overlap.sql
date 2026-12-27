{% for table, id in [('dim_room', 'room_id'), ('dim_department', 'department_id')] %}
select '{{ table }}' as dimension, a.{{ id }} as id, a.version
from {{ ref(table) }} a join {{ ref(table) }} b
    on a.{{ id }} = b.{{ id }} and a.version < b.version and a.valid_to > b.valid_from
{% if not loop.last %}union all{% endif %}
{% endfor %}
