"""Parse bank / UPI transaction SMS text (SBI style) into transactions.

Typical messages it understands:
  Dear UPI user A/C X1234 debited by 250.0 on date 13Dec26 trf to ZOMATO Refno 612345678901 ...-SBI
  Dear UPI user A/C X1234 credited by Rs 5000.00 on date 03Dec26 trf from PAPA Refno 600100000003 -SBI
  Your A/C XXXXX451234 Credited INR 5,000.00 on 03/12/26 -Deposit by transfer from PAPA. Avl Bal ...
Bank SMS wording changes, so anything that can't be read is returned as 'unparsed'.
"""
import re
from datetime import date, datetime

import db
from categorizer import categorize

DEBIT_WORDS = r"debit(?:ed)?|withdrawn|spent|paid|purchase|sent"
CREDIT_WORDS = r"credit(?:ed)?|received|deposit(?:ed)?"


def _amount(text):
    m = re.search(rf"(?:{DEBIT_WORDS}|{CREDIT_WORDS})\s*(?:by|of|with|for)?\s*(?:rs\.?|inr|₹)?\s*"
                  r"([\d,]+(?:\.\d+)?)", text, flags=re.I)
    if not m:
        m = re.search(r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)", text, flags=re.I)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _type(text):
    d = re.search(rf"\b(?:{DEBIT_WORDS})\b", text, flags=re.I)
    c = re.search(rf"\b(?:{CREDIT_WORDS})\b", text, flags=re.I)
    if d and (not c or d.start() < c.start()):
        return "expense"
    if c:
        return "income"
    return None


def _date(text):
    m = re.search(r"\b(\d{1,2})[-\s]?([A-Za-z]{3})[-\s]?(\d{2,4})\b", text)
    if m:
        dd, mon, yy = m.groups()
        yy = int(yy) + (2000 if len(yy) == 2 else 0)
        try:
            return datetime.strptime(f"{dd} {mon.title()} {yy}", "%d %b %Y").date()
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", text)
    if m:
        dd, mm, yy = (int(x) for x in m.groups())
        yy += 2000 if yy < 100 else 0
        try:
            return date(yy, mm, dd)
        except ValueError:
            pass
    return date.today()


def _merchant(text):
    m = re.search(r"(?:trf|transfer)\s+(?:to|from)\s+(.+?)\s*(?:Ref|\.\s|\.$|If\s|Avl|-SBI|$)", text, flags=re.I)
    if not m:
        m = re.search(r"\b(?:to|from)\s+(?:VPA\s+)?([A-Za-z0-9@._& -]{2,40}?)(?:\s+Ref|\.\s|\.$|\s+on\s|$)",
                      text, flags=re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else "Unknown"


def _ref(text):
    m = re.search(r"ref\s*(?:no|num|number)?\.?\s*:?\s*(\d{6,})", text, flags=re.I)
    return m.group(1) if m else ""


def parse_sms(text):
    """Returns a dict (date, amount, type, description, ref) or None if it is not a transaction SMS."""
    text = re.sub(r"\s+", " ", text or "").strip()
    amount, type_ = _amount(text), _type(text)
    if not amount or not type_:
        return None
    return {"date": _date(text), "amount": amount, "type": type_,
            "description": f"UPI: {_merchant(text)}", "ref": _ref(text)}


def split_messages(blob):
    """Messages separated by blank lines; if not, one message per line."""
    chunks = [c.strip() for c in re.split(r"\n\s*\n", blob.strip()) if c.strip()]
    out = []
    for c in chunks:
        if parse_sms(c) and len(c.splitlines()) > 1 and all(parse_sms(l) for l in c.splitlines() if l.strip()):
            out.extend(l.strip() for l in c.splitlines() if l.strip())   # one SMS per line
        else:
            out.append(c)
    return out


def import_sms(blob):
    """Returns (added, duplicates, unparsed_messages)."""
    added = dup = 0
    unparsed = []
    for msg in split_messages(blob):
        t = parse_sms(msg)
        if not t:
            unparsed.append(msg)
            continue
        d = t["date"].strftime("%Y-%m-%d")
        if db.exists_from_other_source(d, t["amount"], t["type"], t["description"], "sms"):
            dup += 1      # already imported from a bank statement
            continue
        ok = db.add_transaction(d, t["amount"], t["type"], t["description"],
                                categorize(t["description"], t["type"]), source="sms", ref=t["ref"])
        added += ok
        dup += (not ok)
    return added, dup, unparsed
