"""Loads the two settings files. No numbers from a standard live in Python code."""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

CONFIG_DIR = Path(__file__).parent / "config"


@dataclass(frozen=True)
class Rate:
    room_type: str
    per_person: float       # Rp, cfm per person
    per_area: float         # Ra, cfm per ft2
    typical_density: float  # people per 1000 ft2, only used to spot odd inputs


@lru_cache
def rates_info() -> dict:
    return json.loads((CONFIG_DIR / "rates.json").read_text())


@lru_cache
def limits() -> dict:
    return json.loads((CONFIG_DIR / "limits.json").read_text())


@lru_cache
def _lookup() -> dict[str, Rate]:
    table = {}
    for name, row in rates_info()["room_types"].items():
        rate = Rate(name, row["per_person"], row["per_area"], row["typical_density"])
        for key in [name, *row["aliases"]]:
            table[key] = rate
    return table


def find_rate(room_type: str | None) -> Rate | None:
    """Exact name or listed alias only. We never guess a room type."""
    return _lookup().get(" ".join((room_type or "").lower().split()))
