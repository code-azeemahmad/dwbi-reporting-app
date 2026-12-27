-- Two business processes in one answer. Each fact is summed on its own, then the results
-- are joined on the shared (conformed) dimension, so no row is counted twice.
WITH reported AS (
    SELECT category_key, count(*) AS issues FROM mart.fct_issue_lifecycle GROUP BY category_key
), repaired AS (
    SELECT category_key, sum(total_cost) AS cost FROM mart.fct_work_order GROUP BY category_key
)
SELECT c.category_name, r.issues, w.cost AS repair_cost, round(w.cost / r.issues) AS cost_per_issue
FROM reported r LEFT JOIN repaired w USING (category_key) JOIN mart.dim_category c USING (category_key)
ORDER BY w.cost DESC NULLS LAST;
