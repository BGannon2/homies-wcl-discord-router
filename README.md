# Warcraft Logs Discord Router

Polls a guild's Warcraft Logs reports every 5 minutes (GitHub Actions) and posts each new report to the Discord channel of the right team via webhooks.

## Routing

For each new report, the first match wins:

1. The report's team/tag (`guildTag`) matches a team in `config.yaml`.
2. A team name appears in the report title.
3. Otherwise it goes to the unsorted channel.

## Setup

1. Create a Warcraft Logs v2 API client at https://forever.warcraftlogs.com/api/clients/ (on your own account).
2. Create 4 Discord webhooks (channel settings -> Integrations -> Webhooks), one per channel: BONK, Bamboozled, Life is Sweat, unsorted.
3. In the GitHub repo (Settings -> Secrets and variables -> Actions) add these six secrets, with exactly these names:
   `WCL_CLIENT_ID`, `WCL_CLIENT_SECRET`, `WEBHOOK_BONK`, `WEBHOOK_BAMBOOZLED`, `WEBHOOK_LIFE_IS_SWEAT`, `WEBHOOK_UNSORTED`
4. Before relying on it, run the API probe locally once, with `WCL_CLIENT_ID` and `WCL_CLIENT_SECRET` set in your shell:
   `python scripts/probe.py`
   Confirm recent reports show a `guildTag` for team-assigned reports. If not, routing falls back to title match / unsorted.
5. Run the workflow manually once (Actions tab -> Route Warcraft Logs reports -> Run workflow). The first run seeds `state.json` and posts nothing.
6. Upload a test report and confirm it lands in the right channel.

## Caveats

- GitHub cron delays of several minutes are normal.
- Scheduled workflows are paused after 60 days of repo inactivity. A state commit counts as activity only when something is posted, so if it pauses, re-enable it from the Actions tab.
- `state.json` is committed back to the repo by the workflow.
- Secrets never go in the repo; keep them in GitHub secrets (and your shell for the local probe).

## Tests

```
python -m pytest
```
