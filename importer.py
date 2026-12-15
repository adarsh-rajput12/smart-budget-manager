"""Import State Bank of India (SBI) account statements (CSV / Excel).

SBI statements usually have a few lines of account info at the top, then a table with columns like:
Txn Date | Value Date | Description | Ref No./Cheque No. | Debit | Credit | Balance
The header row is auto-detected, so slightly different layouts still work.
"""
import csv
import io
import re

import pandas as pd

from categorizer import categorize
import db


def _find_header_row(raw):
    """Return the index of the row that looks like the table header."""
    for i, row in raw.iterrows():
        cells = [str(c).strip().lower() for c in row.tolist()]
        if any("date" in c for c in cells) and any("debit" in c for c in cells):
            return i
    raise ValueError("Could not find the header row (expected 'Date' and 'Debit' columns).")


def _read_raw(file):
    """Read CSV/Excel into a header-less DataFrame. CSV is parsed row by row because
    SBI files have a few short info lines on top, so the column count is not constant."""
    name = getattr(file, "name", str(file)).lower()
    if name.endswith((".xls", ".xlsx")):
        return pd.read_excel(file, header=None, dtype=str)
    content = file.read() if hasattr(file, "read") else open(file, "rb").read()
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(content)))
    width = max((len(r) for r in rows), default=0)
    return pd.DataFrame([r + [None] * (width - len(r)) for r in rows], dtype=object)


def _to_number(x):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return 0.0
    s = re.sub(r"[^\d.\-]", "", str(x))
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def clean_description(desc):
    """Turn 'TO TRANSFER-UPI/DR/512345678901/ZOMATO/YESB/zomato@yes' into 'UPI: ZOMATO'."""
    d = str(desc or "").strip()
    m = re.search(r"UPI/(?:DR|CR)/\d+/([^/]+)", d, flags=re.I)
    if m:
        return f"UPI: {m.group(1).strip()}"
    return re.sub(r"\s+", " ", d)


def import_sbi_statement(file):
    """Returns (added, duplicates, skipped)."""
    raw = _read_raw(file)
    h = _find_header_row(raw)
    df = raw.iloc[h + 1:].copy()
    df.columns = [str(c).strip().lower() for c in raw.iloc[h].tolist()]

    def col(*keys):
        for c in df.columns:
            if any(k in c for k in keys):
                return c
        return None

    c_date = col("txn date", "date")
    c_desc = col("description", "details", "narration", "particulars", "remarks")
    c_ref, c_dr, c_cr = col("ref", "cheque"), col("debit", "withdrawal"), col("credit", "deposit")
    missing = [n for n, c in [("date", c_date), ("description", c_desc),
                              ("debit", c_dr), ("credit", c_cr)] if c is None]
    if missing:
        raise ValueError(f"Could not find column(s) {missing}. Columns in your file: {list(df.columns)}")

    added = dup = skipped = 0
    for _, r in df.iterrows():
        date = pd.to_datetime(r[c_date], dayfirst=True, errors="coerce")
        if pd.isna(date):
            skipped += 1          # footer lines, blank rows, etc.
            continue
        debit, credit = _to_number(r[c_dr]), _to_number(r[c_cr])
        if debit > 0:
            type_, amount = "expense", debit
        elif credit > 0:
            type_, amount = "income", credit
        else:
            skipped += 1
            continue
        desc = clean_description(r[c_desc])
        ref = str(r[c_ref]) if c_ref and not pd.isna(r[c_ref]) else ""
        if db.exists_from_other_source(date.strftime("%Y-%m-%d"), amount, type_, desc, "sbi_statement"):
            dup += 1          # same transaction already added from an SMS
            continue
        ok = db.add_transaction(date.strftime("%Y-%m-%d"), amount, type_, desc,
                                categorize(desc, type_), source="sbi_statement", ref=ref)
        added += ok
        dup += (not ok)
    return added, dup, skipped