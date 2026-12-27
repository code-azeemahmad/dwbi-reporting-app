select {{ hash_key(['person']) }} as person_hk, * from {{ source('lakehouse', 'people') }}
