# Warcraft Logs Discord Router

Polls a guild's Warcraft Logs reports every 5 minutes (GitHub Actions) and posts each new report to the Discord channel of the right team via webhooks.

## Routing

For each new report, the first match wins:

1. The report's team/tag (`guildTag`) matches a team in `config.yaml`.
2. A team name appears in the report title as whole word(s), any case ("BONK clear" matches BONK; "bonkers pug" does not).
3. Otherwise it goes to the unsorted channel.

## Setup

1. Create a Warcraft Logs v2 API client at https://forever.warcraftlogs.com/api/clients/ (on your own account).
2. Create 4 Discord webhooks (channel settings -> Integrations -> Webhooks), one per channel: BONK, Bamboozled, Life is Sweat, unsorted.
3. In the GitHub repo (Settings -> Secrets and variables -> Actions) add these six secrets, with exactly these names:
   `WCL_CLIENT_ID`, `WCL_CLIENT_SECRET`, `WEBHOOK_BONK`, `WEBHOOK_BAMBOOZLED`, `WEBHOOK_LIFE_IS_SWEAT`, `WEBHOOK_UNSORTED`
4. Optional quick check before relying on it: from the repo root, install the dependencies, then run the API probe with `WCL_CLIENT_ID` and `WCL_CLIENT_SECRET` set in your shell:
   `pip install -r requirements.txt`
   `python -m scripts.probe`
   It uses the same API client as the workflow and prints only each report's code, title and `guildTag`. Confirm recent reports show a `guildTag` for team-assigned reports. If not, routing falls back to title match / unsorted.
5. Run the workflow manually once (Actions tab -> Route Warcraft Logs reports -> Run workflow). This is the real end-to-end check. The first run seeds `state.json` and posts nothing.
6. Upload a test report and confirm it lands in the right channel.

## Public or private repo (Actions minutes)

The workflow runs every 5 minutes: about 288 jobs a day, roughly 8,600 billed minutes a month (each job is billed as at least one minute).

- **Public repo:** Actions minutes are free. Nothing sensitive is committed (only code, `config.yaml` and `state.json`); the API credentials and webhook URLs stay in Actions secrets. One catch: GitHub pauses scheduled workflows in public repos after 60 days without repo activity. A state commit counts as activity only when something is posted, so if it pauses, re-enable it from the Actions tab.
- **Private repo:** GitHub Free includes only 2,000 minutes a month for private repos, so at every 5 minutes the workflow uses up the allowance (and stops, or starts billing) within about a week. Either make the repo public, or change the schedule in `.github/workflows/route-reports.yml` to about every 30 minutes (`*/30 * * * *`, about 1,440 minutes a month). The 60-day pause does not apply to private repos.

## Caveats

- GitHub cron delays of several minutes are normal.
- `state.json` is committed back to the repo by the workflow.
- If a post fails (missing webhook secret, deleted webhook, Discord outage), the run is marked failed so you notice; reports that did post are still recorded, and the failed one is retried on the next run.
- Secrets never go in the repo; keep them in GitHub secrets (and your shell for the local probe).

## Tests

```
python -m pytest
```
