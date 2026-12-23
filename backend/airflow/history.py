"""Finds wrong units by looking at the same room across revisions.

One room alone cannot reveal that 45 cfm was typed as 21.2 L/s. But if other revisions
say 45, the gap is exactly the cfm to L/s factor, which real design changes rarely hit.

Each other revision gets a vote on a value:
  agrees     the two values are the same (within tolerance)
  disagrees  the two values differ by exactly the unit factor
More disagree than agree -> flagged. With only two revisions we cannot know which one is
wrong, so both are flagged.
"""
from collections import Counter, defaultdict

from .config import limits
from .models import Reason, Room
from .units import CFM_PER_LS, FT2_PER_M2

CHECKS = [
    ("area_ft2", FT2_PER_M2, "area_unit_slip", "Area", "ft2 and m2"),
    ("design_cfm", CFM_PER_LS, "design_unit_slip", "Design airflow", "cfm and L/s"),
]


def _close(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance * max(a, b)


def count_votes(value: float, others: list[float], factor: float, tolerance: float) -> tuple[int, int]:
    agree = sum(_close(value, o, tolerance) for o in others)
    disagree = sum(_close(value * factor, o, tolerance) or _close(value, o * factor, tolerance) for o in others)
    return agree, disagree


def unit_slips(revisions: list[list[Room]]) -> dict[tuple[int, int], list[Reason]]:
    """Returns reasons keyed by (position of the revision in the list, Excel row)."""
    tolerance = limits()["unit_slip_tolerance"]
    seen = defaultdict(list)                     # room number -> [(revision, room), ...]
    for position, rooms in enumerate(revisions):
        counts = Counter(r.number.lower() for r in rooms)
        for room in rooms:
            if counts[room.number.lower()] == 1:  # a duplicated number has no reliable history
                seen[room.number.lower()].append((position, room))

    found = defaultdict(list)
    for history in seen.values():
        for field, factor, code, label, units in CHECKS:
            known = [(p, r, getattr(r, field)) for p, r in history if getattr(r, field)]
            for position, room, value in known:
                others = [v for p, _, v in known if p != position]
                agree, disagree = count_votes(value, others, factor, tolerance)
                if disagree > agree:
                    found[position, room.source_row].append(Reason(code,
                        f"{label} differs from {disagree} other revision(s) by exactly the factor between "
                        f"{units}. {agree} agree with it. A unit is probably wrong."))
    return found
