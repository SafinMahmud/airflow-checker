"""Runs against a real PostgreSQL. Skipped unless TEST_DATABASE_URL is set.

Use a separate, empty database: these tests delete everything in it.
"""
import io
import os

import pytest
from openpyxl import Workbook

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

OLD = [("101", "Office", 500, 3, 45), ("102", "Office", 500, 3, 60), ("103", "Office", 500, 3, 60),
       ("104", "Office", 500, 3, 60), ("105", "Office", 500, 3, 60)]
NEW = [("101", "Office", 500, 3, 45),        # same
       ("102", "Office", 500, 9, 60),       # more people, now fails
       ("103", "Office", None, 3, 60),       # area lost, can't tell
       ("105", "Office", 500, 3, 60), ("105", "Office", 400, 3, 60),   # used twice
       ("106", "Office", 500, 3, 60)]        # added; 104 was removed


def workbook(rows):
    book = Workbook()
    book.active.append(["Room No.", "Room Type", "Area (ft²)", "People", "Outdoor Air (CFM)"])
    for row in rows:
        book.active.append(row)
    stream = io.BytesIO()
    book.save(stream)
    return stream.getvalue()


@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from airflow import database as db
    from airflow.api import app
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("ALLOW_SAVING", "true")
    with TestClient(app) as test_client:
        with db.connect() as conn:
            conn.execute("TRUNCATE revisions RESTART IDENTITY CASCADE")
        yield test_client


def upload(client, rows, label, path="/api/revisions"):
    content = rows if isinstance(rows, bytes) else workbook(rows)
    return client.post(path, files={"file": ("x.xlsx", content, XLSX)}, data={"label": label})


def test_compare(client):
    assert upload(client, OLD, "A").status_code == 201
    assert upload(client, NEW, "B").status_code == 201
    body = client.get("/api/compare?old=1&new=2").json()
    rows = {r["room_number"]: r for r in body["rows"]}
    assert {n: r["kind"] for n, r in rows.items()} == {
        "101": "same", "102": "changed", "103": "changed", "104": "removed", "105": "ambiguous", "106": "added"}
    assert rows["102"]["changed_fields"] == ["people"] and rows["102"]["newly_failing"]
    assert rows["103"]["changed_fields"] == ["area"] and rows["103"]["newly_unclear"]
    assert body["summary"]["newly_failing"] == 1


def test_blank_and_zero_people_in_a_corridor_are_not_a_change(client):
    upload(client, [("1", "Corridor", 500, None, 45)], "A")
    upload(client, [("1", "Corridor", 500, 0, 45)], "B")
    assert client.get("/api/compare?old=1&new=2").json()["summary"]["same"] == 1


def test_trace_points_back_to_the_excel_cell(client):
    upload(client, OLD, "A")
    record = client.get("/api/records").json()[0]
    trace = client.get(f"/api/records/{record['id']}").json()
    assert trace["sources"]["area"] == {"cell": "C2", "raw": 500, "unit": "ft2"}
    assert trace["steps"][-1]["value"] == 45
    assert trace["calc_version"]


def test_a_new_revision_can_change_an_old_answer(client):
    upload(client, [("101", "Office", 500, 3, 28.32)], "A")       # 60 cfm typed as L/s
    assert client.get("/api/records").json()[0]["status"] == "fail"
    upload(client, [("101", "Office", 500, 3, 60)], "B")
    assert client.get("/api/records").json()[0]["reason_codes"] == ["design_unit_slip"]


def test_check_file_stores_nothing(client):
    assert upload(client, OLD, "", "/api/check-file").json()["rooms"] == 5
    assert client.get("/api/revisions").json() == []


def test_failed_save_leaves_nothing_behind(client):
    upload(client, OLD, "A")
    assert upload(client, NEW, "A").status_code == 409
    assert len(client.get("/api/records").json()) == 5


def test_saving_is_off_by_default(client, monkeypatch):
    monkeypatch.delenv("ALLOW_SAVING")
    assert upload(client, OLD, "A").status_code == 403


@pytest.mark.parametrize("content", [b"hello", b"", b"PK\x05\x06" + b"\0" * 18])
def test_a_file_that_is_not_excel(client, content):
    assert upload(client, content, "", "/api/check-file").status_code == 422


def test_bad_requests(client):
    assert client.get("/api/compare?old=1&new=1").status_code == 400
    assert client.get("/api/compare?old=1&new=2").status_code == 404
    assert client.get("/api/records/999").status_code == 404
