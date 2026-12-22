"""Local memory (SQLite): setup state, personas, rivals, reviews, runs and the issue history.

Every write the agent makes goes through this CLI, so the rules live in code:
  - review text is redacted before it is stored
  - impact level is calculated by impact.py, never typed in by the model
  - the owning team comes from config/reasons.yaml (+ "Unassigned" if the company lacks it)
  - repeats are counted, not re-alerted

Commands (all print JSON):
  init
  status
  save-fingerprint  --file F
  save-persona      --platform P --file F
  get-persona       --platform P
  save-rivals       --platform P --file F
  get-rivals        --platform P
  add-reviews       --platform P --file F [--run R]
  review-cursor     --platform P
  start-run         --mode manual|scheduled
  skip-platform     --run R --platform P --reason TEXT
  record-findings   --run R --file F
  close-run         --run R --shopped P1,P2
  abandon-run       --run R
  feedback          --id ISSUE (--verdict fixed|not_a_problem|wont_fix|reset [--note N] | --text "Not a problem: …") [--by WHO]
  lessons           [--platform P]
  known-issues      [--platform P] [--open]
  new-issues        --run R
  refresh-due
  snooze-refresh
  set-meta / get-meta --key K [--value V]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import DB_FILE, REFRESH_AFTER_DAYS, now_iso, platform_key, platform_prefix, team_for_reason, today  # noqa: E402
import impact  # noqa: E402
from redact import redact  # noqa: E402

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS fingerprint (id INTEGER PRIMARY KEY CHECK (id = 1), json TEXT, saved_at TEXT);
CREATE TABLE IF NOT EXISTS personas (
  platform TEXT PRIMARY KEY, json TEXT, pin_code TEXT, reviews_used INTEGER, built_at TEXT);
CREATE TABLE IF NOT EXISTS rivals (
  platform TEXT, rank INTEGER, json TEXT, picked_at TEXT, PRIMARY KEY (platform, rank));
CREATE TABLE IF NOT EXISTS reviews (
  id TEXT PRIMARY KEY, platform TEXT, review_date TEXT, rating REAL, text TEXT,
  themes TEXT, run_id TEXT, added_at TEXT);
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY, mode TEXT, started_at TEXT, finished_at TEXT, status TEXT, shopped TEXT);
CREATE TABLE IF NOT EXISTS skips (run_id TEXT, platform TEXT, reason TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS issues (
  issue_id TEXT PRIMARY KEY,
  signature TEXT UNIQUE,
  platform TEXT, persona TEXT, step TEXT, problem TEXT,
  reason TEXT, team TEXT, impact TEXT, score REAL, critical INTEGER,
  evidence TEXT, review_summary TEXT, rival_example TEXT, fix TEXT,
  screenshots TEXT, screenshot_link TEXT,
  first_seen TEXT, last_seen TEXT, first_run TEXT, last_run TEXT,
  times_seen INTEGER DEFAULT 1, status TEXT);
CREATE TABLE IF NOT EXISTS sightings (issue_id TEXT, run_id TEXT, at TEXT, PRIMARY KEY (issue_id, run_id));
CREATE TABLE IF NOT EXISTS feedback (
  issue_id TEXT, verdict TEXT, note TEXT, by TEXT, at TEXT, PRIMARY KEY (issue_id, at));
CREATE TABLE IF NOT EXISTS lessons (
  issue_id TEXT PRIMARY KEY, platform TEXT, reason TEXT, signature TEXT, headline TEXT, note TEXT, by TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS outbox (
  run_id TEXT, target TEXT, text TEXT, status TEXT, created_at TEXT, decided_at TEXT, sent_at TEXT,
  PRIMARY KEY (run_id, target));
"""

EVIDENCE = {"Seen live", "From reviews only", "Both"}
# Team feedback (from the sheet's "Team feedback" column or /feedback) and what it does:
VERDICTS = {
    "fixed": "Marked fixed",          # next run checks it: gone -> "Fix confirmed", back -> "Back after fix"
    "not_a_problem": "Dismissed",     # never reported again; kept as a lesson for the diagnoser
    "wont_fix": "Won't fix",          # still tracked and counted, but no more alerts
}
MUTED = ("Dismissed", "Won't fix")
REQUIRED_FINDING = ["signature", "platform", "step", "problem", "reason", "severity", "stage",
                    "evidence", "fix"]


def connect() -> sqlite3.Connection:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    have = {r["name"] for r in con.execute("PRAGMA table_info(issues)")}
    for col, ddl in (("headline", "TEXT DEFAULT ''"), ("scope", "TEXT DEFAULT 'Our listing'")):
        if col not in have:  # migrate databases made before these columns existed
            con.execute(f"ALTER TABLE issues ADD COLUMN {col} {ddl}")
    return con


def out(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def read_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get_meta(con, key, default=None):
    r = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_meta(con, key, value):
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, value))
    con.commit()


# ---------- setup objects ----------

def cmd_save_fingerprint(a):
    con = connect()
    fp = read_json(a.file)
    con.execute("INSERT OR REPLACE INTO fingerprint(id, json, saved_at) VALUES (1, ?, ?)",
                (json.dumps(fp, ensure_ascii=False), now_iso()))
    con.commit()
    out({"saved": "fingerprint"})


def cmd_save_persona(a):
    con = connect()
    p = read_json(a.file)
    for k in ("name", "pin_code", "reviews_used"):
        if k not in p:
            sys.exit(f"persona JSON is missing '{k}'")
    con.execute("INSERT OR REPLACE INTO personas VALUES (?, ?, ?, ?, ?)",
                (platform_key(a.platform), json.dumps(p, ensure_ascii=False), str(p["pin_code"]),
                 int(p["reviews_used"]), now_iso()))
    con.commit()
    set_meta(con, "personas_built_at", now_iso())  # refresh clock restarts on every (re)build
    out({"saved": "persona", "platform": platform_key(a.platform)})


def cmd_get_persona(a):
    r = connect().execute("SELECT * FROM personas WHERE platform=?", (platform_key(a.platform),)).fetchone()
    out(json.loads(r["json"]) | {"built_at": r["built_at"]} if r else None)


def cmd_save_rivals(a):
    con = connect()
    rivals = read_json(a.file)
    if len(rivals) != 3:
        sys.exit(f"Expected exactly 3 rivals, got {len(rivals)}")
    for r in rivals:
        for k in ("name", "url", "size", "price", "why"):
            if k not in r:
                sys.exit(f"rival {r.get('name', '?')} is missing '{k}'")
    plat = platform_key(a.platform)
    con.execute("DELETE FROM rivals WHERE platform=?", (plat,))
    for i, r in enumerate(rivals, 1):
        con.execute("INSERT INTO rivals VALUES (?, ?, ?, ?)", (plat, i, json.dumps(r, ensure_ascii=False), now_iso()))
    con.commit()
    out({"saved": "rivals", "platform": plat, "count": 3})


def cmd_get_rivals(a):
    rows = connect().execute("SELECT * FROM rivals WHERE platform=? ORDER BY rank",
                             (platform_key(a.platform),)).fetchall()
    out([json.loads(r["json"]) | {"rank": r["rank"], "picked_at": r["picked_at"]} for r in rows])


# ---------- reviews ----------

def _review_id(platform, r):
    basis = f"{platform}|{r.get('date', '')}|{r.get('rating', '')}|{r.get('text', '')[:200]}"
    return hashlib.sha1(basis.encode()).hexdigest()[:16]


def cmd_add_reviews(a):
    """Store reviews after redaction. Input: [{date: YYYY-MM-DD, rating, text, themes: [...]}].
    Reviewer names must NOT be in the file; they are dropped if present."""
    con = connect()
    plat = platform_key(a.platform)
    added = dup = 0
    for r in read_json(a.file):
        r.pop("author", None)
        r.pop("name", None)
        rid = _review_id(plat, r)
        if con.execute("SELECT 1 FROM reviews WHERE id=?", (rid,)).fetchone():
            dup += 1
            continue
        con.execute("INSERT INTO reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (rid, plat, r.get("date"), r.get("rating"), redact(r.get("text", "")),
                     json.dumps(r.get("themes", [])), a.run, now_iso()))
        added += 1
    con.commit()
    out({"platform": plat, "added": added, "duplicates_skipped": dup})


def cmd_review_cursor(a):
    r = connect().execute("SELECT MAX(review_date) AS d, COUNT(*) AS n FROM reviews WHERE platform=?",
                          (platform_key(a.platform),)).fetchone()
    out({"platform": platform_key(a.platform), "latest_review_date": r["d"], "stored_reviews": r["n"],
         "rule": "Next run reads only reviews newer than latest_review_date."})


def review_share(con, platform, themes: list[str]) -> float:
    """Share of this platform's stored reviews tagged with any of these themes."""
    rows = con.execute("SELECT themes FROM reviews WHERE platform=?", (platform,)).fetchall()
    if not rows or not themes:
        return 0.0
    want = {t.lower() for t in themes}
    hits = sum(1 for r in rows if want & {t.lower() for t in json.loads(r["themes"] or "[]")})
    return round(hits / len(rows), 3)


# ---------- runs ----------

def cmd_start_run(a):
    con = connect()
    running = con.execute("SELECT run_id FROM runs WHERE status='running'").fetchone()
    if running:
        sys.exit(f"Run {running['run_id']} is still marked running. Finish it with close-run first.")
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    con.execute("INSERT INTO runs VALUES (?, ?, ?, NULL, 'running', NULL)", (run_id, a.mode, now_iso()))
    con.commit()
    out({"run_id": run_id, "mode": a.mode, "is_first_run": con.execute(
        "SELECT COUNT(*) c FROM runs").fetchone()["c"] == 1})


def cmd_skip_platform(a):
    con = connect()
    con.execute("INSERT INTO skips VALUES (?, ?, ?, ?)", (a.run, platform_key(a.platform), a.reason, now_iso()))
    con.commit()
    out({"skipped": platform_key(a.platform), "reason": a.reason})


def _norm_sig(sig: str) -> str:
    return re.sub(r"[^a-z0-9|]+", "-", sig.lower()).strip("-")


def _next_issue_id(con, platform):
    prefix = platform_prefix(platform)
    n = con.execute("SELECT COUNT(*) c FROM issues WHERE issue_id LIKE ?", (prefix + "-%",)).fetchone()["c"]
    return f"{prefix}-{n + 1:03d}"


def cmd_record_findings(a):
    """Input: list of findings from the diagnoser. See .claude/agents/diagnoser.md for the format."""
    con = connect()
    findings = read_json(a.file)
    results = []
    for f in findings:
        missing = [k for k in REQUIRED_FINDING if not f.get(k)]
        if missing:
            sys.exit(f"Finding {f.get('signature', '?')} is missing {missing}")
        if f["evidence"] not in EVIDENCE:
            sys.exit(f"evidence must be one of {sorted(EVIDENCE)}")
        plat = platform_key(f["platform"])
        share = f.get("review_share")
        if share is None:
            share = review_share(con, plat, f.get("review_themes", []))
        sc = impact.score({
            "review_share": share,
            "seen_live": f["evidence"] in ("Seen live", "Both"),
            "severity": f["severity"], "stage": f["stage"],
            "rival_gap": f.get("rival_gap", 0), "critical_kind": f.get("critical_kind"),
            "platform_wide": f.get("platform_wide", False),
        })
        scope = "Platform-wide" if sc["platform_wide"] else "Our listing"
        headline = redact(" ".join((f.get("headline") or f["problem"]).split()))
        if len(headline) > 90:
            headline = headline[:89].rstrip() + "…"
        team = team_for_reason(f["reason"])
        sig = _norm_sig(f"{plat}|{f['reason']}|{f['signature']}")
        row = con.execute("SELECT * FROM issues WHERE signature=?", (sig,)).fetchone()
        shots = json.dumps(f.get("screenshots", []))
        if row is None:
            iid = _next_issue_id(con, plat)
            con.execute("""INSERT INTO issues (issue_id, signature, platform, persona, step, problem, reason, team,
                impact, score, critical, evidence, review_summary, rival_example, fix, screenshots,
                first_seen, last_seen, first_run, last_run, times_seen, status, headline, scope)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,'New',?,?)""",
                        (iid, sig, plat, f.get("persona", ""), f["step"], redact(f["problem"]), f["reason"], team,
                         sc["level"], sc["score"], int(sc["critical"]), f["evidence"],
                         redact(f.get("review_summary", "")), f.get("rival_example", ""), f["fix"], shots,
                         today(), today(), a.run, a.run, headline, scope))
            status = "New"
        else:
            iid = row["issue_id"]
            if row["last_run"] == a.run:
                status = row["status"]  # same issue reported twice in one run: ignore the duplicate
            elif row["status"] in MUTED:
                status = row["status"]  # the team said so: count it, never re-alert
            elif row["status"] in ("Marked fixed", "Fix confirmed"):
                status = "Back after fix"
            else:
                status = "Reopened" if row["status"] == "Not seen this run" else "Came up again"
            if row["last_run"] != a.run:
                # Repeats keep their original impact level (spec §12); only details are refreshed.
                con.execute("""UPDATE issues SET times_seen=times_seen+1, last_seen=?, last_run=?, status=?,
                    screenshots=?, evidence=? WHERE issue_id=?""",
                            (today(), a.run, status, shots,
                             "Both" if {row["evidence"], f["evidence"]} >= {"Seen live", "From reviews only"}
                             else row["evidence"], iid))
        con.execute("INSERT OR IGNORE INTO sightings VALUES (?, ?, ?)", (iid, a.run, now_iso()))
        results.append({"issue_id": iid, "status": status, "scope": scope, "impact": sc["level"] if status == "New" else row["impact"],
                        "critical": sc["critical"] if status == "New" else bool(row["critical"]), "team": team})
    con.commit()
    out(results)


def cmd_close_run(a):
    """Mark known issues on shopped platforms that weren't seen this run, and close the run."""
    con = connect()
    shopped = [platform_key(p) for p in a.shopped.split(",") if p.strip()] if a.shopped else []
    if get_meta(con, f"cross_checked:{a.run}"):
        shopped.append("cross_platform")  # the price check across platforms ran this time
    not_seen, fix_confirmed = [], []
    for plat in shopped:
        rows = con.execute("""SELECT issue_id, status FROM issues WHERE platform=? AND last_run != ?
                              AND status NOT IN ('Not seen this run', 'Fix confirmed', 'Dismissed', 'Won''t fix')
                              AND evidence != 'From reviews only'""", (plat, a.run)).fetchall()
        for r in rows:
            new = "Fix confirmed" if r["status"] == "Marked fixed" else "Not seen this run"
            con.execute("UPDATE issues SET status=? WHERE issue_id=?", (new, r["issue_id"]))
            (fix_confirmed if new == "Fix confirmed" else not_seen).append(r["issue_id"])
    con.execute("UPDATE runs SET finished_at=?, status='done', shopped=? WHERE run_id=?",
                (now_iso(), ",".join(shopped), a.run))
    con.commit()
    skips = [dict(r) for r in con.execute("SELECT platform, reason FROM skips WHERE run_id=?", (a.run,))]
    out({"run_id": a.run, "not_seen_this_run": not_seen, "fix_confirmed": fix_confirmed, "skipped": skips})


def parse_verdict(text: str) -> tuple[str | None, str]:
    """'Not a problem - Flipkart-wide' -> ('not_a_problem', 'Flipkart-wide'). Unknown -> (None, text)."""
    t = " ".join((text or "").split())
    low = t.lower()
    for verdict, words in (("not_a_problem", ("not a problem", "not an issue", "false positive", "not a bug",
                                              "not_a_problem", "dismiss")),
                           ("wont_fix", ("won't fix", "wont fix", "won’t fix", "wont_fix", "by design")),
                           ("fixed", ("fixed", "resolved", "done")),
                           ("reset", ("reset", "reopen"))):
        for w in words:
            if low.startswith(w):
                return verdict, t[len(w):].lstrip(" :-–—,.").strip()
    return None, t


def apply_feedback(con, issue_id: str, verdict: str, note: str = "", by: str = "") -> dict:
    row = con.execute("SELECT * FROM issues WHERE issue_id=?", (issue_id,)).fetchone()
    if not row:
        raise ValueError(f"No issue {issue_id}")
    last = con.execute("SELECT verdict, note FROM feedback WHERE issue_id=? ORDER BY at DESC LIMIT 1",
                       (issue_id,)).fetchone()
    if last and last["verdict"] == verdict and (last["note"] or "") == (note or ""):
        return {"issue_id": issue_id, "unchanged": True, "status": row["status"]}
    con.execute("INSERT INTO feedback VALUES (?, ?, ?, ?, ?)", (issue_id, verdict, redact(note), by, now_iso()))
    if verdict == "reset":
        con.execute("DELETE FROM lessons WHERE issue_id=?", (issue_id,))
        status = "Came up again"
    else:
        status = VERDICTS[verdict]
        if verdict == "not_a_problem":
            con.execute("INSERT OR REPLACE INTO lessons VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (issue_id, row["platform"], row["reason"], row["signature"].split("|", 2)[-1],
                         row["headline"] or row["problem"][:90], redact(note), by, now_iso()))
    con.execute("UPDATE issues SET status=? WHERE issue_id=?", (status, issue_id))
    con.commit()
    return {"issue_id": issue_id, "verdict": verdict, "status": status}


def cmd_feedback(a):
    con = connect()
    verdict, note = (a.verdict, a.note or "") if a.verdict else parse_verdict(a.text or "")
    if verdict not in (*VERDICTS, "reset"):
        sys.exit(f"Can't read a verdict from {a.text!r}. Start with: Fixed / Not a problem / Won't fix / Reset")
    out(apply_feedback(con, a.id, verdict, note, a.by or ""))


def cmd_lessons(a):
    q, args = "SELECT * FROM lessons", []
    if a.platform:
        q += " WHERE platform IN (?, 'cross_platform')"
        args.append(platform_key(a.platform))
    out([dict(r) for r in connect().execute(q, args)])


def cmd_abandon_run(a):
    """Close a run that crashed or was cut off. Its findings stay, but nothing is marked 'Not seen'."""
    con = connect()
    con.execute("UPDATE runs SET finished_at=?, status='abandoned' WHERE run_id=? AND status='running'",
                (now_iso(), a.run))
    con.commit()
    out({"run_id": a.run, "status": "abandoned"})


def cmd_set_link(a):
    con = connect()
    con.execute("UPDATE issues SET screenshot_link=? WHERE issue_id=?", (a.url, a.id))
    con.commit()
    out({"issue_id": a.id, "screenshot_link": a.url})


def cmd_known_issues(a):
    q, args = "SELECT * FROM issues WHERE 1=1", []
    if a.platform:
        q += " AND platform=?"
        args.append(platform_key(a.platform))
    if a.open:
        q += " AND status != 'Not seen this run'"
    rows = connect().execute(q + " ORDER BY critical DESC, score DESC", args).fetchall()
    out([dict(r) for r in rows])


def cmd_new_issues(a):
    rows = connect().execute("SELECT * FROM issues WHERE first_run=? ORDER BY critical DESC, score DESC",
                             (a.run,)).fetchall()
    out([dict(r) for r in rows])


def cmd_refresh_due(a):
    con = connect()
    built = get_meta(con, "personas_built_at")
    snoozed = get_meta(con, "refresh_snoozed_at")
    if not built:
        out({"due": False, "reason": "no personas yet"})
        return
    ref = max(built, snoozed or built)
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(ref)).days
    out({"due": age >= REFRESH_AFTER_DAYS, "days_since": age, "personas_built_at": built})


def cmd_snooze_refresh(a):
    set_meta(connect(), "refresh_snoozed_at", now_iso())
    out({"snoozed": True, "ask_again_in_days": REFRESH_AFTER_DAYS})


def cmd_status(a):
    con = connect()
    out({
        "fingerprint": bool(con.execute("SELECT 1 FROM fingerprint").fetchone()),
        "personas": [r["platform"] for r in con.execute("SELECT platform FROM personas")],
        "rivals": [r["platform"] for r in con.execute("SELECT DISTINCT platform FROM rivals")],
        "reviews": {r["platform"]: r["n"] for r in con.execute(
            "SELECT platform, COUNT(*) n FROM reviews GROUP BY platform")},
        "runs": con.execute("SELECT COUNT(*) c FROM runs").fetchone()["c"],
        "last_run": dict(r) if (r := con.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT 1").fetchone()) else None,
        "issues_by_status": {r["status"]: r["n"] for r in con.execute(
            "SELECT status, COUNT(*) n FROM issues GROUP BY status")},
    })


def cmd_meta(a):
    con = connect()
    if a.value is not None:
        set_meta(con, a.key, a.value)
    out({a.key: get_meta(con, a.key)})


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *args):
        s = sub.add_parser(name)
        for spec in args:
            flag, kw = spec
            s.add_argument(flag, **kw)
        s.set_defaults(fn=fn)

    F = ("--file", {"required": True})
    P = ("--platform", {"required": True})
    R = ("--run", {"required": True})
    add("init", lambda a: (connect(), out({"db": str(DB_FILE)})))
    add("status", cmd_status)
    add("save-fingerprint", cmd_save_fingerprint, F)
    add("save-persona", cmd_save_persona, P, F)
    add("get-persona", cmd_get_persona, P)
    add("save-rivals", cmd_save_rivals, P, F)
    add("get-rivals", cmd_get_rivals, P)
    add("add-reviews", cmd_add_reviews, P, F, ("--run", {}))
    add("review-cursor", cmd_review_cursor, P)
    add("start-run", cmd_start_run, ("--mode", {"choices": ["manual", "scheduled"], "required": True}))
    add("skip-platform", cmd_skip_platform, R, P, ("--reason", {"required": True}))
    add("record-findings", cmd_record_findings, R, F)
    add("close-run", cmd_close_run, R, ("--shopped", {"default": ""}))
    add("abandon-run", cmd_abandon_run, R)
    add("feedback", cmd_feedback, ("--id", {"required": True}), ("--verdict", {"choices": [*VERDICTS, "reset"]}),
        ("--note", {}), ("--text", {}), ("--by", {}))
    add("lessons", cmd_lessons, ("--platform", {}))
    add("set-link", cmd_set_link, ("--id", {"required": True}), ("--url", {"required": True}))
    add("known-issues", cmd_known_issues, ("--platform", {}), ("--open", {"action": "store_true"}))
    add("new-issues", cmd_new_issues, R)
    add("refresh-due", cmd_refresh_due)
    add("snooze-refresh", cmd_snooze_refresh)
    add("set-meta", cmd_meta, ("--key", {"required": True}), ("--value", {"required": True}))
    add("get-meta", cmd_meta, ("--key", {"required": True}), ("--value", {"default": None}))
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
