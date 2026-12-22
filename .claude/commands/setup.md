---
description: One-time setup. Product, platforms, schedule, teams. Then fingerprint, personas, rivals, sheets.
---

# /setup

Run this once. Its answers are saved in `config/setup.yaml` and never asked again.
If `config/setup.yaml` already exists, show a short summary of it and ask:
"Setup is already done. Do you want to change something, or rebuild personas and rivals?" Then stop
unless the owner wants a change.

> Run every subagent in the foreground (`run_in_background: false`) and wait for it to finish.

## 1. Ask the owner (one message, all questions together)
1. Product URL (one exact SKU, e.g. the 30 ml variant)
2. Platforms to cover, 1–5: brand site, Amazon, Flipkart, Nykaa, Blinkit (or another; give its URL)
   - If the product URL on a platform is known, they can paste it; otherwise you'll find it.
3. Schedule: daily, twice a week, weekly, or manual only, and a time
4. Teams the company actually has, from: Pricing / Category, Growth / Marketing, Product / Design,
   Engineering, Payments, Operations / Logistics, Brand / CX, Content.
   For each: Slack channel and the emails allowed to see that team's sheet.
5. Owner: name, email, Slack handle
6. Pin codes: "auto" (default: picked per persona from reviews) or specific pin codes per platform

Don't ask anything else. Use defaults for anything they skip and tell them which defaults you used.

## 2. Save
Write `config/setup.yaml` in the format of `config/setup.example.yaml`. No secrets in it.
Then `python3 scripts/db.py init`.

## 3. Connections (secrets stay outside the project)
Check whether `~/.config/dropoff-agent/secrets.yaml` exists with `test -f` only (never read it).
If it doesn't, tell the owner to create it from `README.md` → "Connect Slack and Google". Until then,
the agent writes local `.xlsx` sheets and prints Slack lines instead of sending them. Setup continues.

## 4. Build the base (in this order, one platform at a time)
1. **fingerprint** subagent with the product URL → it saves via `db.py save-fingerprint`.
2. For each platform (marketplaces first, `brand_site` last, so its rivals can reuse the marketplace rivals' brands):
   a. **persona-builder** subagent (platform, product URL on that platform, pin code setting).
      It reads the last 3 months of reviews until they repeat, saves the persona and the reviews.
   b. **rival-finder** subagent (platform, fingerprint, persona) → saves 3 rivals.
   If a CAPTCHA appears, pause and ask the owner to solve it in the open browser.
3. `python3 scripts/sheets.py init` (creates and shares the sheets and folders, or notes local mode).
4. `python3 scripts/schedule.py install` if the schedule isn't manual. If crontab isn't available,
   show the owner the line from `schedule.py show`.

## 5. Tell the owner (short)
- The product fingerprint (one line)
- Each platform's persona (name + one line) and 3 rivals (name, price per unit, why)
- Where the sheets are, and when the next scheduled run is
- "Run `/run` now for the first drop-off check."
