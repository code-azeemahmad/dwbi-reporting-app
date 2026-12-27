"""The assumptions behind the sample data: what breaks, when, and how long repairs take.

These are invented, plausible values, not measurements. Categories are matched by name, so
one that an administrator added or renamed falls back to `DEFAULT_PROFILE`.
"""

from dataclasses import dataclass, field

# Month -> how much busier than normal.
_MONSOON = {6: 1.3, 7: 2.0, 8: 2.4, 9: 1.7}
_HOT_MONTHS = {5: 1.6, 6: 1.9, 7: 1.8, 8: 1.6}
_SEMESTER_START = {1: 1.7, 2: 1.5, 9: 2.0, 10: 1.4}
_SHORT_DAYS = {11: 1.4, 12: 1.6, 1: 1.6}
_BUDGET_SEASON = {5: 1.8, 6: 2.2}


@dataclass(frozen=True)
class CategoryProfile:
    weight: float
    problems: tuple[str, ...]
    seasonality: dict[int, float] = field(default_factory=dict)
    # Typical repair cost in PKR, and who does the work.
    labour: int = 1500
    material: int = 2500
    vendors: tuple[str, ...] = ("University Works Department",)


DEFAULT_PROFILE = CategoryProfile(0.4, ("General problem", "Needs attention"))

CATEGORY_PROFILES: dict[str, CategoryProfile] = {
    "Wiring / Electrical": CategoryProfile(
        2.2,
        (
            "Wall socket not working",
            "Ceiling fan not working",
            "Projector has no power",
            "Loose wiring near the board",
            "Circuit breaker keeps tripping",
            "Air conditioner not cooling",
        ),
        _HOT_MONTHS,
        labour=2500,
        material=4500,
        vendors=("Works Department (Electrical)", "Ravi Electric Services"),
    ),
    "Lighting": CategoryProfile(
        1.5,
        ("Tube lights not working", "Lights flickering", "Light switch broken"),
        _SHORT_DAYS,
        labour=800,
        material=1500,
        vendors=("Works Department (Electrical)", "Ravi Electric Services"),
    ),
    "Cleanliness": CategoryProfile(
        1.3,
        ("Floor not cleaned", "Dustbins overflowing", "Whiteboard badly stained"),
        _SEMESTER_START,
        labour=900,
        material=300,
        vendors=("Campus Janitorial Staff",),
    ),
    "Furniture": CategoryProfile(
        1.8,
        ("Broken chairs", "Desk damaged", "Whiteboard loose", "Lecture dais unstable"),
        _SEMESTER_START,
        labour=1800,
        material=5500,
        vendors=("Works Department (Carpentry)", "Shalimar Furniture Works"),
    ),
    "Plumbing": CategoryProfile(
        1.2,
        ("Water leaking from the ceiling", "Washroom tap leaking", "Blocked drain"),
        _MONSOON,
        labour=2200,
        material=3000,
        vendors=("Works Department (Plumbing)", "Mughalpura Plumbing Co."),
    ),
    "Infrastructure": CategoryProfile(
        0.9,
        ("Door does not close", "Window pane broken", "Damp wall", "Floor tiles loose"),
        _MONSOON,
        labour=6000,
        material=12000,
        vendors=("Works Department (Civil)", "Canal Road Builders"),
    ),
    "Financial": CategoryProfile(
        0.35,
        ("Purchase of a multimedia projector", "New computers", "Replacement chairs"),
        _BUDGET_SEASON,
        labour=1000,
        material=90000,
        vendors=("Central Purchase Office",),
    ),
    "Other": CategoryProfile(0.4, ("Noise from outside", "Room key missing", "Clock stopped")),
}

# Monday..Sunday: how likely a report is on each day.
WEEKDAY_WEIGHTS = (1.25, 1.1, 1.0, 1.0, 0.8, 0.15, 0.0)

# Usual hours spent in each step before moving on, for a normal department.
HOURS_TO_REVIEW = 9.0
HOURS_TO_APPROVE = 16.0
HOURS_TO_START = 26.0
HOURS_TO_RESOLVE = 40.0
HOURS_TO_CLOSE = 36.0
SPREAD = 0.75  # log-normal sigma: mostly quick, sometimes very slow

# The fastest and slowest departments, relative to a normal one.
FASTEST, SLOWEST = 0.6, 1.9
PRIORITY_SPEED = {"low": 1.4, "medium": 1.0, "high": 0.7, "critical": 0.4}
PRIORITY_WEIGHTS = {"low": 0.25, "medium": 0.45, "high": 0.23, "critical": 0.07}

REJECT_RATE = 0.07
DUPLICATE_RATE = 0.05
REOPEN_RATE = 0.06
STALL_RATE = 0.015  # a step that is forgotten for weeks
STALL_FACTOR = 14.0

REJECT_REASONS = (
    "Not a facility problem",
    "The room was checked and no fault was found",
    "Already covered by the yearly maintenance plan",
)
REOPEN_REASONS = ("The problem came back", "The repair did not hold", "Only partly fixed")
DUPLICATE_REASON = "The same problem was already reported"
