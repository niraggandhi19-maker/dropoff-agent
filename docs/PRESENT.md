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

## 4. What it found

Sony WH-1000XM4, 21 December 2026

| Problem | Fix owner |
|---|---|
| **Buy button led to a store that could not sell** | Engineering |
| **30% more expensive on Sony's site than on Flipkart** | Pricing |
| **Missing from Flipkart search for "noise cancelling headphones"** | Content |

**10 problems in total.**

---

## 5. You stay in control

```mermaid
flowchart LR
    A[Agent drafts] --> B{You approve?}
    B -->|Yes| C[Team gets it]
    B -->|No| D[Held]
    C --> E[Team replies] --> F[Agent learns]
```

**It never logs in. It never pays.**
