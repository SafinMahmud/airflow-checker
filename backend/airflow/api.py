"""The web API. Each endpoint checks the request, calls one function and returns the answer.

Run: uvicorn airflow.api:app --reload      Try it: http://localhost:8000/docs
"""
import os
from collections import Counter
from contextlib import asynccontextmanager
from dataclasses import asdict

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from psycopg.errors import UniqueViolation

from . import database as db
from .config import rates_info
from .evaluate import evaluate
from .excel_import import ImportFailed, ImportResult, import_schedule

MAX_UPLOAD_BYTES = 5_000_000


def saving_allowed() -> bool:
    """Off unless switched on, so strangers cannot change the public demo."""
    return os.environ.get("ALLOW_SAVING", "").lower() == "true"


@asynccontextmanager
async def lifespan(_app):
    with db.connect() as conn:
        db.create_tables(conn)
    yield


app = FastAPI(title="Airflow revision checker", lifespan=lifespan)


@app.get("/api/health")
def health():
    info = rates_info()
    return {"ok": True, "calc_version": db.calc_version(), "saving_allowed": saving_allowed(),
            "rates": {k: info[k] for k in ("standard", "edition", "verified")}}


@app.get("/api/revisions")
def revisions():
    with db.connect() as conn:
        return db.list_revisions(conn)


@app.get("/api/records")
def records():
    with db.connect() as conn:
        return db.list_records(conn)


@app.get("/api/records/{record_id}")
def record(record_id: int):
    with db.connect() as conn:
        found = db.get_record(conn, record_id)
    if not found:
        raise HTTPException(404, "No such record.")
    return found


@app.get("/api/revisions/{revision_id}/issues")
def issues(revision_id: int):
    with db.connect() as conn:
        _must_exist(conn, revision_id)
        return db.list_issues(conn, revision_id)


@app.get("/api/compare")
def compare(old: int = Query(), new: int = Query()):
    if old == new:
        raise HTTPException(400, "Choose two different revisions.")
    with db.connect() as conn:
        _must_exist(conn, old)
        _must_exist(conn, new)
        rows = db.compare(conn, old, new)
    return {"summary": {**Counter(r["kind"] for r in rows),
                        "newly_failing": sum(bool(r["newly_failing"]) for r in rows),
                        "newly_unclear": sum(bool(r["newly_unclear"]) for r in rows)},
            "rows": rows}


@app.post("/api/check-file")
def check_file(file: UploadFile = File()):
    """Checks a file and forgets it. Nothing is stored, so this is safe for the public demo."""
    imported = _read_upload(file)
    results = [evaluate(room) for room in imported.rooms]
    return {"rooms": len(results), "statuses": Counter(r.status.value for r in results),
            "columns": imported.columns, "units": imported.units,
            "issues": [asdict(i) for i in imported.issues]}


@app.post("/api/revisions", status_code=201)
def add_revision(file: UploadFile = File(), label: str = Form(min_length=1, max_length=80)):
    if not saving_allowed():
        raise HTTPException(403, "Saving is switched off on this server. Use check-file instead.")
    imported = _read_upload(file)
    try:
        with db.connect() as conn:
            revision_id = db.save_revision(conn, label, file.filename or "upload.xlsx", imported)
            db.refresh_results(conn)
    except UniqueViolation as error:
        raise HTTPException(409, "A revision with this label already exists.") from error
    return {"id": revision_id, "rooms": len(imported.rooms), "issues": len(imported.issues)}


def _read_upload(file: UploadFile) -> ImportResult:
    if (file.size or 0) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 5 MB.")
    try:
        return import_schedule(file.file)
    except ImportFailed as error:
        raise HTTPException(422, str(error)) from error


def _must_exist(conn, revision_id: int) -> None:
    if not db.revision_exists(conn, revision_id):
        raise HTTPException(404, f"Revision {revision_id} does not exist.")
