"""Probe the Warcraft Logs API: list recent guild reports (code/title/guildTag only).

Uses the same src.wcl client and config.yaml guild_id as the workflow.
Run from the repo root:  python -m scripts.probe

Requires WCL_CLIENT_ID and WCL_CLIENT_SECRET in the environment.
Never prints secrets or tokens.
"""
import os
import sys

import yaml

from src.wcl import fetch_reports, get_token

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 10


def main() -> int:
    client_id = os.environ.get("WCL_CLIENT_ID")
    client_secret = os.environ.get("WCL_CLIENT_SECRET")
    if not client_id or not client_secret:
        print("Set WCL_CLIENT_ID and WCL_CLIENT_SECRET in the environment.", file=sys.stderr)
        return 2

    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
        guild_id = yaml.safe_load(f)["guild_id"]

    try:
        token = get_token(client_id, client_secret)
        reports = fetch_reports(token, guild_id, limit=LIMIT)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    for r in reports:
        tag = (r.get("guildTag") or {}).get("name")
        print(f"{r.get('code')}  {r.get('title')!r}  guildTag={tag!r}")
    print(f"{len(reports)} report(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
