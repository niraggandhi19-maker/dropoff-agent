---
description: Tell the agent about a finding (Fixed / Not a problem / Won't fix / Reset). It learns from this.
argument-hint: "<ISSUE-ID> <Fixed | Not a problem: why | Won't fix: why | Reset>"
---

# /feedback $ARGUMENTS

1. If `$ARGUMENTS` is empty: show open findings (`python3 scripts/db.py known-issues --open`, ID + headline +
   status) and ask which one and what verdict. One question.
2. `python3 scripts/feedback.py add --id <ISSUE-ID> --text "<verdict and reason>" --by owner`
3. Explain the effect in one line:
   - Fixed → next run checks it; if it's back, its team gets a "back after fix" message.
   - Not a problem → never reported again, and saved as a lesson the diagnoser reads before every run.
   - Won't fix → still counted in Repeats, no more alerts.
4. If that run's team drafts are still pending, re-draft: `python3 scripts/outbox.py draft --run <run_id>`.
