"""All reading and writing of PostgreSQL. No engineering decisions are made here."""
import hashlib
import json
import os
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .config import limits, rates_info
from .evaluate import evaluate
from .excel_import import ImportResult
from .history import unit_slips
from .models import Reason, Room, Source

SQL = Path(__file__).parent / "sql"
DEFAULT_URL = "postgresql://airflow:airflow@localhost:5433/airflow"


def connect() -> psycopg.Connection:
    """Use as `with connect() as conn:`. Commits at the end, or rolls everything back on an error."""
    return psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_URL), row_factory=dict_row)


def create_tables(conn) -> None:
    conn.execute((SQL / "schema.sql").read_text())


def calc_version() -> str:
    """A short fingerprint of the settings, stored with every result."""
    settings = json.dumps([rates_info(), limits()], sort_keys=True)
    return hashlib.sha256(settings.encode()).hexdigest()[:10]


def save_revision(conn, label: str, filename: str, imported: ImportResult) -> int:
    """Saves what the file said. Call refresh_results afterwards."""
    revision_id = conn.execute(
        "INSERT INTO revisions (label, filename, columns, units) VALUES (%s, %s, %s, %s) RETURNING id",
        (label, filename, Jsonb(imported.columns), Jsonb(imported.units))).fetchone()["id"]
    with conn.cursor() as cur:
        with cur.copy("COPY room_revisions (revision_id, source_row, room_number, room_name, floor, room_type, "
                      "area_ft2, people, design_cfm, ez, sources, import_reasons) FROM STDIN") as copy:
            for r in imported.rooms:
                copy.write_row((revision_id, r.source_row, r.number, r.name, r.floor, r.room_type, r.area_ft2,
                                r.people, r.design_cfm, r.ez,
                                Jsonb({k: _source_json(s) for k, s in r.sources.items()}),
                                Jsonb([asdict(x) for x in r.import_reasons])))
        with cur.copy("COPY import_issues (revision_id, source_row, room_number, code, message) FROM STDIN") as copy:
            for i in imported.issues:
                copy.write_row((revision_id, i.row, i.room, i.code, i.message))
    return revision_id


def _source_json(source: Source) -> dict:
    raw = source.raw if isinstance(source.raw, (int, float, str, type(None))) else str(source.raw)
    return {"cell": source.cell, "raw": raw, "unit": source.unit}


def _to_room(row: dict) -> Room:
    return Room(number=row["room_number"], room_type=row["room_type"], area_ft2=row["area_ft2"],
                people=row["people"], design_cfm=row["design_cfm"], ez=row["ez"], name=row["room_name"],
                floor=row["floor"], source_row=row["source_row"],
                import_reasons=[Reason(**x) for x in row["import_reasons"]])


def refresh_results(conn) -> int:
    """Judges every room in every revision again.

    All of them, because a new revision can reveal a wrong unit in an old one.
    """
    rows = conn.execute("SELECT * FROM room_revisions ORDER BY revision_id, source_row").fetchall()
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["revision_id"]].append((row["id"], _to_room(row)))
    slips = unit_slips([[room for _, room in group] for group in grouped.values()])
    version = calc_version()
    conn.execute("DELETE FROM results")
    with conn.cursor() as cur, cur.copy("COPY results (room_revision_id, status, required_cfm, reasons, steps, "
                                        "assumptions, calc_version) FROM STDIN") as copy:
        for position, group in enumerate(grouped.values()):
            for row_id, room in group:
                result = evaluate(room, slips.get((position, room.source_row), []))
                copy.write_row((row_id, result.status.value, result.required_cfm,
                                Jsonb([asdict(x) for x in result.reasons]),
                                Jsonb([asdict(x) for x in result.steps]),
                                Jsonb(result.assumptions), version))
    return len(rows)


def list_revisions(conn) -> list[dict]:
    return conn.execute("""
        SELECT v.id, v.label, v.filename, v.units, v.imported_at, count(rr.id) AS rooms,
               count(*) FILTER (WHERE r.status = 'pass')      AS pass,
               count(*) FILTER (WHERE r.status = 'fail')      AS fail,
               count(*) FILTER (WHERE r.status = 'cant_tell') AS cant_tell
        FROM revisions v LEFT JOIN room_revisions rr ON rr.revision_id = v.id
                         LEFT JOIN results r ON r.room_revision_id = rr.id
        GROUP BY v.id ORDER BY v.id""").fetchall()


def list_records(conn) -> list[dict]:
    """Every room in every revision, for the big table."""
    return conn.execute("""
        SELECT rr.id, rr.revision_id, rr.room_number, rr.floor, rr.room_type, rr.area_ft2, rr.people,
               rr.design_cfm, rr.ez, rr.source_row, r.status, r.required_cfm,
               ARRAY(SELECT x->>'code' FROM jsonb_array_elements(r.reasons) x) AS reason_codes
        FROM room_revisions rr JOIN results r ON r.room_revision_id = rr.id
        ORDER BY rr.revision_id, rr.source_row""").fetchall()


def get_record(conn, record_id: int) -> dict | None:
    """Everything needed to explain one answer."""
    return conn.execute("""
        SELECT rr.*, v.label AS revision, v.filename, r.status, r.required_cfm, r.reasons, r.steps,
               r.assumptions, r.calc_version
        FROM room_revisions rr JOIN results r ON r.room_revision_id = rr.id
                               JOIN revisions v ON v.id = rr.revision_id
        WHERE rr.id = %s""", (record_id,)).fetchone()


def list_issues(conn, revision_id: int) -> list[dict]:
    return conn.execute("SELECT source_row, room_number, code, message FROM import_issues "
                        "WHERE revision_id = %s ORDER BY source_row NULLS FIRST, id", (revision_id,)).fetchall()


def revision_exists(conn, revision_id: int) -> bool:
    return conn.execute("SELECT 1 FROM revisions WHERE id = %s", (revision_id,)).fetchone() is not None


def compare(conn, old_id: int, new_id: int) -> list[dict]:
    return conn.execute((SQL / "compare.sql").read_text(),
                        {"old": old_id, "new": new_id, "tolerance": limits()["change_tolerance"]}).fetchall()


def is_duplicated(conn, record: dict) -> bool:
    return conn.execute("SELECT count(*) AS n FROM room_revisions WHERE revision_id = %s AND lower(room_number) = lower(%s)",
                        (record["revision_id"], record["room_number"])).fetchone()["n"] > 1


def add_override(conn, record: dict, decision: str, reason: str, author: str) -> dict:
    inputs = {k: record[k] for k in ("room_type", "area_ft2", "people", "design_cfm", "ez")}
    return conn.execute("""
        INSERT INTO overrides (revision_id, room_number, decision, reason, author, inputs, tool_status, calc_version)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
        (record["revision_id"], record["room_number"], decision, reason, author, Jsonb(inputs),
         record["status"], record["calc_version"])).fetchone()


def list_overrides(conn) -> list[dict]:
    """The newest decision for each room. frontend/src/overrides.ts works out if it still applies."""
    return conn.execute("SELECT DISTINCT ON (lower(room_number)) * FROM overrides "
                        "ORDER BY lower(room_number), id DESC").fetchall()
