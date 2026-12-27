-- The data vault keeps every version of an issue that a pipeline run saw.
-- Shows the issues with more than one version, the most recently changed first.
SELECT h.issue_number, s.status, s.is_deleted, s.load_date, s.record_source
FROM vault.sat_issue_app s JOIN vault.hub_issue h USING (issue_hk)
WHERE s.issue_hk IN (
    SELECT issue_hk FROM vault.sat_issue_app GROUP BY issue_hk HAVING count(*) > 1
    ORDER BY max(load_date) DESC LIMIT 5
)
ORDER BY h.issue_number, s.load_date;
