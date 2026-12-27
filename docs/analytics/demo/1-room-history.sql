-- Type 2 history: EE-106 was a lecture theatre and became a lab in May 2026.
-- Each issue points at the version of the room that was valid when it was reported.
SELECT r.version, r.room_type, r.capacity,
       (r.valid_from AT TIME ZONE 'Asia/Karachi')::date AS valid_from,
       (r.valid_to AT TIME ZONE 'Asia/Karachi')::date AS valid_to,
       count(i.issue_number) AS issues
FROM mart.dim_room r LEFT JOIN mart.fct_issue_lifecycle i USING (room_key)
WHERE r.room_number = 'EE-106'
GROUP BY r.room_key, r.version, r.room_type, r.capacity, r.valid_from, r.valid_to
ORDER BY r.version;
