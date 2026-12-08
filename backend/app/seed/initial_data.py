"""Initial deployment data (PRD: Computer Science Department, two-story building, 12 rooms).

This is seed *data*, applied once by `python -m app.cli seed`. The application never
depends on these values; everything here is editable afterwards through the admin UI.
"""

DEPARTMENT = {
    "name": "Computer Science Department",
    "code": "CSE",
    "description": "Initial deployment department",
    # Teachers self-sign-up with an address at one of these domains (exact match).
    "email_domains": ["uet.edu.pk", "student.uet.edu.pk"],
}

BUILDING = {"name": "CSE Building", "address": None}

# (floor_number, floor_name, [room numbers]); CS rooms are indexed N1..N12 across floors.
FLOORS = [
    (1, "First Floor", [f"N{i}" for i in range(1, 7)]),
    (2, "Second Floor", [f"N{i}" for i in range(7, 13)]),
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

# Ready-made report text per category: {name: (title, description)}. The report form
# fills these in when the category is picked; the reporter can overwrite them.
CATEGORY_TEMPLATES = {
    "Wiring / Electrical": (
        "Electrical fault",
        "A socket, switch or wiring here is not working properly. "
        "Please send an electrician to inspect and repair it.",
    ),
    "Lighting": (
        "Lights not working",
        "One or more lights here are not working or are flickering. Please repair or replace them.",
    ),
    "Cleanliness": (
        "Area needs cleaning",
        "This area needs cleaning: the floor is dirty and the dustbins need emptying. "
        "Please arrange cleaning as soon as possible.",
    ),
    "Furniture": (
        "Damaged furniture",
        "Some furniture here (desks, chairs, board or cabinets) is broken or damaged. "
        "Please repair or replace it.",
    ),
    "Plumbing": (
        "Plumbing problem",
        "There is a plumbing problem here: a leaking tap or pipe, a blocked drain or a "
        "washroom fault. Please send a plumber to fix it.",
    ),
    "Infrastructure": (
        "Building repair needed",
        "A wall, door, window, ceiling or floor here is damaged and needs repair.",
    ),
    "Financial": (
        "Purchase request",
        "Request to purchase the following for the department:\n\nItems and quantity:\nReason:",
    ),
}

# Local demo accounts (only with --demo, never in production): (email, name, role)
DEMO_USERS = [
    ("teacher@example.edu", "Demo Teacher", "teacher"),
    ("teacher2@example.edu", "Second Teacher", "teacher"),
    ("officer@example.edu", "Demo Convenience Officer", "convenience_officer"),
    ("chairman@example.edu", "Demo Chairman", "chairman"),
    ("maintenance@example.edu", "Demo Maintenance Staff", "maintenance_staff"),
]
