# SpendCraft

SpendCraft is a personal expense-tracking application built with **Python, Flask, SQLite and a browser-based interface**. It helps you record spending, organise transactions, set budgets, review analytics and track credit-card expenses. It also includes **Clarry**, an optional AI assistant powered by Groq.

> **Important:** SpendCraft is a manually maintained personal tracker. You enter your expenses yourself. It does not connect to banks, import statements automatically, or synchronise card transactions with card issuers.

## Features

- **Dashboard** — review spending summaries, budget indicators and recent activity.
- **Transactions** — add, edit, search and delete expenses; categorise spending and choose a payment method.
- **Budgets** — set and review category-level monthly budgets.
- **Analytics** — explore monthly trends, category breakdowns, daily spending and top expenses.
- **Credit Cards** — add cards and monthly limits, review card-related spending, and filter transactions by card. The Credit Cards page is read-only for transaction assignments; change a transaction's assigned card from the Transactions page.
- **Clarry AI assistant (optional)** — ask questions about recorded expenses and budgets, and use supported chatbot workflows. Requires a Groq API key and an internet connection.

## Screens and workflow

1. Add your expenses from **Transactions**. Enter the amount, date, category and payment method.
2. If the payment method is **Credit Card**, assign the relevant saved card on the Transactions page.
3. Add your cards and monthly limits from **Credit Cards**.
4. Use the Credit Cards page to review spending by card. Its transaction list shows which card paid for each expense but does not allow reassignment.
5. Set monthly category budgets and review the dashboard and analytics.
6. Optionally configure Clarry to ask questions about the data you have entered.

## Requirements

- Python **3.12** is recommended (the desktop packaging script targets Python 3.12).
- Windows, macOS or Linux for the browser-based application.
- Internet access is required for Clarry and for installing Python dependencies. The expense tracker itself stores data locally.
- A Groq API key is optional and only needed for Clarry.

## Run locally

### 1. Get the source

```bash
git clone https://github.com/<your-username>/<your-repository>.git
cd SpendCraft
```

Alternatively, download and extract the repository ZIP, then open a terminal in the `SpendCraft` project folder.

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Clarry (optional)

Copy `.env.example` to `.env` and add your Groq API key:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

You can also configure the key through the application's local Settings interface. **Never commit `.env`, API keys or other credentials to GitHub.**

Without a Groq key, the expense-tracking, budgets and analytics features can still be used; Clarry will not be available.

### 5. Start SpendCraft

```bash
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

On first launch, SpendCraft creates its SQLite database automatically. Your browser-based database is stored locally as `expenses.db` in the project directory. The file is excluded from Git by `.gitignore`.

## Optional desktop application

SpendCraft includes a `desktop.py` launcher that opens the local Flask application in a native window using pywebview.

Install the desktop dependencies:

```bash
pip install -r requirements-desktop.txt
```

Then launch:

```bash
python desktop.py
```

On Windows, the Microsoft Edge WebView2 Runtime may be required. The `build.sh` script contains the project's Windows and macOS packaging workflow and requires the platform-specific build tools used by that script.

The desktop launcher stores its application data in the operating system's per-user application-data directory rather than inside the source folder.

## Data storage and privacy

- SpendCraft uses SQLite for local expense and credit-card data.
- The browser version creates `expenses.db` beside the application source.
- The desktop version uses a per-user application-data directory.
- Local settings such as the display name and saved Groq key are stored locally.
- Do not upload your database, `.env` file, saved API key, logs or personal financial records to a public repository.
- This project is intended for local personal use. It is not a hosted multi-user financial service, and it does not provide bank-grade account synchronisation or a managed cloud backup.

## Limitations

- **Manual entry:** you must add expenses yourself. There is no automatic bank, UPI, bank-statement or credit-card transaction import.
- **No issuer synchronisation:** card balances, statements, due dates and payments are not fetched from banks or card providers.
- **Local data:** the standard setup stores data on your device. Back up your database securely; uninstalling or deleting local application data may remove your records.
- **AI assistant:** Clarry depends on Groq availability, a valid API key and an internet connection. AI responses can be inaccurate; verify financial figures against the recorded transactions.
- **Single-user design:** the local application is designed for one person's use on their device. Do not expose the Flask development server to the public internet.
- **Not financial advice:** SpendCraft is an organisational tool, not a financial adviser or a substitute for professional financial advice.

## Project structure

```text
SpendCraft/
├── app.py                    # Flask application and API routes
├── database.py               # SQLite database operations
├── analytics.py              # Spending analytics
├── credit_cards.py           # Credit-card management and API
├── local_settings.py         # Local preferences and Groq key settings
├── desktop.py                # Optional native desktop launcher
├── auth.py                   # Supabase token-verification helpers (not enabled by default)
├── chatbot/
│   ├── config.py              # Groq model configuration
│   ├── graph.py               # Clarry LangGraph workflow
│   ├── tools.py               # Chatbot tools
│   ├── advanced_analytics.py  # Advanced analytics support
│   ├── memory.py
│   ├── safety.py
│   └── status.py
├── static/                    # Frontend JavaScript, fonts and app icons
├── templates/
│   └── index.html             # Main application interface
├── tests/                     # All automated tests (kept out of the application root)
├── requirements.txt
├── requirements-desktop.txt
└── .env.example
```

## Tests

All automated tests are kept together in the `tests/` directory (26 test modules). Install the development dependencies (including `pytest`) with:

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt
pytest
```

To run a specific test file, use its path inside `tests/`, for example:

```bash
pytest tests/test_analytics_layer.py

# Run the budget-query tests
pytest tests/test_budget_query_node.py tests/test_budget_query_node_legacy.py
```

Some tests exercise chatbot graph behaviour and may require additional configuration or isolation from personal data. Do not run tests against a database containing real expenses. The standalone Groq connectivity check is intentionally not included in the default test run because it makes a live API request.

## Security notes

- Keep all API keys private and rotate any key that has accidentally been committed or shared.
- Keep local databases and user settings out of version control.
- Run the app on localhost only. Do not deploy this local personal application as a public service without first implementing and reviewing authentication, authorisation, per-user data isolation, CSRF protections, deployment configuration and production operations.

## Licence

This project is distributed under the MIT License. See [LICENSE](LICENSE).
