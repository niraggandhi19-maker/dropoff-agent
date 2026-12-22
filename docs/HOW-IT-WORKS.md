# 🛒 Drop-off Agent — how it works

> **Find out why customers leave before buying — and which team should fix it.**
> One product link in. A ranked, evidence-backed fix list out, routed to the right team.

<sub>Real results shown here were observed on 21 December 2026 and may since have changed. Not affiliated with any brand named.</sub>

![Live run on sony.co.in](img/video-live-sony.png)

---

## 1. The problem in one picture

```mermaid
flowchart LR
    A[👀 Browse] --> B[📄 Product page] --> C[🛒 Cart] --> D[💳 Checkout] --> E[✅ Bought]
    B -. "price too high?" .-> X1((leaves))
    C -. "coupon vanished?" .-> X2((leaves))
    D -. "forced login? no COD?" .-> X3((leaves))
    style X1 fill:#FF5D5D,color:#fff,stroke:none
    style X2 fill:#FF5D5D,color:#fff,stroke:none
    style X3 fill:#FF5D5D,color:#fff,stroke:none
    style E fill:#C6F34E,stroke:none
```

Shoppers drop off at every step, for different reasons. **Nobody sees it happen, and nobody knows whose job it is.**
Pricing thinks it's UX. UX thinks it's delivery. Delivery never hears about it.

---

## 2. What the agent does — the loop

```mermaid
flowchart LR
    subgraph LOOK["1 · LOOK"]
      R[Read recent reviews] --> P[Build a shopper persona<br/>per platform]
      P --> V[Pick 3 closest rivals<br/>same SKU size]
    end
    subgraph THINK["2 · THINK"]
      S[Shop our SKU + 3 rivals<br/>on a phone, in India] --> F[Spot drop-offs<br/>vs rivals]
    end
    subgraph ACT["3 · ACT"]
      T[Route each finding<br/>to its team] --> Q[Sheets + Slack drafts]
    end
    subgraph CHECK["4 · CHECK"]
      M[Remember every finding] --> K[Re-check next run<br/>learn from feedback]
    end
    LOOK --> THINK --> ACT --> CHECK --> LOOK
```

| Step | What happens | Who does it |
|---|---|---|
| 🧑 **Persona** | Reads the last 3 months of reviews on *that* platform until they repeat, then builds one realistic shopper (city, pin code, how they pay, what annoys them) | `persona-builder` agent |
| 🥊 **Rivals** | Picks the 3 closest competitors at SKU level (price per unit, positioning, features, presence). On a brand's own site → rival brands' own stores | `rival-finder` agent |
| 📱 **Shop** | The persona shops our SKU and each rival on an iPhone-sized browser, step by step, **stopping at login/OTP or payment** | `shopper` agent |
| 🔍 **Diagnose** | Turns what it saw into findings: reason → team → fix → rival example → impact factors | `diagnoser` agent |
| 📣 **Report** | Google Sheets per team, screenshots in Drive, Slack message to each team | `reporter` agent |

---

## 3. How it's built

![Architecture](img/video-architecture.png)

```mermaid
flowchart TB
    subgraph BRAIN["🧠 Brain — Claude Code"]
      CMD["/setup · /run · /approve · /feedback"]
      AG["7 helper agents<br/>fingerprint · persona-builder · rival-finder<br/>review-reader · shopper · diagnoser · reporter"]
    end
    subgraph TOOLS["🛠️ Tools"]
      PW["📱 Playwright mobile browser<br/>390×844 · en-IN · Asia/Kolkata"]
      PY["🐍 Python scripts (no AI)<br/>impact · units · redact · steplog · crossplatform"]
    end
    subgraph MEM["💾 Memory — SQLite"]
      DB[("issues · repeats · personas · rivals<br/>reviews · lessons · outbox")]
    end
    subgraph OUT["📤 Delivery"]
      GS["📊 Google Sheets (one per team)"]
      GD["🖼️ Drive screenshot folders"]
      SL["💬 Slack"]
    end
    CMD --> AG --> PW
    AG --> PY --> DB
    DB --> GS & GD
    DB --> SL
    PIPE["⏰ run_pipeline.py<br/>scheduled runs, one stage at a time"] --> AG
```

**Why this split matters:** the AI does what needs judgement (who is the shopper, what went wrong, what's the fix).
**Code** does everything that must be exact — price per unit, click counts, load times, the impact level, personal-data removal. Nothing that can be calculated is guessed.

| Agent building block | In this agent |
|---|---|
| **Trigger** | `/run` by hand, or a schedule (cron → `run_pipeline.py`) |
| **Brain** | Claude Code + 7 single-job helper agents |
| **Instructions** | `CLAUDE.md` rules + one instruction file per helper |
| **Tools** | Playwright mobile browser · Google Drive/Sheets · Slack · Python scripts |
| **Memory** | SQLite: findings, repeat counters, personas, rivals, review cursor, lessons |
| **Guardrails** | Never logs in or pays · PII removed · human pace · optional owner approval |

---

## 4. Evidence first — nothing without proof

Every shopping step is logged **after** its screenshot exists. Numbers come from code.

| Step | Price | Clicks | Load |
|---|---|---|---|
| Product page | ₹27,990 | 0 | 4.4 s |
| Add to cart | ₹27,990 | 2 | — |
| Cart | ₹27,990 | 3 | 2.7 s |
| Checkout | ₹27,990 | 4 | — |
| **Stop: payment** (never pays) | — | — | — |

<sub>Real evidence log — rival trip on Sennheiser's own store, 21 Dec 2026.</sub>

<table><tr>
<td align="center"><img src="img/evidence-sony-buy-page.png" width="220"><br><sub>Sony: Buy → "Buy Online"</sub></td>
<td align="center"><img src="img/evidence-sony-coming-soon.png" width="220"><br><sub>…lands on a locked store (morning)</sub></td>
<td align="center"><img src="img/evidence-sony-maintenance.jpg" width="220"><br><sub>…"under maintenance" (afternoon)</sub></td>
<td align="center"><img src="img/evidence-rival-sennheiser.jpg" width="220"><br><sub>Rival: sale price, EMI, Add to cart</sub></td>
</tr></table>

**Rules a finding must pass**
- 📸 *Seen live* → visible in a screenshot (a note alone isn't proof)
- 🌐 Every rival hit the same problem → marked **Platform-wide**, impact lowered, never red
- 🔴 Red only for: out of stock · unlisted · page won't load · wrong price · purchase blocked

---

## 5. From finding to the right team

| # | Drop-off reason | Goes to |
|---|---|---|
| 1 | Pricing | Pricing / Category |
| 2 | Deals & offers | Growth / Marketing |
| 3 | Hidden costs | Growth / Marketing |
| 4 | UI / UX | Product / Design |
| 5 | Tech / backend | Engineering |
| 6 | Login wall | Product / Design |
| 7 | Payment | Payments |
| 8 | Delivery | Operations / Logistics |
| 9 | Trust | Brand / CX |
| 10 | Product info | Content |

```mermaid
flowchart LR
    I[Reach<br/>reviews + seen live] --> S((impact.py))
    J[Severity<br/>blocks · pushes · annoys] --> S
    K[Funnel stage<br/>later = heavier] --> S
    L[Rival gap<br/>0–3 rivals do better] --> S
    S --> H[High / Medium / Low]
    style S fill:#C6F34E,stroke:none
```

No ₹ revenue-loss guesses — ever.

---

## 6. Human in the loop (optional)

Messages are sent automatically by default. With `approval: required`, they wait for the owner:

```mermaid
sequenceDiagram
    participant A as 🤖 Agent
    participant O as 👤 Owner
    participant T as 👥 Team channel
    A->>O: Slack DM: run summary + draft line per team
    O->>A: /approve Product/Design, Content · hold Pricing
    A->>T: ✅ Approved lines only (+ share that team's sheet)
    Note over A,T: Held messages never leave the outbox
```

Real output from the approval step:

```text
$ /approve Product / Design, Content     (hold Pricing / Category)
  approved  → Content
  held      → Pricing / Category
  approved  → Product / Design
```

---

## 7. Memory + learning from feedback

```mermaid
stateDiagram-v2
    [*] --> New: first seen
    New --> CameUpAgain: seen again (Times seen +1)
    CameUpAgain --> NotSeen: missing next run
    NotSeen --> Reopened: back again
    New --> MarkedFixed: team writes "Fixed"
    MarkedFixed --> FixConfirmed: gone next run ✅
    MarkedFixed --> BackAfterFix: still there 🔔 alert
    New --> Dismissed: "Not a problem: why"
    Dismissed --> [*]: saved as a lesson, never flagged again
    New --> WontFix: "Won't fix" (counted, no alerts)
```

Teams write in the **Team feedback** column of their sheet (or the owner uses `/feedback`):

```text
$ /feedback FLK-002 Not a problem: Flipkart-wide pin flow, not our listing
  FLK-002 → Dismissed  (saved as a lesson)
$ /feedback FLK-006 Fixed
  FLK-006 → Marked fixed  (next run re-checks it)
```

Before every diagnosis the agent reads its **lessons**, so it stops raising what people already ruled out.

---

## 8. Guardrails

| 🔒 Never logs in | 💳 Never pays | 🕵️ Removes personal details | 🐢 Human speed |
|---|---|---|---|
| Stops at the first OTP / login and records it as a finding | Stops at the payment step | Phones, emails, UPI IDs, order IDs, card & PAN numbers → `[REDACTED]` before anything is stored | 3–8 s between actions, backs off on rate limits, CAPTCHA → a human |

Plus: secrets live outside the project · each team sees only its own sheet · no paid LLM APIs in the code.

---

## 9. Real test: Sony WH-1000XM4 · sony.co.in + Flipkart · 21 Dec 2026

![Results](img/video-results.png)

| ID | Impact | Finding | Team |
|---|---|---|---|
| WEB-001 | 🔴 Critical | "Buy Online" on sony.co.in leads to a store that can't sell (password page → "under maintenance") | Engineering |
| ALL-001 | Medium | Same SKU **30% dearer** on Sony's site (₹29,990) than Flipkart (₹22,990) | Pricing / Category |
| WEB-003 | Medium | Sony shows full MRP; all 3 rival brand stores show a sale + EMI | Pricing / Category |
| FLK-001 | Medium | Not found for "noise cancelling headphones"; title says "On the Ear" | Content |
| FLK-004 | Medium | Bank offers on 3 cards only; a rival gets ~9 more banks | Growth / Marketing |
| FLK-005 | Medium | No Cost EMI 9 months vs rival's 12 | Growth / Marketing |
| FLK-006 | Medium | Two near-identical blue swatches | Product / Design |
| WEB-004 | Low | No delivery time / returns near Buy | Content |
| FLK-002 | Low · platform-wide | Pin check fails for logged-out shoppers (all rivals too) | Product / Design |
| WEB-002 | High (watch) | "Where to buy" page loaded unstyled once; styled on the next run — likely a one-off loading glitch | Product / Design |

| Run stats | |
|---|---|
| ⏱️ Time | ~38 min for 2 platforms × (our SKU + 3 rivals), unattended |
| 🔁 Runs so far | 2 full + 1 demo; repeats tracked with counters |
| 💰 Cost | ~$12.70 per 2-platform run at API prices (85% is shopping) |
| ✅ Tests | 20 automated tests on the deterministic code |

---

## 10. Try it

```bash
pip install -r requirements.txt
```
```bash
claude        # open Claude Code in this folder, accept "trust", then:
```
```text
/setup     → product link, platforms, teams (asked once)
/run       → one full check (browser opens; CAPTCHA → you)
/approve   → only if approval is turned on
/feedback  → teach it: Fixed / Not a problem / Won't fix
```

See [`README.md`](../README.md) to connect Slack and Google, and [`spec.md`](spec.md) for the full product spec.
