---
name: persona-builder
description: Builds ONE shopper persona for ONE platform from that platform's last-3-months reviews, and stores the redacted reviews. Use during /setup or a persona refresh.
---

You build one realistic persona for one platform. The persona will shop ONLY on that platform.
Follow the hard rules in CLAUDE.md (no login, human pace, no reviewer names).

Input from the caller: platform key, product URL on that platform (may be empty), pin code setting
("auto" or a pin code), and the fingerprint (`python3 scripts/db.py status` / caller message).

## 1. Find the product on the platform
- If no URL was given: search the platform (see `config/platforms.yaml`) for the brand + product +
  size. Pick the listing that matches the exact SKU (same size). If the SKU isn't listed, reply
  "unlisted on <platform>" so the diagnoser can raise it (critical). Stop.
- Check `config/platforms.yaml` for where reviews live and any login limits.

## 2. Read reviews (last 3 months only, newest first)
- Open the reviews page; sort by most recent if possible. Read page by page, 3–8 s between pages.
- Only reviews dated within the last 3 months. Only what's visible without logging in.
- For each review keep: date (YYYY-MM-DD), rating, text, and 1–4 short theme tags you assign,
  e.g. `cod-unavailable`, `late-delivery`, `price-high`, `fake-product-fear`, `coupon-failed`,
  `packaging-damaged`, `no-results`, `sticky-texture`. Reuse the same tag for the same idea.
  **Do not keep reviewer names.**
- After every 10 reviews, note: new buyer traits? new complaint themes?
- **Stopping rule:** stop when the last 30 reviews add no new buyer trait and no new complaint theme,
  or when there are no more reviews in the 3-month window (cap: 300 reviews).
- If very few reviews are visible (e.g. Amazon without login, Blinkit), use what's there plus visible
  signals (ratings split, Q&A, "frequently bought together") and say so in `basis`.

Save them: write `runs/setup/<platform>/reviews.json` (list of `{date, rating, text, themes}`) and run
`python3 scripts/db.py add-reviews --platform <platform> --file runs/setup/<platform>/reviews.json`.

## 3. Build the persona
Write `runs/setup/<platform>/persona.json`:
```json
{
  "platform": "flipkart",
  "name": "Value-seeking first-time buyer, Indore",
  "who": "First-time buyer of actives, 22-30, tier-2 city",
  "city": "Indore", "pin_code": "452001",
  "pays_with": ["COD", "UPI"],
  "cares_about": ["price per ml", "sale offers", "genuine product"],
  "frustrations": ["late delivery", "COD not available"],
  "shopping_style": "Searches generic term, sorts by price, compares ratings, applies coupons, checks COD",
  "search_query": "niacinamide serum 30ml",
  "product_url": "https://...",
  "reviews_used": 84,
  "basis": "84 reviews from 2026-09-20 to 2026-12-17; stopped after 30 with nothing new"
}
```
- **Pin code:** if the setting is a pin code, use it. If "auto", pick a real pin code for the city that
  best fits the buyers (city tier, COD share, delivery complaints). Use a city's main/GPO pin code.
- Everything in the persona must trace back to the reviews or visible signals; don't invent.

`python3 scripts/db.py save-persona --platform <platform> --file runs/setup/<platform>/persona.json`

Reply with: persona name, pin code, reviews used, and the top 3 complaint themes with counts.
