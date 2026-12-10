# Warcraft Logs → Discord Router Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Post each new Homies report from forever.warcraftlogs.com to the Discord channel of its raid team.

**Architecture:** A Python script, run every ~5 minutes by GitHub Actions, fetches the guild's recent reports from the WCL v2 GraphQL API, routes each by team (guild tag, then title match, then catch-all), posts an embed via that channel's Discord webhook, and records posted report codes in a committed `state.json`.

**Tech Stack:** Python 3.12, `requests`, `PyYAML`, `pytest`, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-10-warcraftlogs-discord-router-design.md`

## Global Constraints

- Guild: Homies, WCL guild id `833961`, site `forever.warcraftlogs.com`, US - PvP.
- Teams: `BONK`, `Bamboozled`, `Life is Sweat`; catch-all channel key `unsorted`.
- Routing order: guild tag name -> team name in title -> `unsorted`. Matching is case-insensitive.
- Secrets only via environment variables / GitHub Actions secrets: `WCL_CLIENT_ID`, `WCL_CLIENT_SECRET`, `WEBHOOK_BONK`, `WEBHOOK_BAMBOOZLED`, `WEBHOOK_LIFE_IS_SWEAT`, `WEBHOOK_UNSORTED`. Never committed, never printed.
- First run seeds `state.json` without posting.
- Cron: every 5 minutes plus `workflow_dispatch`.

## Review Focus

- Title mentions two teams (e.g. "Bamboozled and BONK swap") -> first match in config order wins, deterministic.
- Report with `guildTag: null` and no team in title -> `unsorted`, still posted.
- Discord webhook returns 429 or 5xx -> report NOT marked posted, retried next run; other reports still processed.
- WCL returns a report already in state -> never re-posted; state file missing -> treated as first run (seed, no post).
- Report still being uploaded (`endTime` equal to `startTime` or missing) -> posted once only; link is stable so no repost.

---

### Task 1: Project scaffold and API probe

**Files:**
- Create: `requirements.txt` (`requests`, `PyYAML`, `pytest`), `config.yaml`, `scripts/probe.py`, `README.md`

**Interfaces:**
- Produces: `config.yaml` keys `guild_id: 833961`, `teams: [{name, channel}]` (order = match priority), `catch_all_channel: unsorted`. Channel key `c` maps to env var `WEBHOOK_<C upper>`.

- [ ] **Step 1:** Create `config.yaml` with the three teams (`BONK`->`bonk`, `Bamboozled`->`bamboozled`, `Life is Sweat`->`life_is_sweat`).
- [ ] **Step 2:** Write `scripts/probe.py`: reads `WCL_CLIENT_ID`/`WCL_CLIENT_SECRET` from env, gets a token from `https://forever.warcraftlogs.com/oauth/token` (client_credentials), queries `reportData { reports(guildID: 833961, limit: 10) { data { code title startTime endTime owner { name } zone { name } guildTag { name } } } }` at `https://forever.warcraftlogs.com/api/v2/client`, prints code/title/guildTag only.
- [ ] **Step 3 (user runs, owns the secrets):** `python scripts/probe.py`. Expected: recent reports listed, with `guildTag` populated for team-assigned reports. **Gate:** if `guildTag` is absent or the guild-id query fails, stop and revisit the design (fall back to title matching or the `guildName`/`guildServerSlug` query form).
- [ ] **Step 4:** Commit scaffold.

### Task 2: Router

**Files:**
- Create: `src/router.py`, `tests/test_router.py`

**Interfaces:**
- Produces: `route(report: dict, teams: list[dict], catch_all: str) -> str`, returning a channel key. `report` has `title: str` and `guildTag: {"name": str} | None`.

- [ ] **Step 1: Write failing tests** in `tests/test_router.py`: `test_guild_tag_wins` (tag "BONK", title mentions Bamboozled -> `bonk`); `test_tag_case_insensitive`; `test_title_match_when_no_tag` ("BAMBOOZLED FIRST NIGHT LETS GO" -> `bamboozled`); `test_two_teams_in_title_first_in_config_wins`; `test_no_tag_no_title_match_goes_to_catch_all`; `test_unknown_tag_falls_through_to_title_then_catch_all`.
- [ ] **Step 2:** Run `pytest tests/test_router.py -v`; expect FAIL (import error).
- [ ] **Step 3:** Implement `route` per the Global Constraints order; compare lowercased names.
- [ ] **Step 4:** Run tests; expect PASS.
- [ ] **Step 5:** Commit.

### Task 3: State store

**Files:**
- Create: `src/state.py`, `tests/test_state.py`

**Interfaces:**
- Produces: `load_state(path: str) -> dict` returning `{"posted": list[str], "seeded": bool}` (missing file -> `{"posted": [], "seeded": False}`); `save_state(path: str, state: dict) -> None` (sorted, indented JSON, keeps only the newest 500 codes).

- [ ] **Step 1: Write failing tests:** `test_missing_file_is_unseeded`, `test_roundtrip`, `test_trims_to_500`.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement both functions.
- [ ] **Step 4:** Run; expect PASS.
- [ ] **Step 5:** Commit.

### Task 4: WCL client and Discord notifier

**Files:**
- Create: `src/wcl.py`, `src/notify.py`, `tests/test_notify.py`, `tests/test_wcl.py`

**Interfaces:**
- Produces: `wcl.get_token(client_id: str, client_secret: str) -> str`; `wcl.fetch_reports(token: str, guild_id: int, limit: int = 25) -> list[dict]` (each dict has `code, title, startTime, endTime, owner, zone, guildTag`, newest first); `notify.build_embed(report: dict) -> dict` (title = report title, url = `https://forever.warcraftlogs.com/reports/<code>`, fields: uploader, zone, start time as Discord timestamp `<t:epoch:f>`); `notify.post(webhook_url: str, embed: dict) -> bool` (True on 2xx, False on 429/5xx/network error, never raises).

- [ ] **Step 1: Write failing tests** with `requests` mocked: `test_build_embed_url_and_fields`; `test_build_embed_handles_null_zone_and_owner`; `test_post_true_on_204`; `test_post_false_on_429`; `test_post_false_on_connection_error`; `test_fetch_reports_parses_response`.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement using endpoints from Task 1's probe (token URL and GraphQL URL as constants).
- [ ] **Step 4:** Run; expect PASS.
- [ ] **Step 5:** Commit.

### Task 5: Orchestration

**Files:**
- Create: `src/main.py`, `tests/test_main.py`

**Interfaces:**
- Consumes: `route`, `load_state`/`save_state`, `fetch_reports`/`get_token`, `build_embed`/`post`.
- Produces: `run(config: dict, state_path: str, env: dict) -> int` (returns count posted). Posts oldest-first; marks a code posted only if `post` returned True; a missing webhook env var for a channel counts as a failed post (logged without the URL), not a crash.

- [ ] **Step 1: Write failing tests** (all collaborators mocked): `test_first_run_seeds_without_posting`; `test_posts_new_report_to_routed_channel`; `test_does_not_repost_known_code`; `test_failed_post_not_marked_and_others_continue`; `test_missing_webhook_env_does_not_crash`; `test_posts_oldest_first`.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement `run` and a `__main__` entry that loads `config.yaml` and `os.environ`.
- [ ] **Step 4:** Run full suite `pytest -v`; expect all PASS.
- [ ] **Step 5:** Commit.

### Task 6: GitHub Actions workflow and setup docs

**Files:**
- Create: `.github/workflows/route-reports.yml`, update `README.md`

**Interfaces:**
- Consumes: `python -m src.main`.

- [ ] **Step 1:** Workflow: triggers `schedule: "*/5 * * * *"` and `workflow_dispatch`; `concurrency` group so runs never overlap; `permissions: contents: write`; steps checkout, setup-python 3.12, install requirements, run `python -m src.main` with the six secrets as env, then commit `state.json` back only if changed (`git diff --quiet` guard).
- [ ] **Step 2:** README: how to create the WCL API client (user's account), the four Discord webhooks (channel settings -> Integrations -> Webhooks), where to add the six repo secrets, and the cron-delay / 60-day-inactivity caveats.
- [ ] **Step 3 (user):** Push to a GitHub repo, add secrets, run workflow manually once (seeds state, posts nothing), then upload or wait for a new report and confirm it lands in the right channel.
- [ ] **Step 4:** Commit.
