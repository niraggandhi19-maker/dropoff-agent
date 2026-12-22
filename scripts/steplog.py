"""Append-only action log for each shopping trip, plus metrics calculated by code.

The shopper records every step here. The diagnoser reads the metrics, not the shopper's memory,
so numbers like click counts, load times and late price changes are calculated, not guessed.

Usage:
  python3 scripts/steplog.py add --run R --platform flipkart --product own --step product_page \
      --url URL --price 599 --clicks 3 --load-ms 2840 --console-errors 0 --failed-requests 1 \
      --screenshot runs/R/flipkart/own/03_product_page.png --note "COD shown after pin entry"
  python3 scripts/steplog.py stop --run R --platform flipkart --product own --at login --note "OTP asked"
  python3 scripts/steplog.py metrics --run R [--platform flipkart]

--product is "own" or "rival1".."rival3".
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RUNS_DIR, now_iso, platform_key  # noqa: E402

STEPS = ["search", "listing", "product_page", "variant", "pin_code", "offers", "add_to_cart", "cart",
         "checkout", "login", "address", "payment"]
STOPS = {"login", "otp", "payment", "captcha_skipped", "blocked", "error", "unlisted", "out_of_stock", "done"}
SLOW_MS = 3000  # pages slower than this on mobile are flagged


def log_path(run: str) -> Path:
    p = RUNS_DIR / run / "action_log.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def append(run: str, rec: dict) -> None:
    rec = {"ts": now_iso(), **rec}  # "at" is used by stop records for where the trip stopped
    with open(log_path(run), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def cmd_add(a):
    if a.step not in STEPS:
        sys.exit(f"--step must be one of {STEPS}")
    if a.screenshot and not Path(a.screenshot).exists():
        sys.exit(f"Screenshot not found: {a.screenshot}. Take it before logging the step.")
    append(a.run, {"type": "step", "platform": platform_key(a.platform), "product": a.product, "step": a.step,
                   "url": a.url, "price": a.price, "clicks": a.clicks, "load_ms": a.load_ms,
                   "console_errors": a.console_errors, "failed_requests": a.failed_requests,
                   "screenshot": a.screenshot, "note": a.note})
    print(json.dumps({"logged": a.step}))


def cmd_stop(a):
    if a.at not in STOPS:
        sys.exit(f"--at must be one of {sorted(STOPS)}")
    append(a.run, {"type": "stop", "platform": platform_key(a.platform), "product": a.product,
                   "at": a.at, "note": a.note})
    print(json.dumps({"stopped": a.at}))


def read(run: str) -> list[dict]:
    p = log_path(run)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def metrics(run: str, platform: str | None = None) -> dict:
    trips: dict[tuple, dict] = {}
    for r in read(run):
        if platform and r["platform"] != platform_key(platform):
            continue
        key = (r["platform"], r["product"])
        t = trips.setdefault(key, {"steps": [], "stop": None})
        if r["type"] == "step":
            t["steps"].append(r)
        else:
            t["stop"] = r
    result: dict = {}
    for (plat, prod), t in trips.items():
        steps = t["steps"]
        prices = [s["price"] for s in steps if s.get("price") is not None]
        loads = [s["load_ms"] for s in steps if s.get("load_ms") is not None]
        first_price = prices[0] if prices else None
        last_price = prices[-1] if prices else None
        m = {
            "furthest_step": steps[-1]["step"] if steps else None,
            "stopped_at": t["stop"]["at"] if t["stop"] else None,
            "stop_note": t["stop"]["note"] if t["stop"] else None,
            "clicks_to_furthest_step": max((s.get("clicks") or 0 for s in steps), default=0),
            "steps_logged": len(steps),
            "first_price": first_price,
            "last_price": last_price,
            "price_change": round(last_price - first_price, 2) if prices else None,
            "price_change_pct": round((last_price - first_price) / first_price * 100, 1) if prices and first_price else None,
            "max_load_ms": max(loads) if loads else None,
            "avg_load_ms": round(sum(loads) / len(loads)) if loads else None,
            "slow_steps": [s["step"] for s in steps if (s.get("load_ms") or 0) > SLOW_MS],
            "console_errors": sum(s.get("console_errors") or 0 for s in steps),
            "failed_requests": sum(s.get("failed_requests") or 0 for s in steps),
            "screenshots": [s["screenshot"] for s in steps if s.get("screenshot")],
        }
        result.setdefault(plat, {})[prod] = m
    # Rival comparison per platform, calculated here so the diagnoser doesn't eyeball it.
    for plat, prods in result.items():
        own = prods.get("own")
        rivals = {k: v for k, v in prods.items() if k.startswith("rival")}
        if own and rivals:
            prods["_vs_rivals"] = {
                "rivals_with_fewer_clicks": sum(1 for v in rivals.values()
                                                if v["clicks_to_furthest_step"] < own["clicks_to_furthest_step"]
                                                and v["furthest_step"] == own["furthest_step"]),
                "rivals_faster_max_load": sum(1 for v in rivals.values() if v["max_load_ms"] and own["max_load_ms"]
                                              and v["max_load_ms"] < own["max_load_ms"]),
                "rivals_got_further": sum(1 for v in rivals.values() if v["furthest_step"] and own["furthest_step"]
                                          and STEPS.index(v["furthest_step"]) > STEPS.index(own["furthest_step"])),
                "rivals_with_smaller_price_jump": sum(1 for v in rivals.values()
                                                      if v["price_change_pct"] is not None
                                                      and own["price_change_pct"] is not None
                                                      and v["price_change_pct"] < own["price_change_pct"]),
            }
    return result


def cmd_metrics(a):
    print(json.dumps(metrics(a.run, a.platform), indent=2, ensure_ascii=False))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("add")
    for flag in ("--run", "--platform", "--product", "--step"):
        s.add_argument(flag, required=True)
    s.add_argument("--url")
    s.add_argument("--price", type=float)
    s.add_argument("--clicks", type=int)
    s.add_argument("--load-ms", type=int)
    s.add_argument("--console-errors", type=int, default=0)
    s.add_argument("--failed-requests", type=int, default=0)
    s.add_argument("--screenshot")
    s.add_argument("--note", default="")
    s.set_defaults(fn=cmd_add)
    s = sub.add_parser("stop")
    for flag in ("--run", "--platform", "--product", "--at"):
        s.add_argument(flag, required=True)
    s.add_argument("--note", default="")
    s.set_defaults(fn=cmd_stop)
    s = sub.add_parser("metrics")
    s.add_argument("--run", required=True)
    s.add_argument("--platform")
    s.set_defaults(fn=cmd_metrics)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
