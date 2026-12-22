# Setup guide

Start with the [quick start](../README.md#-quick-start). This page covers the rest.

## Connect Slack and Google

### Option A: your Claude connectors (default, no keys)
If Slack and Google Drive are connected to your Claude account, set in `config/setup.yaml`:
```yaml
delivery:
  mode: claude_connectors
  audience: owner_only      # test: everything comes to you; switch to "teams" to go live
  owner_slack_user_id: U0XXXXXXX
```
The reporter uploads the sheets to a new Drive folder each run (they become Google Sheets with both tabs)
and sends the Slack lines. With `owner_only` it's one DM to you; with `teams` each team's line goes to its
channel and its sheet is shared with its emails as commenter. Messages post as you, not a bot.
For scheduled runs, `delivery.connector_tools` must name the connector tools as they appear in Claude Code
on your machine (check with `/mcp`).

### Option B: keys (a Slack bot + your own Google sign-in; secrets stay outside the project)
Set `delivery.mode: keys`, then:
Without these the agent still works: it writes `.xlsx` sheets to `runs/<run_id>/sheets/` and prints the
Slack lines instead of sending them.

Create `~/.config/dropoff-agent/secrets.yaml`:
```yaml
slack:
  owner_webhook: https://hooks.slack.com/services/XXX/YYY/ZZZ      # your DM or a private channel
  webhooks:                                                        # one per team, names as in setup.yaml
    Engineering: https://hooks.slack.com/services/...
    Growth / Marketing: https://hooks.slack.com/services/...
google:
  oauth_client_file: ~/.config/dropoff-agent/google_oauth_client.json
  token_file: ~/.config/dropoff-agent/google_token.json
```

**Slack:** create a Slack app → *Incoming Webhooks* → *Add New Webhook to Workspace* → pick the team's
channel. Repeat per team channel, plus one for you (owner).

**Google (personal login, recommended):** in Google Cloud Console create a project, enable the
*Google Sheets API* and *Google Drive API*, create an *OAuth client ID* of type *Desktop app*, and save
the JSON as `~/.config/dropoff-agent/google_oauth_client.json`. The first `sheets.py init` opens a browser
to sign in once. You own all the files; each team's folder is shared with that team's emails as
*commenter*. The agent can only touch files it created (`drive.file` scope).

(A service account also works: set `service_account_file:` instead. Service accounts have no Drive storage
of their own on most accounts, so use a shared drive if file creation fails.)

## What's where
```
CLAUDE.md                 rules (hard rules, evidence, reasons → teams)
.claude/commands/         /setup, /run, /approve, /feedback
.claude/agents/           fingerprint, persona-builder, rival-finder, review-reader, shopper, diagnoser, reporter
scripts/                  deterministic helpers, no LLM calls
  db.py                   memory: setup state, personas, rivals, reviews, issues, repeats
  redact.py               removes phone numbers, emails, UPI IDs, order IDs, card/PAN numbers
  impact.py               High / Medium / Low from reach, severity, stage, rival gap; strict critical list
  units.py                price per unit (ml, g, count, packs)
  steplog.py              append-only shopping log + code-calculated metrics
  sheets.py               Google Sheets + Drive (or local .xlsx)
  slack.py                one summary line per team (new findings only)
  outbox.py               outbox for team messages (holds them if approval is on)
  feedback.py             turns team feedback into lessons
  crossplatform.py        price gap for your SKU across platforms
  run_pipeline.py         unattended run, one stage at a time
  schedule.py             installs the cron line for scheduled runs
config/                   reasons → teams, platform notes, browser profiles, setup.yaml (yours)
data/                     memory.db
runs/<run_id>/            screenshots, action_log.jsonl, findings, local sheets
```

