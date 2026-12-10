"""Discord webhook notifier. Never logs or prints the webhook URL."""
import requests

REPORT_URL = "https://forever.warcraftlogs.com/reports/{code}"
TIMEOUT = 15
MAX_TITLE = 256


def build_embed(report: dict) -> dict:
    code = report["code"]
    title = (report.get("title") or code)[:MAX_TITLE]
    owner = (report.get("owner") or {}).get("name") or "Unknown"
    zone = (report.get("zone") or {}).get("name") or "Unknown"
    epoch = int(report.get("startTime") or 0) // 1000
    return {
        "title": title,
        "url": REPORT_URL.format(code=code),
        "fields": [
            {"name": "Uploader", "value": owner, "inline": True},
            {"name": "Zone", "value": zone, "inline": True},
            {"name": "Started", "value": f"<t:{epoch}:f>", "inline": True},
        ],
    }


def post(webhook_url: str, embed: dict) -> bool:
    try:
        resp = requests.post(webhook_url, json={"embeds": [embed]}, timeout=TIMEOUT)
    except requests.RequestException:
        return False
    return 200 <= resp.status_code < 300
