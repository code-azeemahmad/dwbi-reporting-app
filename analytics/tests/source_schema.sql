-- The columns of the application's tables that matter here, including private ones that
-- must never reach the lake (marked PRIVATE in the data).
CREATE SCHEMA dwbi_project;
SET search_path = dwbi_project;
CREATE TABLE departments (id uuid PRIMARY KEY, code text, name text, is_active bool DEFAULT true);
CREATE TABLE buildings (id uuid PRIMARY KEY, department_id uuid, name text, is_active bool DEFAULT true);
CREATE TABLE floors (id uuid PRIMARY KEY, building_id uuid, name text, floor_number int, is_active bool DEFAULT true);
CREATE TABLE rooms (id uuid PRIMARY KEY, floor_id uuid, room_number text, room_name text, is_active bool DEFAULT true);
CREATE TABLE issue_categories (id uuid PRIMARY KEY, name text, is_financial bool, is_active bool DEFAULT true);
CREATE TABLE users (id uuid PRIMARY KEY, full_name text, email text, hashed_password text);
CREATE TABLE roles (id int PRIMARY KEY, name text);
CREATE TABLE user_roles (user_id uuid, role_id int, department_id uuid);
CREATE TABLE issues (
    id uuid PRIMARY KEY, issue_number text UNIQUE, department_id uuid, building_id uuid, floor_id uuid,
    room_id uuid, category_id uuid, created_by uuid, title text, description text, priority text, status text,
    estimated_cost numeric(12, 2), requested_budget numeric(12, 2), justification text, duplicate_of_id uuid,
    resolved_at timestamptz, closed_at timestamptz, created_at timestamptz);
CREATE TABLE issue_images (id uuid PRIMARY KEY, issue_id uuid);
CREATE TABLE issue_status_history (
    id uuid PRIMARY KEY, issue_id uuid, changed_by uuid, old_status text, new_status text, reason text,
    created_at timestamptz);

INSERT INTO departments VALUES ('d0000000-0000-0000-0000-000000000001', 'AAA', 'Alpha'),
                               ('d0000000-0000-0000-0000-000000000002', 'BBB', 'Beta');
INSERT INTO buildings VALUES ('b0000000-0000-0000-0000-000000000001', 'd0000000-0000-0000-0000-000000000001', 'Alpha Block'),
                             ('b0000000-0000-0000-0000-000000000002', 'd0000000-0000-0000-0000-000000000002', 'Beta Block');
INSERT INTO floors VALUES ('f0000000-0000-0000-0000-000000000001', 'b0000000-0000-0000-0000-000000000001', 'Ground', 0),
                          ('f0000000-0000-0000-0000-000000000002', 'b0000000-0000-0000-0000-000000000002', 'Ground', 0);
INSERT INTO rooms VALUES ('a0000000-0000-0000-0000-000000000001', 'f0000000-0000-0000-0000-000000000001', '101'),
                         ('a0000000-0000-0000-0000-000000000002', 'f0000000-0000-0000-0000-000000000002', '201');
INSERT INTO issue_categories VALUES ('c0000000-0000-0000-0000-000000000001', 'Plumbing', false),
                                    ('c0000000-0000-0000-0000-000000000002', 'Financial', true);
INSERT INTO roles VALUES (2, 'teacher'), (3, 'chairman');
INSERT INTO users VALUES
    ('e0000000-0000-0000-0000-000000000001', 'PRIVATE Name', 'PRIVATE@sample.invalid', 'PRIVATE-hash'),
    ('e0000000-0000-0000-0000-000000000002', 'PRIVATE Chair', 'PRIVATE@uni.edu', 'PRIVATE-hash');
INSERT INTO user_roles VALUES ('e0000000-0000-0000-0000-000000000001', 2, 'd0000000-0000-0000-0000-000000000001'),
                              ('e0000000-0000-0000-0000-000000000002', 3, 'd0000000-0000-0000-0000-000000000001');

-- AAA-1: fixed in two days, then reopened and fixed again. AAA-2: open for 20 days.
-- AAA-3: a request without a room, reported just now. BBB-1: rejected.
INSERT INTO issues VALUES
    ('10000000-0000-0000-0000-000000000001', 'AAA-1', 'd0000000-0000-0000-0000-000000000001', null, null,
     'a0000000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000001', 'e0000000-0000-0000-0000-000000000001',
     'PRIVATE title', 'PRIVATE description', 'high', 'resolved', null, null, null, null,
     now() - interval '30 days', null, now() - interval '40 days'),
    ('10000000-0000-0000-0000-000000000002', 'AAA-2', 'd0000000-0000-0000-0000-000000000001', null, null,
     'a0000000-0000-0000-0000-000000000001', 'c0000000-0000-0000-0000-000000000001', 'e0000000-0000-0000-0000-000000000001',
     'PRIVATE title', 'PRIVATE description', 'low', 'under_review', null, null, null, null,
     null, null, now() - interval '20 days'),
    ('10000000-0000-0000-0000-000000000003', 'AAA-3', 'd0000000-0000-0000-0000-000000000001', null, null,
     null, 'c0000000-0000-0000-0000-000000000002', 'e0000000-0000-0000-0000-000000000001',
     'PRIVATE title', 'PRIVATE description', 'medium', 'submitted', 1000, 1200, 'PRIVATE reason', null,
     null, null, now() - interval '1 minute'),
    ('10000000-0000-0000-0000-000000000004', 'BBB-1', 'd0000000-0000-0000-0000-000000000002', null, null,
     'a0000000-0000-0000-0000-000000000002', 'c0000000-0000-0000-0000-000000000001', 'e0000000-0000-0000-0000-000000000001',
     'PRIVATE title', 'PRIVATE description', 'low', 'rejected', null, null, null, null,
     null, null, now() - interval '10 days');
INSERT INTO issue_status_history
SELECT gen_random_uuid(), ('10000000-0000-0000-0000-00000000000' || n)::uuid,
       ('e0000000-0000-0000-0000-00000000000' || CASE WHEN old IS NULL THEN 1 ELSE 2 END)::uuid,
       old, new, 'PRIVATE reason', now() - ago
FROM (VALUES
    (1, null, 'submitted', interval '40 days'), (1, 'submitted', 'under_review', interval '39 days'),
    (1, 'under_review', 'approved', interval '39 days' - interval '6 hours'),
    (1, 'approved', 'in_progress', interval '38 days 12 hours'), (1, 'in_progress', 'resolved', interval '38 days'),
    (1, 'resolved', 'under_review', interval '35 days'), (1, 'under_review', 'approved', interval '34 days'),
    -- The officer hands it back once before starting.
    (1, 'approved', 'assigned', interval '33 days'), (1, 'assigned', 'approved', interval '32 days 12 hours'),
    (1, 'approved', 'assigned', interval '32 days 6 hours'), (1, 'assigned', 'in_progress', interval '32 days'),
    (1, 'in_progress', 'resolved', interval '30 days'),
    (2, null, 'submitted', interval '20 days'), (2, 'submitted', 'under_review', interval '19 days'),
    (3, null, 'submitted', interval '1 minute'),
    (4, null, 'submitted', interval '10 days'), (4, 'submitted', 'rejected', interval '9 days')
) AS t (n, old, new, ago);
