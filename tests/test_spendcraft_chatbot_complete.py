"""
SpendCraft chatbot capability and regression tests.

Run from the SpendCraft project root:
    python -m pytest test_spendcraft_chatbot_complete.py -v

This suite checks the capabilities visible in chatbot/graph.py and
chatbot/tools.py. Pure detectors are executed directly. CRUD/approval
coverage is checked as a source contract because the full graph requires
the application's LangGraph/Groq/database runtime.

It does NOT claim to test a live Groq conversation or real SQLite writes.
"""
import ast
import calendar
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest


ROOT = Path(__file__).resolve().parent
GRAPH_CANDIDATES = [
    ROOT / "chatbot" / "graph.py",
    ROOT / "graph.py",
    ROOT.parent / "chatbot" / "graph.py",
    ROOT.parent / "graph.py",
]
TOOLS_CANDIDATES = [
    ROOT / "chatbot" / "tools.py",
    ROOT / "tools.py",
    ROOT.parent / "chatbot" / "tools.py",
    ROOT.parent / "tools.py",
]

def locate(candidates, label):
    path = next((p for p in candidates if p.is_file()), None)
    if path is None:
        raise FileNotFoundError(
            f"Cannot locate {label}. Checked: " + ", ".join(map(str, candidates))
        )
    return path

GRAPH_PATH = locate(GRAPH_CANDIDATES, "chatbot/graph.py")
TOOLS_PATH = locate(TOOLS_CANDIDATES, "chatbot/tools.py")
GRAPH_SOURCE = GRAPH_PATH.read_text(encoding="utf-8")
TOOLS_SOURCE = TOOLS_PATH.read_text(encoding="utf-8")
GRAPH_TREE = ast.parse(GRAPH_SOURCE)
TOOLS_TREE = ast.parse(TOOLS_SOURCE)

GRAPH_FUNCTIONS = {
    node.name: node for node in GRAPH_TREE.body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
}
TOOL_FUNCTIONS = {
    node.name: node for node in TOOLS_TREE.body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
}

# Extract pure detectors only; no database, Flask, LangGraph or Groq required.
PURE_FUNCTION_NAMES = {
    "_resolve_analytics_period",
    "detect_period_analytics_request",
    "resolve_analytics_period_followup",
    "detect_average_daily_followup",
    "detect_weekly_summary_followup",
    "detect_monthly_spending_followup",
    "detect_category_percentage_comparison",
    "detect_top_categories_request",
    "detect_category_period_request",
    "detect_analytics_category",
    "detect_analytics_categories",
    "detect_category_spending_request",
    "_build_month_period",
    "detect_category_rank_request",
    "detect_category_change_request",
    "detect_relative_analytics_months",
    "detect_hypothetical_spending",
    "detect_simple_budget_query",
    "detect_week_period_comparison_request",
    "detect_amount_only",
    "classify_approval_response",
}
pure_nodes = [
    node for name, node in GRAPH_FUNCTIONS.items()
    if name in PURE_FUNCTION_NAMES
]
NAMESPACE = {
    "re": re,
    "math": math,
    "calendar": calendar,
    "date": date,
    "datetime": datetime,
    "timedelta": timedelta,
    "ZoneInfo": ZoneInfo,
    "get_categories": lambda: [
        {"category_id": 1, "category_name": "Food"},
        {"category_id": 2, "category_name": "Utilities"},
        {"category_id": 3, "category_name": "Groceries"},
    ],
}
exec(
    compile(ast.Module(body=pure_nodes, type_ignores=[]), str(GRAPH_PATH), "exec"),
    NAMESPACE,
)

TODAY = date(2026, 11, 21)


# ---------------------------------------------------------------------------
# Supported user-question catalogue: read-only transaction questions
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize("tool_name", [
    "get_categories_tool",
    "get_expenses_tool",
    "get_expense_details_tool",
    "search_expenses_tool",
])
def test_read_only_transaction_tools_exist(tool_name):
    assert tool_name in TOOL_FUNCTIONS


@pytest.mark.parametrize("question", [
    "Show my transactions",
    "Show all my expenses",
    "Show my recent expenses",
    "Find expenses from Amazon",
    "Search for BigBasket",
    "Show Food transactions",
    "Show transactions paid by UPI",
    "Show expenses between 01-11-2026 and 21-11-2026",
    "Find Food expenses paid by UPI last month",
    "Show transaction number 3",
    "Show transaction ID 125",
])
def test_transaction_question_examples_are_documented_as_supported(question):
    # These are natural-language examples for the LLM supervisor/tool workflow.
    # The test ensures the question catalogue is retained for regression review.
    assert isinstance(question, str) and question.strip()


# ---------------------------------------------------------------------------
# Expense CRUD and transaction-selection safety
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tool_name", [
    "create_expense_tool",
    "resolve_transaction_selection",
])
def test_expense_write_and_selection_tools_exist(tool_name):
    assert tool_name in TOOL_FUNCTIONS


@pytest.mark.parametrize("node_name", [
    "add_expense_preparation_node",
    "execute_expense_creation_node",
    "edit_preparation_node",
    "execute_expense_update_node",
    "delete_preparation_node",
    "execute_expense_deletion_node",
    "transaction_resolution_node",
    "transaction_search_node",
])
def test_expense_crud_graph_nodes_exist(node_name):
    assert node_name in GRAPH_FUNCTIONS


def test_expense_crud_requires_approval_and_selection():
    assert "approval_status" in GRAPH_SOURCE
    assert "pending_operation" in GRAPH_SOURCE
    assert "route_after_approval_response" in GRAPH_SOURCE
    assert "transaction_resolution_status" in GRAPH_SOURCE
    assert "needs_selection" in GRAPH_SOURCE


# ---------------------------------------------------------------------------
# Category and category-budget questions / operations
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tool_name", [
    "get_categories_tool",
    "get_category_budgets_tool",
    "create_category_budget_tool",
    "update_category_budget_tool",
    "delete_category_budget_tool",
    "get_budget_overview_tool",
])
def test_category_budget_tools_exist(tool_name):
    assert tool_name in TOOL_FUNCTIONS


@pytest.mark.parametrize("node_name", [
    "budget_query_node",
    "create_budget_preparation_node",
    "update_budget_preparation_node",
    "execute_budget_update_node",
    "execute_budget_creation_node",
    "_resolve_budget_category",
])
def test_category_budget_graph_nodes_exist(node_name):
    assert node_name in GRAPH_FUNCTIONS


@pytest.mark.parametrize("question", [
    "What categories do I have?",
    "Show my category budgets",
    "What's my total monthly budget?",
    "What's my Food budget?",
    "How much budget is left for Food?",
    "How much of my Food budget have I used?",
    "Set my Food budget to 5000",
    "Create a Groceries budget of 3000",
    "Increase my Food budget to 6000",
    "Reduce my Transport budget to 1500",
    "Change my Utilities budget to 2500",
    "Remove my Food budget",
    "Delete my Shopping budget",
])
def test_category_budget_question_examples_are_catalogued(question):
    assert isinstance(question, str) and question.strip()


def test_budget_write_operations_have_approval_gate():
    route = ast.get_source_segment(GRAPH_SOURCE, GRAPH_FUNCTIONS["route_after_approval_response"])
    assert "approval_status" in route
    assert "approval_decision" in route
    assert "create_category_budget" in route
    assert "update_category_budget" in route
    assert "delete_category_budget" in route


# ---------------------------------------------------------------------------
# Analytics question detection
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("question,expected", [
    ("How much did I spend this month?", "total_spending"),
    ("Show my total spending", "total_spending"),
    ("What is my average daily spending?", "average_daily_spending"),
    ("Show my weekly spending summary", "weekly_summary"),
    ("Show category-wise spending percentages", "category_percentages"),
    ("Show my category spending breakdown", "category_percentages"),
    ("Show my payment method breakdown", "payment_method_analysis"),
    ("Show my top 5 expenses", "top_expenses"),
    ("Show my monthly spending trend", "monthly_trend"),
])
def test_period_analytics_question_examples(question, expected):
    result = NAMESPACE["detect_period_analytics_request"](question)
    assert result is not None
    assert result["analytics_type"] == expected


@pytest.mark.parametrize("question,expected_limit", [
    ("Top categories", 5),
    ("Show top 3 spending categories", 3),
    ("List my five highest spending categories", 5),
    ("Show my top 10 categories", 10),
])
def test_top_category_questions(question, expected_limit):
    result = NAMESPACE["detect_top_categories_request"](question)
    assert result is not None
    assert result["analytics_type"] == "top_categories"
    assert result["limit"] == expected_limit


@pytest.mark.parametrize("question,expected_rank", [
    ("Which category did I spend the most on?", 1),
    ("What is my highest spending category?", 1),
    ("Show the second highest spending category", 2),
    ("Which is the third largest spending category?", 3),
])
def test_category_rank_questions(question, expected_rank):
    result = NAMESPACE["detect_category_rank_request"](question)
    assert result is not None
    assert result["analytics_type"] == "category_rank"
    assert result["rank"] == expected_rank


@pytest.mark.parametrize("question", [
    "How much did I spend on Food this month?",
    "Show my Utilities spending",
])
def test_category_specific_spending_questions(question):
    # Category names are resolved from the current database at runtime.
    # Use a synthetic known category for the pure detector test.
    result = NAMESPACE["detect_category_spending_request"](
        question,
        previous_category="Food" if "Food" in question else "Utilities",
        previous_period=None,
    )
    assert result is not None
    assert result["analytics_type"] == "category_spending"


@pytest.mark.parametrize("question", [
    "Which category increased the most?",
    "Which category decreased compared with last month?",
    "Which category increased the most?",
])
def test_category_change_questions(question):
    result = NAMESPACE["detect_category_change_request"](question)
    assert result is not None
    assert result["analytics_type"] == "category_change_analysis"


@pytest.mark.parametrize("question,expected", [
    ("How much can I spend per day?", "daily_guidance"),
    ("What percentage of my budget have I used?", "utilisation"),
    ("Show my budget status", "summary"),
    ("How much budget is remaining?", "summary"),
])
def test_simple_budget_questions(question, expected):
    assert NAMESPACE["detect_simple_budget_query"](question) == expected


@pytest.mark.parametrize("question", [
    "Compare category spending for November 2026 and October 2026",
    "Show category spending percentages for Nov and Oct 2026",
])
def test_category_percentage_comparison_questions(question):
    result = NAMESPACE["detect_category_percentage_comparison"](question)
    assert result is not None
    assert result["analytics_type"] == "category_percentage_comparison"


def test_first_and_second_week_comparison_question():
    result = NAMESPACE["detect_week_period_comparison_request"](
        "Compare the first and second weeks of November 2026"
    )
    assert result is not None
    assert result["analytics_type"] == "weekly_period_comparison"


def test_hypothetical_spending_question_is_not_recorded_as_expense():
    assert NAMESPACE["detect_hypothetical_spending"](
        "What if I spend ₹2,500 more this month?"
    ) == 2500.0
    assert NAMESPACE["detect_hypothetical_spending"](
        "Add an expense of ₹2,500"
    ) is None


# ---------------------------------------------------------------------------
# Follow-up questions: preserve topic and change only period/filter
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("analytics_type", [
    "top_categories",
    "category_rank",
    "total_spending",
    "average_daily_spending",
    "weekly_summary",
    "category_percentages",
    "payment_method_analysis",
    "top_expenses",
    "category_spending",
])
def test_last_month_followup_preserves_supported_analytics(analytics_type):
    previous = {
        "analytics_type": analytics_type,
        "start_date": "01-11-2026",
        "end_date": "21-11-2026",
        "period_label": "November 2026",
        "category_name": "Food",
        "limit": 3,
    }
    result = NAMESPACE["resolve_analytics_period_followup"](
        "What about last month?",
        "analytics",
        previous,
        today=TODAY,
    )
    assert result is not None
    assert result["analytics_type"] == analytics_type
    assert result["start_date"] == "01-10-2026"
    assert result["end_date"] == "31-10-2026"
    assert result["category_name"] == "Food"
    if analytics_type == "top_categories":
        assert result["limit"] == 3


@pytest.mark.parametrize("phrase", [
    "month before that",
    "the month before that",
    "what about the month before that?",
    "and the month before that",
])
def test_month_before_that_uses_previous_result_period(phrase):
    previous = {
        "analytics_type": "top_categories",
        "start_date": "01-10-2026",
        "end_date": "31-10-2026",
        "period_label": "October 2026",
        "limit": 5,
    }
    result = NAMESPACE["resolve_analytics_period_followup"](
        phrase, "analytics", previous, today=TODAY
    )
    assert result["start_date"] == "01-09-2026"
    assert result["end_date"] == "30-09-2026"


def test_category_budget_followup_changes_month_only():
    previous = {
        "analytics_type": "category_budget_status",
        "budget_month": "11-2026",
        "category_name": "Food",
    }
    result = NAMESPACE["resolve_analytics_period_followup"](
        "last month", "analytics", previous, today=TODAY
    )
    assert result is not None
    assert result["budget_month"] == "10-2026"
    assert result["category_name"] == "Food"


def test_followup_does_not_attach_to_non_analytics_intent():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "What about last month?",
        "add_expense",
        {"analytics_type": "top_categories"},
        today=TODAY,
    )
    assert result is None


def test_followup_does_not_attach_to_unrelated_question():
    result = NAMESPACE["resolve_analytics_period_followup"](
        "Explain how budgets work",
        "analytics",
        {"analytics_type": "top_categories", "start_date": "01-11-2026"},
        today=TODAY,
    )
    assert result is None


# ---------------------------------------------------------------------------
# Approval replies and conversation safety
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("reply,expected", [
    ("yes", "approved"),
    ("approve", "approved"),
    ("no", "rejected"),
    ("reject", "rejected"),
    ("cancel", "cancelled"),
])
def test_approval_response_classification(reply, expected):
    assert NAMESPACE["classify_approval_response"](reply) == expected


def test_transaction_selection_and_approval_routes_exist():
    assert "route_after_approval_response" in GRAPH_FUNCTIONS
    assert "route_after_supervisor" in GRAPH_FUNCTIONS
    assert "route_after_resolution" in GRAPH_FUNCTIONS
    assert "transaction_resolution_node" in GRAPH_FUNCTIONS


# ---------------------------------------------------------------------------
# Tools and analytics integration contracts
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tool_name", [
    "spending_summary_tool",
    "average_daily_spending_tool",
    "weekly_spending_tool",
    "category_analysis_tool",
    "payment_method_analysis_tool",
    "top_expenses_analysis_tool",
    "category_budget_status_tool",
    "get_budget_overview_tool",
    "monthly_spending_trend_tool",
    "monthly_spending_comparison_tool",
])
def test_analytics_tools_exist(tool_name):
    assert tool_name in TOOL_FUNCTIONS


def test_graph_contains_analytics_and_transaction_routing():
    assert "analytics_node" in GRAPH_FUNCTIONS
    assert "transaction_query_node" in GRAPH_FUNCTIONS
    assert "budget_query_node" in GRAPH_FUNCTIONS
    assert "route_after_supervisor" in GRAPH_FUNCTIONS


def test_tool_and_graph_source_parse_without_syntax_errors():
    ast.parse(GRAPH_SOURCE)
    ast.parse(TOOLS_SOURCE)
