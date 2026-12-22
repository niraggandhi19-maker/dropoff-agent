"""Slack: one summary line per team channel + a link to that team's own sheet.

Only NEW findings from this run trigger a message (repeats just update the Repeats tab).
Findings for teams the company doesn't have ("Unassigned") go to the owner only.

  python3 scripts/slack.py notify  --run R [--dry-run]
  python3 scripts/slack.py owner   --text "..." [--dry-run]   # e.g. refresh reminder, skipped platform

Webhook URLs are secrets: they live in ~/.config/dropoff-agent/secrets.yaml, never in the project.
  slack:
    owner_webhook: https://hooks.slack.com/services/...
    webhooks:
      Engineering: https://hooks.slack.com/services/...
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import load_platforms, load_secrets  # noqa: E402
import db  # noqa: E402
import sheets  # noqa: E402

IMPACT_ORDER = {"High": 0, "Medium": 1, "Low": 2}


def _plat_label(key: str) -> str:
    return load_platforms().get(key, {}).get("label", key.replace("_", " ").title())


def _join(items: list[str]) -> str:
    items = list(dict.fromkeys(items))
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _short(text: str, n: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _link(url: str | None, label: str) -> str:
    if not url:
        return f"{label} (link not set up yet)"
    if url.startswith("http"):
        return f"<{url}|{label}>"
    return f"{label}: {url}"


def team_line(team: str, issues: list[dict], link: str | None) -> str:
    issues = sorted(issues, key=lambda r: (-r["critical"], IMPACT_ORDER.get(r["impact"], 3), -(r["score"] or 0)))
    top = issues[0]
    plats = _join([_plat_label(i["platform"]) for i in issues])
    crit = sum(i["critical"] for i in issues)
    n = len(issues)
    if crit:
        head = f"🔴 *{team}:* {crit} critical drop-off{'s' if crit > 1 else ''} found on {plats}"
        if n > crit:
            head += f" (+{n - crit} more new)"
    else:
        levels = [lvl for lvl in IMPACT_ORDER if any(i["impact"] == lvl for i in issues)]
        if len(levels) == 1:
            head = f"*{team}:* {n} new {levels[0].lower()}-impact drop-off{'s' if n > 1 else ''} on {plats}"
        else:
            mix = ", ".join(f"{sum(i['impact'] == lvl for i in issues)} {lvl.lower()}" for lvl in levels)
            head = f"*{team}:* {n} new drop-offs on {plats} ({mix})"
    return f"{head} ({_short(top.get('headline') or top['problem'], 90)}). Details → {_link(link, f'{team} sheet')}"


def build_lines(run: str) -> dict[str, str]:
    con = db.connect()
    new = [dict(r) for r in con.execute("SELECT * FROM issues WHERE first_run=?", (run,)).fetchall()]
    # A problem the team marked fixed that came back is a regression: that is worth a message too.
    back = [dict(r) for r in con.execute(
        "SELECT * FROM issues WHERE last_run=? AND status='Back after fix' AND first_run!=?", (run, run)).fetchall()]
    links = sheets.links()
    by_team: dict[str, list[dict]] = {}
    for i in new:
        by_team.setdefault(i["team"], []).append(i)
    back_by_team: dict[str, list[dict]] = {}
    for i in back:
        back_by_team.setdefault(i["team"], []).append(i)
    lines = {}
    for team in list(by_team) + [t for t in back_by_team if t not in by_team]:
        if team == sheets.UNASSIGNED:
            continue
        parts = [team_line(team, by_team[team], links.get(team))] if team in by_team else []
        if team in back_by_team:
            b = back_by_team[team]
            parts.append(f"↩️ *{team}:* {len(b)} problem{'s' if len(b) > 1 else ''} you marked fixed "
                         f"{'are' if len(b) > 1 else 'is'} back ({_short(b[0].get('headline') or b[0]['problem'], 90)}). "
                         f"Details → {_link(links.get(team), f'{team} sheet')}")
        lines[team] = "\n".join(parts)
    # Owner summary: totals, unassigned, skipped platforms.
    skips = [dict(r) for r in con.execute("SELECT platform, reason FROM skips WHERE run_id=?", (run,))]
    unassigned = by_team.get(sheets.UNASSIGNED, [])
    parts = [f"*Drop-off run {run}:* {len(new)} new finding{'s' if len(new) != 1 else ''}"]
    crit = sum(i["critical"] for i in new)
    if crit:
        parts[0] = "🔴 " + parts[0] + f", {crit} critical"
    if unassigned:
        parts.append(f"{len(unassigned)} unassigned (no team set up for them)")
    if back:
        parts.append(f"{len(back)} back after a fix")
    if skips:
        parts.append("skipped: " + ", ".join(f"{_plat_label(s['platform'])} ({s['reason']})" for s in skips))
    lines["__owner__"] = "; ".join(parts) + f". Master → {_link(links.get(sheets.MASTER), 'Master sheet')}"
    return lines


def post(webhook: str, text: str) -> None:
    import requests
    r = requests.post(webhook, json={"text": text}, timeout=15)
    r.raise_for_status()


def cmd_notify(a):
    lines = build_lines(a.run)
    hooks = (load_secrets().get("slack") or {})
    team_hooks = hooks.get("webhooks") or {}
    report = []
    for team, text in lines.items():
        hook = hooks.get("owner_webhook") if team == "__owner__" else team_hooks.get(team)
        if a.dry_run or not hook:
            report.append({"to": team, "sent": False, "why": "dry run" if a.dry_run else "no webhook set",
                           "text": text})
            continue
        post(hook, text)
        report.append({"to": team, "sent": True, "text": text})
    print(json.dumps(report, indent=2, ensure_ascii=False))


def cmd_owner(a):
    hook = (load_secrets().get("slack") or {}).get("owner_webhook")
    if a.dry_run or not hook:
        print(json.dumps({"sent": False, "why": "dry run" if a.dry_run else "no owner webhook set", "text": a.text}))
        return
    post(hook, a.text)
    print(json.dumps({"sent": True, "text": a.text}))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("notify")
    s.add_argument("--run", required=True)
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_notify)
    s = sub.add_parser("owner")
    s.add_argument("--text", required=True)
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_owner)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
