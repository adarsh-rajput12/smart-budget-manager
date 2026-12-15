"""Summaries, budget status and unusual-spend detection."""
from datetime import date, timedelta

import pandas as pd

import db


def summary(start, end):
    """Totals for a date range (inclusive)."""
    df = db.get_transactions(start=start, end=end)
    exp, inc = df[df.type == "expense"], df[df.type == "income"]
    top = exp.loc[exp.amount.idxmax()] if not exp.empty else None
    return {
        "spent": float(exp.amount.sum()),
        "received": float(inc.amount.sum()),
        "count": int(len(df)),
        "by_category": exp.groupby("category").amount.sum().sort_values(ascending=False),
        "top_expense": None if top is None else (top.description, float(top.amount)),
    }


def daily_summary(day=None):
    day = day or date.today()
    return summary(day, day)


def weekly_summary():
    today = date.today()
    return summary(today - timedelta(days=6), today)


def monthly_summary(year=None, month=None):
    today = date.today()
    year, month = year or today.year, month or today.month
    start = date(year, month, 1)
    end = (date(year + (month == 12), (month % 12) + 1, 1)) - timedelta(days=1)
    return summary(start, end)


def budget_status(year=None, month=None):
    """One row per budget: limit, spent, remaining, % used, alert level."""
    m = monthly_summary(year, month)
    budgets = db.get_budgets()
    rows = []
    for _, b in budgets.iterrows():
        spent = m["spent"] if b.category == "TOTAL" else float(m["by_category"].get(b.category, 0))
        pct = spent / b.monthly_limit * 100 if b.monthly_limit else 0
        level = "over" if pct >= 100 else "warning" if pct >= 80 else "ok"
        rows.append({"category": b.category, "limit": b.monthly_limit, "spent": spent,
                     "remaining": b.monthly_limit - spent, "pct": pct, "level": level})
    return pd.DataFrame(rows)


def unusual_expenses(factor=2.0, min_history=3):
    """Expenses bigger than `factor` x their category average (needs some history)."""
    df = db.get_transactions(type_="expense")
    if df.empty:
        return df
    stats = df.groupby("category").amount.agg(["mean", "count"])
    df = df.join(stats, on="category")
    flagged = df[(df["count"] >= min_history) & (df.amount > factor * df["mean"])]
    return flagged[["date", "description", "category", "amount", "mean"]].round(2)
