"""Regression tests for custom category creation and safe month removal."""
import sqlite3
import sys
from pathlib import Path

# Make the project root importable when pytest is run from SpendCraft/.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database


def setup_database(monkeypatch, tmp_path):
    """Point the database module at an isolated temporary SQLite file."""
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test_expenses.db")
    database.initialise_database()


def test_new_category_can_be_created_and_removed_without_transactions(monkeypatch, tmp_path):
    setup_database(monkeypatch, tmp_path)

    category_id = database.create_category("Analysis", "11-2026")
    assert any(
        item["category_id"] == category_id
        and item["category_name"] == "Analysis"
        for item in database.get_categories_for_month("11-2026")
    )

    assert database.delete_category_for_month(category_id, "11-2026") is True
    assert not any(
        item["category_id"] == category_id
        for item in database.get_categories_for_month("11-2026")
    )


def test_category_removal_is_blocked_by_transactions_in_selected_month(monkeypatch, tmp_path):
    setup_database(monkeypatch, tmp_path)
    category_id = database.create_category("Analysis", "11-2026")
    database.add_expense(
        expense_name="Research book",
        amount=100,
        category_id=category_id,
        expense_date="06-11-2026",
        payment_method="UPI",
    )

    try:
        database.delete_category_for_month(category_id, "11-2026")
    except ValueError as error:
        assert "transactions in the selected month" in str(error)
    else:
        raise AssertionError("Expected category removal to be blocked")


def test_category_removal_recognises_iso_date_transactions(monkeypatch, tmp_path):
    setup_database(monkeypatch, tmp_path)
    category_id = database.create_category("Analysis", "11-2026")

    # Simulate a legacy/imported ISO-format transaction in the database.
    with database.get_db_connection() as connection:
        connection.execute(
            """INSERT INTO expenses
               (expense_name, amount, category_id, expense_date, payment_method)
               VALUES (?, ?, ?, ?, ?)""",
            ("Imported record", 100, category_id, "2026-11-06", "UPI"),
        )
        connection.commit()

    try:
        database.delete_category_for_month(category_id, "11-2026")
    except ValueError as error:
        assert "transactions in the selected month" in str(error)
    else:
        raise AssertionError("Expected ISO-format transaction to block removal")


def test_chatbot_allows_new_category_during_budget_preparation():
    graph_source = (PROJECT_ROOT / "chatbot" / "graph.py").read_text(encoding="utf-8")
    tools_source = (PROJECT_ROOT / "chatbot" / "tools.py").read_text(encoding="utf-8")

    assert "matching_category = next(" in graph_source
    assert '"category_id": None' in graph_source
    assert "category_id = create_category(category_name, budget_month)" in tools_source
