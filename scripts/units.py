"""Price-per-unit maths for SKU-level rival matching.

Usage:
    python3 scripts/units.py 599 "30 ml"        -> {"per_unit": 19.97, "unit": "ml", ...}
    python3 scripts/units.py 349 "pack of 2 x 50 g"
"""
from __future__ import annotations

import json
import re
import sys

# Normalise everything to a base unit.
_UNITS = {
    "ml": ("ml", 1.0), "millilitre": ("ml", 1.0), "milliliter": ("ml", 1.0),
    "l": ("ml", 1000.0), "ltr": ("ml", 1000.0), "litre": ("ml", 1000.0), "liter": ("ml", 1000.0),
    "g": ("g", 1.0), "gm": ("g", 1.0), "gms": ("g", 1.0), "gram": ("g", 1.0), "grams": ("g", 1.0),
    "kg": ("g", 1000.0),
    "pcs": ("count", 1.0), "pc": ("count", 1.0), "pieces": ("count", 1.0), "count": ("count", 1.0),
    "tablets": ("count", 1.0), "tabs": ("count", 1.0), "capsules": ("count", 1.0), "caps": ("count", 1.0),
    "sachets": ("count", 1.0), "units": ("count", 1.0), "unit": ("count", 1.0), "n": ("count", 1.0),
    "piece": ("count", 1.0), "pair": ("count", 1.0), "pairs": ("count", 1.0), "nos": ("count", 1.0),
}

_QTY = re.compile(r"(\d+(?:\.\d+)?)\s*(" + "|".join(sorted(_UNITS, key=len, reverse=True)) + r")\b", re.IGNORECASE)
_MULT = re.compile(r"(?:pack\s+of\s+(\d+))|(?:(\d+)\s*[x×]\s*(?=\d))", re.IGNORECASE)


def parse_size(size: str) -> tuple[float, str]:
    """Return (total_quantity_in_base_unit, base_unit). Raises ValueError if it can't parse."""
    m = _QTY.search(size)
    if not m:
        raise ValueError(f"Can't read a size from {size!r}")
    qty = float(m.group(1))
    base, factor = _UNITS[m.group(2).lower()]
    mult = 1
    mm = _MULT.search(size)
    if mm:
        mult = int(mm.group(1) or mm.group(2))
    return qty * factor * mult, base


def price_per_unit(price: float, size: str) -> dict:
    total, base = parse_size(size)
    per = price / total
    # Show per 10 ml / 10 g for small packs, per 100 for big ones, per 1 for counts.
    if base == "count":
        display_per, label = per, f"₹{per:.2f} per piece"
    elif total <= 200:
        display_per, label = per * 10, f"₹{per * 10:.2f} per 10 {base}"
    else:
        display_per, label = per * 100, f"₹{per * 100:.2f} per 100 {base}"
    return {"price": price, "size": size, "total": total, "unit": base,
            "per_unit": round(per, 4), "display": label, "display_value": round(display_per, 2)}


def compare(own: dict, rival: dict) -> float:
    """% difference of own price-per-unit vs rival (positive = own is more expensive)."""
    if own["unit"] != rival["unit"]:
        raise ValueError(f"Different units: {own['unit']} vs {rival['unit']}")
    return round((own["per_unit"] - rival["per_unit"]) / rival["per_unit"] * 100, 1)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    print(json.dumps(price_per_unit(float(sys.argv[1]), sys.argv[2]), ensure_ascii=False))
