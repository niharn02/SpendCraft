"""
SpendCraft consolidated offline regression suite.

This file brings the most important database, category-budget, transaction
selection, approval-classification, and source-contract checks into one place.

It deliberately does not call Groq or mutate the user's real expenses.db.
Database tests use a temporary SQLite database. Graph helper tests load only
pure functions from chatbot/graph.py, so they do not need a live LLM session.

Run from the SpendCraft project root:
    python -m pytest test/test_spendcraft_complete.py -v

A failure is a real regression signal or a mismatch between the test contract
and the current implementation. Review the first traceback before changing
application code.
"""

from __future__ import annotations

import ast
import math
import re
import sys
from pathlib import Path
from datetime import datetime

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database



GRAPH_PATH = PROJECT_ROOT / "chatbot" / "graph.py"
TOOLS_PATH = PROJECT_ROOT / "chatbot" / "tools.py"


# ---------------------------------------------------------------------------
# Shared isolated database fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def isolated_db(monkeypatch, tmp_path):
    """Point the database module at a fresh temporary SQLite database."""
    test_db = tmp_path / "spendcraft_test.db"
    monkeypatch.setattr(database, "DATABASE_PATH", test_db)
    database.initialise_database()
    return test_db


def _category_id(name="Analysis", month="11-2026"):
    """Create a category for a month and return its database ID."""
    return database.create_category(name, month)


def _add_expense(category_id, name="Test purchase", date="06-11-2026",
                 amount=100.0, payment="UPI"):
    """Insert a test expense into the isolated database."""
    return database.add_expense(
        expense_name=name,
        amount=amount,
        category_id=category_id,
        expense_date=date,
        payment_method=payment,
    )


# ---------------------------------------------------------------------------
# Database initialisation and category lifecycle
# ---------------------------------------------------------------------------

def test_database_initialises_required_tables(isolated_db):
    """The schema includes expenses, categories, and category-budget tables."""
    import sqlite3

    with sqlite3.connect(isolated_db) as conn:
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert {"categories", "expenses", "category_budgets", "category_periods"} <= tables


def test_new_category_is_created_and_activated_for_month(isolated_db):
    """A custom category is visible in the month it was created for."""
    category_id = database.create_category("Analysis", "11-2026")

    month_categories = database.get_categories_for_month("11-2026")
    assert any(
        row["category_id"] == category_id
        and row["category_name"] == "Analysis"
        for row in month_categories
    )


def test_category_name_reuse_is_case_insensitive(isolated_db):
    """Creating the same category with different casing reuses its ID."""
    first_id = database.create_category("Analysis", "11-2026")
    second_id = database.create_category("analysis", "12-2026")

    assert first_id == second_id
    assert sum(
        row["category_name"].casefold() == "analysis"
        for row in database.get_categories()
    ) == 1


def test_category_is_month_specific(isolated_db):
    """A category activated in one month is not automatically active in another."""
    category_id = database.create_category("Analysis", "11-2026")

    assert any(
        row["category_id"] == category_id
        for row in database.get_categories_for_month("11-2026")
    )
    assert not any(
        row["category_id"] == category_id
        for row in database.get_categories_for_month("12-2026")
    )


@pytest.mark.parametrize("bad_name", ["", "   ", None, 123])
def test_category_rejects_invalid_names(isolated_db, bad_name):
    """Category names must be non-empty text."""
    with pytest.raises(ValueError):
        database.create_category(bad_name, "11-2026")


def test_category_rejects_name_longer_than_limit(isolated_db):
    """The database enforces the current 40-character category-name limit."""
    with pytest.raises(ValueError):
        database.create_category("A" * 41, "11-2026")


def test_category_rejects_invalid_month(isolated_db):
    """Category activation requires the application's MM-YYYY month format."""
    with pytest.raises(ValueError):
        database.create_category("Analysis", "2026-11")


def test_category_removal_without_transactions_succeeds(isolated_db):
    """A category with no expenses can be removed from one month."""
    category_id = _category_id()

    assert database.delete_category_for_month(category_id, "11-2026") is True
    assert not any(
        row["category_id"] == category_id
        for row in database.get_categories_for_month("11-2026")
    )


def test_category_removal_preserves_master_category(isolated_db):
    """Month removal must not delete the master category record."""
    category_id = _category_id()

    database.delete_category_for_month(category_id, "11-2026")

    assert any(
        row["category_id"] == category_id
        and row["category_name"] == "Analysis"
        for row in database.get_categories()
    )


def test_category_removal_is_blocked_by_same_month_transaction(isolated_db):
    """A category cannot be removed from a month that contains its expenses."""
    category_id = _category_id()
    _add_expense(category_id)

    with pytest.raises(ValueError, match="transactions in the selected month"):
        database.delete_category_for_month(category_id, "11-2026")


def test_category_removal_does_not_get_blocked_by_other_month_transaction(isolated_db):
    """An expense in another month must not block month-specific removal."""
    category_id = database.create_category("Analysis", "11-2026")
    _add_expense(category_id, date="06-10-2026")

    assert database.delete_category_for_month(category_id, "11-2026") is True


def test_category_removal_recognises_iso_date_transaction(isolated_db):
    """Imported YYYY-MM-DD expenses must also block removal in their month."""
    import sqlite3

    category_id = _category_id()
    with sqlite3.connect(isolated_db) as conn:
        conn.execute(
            """
            INSERT INTO expenses
                (expense_name, amount, category_id, expense_date, payment_method)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("Imported purchase", 100.0, category_id, "2026-11-06", "UPI"),
        )
        conn.commit()

    with pytest.raises(ValueError, match="transactions in the selected month"):
        database.delete_category_for_month(category_id, "11-2026")


def test_food_category_cannot_be_removed(isolated_db):
    """The built-in Food category remains protected."""
    food = next(
        row for row in database.get_categories()
        if row["category_name"].casefold() == "food"
    )

    with pytest.raises(ValueError, match="Food"):
        database.delete_category_for_month(food["category_id"], "11-2026")


# ---------------------------------------------------------------------------
# Category budget allocation
# ---------------------------------------------------------------------------

def test_category_creation_initialises_zero_budget_row(isolated_db):
    """A newly activated category receives a zero-valued monthly allocation."""
    category_id = _category_id()
    allocation = database.get_category_budget(category_id, "11-2026")

    assert allocation is not None
    assert float(allocation["budget_amount"]) == 0.0


def test_category_budget_can_be_created(isolated_db):
    """A category budget allocation can be set for a valid month."""
    category_id = _category_id()
    database.update_category_budget(category_id, 1000, "11-2026")

    allocation = database.get_category_budget(category_id, "11-2026")
    assert float(allocation["budget_amount"]) == 1000.0


def test_category_budget_update_replaces_existing_amount(isolated_db):
    """Updating a category allocation stores the new amount."""
    category_id = _category_id()
    database.update_category_budget(category_id, 1000, "11-2026")
    database.update_category_budget(category_id, 1500, "11-2026")

    allocation = database.get_category_budget(category_id, "11-2026")
    assert float(allocation["budget_amount"]) == 1500.0


@pytest.mark.parametrize("bad_amount", [-1, float("nan"), float("inf"), True, "abc"])
def test_category_budget_rejects_invalid_amounts(isolated_db, bad_amount):
    """Category allocations must be finite positive numbers or zero only when reset."""
    category_id = _category_id()
    with pytest.raises((ValueError, TypeError)):
        database.update_category_budget(category_id, bad_amount, "11-2026")


def test_category_budget_months_are_independent(isolated_db):
    """An allocation in one month does not overwrite another month."""
    category_id = database.create_category("Analysis", "11-2026")
    database.create_category("Analysis", "12-2026")
    database.update_category_budget(category_id, 1000, "11-2026")
    database.update_category_budget(category_id, 2000, "12-2026")

    assert float(database.get_category_budget(category_id, "11-2026")["budget_amount"]) == 1000
    assert float(database.get_category_budget(category_id, "12-2026")["budget_amount"]) == 2000


def test_category_budget_listing_returns_month_allocations(isolated_db):
    """The month listing contains the category and its allocation."""
    category_id = _category_id()
    database.update_category_budget(category_id, 1250, "11-2026")

    result = database.get_category_budgets("11-2026")
    assert any(
        row.get("category_id") == category_id
        and float(row.get("budget_amount", 0)) == 1250.0
        for row in result.get("categories", result if isinstance(result, list) else [])
    )


# ---------------------------------------------------------------------------
# Expense data safety and database CRUD
# ---------------------------------------------------------------------------

def test_add_expense_returns_persisted_record(isolated_db):
    """An expense can be inserted and retrieved with its original fields."""
    category_id = _category_id()
    expense_id = _add_expense(category_id, name="Notebook", amount=250)

    record = database.get_expense_by_id(expense_id)
    assert record is not None
    assert record["expense_name"] == "Notebook"
    assert float(record["amount"]) == 250.0
    assert record["category_id"] == category_id


@pytest.mark.parametrize("bad_amount", [0, -10, "abc", float("nan"), float("inf"), True])
def test_add_expense_rejects_invalid_amount(isolated_db, bad_amount):
    """Expense insertion rejects non-positive and non-finite amounts."""
    category_id = _category_id()
    with pytest.raises(ValueError):
        database.add_expense(
            expense_name="Invalid",
            amount=bad_amount,
            category_id=category_id,
            expense_date="06-11-2026",
            payment_method="UPI",
        )


def test_expense_search_returns_matching_record(isolated_db):
    """Merchant search returns the inserted transaction."""
    category_id = _category_id()
    _add_expense(category_id, name="Coffee shop", amount=180)

    results = database.search_expenses(expense_name="Coffee")
    assert len(results) == 1
    assert results[0]["expense_name"] == "Coffee shop"


def test_expense_update_preserves_unmodified_fields(isolated_db):
    """Updating one field must not unexpectedly alter the other fields."""
    category_id = _category_id()
    expense_id = _add_expense(category_id, name="Coffee", amount=180)
    original = database.get_expense_by_id(expense_id)

    database.update_expense(
        expense_id=expense_id,
        expense_name="Coffee",
        amount=220,
        category_id=category_id,
        expense_date=original["expense_date"],
        payment_method=original["payment_method"],
        notes=original.get("notes"),
    )

    updated = database.get_expense_by_id(expense_id)
    assert float(updated["amount"]) == 220.0
    assert updated["expense_name"] == original["expense_name"]
    assert updated["category_id"] == original["category_id"]


def test_expense_delete_removes_only_selected_record(isolated_db):
    """Deleting one expense leaves other expenses intact."""
    category_id = _category_id()
    first_id = _add_expense(category_id, name="First")
    second_id = _add_expense(category_id, name="Second")

    database.delete_expense(first_id)

    assert database.get_expense_by_id(first_id) is None
    assert database.get_expense_by_id(second_id) is not None


# ---------------------------------------------------------------------------
# Pure graph helper tests loaded directly from the current graph source
# ---------------------------------------------------------------------------

def _load_graph_helpers():
    """Load pure selection and approval helpers without importing LangGraph."""
    source = GRAPH_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    wanted = {"extract_selection_number", "classify_approval_response"}
    nodes = [
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name in wanted
    ]
    assert {node.name for node in nodes} == wanted

    namespace = {"re": re}
    exec(
        compile(ast.Module(body=nodes, type_ignores=[]), str(GRAPH_PATH), "exec"),
        namespace,
    )
    return namespace


GRAPH_HELPERS = _load_graph_helpers()


@pytest.mark.parametrize(
    "message, expected",
    [
        ("1", 1),
        ("2", 2),
        ("number 2", 2),
        ("option 3", 3),
        ("choice 4", 4),
        ("the first one", 1),
        ("the second one", 2),
        ("edit the third one", 3),
        ("delete the fifth one", 5),
        ("The expensive one", None),
        ("", None),
        ("sixth", None),
    ],
)
def test_transaction_selection_number_parser(message, expected):
    """Numbered and ordinal transaction selections are parsed deterministically."""
    assert GRAPH_HELPERS["extract_selection_number"](message) == expected


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Yes", "approved"),
        ("yes please", "approved"),
        ("Proceed!", "approved"),
        ("No", "rejected"),
        ("No thanks", "rejected"),
        ("keep the original", "rejected"),
        ("Cancel", "cancelled"),
        ("discard it", "cancelled"),
        ("Maybe", "unclear"),
        ("I'm not sure", "unclear"),
        ("yes, but later", "unclear"),
    ],
)
def test_approval_response_classifier(message, expected):
    """Only explicit approval, rejection, and cancellation are recognised."""
    assert GRAPH_HELPERS["classify_approval_response"](message) == expected



# ---------------------------------------------------------------------------
# Pure transaction matching tests from the tools layer
# ---------------------------------------------------------------------------

def _load_transaction_resolver():
    """Load resolve_transaction_selection without importing LangChain tools."""
    source = TOOLS_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    node = next(
        (
            item for item in tree.body
            if isinstance(item, ast.FunctionDef)
            and item.name == "resolve_transaction_selection"
        ),
        None,
    )
    assert node is not None, "resolve_transaction_selection is missing."
    namespace = {}
    exec(
        compile(ast.Module(body=[node], type_ignores=[]), str(TOOLS_PATH), "exec"),
        namespace,
    )
    return namespace["resolve_transaction_selection"]


RESOLVE_TRANSACTION = _load_transaction_resolver()

SAMPLE_TRANSACTIONS = [
    {
        "expense_id": 101,
        "expense_name": "Zepto",
        "amount": 220.0,
        "expense_date": "06-11-2026",
        "category_name": "Food",
        "payment_method": "UPI",
    },
    {
        "expense_id": 102,
        "expense_name": "Zepto",
        "amount": 500.0,
        "expense_date": "06-11-2026",
        "category_name": "Food",
        "payment_method": "UPI",
    },
    {
        "expense_id": 103,
        "expense_name": "Zepto",
        "amount": 130.0,
        "expense_date": "02-08-2026",
        "category_name": "Food",
        "payment_method": "UPI",
    },
]


def test_transaction_resolver_returns_no_matches():
    result = RESOLVE_TRANSACTION([], {})
    assert result["status"] == "no_matches"
    assert result["transaction"] is None


def test_transaction_resolver_does_not_auto_select_single_match():
    result = RESOLVE_TRANSACTION(SAMPLE_TRANSACTIONS[:1], {})
    assert result["status"] == "unique_match"
    # The resolver returns the sole candidate for display, but labels it
    # unique_match so the caller can still request explicit confirmation.
    assert result["transaction"]["expense_id"] == 101


@pytest.mark.parametrize(
    "selection, expected_id",
    [
        ({"selection_number": 1}, 101),
        ({"selection_number": 2}, 102),
        ({"transaction_id": 103}, 103),
        ({"amount": 500.0}, 102),
        ({"expense_date": "02-08-2026"}, 103),
    ],
)
def test_transaction_resolver_identifies_exact_candidate(selection, expected_id):
    result = RESOLVE_TRANSACTION(SAMPLE_TRANSACTIONS, selection)
    assert result["status"] == "identified"
    assert result["transaction"]["expense_id"] == expected_id


@pytest.mark.parametrize(
    "selection",
    [
        {"selection_number": 0},
        {"selection_number": -1},
        {"selection_number": 9},
        {"selection_number": True},
    ],
)
def test_transaction_resolver_rejects_invalid_number(selection):
    result = RESOLVE_TRANSACTION(SAMPLE_TRANSACTIONS, selection)
    assert result["status"] == "invalid_selection"
    assert result["transaction"] is None


def test_transaction_resolver_reports_ambiguous_selection():
    duplicate_amount = [SAMPLE_TRANSACTIONS[0], dict(SAMPLE_TRANSACTIONS[0], expense_id=104)]
    result = RESOLVE_TRANSACTION(duplicate_amount, {"amount": 220.0})
    assert result["status"] == "ambiguous"
    assert result["transaction"] is None


def test_transaction_resolver_reports_unmatched_details():
    result = RESOLVE_TRANSACTION(SAMPLE_TRANSACTIONS, {"transaction_id": 999})
    assert result["status"] == "not_found"
    assert result["transaction"] is None

# ---------------------------------------------------------------------------
# Cross-file contracts for approval safety and category-budget workflow
# ---------------------------------------------------------------------------

def _function_source(path: Path, function_name: str) -> str:
    """Return the source text for one top-level function."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            return ast.get_source_segment(source, node) or ""
    raise AssertionError(f"Function {function_name!r} was not found in {path.name}")


def test_graph_has_category_budget_preparation_and_execution_nodes():
    """The graph keeps separate proposal and execution functions."""
    graph_source = GRAPH_PATH.read_text(encoding="utf-8")
    assert "def create_budget_preparation_node(" in graph_source
    assert "def execute_budget_creation_node(" in graph_source


def test_category_budget_preparation_does_not_write_category_to_database():
    """New category creation must be deferred until approval execution."""
    preparation = _function_source(GRAPH_PATH, "create_budget_preparation_node")
    assert "create_category(" not in preparation
    assert "approval_status" in preparation
    assert "pending_operation" in preparation


def test_category_budget_execution_requires_explicit_approval():
    """The execution node must guard against missing or unclear approval."""
    execution = _function_source(GRAPH_PATH, "execute_budget_creation_node")
    assert 'approval_status") != "approved"' in execution
    assert 'approval_decision") != "approved"' in execution


def test_tools_exposes_category_budget_create_update_delete():
    """The tool layer exposes all three category allocation operations."""
    tools_source = TOOLS_PATH.read_text(encoding="utf-8")
    for name in (
        "create_category_budget_tool",
        "update_category_budget_tool",
        "delete_category_budget_tool",
        "get_category_budgets_tool",
    ):
        assert f"def {name}(" in tools_source


def test_new_category_creation_is_deferred_to_approved_tool_execution():
    """The creation tool creates or reuses a category after graph approval."""
    tool_source = _function_source(TOOLS_PATH, "create_category_budget_tool")
    assert "create_category(" in tool_source
    assert "budget_month" in tool_source


def test_update_and_delete_category_budget_require_existing_category():
    """Only creation may introduce a new category name."""
    update_source = _function_source(TOOLS_PATH, "update_category_budget_tool")
    delete_source = _function_source(TOOLS_PATH, "delete_category_budget_tool")
    assert "_find_category_by_name" in update_source
    assert "_find_category_by_name" in delete_source


def test_graph_routes_category_budget_operations_to_correct_nodes():
    """Approved create and update/delete operations use their dedicated nodes."""
    graph_source = GRAPH_PATH.read_text(encoding="utf-8")
    assert 'if operation == "create_category_budget":' in graph_source
    assert 'if operation in ("update_category_budget", "delete_category_budget"):' in graph_source


def test_transaction_resolution_node_and_search_node_exist():
    """The graph still includes transaction search and selection resolution."""
    graph_source = GRAPH_PATH.read_text(encoding="utf-8")
    assert "def transaction_search_node(" in graph_source
    assert "def transaction_resolution_node(" in graph_source
    assert "def transaction_details_node(" in graph_source


def test_analytics_node_and_period_detectors_remain_present():
    """Recent analytics routing work is not accidentally removed."""
    graph_source = GRAPH_PATH.read_text(encoding="utf-8")
    for name in (
        "analytics_node",
        "detect_period_analytics_request",
        "detect_category_spending_request",
        "detect_week_period_comparison_request",
    ):
        assert f"def {name}(" in graph_source


# ---------------------------------------------------------------------------
# Basic database integrity and date validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "date_value",
    ["06-11-2026", "01-01-2026", "31-12-2026"],
)
def test_valid_expense_dates_are_accepted(date_value):
    """The application's DD-MM-YYYY date format is accepted."""
    assert database.validate_expense_date(date_value) == date_value


@pytest.mark.parametrize(
    "date_value",
    ["2026-11-06", "31-02-2026", "not-a-date", "", None],
)
def test_invalid_expense_dates_are_rejected(date_value):
    """Invalid date strings do not pass the expense date validator."""
    with pytest.raises((ValueError, TypeError)):
        database.validate_expense_date(date_value)


@pytest.mark.parametrize(
    "month_value",
    ["11-2026", "01-2026", "12-2026"],
)
def test_valid_budget_months_are_accepted(month_value):
    """The application's MM-YYYY month format is accepted."""
    # This validator raises on invalid input and returns None on success.
    assert database.validate_budget_month(month_value) is None


@pytest.mark.parametrize(
    "month_value",
    ["2026-11", "13-2026", "00-2026", "11/2026", "", None],
)
def test_invalid_budget_months_are_rejected(month_value):
    """Malformed budget months are rejected."""
    with pytest.raises((ValueError, TypeError)):
        database.validate_budget_month(month_value)
