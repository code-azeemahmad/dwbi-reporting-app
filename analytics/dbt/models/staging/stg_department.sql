select {{ hash_key(['department_id']) }} as department_hk, * from {{ source('lakehouse', 'departments') }}
