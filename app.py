"""Smart Budget Manager - Streamlit dashboard.  Run:  streamlit run app.py"""
import time
from datetime import date

import plotly.express as px
import streamlit as st

import db
import importer
import reports
import sms_parser
from categorizer import CATEGORIES, categorize

st.set_page_config(page_title="Smart Budget Manager", page_icon="💰", layout="wide")
db.init_db()

st.title("💰 Smart Budget Manager")
tab_dash, tab_txn, tab_import, tab_sms, tab_budget, tab_reports = st.tabs(
    ["Dashboard", "Transactions", "Import SBI Statement", "Paste SMS", "Budgets", "Reports"]
)

# ---------------- Sidebar: add transaction ----------------
with st.sidebar:
    st.header("➕ Add transaction")
    with st.form("add_txn", clear_on_submit=True):
        d = st.date_input("Date", date.today())
        t = st.radio("Type", ["expense", "income"], horizontal=True)
        amt = st.number_input("Amount (₹)", min_value=0.0, step=10.0)
        desc = st.text_input("Description")
        cat = st.selectbox("Category (auto if left on Auto)", ["Auto"] + CATEGORIES)
        if st.form_submit_button("Save"):
            if amt <= 0:
                st.error("Enter an amount above 0.")
            else:
                final_cat = categorize(desc, t) if cat == "Auto" else cat
                ok = db.add_transaction(d, amt, t, desc, final_cat,
                                        ref=str(time.time_ns()))  # unique, so manual entries never dedupe
                st.success(f"Saved under {final_cat}" if ok else "Duplicate skipped")

# ---------------- Dashboard ----------------
with tab_dash:
    all_tx = db.get_transactions()
    if all_tx.empty:
        first_day, last_day = date.today().replace(day=1), date.today()
    else:  # default range covers everything you have imported
        first_day = date.fromisoformat(all_tx.date.min())
        last_day = max(date.today(), date.fromisoformat(all_tx.date.max()))
    c1, c2 = st.columns(2)
    start = c1.date_input("From", first_day, key="d_from")
    end = c2.date_input("To", last_day, key="d_to")
    df = db.get_transactions(start=start, end=end)

    income = df[df.type == "income"].amount.sum()
    expense = df[df.type == "expense"].amount.sum()
    m1, m2, m3 = st.columns(3)
    m1.metric("Income", f"₹{income:,.0f}")
    m2.metric("Expenses", f"₹{expense:,.0f}")
    m3.metric("Balance (recorded)", f"₹{income - expense:,.0f}")

    exp = df[df.type == "expense"]
    if exp.empty:
        st.info("No expenses in this range yet. Add one or import a statement.")
    else:
        l, r = st.columns(2)
        pie = px.pie(exp, names="category", values="amount", title="Spending by category", hole=0.4)
        l.plotly_chart(pie, use_container_width=True)
        daily = exp.groupby("date", as_index=False).amount.sum()
        line = px.line(daily, x="date", y="amount", markers=True, title="Daily spending")
        r.plotly_chart(line, use_container_width=True)

# ---------------- Transactions ----------------
with tab_txn:
    f1, f2, f3 = st.columns(3)
    s_cat = f1.selectbox("Category", ["All"] + CATEGORIES)
    s_type = f2.selectbox("Type", ["All", "expense", "income"])
    s_text = f3.text_input("Search description")
    tx = db.get_transactions(category=s_cat, type_=s_type, search=s_text)
    st.dataframe(tx.drop(columns=["hash"]), use_container_width=True, hide_index=True)

    if not tx.empty:
        st.subheader("Edit / delete")
        e1, e2, e3, e4 = st.columns(4)
        tid = e1.number_input("Transaction id", min_value=1, step=1)
        new_cat = e2.selectbox("New category", CATEGORIES, key="newcat")
        if e3.button("Update category"):
            db.update_category(int(tid), new_cat); st.rerun()
        if e4.button("Delete", type="primary"):
            db.delete_transaction(int(tid)); st.rerun()

# ---------------- Import ----------------
with tab_import:
    st.write("Download your statement from **OnlineSBI / YONO** as CSV or Excel, then upload it here. "
             "Duplicates are skipped automatically, so re-uploading is safe.")
    if st.session_state.get("import_msg"):
        kind, text = st.session_state.pop("import_msg")
        (st.success if kind == "ok" else st.error)(text)
    up = st.file_uploader("SBI statement", type=["csv", "xls", "xlsx"])
    if up and st.button("Import"):
        try:
            added, dup, skipped = importer.import_sbi_statement(up)
            st.session_state["import_msg"] = (
                "ok", f"Added {added} • Duplicates skipped {dup} • Non-transaction rows ignored {skipped}")
        except Exception as e:
            st.session_state["import_msg"] = ("err", f"Import failed: {e}")
        st.rerun()  # redraw so the Dashboard shows the new data straight away

# ---------------- Paste SMS ----------------
with tab_sms:
    st.write("Paste one or more bank SMS messages (separate messages with a blank line, or put one per line).")
    if st.session_state.get("sms_msg"):
        kind, text = st.session_state.pop("sms_msg")
        (st.success if kind == "ok" else st.warning)(text)
    blob = st.text_area("SMS text", height=200,
                        placeholder="Dear UPI user A/C X1234 debited by 250.0 on date 13Dec26 "
                                    "trf to ZOMATO Refno 612345678901 -SBI")
    if st.button("Parse and save", key="sms_btn") and blob.strip():
        added, dup, unparsed = sms_parser.import_sms(blob)
        msg = f"Added {added} • Duplicates skipped {dup}"
        if unparsed:
            msg += f" • Could not read {len(unparsed)} message(s): " + " | ".join(m[:70] for m in unparsed)
        st.session_state["sms_msg"] = ("ok" if not unparsed else "warn", msg)
        st.rerun()

# ---------------- Budgets ----------------
with tab_budget:
    b1, b2, b3 = st.columns([2, 2, 1])
    b_cat = b1.selectbox("Category", ["TOTAL"] + CATEGORIES[:-1], key="b_cat")
    b_lim = b2.number_input("Monthly limit (₹)", min_value=0.0, step=500.0)
    if b3.button("Set budget"):
        db.set_budget(b_cat, b_lim); st.rerun()

    status = reports.budget_status()
    if status.empty:
        st.info("No budgets set. Add a TOTAL budget to start.")
    for _, row in status.iterrows():
        st.write(f"**{row.category}**: ₹{row.spent:,.0f} of ₹{row.limit:,.0f} ({row.pct:.0f}%)")
        st.progress(min(row.pct / 100, 1.0))
        if row.level == "over":
            st.error(f"Over budget by ₹{-row.remaining:,.0f}")
        elif row.level == "warning":
            st.warning(f"Close to the limit: ₹{row.remaining:,.0f} left")

# ---------------- Reports ----------------
with tab_reports:
    which = st.radio("Period", ["Today", "Last 7 days", "This month"], horizontal=True)
    s = {"Today": reports.daily_summary, "Last 7 days": reports.weekly_summary,
         "This month": reports.monthly_summary}[which]()
    r1, r2, r3 = st.columns(3)
    r1.metric("Spent", f"₹{s['spent']:,.0f}")
    r2.metric("Received", f"₹{s['received']:,.0f}")
    r3.metric("Transactions", s["count"])
    if s["top_expense"]:
        st.write(f"Highest expense: **{s['top_expense'][0]}** (₹{s['top_expense'][1]:,.0f})")
    if not s["by_category"].empty:
        st.bar_chart(s["by_category"])

    st.subheader("⚠️ Unusual expenses")
    odd = reports.unusual_expenses()
    if odd.empty:
        st.caption("Nothing unusual found (needs a few transactions per category).")
    else:
        st.dataframe(odd, use_container_width=True, hide_index=True)