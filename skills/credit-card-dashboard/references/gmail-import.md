# Importing spends from Gmail

## Search

Run both searches, each with `pageSize: 50` and `_save_result_to_file: true`,
replacing the date with the last import date (first time: ~35 days ago).
Page with `pageToken` if `nextPageToken` comes back.

```
after:YYYY/MM/DD ("credit card" (spent OR transaction OR debited OR "used for" OR purchase)) -subject:offer -category:promotions
```

```
after:YYYY/MM/DD (from:americanexpress OR from:aexp OR from:scapia OR from:federalbank OR from:indusind OR from:axisbank OR from:axis.bank OR from:icici OR from:hdfcbank OR from:hsbc OR from:sbicard OR from:rbl OR from:bobcard OR from:yes.bank) -subject:(statement OR OTP OR offer OR "one-time")
```

List what came back before parsing:

```bash
jq -r '.threads[].messages[] | [.date[0:16], .sender, .subject[0:60], .snippet[0:200]] | @tsv' <file> | sort
```

## What each bank sends

| Bank | Alert sender | What the snippet holds | Read full body? |
|---|---|---|---|
| YES BANK | alerts@yes.bank.in | amount, last 4, `UPI_<payee>`, date | No |
| RBL | RBLAlerts@rbl.bank.in | amount, merchant, (last 4), date | No |
| SBI Card | onlinesbicard@sbicard.com | amount, last 4, merchant, dd/mm/yy | No |
| ICICI | credit_cards@icici.bank.in | last 4, amount, date, "Info: merchant" | No |
| HDFC | alerts@hdfcbank.bank.in | amount, last 4, "towards" merchant, date | No |
| HSBC | hsbc@hsbc.bank.in | nothing useful | Yes: `get_message` |
| Amex | communication.americanexpress.co.in | due reminders and payment receipts only | Yes, for amount and due date |

Banks that often send no per-spend email: Axis, IndusInd, Scapia (Federal),
ICICI Sapphiro. Their spends must be typed on the page or set as the bill amount.

## Skip

- OTP emails ("One-Time Password", "OTP"): the spend may not have gone through.
- Offers, promotions, eligibility and loan mails.
- Savings-account UPI debits (they are not card spends), unless the user asks.

## Bills and payments

- **Due reminders** (HSBC "Reminder: Payment due", Amex "Payment due reminder")
  give the total due and due date. Write a `statements` doc with `amount`, and
  set the card's `dueDay` if it is missing.
- **Payment confirmations** (Amex "Payment received", CRED "bill payment was
  successful", SBI Unipay) mark a bill paid: set `paid: true, paidOn`.
- **Statement emails** (SBI "Monthly Statement", HSBC "Credit Card statement")
  arrive a day after the statement date: use them to set `statementDay`. Their
  PDFs are password-protected, so don't try to read them.

## Write

```bash
python3 -I scripts/parse_alerts.py --cards cards.json --skip ids.txt search1.txt search2.txt > ops.json
jq length ops.json
```

`ids.txt` comes from `db_list` on `expenses` (one id per line). Send `ops.json`
to `db_write` in chunks of 50 ops. Add a pattern to `PATTERNS` in the script
for any bank whose wording it doesn't match yet, and test it on
`scripts/sample_alerts.json`.
