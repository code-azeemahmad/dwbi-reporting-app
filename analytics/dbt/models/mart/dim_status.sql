select * from (values
    (1, 'submitted', 'Submitted', 'Open', true),
    (2, 'under_review', 'Under review', 'Open', true),
    (3, 'approved', 'Approved', 'Open', true),
    (4, 'assigned', 'Assigned (no longer used)', 'Open', true),
    (5, 'in_progress', 'In progress', 'Open', true),
    (6, 'resolved', 'Resolved', 'Fixed', false),
    (7, 'closed', 'Closed', 'Fixed', false),
    (8, 'rejected', 'Rejected', 'Not acted on', false),
    (9, 'duplicate', 'Duplicate', 'Not acted on', false),
    (-1, 'none', 'New report', 'None', false)
) as t (status_key, status, status_name, status_group, is_open)
