"""When does a room pass, fail, or become Can't tell?"""
import pytest
from airflow.evaluate import evaluate
from airflow.models import Reason, Room, Status


def office(**changes):
    base = dict(number="101", room_type="office", area_ft2=500, people=3, design_cfm=45, ez=1.0)
    return evaluate(Room(**{**base, **changes}))


def codes(result):
    return {r.code for r in result.reasons}


@pytest.mark.parametrize("design,status", [
    (45, Status.PASS), (44.5, Status.PASS), (44.4, Status.FAIL), (0, Status.FAIL)])
def test_boundary(design, status):
    assert office(design_cfm=design).status is status


@pytest.mark.parametrize("changes,code", [
    ({"area_ft2": None}, "missing_area"), ({"area_ft2": 0}, "bad_area"),
    ({"people": None}, "missing_people"), ({"people": 0}, "bad_people"),
    ({"design_cfm": None}, "missing_design"), ({"design_cfm": -5}, "bad_design"),
    ({"room_type": None}, "missing_type"), ({"room_type": "sauna"}, "unknown_type"),
    ({"ez": 0}, "bad_ez"),
    ({"area_ft2": 46.45}, "too_dense"),          # 500 ft2 typed in as m2
    ({"area_ft2": 20000, "design_cfm": 1300}, "too_sparse"),
    ({"design_cfm": 450}, "design_too_high"),
])
def test_cant_tell_gives_its_reason(changes, code):
    result = office(**changes)
    assert result.status is Status.CANT_TELL
    assert code in codes(result)


def test_all_problems_are_listed_not_just_the_first():
    assert codes(office(area_ft2=None, people=None)) == {"missing_area", "missing_people"}


def test_corridor_needs_no_people_count():
    assert office(room_type="hallway", people=None, design_cfm=30).status is Status.PASS


def test_suspicious_room_still_shows_its_number():
    assert office(area_ft2=46.45).required_cfm is not None


def test_import_problem_blocks_a_pass():
    assert office(import_reasons=[Reason("duplicate_number", "x")]).status is Status.CANT_TELL


def test_missing_ez_is_reported_as_an_assumption():
    assert any("Ez" in a for a in office(ez=None).assumptions)


def test_known_blind_spot_airflow_in_litres_per_second():
    """45 cfm typed as 21.2 L/s with no unit looks like a genuine shortfall.
    One room alone cannot reveal this. Stage 3 compares revisions to catch it."""
    assert office(design_cfm=21.2).status is Status.FAIL
