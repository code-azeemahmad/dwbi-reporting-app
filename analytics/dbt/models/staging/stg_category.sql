select {{ hash_key(['category_id']) }} as category_hk, * from {{ source('lakehouse', 'categories') }}
