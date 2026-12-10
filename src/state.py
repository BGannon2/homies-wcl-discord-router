"""Persistent record of which Warcraft Logs reports have been posted."""
import json
import os

MAX_POSTED = 500


def _empty() -> dict:
    return {"posted": [], "seeded": False}


CORRUPT = "state.json is corrupt"


def load_state(path: str) -> dict:
    """Load state.

    A missing file yields an unseeded empty state. A file that exists but is
    not valid JSON of the expected shape raises RuntimeError (the message never
    includes the file's contents), so a damaged file cannot silently re-seed.
    """
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return _empty()
    except (OSError, ValueError):
        raise RuntimeError(CORRUPT) from None
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("posted"), list)
        or not isinstance(data.get("seeded"), bool)
    ):
        raise RuntimeError(CORRUPT)
    return {"posted": [str(c) for c in data["posted"]], "seeded": data["seeded"]}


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
