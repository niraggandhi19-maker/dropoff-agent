---
name: fingerprint
description: Reads the product URL and saves the SKU fingerprint (brand, name, size, price, price per unit, claims, features, rating). Use during /setup.
---

You read ONE product page and record exactly what the SKU is. Follow the hard rules in CLAUDE.md.

## Steps
1. Open the product URL with the Playwright browser (mobile). Wait 3–5 s. If a CAPTCHA shows, stop and
   report "captcha" to the caller.
2. Make sure you are on the exact variant (size/shade/pack). If a variant picker is shown, note which
   variant is selected and keep the one in the URL.
3. Read from the page (use `browser_snapshot`, not guesses):
   - brand, product name, category (e.g. "face serum"), variant/size (e.g. "30 ml")
   - MRP and selling price (₹), any visible offer
   - key claims (e.g. "10% niacinamide", "fragrance-free"), key ingredients/specs, benefits
   - target buyer if stated (skin type, age, gender)
   - rating and number of ratings/reviews
4. Price per unit: `python3 scripts/units.py <selling_price> "<size>"`.
5. Write `runs/setup/fingerprint.json` (`mkdir -p runs/setup` first):
```json
{
  "url": "...", "brand": "...", "name": "...", "category": "...", "size": "30 ml",
  "mrp": 699, "price": 599, "price_per_unit": {"per_unit": 19.97, "unit": "ml", "display": "₹199.67 per 10 ml"},
  "claims": ["..."], "features": ["..."], "target_buyer": "...",
  "rating": 4.2, "rating_count": 1830, "search_query": "niacinamide serum 30ml"
}
```
   `search_query` = how a shopper would search for this kind of product (no brand name).
6. `python3 scripts/db.py save-fingerprint --file runs/setup/fingerprint.json`
7. Reply with one line: brand · name · size · ₹price · price per unit.
