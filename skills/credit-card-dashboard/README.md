# Credit Card Dashboard — a Claude skill

A Claude skill that builds and maintains a **private credit card and expense
dashboard** as a Claude artifact. It tracks every card's statement and due
dates, the current bill, unbilled spend and limit use. It can import spends
from your banks' alert emails in Gmail, and lets you tag each expense with
**who used the card** and **what it was for**.

Built for Indian cards and amounts in ₹ (INR).

## Features

- **Bills and due dates**: every card's next due date, bill amount, days left,
  overdue warnings in red, and a **Mark paid** button.
- **Card tiles**: bill, unbilled spend, limit and available credit. The bar
  turns red above 30% use.
- **Spend milestones**: progress toward yearly spend targets (for example an
  ₹8L milestone), with an opening balance.
- **Expense log**: add spends by card, date, merchant, category, who used it
  and what for.
- **Tagging**: imported spends show under **Needs tagging** until you fill in
  *Used by* and *What for*.
- **Bill due per spend**: each expense shows which bill it falls on and that
  bill's due date.
- **Breakdowns**: spend by category, by card and by person, for any month or
  all months.
- **Gmail import**: reads card alert emails (YES Bank, RBL, SBI Card, ICICI,
  HDFC, HSBC, Amex reminders and receipts) and turns them into expenses
  without duplicates.
- **Private**: data sits in the artifact's own database with owner-only rules.
  Only the last 4 digits of a card are ever stored.
- **Desktop app**: an **Install as app** button inside the Claude desktop app
  gives it its own window.
- Light and dark mode, and a layout that works on phones.

## How to use it

Once the skill is added to Claude, just ask:

| Say | What happens |
|---|---|
| "Make me a credit card dashboard" | Claude asks for your cards (one line each), creates the artifact and fills it in. |
| "Import my card spends from Gmail" | Claude reads alert emails since the last import and adds them as expenses. |
| "Sync my card spends" | Same as above, skipping spends already imported. |
| "Add my Axis Atlas card, statement 12th, due 1st" | Claude adds or updates the card. |
| "Set up a daily sync" | Claude creates a scheduled task that imports new spends every morning. |

When Claude asks for your cards, reply with one line per card:

```
Card name – bank – last 4 – limit – statement day – due day
HSBC TravelOne – HSBC – 1234 – 5,00,000 – 14 – 29
```

## Installing the skill

**From this repo**

1. Download this folder (`credit-card-dashboard/`) or the release `.skill` file.
2. In Claude, add it as a skill (for example, upload the `.skill` file on the
   skills page, if your plan and organization allow it).
3. Claude uses it when you ask about a card dashboard, bills or card spends.

**Requirements**

- Claude with artifacts and code execution turned on.
- The **Gmail connector**, only for the email import.

## Project layout

```
skills/credit-card-dashboard/
├── SKILL.md                  # Instructions Claude follows
├── README.md                 # This file
├── CHANGELOG.md
├── assets/
│   └── dashboard.html        # The finished artifact page (no personal data)
├── references/
│   ├── data-model.md         # cards / expenses / statements collections
│   └── gmail-import.md       # Gmail searches and bank alert formats
└── scripts/
    ├── parse_alerts.py       # Alert emails -> db_write ops
    ├── sample_alerts.json    # Made-up alerts for testing
    └── sample_cards.json     # Made-up last-4 -> card id map
```

## How it works

1. **Page**: `assets/dashboard.html` is one self-contained HTML file published
   as a Claude artifact. It declares a database with three owner-only
   collections: `cards`, `expenses` and `statements` (see
   [references/data-model.md](references/data-model.md)).
2. **Bills**: from each card's statement day and due day, the page works out the
   latest statement, which spends it covers, its due date and what is still
   unbilled. A `statements` document can override a bill's amount or mark it paid.
3. **Import**: Claude searches Gmail, saves the results to a file and runs
   `scripts/parse_alerts.py`, which matches each bank's alert wording, maps the
   last 4 digits to a card, skips OTP emails and spends already stored, and
   outputs database writes. Each imported spend has the id `gm-<Gmail message id>`,
   so imports never duplicate.

## Testing the parser

```bash
cd credit-card-dashboard
python3 -I scripts/parse_alerts.py --cards scripts/sample_cards.json scripts/sample_alerts.json | jq .
```

You should see 6 expenses. The OTP email is skipped and one alert is reported
as `no card for ··9999`.

### Adding a bank

Add a `(regex, field order, date format)` entry to `PATTERNS` in
`scripts/parse_alerts.py`, add a made-up example to `sample_alerts.json`, and
rerun the test.

## Privacy

- The repo holds no personal data: no card numbers, spends or names.
- Your dashboard data stays in your private artifact. Only you can open it
  unless you share it.
- Only the last 4 digits of a card are stored, never the full number, CVV,
  expiry or PIN.
- Bank statement PDFs are not read.

## Limitations

- Banks that don't email per spend (often Axis, IndusInd, Scapia, ICICI
  Sapphiro) need spends typed in, or the bill amount set by hand.
- Categories are guessed from merchant names. You can change them in the table.
- Imports run when you ask, or on a schedule. The page itself doesn't read Gmail.
