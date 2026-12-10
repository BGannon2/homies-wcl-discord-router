# Warcraft Logs → Discord report router (design)

## Intent
Homies (guild 833961, forever.warcraftlogs.com, US - PvP) has three raid teams: BONK, Bamboozled, Life is Sweat. New reports should show up automatically in the Discord channel for the team they belong to, so each team finds its own logs without sifting.

## Goals
- Post each new guild report once, to the channel for its team.
- Unrouteable reports go to a catch-all channel so nothing is lost.
- Free to run, no server to maintain.

## Non-goals
- No slash commands or interactive bot (a full Discord bot is a possible later upgrade).
- No log analysis beyond link + basic metadata.

## Anti-goals
- Duplicate posts.
- Silently dropping a report.
- Secrets committed to the repo.

## Approaches considered
- A. Webhook poller on GitHub Actions cron — **chosen** (user's pick; simplest, free, no bot account).
- B. Always-on discord.py bot — more setup/hosting, only worth it if officers want commands.
- C. Cloudflare Worker cron — equivalent to A, but needs another platform account.

## Design
- Python script, run by a GitHub Actions workflow on a ~5-minute cron (plus manual dispatch).
- Fetch the guild's recent reports from the Warcraft Logs v2 GraphQL API (client-credentials auth on the forever.warcraftlogs.com host): code, title, owner, zone, start time, guild tag (the raid team).
- Routing order: (1) guild tag/team name → channel; (2) team name found in the title (e.g. "BAMBOOZLED FIRST NIGHT"); (3) catch-all channel.
- Post a Discord embed (title, uploader, zone, start time, link) through that channel's webhook.
- Dedupe: `state.json` holds posted report codes, committed back to the repo by the workflow. First run seeds state with existing reports without posting (avoids flooding channels).
- Config: `config.yaml` maps team name → channel key; webhook URLs, WCL client id/secret live in GitHub Actions secrets only.

## Constraints and risks
- Actions cron is best-effort (delays of several minutes are normal); scheduled workflows can pause after 60 days without repo activity.
- To verify before relying on it: the API actually returns the team (guildTag) on reports for this guild.
- Needs from the user: a WCL v2 API client and 4 Discord webhook URLs, entered by them as repo secrets.

## Left to the builder
Code layout, retry/error handling, embed styling, tests (routing logic and dedupe).
