"""Probe the Warcraft Logs API: list recent guild reports (code/title/guildTag only).

Requires WCL_CLIENT_ID and WCL_CLIENT_SECRET in the environment.
Never prints secrets or tokens.
"""
import os
import sys

import requests

TOKEN_URL = "https://forever.warcraftlogs.com/oauth/token"
API_URL = "https://forever.warcraftlogs.com/api/v2/client"
GUILD_ID = 833961

QUERY = """
query ($guildID: Int!) {
  reportData {
    reports(guildID: $guildID, limit: 10) {
      data {
        code title startTime endTime
        owner { name }
        zone { name }
        guildTag { name }
      }
    }
  }
}
"""


def main() -> int:
    client_id = os.environ.get("WCL_CLIENT_ID")
    client_secret = os.environ.get("WCL_CLIENT_SECRET")
    if not client_id or not client_secret:
        print("Set WCL_CLIENT_ID and WCL_CLIENT_SECRET in the environment.", file=sys.stderr)
        return 2

    resp = requests.post(
        TOKEN_URL,
        data={"grant_type": "client_credentials"},
        auth=(client_id, client_secret),
        timeout=30,
    )
    if not resp.ok:
        print(f"Token request failed: HTTP {resp.status_code}", file=sys.stderr)
        return 1
    token = resp.json().get("access_token")
    if not token:
        print("Token response had no access_token.", file=sys.stderr)
        return 1

    resp = requests.post(
        API_URL,
        json={"query": QUERY, "variables": {"guildID": GUILD_ID}},
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    if not resp.ok:
        print(f"API request failed: HTTP {resp.status_code}", file=sys.stderr)
        return 1
    body = resp.json()
    if body.get("errors"):
        for err in body["errors"]:
            print(f"GraphQL error: {err.get('message')}", file=sys.stderr)
        return 1

    reports = body["data"]["reportData"]["reports"]["data"]
    for r in reports:
        tag = (r.get("guildTag") or {}).get("name")
        print(f"{r['code']}  {r['title']!r}  guildTag={tag!r}")
    print(f"{len(reports)} report(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
