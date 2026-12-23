"""Small messy workbooks, each showing one habit found in spreadsheets."""
import pytest
from openpyxl import Workbook
from airflow.evaluate import evaluate
from airflow.excel_import import ImportFailed, import_schedule
from airflow.models import Status

HEAD = ["Room No.", "Room Type", "Area (ft²)", "People", "Outdoor Air (CFM)"]


@pytest.fixture
def load(tmp_path):
    def _load(rows, head=HEAD, mapping=None, above=()):
        book = Workbook()
        for row in [*above, head, *rows]:
            book.active.append(row)
        book.save(tmp_path / "x.xlsx")
        return import_schedule(tmp_path / "x.xlsx", mapping)
    return _load


def issue_codes(result):
    return [i.code for i in result.issues]


def test_title_rows_above_the_header_and_cell_address(load):
    room = load([[101, "Office", 500, 3, 45]], above=[["Project X"], ["Rev 2"]]).rooms[0]
    assert (room.number, room.source_row, room.sources["area"].cell) == ("101", 4, "C4")


def test_metric_headers_are_converted(load):
    head = ["Room No.", "Room Type", "Area [m²]", "People", "Outdoor Air (L/s)"]
    room = load([[101, "Office", 46.4515, 3, 21.238]], head).rooms[0]
    assert room.area_ft2 == pytest.approx(500, abs=0.01)
    assert room.design_cfm == pytest.approx(45, abs=0.01)


def test_unit_inside_a_cell_beats_the_header(load):
    result = load([[101, "Office", "46.4515 m2", 3, 45]])
    assert result.rooms[0].area_ft2 == pytest.approx(500, abs=0.01)
    assert "unit_differs" in issue_codes(result)


def test_text_numbers(load):
    room = load([[101, "Office", "1,200 sq ft", "4 ppl", "95"]]).rooms[0]
    assert (room.area_ft2, room.people, room.design_cfm) == (1200, 4, 95)


@pytest.mark.parametrize("bad", ["TBD", "#REF!", "12,50", "50-60"])
def test_unreadable_value_is_never_guessed(load, bad):
    result = load([[101, "Office", 500, 3, bad]])
    assert result.rooms[0].design_cfm is None
    assert evaluate(result.rooms[0]).status is Status.CANT_TELL
    assert result.issues[0].row == 2


def test_missing_unit_is_assumed_out_loud(load):
    result = load([[101, "Office", 500, 3, 45]], ["Room No.", "Room Type", "Area", "People", "OA"])
    assert issue_codes(result).count("unit_assumed") == 2


def test_both_duplicates_become_cant_tell(load):
    result = load([[101, "Office", 500, 3, 45], [101, "Office", 600, 3, 60]])
    assert [evaluate(r).status for r in result.rooms] == [Status.CANT_TELL] * 2


def test_total_rows_are_skipped_but_reported(load):
    result = load([[101, "Office", 500, 3, 45], ["Total", None, 500, 3, 45], [None] * 5])
    assert len(result.rooms) == 1
    assert issue_codes(result) == ["row_skipped"]


def test_unknown_header_needs_a_mapping(load):
    head = ["Tag", "Room Type", "Area (ft²)", "People", "Outdoor Air (CFM)"]
    with pytest.raises(ImportFailed, match="number"):
        load([[101, "Office", 500, 3, 45]], head)
    assert load([[101, "Office", 500, 3, 45]], head, {"number": "Tag"}).rooms[0].number == "101"
