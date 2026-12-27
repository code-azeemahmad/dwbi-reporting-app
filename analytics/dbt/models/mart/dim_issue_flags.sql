-- Junk dimension: every combination of the small yes/no facts about an issue.
select row_number() over (order by f, r, m, d, s)::int as flags_key,
    f as is_financial, r as was_reopened, m as has_photo_or_video, d as is_duplicate, s as is_sample
from (values (false), (true)) a (f), (values (false), (true)) b (r), (values (false), (true)) c (m),
    (values (false), (true)) e (d), (values (false), (true)) g (s)
