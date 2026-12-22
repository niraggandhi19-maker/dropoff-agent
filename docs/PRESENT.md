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

## 2. What the agent does

```mermaid
flowchart LR
    A[1. One product link] --> B[2. Becomes a shopper] --> C[3. Shops you and 3 rivals] --> D[4. Finds the problem] --> E[5. Tells the right team]
```

**Anyone can run it: trigger it by hand, or put it on a schedule.**

---

## 3. How it is built

```mermaid
flowchart LR
    B[Mobile browser] --> A[Claude Code<br/>7 helpers] --> O[Slack and<br/>Google Sheets]
    A <--> M[(Memory)]
```

**AI does the judgement. Code does the numbers.**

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
