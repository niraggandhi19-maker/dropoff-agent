"""Turn the schedule saved at setup into a cron line that runs the agent unattended.

  python3 scripts/schedule.py show       # print the cron line
  python3 scripts/schedule.py install    # add it to your crontab (replaces an older drop-off line)
  python3 scripts/schedule.py remove

Schedules in setup.yaml: daily | twice_weekly | weekly | manual  (time: "HH:MM", 24h, local time)
Scheduled runs use scripts/run_pipeline.py (one Claude Code session per stage, in order), so a
long stage can't be cut off, and a CAPTCHA skips that platform instead of waiting for someone.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, load_setup  # noqa: E402

TAG = "# dropoff-agent"
DAYS = {"daily": "*", "twice_weekly": "1,4", "weekly": "1"}  # Mon & Thu / Monday


def cron_line() -> str | None:
    sch = load_setup().get("schedule", {})
    freq = sch.get("frequency", "manual")
    if freq == "manual":
        return None
    if freq not in DAYS:
        sys.exit(f"Unknown schedule frequency {freq!r}; use one of {list(DAYS) + ['manual']}")
    hh, mm = (sch.get("time") or "10:30").split(":")
    log = ROOT / "runs" / "scheduled.log"
    py = shutil.which("python3") or "python3"
    cmd = (f'cd "{ROOT}" && "{py}" scripts/run_pipeline.py --mcp-config config/mcp-scheduled.json '
           f'< /dev/null >> "{log}" 2>&1')
    return f"{int(mm)} {int(hh)} * * {DAYS[freq]} {cmd} {TAG}"


def current_crontab() -> list[str]:
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return r.stdout.splitlines() if r.returncode == 0 else []


def write_crontab(lines: list[str]) -> None:
    subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    line = cron_line()
    if cmd == "show":
        print(line or "Schedule is 'manual': nothing to install. Run /run whenever you like.")
    elif cmd == "install":
        if not line:
            print("Schedule is 'manual': nothing to install.")
            sys.exit(0)
        if not shutil.which("crontab"):
            sys.exit("crontab not found. Add this line with your OS scheduler instead:\n" + line)
        write_crontab([l for l in current_crontab() if TAG not in l] + [line])
        print("Installed:\n" + line)
    elif cmd == "remove":
        write_crontab([l for l in current_crontab() if TAG not in l])
        print("Removed the drop-off schedule.")
    else:
        print(__doc__)
