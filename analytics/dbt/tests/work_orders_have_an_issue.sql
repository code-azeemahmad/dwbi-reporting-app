{{ config(severity='warn') }}
select w.work_order_no from {{ ref('stg_work_order') }} w
where not exists (select 1 from {{ ref('bv_issue_current') }} i where i.issue_hk = w.issue_hk)
