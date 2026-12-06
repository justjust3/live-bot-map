# Live Bot Map

Public, animated map of Jimmy's bots grouped by role. Shows only bot names, role group,
last-activity times and generic "有新動態" events. No descriptions, no message content.

- `public/` — static site served by Render (index = orbit map, list = cards, constellation = sky view).
- Feed: `status.json` on the `feed` branch of this repo, read from raw.githubusercontent.com.
  Updating the feed never rebuilds the Render site (Render only deploys `main`).
- `refresh.sh` — one-shot: `scripts/generate.py` -> `scripts/feed_schema.py` gate -> `scripts/publish_feed.sh`.
  Settings come from `/workspace/live-bot-map-secrets/.env` (outside git, chmod 600).
- `scripts/predeploy_check.sh` — run before every deploy; checks the gate against `tests/fixtures`,
  noindex/CSP, unsafe DOM sinks, and secrets.
- `config/clusters.json` — role groups (agent-folder id prefixes); unmatched bots go to `other` (其他).

## Deploying site changes
Render static site `live-bot-map` (srv-dcab8iuk1f9s739d78eg), free plan, publishes `public/` from `main`.
The repo isn't linked through Render's GitHub app, so pushes to `main` do NOT auto-deploy:
run `scripts/predeploy_check.sh`, push, then trigger a deploy (Render MCP `trigger_deploy` or dashboard).
Feed updates go to the `feed` branch and never cause a deploy.
