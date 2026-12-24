"""The numbers on the quality page. One function works them out, for the sample pilot and for the demo alike.

The sample pilot is INVENTED: 625 claims a week, made to show what the page looks
like after three weeks. The page always says so.
"""

import random
from functools import cache
from statistics import median

from pydantic import BaseModel

from .schemas import ClinicOut, Measure, QualityOut, WeekOut

CRITICAL_GOAL = 98.0


class Row(BaseModel):
    """One decided claim."""

    week: str
    clinic: str
    days: float
    minutes: float | None = None  # the app does not measure these two yet
    lane_kept: bool | None = None
    asked: bool = False
    reopened: bool = False
    critical: int = 4
    critical_right: int = 4
    rejected_without_person: bool = False


def percent(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def measure(name: str, value: float | None, goal: float, unit: str, higher: bool = False) -> Measure:
    met = None if value is None else value >= goal if higher else value <= goal
    return Measure(name=name, value=value, goal=goal, unit=unit, met=met)


def report(rows: list[Row], source: str, watched: set[str]) -> QualityOut:
    """Measures and clinics count the last week. The chart shows every week."""
    weeks = list(dict.fromkeys(row.week for row in rows))
    now = [row for row in rows if row.week == weeks[-1]] if weeks else []
    clinics = []
    for name in dict.fromkeys(row.clinic for row in now):
        own = [row for row in now if row.clinic == name]
        lanes = [row for row in own if row.lane_kept is not None]
        clinics.append(
            ClinicOut(
                name=name,
                claims=len(own),
                critical_right=percent(sum(row.critical_right for row in own), sum(row.critical for row in own)),
                lane_changed=percent(sum(not row.lane_kept for row in lanes), len(lanes)) if lanes else None,
                watched=name in watched,
            )
        )
    clinics.sort(key=lambda clinic: (clinic.critical_right, clinic.name))

    measures = []
    if now:
        minutes = [row.minutes for row in now if row.minutes is not None]
        lanes = [row.lane_kept for row in now if row.lane_kept is not None]
        measures = [
            measure("Median days to settle", round(median(row.days for row in now), 1), 3.0, "days"),
            measure("Hands-on minutes per claim", round(median(minutes), 1) if minutes else None, 12.0, "minutes"),
            measure("Sent back for documents", percent(sum(row.asked for row in now), len(now)), 18, "%"),
            measure("Decisions reopened", percent(sum(row.reopened for row in now), len(now)), 4, "%"),
            measure("Critical fields correct", percent(sum(r.critical_right for r in now), sum(r.critical for r in now)), CRITICAL_GOAL, "%", True),
            measure("Lane matches the assessor", percent(sum(lanes), len(lanes)) if lanes else None, 95, "%", True),
            measure("Rejected without a person", sum(row.rejected_without_person for row in now), 0, ""),
        ]
    return QualityOut(
        source=source,
        claims=len(now),
        measures=measures,
        weeks=[WeekOut(label=week, days=round(median(row.days for row in rows if row.week == week), 1)) for week in weeks],
        clinics=clinics,
        attention=clinics[0].name if clinics and clinics[0].critical_right < CRITICAL_GOAL else None,
    )


# clinic, claims a week, critical fields read wrong, lanes the assessor changed
SAMPLE_CLINICS = [("Klinik Teratai", 92, 22, 11), ("Klinik Kenanga Medika", 134, 7, 6), ("Klinik Sehat Bersama", 187, 9, 8), ("Klinik Melati", 212, 8, 7)]
SAMPLE_WEEKS = [("Before", 9.0), ("Week 1", 4.6), ("Week 2", 3.6), ("Week 3", 3.1)]


def around(middle: float, count: int, rng: random.Random) -> list[float]:
    """Values spread evenly on both sides of the middle, in a random order."""
    values = [middle * (0.4 + 1.2 * i / (count - 1)) for i in range(count)]
    rng.shuffle(values)
    return values


@cache
def sample_rows() -> list[Row]:
    rng = random.Random(24817)
    count = sum(claims for _, claims, _, _ in SAMPLE_CLINICS)
    rows = []
    for week, days in SAMPLE_WEEKS:
        waits, minutes = around(days, count, rng), around(11.8, count, rng)
        asked, reopened = set(rng.sample(range(count), 106)), set(rng.sample(range(count), 19))
        at = 0
        for clinic, claims, wrong, changed in SAMPLE_CLINICS:
            for i in range(claims):
                rows.append(
                    Row(
                        week=week, clinic=clinic, days=waits[at], minutes=minutes[at], asked=at in asked, reopened=at in reopened,
                        critical_right=3 if i < wrong else 4, lane_kept=i >= changed,
                    )
                )  # fmt: skip
                at += 1
    return rows
