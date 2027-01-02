"""Initial deployment data: the university's departments, buildings, floors and rooms.

This is seed *data*, applied by `python -m app.cli seed`. The application never depends on
these values; everything here is editable afterwards through the admin UI, and a
department that already exists is left exactly as it is.
"""

from dataclasses import dataclass

# Teachers self-sign-up with an address at this domain (exact match). Students use
# student.uet.edu.pk, which is deliberately not accepted: every sign-up is a teacher.
STAFF_EMAIL_DOMAIN = "uet.edu.pk"


@dataclass(frozen=True)
class BuildingSeed:
    name: str
    ground: list[str]
    first: list[str]

    @property
    def floors(self) -> list[tuple[int, str, list[str]]]:
        """(floor_number, floor_name, [room numbers])"""
        return [(0, "Ground Floor", self.ground), (1, "First Floor", self.first)]


@dataclass(frozen=True)
class DepartmentSeed:
    code: str  # appears in issue numbers, e.g. CIV-2026-00001
    name: str
    buildings: list[BuildingSeed]


def _placeholder_building(name: str, prefix: str, ground: int, first: int) -> BuildingSeed:
    """Made-up rooms (CH-001..., CH-101...) until the real layout is entered by an admin."""
    return BuildingSeed(
        name,
        [f"{prefix}-{n:03}" for n in range(1, ground + 1)],
        [f"{prefix}-{n:03}" for n in range(101, first + 101)],
    )


_COMPUTER_SCIENCE = DepartmentSeed(
    "CSE",
    "Computer Science Department",
    [
        BuildingSeed(
            "CS Lecture Theatres",
            [f"N{n}" for n in range(1, 7)],
            [f"N{n}" for n in range(7, 13)],
        ),
        BuildingSeed("CS Labs", ["Lab 1", "Lab 2"], ["Lab 3", "Lab 4"]),
    ],
)

# (code, name, building, room prefix, ground-floor rooms, first-floor rooms)
_PLACEHOLDER_LAYOUTS = [
    ("CHE", "Chemical Engineering Department", "Chemical Engineering Building", "CH", 6, 6),
    ("CIV", "Civil Engineering Department", "Civil Engineering Building", "CE", 8, 8),
    ("MEC", "Mechanical Engineering Department", "Mechanical Engineering Building", "ME", 8, 7),
    ("ELE", "Electrical Engineering Department", "Electrical Engineering Building", "EE", 8, 8),
    ("MCT", "Mechatronics Engineering Department", "Mechatronics Building", "MT", 5, 5),
    ("DSC", "Data Science Department", "Data Science Building", "DS", 4, 5),
    ("HUM", "Humanities Department", "Humanities Building", "HU", 5, 4),
    ("ISL", "Islamic Studies Department", "Islamic Studies Building", "IS", 4, 4),
    ("TRN", "Transportation Engineering Department", "Transportation Building", "TE", 5, 4),
    ("POL", "Polymer Engineering Department", "Polymer Engineering Building", "PE", 5, 5),
    ("AUT", "Automotive Engineering Department", "Automotive Engineering Building", "AE", 5, 4),
    ("KICS", "Al-Khawarizmi Institute of Computer Science (KICS)", "KICS Building", "KI", 6, 6),
    ("PHY", "Physics Department", "Physics Building", "PH", 6, 5),
    ("MTH", "Mathematics (Maths) Department", "Mathematics Building", "MA", 6, 6),
]

DEPARTMENTS = [
    _COMPUTER_SCIENCE,
    *(
        DepartmentSeed(code, name, [_placeholder_building(building, prefix, ground, first)])
        for code, name, building, prefix, ground, first in _PLACEHOLDER_LAYOUTS
    ),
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

# Local demo accounts (only with --demo, never in production).
# Teachers of the Computer Science department: (email, name)
DEMO_DEPARTMENT_CODE = "CSE"
DEMO_TEACHERS = [
    ("teacher@example.edu", "Demo Teacher"),
    ("teacher2@example.edu", "Second Teacher"),
]

# The central maintenance office serves every department.
DEMO_MAINTENANCE_OFFICER = ("maintenance@example.edu", "Demo Maintenance Officer")


def demo_chairman(code: str) -> tuple[str, str]:
    """(email, name) of the placeholder chairman of a department."""
    if code == DEMO_DEPARTMENT_CODE:
        return "chairman@example.edu", "Demo Chairman"
    return f"chairman.{code.lower()}@example.edu", f"Demo Chairman ({code})"
