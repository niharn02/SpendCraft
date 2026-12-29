
import re
import unittest
from unittest.mock import patch

from chatbot.graph import create_budget_preparation_node


class TestBudgetPreparation(unittest.TestCase):

    # Test a valid budget proposal.
    @patch("chatbot.graph.get_budget", return_value=None)
    def test_valid_budget_proposal(self, mock_get_budget):

        state = {
            "entities": {
                "budget_amount": 15000,
                "budget_month": "11-2026"
            }
        }

        result = create_budget_preparation_node(state)

        self.assertEqual(result["approval_status"], "pending")
        self.assertEqual(
            result["pending_operation"]["operation"],
            "create_budget"
        )
        self.assertEqual(
            result["pending_operation"]["proposed"],
            {
                "budget_amount": 15000.0,
                "budget_month": "11-2026"
            }
        )
        self.assertIn("No database changes have been made", result["response"])
        mock_get_budget.assert_called_once_with("11-2026")

    # Test missing budget amount.
    @patch("chatbot.graph.get_budget")
    def test_missing_budget_amount(self, mock_get_budget):

        state = {
            "entities": {
                "budget_month": "11-2026"
            }
        }

        result = create_budget_preparation_node(state)

        self.assertTrue(result["needs_clarification"])
        self.assertIsNone(result["pending_operation"])
        mock_get_budget.assert_not_called()

    # Test invalid budget amount.
    @patch("chatbot.graph.get_budget")
    def test_invalid_budget_amount(self, mock_get_budget):

        state = {
            "entities": {
                "budget_amount": -5000,
                "budget_month": "11-2026"
            }
        }

        result = create_budget_preparation_node(state)

        self.assertTrue(result["needs_clarification"])
        self.assertIsNone(result["pending_operation"])
        mock_get_budget.assert_not_called()

    # Test invalid month format.
    @patch("chatbot.graph.get_budget")
    def test_invalid_budget_month(self, mock_get_budget):

        state = {
            "entities": {
                "budget_amount": 15000,
                "budget_month": "2026-11"
            }
        }

        result = create_budget_preparation_node(state)

        self.assertTrue(result["needs_clarification"])
        self.assertIsNone(result["pending_operation"])
        mock_get_budget.assert_not_called()

    # Test protection against an existing monthly budget.
    @patch(
        "chatbot.graph.get_budget",
        return_value={"budget_amount": 12000}
    )
    def test_existing_budget(self, mock_get_budget):

        state = {
            "entities": {
                "budget_amount": 15000,
                "budget_month": "11-2026"
            }
        }

        result = create_budget_preparation_node(state)

        self.assertTrue(result["needs_clarification"])
        self.assertIsNone(result["pending_operation"])
        self.assertIn("already exists", result["response"])
        self.assertIn("12,000.00", result["response"])

    # Test that the current month is selected when no month is provided.
    @patch("chatbot.graph.get_budget", return_value=None)
    def test_default_current_month(self, mock_get_budget):

        state = {
            "entities": {
                "budget_amount": 15000
            }
        }

        result = create_budget_preparation_node(state)

        proposed_month = (
            result["pending_operation"]["proposed"]["budget_month"]
        )

        self.assertRegex(proposed_month, r"^\d{2}-\d{4}$")
        self.assertEqual(result["approval_status"], "pending")
        mock_get_budget.assert_called_once_with(proposed_month)


if __name__ == "__main__":
    unittest.main(verbosity=2)
