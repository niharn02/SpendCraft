"""Credit card tracking: schema, queries and API routes.

A card expense is a normal row in ``expenses`` with a ``card_id``, so it is
still counted in dashboard totals, analytics and category budgets.
"""

import math
import sqlite3
from contextlib import closing

from flask import Blueprint, jsonify, request

from database import get_db_connection, validate_budget_month

cards_bp = Blueprint("cards", __name__)


def initialise_cards():
    """Create the card table and add ``expenses.card_id``. Safe to run again."""
    with closing(get_db_connection()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS credit_cards (
                card_id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                monthly_limit REAL NOT NULL DEFAULT 0 CHECK(monthly_limit >= 0),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(expenses)")]
        if "card_id" not in columns:
            # Deleting a card keeps its expenses; they become unassigned.
            conn.execute("""
                ALTER TABLE expenses ADD COLUMN card_id INTEGER
                REFERENCES credit_cards(card_id) ON DELETE SET NULL
            """)
        # If any code path (including Clarry) changes the payment method away
        # from Credit Card, remove the card link.
        conn.execute("""
            CREATE TRIGGER IF NOT EXISTS unlink_card_on_payment_change
            AFTER UPDATE OF payment_method ON expenses
            WHEN LOWER(NEW.payment_method) <> 'credit card'
            BEGIN
                UPDATE expenses SET card_id = NULL WHERE expense_id = NEW.expense_id;
            END
        """)


def parse_card_id(value):
    """Return a valid existing card ID, or None for 'no card'."""
    if value in (None, ""):
        return None
    try:
        card_id = int(value)
    except (TypeError, ValueError):
        raise ValueError("Invalid card.")
    with closing(get_db_connection()) as conn:
        if not conn.execute("SELECT 1 FROM credit_cards WHERE card_id = ?",
                            (card_id,)).fetchone():
            raise ValueError("That card no longer exists.")
    return card_id


def link_expense(expense_id, card_id):
    """Attach an expense to a card. Only Credit Card expenses can be linked."""
    with closing(get_db_connection()) as conn, conn:
        conn.execute("""
            UPDATE expenses SET card_id = ?
            WHERE expense_id = ? AND LOWER(payment_method) = 'credit card'
        """, (card_id, expense_id))


def _card_fields():
    data = request.get_json(silent=True) or {}
    name = str(data.get("card_name") or "").strip()
    if not 1 <= len(name) <= 40:
        raise ValueError("Enter a card name of up to 40 characters.")
    try:
        limit = float(data.get("monthly_limit") or 0)
    except (TypeError, ValueError):
        raise ValueError("Monthly limit must be a number.")
    if not math.isfinite(limit) or limit < 0:
        raise ValueError("Monthly limit cannot be negative.")
    return name, limit


def _error(message, code=400):
    return jsonify(status="error", message=message), code


@cards_bp.route("/api/cards", methods=["GET"])
def list_cards():
    """Cards plus card expenses for ?month=MM-YYYY, ?year=YYYY, or all time."""
    month, year = request.args.get("month"), request.args.get("year", "")
    where, params = "LOWER(e.payment_method) = 'credit card'", []
    if month:
        try:
            validate_budget_month(month)
        except ValueError as error:
            return _error(str(error))
        where += " AND substr(e.expense_date, 4) = ?"
        params.append(month)
    elif year:
        where += " AND substr(e.expense_date, 7) = ?"
        params.append(year)

    with closing(get_db_connection()) as conn:
        cards = [dict(row) for row in conn.execute(
            "SELECT card_id, card_name, monthly_limit FROM credit_cards "
            "ORDER BY card_name")]
        expenses = [dict(row) for row in conn.execute(f"""
            SELECT e.expense_id, e.expense_name, e.amount, e.expense_date,
                   e.card_id, c.category_name
            FROM expenses e JOIN categories c ON c.category_id = e.category_id
            WHERE {where}
            ORDER BY substr(e.expense_date, 7) || substr(e.expense_date, 4, 2)
                     || substr(e.expense_date, 1, 2) DESC, e.expense_id DESC
        """, params)]
        links = {row["expense_id"]: row["card_id"] for row in conn.execute(
            "SELECT expense_id, card_id FROM expenses WHERE card_id IS NOT NULL")}
    return jsonify(status="success", cards=cards, expenses=expenses, links=links)


@cards_bp.route("/api/cards", methods=["POST"])
@cards_bp.route("/api/cards/<int:card_id>", methods=["PUT"])
def save_card(card_id=None):
    try:
        name, limit = _card_fields()
        with closing(get_db_connection()) as conn, conn:
            if card_id is None:
                card_id = conn.execute(
                    "INSERT INTO credit_cards (card_name, monthly_limit) VALUES (?, ?)",
                    (name, limit)).lastrowid
            elif not conn.execute(
                    "UPDATE credit_cards SET card_name = ?, monthly_limit = ? "
                    "WHERE card_id = ?", (name, limit, card_id)).rowcount:
                return _error("Card not found.", 404)
    except ValueError as error:
        return _error(str(error))
    except sqlite3.IntegrityError:
        return _error("You already have a card with that name.", 409)
    return jsonify(status="success", card_id=card_id)


@cards_bp.route("/api/cards/<int:card_id>", methods=["DELETE"])
def delete_card(card_id):
    with closing(get_db_connection()) as conn, conn:
        if not conn.execute("DELETE FROM credit_cards WHERE card_id = ?",
                            (card_id,)).rowcount:
            return _error("Card not found.", 404)
    return jsonify(status="success")


@cards_bp.route("/api/expenses/<int:expense_id>/card", methods=["PUT"])
def assign_card(expense_id):
    try:
        card_id = parse_card_id((request.get_json(silent=True) or {}).get("card_id"))
    except ValueError as error:
        return _error(str(error))
    link_expense(expense_id, card_id)
    return jsonify(status="success")
