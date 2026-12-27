-- "How many issues were open at the end of each month?" asked of the application's own
-- structure (a copy of its status history). Every open period has to be rebuilt first.
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF)
WITH steps AS (
    SELECT new_status, changed_at AS started,
           lead(changed_at) OVER (PARTITION BY issue_number ORDER BY changed_at, event_id) AS finished
    FROM raw.status_changes
), month_ends AS (
    SELECT day::date AS month_end, (day::date + 1)::timestamp AT TIME ZONE 'Asia/Karachi' AS midnight
    FROM generate_series(timestamp '2025-06-30', timestamp '2026-11-30', interval '1 day') AS day
    WHERE extract(day FROM day + interval '1 day') = 1
)
SELECT month_end, count(*) AS open_issues
FROM month_ends JOIN steps ON started <= midnight AND (finished IS NULL OR finished > midnight)
WHERE new_status IN ('submitted', 'under_review', 'approved', 'assigned', 'in_progress')
GROUP BY month_end ORDER BY month_end;
