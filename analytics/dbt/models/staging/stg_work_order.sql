select
    {{ hash_key(['work_order_no']) }} as work_order_hk,
    {{ hash_key(['issue_number']) }} as issue_hk,
    {{ hash_key(['vendor']) }} as vendor_hk,
    {{ hash_key(['work_order_no', 'issue_number', 'vendor']) }} as work_order_issue_hk,
    *
from {{ source('lakehouse', 'work_orders') }}
