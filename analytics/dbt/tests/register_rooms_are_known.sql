{{ config(severity='warn') }}
select department_code, building, room_number from {{ ref('stg_room_register') }} where room_hk is null
