"""Unit tests for the reusable SpendCraft analytics layer."""

import analytics


def test_spending_summary_aggregates_daily_rows(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_daily_summary",
        lambda **kwargs: [
            {"total_spending": 120, "transaction_count": 2},
            {"total_spending": 80, "transaction_count": 1},
        ],
    )

    result = analytics.get_spending_summary("01-11-2026", "03-11-2026")

    assert result["total_spending"] == 200
    assert result["transaction_count"] == 3
    assert result["spending_days"] == 2


def test_average_daily_spending_counts_zero_spend_calendar_days(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_daily_summary",
        lambda **kwargs: [
            {"total_spending": 300, "transaction_count": 1},
        ],
    )

    result = analytics.get_average_daily_spending(
        "01-11-2026", "05-11-2026"
    )

    assert result["calendar_days"] == 5
    assert result["average_daily_spending"] == 60


def test_weekly_spending_groups_monday_to_sunday_and_clips_period(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_daily_summary",
        lambda **kwargs: [
            {"expense_date": "02-11-2026", "total_spending": 100},
            {"expense_date": "08-11-2026", "total_spending": 50},
            {"expense_date": "09-11-2026", "total_spending": 25},
        ],
    )

    result = analytics.get_weekly_spending(
        "04-11-2026", "10-11-2026"
    )

    assert len(result["weeks"]) == 2
    assert result["weeks"][0]["total_spending"] == 50
    assert result["weeks"][1]["total_spending"] == 25
    assert result["total_spending"] == 75


def test_category_analysis_calculates_shares_and_sorts(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_category_summary",
        lambda **kwargs: [
            {"category_id": 1, "category_name": "Food",
             "total_spending": 300, "transaction_count": 3},
            {"category_id": 2, "category_name": "Travel",
             "total_spending": 100, "transaction_count": 1},
        ],
    )

    result = analytics.get_category_analysis(
        "01-11-2026", "30-11-2026"
    )

    assert result["total_spending"] == 400
    assert result["categories"][0]["category_name"] == "Food"
    assert result["categories"][0]["percentage"] == 75
    assert result["categories"][1]["percentage"] == 25


def test_payment_method_analysis_calculates_percentage(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_payment_method_summary",
        lambda **kwargs: [
            {"payment_method": "UPI", "total_spending": 300,
             "transaction_count": 3},
            {"payment_method": "Cash", "total_spending": 100,
             "transaction_count": 1},
        ],
    )

    result = analytics.get_payment_method_analysis(
        "01-11-2026", "30-11-2026"
    )

    assert result["payment_methods"][0]["payment_method"] == "UPI"
    assert result["payment_methods"][0]["percentage"] == 75


def test_top_expenses_analysis_calculates_contribution(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_top_expenses",
        lambda **kwargs: [
            {"expense_name": "Rent", "amount": 500},
            {"expense_name": "Groceries", "amount": 200},
        ],
    )
    monkeypatch.setattr(
        analytics,
        "get_daily_summary",
        lambda **kwargs: [
            {"total_spending": 1000, "transaction_count": 4},
        ],
    )

    result = analytics.get_top_expenses_analysis(
        "01-11-2026", "30-11-2026", limit=2
    )

    assert result["top_expenses_total"] == 700
    assert result["percentage_of_spending"] == 70


def test_category_budget_status_classifies_thresholds(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_category_budgets",
        lambda month: {
            "budget_month": month,
            "categories": [
                {"category_id": 1, "category_name": "Food",
                 "budget_amount": 1000},
                {"category_id": 2, "category_name": "Travel",
                 "budget_amount": 1000},
                {"category_id": 3, "category_name": "Shopping",
                 "budget_amount": 1000},
                {"category_id": 4, "category_name": "Bills",
                 "budget_amount": 1000},
            ],
        },
    )
    monkeypatch.setattr(
        analytics,
        "get_category_summary",
        lambda **kwargs: [
            {"category_id": 1, "total_spending": 500},
            {"category_id": 2, "total_spending": 850},
            {"category_id": 3, "total_spending": 1000},
            {"category_id": 4, "total_spending": 1200},
        ],
    )

    result = analytics.get_category_budget_status("11-2026")
    statuses = [item["status"] for item in result["categories"]]

    assert statuses == ["on_track", "approaching", "over", "overspent"]
    assert result["total_budget"] == 4000
    assert result["total_spending"] == 3550


def test_monthly_trend_calculates_month_over_month_changes(monkeypatch):
    monkeypatch.setattr(
        analytics,
        "get_monthly_trend",
        lambda **kwargs: [
            {"month": "10-2026", "total_spending": 1000,
             "transaction_count": 2},
            {"month": "11-2026", "total_spending": 1200,
             "transaction_count": 3},
            {"month": "12-2026", "total_spending": 900,
             "transaction_count": 2},
        ],
    )

    result = analytics.get_monthly_spending_trend()

    assert result["months"][0]["percentage_change"] is None
    assert result["months"][1]["percentage_change"] == 20
    assert result["months"][2]["percentage_change"] == -25


def test_invalid_date_range_is_rejected():
    try:
        analytics.get_spending_summary("10-11-2026", "01-11-2026")
    except ValueError as error:
        assert "Start date cannot be after end date" in str(error)
    else:
        raise AssertionError("Expected an invalid date range to fail")
