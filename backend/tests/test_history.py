"""Can other revisions reveal a wrong unit?"""
from airflow.history import unit_slips
from airflow.models import Room


def revisions(*designs, area=500):
    return [[Room("101", "office", area, 3, d, source_row=5)] for d in designs]


def flagged(revs):
    return sorted(position for position, _row in unit_slips(revs))


def test_one_wrong_unit_is_outvoted():
    assert flagged(revisions(45, 21.24, 45)) == [1]


def test_two_revisions_cannot_tell_which_is_wrong():
    assert flagged(revisions(45, 21.24)) == [0, 1]


def test_an_ordinary_design_change_is_not_flagged():
    assert flagged(revisions(45, 60, 60)) == []


def test_area_is_checked_too():
    revs = revisions(45, 45, 45)
    revs[2][0].area_ft2 = 46.45
    assert flagged(revs) == [2]


def test_blind_spot_same_mistake_in_every_revision():
    assert flagged(revisions(21.24, 21.24, 21.24)) == []


def test_blind_spot_majority_wrong_flags_the_correct_one():
    assert flagged(revisions(21.24, 21.24, 45)) == [2]


def test_duplicated_numbers_do_not_vote():
    revs = revisions(45, 21.24)
    revs[1].append(Room("101", "office", 500, 3, 45, source_row=6))
    assert flagged(revs) == []
