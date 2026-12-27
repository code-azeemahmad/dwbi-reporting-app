select * from (values
    (1, 'low', 'Low'), (2, 'medium', 'Medium'), (3, 'high', 'High'), (4, 'critical', 'Critical')
) as t (priority_key, priority, priority_name)
