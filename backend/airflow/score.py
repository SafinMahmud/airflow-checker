"""Compares the tool's answers with the answer key. Reports misses as well as catches.

history = "none"  judge each file alone
          "past"  judge each file using only the revisions before it, as it would arrive in real life
          "full"  judge each file knowing all revisions
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

from .evaluate import evaluate
from .excel_import import import_schedule
from .history import unit_slips


def _history_reasons(revisions, position, history):
    if history == "none":
        return {}
    known = revisions[:position + 1] if history == "past" else revisions
    return {row: reasons for (p, row), reasons in unit_slips(known).items() if p == position}


def score(folder: str | Path, history: str = "full") -> dict:
    folder = Path(folder)
    key = json.loads((folder / "answer_key.json").read_text())
    planted, clean, wrong_flags = defaultdict(Counter), defaultdict(Counter), Counter()
    total = 0
    revisions = [import_schedule(folder / name).rooms for name in key]
    for position, (name, entries) in enumerate(key.items()):
        extra = _history_reasons(revisions, position, history)
        results = {r.source_row: evaluate(r, extra.get(r.source_row, [])) for r in revisions[position]}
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
