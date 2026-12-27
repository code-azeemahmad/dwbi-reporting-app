-- The same question asked of the star schema: the daily snapshot already has the answer.
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF)
SELECT d.full_date AS month_end, sum(f.open_count) AS open_issues
FROM mart.fct_open_issue_daily f JOIN mart.dim_date d USING (date_key)
WHERE extract(day FROM d.full_date + 1) = 1
GROUP BY d.full_date ORDER BY d.full_date;
