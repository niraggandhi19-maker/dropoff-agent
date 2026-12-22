<div align="center">

# 🛒 Drop-off Agent

### Find out why shoppers leave before buying, and which team should fix it.

A [Claude Code](https://claude.com/claude-code) agent that mystery-shops your product and 3 rivals on a phone,
then turns every drop-off into an evidence-backed fix, routed to the team that owns it.

[![Tests](https://github.com/niraggandhi19-maker/dropoff-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/niraggandhi19-maker/dropoff-agent/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-C6F34E.svg)](LICENSE)
![Built with Claude Code](https://img.shields.io/badge/built%20with-Claude%20Code-4FC3FF.svg)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

[![Watch the demo](docs/media/demo.gif)](docs/media/demo.mp4)

**[▶ Watch the full demo with sound (1:38)](docs/media/demo.mp4)** ·
[How it works](docs/HOW-IT-WORKS.md) · [Quick start](#-quick-start) · [Setup guide](docs/SETUP.md)

⭐ **If this is useful, please star the repo.**

</div>

---

## The problem

Shoppers get all the way to buying, then leave. Pricing thinks it's UX. UX thinks it's delivery.
**Nobody sees it happen, and nobody knows whose job it is.**

## What you get

Give it **one product link**. It returns a ranked fix list where every line has:

| | |
|---|---|
| 🔍 **The problem** | What stopped the shopper, at which step |
| 📸 **Proof** | A screenshot, not a guess |
| 🥊 **Rival example** | Who does it better, and how |
| 🔧 **A fix** | Something specific a team can do |
| 👥 **An owner** | One of 8 teams, via Slack and Google Sheets |
| 📊 **Impact** | High / Medium / Low, calculated by code |

## What it found in a real test

Sony WH-1000XM4 on sony.co.in and Flipkart. **10 findings**, including:

| Impact | Finding | Team |
|---|---|---|
| 🔴 Critical | "Buy Online" on sony.co.in led to a store that could not sell | Engineering |
| Medium | The same headphones cost 30% more on Sony's site than on Flipkart | Pricing |
| Medium | The Flipkart listing didn't show up for "noise cancelling headphones" | Content |
| Medium | No Cost EMI ran 9 months; a rival offered 12 | Growth |

<sub>Observed on 21 December 2026. Websites change, so these may since be fixed. This project is not affiliated with,
or endorsed by, Sony, Flipkart, Sennheiser or any brand named here.</sub>

## How it works

```mermaid
flowchart LR
    A[🔗 Product link] --> B[🧑 Shopper persona<br/>from recent reviews]
    B --> C[🥊 3 closest rivals]
    C --> D[📱 Shops all 4<br/>on a phone]
    D --> E[🔍 Diagnoses<br/>drop-offs]
    E --> G[📣 Teams get fixes]
    G --> H[💾 Remembers + learns]
    H --> D
```

- **AI does the judgement:** who the shopper is, what went wrong, how to fix it.
- **Code does the maths:** price per unit, clicks, load time, impact level, personal-data removal.
- **Automatic by default:** team messages go out with the run. Set `approval: required` to check them first.
- **It learns:** mark a finding "Not a problem" and it isn't flagged again. Mark it "Fixed" and it gets re-checked.

## 🚀 Quick start

You need **Claude Code** (with a paid plan), **Node 18+** and **Python 3.10+**.

```bash
git clone https://github.com/niraggandhi19-maker/dropoff-agent.git
```
```bash
cd dropoff-agent
```
```bash
pip install -r requirements.txt
```
```bash
npx -y playwright install chromium
```
```bash
claude
```

Accept the "trust this folder" prompt and the `playwright` MCP server, then type:

```text
/setup
```

No Slack or Google needed to try it: results are saved as Excel files on your computer.
To connect them, see the [setup guide](docs/SETUP.md).

| Command | What it does |
|---|---|
| `/setup` | Asks once: product, platforms, schedule, teams |
| `/run` | One full check |
| `/approve` | Only if you turn approval on: approve or hold each message |
| `/feedback` | Teach it: Fixed / Not a problem / Won't fix |

## 🛡️ Guardrails

Never logs in · never enters an OTP · never pays · removes personal details before storing anything ·
browses at human speed · leaves CAPTCHAs to a person · each team sees only its own sheet.

## ⚠️ Honest limits

- Built and tested for **India, on mobile**, with one product (SKU) at a time.
- Tested on **one product** on a brand site and Flipkart. Amazon, Nykaa and Blinkit have notes but are untested.
- A run on 2 platforms takes **about 40 minutes** and cost **about $12.70 at API prices** in our test
  (a Claude subscription uses plan limits instead).
- Automatic sending, optional approval and feedback learning are covered by automated tests but haven't had a full live run yet.
- Automated browsing may be restricted by a website's terms. Check them, and only check sites you're allowed to.

## 🗺️ Ideas for contributors

- Cheaper runs (try a smaller model for the shopping step)
- More countries, platforms and categories
- Desktop journeys
- A dashboard for trends across runs

Pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Code: [MIT](LICENSE). The licence does **not** cover the demo video's music ("In It" by Kadant, via Epidemic Sound),
or website screenshots and brand names, which belong to their owners.

<div align="center">

Made by [@niraggandhi19-maker](https://github.com/niraggandhi19-maker) with Claude Code.

</div>
