"""Commands:
  python -m airflow.cli generate data          make the 10 synthetic Excel files
  python -m airflow.cli check data/rev_01.xlsx  import one file and summarise it
  python -m airflow.cli room data/rev_01.xlsx 1001  explain one room
  python -m airflow.cli score data [none|past|full]  compare with the answer key
  python -m airflow.cli load data              put all the files into PostgreSQL (replaces what is there)
"""
import sys
from collections import Counter
from pathlib import Path

from .evaluate import evaluate
from .excel_import import import_schedule
from .generator import generate
from .score import print_score, score


def check(path):
    imported = import_schedule(path)
    print(f"{len(imported.rooms)} rooms. Columns {imported.columns}. Units {imported.units}")
    print("Statuses:", dict(Counter(evaluate(r).status.value for r in imported.rooms)))
    print("Issues:", dict(Counter(i.code for i in imported.issues)))


def room(path, number):
    for item in (r for r in import_schedule(path).rooms if r.number == number):
        result = evaluate(item)
        print(f"\nRoom {number} (Excel row {item.source_row}, {item.room_type}): {result.status.value.upper()}")
        for name, source in item.sources.items():
            print(f"  input  {name:7} {source.raw!r} {source.unit or ''}  from cell {source.cell}")
        for step in result.steps:
            print(f"  step   {step.label}: {step.working} = {step.value:.2f} {step.unit}")
        if item.design_cfm is not None:
            print(f"  design {item.design_cfm:.2f} cfm")
        for reason in result.reasons:
            print(f"  reason {reason.message}")
        for note in result.assumptions:
            print(f"  note   {note}")


def load(folder):
    from . import database as db   # imported here so the other commands need no database

    files = sorted(Path(folder).glob("*.xlsx"))
    if not files:
        sys.exit(f"No .xlsx files in {folder}. Run the generate command first.")
    with db.connect() as conn:
        db.create_tables(conn)
        conn.execute("TRUNCATE revisions RESTART IDENTITY CASCADE")
        for file in files:
            db.save_revision(conn, file.stem, file.name, import_schedule(file))
        print(f"Loaded {len(files)} revisions, {db.refresh_results(conn):,} room records.")


def main(args):
    commands = {"generate": generate, "check": check, "room": room, "load": load, "score": lambda *a: print_score(score(*a))}
    if not args or args[0] not in commands:
        sys.exit(__doc__)
    commands[args[0]](*args[1:])


if __name__ == "__main__":
    main(sys.argv[1:])
