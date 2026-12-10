"""Persistent record of which Warcraft Logs reports have been posted."""
import json
import os

MAX_POSTED = 500


def _empty() -> dict:
    return {"posted": [], "seeded": False}


def load_state(path: str) -> dict:
    """Load state; a missing or corrupt file yields an unseeded empty state."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return {"posted": [str(c) for c in data["posted"]], "seeded": bool(data["seeded"])}
    except (OSError, ValueError, KeyError, TypeError):
        return _empty()


def save_state(path: str, state: dict) -> None:
    """Write state as indented, key-sorted JSON, keeping the newest 500 codes.

    `posted` is in insertion order (oldest first), so the newest are the last.
    """
    out = {"posted": list(state["posted"])[-MAX_POSTED:], "seeded": bool(state["seeded"])}
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True)
        f.write("\n")
