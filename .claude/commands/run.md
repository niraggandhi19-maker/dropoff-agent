---
description: One full drop-off run across all platforms. Use "/run scheduled" for unattended runs.
argument-hint: "[scheduled]"
---

# /run $ARGUMENTS

> Unattended runs (cron) use `python3 scripts/run_pipeline.py` instead of this command: it runs each
> stage as its own session so nothing is cut off. This command is for runs in an open Claude Code window.

Mode: if `$ARGUMENTS` contains "scheduled" → **scheduled** (nobody is watching), else **manual**.

> Run every subagent in the foreground (`run_in_background: false`) and wait for it to finish.

## 0. Pre-checks
- `config/setup.yaml` must exist. If not: manual → tell the owner to run `/setup`; scheduled → stop.
- `python3 scripts/db.py status`. Personas and rivals must exist for every platform. If one is missing,
  build it now with persona-builder / rival-finder (same as setup).
- `python3 scripts/db.py refresh-due`. If due:
  - manual → ask: "Your personas and rivals were set up 4 months ago. Do you want to refresh them?"
    Yes → rebuild with persona-builder + rival-finder. No → `db.py snooze-refresh`.
  - scheduled → `python3 scripts/slack.py owner --text "Drop-off Agent: personas and rivals are 4 months old. Run /run in Claude Code to refresh them."`
    then `db.py snooze-refresh`, and continue with the saved ones.
- **Collect team feedback** (how the agent learns): local sheets → `python3 scripts/feedback.py collect --latest`;
  Claude connectors → the reporter's "Collect feedback" job (reads the "Team feedback" column of the last
  run's Google Sheets). Report what changed (Dismissed / Marked fixed / Won't fix).
- `python3 scripts/db.py start-run --mode <manual|scheduled>` → remember `run_id`.

## 1. For each platform, one at a time
1. **review-reader** subagent: reads only reviews newer than the cursor, saves them, returns new
   complaint themes. (First run: persona-builder already stored 3 months of reviews; still run it to
   catch any newer ones.)
2. **shopper** subagent with: run_id, mode, platform, persona, own product URL, 3 rivals,
   known open issues for this platform (`db.py known-issues --platform P --open`) so it can re-check them.
   - It returns `shopped`, `skipped` (CAPTCHA on a scheduled run, site down, etc.) or, on manual
     runs only, `paused_captcha`. Then ask the owner: "<Platform> is showing a CAPTCHA. Please solve it
     in the open browser window and reply 'done' (or 'skip')." On 'done', call the shopper again with
     its `resume_from`. On 'skip', `db.py skip-platform --reason "captcha, owner skipped"`.
   - If the persona's own SKU can't be found or bought on the platform, that's still a finding
     (critical: unlisted / out_of_stock) – let the diagnoser record it.
3. If shopped: **diagnoser** subagent with run_id and platform → writes
   `runs/<run_id>/<platform>/findings.json` and records it with `db.py record-findings`.
   Reviews-only problems are included too (evidence "From reviews only").

Keep a list of platforms that were actually shopped.

## 2. Price check across platforms
If 2+ platforms were shopped: `python3 scripts/crossplatform.py --run <run_id>`. It compares the price our
SKU showed on each platform's product page and records a Pricing finding if the gap is 10% or more.

## 3. Close and report
1. `python3 scripts/db.py close-run --run <run_id> --shopped <comma list>`
2. **reporter** subagent with run_id: uploads screenshots, syncs every sheet, and **drafts** the team Slack
   lines. With `delivery.approval: required` nothing reaches a team yet: the owner gets the drafts and
   approves them with `/approve`.

## 4. Summary
Manual: tell the owner in 5–8 lines: new findings by team (critical first), repeats with their counters,
anything "Not seen this run" (possibly fixed), skipped platforms, sheet links.
Scheduled: print the same summary (it goes to `runs/scheduled.log`).
Never include ₹ loss estimates.
