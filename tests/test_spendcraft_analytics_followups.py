"""
Regression tests for SpendCraft analytics questions and month follow-ups.

Run from the SpendCraft project root:
    python -m pytest test_spendcraft_analytics_followups.py -v

These tests extract the pure routing/detection helpers from chatbot/graph.py.
They do not require a live Groq API key, SQLite database, or Flask server.
"""
import ast
import calendar
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest


TEST_DIR = Path(__file__).resolve().parent
CANDIDATES = [
    TEST_DIR / "chatbot" / "graph.py",
    TEST_DIR / "graph.py",
    TEST_DIR.parent / "chatbot" / "graph.py",
    TEST_DIR.parent / "graph.py",
]
GRAPH_PATH = next((path for path in CANDIDATES if path.is_file()), None)
if GRAPH_PATH is None:
    raise FileNotFoundError(
        "Could not locate chatbot/graph.py or graph.py. Checked: "
        + ", ".join(str(path) for path in CANDIDATES)
    )

SOURCE = GRAPH_PATH.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)

FUNCTION_NAMES = {
    "_resolve_analytics_period",
    "resolve_analytics_period_followup",
    "detect_period_analytics_request",
    "detect_top_categories_request",
    "detect_category_rank_request",
}

NODES = [
    node for node in TREE.body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    and node.name in FUNCTION_NAMES
]

NAMESPACE = {
    "re": re,
    "calendar": calendar,
    "date": date,
    "datetime": datetime,
    "timedelta": timedelta,
    "ZoneInfo": ZoneInfo,
}
exec(
    compile(ast.Module(body=NODES, type_ignores=[]), str(GRAPH_PATH), "exec"),
    NAMESPACE,
)

TODAY = date(2026, 11, 21)


def _previous_state(analytics_type, start_date="01-11-2026", **extra):
    entities = {
        "analytics_type": analytics_type,
        "start_date": start_date,
        "end_date": "21-11-2026",
        "period_label": "November 2026",
    }
    entities.update(extra)
    return entities


@pytest.mark.parametrize(
    "question,expected_type",
    [
        ("What is my average daily spending?", "average_daily_spending"),
        ("Show my weekly spending summary", "weekly_summary"),
        ("Show category-wise spending percentages", "category_percentages"),
        ("Which category has the highest percentage?", "category_highest_percentage"),
        ("Show spending by payment method", "payment_method_analysis"),
        ("Show my top 5 expenses", "top_expenses"),
        ("Show my monthly spending trend", "monthly_trend"),
        ("Show my total spending", "total_spending"),
    ],
)
def test_common_analytics_questions_are_detected(question, expected_type):
    result = NAMESPACE["detect_period_analytics_request"](question)
    assert result is not None
    assert result["analytics_type"] == expected_type


def test_top_categories_question_defaults_to_current_month():
    result = NAMESPACE["detect_top_categories_request"]("Top categories")
    assert result["analytics_type"] == "top_categories"
    assert result["limit"] == 5
    assert result["start_date"] == "01-11-2026"
    assert result["end_date"] == "21-11-2026"


def test_top_categories_question_preserves_requested_limit():
    result = NAMESPACE["detect_top_categories_request"](
        "Show my top 3 spending categories"
    )
    assert result["analytics_type"] == "top_categories"
    assert result["limit"] == 3


def test_top_categories_question_resolves_explicit_month():
    result = NAMESPACE["detect_top_categories_request"](
        "Top categories in October 2026"
    )
    assert result["start_date"] == "01-10-2026"
    assert result["end_date"] == "31-10-2026"
    assert result["period_label"] == "October 2026"


def test_category_rank_question_is_detected():
    result = NAMESPACE["detect_category_rank_request"](
        "Which category did I spend the most on?"
    )
    assert result["analytics_type"] == "category_rank"
    assert result["rank"] == 1


@pytest.mark.parametrize(
    "analytics_type",
    [
        "top_categories",
        "category_rank",
        "total_spending",
        "average_daily_spending",
        "weekly_summary",
        "weekly_highest",
        "spending_days",
        "category_percentages",
        "category_highest_percentage",
        "payment_method_analysis",
        "top_expenses",
        "category_spending",
        "multi_category_spending",
    ],
)
def test_last_month_followup_preserves_active_analytics_type(analytics_type):
    result = NAMESPACE["resolve_analytics_period_followup"](
        "What about last month?",
        "analytics",
        _previous_state(analytics_type, category_name="Food", limit=3),
        today=TODAY,
    )
    assert result is not None
    assert result["analytics_type"] == analytics_type
    assert result["start_date"] == "01-10-2026"
    assert result["end_date"] == "31-10-2026"
    assert result["period_label"] == "October 2026"
    assert result.get("category_name") == "Food"
    if analytics_type == "top_categories":
        assert result["limit"] == 3


@pytest.mark.parametrize(
    "phrase",
    [
        "month before that",
        "the month before that",
        "what about the month before that?",
        "and the month before that",
    ],
)
def test_month_before_that_is_relative_to_previous_result(phrase):
    result = NAMESPACE["resolve_analytics_period_followup"](
        phrase,
        "analytics",
        _previous_state("top_categories", start_date="01-10-2026"),
        today=TODAY,
    )
    assert result is not None
    assert result["analytics_type"] == "top_categories"
    assert result["start_date"] == "01-09-2026"
    assert result["end_date"] == "30-09-2026"
    assert result["period_label"] == "September 2026"


def test_month_before_that_after_initial_november_result_means_october():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "What about the month before that?",
        "analytics",
        _previous_state("top_categories", start_date="01-11-2026"),
        today=TODAY,
    )
    assert result["start_date"] == "01-10-2026"
    assert result["end_date"] == "31-10-2026"


def test_two_months_ago_is_resolved_from_today():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "two months ago",
        "analytics",
        _previous_state("weekly_summary"),
        today=TODAY,
    )
    assert result["start_date"] == "01-09-2026"
    assert result["end_date"] == "30-09-2026"


def test_named_month_followup_preserves_top_categories():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "What about September 2026?",
        "analytics",
        _previous_state("top_categories", limit=4),
        today=TODAY,
    )
    assert result["analytics_type"] == "top_categories"
    assert result["limit"] == 4
    assert result["start_date"] == "01-09-2026"
    assert result["end_date"] == "30-09-2026"


def test_budget_status_followup_updates_budget_month():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "last month",
        "analytics",
        {
            "analytics_type": "category_budget_status",
            "budget_month": "11-2026",
        },
        today=TODAY,
    )
    assert result["budget_month"] == "10-2026"


def test_followup_is_not_applied_to_non_analytics_intent():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "What about last month?",
        "budget_query",
        _previous_state("top_categories"),
        today=TODAY,
    )
    assert result is None


def test_followup_is_not_applied_to_unrelated_message():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "Can you explain my budget?",
        "analytics",
        _previous_state("top_categories"),
        today=TODAY,
    )
    assert result is None


def test_supervisor_calls_general_followup_resolver():
    assert "resolve_analytics_period_followup(" in SOURCE
    assert "General period follow-ups for all supported analytics" in SOURCE
    assert '"entities": period_followup' in SOURCE
