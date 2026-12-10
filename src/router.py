"""Route a Warcraft Logs report to a team channel key."""
import re


def _in_title(name: str, title: str) -> bool:
    """True if `name` appears in `title` as whole word(s), case-insensitive."""
    pattern = r"(?<!\w)" + re.escape(name.lower()) + r"(?!\w)"
    return re.search(pattern, title) is not None


def route(report: dict, teams: list[dict], catch_all: str) -> str:
    """Return the channel key for a report.

    Order: (1) guildTag name equals a team name, (2) first team in config
    order whose name appears in the title as whole word(s) (so "bonkers"
    does not match "BONK"), (3) catch_all. Case-insensitive.
    """
    tag = report.get("guildTag") or {}
    tag_name = (tag.get("name") or "").strip().lower()
    if tag_name:
        for team in teams:
            if team["name"].lower() == tag_name:
                return team["channel"]

    title = (report.get("title") or "").lower()
    for team in teams:
        if _in_title(team["name"], title):
            return team["channel"]

    return catch_all
