# Drop-off Agent: Product Spec (v0.1, for review)

> **Working name.** Change it any time.
> **Status:** Brainstorm complete. Nothing built yet. This document is for review before the build starts.
> **Date:** 18 Dec 2026

---

## 1. What it is

An agent that runs inside **Claude Code**. It works out **why customers drop off before buying one specific product (SKU)**, and **tells the right team what to fix**.

It does this by:
1. Reading recent customer reviews of the product on each platform where it's sold.
2. Building **one realistic shopper persona per platform** from those reviews.
3. Sending each persona to **shop the product and its 3 closest rivals on that platform**, on a mobile screen, the way a real customer would.
4. Finding **where and why** the persona drops off.
5. Giving each problem a **specific fix**, a **rival example**, and the **team responsible**.
6. Sending each team a **Slack summary line** and a link to **its own Google Sheet**.

It starts from the customer and works back to the team that owns the problem.

---

## 2. Scope

| Item | Decision |
|---|---|
| Market | **India only** |
| Device | **Mobile only** (phone-sized browser, about 390×844) |
| Product | **One product per setup, at SKU level** (one exact variant, e.g. "10% Niacinamide Serum, 30 ml") |
| Platforms | **1 to 5 per setup**, chosen by the owner (e.g. brand site, Amazon, Flipkart, Nykaa, Blinkit) |
| Runs in | **Claude Code**, on the owner's own setup |
| Reasoning | Done by Claude Code itself. No calls to other paid LLM APIs |
| Financial estimates | **None.** No ₹ revenue-loss numbers anywhere |
| Open source | Not for now |

---

## 3. Who uses it

- **Owner:** the person who sets up and runs the agent (e.g. founder, growth head, product head). Only the owner sees everything.
- **Teams:** receive only their own findings. Default teams (the owner keeps only the ones the company has):
  - Pricing / Category
  - Growth / Marketing
  - Product / Design
  - Engineering
  - Payments
  - Operations / Logistics
  - Brand / CX
  - Content

---

## 4. One-time setup

The setup runs **once**. Its answers are saved and **never asked again**. The owner can edit them later.

The owner provides:
1. **Product URL** (one SKU)
2. **Platforms** to cover (1–5)
3. **Schedule** (e.g. daily, twice a week, weekly). Manual runs are always available too.
4. **Teams the company actually has.** For each team:
   - Slack channel
   - email addresses allowed to see that team's sheet and screenshot folder
5. **Owner identity**: the owner's Slack handle and email (for the master sheet and CAPTCHA prompts)

The agent then:
- Pulls a **product fingerprint** from the URL: brand, name, category, price, pack size, **price per unit**, claims, key features, rating and review count.
- Builds **one persona per platform** (Section 6).
- Picks **3 rivals per platform** (Section 7).
- Creates the **Google Sheets** and **Drive folders** (Section 11) and shares them.

### Refresh reminder
After about **4 months**, the agent asks the owner:
> "Your personas and rivals were set up 4 months ago. Do you want to refresh them?"

Personas and rivals change only if the owner says yes.

---

## 5. Run types

| | First run (setup) | Later runs (manual or scheduled) |
|---|---|---|
| Read reviews | Last 3 months, to **build the persona** and find problems | **Only new reviews since the last run**, to find problems |
| Build persona | ✅ Once per platform | ❌ Reuse the saved persona |
| Pick rivals | ✅ 3 per platform | ❌ Reuse the saved rivals |
| Shop | ✅ | ✅ Also re-checks known problems |
| Report | All findings | **Only new findings** go out as new; repeats go to the Repeats tab |

---

## 6. Personas

- **One persona per platform.** The persona for Amazon is built only from Amazon reviews and **shops only on Amazon**.
- **Review window:** only reviews from the **last 3 months**.
- **How many reviews:** read until the reviews start repeating.
  - **Stopping rule (default):** stop once the **last 30 reviews add no new buyer trait and no new complaint theme**.
- **What a persona contains:**
  - Who they are (e.g. first-time buyer, repeat buyer, deal hunter)
  - Where they shop from (city tier → **pin code**, see below)
  - How they pay (COD, UPI, card)
  - What they care about (price, speed, ingredients, authenticity…)
  - What frustrates them (top complaint themes from reviews)
  - How they shop on this platform (search vs. browse, compare ratings, apply coupons…)
- **Pin code (default):** each persona uses a pin code that fits its buyers, based on the reviews (e.g. a tier-2 city for a COD-heavy Flipkart persona). The owner can change it in setup.
- **No approval step.** The agent builds personas on its own.

**Example**
> **Flipkart persona: "Value-seeking first-time buyer, Indore"**
> Pays COD, waits for sale prices, compares price per ml, frustrated by delivery delays and COD not being available. Pin code: 452001.

---

## 7. Rivals

- **3 rivals per platform**, picked separately on each platform (Amazon and Nykaa can have different rivals).
- **Matched at SKU level:** similar pack size, compared on **price per unit**.
- **Selection criteria:**
  - **Price:** close in price per unit
  - **Positioning:** same target buyer and same claims
  - **Features:** overlapping specs, ingredients and benefits
  - **Presence:** enough reviews and actively sold on that platform
- **No approval step.** The agent picks them on its own and records **why** each one was picked.
- They're refreshed only through the ~4-month reminder.

---

## 8. Shopping (the mystery-shopper step)

For each platform, the persona shops **the product and the 3 rivals**:

1. Search or land on the product the way the persona would
2. View the product page: price, offers, delivery date, COD availability, reviews, info
3. Enter the persona's pin code
4. Apply coupons or offers if the persona would
5. Add to cart and move towards checkout
6. **Stop at whichever comes first:**
   - **an OTP or login request** (recorded as a finding, because a forced login is friction)
   - the payment step

At every step the agent captures:
- a screenshot
- the price shown (to catch prices or fees that appear late)
- the number of clicks so far
- page load time
- page errors and failed requests (for Engineering problems)

### Hard rules
- ❌ Never logs in, never enters an OTP, **never pays**, never submits real forms
- ❌ No bulk scraping. It browses at human speed, one product at a time
- ✅ Personal details in reviews (names, phone numbers, emails, order IDs) are **removed** before anything is stored or shared

### CAPTCHA handling
| Situation | What the agent does |
|---|---|
| Owner is present (manual run) | **Pauses and asks the owner to solve it**, then continues |
| Scheduled run, owner not present | **Skips that platform right away**, logs it, continues with the other platforms |

---

## 9. Diagnosis: drop-off reasons → teams

Each problem is placed in one category and routed to its owning team:

| # | Reason | Examples | Evidence | Owner team |
|---|---|---|---|---|
| 1 | **Pricing** | Higher price per unit than rivals, unclear pricing | Price per unit vs. rivals | Pricing / Category |
| 2 | **Deals & offers** | Coupon fails, offer vanishes at checkout, "first order only" traps | Product-page offer vs. checkout screenshots | Growth / Marketing |
| 3 | **Hidden costs** | Delivery, handling or platform fee shown late | Product price vs. checkout total | Growth / Marketing |
| 4 | **UI / UX** | Button hidden under a chat widget or banner, too many steps, confusing variant picker | Screenshot + click count | Product / Design |
| 5 | **Tech / backend** | Errors, failed add-to-cart, slow or broken pages | Page errors, failed requests, load time | Engineering |
| 6 | **Login wall** | OTP or sign-up forced before checkout | Screenshot of the step | Product / Design |
| 7 | **Payment** | Preferred method missing (COD, UPI) | Payment options shown | Payments |
| 8 | **Delivery** | Long delivery time, pin code not served, no COD for that pin code | Delivery promise vs. rivals | Operations / Logistics |
| 9 | **Trust** | Few reviews, unclear return policy, doubtful claims | Screenshot + review mentions | Brand / CX |
| 10 | **Product info** | Missing ingredients, size or usage info | Missing fields vs. rival pages | Content |

**If a team doesn't exist** in this company, the finding goes to the **owner's master sheet**, marked **"Unassigned"**.

### Evidence label
Each finding is labelled by where the evidence comes from:
- **Seen live:** the persona hit it while shopping
- **From reviews only:** customers report it, but shopping can't see it (e.g. product quality, packaging, refunds)
- **Both:** seen live *and* reported in reviews (strongest)

---

## 10. Impact ranking (no ₹ estimates)

Each finding gets an **impact level: High / Medium / Low**, based on four factors:

| Factor | Question | How it's measured |
|---|---|---|
| **Reach** | How many customers hit this? | Share of reviews mentioning it, and whether the persona hit it |
| **Severity** | Does it stop the purchase? | Blocks the purchase > pushes buyers away > annoys |
| **Funnel stage** | How late does it happen? | Problems later in the journey (cart, checkout) weigh more |
| **Rival gap** | Do rivals do this better? | How many of the 3 rivals handle it better |

### 🔴 Critical (red highlight)
**Red is used only for critical problems that hurt the business right away**, e.g.:
- the product is out of stock or unlisted on a platform
- the product page or checkout won't load
- the price shown is clearly wrong
- the purchase is blocked for the persona

Repeats are **not** shown in red (see Section 12).

---

## 11. Output

### 11.1 Google Sheets

| Sheet | Who can open it | Contains |
|---|---|---|
| **Master sheet** | **Owner only** | Every finding, every team, every platform, plus "Unassigned" |
| **Team sheet** (one per team) | **That team only** | Only that team's findings |

A team cannot open another team's sheet. (Google Sheets can't hide tabs inside one file from some people, so each team gets its **own file**.)

**Tabs in every sheet:**
- **Findings:** current open problems, ranked by impact (critical ones in red)
- **Repeats:** problems found again on later runs (Section 12)

**Findings columns (draft):**

| Column | Example |
|---|---|
| Issue ID | FLK-004 |
| Platform | Flipkart |
| Persona | Value-seeking first-time buyer, Indore |
| Drop-off step | Checkout |
| Problem | COD not available for pin 452001; shown only at the last step |
| Reason category | Delivery |
| Owner team | Operations / Logistics |
| Impact | High |
| Evidence label | Both |
| Review summary (1 line) | Many recent buyers in smaller cities say COD wasn't available at checkout |
| Rival example | Rival B shows COD availability on the product page after you enter a pin code |
| Suggested fix | Show COD availability on the product page; consider enabling COD for this zone |
| Screenshots | Link to the Drive folder |
| First seen | 18 Dec 2026 |
| Status | New |

### 11.2 Screenshots
- Stored in **Google Drive: one folder per team**, shared exactly like that team's sheet.
- The owner has a master folder with everything.
- Each sheet row links to its screenshots (the persona's screen and the rival's better version).

### 11.3 Slack
- **Each team's channel** gets **one summary line** and a **link to its own sheet**. No long reports in Slack.
- Only **new** findings trigger a message. Known problems that come up again don't send a new alert; they only update the Repeats tab.

**Example lines:**
> 🔴 *Engineering: 1 critical drop-off found on Amazon (checkout page fails to load). Details → [Engineering sheet]*
> *Growth: 2 new high-impact drop-offs on Flipkart and Nykaa (coupon fails at checkout). Details → [Growth sheet]*

---

## 12. Memory and repeats

The agent remembers every problem it has found, so each run builds on the last.

On every later run, for each known problem:

| Situation | What happens |
|---|---|
| Found again | Moves to or updates the **Repeats** tab: **Times seen +1**, **Last seen** updated, status **"Came up again"** |
| Not found this run | Status **"Not seen this run"** (possibly fixed) |
| Was gone, now back | Status **"Reopened"** |
| Brand-new problem | Added to **Findings** as **"New"**, and Slack is notified |

- Repeats **keep their original impact level**. Their counter is what makes them stand out.
- Repeats are **not** highlighted in red. Red is only for critical problems.

**Repeats tab columns (draft):** Issue ID · Problem · Platform · Team · Impact · First seen · Last seen · **Times seen** · Status

---

## 13. Daily flow (summary)

```
SETUP (once)
  Product URL + platforms + schedule + teams/Slack/emails
    → product fingerprint
    → per platform: persona (from 3 months of reviews) + 3 rivals
    → sheets + Drive folders created and shared

EACH RUN (manual or scheduled)
  for each platform:
    1. Read new reviews since the last run → new complaint themes
    2. Persona shops your SKU + 3 rivals (mobile, persona's pin code)
       → stops at OTP/login or payment; CAPTCHA → ask owner or skip
    3. Find drop-offs → reason category → owner team
    4. Re-check known problems → update Repeats
    5. Score impact (High/Medium/Low; red = critical)
  then:
    6. Write to master sheet + team sheets, upload screenshots to Drive
    7. Send one Slack summary line per team with new findings
    8. Save memory for the next run
  after ~4 months:
    9. Ask the owner whether to refresh personas and rivals
```

---

## 14. Building blocks (how it maps to an agent)

| Block | In this agent |
|---|---|
| **Trigger** | Manual command, or the schedule set at setup |
| **Brain** | Claude Code (reads reviews, builds personas, judges drop-offs, writes fixes) |
| **Instructions** | This spec: persona rules, reason categories, impact rules, hard rules |
| **Tools** | Browser automation (Playwright), Google Sheets, Google Drive, Slack |
| **Memory** | Saved setup, personas, rivals, review cursor and problem history (local database) |
| **Guardrails** | Never logs in, pays or submits forms; human-speed browsing; personal details removed; per-team access; CAPTCHA goes to the owner |

---

## 15. Draft project structure (for the build phase)

```text
dropoff-agent/
├── CLAUDE.md                      # Master rules (this spec, condensed)
├── .mcp.json                      # Playwright MCP (browser)
├── .claude/
│   ├── commands/
│   │   ├── setup.md               # /setup: one-time setup flow
│   │   └── run.md                 # /run: one full run
│   └── agents/
│       ├── fingerprint.md         # Reads product URL → SKU fingerprint
│       ├── persona-builder.md     # Reviews → one persona per platform
│       ├── rival-finder.md        # 3 rivals per platform at SKU level
│       ├── review-reader.md       # New reviews → complaint themes (PII removed)
│       ├── shopper.md             # Persona shops SKU + rivals on mobile
│       ├── diagnoser.md           # Drop-off → reason → team → fix → impact
│       └── reporter.md            # Sheets, Drive, Slack, repeats
├── scripts/                       # Deterministic helpers (no LLM calls)
│   ├── db.py                      # Memory: setup, personas, rivals, issues
│   ├── redact.py                  # Removes personal details from reviews
│   ├── impact.py                  # Impact score from the 4 factors
│   ├── sheets.py                  # Google Sheets + Drive read/write
│   └── slack.py                   # Slack summary lines
├── config/
│   └── setup.yaml                 # Saved setup answers (no secrets)
├── data/                          # Local memory database
└── runs/                          # Screenshots and logs per run
```

---

## 16. Things to confirm during the build

These don't need decisions now, but they have to be settled when building:

1. **Connections:** how Slack (bot vs. webhook) and Google (service account vs. personal login) are connected, and where their keys are stored (never in the project files).
2. **Review access per platform:** some platforms show only a few reviews without login (e.g. Amazon's full review list now needs sign-in). The agent may need to work with the reviews visible without login, or use another source for that platform.
3. **First platforms to support:** suggest starting with 2 (e.g. brand site + Flipkart or Nykaa), then adding more.
4. **Pin code default:** confirm that "agent picks per persona from reviews" works well in practice.
5. **Terms of service:** check each platform's rules on automated browsing. Keep runs small and human-paced.

---

## 17. Decisions log

| # | Decision |
|---|---|
| 1 | Customer-first: find why customers drop off, then route to the owning team |
| 2 | Input: one product URL, SKU level |
| 3 | India only, mobile only |
| 4 | Platforms: 1–5, chosen at setup |
| 5 | One persona per platform, from that platform's reviews only |
| 6 | Reviews: last 3 months; stop when they repeat |
| 7 | 3 rivals per platform, picked separately, matched at SKU level |
| 8 | No approval step for personas or rivals |
| 9 | Personas and rivals reused; refresh offered after ~4 months |
| 10 | Shopping stops at any OTP/login or payment; never pays |
| 11 | CAPTCHA: ask the owner if present; skip the platform if unattended |
| 12 | 10 reason categories → standard team names |
| 13 | Owner lists only the teams the company has; others go to the master sheet as "Unassigned" |
| 14 | Impact = reach, severity, funnel stage, rival gap → High/Medium/Low |
| 15 | No financial estimates |
| 16 | Red highlight only for critical, immediate-impact problems |
| 17 | Google Sheets: master (owner only) + one sheet per team (that team only) |
| 18 | Tabs: Findings + Repeats (times-seen counter) |
| 19 | Review evidence summarised in one line in the sheet |
| 20 | Screenshots in Google Drive, one folder per team |
| 21 | Slack: one summary line per team channel + sheet link, new findings only |
| 22 | Later runs: read new reviews, re-check known problems, no persona rebuild |
| 23 | One-time setup (incl. schedule and platforms), never asked again |
| 24 | Runs in Claude Code; not open source for now |
| 25 | Pin code: agent picks per persona (default, changeable) |
