"""Orchestration: fetch WCL reports, route them, post new ones to Discord."""
import logging
import os
import sys

import yaml

from src.notify import build_embed, post
from src.router import route
from src.state import load_state, save_state
from src.wcl import fetch_reports, get_token

log = logging.getLogger(__name__)


def run(config: dict, state_path: str, env: dict) -> int:
    """Post new reports to their routed channels; return the number posted."""
    client_id = env.get("WCL_CLIENT_ID")
    client_secret = env.get("WCL_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError("Missing WCL credentials")

    token = get_token(client_id, client_secret)
    reports = [r for r in fetch_reports(token, config["guild_id"]) if r.get("code")]
    state = load_state(state_path)

    if not state["seeded"]:
        state["posted"].extend(r["code"] for r in reports if r["code"] not in state["posted"])
        state["seeded"] = True
        save_state(state_path, state)
        return 0

    known = set(state["posted"])
    new = [r for r in reports if r["code"] not in known]
    posted = 0
    for report in reversed(new):  # fetched newest first; post oldest first
        channel = route(report, config["teams"], config["catch_all_channel"])
        url = env.get("WEBHOOK_" + channel.upper())
        if not url:
            log.error("No webhook configured for channel '%s'; skipping %s", channel, report["code"])
            continue
        if post(url, build_embed(report)):
            state["posted"].append(report["code"])
            posted += 1
        else:
            log.error("Post failed for report %s (channel '%s')", report["code"], channel)

    if posted:
        save_state(state_path, state)
    return posted


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "config.yaml"), encoding="utf-8") as f:
        config = yaml.safe_load(f)
    try:
        n = run(config, "state.json", dict(os.environ))
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Posted {n} report(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
