"""Turns one room into Pass, Fail or Can't tell. This is the only place a status is decided."""
from dataclasses import replace

from .calculation import required_airflow
from .checks import blocking_problems, suspicious_inputs
from .config import find_rate, limits, rates_info
from .models import Reason, Result, Room, Status


def evaluate(room: Room, history_reasons: list[Reason] = ()) -> Result:
    rate = find_rate(room.room_type)
    blockers = blocking_problems(room, rate)
    reasons = [*room.import_reasons, *history_reasons, *blockers]

    assumptions = []
    if not rates_info()["verified"]:
        assumptions.append("Ventilation rates have not been verified against the standard yet.")
    ez = room.ez
    if ez is None:
        ez = limits()["default_ez"]
        assumptions.append(f"Ez was not given, so {ez:g} was assumed.")

    # Import problems may still leave a usable formula, so only blockers stop here.
    if blockers:
        return Result(room, Status.CANT_TELL, reasons, None, [], assumptions)

    people = room.people if rate.per_person > 0 else (room.people or 0)
    required, steps = required_airflow(rate, people, room.area_ft2, ez)
    checked = replace(room, people=people)
    reasons = reasons + suspicious_inputs(checked, rate, required)

    if reasons:
        status = Status.CANT_TELL  # the number is still returned, so nothing is hidden
    elif room.design_cfm + limits()["comparison_tolerance_cfm"] >= required:
        status = Status.PASS
    else:
        status = Status.FAIL
    return Result(room, status, reasons, required, steps, assumptions)
