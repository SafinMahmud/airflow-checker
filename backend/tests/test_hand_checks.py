"""Ten rooms worked out on paper. The expected numbers are typed in, never computed here.

ACTION FOR SAFIN: redo each one by hand, then change the matching False to True.
"""
import pytest
from airflow.evaluate import evaluate
from airflow.models import Room, Status
from airflow.units import airflow_to_cfm, area_to_ft2

# type, people, area ft2, Ez, expected cfm, checked by hand?
HAND_CHECKS = [
    ("office",        3,  500, 1.0,   45.00, False),  # 15 + 30
    ("office",        3,  500, 0.8,   56.25, False),  # 45 / 0.8
    ("conference",   12,  300, 1.0,   78.00, False),  # 60 + 18
    ("classroom",    30,  900, 1.0,  408.00, False),  # 300 + 108
    ("lecture",      60, 1000, 1.0,  510.00, False),  # 450 + 60
    ("computer lab", 20,  800, 0.8,  370.00, False),  # (200 + 96) / 0.8
    ("reception",     6,  250, 1.0,   45.00, False),  # 30 + 15
    ("lobby",        10, 1200, 1.0,  122.00, False),  # 50 + 72
    ("corridor",      0,  400, 1.0,   24.00, False),  # 0 + 24
    ("conference",    8,  200, 1.2,   43.33, False),  # (40 + 12) / 1.2
]


@pytest.mark.parametrize("kind,people,area,ez,expected,_checked", HAND_CHECKS)
def test_required_airflow(kind, people, area, ez, expected, _checked):
    result = evaluate(Room("1", kind, area, people, expected, ez))
    assert result.required_cfm == pytest.approx(expected, abs=0.01)
    assert result.status is Status.PASS


def test_metric_room_gives_the_same_answer():
    # 46.4515 m2 = 500 ft2, and 45 cfm = 21.238 L/s
    result = evaluate(Room("1", "office", area_to_ft2(46.4515, "m2"), 3, airflow_to_cfm(21.238, "L/s"), 1.0))
    assert result.required_cfm == pytest.approx(45, abs=0.01)
    assert result.status is Status.PASS
