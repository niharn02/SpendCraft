# SpendCraft

**SpendCraft** is a personal expense-tracking and analytics application
built with **Python, Flask, SQLite and a browser-based interface**. It
helps you record spending, organise transactions, set budgets, review
financial patterns and track credit-card expenses.

It also includes **Clarry**, an optional AI assistant powered by Groq
that helps users explore their recorded expenses and budgets.

> **Important:** SpendCraft is a manually maintained personal expense
> tracker. You need to enter your expenses yourself. It does not connect
> to banks, automatically import statements or synchronise transactions
> with card issuers.

## Features

-   **Dashboard** --- Review spending summaries, budget indicators and
    recent activity.
-   **Transactions** --- Add, edit, search and delete expenses;
    categorise spending and select payment methods.
-   **Budgets** --- Set and review category-level monthly budgets.
-   **Analytics** --- Explore monthly trends, category breakdowns, daily
    spending and top expenses.
-   **Credit Cards** --- Add cards and monthly limits, review
    card-related spending and filter transactions by card. The Credit
    Cards page displays transaction assignments in read-only mode.
    Reassign a card from the Transactions page.
-   **Clarry AI Assistant (Optional)** --- Ask questions about recorded
    expenses and budgets and use supported chatbot workflows. Requires a
    Groq API key and an internet connection.

## How SpendCraft Works

SpendCraft follows a local application architecture in which the
browser-based frontend communicates with a Flask backend through API
endpoints. The backend handles application logic, validates requests and
interacts with the SQLite database.

### 1. Expense Management

-   Users manually enter expenses through the Transactions interface.
-   Expense details include the name, amount, category, date, payment
    method and optional notes.
-   The backend validates submitted information before storing it.
-   Expenses can subsequently be searched, filtered, updated or deleted.
-   Credit-card expenses can be associated with a saved card.

### 2. Budget Management

-   Users create and manage monthly category budgets.
-   Each category has a separate monthly budget allocation.
-   SpendCraft retrieves recorded expenses and compares them against the
    corresponding budget allocations.
-   Budget summaries and utilisation indicators are displayed on the
    Dashboard and Budget pages.

### 3. Analytics and Dashboard

The analytics functionality retrieves recorded expense information and
processes it to generate:

-   Total and average spending.
-   Category-wise spending breakdowns.
-   Daily and weekly spending summaries.
-   Monthly spending trends and comparisons.
-   Top expenses and payment-method summaries.
-   Budget utilisation and spending insights.

The Dashboard presents important spending and budget information in a
consolidated view.

### 4. Clarry AI Assistant

Clarry provides a conversational interface for interacting with recorded
financial information.

Its workflow uses LangChain and LangGraph to interpret requests and
coordinate the appropriate operations.

The general workflow is:

1.  The user submits a question or supported expense-management request.
2.  The chatbot identifies the user's intent.
3.  The request is routed to the relevant analytics, transaction or
    budget workflow.
4.  The required information is retrieved from the existing database
    through controlled tools.
5.  The results are processed and presented in a conversational
    response.

For supported write operations, such as adding an expense or changing a
budget, the workflow requires explicit user approval before executing
the operation.

Clarry also includes financial-advice safety boundaries. It is intended
to provide factual information about recorded expenses and budgets, not
personal investment or financial recommendations.

## Application Architecture

SpendCraft uses the following components:

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  Frontend                            Browser-based interface built with
                                      HTML, CSS and JavaScript

  Flask                               Backend application, routing and
                                      API endpoints

  SQLite                              Local storage for expenses,
                                      categories and budgets

  Analytics module                    Spending calculations, summaries
                                      and comparisons

  Credit Card module                  Credit-card management and expense
                                      associations

  Local Settings                      Local application preferences and
                                      configuration

  LangChain                           LLM integration and chatbot tools

  LangGraph                           Chatbot workflow orchestration

  Groq                                LLM provider used by Clarry
  -----------------------------------------------------------------------

### High-Level Architecture Flow

``` mermaid
flowchart TD
    A[User] --> B[SpendCraft Frontend]
    B --> C[Flask Backend]
    C --> D[Expense Management]
    C --> E[Budget Management]
    C --> F[Credit Card Management]
    C --> G[Analytics Module]
    C --> H[Clarry AI Assistant]
    D --> I[(SQLite Database)]
    E --> I
    F --> I
    G --> I
    H --> J[LangGraph Workflow]
    J --> K[Intent Classification]
    K --> L[Financial Safety Checks]
    L --> M[Chatbot Tools]
    M --> I
    M --> N[Groq LLM]
    I --> O[Processed Results]
    G --> O
    N --> O
    O --> B
    B --> P[Dashboard and User Insights]
```

## Application Workflow

1.  Add your expenses from the **Transactions** page. Enter the amount,
    date, category and payment method.
2.  If the payment method is **Credit Card**, assign the relevant saved
    card from the Transactions page.
3.  Add your credit cards and monthly limits from the **Credit Cards**
    page.
4.  Review spending by card. The Credit Cards page displays assigned
    cards but does not allow transaction reassignment.
5.  Set monthly category budgets and review your spending through the
    Dashboard and Analytics pages.
6.  Optionally configure Clarry to ask questions about the financial
    information you have entered.

## Clarry Chatbot Workflow

The following flowchart illustrates the main stages of Clarry's
request-handling process.

``` mermaid
flowchart TD
    A[User submits a message] --> B[LangGraph Chatbot Workflow]
    B --> C[Intent Classification]
    C --> D{Identify request type}
    D -->|Analytics| E[Analytics Workflow]
    D -->|Transaction Query| F[Transaction Workflow]
    D -->|Budget Query| G[Budget Workflow]
    D -->|Write Operation| H[Expense or Budget Update Workflow]
    E --> I[Retrieve and Process Data]
    F --> I
    G --> I
    H --> J[Collect Required Details]
    J --> K[Present Proposed Change]
    K --> L{User Approval?}
    L -->|Yes| M[Execute Approved Operation]
    L -->|No| N[Cancel Operation]
    M --> O[(SQLite Database)]
    I --> O
    O --> P[Prepare Response]
    N --> P
    P --> S[Return Response to User]
    C --> Q[Financial Safety Checks]
    Q --> R[Handle Unsupported Advice Requests]
    R --> S
```

The chatbot uses controlled tools to interact with application data. It
does not independently access bank accounts or external financial
records.

## Installation and Setup

### 1. Clone the Repository

``` bash
git clone https://github.com/niharn02/SpendCraft.git
cd SpendCraft
```

Alternatively, download the repository ZIP and extract it to your
preferred location.

### 2. Create a Virtual Environment

**Windows (PowerShell):**

``` powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

``` bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

``` bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Clarry (Optional)

To enable the AI assistant, create a `.env` file using `.env.example` as
a reference and add your Groq API key:

``` env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

You can also configure the API key through the application's local
Settings interface.

Without a Groq API key, the expense-tracking, budgeting and analytics
features can still be used, but Clarry will not be available.

**Security:** Never commit your `.env` file, API keys or other
credentials to GitHub.

### 5. Run SpendCraft

``` bash
python app.py
```

Open the following address in your browser:

``` text
http://127.0.0.1:5000
```

On first launch, SpendCraft automatically creates its SQLite database.

The browser-based application's database is stored locally as
`expenses.db` in the project directory. This file is excluded from Git
using `.gitignore`.

## Optional Desktop Application

SpendCraft also includes an optional `desktop.py` launcher that opens
the local Flask application inside a native desktop window using
**pywebview**.

To install the desktop dependencies:

``` bash
pip install -r requirements-desktop.txt
```

Launch the desktop application:

``` bash
python desktop.py
```

The desktop launcher:

-   Opens SpendCraft in a native application window.
-   Runs the Flask application locally.
-   Stores application data in the operating system's per-user
    application-data directory.
-   Supports a single-instance launch mechanism on Windows.

On Windows, the Microsoft Edge WebView2 Runtime may be required.

## Data Storage and Privacy

-   SpendCraft uses SQLite for local expense and credit-card data.
-   The browser version stores its database in the project directory.
-   The desktop version uses a per-user application-data directory.
-   Local settings, including the display name and saved Groq API key,
    are stored locally.
-   Your expense records are not automatically synchronised with a cloud
    service.
-   Keep your database, API keys, logs and personal financial records
    private.

**Important:** Back up your database securely. Deleting your local
application data or database may permanently remove your recorded
expenses.

## Limitations

SpendCraft is designed as a personal expense-tracking application. It
has the following limitations:

-   **Manual Expense Entry:** Users must enter their expenses
    themselves. There is no automatic expense tracking or bank
    transaction import.
-   **No Bank Integration:** SpendCraft does not connect directly to
    banks, UPI applications or financial institutions.
-   **No Automatic Statement Import:** Bank statements and credit-card
    statements are not automatically imported or synchronised.
-   **No Real-Time Balance Verification:** Credit-card balances,
    outstanding amounts, due dates and payments are not fetched from
    card providers.
-   **Local Data Storage:** The standard application stores financial
    records locally on the user's device. Users are responsible for
    maintaining backups.
-   **AI Assistant Dependency:** Clarry requires a valid Groq API key
    and an internet connection. AI-generated responses may occasionally
    be inaccurate.
-   **Single-User Design:** The application is intended for personal use
    on an individual device. It is not designed as a hosted multi-user
    financial service.

## Tests

All automated tests are kept together in the `tests/` directory (26 test
modules). Install the development dependencies, including `pytest`,
with:

```bash
pip install -r requirements-dev.txt
pytest
```

To run a specific test file, use its path inside `tests/`, for example:

``` bash
pytest tests/test_analytics_layer.py

# Run the budget-query tests
pytest tests/test_budget_query_node.py tests/test_budget_query_node_legacy.py
```

Some tests exercise chatbot graph behaviour and may require additional
configuration or isolation from personal data. Do not run tests against
a database containing real expenses.

The standalone Groq connectivity check is intentionally not included in
the default test run because it makes a live API request.

## Financial Disclaimer

SpendCraft is an expense-tracking and budgeting tool intended for
informational and personal record-keeping purposes only. It does not
provide financial, investment, tax or legal advice.

All analytics, spending summaries, budget indicators and AI-generated
insights are based on the information entered by the user and may
contain inaccuracies. Users should independently verify important
financial information and should not rely solely on SpendCraft or its AI
assistant, Clarry, when making financial decisions.

The application does not connect directly to banks or financial
institutions to verify transactions, balances or statements. Users are
responsible for maintaining accurate records and making their own
financial decisions.

## Security Notes

-   Never commit API keys, passwords, database files or other sensitive
    information.
-   Keep your `.env` file private.
-   Rotate any API key that has accidentally been exposed.
-   Run the application on localhost only.
-   Do not expose the Flask development server to the public internet.

Before deploying SpendCraft as a public multi-user service, additional
authentication, authorisation, per-user data isolation, CSRF protection,
deployment configuration and production security measures would be
required.

## Project Structure

``` text
SpendCraft/
├── app.py
├── auth.py
├── database.py
├── analytics.py
├── credit_cards.py
├── desktop.py
├── local_settings.py
│
├── chatbot/
│   ├── config.py
│   ├── graph.py
│   ├── tools.py
│   ├── advanced_analytics.py
│   ├── memory.py
│   ├── safety.py
│   └── status.py
│
├── static/
│   └── Frontend assets, JavaScript, fonts and icons
│
├── templates/
│   └── index.html
│
├── tests/
│   └── Automated test modules
│
├── requirements.txt
├── requirements-dev.txt
├── requirements-desktop.txt
├── pytest.ini
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## Licence

SpendCraft is distributed under the **MIT License**. See the
[LICENSE](LICENSE) file for details.
