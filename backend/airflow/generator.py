"""Makes one SYNTHETIC building in 10 Excel revisions, plus an answer key.

True rooms carry over between revisions and change realistically. Errors are then
planted only in the Excel copy, so the key always knows what the file got wrong.
"""
import json
import math
import random
from copy import deepcopy
from pathlib import Path

from openpyxl import Workbook

from .calculation import required_airflow
from .config import find_rate, limits
from .units import CFM_PER_LS, FT2_PER_M2

TYPE_MIX = {"office": 50, "conference": 12, "classroom": 8, "lecture": 2,
            "computer lab": 3, "reception": 3, "lobby": 2, "corridor": 20}
TYPE_AREA = {"office": (90, 900), "conference": (150, 700), "classroom": (600, 1100), "lecture": (900, 2500),
             "computer lab": (600, 1200), "reception": (150, 500), "lobby": (400, 2500), "corridor": (150, 1800)}
ERRORS = ["missing_area", "missing_people", "unreadable_design", "unknown_type",
          "duplicate_number", "area_in_m2", "design_in_ls"]
PER_ERROR = 6   # of each kind, in each revision

# Different consultants, different habits: (area header, unit, design header, unit)
STYLES = [
    ("Area (ft²)", "ft2", "Outdoor Air (CFM)", "cfm"),
    ("Net Area [m²]", "m2", "OA Airflow [L/s]", "L/s"),
    ("Area", "ft2", "Design OA", "cfm"),
]


def _people(rng, kind, area):
    density = find_rate(kind).typical_density
    if not density:
        return 0
    return max(1, round(area / 1000 * density * rng.lognormvariate(0, 0.5)))


def _required(room):
    return required_airflow(find_rate(room["type"]), room["people"], room["area"], room["ez"])[0]


def _new_room(rng, floor, position):
    kind = rng.choices(list(TYPE_MIX), TYPE_MIX.values())[0]
    area = round(rng.uniform(*TYPE_AREA[kind]))
    room = {"number": f"{floor}{position:03d}", "floor": floor, "type": kind, "area": area,
            "people": _people(rng, kind, area), "ez": rng.choice([1.0, 1.0, 1.0, 0.8])}
    room["design"] = math.ceil(_required(room) * rng.uniform(1.0, 1.6))
    if rng.random() < 0.02:                         # some designs are genuinely short of air
        room["design"] = math.floor(_required(room) * rng.uniform(0.5, 0.95))
    return room


def _next_revision(rng, rooms, revision):
    rooms = [r for r in deepcopy(rooms) if rng.random() > 0.004]
    for room in rooms:
        roll = rng.random()
        if roll < 0.03:                             # more people, airflow forgotten: a classic
            if room["people"]:
                room["people"] = math.ceil(room["people"] * rng.uniform(1.1, 1.6))
        elif roll < 0.05:
            room["area"] = round(room["area"] * rng.uniform(0.85, 1.2))
        elif roll < 0.07:
            room["design"] = math.ceil(_required(room) * rng.uniform(1.0, 1.5))
    for i in range(8):
        floor = rng.randint(1, 10)
        rooms.append(_new_room(rng, floor, 300 + revision * 10 + i))
    return rooms


def _write(rng, rooms, revision, path):
    area_head, area_unit, design_head, design_unit = STYLES[(revision - 1) % len(STYLES)]
    sheet_rows, key = [], []
    candidates = [i for i, r in enumerate(rooms) if r["people"] > 0]
    corridor_ok = list(range(len(rooms)))
    used, planted = set(), {}
    for error in ERRORS:
        pool = corridor_ok if error in ("missing_area", "area_in_m2", "design_in_ls", "unreadable_design") else candidates
        for i in rng.sample([p for p in pool if p not in used], PER_ERROR):
            used.add(i)
            planted[i] = error

    book = Workbook(write_only=True)
    sheet = book.create_sheet("Room Schedule")
    sheet.append(["SYNTHETIC DATA: Example Building, Outdoor Air Schedule"])
    sheet.append([f"Revision {revision}"])
    sheet.append([])
    sheet.append(["Room No.", "Floor", "Room Type", area_head, "Occupants", design_head, "Ez"])
    row_number = 4
    floor = None
    order = sorted(range(len(rooms)), key=lambda i: (rooms[i]["floor"], rooms[i]["number"]))
    for i in order:
        room = rooms[i]
        if floor is not None and room["floor"] != floor:
            sheet.append([f"Total floor {floor}"])
            sheet.append([])
            row_number += 2
        floor = room["floor"]
        number, kind, people = room["number"], room["type"].title(), room["people"]
        area = room["area"] if area_unit == "ft2" else round(room["area"] / FT2_PER_M2, 2)
        design = room["design"] if design_unit == "cfm" else round(room["design"] / CFM_PER_LS, 2)
        # Harmless mess the importer should cope with
        if rng.random() < 0.05:
            area = f"{area:,}"
        elif area_unit == "ft2" and rng.random() < 0.02:
            area = f"{area} sq ft"
        if room["type"] == "corridor" and rng.random() < 0.5:
            people = None
        # Real errors
        error = planted.get(i)
        if error == "missing_area": area = None
        elif error == "missing_people": people = None
        elif error == "unreadable_design": design = rng.choice(["TBD", "see note", "#REF!"])
        elif error == "unknown_type": kind = rng.choice(["Room", "Misc", "Offce"])
        elif error == "duplicate_number": number = rooms[rng.choice([c for c in candidates if c not in used])]["number"]
        # Wrong-unit errors: the value is in the unit the header does NOT say
        elif error == "area_in_m2":
            area = round(room["area"] / FT2_PER_M2, 2) if area_unit == "ft2" else room["area"]
        elif error == "design_in_ls":
            design = round(room["design"] / CFM_PER_LS, 2) if design_unit == "cfm" else room["design"]
        sheet.append([number, room["floor"], kind, area, people, design, room["ez"]])
        row_number += 1
        short = room["design"] + limits()["comparison_tolerance_cfm"] < _required(room)
        key.append({"row": row_number, "number": number, "true_number": room["number"],
                    "planted": error, "true_status": "fail" if short else "pass"})
    # The innocent twin of a duplicated number is unjudgeable too
    counts = {}
    for entry in key:
        counts[entry["number"]] = counts.get(entry["number"], 0) + 1
    for entry in key:
        entry["twin"] = entry["planted"] is None and counts[entry["number"]] > 1
    book.save(path)
    return key


def generate(folder: str | Path, seed: int = 62, rooms: int = 2000, revisions: int = 10) -> None:
    rng = random.Random(seed)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    per_floor = rooms // 10
    current = [_new_room(rng, f, p) for f in range(1, 11) for p in range(1, per_floor + 1)]
    answers = {}
    for revision in range(1, revisions + 1):
        if revision > 1:
            current = _next_revision(rng, current, revision)
        name = f"rev_{revision:02d}.xlsx"
        answers[name] = _write(rng, current, revision, folder / name)
    (folder / "answer_key.json").write_text(json.dumps(answers))
