"""Compares the tool's answers with the answer key. Reports misses as well as catches."""
import json
from collections import Counter, defaultdict
from pathlib import Path

from .evaluate import evaluate
from .excel_import import import_schedule


def score(folder: str | Path) -> dict:
    folder = Path(folder)
    key = json.loads((folder / "answer_key.json").read_text())
    planted, clean, wrong_flags = defaultdict(Counter), defaultdict(Counter), Counter()
    total = 0
    for name, entries in key.items():
        results = {r.source_row: evaluate(r) for r in import_schedule(folder / name).rooms}
        assert set(results) == {e["row"] for e in entries}, f"{name}: imported rows differ from the key"
        total += len(entries)
        for entry in entries:
            result = results[entry["row"]]
            if entry["planted"]:
                planted[entry["planted"]][result.status.value] += 1
            elif not entry["twin"]:
                clean[entry["true_status"]][result.status.value] += 1
                if result.status.value == "cant_tell":
                    wrong_flags.update({r.code for r in result.reasons})
    return {"records": total, "planted": {k: dict(v) for k, v in planted.items()},
            "clean": {k: dict(v) for k, v in clean.items()}, "wrong_flag_reasons": dict(wrong_flags)}


def print_score(report: dict) -> None:
    print(f"{report['records']:,} room records\n\nPLANTED ERRORS (should all be Can't tell)")
    for kind, c in report["planted"].items():
        n = sum(c.values())
        print(f"  {kind:20} caught {c.get('cant_tell', 0):3} of {n}   missed: {c.get('pass', 0)} pass, {c.get('fail', 0)} fail")
    print("\nCLEAN ROOMS (true status -> what the tool said)")
    for truth, c in report["clean"].items():
        print(f"  truly {truth:5} -> {c}")
    print(f"  wrong flags came from: {report['wrong_flag_reasons']}")
