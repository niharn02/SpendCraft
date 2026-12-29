
"""
Unit tests for the monthly budget creation tool.

The database functions are mocked so these tests do not
modify the actual SpendCraft financial database.
"""

import unittest
from unittest.mock import patch

from chatbot.tools import create_monthly_budget_tool


class TestCreateMonthlyBudgetTool(unittest.TestCase):

    # Test successful creation of a new monthly budget.
    @patch("chatbot.tools.create_budget")
    @patch("chatbot.tools.get_budget")
    def test_create_budget_success(self, mock_get_budget, mock_create_budget):

        # Confirm that no budget exists for the requested month.
        mock_get_budget.return_value = None

        # Execute the creation tool.
        result = create_monthly_budget_tool.invoke({
            "budget_amount": 25000,
            "budget_month": "11-2026"
        })

        # Verify that the database creation function was called.
        mock_create_budget.assert_called_once_with(
            budget_amount=25000,
            budget_month="11-2026"
        )

        # Verify the successful response.
        self.assertTrue(result["success"])
        self.assertFalse(result["already_exists"])
        self.assertEqual(result["budget_amount"], 25000.0)

        print("PASS: Monthly budget created successfully.")

    # Test that an existing budget cannot be overwritten.
    @patch("chatbot.tools.create_budget")
    @patch("chatbot.tools.get_budget")
    def test_existing_budget_not_overwritten(
        self,
        mock_get_budget,
        mock_create_budget
    ):

        # Simulate an existing budget for the requested month.
        mock_get_budget.return_value = {
            "budget_id": 1,
            "budget_amount": 20000,
            "budget_month": "11-2026"
        }

        # Attempt to create another budget for the same month.
        result = create_monthly_budget_tool.invoke({
            "budget_amount": 30000,
            "budget_month": "11-2026"
        })

        # Verify that the existing budget was not overwritten.
        mock_create_budget.assert_not_called()

        self.assertFalse(result["success"])
        self.assertTrue(result["already_exists"])

        print("PASS: Existing monthly budget was protected.")

    # Test validation errors returned by the database function.
    @patch("chatbot.tools.create_budget")
    @patch("chatbot.tools.get_budget")
    def test_invalid_budget_amount(
        self,
        mock_get_budget,
        mock_create_budget
    ):

        # Confirm that the requested month has no existing budget.
        mock_get_budget.return_value = None

        # Simulate database validation rejecting the amount.
        mock_create_budget.side_effect = ValueError(
            "Budget amount must be greater than zero."
        )

        # Attempt to create a budget with an invalid amount.
        result = create_monthly_budget_tool.invoke({
            "budget_amount": -5000,
            "budget_month": "11-2026"
        })

        # Verify that the validation error is returned.
        self.assertFalse(result["success"])
        self.assertIn("greater than zero", result["message"])

        print("PASS: Invalid budget amount rejected.")

    # Test unexpected database errors.
    @patch("chatbot.tools.get_budget")
    def test_unexpected_database_error(self, mock_get_budget):

        # Simulate an unexpected database error.
        mock_get_budget.side_effect = Exception("Database error")

        # Attempt to create a monthly budget.
        result = create_monthly_budget_tool.invoke({
            "budget_amount": 25000,
            "budget_month": "11-2026"
        })

        # Verify that a safe error response is returned.
        self.assertFalse(result["success"])
        self.assertIn("Unable to create", result["message"])

        print("PASS: Unexpected database error handled safely.")


if __name__ == "__main__":

    # Run all monthly budget creation tool tests.
    unittest.main(verbosity=2)
