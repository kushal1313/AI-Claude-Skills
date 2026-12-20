# Data model

The page reads three collections from the artifact's database. All three are
owner-only (`read` and `write` at `owner`).

## `cards/<id>`

`<id>` is a short slug you choose (`hdfc-regalia`, `amex-platinum-travel`).
The page makes random ids for cards added from its own form.

| Field | Type | Notes |
|---|---|---|
| `name` | string | Shown everywhere. Required. |
| `bank` | string | |
| `last4` | string | 4 digits or `""`. Never more. |
| `limit` | number or null | Credit limit in ₹. |
| `statementDay` | 1–31 or null | Day the statement is generated. Without it the card shows "Not set" and no bill. |
| `dueDay` | 1–31 or null | Payment due day. If null, due = statement + 20 days. If `dueDay` ≤ `statementDay`, the due date falls in the next month. |
| `notes` | string | Short; mark guesses here. |
| `order` | number | Sort order on the page. |
| `milestone` | object or null | `{target, start: "YYYY-MM-DD", baseline, baselineAsOf: "YYYY-MM-DD"}`. Progress = baseline + logged spends after `baselineAsOf`, within one year from `start`. |

## `expenses/<id>`

Ids: `gm-<Gmail message id>` for imported spends, random for ones typed on the page.

| Field | Type | Notes |
|---|---|---|
| `cardId` | string | A `cards` id. |
| `amount` | number | ₹, two decimals at most. |
| `date` | "YYYY-MM-DD" | Local date of the spend. |
| `merchant` | string | |
| `category` | string | One of: Food & dining, Groceries, Shopping, Travel, Fuel, Bills & utilities, Rent, Entertainment, Health, Education, Business, Other. |
| `usedBy` | string | Who used the card. Empty = needs tagging. |
| `purpose` | string | What it was for. Empty = needs tagging. |
| `source` | "gmail" or "manual" | Imported rows show a "from email" tag. |
| `createdAt` | number | ms since epoch; tie-break for sorting. |

## `statements/<cardId>__<YYYY-MM-DD>`

One per card per statement date; only needed when the bill differs from the
logged spends, or once it is paid.

| Field | Type | Notes |
|---|---|---|
| `cardId` | string | |
| `amount` | number or null | Overrides the logged total for that bill. |
| `paid` | boolean | |
| `paidOn` | "YYYY-MM-DD" or null | |

## How the page works out a bill

For a card with statement day S, the latest statement date is the most recent
day S on or before today (clamped to the month's last day). That statement's
bill covers spends after the previous statement date up to and including this
one. Spends after it are "unbilled". The bill amount is the `statements`
override if one exists, otherwise the logged total.
