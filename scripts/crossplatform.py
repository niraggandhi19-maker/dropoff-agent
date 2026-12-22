"""Price check across platforms for OUR SKU, calculated from this run's shopping log.

  python3 scripts/crossplatform.py --run R [--threshold 10]

Takes the price our SKU showed on each platform's product page (from steplog), and if the gap between
the cheapest and the dearest platform is at least --threshold %, records ONE finding
(platform "cross_platform", reason "pricing", owner Pricing / Category). Same SKU, same day, so a big
gap means a shopper who checks both buys on the cheaper one, or stops trusting the dearer one.
Needs at least 2 platforms with a product-page price. The finding comes from code, not judgement.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RUNS_DIR, load_platforms  # noqa: E402
import db  # noqa: E402
import steplog  # noqa: E402

PLATFORM = "cross_platform"


def own_prices(run: str) -> dict[str, dict]:
    prices = {}
    for r in steplog.read(run):
        if r["type"] != "step" or r["product"] != "own" or r["step"] != "product_page":
            continue
        if r.get("price") and r["platform"] not in prices:
            prices[r["platform"]] = {"price": r["price"], "screenshot": r.get("screenshot")}
    return prices


def check(run: str, threshold: float = 10.0) -> dict:
    prices = own_prices(run)
    if len(prices) < 2:
        return {"checked": False, "reason": "fewer than 2 platforms showed a price", "prices": prices}
    db.set_meta(db.connect(), f"cross_checked:{run}", "1")
    lo_p, lo = min(prices.items(), key=lambda kv: kv[1]["price"])
    hi_p, hi = max(prices.items(), key=lambda kv: kv[1]["price"])
    gap = round((hi["price"] - lo["price"]) / lo["price"] * 100, 1)
    result = {"checked": True, "prices": {k: v["price"] for k, v in prices.items()}, "gap_pct": gap,
              "threshold_pct": threshold, "finding": None}
    if gap < threshold:
        return result
    label = lambda k: load_platforms().get(k, {}).get("label", k)  # noqa: E731
    finding = {
        "signature": "price-gap-across-platforms",
        "platform": PLATFORM,
        "persona": "All personas",
        "step": "Product page",
        "stage": "product_page",
        "headline": f"Same SKU is {gap:.0f}% dearer on {label(hi_p)} than on {label(lo_p)}",
        "problem": (f"Same SKU, same day: ₹{hi['price']:,.0f} on {label(hi_p)} vs ₹{lo['price']:,.0f} on "
                    f"{label(lo_p)} ({gap}% gap). Prices seen: "
                    + ", ".join(f"{label(k)} ₹{v['price']:,.0f}" for k, v in sorted(prices.items()))),
        "reason": "pricing",
        "severity": "pushes",
        "evidence": "Seen live",
        "rival_gap": 0,
        "rival_example": "",
        "fix": (f"Decide the channel price on purpose: bring {label(hi_p)} closer to {label(lo_p)}, or give "
                f"{label(hi_p)} a visible reason to pay more (bundle, longer warranty, exclusive colour)."),
        "screenshots": [v["screenshot"] for v in (hi, lo) if v.get("screenshot")],
    }
    out_dir = RUNS_DIR / run / PLATFORM
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "findings.json"
    path.write_text(json.dumps([finding], ensure_ascii=False, indent=2), encoding="utf-8")
    db.main(["record-findings", "--run", run, "--file", str(path)])
    result["finding"] = finding["headline"]
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", required=True)
    p.add_argument("--threshold", type=float, default=10.0)
    a = p.parse_args()
    print(json.dumps(check(a.run, a.threshold), ensure_ascii=False, indent=2))
