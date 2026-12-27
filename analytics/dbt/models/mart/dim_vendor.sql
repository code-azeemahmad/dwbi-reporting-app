select row_number() over (order by vendor)::int as vendor_key, vendor as vendor_name
from {{ ref('hub_vendor') }}
