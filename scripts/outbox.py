"""Outbox for team messages.

By default messages are auto-approved and go out with the run. With `delivery.approval: required`,
the run only drafts them, and they wait here until the owner approves (team sheets are shared then too).

  python3 scripts/outbox.py draft   --run R            # put this run's lines in the outbox (pending)
  python3 scripts/outbox.py list    [--run R] [--status pending|approved|held|sent]
  python3 scripts/outbox.py approve --run R (--all | --teams "Engineering,Content")
  python3 scripts/outbox.py hold    --run R --teams "Pricing / Category"
  python3 scripts/outbox.py send    --run R [--dry-run]  # keys mode: post approved lines by webhook
  python3 scripts/outbox.py mark-sent --run R --target T # connector mode: after the reporter posts a line

The owner's own summary line is not gated (it only goes to the owner).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import load_secrets, load_setup, now_iso  # noqa: E402
import db  # noqa: E402
import slack  # noqa: E402

OWNER = "__owner__"


def approval_required() -> bool:
    """Auto-approve unless the owner asks to check messages first (`delivery.approval: required`)."""
    return (load_setup().get("delivery") or {}).get("approval", "auto") == "required"


def draft(run: str) -> list[dict]:
    con = db.connect()
    rows = []
    for target, text in slack.build_lines(run).items():
        status = "approved" if target == OWNER or not approval_required() else "pending"
        con.execute("""INSERT INTO outbox (run_id, target, text, status, created_at) VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(run_id, target) DO UPDATE SET text=excluded.text
                       WHERE outbox.status IN ('pending', 'approved') AND outbox.sent_at IS NULL""",
                    (run, target, text, status, now_iso()))
        rows.append({"target": target, "status": status, "text": text})
    con.commit()
    return rows


def listing(run: str | None = None, status: str | None = None) -> list[dict]:
    q, args = "SELECT * FROM outbox WHERE 1=1", []
    if run:
        q += " AND run_id=?"
        args.append(run)
    if status:
        q += " AND status=?"
        args.append(status)
    return [dict(r) for r in db.connect().execute(q + " ORDER BY run_id, target", args)]


def decide(run: str, teams: list[str] | None, status: str) -> list[dict]:
    con = db.connect()
    pending = [r["target"] for r in con.execute(
        "SELECT target FROM outbox WHERE run_id=? AND status IN ('pending','held','approved') AND sent_at IS NULL "
        "AND target != ?", (run, OWNER))]
    chosen = pending if teams is None else [t for t in teams if t in pending]
    unknown = [] if teams is None else [t for t in teams if t not in pending]
    for t in chosen:
        con.execute("UPDATE outbox SET status=?, decided_at=? WHERE run_id=? AND target=?", (status, now_iso(), run, t))
    con.commit()
    return [{"target": t, "status": status} for t in chosen] + [{"target": t, "error": "no draft"} for t in unknown]


def mark_sent(run: str, target: str) -> None:
    con = db.connect()
    con.execute("UPDATE outbox SET status='sent', sent_at=? WHERE run_id=? AND target=?", (now_iso(), run, target))
    con.commit()


def send_keys(run: str, dry_run: bool) -> list[dict]:
    hooks = load_secrets().get("slack") or {}
    out = []
    for r in listing(run, "approved"):
        hook = hooks.get("owner_webhook") if r["target"] == OWNER else (hooks.get("webhooks") or {}).get(r["target"])
        if dry_run or not hook:
            out.append({"target": r["target"], "sent": False, "why": "dry run" if dry_run else "no webhook"})
            continue
        slack.post(hook, r["text"])
        mark_sent(run, r["target"])
        out.append({"target": r["target"], "sent": True})
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("draft"); s.add_argument("--run", required=True)
    s = sub.add_parser("list"); s.add_argument("--run"); s.add_argument("--status")
    s = sub.add_parser("approve"); s.add_argument("--run", required=True)
    g = s.add_mutually_exclusive_group(required=True); g.add_argument("--all", action="store_true"); g.add_argument("--teams")
    s = sub.add_parser("hold"); s.add_argument("--run", required=True); s.add_argument("--teams", required=True)
    s = sub.add_parser("send"); s.add_argument("--run", required=True); s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("mark-sent"); s.add_argument("--run", required=True); s.add_argument("--target", required=True)
    a = p.parse_args(argv)
    teams = [t.strip() for t in a.teams.split(",")] if getattr(a, "teams", None) else None
    if a.cmd == "draft":
        res = draft(a.run)
    elif a.cmd == "list":
        res = listing(a.run, a.status)
    elif a.cmd == "approve":
        res = decide(a.run, None if a.all else teams, "approved")
    elif a.cmd == "hold":
        res = decide(a.run, teams, "held")
    elif a.cmd == "send":
        res = send_keys(a.run, a.dry_run)
    else:
        mark_sent(a.run, a.target)
        res = {"sent": a.target}
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
