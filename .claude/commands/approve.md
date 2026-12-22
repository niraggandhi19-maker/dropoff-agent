---
description: Review and approve (or hold) the team messages a run drafted. Nothing reaches a team without this.
argument-hint: "[all | team names | hold team names] [run_id]"
---

# /approve $ARGUMENTS

1. `python3 scripts/outbox.py list --status pending` (and `--status held`). Show the owner each draft:
   team, the exact Slack line, and that team's new findings (`python3 scripts/db.py new-issues --run <run_id>`)
   in one line each. If there's nothing pending, say so and stop.
2. Decide from `$ARGUMENTS`:
   - `all` → `python3 scripts/outbox.py approve --run <run_id> --all`
   - team names → `--teams "Engineering,Content"`
   - `hold <teams>` → `python3 scripts/outbox.py hold --run <run_id> --teams "<teams>"`
   - empty → ask the owner which to approve (one question), then do it.
   If the owner wants to change a finding first (wrong team, not a real problem), use `/feedback` and
   re-run `python3 scripts/outbox.py draft --run <run_id>` before approving.
3. Send what's approved, via the **reporter** subagent with: "Send approved messages for run <run_id>".
4. Tell the owner what was sent, what's held, and the links.
