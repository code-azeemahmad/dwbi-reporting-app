"""Initial deployment data (PRD: Computer Science Department, two-story building, 12 rooms).

This is seed *data*, applied once by `python -m app.cli seed`. The application never
depends on these values; everything here is editable afterwards through the admin UI.
"""

DEPARTMENT = {
    "name": "Computer Science Department",
    "code": "CSE",
    "description": "Initial deployment department",
}

BUILDING = {"name": "CSE Building", "address": None}

# (floor_number, floor_name, [room numbers])
FLOORS = [
    (1, "First Floor", ["101", "102", "103", "104", "105", "106"]),
    (2, "Second Floor", ["201", "202", "203", "204", "205", "206"]),
]

# (name, description, is_financial)
CATEGORIES = [
    ("Wiring / Electrical", "Sockets, switches, wiring and electrical faults", False),
    ("Lighting", "Lights, tubes and fixtures", False),
    ("Cleanliness", "Cleaning and hygiene", False),
    ("Furniture", "Desks, chairs, boards and cabinets", False),
    ("Plumbing", "Taps, pipes, washrooms and leaks", False),
    ("Infrastructure", "Walls, doors, windows, ceilings and floors", False),
    ("Financial", "Budget or purchase requests", True),
    ("Other", "Anything not covered above", False),
]

# Local demo accounts (only with --demo, never in production): (email, name, role)
DEMO_USERS = [
    ("teacher@example.edu", "Demo Teacher", "teacher"),
    ("teacher2@example.edu", "Second Teacher", "teacher"),
    ("officer@example.edu", "Demo Convenience Officer", "convenience_officer"),
    ("chairman@example.edu", "Demo Chairman", "chairman"),
    ("maintenance@example.edu", "Demo Maintenance Staff", "maintenance_staff"),
]
