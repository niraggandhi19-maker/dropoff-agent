"""Tests for the deterministic helpers. Run: python3 -m pytest -q"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Fresh DB, runs dir, setup and secrets per test."""
    import common
    monkeypatch.setattr(common, "DB_FILE", tmp_path / "memory.db")
    monkeypatch.setattr(common, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(common, "SETUP_FILE", tmp_path / "setup.yaml")
    monkeypatch.setattr(common, "SECRETS_FILE", tmp_path / "no-secrets.yaml")
    (tmp_path / "setup.yaml").write_text(
        "product: {label: Test Serum 30 ml}\n"
        "teams:\n"
        "  - {name: Engineering, emails: [e@x.com]}\n"
        "  - {name: Operations / Logistics, emails: [o@x.com]}\n"
        "  - {name: Growth / Marketing, emails: [g@x.com]}\n")
    import db, sheets, slack, steplog  # noqa: E401
    for m in (db, steplog, sheets, slack):
        for name in ("DB_FILE", "RUNS_DIR", "SETUP_FILE", "SECRETS_FILE"):
            if hasattr(m, name):
                monkeypatch.setattr(m, name, getattr(common, name))
    yield tmp_path


# ---------- redact ----------

def test_redact_removes_personal_details():
    from redact import redact
    text = ("Call me on +91 98765 43210 or 9876543210, mail a.b@gmail.com, upi me@okaxis, "
            "order 402-1234567-1234567, OD123456789012345, order id: AB12CD34, PAN ABCDE1234F")
    out = redact(text)
    for bad in ("98765", "9876543210", "gmail", "okaxis", "402-1234567", "OD1234", "AB12CD34", "ABCDE1234F"):
        assert bad not in out, bad
    assert "[REDACTED]" in out


def test_redact_keeps_normal_text():
    from redact import redact
    text = "Ordered 2 bottles for ₹599, delivered to 452001 in 5 days. Order delivered late."
    assert redact(text) == text


# ---------- units ----------

def test_price_per_unit_and_compare():
    from units import compare, price_per_unit
    own = price_per_unit(599, "30 ml")
    rival = price_per_unit(549, "30ml")
    assert own["unit"] == "ml" and round(own["per_unit"], 2) == 19.97
    assert compare(own, rival) == pytest.approx(9.1, abs=0.1)
    assert price_per_unit(399, "Pack of 2 x 50 g")["total"] == 100
    assert price_per_unit(1200, "1 L")["total"] == 1000
    with pytest.raises(ValueError):
        price_per_unit(100, "large")


# ---------- impact ----------

def test_impact_levels():
    from impact import score
    high = score({"review_share": 0.25, "seen_live": True, "severity": "blocks", "stage": "checkout", "rival_gap": 3})
    low = score({"review_share": 0, "seen_live": False, "severity": "annoys", "stage": "product_page", "rival_gap": 0})
    assert high["level"] == "High" and not high["critical"]
    assert low["level"] == "Low"
    crit = score({"severity": "annoys", "stage": "search", "rival_gap": 0, "critical_kind": "unlisted"})
    assert crit["critical"] and crit["level"] == "High"
    with pytest.raises(ValueError):
        score({"severity": "annoys", "stage": "search", "critical_kind": "ugly_banner"})


# ---------- db: findings, repeats, reopen ----------

def _finding(**kw):
    f = {"signature": "cod-not-available", "platform": "flipkart", "persona": "Indore buyer",
         "step": "Pin code", "stage": "pin_code", "problem": "COD not available for 452001",
         "reason": "delivery", "severity": "blocks", "evidence": "Seen live", "rival_gap": 2,
         "fix": "Enable COD", "screenshots": []}
    f.update(kw)
    return f


def _record(tmp, run, findings, capsys):
    import db
    p = tmp / f"f_{run}.json"
    p.write_text(json.dumps(findings))
    db.main(["record-findings", "--run", run, "--file", str(p)])
    return json.loads(capsys.readouterr().out)


def test_repeat_and_reopen_cycle(isolated, capsys):
    import db
    r1 = _record(isolated, "run1", [_finding()], capsys)
    assert r1[0]["issue_id"] == "FLK-001" and r1[0]["status"] == "New"
    assert r1[0]["team"] == "Operations / Logistics"

    r2 = _record(isolated, "run2", [_finding(evidence="From reviews only")], capsys)
    assert r2[0]["status"] == "Came up again"

    db.main(["close-run", "--run", "run3", "--shopped", "flipkart"])
    closed = json.loads(capsys.readouterr().out)
    assert closed["not_seen_this_run"] == ["FLK-001"]

    r4 = _record(isolated, "run4", [_finding()], capsys)
    assert r4[0]["status"] == "Reopened"
    row = db.connect().execute("SELECT * FROM issues").fetchone()
    assert row["times_seen"] == 3 and row["evidence"] == "Both"


def test_missing_team_goes_unassigned_and_pii_redacted(isolated, capsys):
    r = _record(isolated, "run1", [_finding(signature="no-upi", reason="payment",
                                            problem="UPI missing, see order 402-1234567-1234567")], capsys)
    assert r[0]["team"] == "Unassigned"  # company has no Payments team
    import db
    assert "402-1234567" not in db.connect().execute("SELECT problem FROM issues").fetchone()["problem"]


def test_bad_reason_rejected(isolated, capsys):
    with pytest.raises(ValueError):
        _record(isolated, "run1", [_finding(reason="vibes")], capsys)


def test_reviews_are_redacted_and_deduped(isolated, capsys):
    import db
    p = isolated / "rev.json"
    p.write_text(json.dumps([
        {"date": "2026-12-01", "rating": 2, "text": "Call 9876543210, COD missing", "themes": ["cod-unavailable"],
         "author": "Real Person"},
        {"date": "2026-12-02", "rating": 5, "text": "Great", "themes": []},
    ]))
    db.main(["add-reviews", "--platform", "flipkart", "--file", str(p)])
    db.main(["add-reviews", "--platform", "flipkart", "--file", str(p)])
    capsys.readouterr()
    rows = db.connect().execute("SELECT text FROM reviews").fetchall()
    assert len(rows) == 2
    assert all("9876543210" not in r["text"] and "Real Person" not in r["text"] for r in rows)
    assert db.review_share(db.connect(), "flipkart", ["cod-unavailable"]) == 0.5


# ---------- steplog metrics ----------

def test_steplog_metrics(isolated, capsys):
    import steplog
    shot = isolated / "s.png"
    shot.write_bytes(b"x")
    run = "r1"
    for prod, price2, clicks, load in (("own", 648, 9, 4200), ("rival1", 549, 6, 1800)):
        steplog.main(["add", "--run", run, "--platform", "flipkart", "--product", prod, "--step", "product_page",
                      "--price", "599" if prod == "own" else "549", "--clicks", "3", "--load-ms", "2000",
                      "--screenshot", str(shot)])
        steplog.main(["add", "--run", run, "--platform", "flipkart", "--product", prod, "--step", "checkout",
                      "--price", str(price2), "--clicks", str(clicks), "--load-ms", str(load),
                      "--screenshot", str(shot)])
        steplog.main(["stop", "--run", run, "--platform", "flipkart", "--product", prod, "--at", "login"])
    capsys.readouterr()
    m = steplog.metrics(run)["flipkart"]
    assert m["own"]["price_change"] == 49 and m["own"]["slow_steps"] == ["checkout"]
    assert m["_vs_rivals"]["rivals_with_fewer_clicks"] == 1
    assert m["_vs_rivals"]["rivals_with_smaller_price_jump"] == 1


def test_steplog_requires_screenshot(isolated):
    import steplog
    with pytest.raises(SystemExit):
        steplog.main(["add", "--run", "r", "--platform", "x", "--product", "own", "--step", "search",
                      "--screenshot", str(isolated / "missing.png")])


# ---------- sheets (local) + slack lines ----------

def test_local_sheets_and_slack_lines(isolated, capsys):
    import sheets
    import slack
    _record(isolated, "run1", [
        _finding(),
        _finding(signature="checkout-500", reason="tech_backend", stage="checkout", severity="blocks",
                 problem="Checkout page fails to load", critical_kind="page_wont_load", platform="amazon"),
        _finding(signature="no-upi", reason="payment", problem="UPI missing"),
    ], capsys)
    res = sheets.sync_local("run1")
    assert set(res["files"]) == {"__master__", "Engineering", "Operations / Logistics", "Growth / Marketing"}
    from openpyxl import load_workbook
    master = load_workbook(res["files"]["__master__"])["Findings"]
    assert master.max_row == 4  # header + 3 (incl. Unassigned)
    assert master["A2"].value == "AMZ-001" and master["A2"].fill.fgColor.rgb.endswith("F4CCCC")
    eng = load_workbook(res["files"]["Engineering"])["Findings"]
    assert eng.max_row == 2  # only its own finding

    lines = slack.build_lines("run1")
    assert "Growth / Marketing" not in lines  # no new findings for them
    assert lines["Engineering"].startswith("🔴 *Engineering:* 1 critical drop-off found on Amazon.in")
    assert "1 unassigned" in lines["__owner__"]
    assert "Payments" not in lines


# ---------- improvements after the first live run ----------

def test_platform_wide_is_lowered_and_never_red():
    from impact import score
    base = {"review_share": 0.25, "seen_live": True, "severity": "blocks", "stage": "checkout", "rival_gap": 3}
    assert score(base)["level"] == "High"
    pw = score(base | {"platform_wide": True})
    assert pw["level"] == "Medium" and pw["platform_wide"]
    assert not score({"severity": "blocks", "stage": "checkout", "critical_kind": "page_wont_load",
                      "platform_wide": True})["critical"]


def test_headline_and_scope_flow_to_sheets_and_slack(isolated, capsys):
    import sheets
    import slack
    r = _record(isolated, "run1", [
        _finding(headline="COD missing for Indore; 2 rivals offer it"),
        _finding(signature="pin-map-error", reason="ui_ux", platform_wide=True, rival_gap=0,
                 problem="Pin map fails for everyone " * 10),
    ], capsys)
    assert [x["scope"] for x in r] == ["Our listing", "Platform-wide"]
    import db
    rows = {x["issue_id"]: dict(x) for x in db.connect().execute("SELECT * FROM issues")}
    assert rows["FLK-002"]["headline"].endswith("…") and len(rows["FLK-002"]["headline"]) <= 90
    res = sheets.sync_local("run1")
    from openpyxl import load_workbook
    ws = load_workbook(res["files"]["__master__"])["Findings"]
    header = [c.value for c in ws[1]]
    assert "Headline" in header and "Scope" in header
    lines = slack.build_lines("run1")
    assert "COD missing for Indore; 2 rivals offer it" in lines["Operations / Logistics"]


def test_cross_platform_price_gap(isolated, capsys):
    import crossplatform
    import db
    import steplog
    for plat, price in (("brand_site", 29990), ("flipkart", 22990)):
        steplog.main(["add", "--run", "r1", "--platform", plat, "--product", "own", "--step", "product_page",
                      "--price", str(price)])
    capsys.readouterr()
    res = crossplatform.check("r1")
    capsys.readouterr()
    assert res["gap_pct"] == 30.4 and res["finding"].startswith("Same SKU is 30% dearer on Brand website")
    row = db.connect().execute("SELECT * FROM issues").fetchone()
    assert row["issue_id"] == "ALL-001" and row["team"] == "Unassigned"  # test setup has no Pricing team
    # next run: prices aligned → no finding, and the old one becomes "Not seen this run"
    for plat in ("brand_site", "flipkart"):
        steplog.main(["add", "--run", "r2", "--platform", plat, "--product", "own", "--step", "product_page",
                      "--price", "22990"])
    assert crossplatform.check("r2")["finding"] is None
    db.main(["close-run", "--run", "r2", "--shopped", "brand_site,flipkart"])
    capsys.readouterr()
    assert db.connect().execute("SELECT status FROM issues").fetchone()["status"] == "Not seen this run"


def test_old_database_is_migrated(isolated):
    import sqlite3
    import common
    import db
    con = sqlite3.connect(common.DB_FILE)
    con.execute("CREATE TABLE issues (issue_id TEXT PRIMARY KEY, signature TEXT UNIQUE)")
    con.commit()
    con.close()
    cols = {r["name"] for r in db.connect().execute("PRAGMA table_info(issues)")}
    assert {"headline", "scope"} <= cols


# ---------- feedback learning + owner approval ----------

def test_parse_verdict():
    import db
    assert db.parse_verdict("Not a problem: Flipkart-wide flow") == ("not_a_problem", "Flipkart-wide flow")
    assert db.parse_verdict("won't fix - by design") == ("wont_fix", "by design")
    assert db.parse_verdict("Fixed") == ("fixed", "")
    assert db.parse_verdict("looks odd")[0] is None


def test_feedback_cycle_dismiss_fix_and_regression(isolated, capsys):
    import db
    import feedback
    import slack
    _record(isolated, "run1", [_finding(), _finding(signature="no-upi", reason="payment")], capsys)
    # team feedback
    res = feedback.apply_rows([{"issue_id": "FLK-001", "feedback": "Fixed", "by": "Ops"},
                               {"issue_id": "FLK-002", "feedback": "Not a problem: UPI shows after login",
                                "by": "owner"}])
    assert [r["status"] for r in res] == ["Marked fixed", "Dismissed"]
    lessons = db.connect().execute("SELECT * FROM lessons").fetchall()
    assert len(lessons) == 1 and lessons[0]["note"] == "UPI shows after login"
    # same feedback again changes nothing
    assert feedback.apply_rows([{"issue_id": "FLK-001", "feedback": "Fixed"}])[0]["unchanged"]

    # run 2: the dismissed one is found again -> stays Dismissed, no alert; the fixed one is gone -> confirmed
    r2 = _record(isolated, "run2", [_finding(signature="no-upi", reason="payment")], capsys)
    assert r2[0]["status"] == "Dismissed"
    db.main(["close-run", "--run", "run2", "--shopped", "flipkart"])
    out = json.loads(capsys.readouterr().out)
    assert out["fix_confirmed"] == ["FLK-001"] and out["not_seen_this_run"] == []
    assert "Unassigned" not in slack.build_lines("run2")

    # run 3: the "fixed" one is back -> regression alert to its team
    r3 = _record(isolated, "run3", [_finding()], capsys)
    assert r3[0]["status"] == "Back after fix"
    lines = slack.build_lines("run3")
    assert "marked fixed is back" in lines["Operations / Logistics"]


def test_team_sheets_hide_dismissed_and_show_feedback(isolated, capsys):
    import feedback
    import sheets
    _record(isolated, "run1", [_finding(), _finding(signature="late", reason="delivery", problem="Slow delivery")],
            capsys)
    feedback.apply_rows([{"issue_id": "FLK-002", "feedback": "Not a problem: festival week"},
                         {"issue_id": "FLK-001", "feedback": "Won't fix: COD costs too much here"}])
    res = sheets.sync_local("run1")
    from openpyxl import load_workbook
    ops = load_workbook(res["files"]["Operations / Logistics"])["Findings"]
    rows = [[c.value for c in r] for r in ops.iter_rows(min_row=2)]
    assert [r[0] for r in rows] == ["FLK-001"]  # dismissed one hidden from the team
    assert rows[0][-1] == "Won't fix: COD costs too much here" and rows[0][-2] == "Won't fix"
    master = load_workbook(res["files"]["__master__"])["Findings"]
    assert master.max_row == 3  # owner still sees both


def test_feedback_collected_from_sheet(isolated, capsys):
    import feedback
    import sheets
    _record(isolated, "run1", [_finding()], capsys)
    res = sheets.sync_local("run1")
    from openpyxl import load_workbook
    path = res["files"]["Operations / Logistics"]
    wb = load_workbook(path)
    ws = wb["Findings"]
    ws.cell(row=2, column=len(sheets.FINDINGS_COLS)).value = "Fixed - enabled COD for 452001"
    wb.save(path)
    got = feedback.apply_rows(feedback.read_xlsx_dir(Path(path).parent))
    assert got == [{"issue_id": "FLK-001", "verdict": "fixed", "status": "Marked fixed"}]


def test_outbox_needs_owner_approval(isolated, capsys):
    import outbox
    with open(isolated / "setup.yaml", "a") as f:
        f.write("delivery: {approval: required}\n")
    _record(isolated, "run1", [_finding(), _finding(signature="checkout-500", reason="tech_backend",
                                                    stage="checkout", problem="Checkout fails")], capsys)
    drafts = {d["target"]: d["status"] for d in outbox.draft("run1")}
    assert drafts == {"Operations / Logistics": "pending", "Engineering": "pending", "__owner__": "approved"}
    outbox.decide("run1", ["Engineering"], "approved")
    outbox.decide("run1", ["Operations / Logistics"], "held")
    approved = [r["target"] for r in outbox.listing("run1", "approved")]
    assert approved == ["Engineering", "__owner__"]
    assert outbox.decide("run1", ["Payments"], "approved") == [{"target": "Payments", "error": "no draft"}]
    sent = outbox.send_keys("run1", dry_run=True)
    assert {s["target"] for s in sent} == {"Engineering", "__owner__"}  # held team never goes out


def test_messages_are_auto_approved_by_default(isolated, capsys):
    import outbox
    _record(isolated, "run1", [_finding()], capsys)
    assert {d["status"] for d in outbox.draft("run1")} == {"approved"}
