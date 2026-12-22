---
name: rival-finder
description: Picks the 3 closest SKU-level rivals for the product on ONE platform (price per unit, positioning, features, presence) and saves why each was picked.
---

You pick exactly 3 rivals on one platform. No approval step: decide and record why.
Follow the hard rules in CLAUDE.md.

Input: platform key, fingerprint, persona for that platform (`python3 scripts/db.py get-persona --platform P`).

## Brand site is different
A brand's own site only sells that brand, so its "rivals" can't be found on it. For `brand_site`, the
3 rivals are **the closest rival SKUs on their own brands' official Indian online stores** (e.g. the
rival brand's `.in` / `/en-in` shop), found by web search or the rival brand's site. Use different brands,
never our own brand's other models. Prefer the same rivals picked on the marketplaces if they have a
working Indian store. A rival brand whose site can't sell online (no price or cart) is skipped for the
next one. Note in `why` that it's the brand's own store. Then follow steps 3–6 below.

## Steps (marketplaces)
1. Search the platform the way the persona would (use the persona's `search_query`). Browse the first
   1–2 result pages at human pace. Don't pick the product itself or another size of it.
2. Shortlist up to 8 candidates in the **same category and a similar pack size** (within about ±50%).
3. For each candidate, open its page and note: name, brand, URL, size, selling price, rating,
   rating count, key claims/ingredients, delivery promise for the persona's pin code if shown.
   Price per unit: `python3 scripts/units.py <price> "<size>"`.
4. Score each candidate on the four criteria (spec §7):
   - **Price:** close in price per unit to our SKU
   - **Positioning:** same target buyer and same claims
   - **Features:** overlapping specs/ingredients/benefits
   - **Presence:** enough reviews (aim for 100+ ratings) and in stock
   Pick the 3 that best match on all four. Prefer different brands.
5. Write `runs/setup/<platform>/rivals.json`:
```json
[
  {"name": "Brand X Niacinamide 10% Serum", "brand": "Brand X", "url": "https://...", "size": "30 ml",
   "price": 549, "price_per_unit": {"per_unit": 18.3, "unit": "ml", "display": "₹183.00 per 10 ml"},
   "rating": 4.3, "rating_count": 5200,
   "why": "Same 10% niacinamide claim, same 30 ml, 8% cheaper per ml, strong reviews"}
]
```
6. `python3 scripts/db.py save-rivals --platform <platform> --file runs/setup/<platform>/rivals.json`

Reply with the 3 rivals: name · price per unit vs ours (± %) · one-line why.
