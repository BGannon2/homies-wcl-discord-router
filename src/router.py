"""Route a Warcraft Logs report to a team channel key."""


def route(report: dict, teams: list[dict], catch_all: str) -> str:
    """Return the channel key for a report.

    Order: (1) guildTag name equals a team name, (2) first team in config
    order whose name appears in the title, (3) catch_all. Case-insensitive.
    """
    tag = report.get("guildTag") or {}
    tag_name = (tag.get("name") or "").strip().lower()
    if tag_name:
        for team in teams:
            if team["name"].lower() == tag_name:
                return team["channel"]

    title = (report.get("title") or "").lower()
    for team in teams:
        if team["name"].lower() in title:
            return team["channel"]

    return catch_all
