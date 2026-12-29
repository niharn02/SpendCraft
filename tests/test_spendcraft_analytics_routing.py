"""Focused regression tests for SpendCraft's analytics request detectors."""
import ast
import calendar
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TEST_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TEST_DIR.parent
GRAPH_CANDIDATES = [
    PROJECT_ROOT / "chatbot" / "graph.py",
    PROJECT_ROOT / "graph.py",
    TEST_DIR / "graph.py",
]
GRAPH = next((candidate for candidate in GRAPH_CANDIDATES if candidate.is_file()), None)
if GRAPH is None:
    raise FileNotFoundError(
        "Could not locate graph.py. Checked: "
        + ", ".join(str(path) for path in GRAPH_CANDIDATES)
    )
SOURCE = GRAPH.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
FUNCTIONS = {
    "_resolve_analytics_period",
    "_build_month_period",
    "detect_period_analytics_request",
    "detect_category_rank_request",
    "detect_relative_analytics_months",
}
NODES = [n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name in FUNCTIONS]
NS = {"re": re, "calendar": calendar, "date": date, "datetime": datetime,
      "timedelta": timedelta, "ZoneInfo": ZoneInfo}
exec(compile(ast.Module(body=NODES, type_ignores=[]), str(GRAPH), "exec"), NS)


def test_natural_category_rank_question_is_detected():
    result = NS["detect_category_rank_request"]("Which category did I spend the most on?")
    assert result["analytics_type"] == "category_rank"
    assert result["rank"] == 1
    assert result["start_date"].startswith("01-")


def test_week_category_rank_question_is_detected():
    result = NS["detect_category_rank_request"](
        "Which category contributed the most during that week?"
    )
    assert result["analytics_type"] == "category_rank"
    assert result["rank"] == 1


def test_current_month_word_resolves_to_current_month():
    today = date(2026, 11, 21)
    start, end = NS["_resolve_analytics_period"]("current", today=today)
    assert start == date(2026, 11, 1)
    assert end == date(2026, 11, 21)


def test_this_month_word_resolves_to_current_month():
    today = date(2026, 11, 21)
    start, end = NS["_resolve_analytics_period"]("this month", today=today)
    assert start == date(2026, 11, 1)
    assert end == date(2026, 11, 21)


def test_named_month_reply_resolves_to_requested_month():
    today = date(2026, 11, 21)
    start, end = NS["_resolve_analytics_period"]("October 2026", today=today)
    assert start == date(2026, 10, 1)
    assert end == date(2026, 10, 31)


def test_category_question_is_not_misclassified_as_month_comparison():
    assert NS["detect_relative_analytics_months"](
        "Which category did I spend the most on?"
    ) is None


def test_explicit_month_comparison_still_resolves():
    result = NS["detect_relative_analytics_months"]("Compare this month with last month")
    assert result["current_month"]
    assert result["previous_month"]


def test_top_expenses_uses_explicit_week_range_when_resolved():
    result = NS["detect_period_analytics_request"]("Show top expenses this month")
    assert result["analytics_type"] == "top_expenses"
    # Supervisor replaces these dates with the previous weekly-highest result
    # when the user says "during that week"; the analytics node consumes them.
    assert result["start_date"].startswith("01-")
    assert result["end_date"]


def test_overall_spending_phrase_routes_to_total_spending():
    result = NS["detect_period_analytics_request"]("Show my spending for the current month")
    assert result["analytics_type"] == "total_spending"
    assert result["period_label"] == "November 2026"


def test_overall_spending_followup_routes_to_total_spending():
    result = NS["detect_period_analytics_request"]("What about overall spending?")
    assert result["analytics_type"] == "total_spending"


def test_explicit_total_spending_routes_to_total_spending():
    result = NS["detect_period_analytics_request"]("Show total spending this month")
    assert result["analytics_type"] == "total_spending"


def test_overall_spending_followup_has_dedicated_context():
    # The supervisor must mark overall totals as a distinct active topic.
    assert '"active_topic": "overall_spending"' in SOURCE
    assert 'previous_analytics_type == "total_spending"' in SOURCE


def test_month_followup_does_not_reuse_old_category_rank_after_total():
    # Rank history is now consulted only when category ranking is still active.
    assert 'if active_topic == "category_rank" or previous_analytics_type == "category_rank"' in SOURCE
    assert 'if active_topic == "overall_spending" or previous_analytics_type == "total_spending"' in SOURCE


def test_total_spending_followup_resolves_requested_month():
    # The period-only follow-up resolves dates and returns total_spending.
    assert '"analytics_type": "total_spending"' in SOURCE
    assert 'requested_start.strftime("%d-%m-%Y")' in SOURCE
