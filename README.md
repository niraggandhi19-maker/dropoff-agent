# Drop-off Agent

A Claude Code agent that finds **why mobile shoppers in India drop off before buying one product (SKU)**,
and tells **the team that owns each problem** what to fix, with screenshots, a rival example and an
impact level (High / Medium / Low, never ₹ estimates).

**Visual explainer (start here): [`docs/HOW-IT-WORKS.md`](docs/HOW-IT-WORKS.md).** Full spec: [`docs/spec.md`](docs/spec.md). Rules the agent always follows: [`CLAUDE.md`](CLAUDE.md).

## How it works
```
/setup (once)  product URL + platforms + schedule + teams
               → fingerprint → per platform: persona (from reviews) + 3 rivals → sheets
/run           per platform: new reviews → persona shops our SKU + 3 rivals (mobile)
               → stops at OTP/login or payment → findings → team → fix → impact
               → master + team sheets (Findings, Repeats) → one Slack line per team
```

## Install
Needs: Claude Code, Node 18+, Python 3.10+.
```bash
cd dropoff-agent
```
```bash
pip install -r requirements.txt
```
```bash
npx -y playwright install chromium
```
Then open Claude Code **in this folder** (`claude`), accept the "trust this folder" prompt, approve the
`playwright` MCP server when asked, and type `/setup`. (Trusting the folder once is also what lets
scheduled runs use the project's permissions.)

## Use
| Command | What it does |
|---|---|
| `/setup` | One-time questions, then builds fingerprint, personas, rivals, sheets, schedule |
| `/run` | One full run now. A browser window opens; if a CAPTCHA appears you'll be asked to solve it |
| `/approve` | Review the team messages a run drafted; approve or hold each (nothing reaches a team without this) |
| `/feedback` | Tell the agent a finding is Fixed / Not a problem / Won't fix. It learns from this |
| `python3 scripts/run_pipeline.py` | What the schedule runs: unattended, one stage after another (a CAPTCHA skips that platform) |

Handy checks: `python3 scripts/db.py status`, `python3 scripts/schedule.py show`, `python3 -m pytest -q`.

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
.claude/commands/         /setup, /run
.claude/agents/           fingerprint, persona-builder, rival-finder, review-reader, shopper, diagnoser, reporter
scripts/                  deterministic helpers, no LLM calls
  db.py                   memory: setup state, personas, rivals, reviews, issues, repeats
  redact.py               removes phone numbers, emails, UPI IDs, order IDs, card/PAN numbers
  impact.py               High / Medium / Low from reach, severity, stage, rival gap; strict critical list
  units.py                price per unit (ml, g, count, packs)
  steplog.py              append-only shopping log + code-calculated metrics
  sheets.py               Google Sheets + Drive (or local .xlsx)
  slack.py                one summary line per team (new findings only)
  schedule.py             installs the cron line for scheduled runs
config/                   reasons → teams, platform notes, browser profiles, setup.yaml (yours)
data/                     memory.db
runs/<run_id>/            screenshots, action_log.jsonl, findings, local sheets
```

## Guardrails
Never logs in, enters an OTP, pays or submits forms · test persona data only (pin code, search terms,
visible coupon codes) · human pace, one product at a time · CAPTCHAs go to the owner or the platform is
skipped · personal details removed before storage · no paid LLM APIs · secrets outside the project ·
each team sees only its own sheet.

## Known limits
- Amazon shows only a few reviews without login, so its persona is built from fewer reviews (stated in
  the persona's `basis`). Blinkit has few written reviews.
- Sites change their layouts; the shopper follows what it sees and notes differences.
- Check each platform's terms on automated browsing. Keep runs small.
- Scheduled runs need the computer on and Claude Code signed in.
