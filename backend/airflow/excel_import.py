"""Reads a room schedule from Excel into Room objects plus a list of issues.

Order of work: find the header row -> map columns -> read each row -> mark duplicates.
Nothing is silently fixed. Every guess or problem becomes an Issue with its Excel row.
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from typing import BinaryIO
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from .config import find_rate
from .models import Reason, Room, Source
from .units import airflow_to_cfm, area_to_ft2

# Header words we recognise. Pass `mapping` to import_schedule for anything else.
HEADERS = {
    "number": ["room no", "room number", "room #", "rm no", "number"],
    "name": ["room name", "name", "description"],
    "floor": ["floor", "level"],
    "room_type": ["room type", "space type", "occupancy category", "type"],
    "area": ["area", "floor area", "net area"],
    "people": ["people", "occupants", "occupancy", "# people", "no of people"],
    "design": ["outdoor air", "design oa", "oa airflow", "outdoor airflow", "oa"],
    "ez": ["ez", "air distribution effectiveness"],
}
LABELS = {"area": "Area", "people": "People", "design": "Outdoor airflow", "ez": "Ez"}   # used in messages
REQUIRED = ["number", "room_type", "area", "people", "design"]
UNITS = {
    "ft2": "ft2", "ft²": "ft2", "sq ft": "ft2", "sqft": "ft2", "sf": "ft2",
    "m2": "m2", "m²": "m2", "sq m": "m2", "sqm": "m2",
    "cfm": "cfm", "l/s": "L/s", "lps": "L/s",
}
ALLOWED_UNITS = {"area": ("ft2", "m2"), "design": ("cfm", "L/s")}
MAX_ROWS = 20_000
MAX_UNZIPPED_BYTES = 100_000_000
NUMBER = re.compile(r"^(-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(.*)$")


class ImportFailed(Exception):
    """The file cannot be read as a room schedule at all."""


@dataclass(frozen=True)
class Issue:
    row: int | None      # None means the whole file
    room: str
    code: str
    message: str


@dataclass
class ImportResult:
    rooms: list[Room]
    issues: list[Issue]
    columns: dict[str, str]                    # field -> column letter
    units: dict[str, str] = field(default_factory=dict)


def _text(value) -> str:
    return " ".join(str(value).split()) if value is not None else ""


def _split_header(value) -> tuple[str, str | None]:
    """'Net Area (m²)' -> ('net area', 'm2')"""
    text = _text(value).lower()
    match = re.match(r"^(.*?)\s*[\(\[](.*?)[\)\]]\s*$", text)
    if match and match[2] in UNITS:
        return match[1].rstrip("."), UNITS[match[2]]
    return text.rstrip("."), None


def _find_header(rows, mapping):
    """The header is the first of the top 20 rows that contains every required column."""
    best_missing = REQUIRED
    for index, row in enumerate(rows[:20]):
        found, units = {}, {}
        for col, value in enumerate(row):
            label, unit = _split_header(value)
            for name, words in HEADERS.items():
                wanted = [mapping[name].lower()] if name in mapping else words
                if name not in found and (label in wanted or _text(value).lower() in wanted):
                    found[name] = col
                    if unit:
                        units[name] = unit
                    break
        missing = [name for name in REQUIRED if name not in found]
        if not missing:
            return index, found, units
        if len(missing) < len(best_missing):
            best_missing = missing
    raise ImportFailed("No header row found. Missing columns: " + ", ".join(best_missing))


def _parse_number(raw) -> tuple[float | None, str, str | None]:
    """Returns (number, leftover text, problem). '1,200 sq ft' -> (1200.0, 'sq ft', None)"""
    if raw is None or _text(raw) == "":
        return None, "", None
    if isinstance(raw, bool):
        return None, "", "is not a number"
    if isinstance(raw, (int, float)):
        return float(raw), "", None
    match = NUMBER.match(_text(raw))
    if not match:
        return None, "", "is not a number"
    return float(match[1].replace(",", "")), match[2].strip().lower(), None


def _room_number(raw) -> str:
    if isinstance(raw, float) and raw.is_integer():
        raw = int(raw)                         # Excel often stores 101 as 101.0
    return _text(raw)


def _load_rows(file) -> list[tuple]:
    """Accepts a path or an open file. Limits protect the server from huge or fake files."""
    try:
        with ZipFile(file) as archive:           # an .xlsx is a zip file inside
            if sum(entry.file_size for entry in archive.infolist()) > MAX_UNZIPPED_BYTES:
                raise ImportFailed("The file is too large once unzipped.")
        workbook = load_workbook(file, read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, KeyError, ValueError) as error:
        raise ImportFailed("This is not a readable .xlsx file.") from error
    try:
        rows = list(islice(workbook.worksheets[0].iter_rows(values_only=True), MAX_ROWS + 1))
    finally:
        workbook.close()
    if len(rows) > MAX_ROWS:
        raise ImportFailed(f"The sheet has more than {MAX_ROWS:,} rows.")
    return rows


def import_schedule(file: str | Path | BinaryIO, mapping: dict[str, str] | None = None) -> ImportResult:
    rows = _load_rows(file)

    header_index, columns, units = _find_header(rows, mapping or {})
    issues: list[Issue] = []
    for name, default in (("area", "ft2"), ("design", "cfm")):
        if name not in units:
            units[name] = default
            issues.append(Issue(None, "", "unit_assumed", f'No unit in the {LABELS[name].lower()} column heading, so {default} was assumed.'))
        elif units[name] not in ALLOWED_UNITS[name]:
            raise ImportFailed(f'The "{name}" column has the wrong kind of unit: {units[name]}')

    rooms = []
    for index, row in enumerate(rows[header_index + 1:], start=header_index + 2):
        room = _read_row(index, row, columns, units, issues)
        if room:
            rooms.append(room)
    _mark_duplicates(rooms, issues)
    return ImportResult(rooms, issues, {k: get_column_letter(c + 1) for k, c in columns.items()}, units)


def _read_row(row_number, row, columns, units, issues) -> Room | None:
    def cell(name):
        col = columns.get(name)
        return row[col] if col is not None and col < len(row) else None

    if all(_text(v) == "" for v in row):
        return None
    number = _room_number(cell("number"))
    if not number or any(w in number.lower() for w in ("total", "note")):
        # Totals, notes and unnumbered rows are left out, but never silently.
        issues.append(Issue(row_number, number, "row_skipped", "Row has no usable room number, so it was not imported."))
        return None

    reasons, sources, values = [], {}, {}
    rate = find_rate(_text(cell("room_type")))
    needs_people = rate is None or rate.per_person > 0   # corridors may leave it blank

    def problem(code, message):
        reasons.append(Reason(code, message))
        issues.append(Issue(row_number, number, code, message))

    for name in ("area", "people", "design", "ez"):
        raw = cell(name)
        value, suffix, bad = _parse_number(raw)
        unit = units.get(name)
        if bad:
            problem(f"unreadable_{name}", f'{LABELS[name]} "{_text(raw)}" {bad}.')
        elif suffix and name in ALLOWED_UNITS:
            cell_unit = UNITS.get(suffix.rstrip("."))
            if cell_unit in ALLOWED_UNITS[name]:
                if cell_unit != unit:           # the cell's own unit wins; note it, do not block
                    issues.append(Issue(row_number, number, "unit_differs",
                                        f"{LABELS[name]} is in {cell_unit}, but the column is in {unit}. It was converted."))
                unit = cell_unit
            else:
                problem(f"unknown_unit_{name}", f'{LABELS[name]} has the unit "{suffix}", which is not recognised.')
                value = None
        elif suffix and not (name == "people" and suffix in ("people", "ppl", "persons")):
            problem(f"unreadable_{name}", f'{LABELS[name]} "{_text(raw)}" is not a plain number.')
            value = None
        values[name] = value
        if name in columns:
            sources[name] = Source(f"{get_column_letter(columns[name] + 1)}{row_number}", raw, unit)
            optional = name == "ez" or (name == "people" and not needs_people)
            if value is None and raw is None and not optional:
                issues.append(Issue(row_number, number, f"empty_{name}", f"{LABELS[name]} is empty."))
        values[name + "_unit"] = unit

    return Room(
        number=number,
        room_type=_text(cell("room_type")) or None,
        area_ft2=None if values["area"] is None else area_to_ft2(values["area"], values["area_unit"]),
        people=values["people"],
        design_cfm=None if values["design"] is None else airflow_to_cfm(values["design"], values["design_unit"]),
        ez=values["ez"],
        name=_text(cell("name")),
        floor=_text(cell("floor")),
        source_row=row_number,
        sources=sources,
        import_reasons=reasons,
    )


def _mark_duplicates(rooms, issues):
    """Two rows with one number: we cannot know which is right, so neither may pass."""
    groups = defaultdict(list)
    for room in rooms:
        groups[room.number.lower()].append(room)
    for group in groups.values():
        if len(group) > 1:
            where = ", ".join(str(r.source_row) for r in group)
            for room in group:
                message = f"Room number appears on rows {where}."
                room.import_reasons.append(Reason("duplicate_number", message))
                issues.append(Issue(room.source_row, room.number, "duplicate_number", message))
