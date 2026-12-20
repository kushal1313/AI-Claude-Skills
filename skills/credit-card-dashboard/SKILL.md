---
name: credit-card-dashboard
description: Build, fill and keep up to date a private credit card and expense dashboard artifact (INR) with due dates, bills, limits, milestones and "who used it / what for" tagging, importing spends from bank alert emails in Gmail. Use when the user asks for a card dashboard, bill or due-date tracker, expense tracker for their credit cards, or to sync, import or update card spends.
---

# Credit card dashboard

A private artifact page that tracks every credit card: statement and due dates,
the current bill, unbilled spend, limit use, spend milestones, and each expense
tagged with **who used it** and **what for**. Data lives in the artifact's own
database, readable only by its owner. Spends can be imported from the bank
alert emails in the user's Gmail.

Files in this skill:

- `assets/dashboard.html` — the finished page. Publish it as is; never paste
  personal data into it.
- `references/data-model.md` — the three collections and their fields.
- `references/gmail-import.md` — Gmail queries, which emails to read, and how
  each bank words its alerts.
- `scripts/parse_alerts.py` — turns saved Gmail results into `db_write` ops.

## Decide which job this is

| The user wants… | Do |
|---|---|
| A new dashboard | Steps 1–5 |
| To add or fix cards | Step 3 only, on the existing artifact |
| "Sync", "import", "update my spends" | Step 4 only, on the existing artifact |
| A new look or feature | Edit the page with `edit_version`; keep the data model |

To find an existing dashboard, `list_artifacts` with query "Credit card
dashboard", or use the slug the user gives.

## 1. Gather the cards

Use what memory and the conversation already hold before asking. For each card
you need: name, bank, last 4 digits, limit, statement day, due day, and any
spend milestone (target, year start, amount already spent). Ask for the missing
ones in **one** message with a copy-paste line format:

`Card name – bank – last 4 – limit – statement day – due day`

Missing values are fine: the page shows "Not set" and the user can fill them
with the card's Edit button. Never ask for or store a full card number, CVV,
expiry or PIN. Last 4 digits only.

## 2. Create the page

1. Read the artifacts server's `guide` topic `pages` once per session.
2. Publish `assets/dashboard.html` with `publish_files`, title
   "Credit card dashboard", icon "wallet", and these capabilities so only the
   owner can read or write:

```json
{"db": {"rules": [
  {"path": "cards",      "read": "owner", "write": "owner"},
  {"path": "expenses",   "read": "owner", "write": "owner"},
  {"path": "statements", "read": "owner", "write": "owner"}
]}}
```

3. Optional, for an "Install as app" button in the Claude desktop app: call
   `declare_capabilities` with the same `db` block plus `"desktop": {}`.
4. Check the rules: `db_list` on `cards` with `asLevel: "admin"` must return
   nothing.

## 3. Write the cards

One `db_write` call, `op: "set"`, path `cards/<slug-id>` (e.g.
`cards/hdfc-regalia`), fields as in `references/data-model.md`. Use `merge`
with `ifVersion` to change a card that already exists. Give each card an
`order` so the page lists them as the user does.

## 4. Import spends from Gmail (optional, needs the Gmail connector)

Follow `references/gmail-import.md`. In short:

1. Search alert emails since the last import (first time: about one billing
   cycle, ~35 days). Save results to a file (`_save_result_to_file`).
2. Read the full body only where the snippet hides the amount (HSBC alerts,
   due reminders, payment confirmations).
3. Write a `cards.json` map of last 4 digits → card id, then run:
   `python3 -I scripts/parse_alerts.py --cards cards.json --skip ids.txt <saved files>`
   (`ids.txt`: the expense ids already stored, from `db_list expenses`).
4. Alerts for a card the user didn't list: add that card (step 3), tell the
   user, then rerun.
5. Write the ops with `db_write`, at most 50 ops and 64 KB per call.
6. From due reminders and payment confirmations, write `statements/<cardId>__<YYYY-MM-DD>`
   docs (amount, paid, paidOn). The date is the statement date the page computes
   from the card's statement day.

Never import from OTP emails (not a confirmed spend), offers or promotions.
Imported spends start with empty `usedBy` and `purpose`, so they show under
"Needs tagging" for the user to fill in.

## 5. Hand over

Say in a few lines: what the page shows, how many cards and spends went in,
what you assumed (guessed statement days, categories from merchant names,
which last 4 digits map to which card), and which cards had no alert emails.
Then offer a daily scheduled sync. Do not paste the link if the app already
shows the artifact card.

## Rules

- Keep the data private: owner-only rules, never shared paths. Don't share the
  artifact unless the user asks.
- Store only the last 4 digits of a card.
- Mark guesses as guesses in the card's `notes` field.
- Re-imports must not duplicate: ids are `gm-<Gmail message id>`; skip ids that
  exist, because `set` would wipe the user's tags.
- Don't commit or publish anyone's real card data to a repo or a shared page.
