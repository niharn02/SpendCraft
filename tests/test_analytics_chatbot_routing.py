"""Regression tests for SpendCraft's deterministic analytics intent routing.

These tests load the exact detector functions from chatbot/graph.py without
importing LangGraph or contacting Groq. They then verify the resulting
analytics payloads against the project's real SQLite database.
"""

import ast
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import analytics
from database import get_categories


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GRAPH_PATH = PROJECT_ROOT / "chatbot" / "graph.py"


def _load_routing_functions():
    """Compile only the pure analytics detectors from graph.py for testing."""
    source = GRAPH_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    required = {
        "_resolve_analytics_period",
        "detect_period_analytics_request",
        "detect_analytics_category",
        "detect_category_spending_request",
        "detect_category_period_request",
        "detect_week_period_comparison_request",
        "analytics_node",
    }
    definitions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in required
    ]
    namespace = {
        "re": re,
        "date": date,
        "datetime": datetime,
        "timedelta": timedelta,
        "ZoneInfo": ZoneInfo,
        "get_categories": get_categories,
        "SpendCraftState": dict,
    }

    # Provide a tiny message object so the actual analytics node can be
    # exercised without importing LangGraph or calling the Groq model.
    class _TestAIMessage:
        def __init__(self, content):
            self.content = content

    namespace["AIMessage"] = _TestAIMessage
    for module in (analytics, __import__("database")):
        for name in dir(module):
            if not name.startswith("_"):
                namespace[name] = getattr(module, name)
    exec(
        compile(ast.Module(body=definitions, type_ignores=[]), str(GRAPH_PATH), "exec"),
        namespace,
    )
    return namespace


ROUTING = _load_routing_functions()


@pytest.mark.parametrize(
    "question, expected_type, expected_start, expected_end",
    [
        ("How much have I spent this month?", "total_spending", "01-11-2026", "20-11-2026"),
        ("How much did I spend in November 2026?", "total_spending", "01-11-2026", "20-11-2026"),
        ("Show my total spending between 1 November 2026 and 15 November 2026", "total_spending", "01-11-2026", "15-11-2026"),
        ("How many days did I actually spend money in November?", "spending_days", "01-11-2026", "20-11-2026"),
        ("What was my average daily spending in November 2026?", "average_daily_spending", "01-11-2026", "20-11-2026"),
        ("Calculate my average daily spending from 1 November 2026 to 10 November 2026", "average_daily_spending", "01-11-2026", "10-11-2026"),
        ("Show my weekly spending for November 2026", "weekly_summary", "01-11-2026", "20-11-2026"),
        ("Break down my spending week by week for October 2026", "weekly_summary", "01-10-2026", "31-10-2026"),
        ("Which week did I spend the most in November?", "weekly_highest", "01-11-2026", "20-11-2026"),
        ("Which category accounts for the highest percentage of my spending?", "category_highest_percentage", "01-11-2026", "20-11-2026"),
    ],
)
def test_analytics_question_routes_to_expected_period(
    question, expected_type, expected_start, expected_end
):
    """Single-period questions must not fall through to monthly comparison."""
    result = ROUTING["detect_period_analytics_request"](question)
    assert result is not None
    assert result["analytics_type"] == expected_type
    assert result["start_date"] == expected_start
    assert result["end_date"] == expected_end


def test_category_spending_uses_requested_month_and_category():
    """Food questions must return Food-only analytics for the named month."""
    result = ROUTING["detect_category_spending_request"](
        "How much did I spend on Food in November 2026?"
    )
    assert result["analytics_type"] == "category_spending"
    assert result["category_name"] == "Food"
    assert result["start_date"] == "01-11-2026"
    assert result["end_date"] == "20-11-2026"


def test_first_and_second_week_comparison_is_not_month_comparison():
    """Week comparisons resolve to two separate seven-day ranges."""
    result = ROUTING["detect_week_period_comparison_request"](
        "Compare my spending in the first and second weeks of November 2026."
    )
    assert result["analytics_type"] == "weekly_period_comparison"
    assert result["first_start_date"] == "01-11-2026"
    assert result["first_end_date"] == "07-11-2026"
    assert result["second_start_date"] == "08-11-2026"
    assert result["second_end_date"] == "14-11-2026"


def test_known_november_analytics_match_uploaded_database():
    """Verify the expected figures from the supplied November database."""
    full_period = analytics.get_spending_summary("01-11-2026", "20-11-2026")
    partial_period = analytics.get_spending_summary("01-11-2026", "15-11-2026")
    average_period = analytics.get_average_daily_spending("01-11-2026", "10-11-2026")
    categories = analytics.get_category_analysis("01-11-2026", "20-11-2026")

    assert full_period["total_spending"] == 19230.00
    assert full_period["transaction_count"] == 16
    assert full_period["spending_days"] == 10
    assert partial_period["total_spending"] == 11180.00
    assert partial_period["transaction_count"] == 13
    assert average_period["calendar_days"] == 10
    assert average_period["average_daily_spending"] == 1077.00
    assert {row["category_name"]: row["total_spending"] for row in categories["categories"]} == {
        "Food": 15630.00,
        "Groceries": 3000.00,
        "Utilities": 600.00,
    }


def test_category_breakdown_question_is_detected():
    """The natural-language category breakdown phrase is routed locally."""
    result = ROUTING["detect_category_period_request"](
        "Show my category-wise spending for November 2026."
    )
    assert result["analytics_type"] == "category_percentages"
    assert result["start_date"] == "01-11-2026"
    assert result["end_date"] == "20-11-2026"


@pytest.mark.parametrize(
    "analytics_type, entities, expected_fragments",
    [
        ("total_spending", {"start_date": "01-11-2026", "end_date": "15-11-2026", "period_label": "November 2026"}, ["₹11,180.00", "13"]),
        ("average_daily_spending", {"start_date": "01-11-2026", "end_date": "10-11-2026", "period_label": "November 2026"}, ["₹1,077.00", "10 days"]),
        ("spending_days", {"start_date": "01-11-2026", "end_date": "20-11-2026", "period_label": "November 2026"}, ["10 days"]),
        ("category_spending", {"category_name": "Food", "start_date": "01-11-2026", "end_date": "20-11-2026", "period_label": "November 2026"}, ["Food", "₹15,630.00"]),
        ("category_highest_percentage", {"start_date": "01-11-2026", "end_date": "20-11-2026", "period_label": "November 2026"}, ["Food", "81.28%"]),
        ("weekly_highest", {"start_date": "01-11-2026", "end_date": "20-11-2026", "period_label": "November 2026"}, ["02-11-2026 to 08-11-2026", "₹10,770.00"]),
        ("category_percentages", {"start_date": "01-11-2026", "end_date": "20-11-2026", "period_label": "November 2026"}, ["Food", "₹15,630.00", "81.28%", "Groceries"]),
        ("weekly_summary", {"start_date": "01-11-2026", "end_date": "20-11-2026", "period_label": "November 2026"}, ["02 Nov – 08 Nov", "₹10,770.00", "16 Nov – 20 Nov", "₹8,050.00"]),
        ("weekly_period_comparison", {"first_start_date": "01-11-2026", "first_end_date": "07-11-2026", "second_start_date": "08-11-2026", "second_end_date": "14-11-2026", "period_label": "November 2026"}, ["1st–7th", "₹10,470.00", "8th–14th", "₹710.00"]),
    ],
)
def test_analytics_node_returns_correct_database_answers(analytics_type, entities, expected_fragments):
    """Exercise the exact analytics_node response logic using the real database."""
    result = ROUTING["analytics_node"]({"entities": {"analytics_type": analytics_type, **entities}})
    response = result["response"]
    for fragment in expected_fragments:
        assert fragment in response
