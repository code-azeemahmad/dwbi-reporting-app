-- The login the application uses. Without a scope it sees nothing at all.
SET ROLE warehouse_reader;
SELECT 'no scope' AS scope, count(*) AS issues FROM mart.fct_issue_lifecycle;

RESET ROLE;
SELECT department_id AS civil FROM mart.dim_department WHERE department_code = 'CIV' AND is_current \gset
SET ROLE warehouse_reader;
SELECT set_config('app.scope', 'department', false) AS scope,
       set_config('app.department_id', :'civil', false) IS NOT NULL AS department_set;
SELECT 'Civil only' AS scope, count(*) AS issues, count(DISTINCT department_id) AS departments
FROM mart.fct_issue_lifecycle;

SELECT set_config('app.scope', 'university', false) AS scope;
SELECT 'university' AS scope, count(*) AS issues, count(DISTINCT department_id) AS departments
FROM mart.fct_issue_lifecycle;
