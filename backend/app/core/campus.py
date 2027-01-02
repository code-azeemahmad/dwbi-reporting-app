"""Days on campus. Pakistan has no daylight saving time, so a fixed offset is exact."""

from datetime import date, datetime, time, timedelta, timezone

CAMPUS = timezone(timedelta(hours=5), "PKT")


def today() -> date:
    return datetime.now(CAMPUS).date()


def start_of_day(day: date) -> datetime:
    return datetime.combine(day, time(), CAMPUS)
