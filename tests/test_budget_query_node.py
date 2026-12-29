
"""
Unit tests for the SpendCraft monthly budget query node.

These tests mock the budget summary tool so that we can
test the node without accessing or modifying the real database.
"""

import re
import unittest
from unittest.mock import patch

from chatbot.graph import budget_query_node


class TestBudgetQueryNode(unittest.TestCase):

    # Test a month where the user is within their budget.
    @patch("chatbot.graph.get_monthly_budget_summary_tool")
    def test_budget_within_limit(self, mock_summary):

        # Provide a successful monthly budget summary.
        mock_summary.invoke.return_value = {
            "success": True,
            "summary": {
                "budget_exists": True,
                "budget_amount": 20000,
                "total_spending": 5000,
                "remaining_budget": 15000,
                "utilisation_percentage": 25.0
            }
        }

        # Invoke the budget query node.
        result = budget_query_node({
            "entities": {"budget_month": "11-2026"}
        })

        # Verify that the response contains the correct figures.
        self.assertIn("₹20,000.00", result["response"])
        self.assertIn("₹5,000.00", result["response"])
        self.assertIn("₹15,000.00", result["response"])
        self.assertIn("25.0%", result["response"])
        self.assertIn("within your monthly budget", result["response"])

        print("PASS: Budget within limit handled correctly.")

    # Test a month where spending exceeds the budget.
    @patch("chatbot.graph.get_monthly_budget_summary_tool")
    def test_budget_overspending(self, mock_summary):

        # Provide a summary showing spending above the budget.
        mock_summary.invoke.return_value = {
            "success": True,
            "summary": {
                "budget_exists": True,
                "budget_amount": 20000,
                "total_spending": 22000,
                "remaining_budget": -2000,
                "utilisation_percentage": 110.0
            }
        }

        # Invoke the budget query node.
        result = budget_query_node({
            "entities": {"budget_month": "11-2026"}
        })

        # Verify that overspending is reported accurately.
        self.assertIn("₹22,000.00", result["response"])
        self.assertIn("110.0%", result["response"])
        self.assertIn("exceeded your monthly budget", result["response"])
        self.assertIn("₹2,000.00", result["response"])

        print("PASS: Overspending handled correctly.")

    # Test a month with expenses but no monthly budget.
    @patch("chatbot.graph.get_monthly_budget_summary_tool")
    def test_no_budget_with_spending(self, mock_summary):

        # Return spending information without an existing budget.
        mock_summary.invoke.return_value = {
            "success": True,
            "summary": {
                "budget_exists": False,
                "budget_amount": 0,
                "total_spending": 2500,
                "remaining_budget": -2500,
                "utilisation_percentage": None
            }
        }

        # Invoke the budget query node.
        result = budget_query_node({
            "entities": {"budget_month": "09-2026"}
        })

        # Verify that spending is shown even without a budget.
        self.assertIn("No monthly budget has been set", result["response"])
        self.assertIn("₹2,500.00", result["response"])

        # Ensure that the node does not try to display utilisation.
        self.assertNotIn("Budget utilisation", result["response"])

        print("PASS: Spending without a budget handled correctly.")

    # Test a month with neither a budget nor any spending.
    @patch("chatbot.graph.get_monthly_budget_summary_tool")
    def test_no_budget_no_spending(self, mock_summary):

        # Return a summary with no budget and no expenses.
        mock_summary.invoke.return_value = {
            "success": True,
            "summary": {
                "budget_exists": False,
                "budget_amount": 0,
                "total_spending": 0,
                "remaining_budget": 0,
                "utilisation_percentage": None
            }
        }

        # Invoke the budget query node.
        result = budget_query_node({
            "entities": {"budget_month": "12-2026"}
        })

        # Verify that the response handles zero spending.
        self.assertIn("No monthly budget has been set", result["response"])
        self.assertIn("₹0.00", result["response"])

        print("PASS: No budget and no spending handled correctly.")

    # Test the default month when the user does not specify one.
    @patch("chatbot.graph.get_monthly_budget_summary_tool")
    def test_default_current_month(self, mock_summary):

        # Return a valid summary for the current month.
        mock_summary.invoke.return_value = {
            "success": True,
            "summary": {
                "budget_exists": False,
                "budget_amount": 0,
                "total_spending": 0,
                "remaining_budget": 0,
                "utilisation_percentage": None
            }
        }

        # Invoke the node without specifying a month.
        result = budget_query_node({
            "entities": {}
        })

        # Verify that the node passes the current MM-YYYY month.
        requested_month = mock_summary.invoke.call_args.args[0]["budget_month"]

        self.assertRegex(requested_month, r"^\d{2}-\d{4}$")

        print("PASS: Current month selected when no month is specified.")

    # Test a failure returned by the summary tool.
    @patch("chatbot.graph.get_monthly_budget_summary_tool")
    def test_summary_tool_failure(self, mock_summary):

        # Simulate a failure returned by the summary tool.
        mock_summary.invoke.return_value = {
            "success": False,
            "message": "Unable to retrieve the monthly budget summary."
        }

        # Invoke the budget query node.
        result = budget_query_node({
            "entities": {"budget_month": "11-2026"}
        })

        # Verify that the error is handled safely.
        self.assertIn(
            "Unable to retrieve the monthly budget summary.",
            result["response"]
        )

        print("PASS: Summary tool failure handled correctly.")

    # Test an unexpected exception from the summary tool.
    @patch("chatbot.graph.get_monthly_budget_summary_tool")
    def test_unexpected_exception(self, mock_summary):

        # Simulate an unexpected database or execution error.
        mock_summary.side_effect = Exception("Unexpected error")

        # Invoke the budget query node.
        result = budget_query_node({
            "entities": {"budget_month": "11-2026"}
        })

        # Verify that the node returns its safe fallback response.
        self.assertIn(
            "I couldn't retrieve your monthly budget information.",
            result["response"]
        )

        print("PASS: Unexpected exception handled correctly.")


if __name__ == "__main__":

    # Run all budget query node tests.
    unittest.main(verbosity=2)
