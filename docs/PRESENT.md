# Drop-off Agent

### Why do shoppers leave, and who should fix it?

---

## 1. The problem

```mermaid
flowchart LR
    A[Browse] --> B[Product] --> C[Cart] --> D[Checkout] --> E[Bought]
    B -.-> X((Leave))
    C -.-> X
    D -.-> X
    style X fill:#D4553A,color:#fff,stroke:none
```

**Nobody knows why. Nobody knows whose job it is.**

---

## 2. The whole flow

**Setup, only once**

```mermaid
flowchart LR
    L([Product link]) --> F[fingerprint<br/>reads the page] --> P[persona-builder<br/>reads reviews,<br/>builds a shopper] --> R[rival-finder<br/>picks 3 rivals]
```

**Every run, by hand or on a schedule**

```mermaid
flowchart LR
    RR[review-reader<br/>new reviews] --> SH[shopper<br/>shops 4 products] --> D[diagnoser<br/>problem, owner, fix] --> C[Code<br/>impact and price] --> RP[reporter<br/>Slack and Sheets]
```

**Then**

```mermaid
flowchart LR
    T([Team gets the message]) --> FB([Team replies in the sheet]) --> M[(Agent remembers<br/>and learns)]
```

**It never logs in. It never pays.**

---

## 3. The 7 agents

| Agent | Its one job | When |
|---|---|---|
| **fingerprint** | Reads your link: brand, size, price, features | Once |
| **persona-builder** | Reads the last 3 months of reviews and builds a shopper | Once |
| **rival-finder** | Picks the 3 closest rivals | Once |
| **review-reader** | Reads only the new reviews | Every run |
| **shopper** | Shops like a customer and takes screenshots | Every run |
| **diagnoser** | Finds the reason, the owner team and the fix | Every run |
| **reporter** | Sends Slack messages and fills the Google Sheets | Every run |

**Claude Code runs the agents. Code does the numbers. A memory keeps every run.**

---

## 4. What it found on Sony

Sony WH-1000XM4, on sony.co.in and Flipkart, 21 December 2026. **10 problems.**

| Problem | Impact | Fix owner |
|---|---|---|
| **"Buy Online" led to a store that could not sell** | Critical | Engineering |
| "Where to buy" page loaded without its design (seen once) | High | Product / Design |
| **30% more expensive on Sony's site than on Flipkart** | Medium | Pricing |
| Full price on Sony's site while all 3 rivals showed a sale | Medium | Pricing |
| **Missing from Flipkart search for "noise cancelling headphones"** | Medium | Content |
| Bank offers on fewer cards than a rival | Medium | Growth / Marketing |
| No Cost EMI for 9 months; a rival offered 12 | Medium | Growth / Marketing |
| Two blue colour options that look the same | Medium | Product / Design |
| No delivery time or return policy near "Buy" | Low | Content |
| Pin code check failed on Flipkart, for rivals too | Low | Product / Design |

---

## Proof: Sony and a rival, side by side

| Sony: cannot buy | Sennheiser: sale price, EMI, Add to cart |
|---|---|
| ![Sony store under maintenance](img/evidence-sony-maintenance.jpg) | ![Sennheiser product page](img/evidence-rival-sennheiser.jpg) |

---

## 5. It runs on its own, and learns

```mermaid
flowchart LR
    A[Finds a problem] --> B[Team gets the Slack message] --> C[Team replies] --> D[Agent learns]
```

**No approval needed. It never logs in. It never pays.**

---

## 6. How you can use it

You need **Claude Code**, **Node** and **Python**.

| Step | What you do |
|---|---|
| 1. Download | `git clone https://github.com/niraggandhi19-maker/dropoff-agent` |
| 2. Install | `pip install -r requirements.txt` and `npx playwright install chromium` |
| 3. Open | Run `claude` inside the folder and accept the prompts |
| 4. Set up once | Type `/setup`: your product link, platforms, teams and schedule |
| 5. Run | Type `/run`, or let the schedule do it |
| 6. Reply | In the sheet: Fixed, Not a problem, or Won't fix |

**No Slack or Google? You still get Excel files.**
