"""The web API. Each endpoint checks the request, calls one function and returns the answer.

Run: uvicorn airflow.api:app --reload      Try it: http://localhost:8000/docs
"""
import os
from collections import Counter
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, StringConstraints

from . import database as db
from .config import limits, rates_info
from .evaluate import evaluate
from .excel_export import issues_workbook
from .excel_import import ImportFailed, ImportResult, import_schedule

MAX_UPLOAD_BYTES = 5_000_000
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class NewOverride(BaseModel):
    record_id: int
    decision: Literal["pass", "fail", "withdrawn"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
    author: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]


def saving_allowed() -> bool:
    """Off unless switched on, so strangers cannot change the public demo."""
    return os.environ.get("ALLOW_SAVING", "").lower() == "true"


@asynccontextmanager
async def lifespan(_app):
    with db.connect() as conn:
        db.create_tables(conn)
    yield


app = FastAPI(title="Airflow revision checker", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)   # the room list shrinks from 4.5 to 0.5 MB


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/settings")
def settings():
    """What the screen needs to know before it draws anything."""
    info = rates_info()
    return {"calc_version": db.calc_version(), "saving_allowed": saving_allowed(),
            "rates": info, "limits": limits()}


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


@app.post("/api/check-file/issues.xlsx")
def export_issues(file: UploadFile = File()):
    return Response(issues_workbook(_read_upload(file).issues), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="issues.xlsx"'})


@app.get("/api/overrides")
def overrides():
    with db.connect() as conn:
        return db.list_overrides(conn)


@app.post("/api/overrides", status_code=201)
def add_override(new: NewOverride):
    if not saving_allowed():
        raise HTTPException(403, "Saving is switched off on this server.")
    with db.connect() as conn:
        found = db.get_record(conn, new.record_id)
        if not found:
            raise HTTPException(404, "No such record.")
        if db.is_duplicated(conn, found):
            raise HTTPException(409, "This room number is used twice in the file. Fix that before overriding.")
        return db.add_override(conn, found, new.decision, new.reason, new.author)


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
