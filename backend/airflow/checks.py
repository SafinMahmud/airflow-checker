"""Can we trust the inputs? Each check returns reasons, or an empty list.

blocking_problems: the formula cannot run at all.
suspicious_inputs: the formula runs, but the answer should not be trusted yet.
"""
from .config import Rate, limits
from .models import Reason, Room


def blocking_problems(room: Room, rate: Rate | None) -> list[Reason]:
    found = []
    if not room.room_type:
        found.append(Reason("missing_type", "Room type is missing."))
    elif rate is None:
        found.append(Reason("unknown_type", f'Room type "{room.room_type}" is not in the rates file.'))
    if room.area_ft2 is None:
        found.append(Reason("missing_area", "Floor area is missing or unreadable."))
    elif room.area_ft2 <= 0:
        found.append(Reason("bad_area", "Floor area must be above zero."))
    # A corridor needs no people count, so only ask when the rate uses it.
    if rate is None or rate.per_person > 0:
        if room.people is None:
            found.append(Reason("missing_people", "Number of people is missing or unreadable."))
        elif room.people <= 0:
            found.append(Reason("bad_people", "Number of people must be above zero for this room type."))
    if room.design_cfm is None:
        found.append(Reason("missing_design", "Design outdoor airflow is missing or unreadable."))
    elif room.design_cfm < 0:
        found.append(Reason("bad_design", "Design outdoor airflow cannot be negative."))
    if room.ez is not None and not limits()["min_ez"] <= room.ez <= limits()["max_ez"]:
        found.append(Reason("bad_ez", f"Ez of {room.ez:g} is outside the allowed range."))
    return found


def suspicious_inputs(room: Room, rate: Rate, required_cfm: float) -> list[Reason]:
    lim = limits()
    found = []
    if rate.typical_density and room.people >= lim["min_people_for_density_check"]:
        density = room.people / room.area_ft2 * 1000
        ratio = density / rate.typical_density
        if ratio > lim["max_density_ratio"]:
            found.append(Reason("too_dense",
                f"{density:.0f} people per 1000 ft2 is {ratio:.1f} times the typical value. "
                "The area may be in m2, or the people count may be wrong."))
        elif ratio < lim["min_density_ratio"]:
            found.append(Reason("too_sparse",
                f"{density:.1f} people per 1000 ft2 is far below the typical {rate.typical_density:g}."))
    ratio = room.design_cfm / required_cfm
    if ratio > lim["max_design_to_required_ratio"]:
        found.append(Reason("design_too_high",
            f"Design airflow is {ratio:.1f} times the requirement. The area or a unit may be wrong."))
    return found
