"""Orchestration: fetch WCL reports, route them, post new ones to Discord."""
import logging
import os
import sys
from dataclasses import dataclass, field

import yaml

from src.notify import build_embed, post
from src.router import route
from src.state import load_state, save_state
from src.wcl import fetch_reports, get_token

log = logging.getLogger(__name__)


@dataclass
class RunResult:
    """Outcome of one run: reports posted, and (code, channel) pairs that failed."""

    posted: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)


def collect_reports(token: str, config: dict) -> list[tuple[dict, str | None]]:
    """Collect unique reports, preferring their team feed over the parent feed."""
    by_code = {}
    # Fetch all feeds before posting. A failed feed must not silently look empty.
    for team in config["teams"]:
        if team.get("guild_id") is None:
            continue
        for report in fetch_reports(token, team["guild_id"]):
            if code := report.get("code"):
                by_code.setdefault(code, (report, team["channel"]))
    for report in fetch_reports(token, config["guild_id"]):
        if code := report.get("code"):
            by_code.setdefault(code, (report, None))
    return sorted(by_code.values(), key=lambda item: item[0].get("startTime") or 0,
                  reverse=True)


def run(config: dict, state_path: str, env: dict) -> RunResult:
    """Post new reports to their routed channels.

    Returns a RunResult: `posted` is the number of reports posted, `failed`
    lists (code, channel) for each new report that could not be posted
    (missing/empty webhook secret, or the post failed). Failed reports are not
    recorded, so a later run retries them. On the first (unseeded) run nothing
    is posted; every fetched code is recorded and RunResult(0, []) returned.

    State is saved whenever at least one report was posted, including when an
    unexpected exception escapes mid-loop (the exception is then re-raised).
    If nothing was posted, the state file is left untouched. Raises
    RuntimeError for missing credentials, WCL API errors or a corrupt state file.
    """
    client_id = env.get("WCL_CLIENT_ID")
    client_secret = env.get("WCL_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError("Missing WCL credentials")

    token = get_token(client_id, client_secret)
    reports = collect_reports(token, config)
    state = load_state(state_path)

    if not state["seeded"]:
        state["posted"].extend(r["code"] for r, _ in reports if r["code"] not in state["posted"])
        state["seeded"] = True
        save_state(state_path, state)
        return RunResult()

    known = set(state["posted"])
    if known and reports and not any(r["code"] in known for r, _ in reports):
        log.warning(
            "None of the %d fetched reports were posted before; older reports "
            "may have been missed (gap since the last run).",
            len(reports),
        )
    new = [(r, channel) for r, channel in reports if r["code"] not in known]
    result = RunResult()
    try:
        for report, source_channel in reversed(new):  # post oldest first
            channel = source_channel or route(report, config["teams"], config["catch_all_channel"])
            url = env.get("WEBHOOK_" + channel.upper())
            if not url:
                log.error("No webhook configured for channel '%s'; skipping %s", channel, report["code"])
                result.failed.append((report["code"], channel))
                continue
            if post(url, build_embed(report)):
                state["posted"].append(report["code"])
                result.posted += 1
            else:
                log.error("Post failed for report %s (channel '%s')", report["code"], channel)
                result.failed.append((report["code"], channel))
    finally:
        if result.posted:
            save_state(state_path, state)
    return result


def main() -> int:
    """Entry point: exit 0 if every new report was posted, 1 otherwise."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "config.yaml"), encoding="utf-8") as f:
        config = yaml.safe_load(f)
    try:
        result = run(config, os.path.join(root, "state.json"), dict(os.environ))
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Posted {result.posted} report(s)")
    if result.failed:
        failures = ", ".join(f"{code} ({channel})" for code, channel in result.failed)
        print(f"Failed to post {len(result.failed)} report(s): {failures}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
