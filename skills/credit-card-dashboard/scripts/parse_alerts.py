#!/usr/bin/env python3
"""Turn Indian bank credit-card alert emails into dashboard expense writes.

Input : a Gmail search_threads result saved to a JSON file (the `threads` list,
        each with `messages` carrying `id`, `snippet`, `internalDate`), and/or a
        JSON list of full messages ({id, plaintextBody|snippet, internalDate}).
Config: a JSON map from card last-4 digits to the dashboard card id, e.g.
        {"1111": "yes-bank", "2222": "rbl-play"}
Output: a JSON list of db_write ops (op "set", path "expenses/gm-<messageId>"),
        printed to stdout, plus a summary on stderr. Unmatched alerts are listed
        on stderr so you can add their card first.

Usage:
  python3 -I parse_alerts.py --cards cards.json results.json [more.json ...]
  python3 -I parse_alerts.py --cards cards.json --skip existing_ids.txt results.json

The ids are stable (gm-<Gmail message id>), so running it twice never
duplicates an expense: pass the ids already stored with --skip, or just
let `set` overwrite (which would also wipe tags, so prefer --skip).
"""
import argparse, json, re, sys
from datetime import datetime

AMT = r"(?:INR|Rs\.?|₹)\s?([\d,]+(?:\.\d{1,2})?)"

# Each pattern must capture: amount, last4, merchant, date. Order: (regex, field order, date format)
PATTERNS = [
    # YES BANK: INR 20.00 has been spent on your YES BANK Credit Card ending with 1111 at UPI_X on 15-11-2026
    (re.compile(AMT + r" has been spent on your .*?Credit Card ending with (\d{4}) at (.+?) on (\d{2}-\d{2}-\d{4})", re.I),
     ("amt", "last4", "merch", "date"), "%d-%m-%Y"),
    # RBL: INR243.22 spent at PAY*BOOKMYSHOW COM on RBL Bank credit card (2222) on 20-11-2026
    (re.compile(AMT + r" spent at (.+?) on .*?credit card \((\d{4})\) on (\d{2}-\d{2}-\d{4})", re.I),
     ("amt", "merch", "last4", "date"), "%d-%m-%Y"),
    # SBI Card: Rs.22999.00 spent on your SBI Credit Card ending 3333 at LOTMOBILES on 06/12/26
    (re.compile(AMT + r" spent on your .*?Credit Card ending (\d{4}) at (.+?) on (\d{2}/\d{2}/\d{2})", re.I),
     ("amt", "last4", "merch", "date"), "%d/%m/%y"),
    # ICICI: Credit Card XX4444 has been used for a transaction of INR 606.50 on Dec 06, 2026 ... Info: AMAZON PAY
    (re.compile(r"Credit Card XX(\d{4}) has been used for a transaction of " + AMT + r" on (\w{3} \d{2}, \d{4}).*?Info: (.+?)\.", re.I),
     ("last4", "amt", "date", "merch"), "%b %d, %Y"),
    # HSBC: Credit Card xx5555 was used for a transaction of INR 24075.00 at CLEARTRIP on 29/11/26
    (re.compile(r"Credit Card xx(\d{4}) was used for a transaction of " + AMT + r" at (.+?) on (\d{2}/\d{2}/\d{2})", re.I),
     ("last4", "amt", "merch", "date"), "%d/%m/%y"),
    # HDFC: Rs. 1880.44 has been debited from your HDFC Bank Credit Card ending 6666 towards GST on 20 Dec, 2026
    (re.compile(AMT + r" has been debited from your .*?Credit Card ending (\d{4}) towards (.+?) on (\d{1,2} \w{3}, \d{4})", re.I),
     ("amt", "last4", "merch", "date"), "%d %b, %Y"),
]

SKIP = re.compile(r"one[- ]time password|\bOTP\b|declined|reversal|refund", re.I)

CATEGORY_RULES = [
    (r"PETRO|PUMP|FUEL|SERVICE STA|HPCL|IOCL|BPCL|\bFS\b", "Fuel"),
    (r"SWIGGY|ZOMATO|DINING|RESTAURANT|CAFE|TIFFEN|PAKODA|FOODS|BAKERY|COOL", "Food & dining"),
    (r"GROCERY|PROVISION|MART|BIGBASKET|BLINKIT|ZEPTO|TRADERS|SUPERMARKET", "Groceries"),
    (r"CLEARTRIP|MAKEMYTRIP|REDBUS|IRCTC|INDIGO|AIR ?INDIA|UBER|OLA|GOIBIBO|AGODA", "Travel"),
    (r"BOOKMYSHOW|PVR|INOX|NETFLIX|SPOTIFY|HOTSTAR", "Entertainment"),
    (r"AMAZON|FLIPKART|MYNTRA|MOBILES|CROMA|RELIANCE DIGITAL|AJIO", "Shopping"),
    (r"GOODS AND SERVICES TAX|\bGST\b", "Business"),
    (r"ELECTRICITY|BESCOM|APSPDCL|AIRTEL|JIO|BROADBAND|GAS", "Bills & utilities"),
    (r"PHARMA|APOLLO|HOSPITAL|CLINIC|MEDPLUS", "Health"),
]

def category(merchant):
    for rx, cat in CATEGORY_RULES:
        if re.search(rx, merchant, re.I):
            return cat
    return "Other"

def clean_merchant(m):
    m = re.sub(r"^(UPI_|PAY\*|ING\*|PYU\*)", "", m.strip(), flags=re.I)
    m = re.sub(r"\s+", " ", m).strip(" .")
    return m.title() if m.isupper() else m

def messages(paths):
    for p in paths:
        data = json.load(open(p))
        if isinstance(data, dict) and "threads" in data:
            for t in data["threads"]:
                for m in t.get("messages", []):
                    yield m
        elif isinstance(data, list):
            yield from data
        elif isinstance(data, dict):
            yield data

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True, help="JSON map of last4 -> card id")
    ap.add_argument("--skip", help="text file of expense ids already stored, one per line")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    cards = json.load(open(a.cards))
    skip = set(open(a.skip).read().split()) if a.skip else set()
    ops, seen, unmatched = [], set(), []
    for m in messages(a.files):
        mid = m.get("id")
        text = (m.get("plaintextBody") or m.get("snippet") or "").replace("\n", " ")
        if not mid or mid in seen or SKIP.search(text):
            continue
        for rx, order, fmt in PATTERNS:
            x = rx.search(text)
            if not x:
                continue
            f = dict(zip(order, x.groups()))
            seen.add(mid)
            card = cards.get(f["last4"])
            if not card:
                unmatched.append(f"··{f['last4']} {f['amt']} {f['merch'][:30]}")
                break
            path = "expenses/gm-" + mid
            if path.split("/")[1] in skip:
                break
            upi = f["merch"].upper().startswith("UPI_")
            merch = clean_merchant(f["merch"])
            ops.append({"op": "set", "path": path, "data": {
                "cardId": card,
                "amount": round(float(f["amt"].replace(",", "")), 2),
                "date": datetime.strptime(f["date"], fmt).strftime("%Y-%m-%d"),
                "merchant": ("UPI: " if upi else "") + merch,
                "category": category(f["merch"]),
                "usedBy": "", "purpose": "", "source": "gmail",
                "createdAt": int(m.get("internalDate") or 0)}})
            break
    print(json.dumps(ops))
    total = sum(o["data"]["amount"] for o in ops)
    print(f"{len(ops)} expenses, total {total:,.2f}", file=sys.stderr)
    for u in unmatched:
        print("no card for", u, file=sys.stderr)

if __name__ == "__main__":
    main()
