"""Google Sheets + Drive output (with a local .xlsx fallback).

  python3 scripts/sheets.py init             # create master + team sheets and Drive folders, share them
  python3 scripts/sheets.py upload --run R   # upload this run's screenshots to each team's folder
  python3 scripts/sheets.py sync   --run R   # rewrite Findings + Repeats tabs in every sheet
  python3 scripts/sheets.py links            # print each sheet's link (used by slack.py)
  python3 scripts/sheets.py link-shots       # point Screenshots columns at Drive folders (meta shot_links)

Access model (spec §11):
  - Master sheet + master folder: owner only. Contains every finding, including "Unassigned".
  - One folder per team, shared with that team's emails as *commenter*. The team's sheet and
    screenshots live inside it, so a team can never open another team's files.

Add --local (or leave Google unconfigured) to write .xlsx files under runs/<run>/sheets/ instead.
Google credentials live outside the project, in ~/.config/dropoff-agent/ (see README).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RUNS_DIR, SECRETS_DIR, load_reasons, load_secrets, load_setup  # noqa: E402
import db  # noqa: E402

MASTER = "__master__"
UNASSIGNED = "Unassigned"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive.file"]

FINDINGS_COLS = ["Issue ID", "Platform", "Persona", "Drop-off step", "Headline", "Problem", "Reason category",
                 "Owner team", "Impact", "Scope", "Evidence label", "Review summary (1 line)", "Rival example", "Suggested fix",
                 "Screenshots", "First seen", "Status", "Team feedback"]
REPEATS_COLS = ["Issue ID", "Headline", "Platform", "Team", "Impact", "First seen", "Last seen", "Times seen",
                "Status", "Team feedback", "Screenshots"]
FEEDBACK_HINT = "Write: Fixed / Not a problem: why / Won't fix: why"
RED = {"red": 0.96, "green": 0.80, "blue": 0.80}
IMPACT_ORDER = {"High": 0, "Medium": 1, "Low": 2}


# ---------- rows ----------

def _issues(team: str | None) -> list[dict]:
    con = db.connect()
    if team in (None, MASTER):
        rows = con.execute("SELECT * FROM issues").fetchall()
    else:
        rows = con.execute("SELECT * FROM issues WHERE team=?", (team,)).fetchall()
    rows = [dict(r) for r in rows]
    if team not in (None, MASTER):
        rows = [r for r in rows if r["status"] != "Dismissed"]  # teams don't see what they dismissed
    fb = {r["issue_id"]: r for r in con.execute(
        "SELECT issue_id, verdict, note FROM feedback f WHERE at = (SELECT MAX(at) FROM feedback WHERE issue_id=f.issue_id)")}
    labels = {"fixed": "Fixed", "not_a_problem": "Not a problem", "wont_fix": "Won't fix", "reset": ""}
    for r in rows:
        f = fb.get(r["issue_id"])
        r["feedback"] = (labels[f["verdict"]] + (f": {f['note']}" if f["note"] else "")) if f else ""
    rows.sort(key=lambda r: (-r["critical"], IMPACT_ORDER.get(r["impact"], 3), -(r["score"] or 0), r["issue_id"]))
    return rows


def _label(reason: str) -> str:
    return load_reasons().get(reason, {}).get("label", reason)


def findings_rows(team):
    rows = []
    for r in _issues(team):
        if r["times_seen"] > 1:
            continue  # repeats move to the Repeats tab
        impact = ("🔴 Critical / " if r["critical"] else "") + r["impact"]
        rows.append(([r["issue_id"], r["platform"], r["persona"], r["step"], r["headline"] or "", r["problem"],
                      _label(r["reason"]), r["team"], impact, r["scope"] or "Our listing", r["evidence"], r["review_summary"], r["rival_example"], r["fix"],
                      r["screenshot_link"] or "", r["first_seen"], r["status"], r["feedback"]], bool(r["critical"])))
    return rows


def repeats_rows(team):
    return [[r["issue_id"], r["headline"] or r["problem"], r["platform"], r["team"], r["impact"], r["first_seen"], r["last_seen"],
             r["times_seen"], r["status"], r["feedback"], r["screenshot_link"] or ""]
            for r in sorted(_issues(team), key=lambda r: -r["times_seen"]) if r["times_seen"] > 1]


def targets() -> list[str]:
    """Master + every team the company has. 'Unassigned' only lives in the master."""
    return [MASTER] + [t["name"] for t in load_setup().get("teams", [])]


def title_for(target: str) -> str:
    product = load_setup().get("product", {}).get("label", "Product")
    return f"Drop-off Agent · {product} · " + ("MASTER (owner only)" if target == MASTER else target)


# ---------- local mode ----------

def local_dir(run: str) -> Path:
    d = RUNS_DIR / run / "sheets"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sync_local(run: str) -> dict:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    red = PatternFill("solid", fgColor="F4CCCC")
    links = {}
    for t in targets():
        wb = Workbook()
        ws = wb.active
        ws.title = "Findings"
        ws.append(FINDINGS_COLS)
        for row, critical in findings_rows(t):
            ws.append(row)
            if critical:
                for c in ws[ws.max_row]:
                    c.fill = red
        rp = wb.create_sheet("Repeats")
        rp.append(REPEATS_COLS)
        for row in repeats_rows(t):
            rp.append(row)
        from openpyxl.comments import Comment
        col = FINDINGS_COLS.index("Screenshots")
        for row in list(ws.iter_rows(min_row=2)):
            url = str(row[col].value or "")
            if url.startswith("http"):
                row[col].value, row[col].hyperlink, row[col].style = "Open screenshots", url, "Hyperlink"
        rcol = REPEATS_COLS.index("Screenshots")
        for row in list(rp.iter_rows(min_row=2)):
            url = str(row[rcol].value or "")
            if url.startswith("http"):
                row[rcol].value, row[rcol].hyperlink, row[rcol].style = "Open screenshots", url, "Hyperlink"
        for sheet in (ws, rp):
            for c in sheet[1]:
                c.font = Font(bold=True)
                if c.value == "Team feedback":
                    c.comment = Comment(FEEDBACK_HINT, "Drop-off Agent")
                    c.fill = PatternFill("solid", fgColor="FFF2CC")
            sheet.freeze_panes = "A2"
        from openpyxl.utils import get_column_letter
        from openpyxl.worksheet.datavalidation import DataValidation
        for sheet, cols in ((ws, FINDINGS_COLS), (rp, REPEATS_COLS)):
            # Dropdown for the team's reply. Typing "Not a problem: why" is still allowed.
            dv = DataValidation(type="list", formula1='"Fixed,Not a problem,Won\'t fix"', allow_blank=True,
                                showErrorMessage=False)
            letter = get_column_letter(cols.index("Team feedback") + 1)
            dv.add(f"{letter}2:{letter}{max(sheet.max_row, 2)}")
            sheet.add_data_validation(dv)
            sheet.column_dimensions[letter].width = 22
        name = "MASTER" if t == MASTER else t.replace("/", "-").replace(" ", "")
        path = local_dir(run) / f"{name}.xlsx"
        wb.save(path)
        links[t] = str(path)
    db.set_meta(db.connect(), "local_links", json.dumps(links))
    return {"mode": "local", "files": links}


# ---------- Google mode ----------

def google_configured() -> bool:
    g = load_secrets().get("google") or {}
    f = g.get("service_account_file") or g.get("oauth_client_file")
    return bool(f) and Path(f).expanduser().exists()


def google_clients():
    import gspread
    from googleapiclient.discovery import build

    g = load_secrets()["google"]
    if g.get("service_account_file"):
        gc = gspread.service_account(filename=str(Path(g["service_account_file"]).expanduser()), scopes=SCOPES)
    else:
        gc = gspread.oauth(scopes=SCOPES,
                           credentials_filename=str(Path(g["oauth_client_file"]).expanduser()),
                           authorized_user_filename=str(Path(g.get("token_file", SECRETS_DIR / "google_token.json"))
                                                        .expanduser()))
    drive = build("drive", "v3", credentials=gc.http_client.auth, cache_discovery=False)
    return gc, drive


def _folder(drive, name, parent=None) -> str:
    body = {"name": name, "mimeType": "application/vnd.google-apps.folder"}
    if parent:
        body["parents"] = [parent]
    return drive.files().create(body=body, fields="id").execute()["id"]


def _share(drive, file_id, email, role):
    drive.permissions().create(fileId=file_id, body={"type": "user", "role": role, "emailAddress": email},
                               sendNotificationEmail=True, fields="id").execute()


def cmd_init(a):
    if a.local or not google_configured():
        print(json.dumps({"mode": "local", "note": "Google not configured; sheets will be written as .xlsx on each sync."}))
        return
    gc, drive = google_clients()
    con = db.connect()
    setup = load_setup()
    owner = setup.get("owner", {}).get("email")
    sa_mode = bool(load_secrets()["google"].get("service_account_file"))
    created = {}
    master_folder = db.get_meta(con, f"folder:{MASTER}") or _folder(drive, title_for(MASTER))
    db.set_meta(con, f"folder:{MASTER}", master_folder)
    if sa_mode and owner:
        _share(drive, master_folder, owner, "writer")  # a service account owns the files; give the owner access
    for t in targets() + [UNASSIGNED]:
        if t == MASTER:
            folder = master_folder
        else:
            folder = db.get_meta(con, f"folder:{t}") or _folder(drive, f"{t} · Drop-off findings", master_folder)
            db.set_meta(con, f"folder:{t}", folder)
        if t == UNASSIGNED:
            continue  # screenshots only; Unassigned findings are shown in the master sheet
        sheet_id = db.get_meta(con, f"sheet:{t}")
        if not sheet_id:
            sh = gc.create(title_for(t), folder_id=folder)
            sh.sheet1.update_title("Findings")
            sh.add_worksheet("Repeats", rows=200, cols=len(REPEATS_COLS))
            sheet_id = sh.id
            db.set_meta(con, f"sheet:{t}", sheet_id)
        created[t] = f"https://docs.google.com/spreadsheets/d/{sheet_id}"
        if t != MASTER:
            team = next(x for x in setup["teams"] if x["name"] == t)
            for email in team.get("emails", []):
                _share(drive, folder, email, "commenter")  # folder share covers the sheet + screenshots
    print(json.dumps({"mode": "google", "sheets": created}, indent=2))


def cmd_upload(a):
    con = db.connect()
    rows = con.execute("SELECT issue_id, team, screenshots FROM issues WHERE last_run=?", (a.run,)).fetchall()
    if a.local or not google_configured():
        for r in rows:
            shots = json.loads(r["screenshots"] or "[]")
            link = str(Path(shots[0]).parent) if shots else ""
            con.execute("UPDATE issues SET screenshot_link=? WHERE issue_id=?", (link, r["issue_id"]))
        con.commit()
        print(json.dumps({"mode": "local", "linked": len(rows)}))
        return
    from googleapiclient.http import MediaFileUpload
    _, drive = google_clients()
    done = 0
    for r in rows:
        shots = [s for s in json.loads(r["screenshots"] or "[]") if Path(s).exists()]
        if not shots:
            continue
        parent = db.get_meta(con, f"folder:{r['team']}") or db.get_meta(con, f"folder:{UNASSIGNED}")
        sub = _folder(drive, f"{r['issue_id']} · run {a.run}", parent)
        for s in shots:
            drive.files().create(body={"name": Path(s).name, "parents": [sub]},
                                 media_body=MediaFileUpload(s, mimetype="image/png"), fields="id").execute()
        con.execute("UPDATE issues SET screenshot_link=? WHERE issue_id=?",
                    (f"https://drive.google.com/drive/folders/{sub}", r["issue_id"]))
        done += 1
    con.commit()
    print(json.dumps({"mode": "google", "uploaded_issues": done}))


def _write_tab(ws, header, rows, red_rows=()):
    ws.clear()
    ws.update([header] + rows, "A1")
    ws.format(f"A1:{chr(64 + len(header))}1", {"textFormat": {"bold": True}})
    ws.freeze(rows=1)
    for i in red_rows:
        ws.format(f"A{i + 2}:{chr(64 + len(header))}{i + 2}", {"backgroundColor": RED})


def cmd_sync(a):
    if a.local or not google_configured():
        print(json.dumps(sync_local(a.run), indent=2))
        return
    gc, _ = google_clients()
    con = db.connect()
    done = {}
    for t in targets():
        sheet_id = db.get_meta(con, f"sheet:{t}")
        if not sheet_id:
            sys.exit(f"No sheet for {t}. Run: python3 scripts/sheets.py init")
        sh = gc.open_by_key(sheet_id)
        f_rows = findings_rows(t)
        fws = sh.worksheet("Findings")
        sh.batch_update({"requests": [{"repeatCell": {  # reset old red highlights first
            "range": {"sheetId": fws.id, "startRowIndex": 1},
            "cell": {"userEnteredFormat": {}}, "fields": "userEnteredFormat.backgroundColor"}}]})
        _write_tab(fws, FINDINGS_COLS, [r for r, _ in f_rows], [i for i, (_, c) in enumerate(f_rows) if c])
        _write_tab(sh.worksheet("Repeats"), REPEATS_COLS, repeats_rows(t))
        done[t] = len(f_rows)
    print(json.dumps({"mode": "google", "findings_rows": done}, indent=2))


def cmd_link_shots(a):
    """Point each issue's Screenshots column at its Drive folder (saved by the reporter as meta shot_links)."""
    con = db.connect()
    shots = json.loads(db.get_meta(con, "shot_links") or "{}")
    for iid, url in shots.items():
        con.execute("UPDATE issues SET screenshot_link=? WHERE issue_id=?", (url, iid))
    con.commit()
    print(json.dumps({"linked": len(shots)}))


def links() -> dict:
    con = db.connect()
    saved = db.get_meta(con, "connector_links")  # Google Sheets made through Claude's Drive connector
    if saved:
        return json.loads(saved)
    if not google_configured():
        return json.loads(db.get_meta(con, "local_links") or "{}")
    return {t: f"https://docs.google.com/spreadsheets/d/{sid}" for t in targets()
            if (sid := db.get_meta(con, f"sheet:{t}"))}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn, needs_run in (("init", cmd_init, False), ("upload", cmd_upload, True), ("sync", cmd_sync, True)):
        s = sub.add_parser(name)
        if needs_run:
            s.add_argument("--run", required=True)
        s.add_argument("--local", action="store_true")
        s.set_defaults(fn=fn)
    s = sub.add_parser("link-shots")
    s.set_defaults(fn=cmd_link_shots)
    s = sub.add_parser("links")
    s.set_defaults(fn=lambda a: print(json.dumps(links(), indent=2)))
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
