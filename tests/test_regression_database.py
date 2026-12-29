"""Regression tests for core expense and budget database operations."""

import database


def setup_test_database(monkeypatch, tmp_path):
    """Redirect the database module to an isolated temporary SQLite file."""
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "regression.db")
    database.initialise_database()
    return database.get_categories()[0]["category_id"]


def test_add_edit_search_and_delete_expense(monkeypatch, tmp_path):
    category_id = setup_test_database(monkeypatch, tmp_path)

    # Create a transaction and confirm it can be retrieved.
    expense_id = database.add_expense(
        expense_name="Regression Lunch",
        amount=250,
        category_id=category_id,
        expense_date="20-11-2026",
        payment_method="UPI",
        notes="initial"
    )
    assert database.get_expense_by_id(expense_id)["amount"] == 250

    # Search must find the transaction by partial expense name.
    matches = database.search_expenses(expense_name="Regression")
    assert len(matches) == 1
    assert matches[0]["expense_id"] == expense_id

    # Update must persist the changed amount and payment method.
    database.update_expense(
        expense_id=expense_id,
        expense_name="Regression Lunch",
        amount=300,
        category_id=category_id,
        expense_date="20-11-2026",
        payment_method="Cash",
        notes="updated"
    )
    updated = database.get_expense_by_id(expense_id)
    assert updated["amount"] == 300
    assert updated["payment_method"] == "Cash"
    assert updated["notes"] == "updated"

    # Deletion must remove the transaction from subsequent reads.
    database.delete_expense(expense_id)
    assert database.get_expense_by_id(expense_id) is None


def test_monthly_and_category_budget_creation_and_update(monkeypatch, tmp_path):
    category_id = setup_test_database(monkeypatch, tmp_path)

    # Verify that a monthly budget can be created and retrieved.
    database.create_budget(5000, "11-2026")
    monthly_budget = database.get_budget("11-2026")
    assert monthly_budget["budget_amount"] == 5000

    # Verify category allocation creation and subsequent update.
    database.get_category_budgets("11-2026")
    assert database.update_category_budget(
        category_id, 7500, "11-2026"
    )
    category_budget = database.get_category_budget(
        category_id, "11-2026"
    )
    assert category_budget["budget_amount"] == 7500
