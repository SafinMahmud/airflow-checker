"""The formula, and only the formula.

    Voz = (Rp * Pz + Ra * Az) / Ez

It assumes the inputs are usable. Deciding that is the job of checks.py.
"""
from .config import Rate
from .models import Step


def required_airflow(rate: Rate, people: float, area_ft2: float, ez: float) -> tuple[float, list[Step]]:
    people_part = rate.per_person * people
    area_part = rate.per_area * area_ft2
    breathing_zone = people_part + area_part
    required = breathing_zone / ez
    steps = [
        Step("Air for people", f"{rate.per_person:g} cfm/person x {people:g} {'person' if people == 1 else 'people'}", people_part, "cfm"),
        Step("Air for floor area", f"{rate.per_area:g} cfm/ft2 x {area_ft2:.1f} ft2", area_part, "cfm"),
        Step("Breathing zone total", f"{people_part:.2f} + {area_part:.2f}", breathing_zone, "cfm"),
        Step("Required outdoor air", f"{breathing_zone:.2f} / Ez {ez:g}", required, "cfm"),
    ]
    return required, steps
