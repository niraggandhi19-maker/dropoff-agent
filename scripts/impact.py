"""Impact level (High / Medium / Low) from four factors. No money estimates.

Factors (from the spec):
  reach     - share of reviews mentioning it (0..1) + whether the persona hit it live
  severity  - blocks | pushes | annoys
  stage     - where in the journey it happens (later = heavier)
  rival_gap - how many of the 3 rivals handle it better (0..3)

Critical (red) is a separate, strict flag. Only these kinds qualify:
  out_of_stock, unlisted, page_wont_load, wrong_price, purchase_blocked
Critical always means High.

Platform-wide problems (all 3 rivals hit the same thing, so it's the platform's flow, not our listing)
drop one level (High→Medium→Low) and are never critical: the brand can only escalate them.

Usage:
  python3 scripts/impact.py '{"review_share":0.12,"seen_live":true,"severity":"blocks","stage":"checkout","rival_gap":2}'
"""
from __future__ import annotations

import json
import sys

SEVERITY = {"blocks": 3, "pushes": 2, "annoys": 1}
STAGE = {
    "search": 1, "listing": 1, "product_page": 1, "reviews": 1,
    "pin_code": 2, "offers": 2, "variant": 2, "add_to_cart": 2, "cart": 2,
    "checkout": 3, "login": 3, "address": 3, "payment": 3,
    "post_purchase": 1,  # reviews-only problems (quality, packaging, refunds)
}
CRITICAL_KINDS = {"out_of_stock", "unlisted", "page_wont_load", "wrong_price", "purchase_blocked"}

WEIGHTS = {"severity": 0.35, "reach": 0.25, "stage": 0.20, "rival_gap": 0.20}
HIGH, MEDIUM = 2.2, 1.4


def reach_score(review_share: float, seen_live: bool) -> int:
    s = 3 if review_share >= 0.20 else 2 if review_share >= 0.10 else 1 if review_share > 0 else 0
    if seen_live:
        s = min(3, s + 1) if s else 2  # the persona hitting it live counts as real reach
    return s


def score(f: dict) -> dict:
    sev = f.get("severity")
    if sev not in SEVERITY:
        raise ValueError(f"severity must be one of {list(SEVERITY)}, got {sev!r}")
    stage = f.get("stage")
    if stage not in STAGE:
        raise ValueError(f"stage must be one of {list(STAGE)}, got {stage!r}")
    gap = int(f.get("rival_gap", 0))
    if not 0 <= gap <= 3:
        raise ValueError("rival_gap must be 0..3")
    share = float(f.get("review_share", 0) or 0)
    if not 0 <= share <= 1:
        raise ValueError("review_share must be 0..1")

    parts = {
        "severity": SEVERITY[sev],
        "reach": reach_score(share, bool(f.get("seen_live"))),
        "stage": STAGE[stage],
        "rival_gap": gap,
    }
    total = round(sum(parts[k] * WEIGHTS[k] for k in WEIGHTS), 2)
    kind = f.get("critical_kind")
    critical = kind in CRITICAL_KINDS
    if kind and not critical:
        raise ValueError(f"critical_kind must be one of {sorted(CRITICAL_KINDS)} or empty")
    level = "High" if critical or total >= HIGH else "Medium" if total >= MEDIUM else "Low"
    platform_wide = bool(f.get("platform_wide"))
    if platform_wide:
        critical = False
        level = {"High": "Medium", "Medium": "Low", "Low": "Low"}[level]
        total = round(total - 0.8, 2)
    return {"level": level, "score": total, "critical": critical, "parts": parts, "platform_wide": platform_wide}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    print(json.dumps(score(json.loads(sys.argv[1]))))
