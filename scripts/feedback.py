"""Team feedback → memory. This is how the agent learns from people.

Each sheet has a "Team feedback" column. A team writes, for an Issue ID row:
  Fixed                          → next run checks: gone = "Fix confirmed", back = "Back after fix" (alerted)
  Not a problem: <why>           → "Dismissed": never reported again, and saved as a lesson the diagnoser
                                   reads before judging, so it stops flagging that kind of thing
  Won't fix: <why>               → still counted, never alerted again
  Reset                          → undo

  python3 scripts/feedback.py collect --xlsx-dir runs/<run_id>/sheets   # read feedback typed into local sheets
  python3 scripts/feedback.py collect --latest                          # same, newest run's sheets
  python3 scripts/feedback.py apply   --file F.json                     # [{"issue_id", "feedback", "by"}] (e.g. read
                                                                         #  from Google Sheets by the reporter)
  python3 scripts/feedback.py add     --id FLK-002 --text "Not a problem: Flipkart-wide flow" [--by owner]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import db  # noqa: E402

COLUMN = "Team feedback"


def apply_rows(rows: list[dict]) -> list[dict]:
    con = db.connect()
    results = []
    for r in rows:
        text = (r.get("feedback") or "").strip()
        if not text or not r.get("issue_id"):
            continue
        verdict, note = db.parse_verdict(text)
        if not verdict:
            results.append({"issue_id": r["issue_id"], "ignored": text,
                            "why": "start with Fixed / Not a problem / Won't fix / Reset"})
            continue
        try:
            results.append(db.apply_feedback(con, r["issue_id"], verdict, note, r.get("by", "")))
        except ValueError as e:
            results.append({"issue_id": r["issue_id"], "error": str(e)})
    return results


def read_xlsx_dir(folder: Path) -> list[dict]:
    from openpyxl import load_workbook
    rows = []
    for f in sorted(folder.glob("*.xlsx")):
        team = f.stem
        wb = load_workbook(f, read_only=True)
        for tab in ("Findings", "Repeats"):
            if tab not in wb.sheetnames:
                continue
            it = wb[tab].iter_rows(values_only=True)
            header = list(next(it, []) or [])
            if COLUMN not in header or "Issue ID" not in header:
                continue
            i_id, i_fb = header.index("Issue ID"), header.index(COLUMN)
            for row in it:
                if row and row[i_id] and row[i_fb]:
                    rows.append({"issue_id": row[i_id], "feedback": str(row[i_fb]), "by": team})
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("collect"); g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--xlsx-dir"); g.add_argument("--latest", action="store_true", help="newest runs/*/sheets folder")
    s = sub.add_parser("apply"); s.add_argument("--file", required=True)
    s = sub.add_parser("add"); s.add_argument("--id", required=True); s.add_argument("--text", required=True)
    s.add_argument("--by", default="owner")
    a = p.parse_args(argv)
    if a.cmd == "collect":
        if a.latest:
            from common import RUNS_DIR
            dirs = sorted(d for d in RUNS_DIR.glob("*/sheets") if d.is_dir())
            if not dirs:
                print("[]")
                return
            folder = dirs[-1]
        else:
            folder = Path(a.xlsx_dir)
        res = apply_rows(read_xlsx_dir(folder))
    elif a.cmd == "apply":
        res = apply_rows(json.loads(Path(a.file).read_text(encoding="utf-8")))
    else:
        res = apply_rows([{"issue_id": a.id, "feedback": a.text, "by": a.by}])
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
