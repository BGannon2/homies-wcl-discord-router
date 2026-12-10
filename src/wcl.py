"""Warcraft Logs API client (OAuth client-credentials + GraphQL).

Endpoints/query are unverified until scripts/probe.py (which uses this module) is run.
Error messages never include the token or client secret.
"""
import requests

TOKEN_URL = "https://forever.warcraftlogs.com/oauth/token"
API_URL = "https://forever.warcraftlogs.com/api/v2/client"
TIMEOUT = 30

QUERY = """
query ($guildID: Int!, $limit: Int!) {
  reportData {
    reports(guildID: $guildID, limit: $limit) {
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


MAX_ERR = 200
_BAD_SHAPE = "WCL response missing expected data"


def _json_body(resp, what: str) -> dict:
    try:
        body = resp.json()
    except ValueError:
        raise RuntimeError(f"WCL {what} returned non-JSON response") from None
    if not isinstance(body, dict):
        raise RuntimeError(_BAD_SHAPE)
    return body


def get_token(client_id: str, client_secret: str) -> str:
    try:
        resp = requests.post(
            TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(client_id, client_secret),
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"WCL token request failed: {type(exc).__name__}") from None
    if not resp.ok:
        raise RuntimeError(f"WCL token request failed: HTTP {resp.status_code}")
    token = _json_body(resp, "token request").get("access_token")
    if not isinstance(token, str) or not token:
        raise RuntimeError("WCL token response had no access_token")
    return token


def fetch_reports(token: str, guild_id: int, limit: int = 25) -> list[dict]:
    try:
        resp = requests.post(
            API_URL,
            json={"query": QUERY, "variables": {"guildID": int(guild_id), "limit": limit}},
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"WCL API request failed: {type(exc).__name__}") from None
    if not resp.ok:
        raise RuntimeError(f"WCL API request failed: HTTP {resp.status_code}")
    body = _json_body(resp, "API request")
    if body.get("errors"):
        errors = body["errors"] if isinstance(body["errors"], list) else []
        msgs = "; ".join(
            e["message"] for e in errors if isinstance(e, dict) and isinstance(e.get("message"), str)
        )
        raise RuntimeError(f"WCL GraphQL error: {msgs[:MAX_ERR]}")
    try:
        reports = body["data"]["reportData"]["reports"]["data"]
    except (KeyError, TypeError):
        raise RuntimeError(_BAD_SHAPE) from None
    if not isinstance(reports, list) or not all(isinstance(r, dict) for r in reports):
        raise RuntimeError(_BAD_SHAPE)
    return sorted(reports, key=lambda r: r.get("startTime") or 0, reverse=True)
