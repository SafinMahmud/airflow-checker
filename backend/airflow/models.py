"""The shapes of data passed between the parts. No logic here."""
from dataclasses import dataclass, field
from enum import Enum


class Status(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    CANT_TELL = "cant_tell"


@dataclass(frozen=True)
class Reason:
    code: str      # stable name for filters and tests, e.g. "missing_area"
    message: str   # sentence shown to a person


@dataclass(frozen=True)
class Source:
    """Where a value came from in the Excel file."""
    cell: str
    raw: object
    unit: str | None = None


@dataclass
class Room:
    number: str
    room_type: str | None
    area_ft2: float | None
    people: float | None
    design_cfm: float | None
    ez: float | None = None
    name: str = ""
    floor: str = ""
    source_row: int | None = None
    sources: dict[str, Source] = field(default_factory=dict)
    import_reasons: list[Reason] = field(default_factory=list)


@dataclass(frozen=True)
class Step:
    label: str
    working: str
    value: float
    unit: str


@dataclass
class Result:
    room: Room
    status: Status
    reasons: list[Reason]
    required_cfm: float | None
    steps: list[Step]
    assumptions: list[str]
