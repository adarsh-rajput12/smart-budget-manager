# 💰 Smart Budget Manager

A personal finance assistant built with Python and Streamlit. It imports your bank transactions, categorizes them automatically, tracks monthly budgets, and shows where your money goes, so you don't have to log every expense by hand.

Built for **State Bank of India (SBI)** statements and SMS alerts, and easy to adapt to other banks.

Add 2-3 screenshots here (blur any real figures):
![Dashboard](screenshots/dashboard.png)
![Budgets](screenshots/budgets.png)

## Features

- **Bank statement import**: upload an SBI statement (CSV or Excel). The header row is detected automatically, UPI merchant names are extracted from the narration, and duplicates are skipped, so re-uploading is safe.
- **SMS parsing**: paste bank SMS alerts and they are turned into transactions (amount, debit/credit, date, merchant, reference number). Payments that appear in both an SMS and a statement are not counted twice.
- **Automatic categorization**: keyword rules sort transactions into Food and Dining, Transportation, Shopping, Education, Entertainment, Healthcare, Bills and Utilities, and Other. Rules are easy to extend.
- **Dashboard**: income, expenses and recorded balance, a category pie chart and a daily spending trend, with date filters.
- **Budgets and alerts**: set a total monthly limit and per-category limits, with progress bars and warnings at 80% and 100%.
- **Reports**: daily, weekly and monthly summaries (spent, received, transaction count, top expense, category breakdown).
- **Unusual-spend detection**: flags expenses more than twice their category average.
- **Manual entry and editing**: add transactions by hand, search and filter, change categories, delete rows.

## Tech stack

Python · SQLite · Pandas · Streamlit · Plotly

## Getting started

```bash
git clone https://github.com/adarsh-rajput12/smart-budget-manager.git
cd smart-budget-manager
pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`. To try it without real data, upload `sample_sbi_statement.csv` in the **Import SBI Statement** tab, or paste the messages from `sample_sms.txt` in the **Paste SMS** tab. Both files contain fake data.

## Using your own data

1. Download your account statement from OnlineSBI or YONO as CSV or Excel (decrypt it first if it is password protected).
2. Open **Import SBI Statement**, upload it, and click **Import**.
3. For recent payments, copy the bank SMS alerts into **Paste SMS**.
4. Set budgets in the **Budgets** tab.

## Project structure

```
smart-budget/
├── app.py                    # Streamlit dashboard
├── db.py                     # SQLite layer, duplicate-proof inserts
├── importer.py               # SBI statement parser (CSV / Excel)
├── sms_parser.py             # SMS alert parser
├── categorizer.py            # Keyword-based categorization rules
├── reports.py                # Summaries, budget status, unusual spend
├── sample_sbi_statement.csv  # Fake sample data
└── sample_sms.txt            # Fake sample SMS messages
```

## Privacy

All data stays on your computer in a local SQLite file (`data/budget.db`). The app never asks for UPI PINs, OTPs or passwords, and it uses only statements and messages you provide yourself. The `data/` folder is excluded from Git, so your transactions are never uploaded.

## Customizing

- **Categories:** edit the `RULES` dictionary in `categorizer.py` to add your usual merchants.
- **Other banks:** adjust the column names in `importer.py` and the message patterns in `sms_parser.py`.

## Roadmap

- Android notification listener that sends payments to the app automatically
- Machine-learning categorizer that learns from manual corrections
- Zerodha holdings and P&L alongside everyday spending
- Budget suggestions based on past spending

## Note

Bank statement and SMS formats vary and can change. If a file or message is not recognized, the app reports it instead of guessing.
