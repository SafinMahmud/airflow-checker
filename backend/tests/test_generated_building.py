"""End to end on a small synthetic building. Protects the results we publish."""
import json
import pytest
from airflow.generator import generate
from airflow.score import score


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    path = tmp_path_factory.mktemp("data")
    generate(path, rooms=300, revisions=3)
    return path


def test_obvious_errors_are_always_caught(folder):
    planted = score(folder)["planted"]
    for kind in ("missing_area", "missing_people", "unreadable_design", "unknown_type", "duplicate_number"):
        assert set(planted[kind]) == {"cant_tell"}, kind


def test_clean_rooms_never_get_the_opposite_answer(folder):
    clean = score(folder)["clean"]
    assert "fail" not in clean["pass"]
    assert "pass" not in clean["fail"]


def test_same_seed_gives_the_same_answer_key(folder, tmp_path):
    generate(tmp_path, rooms=300, revisions=3)
    assert json.loads((tmp_path / "answer_key.json").read_text()) == json.loads((folder / "answer_key.json").read_text())
