"""Unattended run, stage by stage. This is what the schedule runs.

  python3 scripts/run_pipeline.py [--mcp-config config/mcp-scheduled.json] [--review-cap 60] [--dry-run-slack]

Why a script: in headless mode, Claude Code may move a long subagent to the background and then exit
when the main turn ends, cutting the run off halfway. So this script starts each stage as its own
`claude -p --agent <name>` session, one after another, and waits for each to finish. The mechanical
steps (start/close the run, price check, sheets, Slack) are plain Python here, with no AI involved.

Mode is always "scheduled": nobody is watching, so a CAPTCHA skips that platform.
Manual runs: use /run in Claude Code (an open window waits for its subagents).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, RUNS_DIR, load_platforms, load_setup, platform_key  # noqa: E402
import crossplatform  # noqa: E402
import db  # noqa: E402

ALLOWED = ["mcp__playwright", "Bash(python3 scripts/*)", "Bash(mkdir -p runs/*)", "Bash(mkdir *)",
           "Read", "Write", "Edit", "Glob", "Grep"]
TIMEOUT_MIN = {"reporter": 20, "fingerprint": 15, "persona-builder": 30, "rival-finder": 30, "review-reader": 20,
               "shopper": 60, "diagnoser": 20}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def q(cmd: list[str]) -> dict | list | None:
    """Run a db.py-style command and return its JSON output."""
    r = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return json.loads(r.stdout) if r.stdout.strip() else None


class Runner:
    def __init__(self, mcp_config: str, log_dir: Path):
        self.mcp_config = mcp_config
        self.log_dir = log_dir
        self.claude = shutil.which("claude") or "claude"

    def agent(self, name: str, task: str, tag: str, extra_tools: list[str] | None = None) -> str:
        """One stage = one Claude Code session running one subagent definition, in the foreground."""
        self.log_dir.mkdir(parents=True, exist_ok=True)
        prompt = (f"{task}\n\nMode: scheduled. Nobody is watching: never ask questions or wait for anyone; "
                  f"a CAPTCHA means skip (see your instructions). Follow CLAUDE.md. Do the whole job yourself "
                  f"in this session, then reply with your result.")
        cmd = [self.claude, "-p", prompt, "--agent", name, "--mcp-config", self.mcp_config,
               "--allowedTools", *ALLOWED, *(extra_tools or []), "--output-format", "json"]
        if not extra_tools:  # connector stages need the user's Claude connectors, so no strict MCP there
            cmd.insert(cmd.index("--allowedTools"), "--strict-mcp-config")
        log(f"→ {name} ({tag})")
        t0 = time.time()
        try:
            r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=TIMEOUT_MIN[name] * 60)
            raw = r.stdout
        except subprocess.TimeoutExpired as e:
            raw = json.dumps({"is_error": True, "result": f"timed out after {TIMEOUT_MIN[name]} min"})
            if e.stdout:
                raw = e.stdout if isinstance(e.stdout, str) else e.stdout.decode(errors="replace")
        (self.log_dir / f"{tag}.json").write_text(raw or "", encoding="utf-8")
        try:
            res = json.loads(raw)
            text, err = res.get("result", ""), res.get("is_error", False)
        except (json.JSONDecodeError, TypeError):
            text, err = (raw or "")[-2000:], True
        log(f"← {name} ({tag}) in {round((time.time() - t0) / 60, 1)} min{' — ERROR' if err else ''}")
        return text


def ensure_base(run: Runner, setup: dict, review_cap: int) -> None:
    """Build anything setup should have made but is missing (fingerprint, personas, rivals)."""
    status = q(["scripts/db.py", "status"])
    if not status["fingerprint"]:
        run.agent("fingerprint", f"Product URL: {setup['product']['url']}", "fingerprint")
    plats = setup["platforms"]
    # marketplaces first, brand site last, so its rivals can reuse the marketplace rivals' brands
    for p in sorted(plats, key=lambda p: p["key"] == "brand_site"):
        key = platform_key(p["key"])
        status = q(["scripts/db.py", "status"])
        if key not in status["personas"]:
            run.agent("persona-builder",
                      f"Platform: {key}\nProduct URL on this platform: {p.get('product_url') or '(find it)'}\n"
                      f"Pin code setting: {p.get('pin_code', 'auto')}\nCap: read at most {review_cap} reviews.\n"
                      f"Fingerprint: run `python3 scripts/db.py status` and read runs/setup/fingerprint.json.",
                      f"persona-{key}")
        if key not in q(["scripts/db.py", "status"])["rivals"]:
            others = {o["key"]: q(["scripts/db.py", "get-rivals", "--platform", o["key"]])
                      for o in plats if o["key"] != key}
            run.agent("rival-finder",
                      f"Platform: {key}\nPersona: `python3 scripts/db.py get-persona --platform {key}`\n"
                      f"Fingerprint: runs/setup/fingerprint.json\n"
                      f"Rivals already picked on other platforms: {json.dumps(others, ensure_ascii=False)}",
                      f"rivals-{key}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mcp-config", default="config/mcp-scheduled.json")
    ap.add_argument("--review-cap", type=int, default=300)
    ap.add_argument("--dry-run-slack", action="store_true")
    a = ap.parse_args()

    setup = load_setup()
    if not setup:
        sys.exit("No config/setup.yaml. Run /setup in Claude Code first.")
    db.connect()

    # A run left 'running' by a crash is closed as abandoned: memory is not touched.
    last = q(["scripts/db.py", "status"])["last_run"]
    if last and last["status"] == "running":
        q(["scripts/db.py", "abandon-run", "--run", last["run_id"]])
        log(f"Closed unfinished run {last['run_id']} as abandoned")

    due = q(["scripts/db.py", "refresh-due"])
    if due.get("due"):
        q(["scripts/slack.py", "owner", "--text", "Drop-off Agent: personas and rivals are 4 months old. "
           "Run /run in Claude Code to refresh them."] + (["--dry-run"] if a.dry_run_slack else []))
        q(["scripts/db.py", "snooze-refresh"])

    # Learn from people first: read the "Team feedback" column of the last run's sheets.
    delivery = setup.get("delivery") or {}
    connectors = delivery.get("mode") == "claude_connectors" and not a.dry_run_slack
    tools = delivery.get("connector_tools") or [("mcp__claude_ai_Gmail" if delivery.get("alerts") == "gmail" else "mcp__claude_ai_Slack"), "mcp__claude_ai_Google_Drive"]
    if connectors and db.get_meta(db.connect(), "connector_links"):
        Runner(a.mcp_config, RUNS_DIR / "setup" / "logs").agent(
            "reporter", "Job: Collect feedback", "collect-feedback", extra_tools=[*tools, "Bash(sha256sum *)"])
    else:
        log(f"Feedback from local sheets: {json.dumps(q(['scripts/feedback.py', 'collect', '--latest']))[:300]}")

    boot = Runner(a.mcp_config, RUNS_DIR / "setup" / "logs")
    ensure_base(boot, setup, a.review_cap)

    run_id = q(["scripts/db.py", "start-run", "--mode", "scheduled"])["run_id"]
    run = Runner(a.mcp_config, RUNS_DIR / run_id / "logs")
    log(f"Run {run_id} started")
    shopped = []
    for p in setup["platforms"]:
        key = platform_key(p["key"])
        persona = q(["scripts/db.py", "get-persona", "--platform", key])
        rivals = q(["scripts/db.py", "get-rivals", "--platform", key])
        known = [{"issue_id": i["issue_id"], "headline": i["headline"] or i["problem"][:90],
                  "signature": i["signature"].split("|", 2)[-1], "step": i["step"]}
                 for i in q(["scripts/db.py", "known-issues", "--platform", key, "--open"])]
        if not persona or len(rivals or []) != 3:
            q(["scripts/db.py", "skip-platform", "--run", run_id, "--platform", key,
               "--reason", "persona or rivals missing"])
            continue
        own_url = persona.get("product_url") or p.get("product_url") or setup["product"]["url"]
        run.agent("review-reader", f"run_id: {run_id}\nplatform: {key}\npersona: {json.dumps(persona, ensure_ascii=False)}",
                  f"reviews-{key}")
        run.agent("shopper",
                  f"run_id: {run_id}\nmode: scheduled\nplatform: {key}\nour product URL: {own_url}\n"
                  f"persona: {json.dumps(persona, ensure_ascii=False)}\n"
                  f"rivals (rival1..3 in this order): {json.dumps(rivals, ensure_ascii=False)}\n"
                  f"known open issues to re-check: {json.dumps(known, ensure_ascii=False)}",
                  f"shop-{key}")
        notes = RUNS_DIR / run_id / key / "shop_notes.json"
        skipped = any(s["platform"] == key for s in db.connect().execute(
            "SELECT platform FROM skips WHERE run_id=?", (run_id,)))
        if skipped:
            continue
        if not notes.exists():
            q(["scripts/db.py", "skip-platform", "--run", run_id, "--platform", key,
               "--reason", "shopper did not finish"])
            continue
        run.agent("diagnoser", f"run_id: {run_id}\nplatform: {key}", f"diagnose-{key}")
        shopped.append(key)

    if len(shopped) >= 2:
        log(f"Price check across platforms: {json.dumps(crossplatform.check(run_id))[:200]}")
    closed = q(["scripts/db.py", "close-run", "--run", run_id, "--shopped", ",".join(shopped)])
    if connectors:
        result = run.agent("reporter", f"Job: Publish run {run_id}", "report", extra_tools=[*tools, "Bash(sha256sum *)"])
        sync = {"mode": "google (Claude connectors)"}
        slack = [{"sent": True, "text": result[:300]}]
    else:
        q(["scripts/sheets.py", "upload", "--run", run_id])
        sync = q(["scripts/sheets.py", "sync", "--run", run_id])
        drafts = q(["scripts/outbox.py", "draft", "--run", run_id])
        slack = q(["scripts/outbox.py", "send", "--run", run_id] + (["--dry-run"] if a.dry_run_slack else []))
        pending = [d["target"] for d in drafts if d["status"] == "pending"]
        if pending:
            log(f"Held for approval (/approve): {', '.join(pending)}")

    # Summary (goes to runs/scheduled.log when run by cron)
    con = db.connect()
    labels = load_platforms()
    new = [dict(r) for r in con.execute("SELECT * FROM issues WHERE first_run=? ORDER BY critical DESC, score DESC", (run_id,))]
    again = [dict(r) for r in con.execute("SELECT * FROM issues WHERE last_run=? AND first_run!=?", (run_id, run_id))]
    print(f"\n=== Drop-off run {run_id} ===")
    print(f"Shopped: {', '.join(labels.get(s, {}).get('label', s) for s in shopped) or 'none'}")
    for s in closed["skipped"]:
        print(f"Skipped: {s['platform']} ({s['reason']})")
    print(f"New findings: {len(new)}")
    for i in new:
        print(f"  {'🔴 ' if i['critical'] else ''}{i['issue_id']} [{i['impact']}{', platform-wide' if i['scope'] == 'Platform-wide' else ''}] "
              f"{i['team']}: {i['headline'] or i['problem'][:90]}")
    print(f"Seen again: {len(again)}")
    for i in again:
        print(f"  {i['issue_id']} ×{i['times_seen']} ({i['status']}): {i['headline'] or i['problem'][:90]}")
    if closed["not_seen_this_run"]:
        print(f"Not seen this run (possibly fixed): {', '.join(closed['not_seen_this_run'])}")
    print(f"Sheets: {sync.get('mode')}  ·  Slack lines: {sum(1 for s in slack if s.get('sent'))} sent, "
          f"{sum(1 for s in slack if not s.get('sent'))} not sent")


if __name__ == "__main__":
    main()
