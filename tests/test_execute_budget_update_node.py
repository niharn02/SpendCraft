
"""
Unit tests for the monthly budget update execution node.

The budget update tool is mocked so these tests do not
modify the actual SpendCraft financial database.
"""

import unittest
from unittest.mock import patch

from chatbot.graph import execute_budget_update_node


class TestExecuteBudgetUpdateNode(unittest.TestCase):

    # Prepare a valid approved budget update operation.
    def setUp(self):

        self.state = {
            "pending_operation": {
                "operation": "update_budget",
                "proposed": {
                    "budget_amount": 30000,
                    "budget_month": "11-2026",
                    "expected_current_amount": 25000
                }
            },
            "approval_status": "approved",
            "approval_decision": "approved"
        }

    # Test successful execution after explicit approval.
    @patch("chatbot.graph.update_monthly_budget_tool")
    def test_approved_budget_update_success(self, mock_update_tool):

        mock_update_tool.invoke.return_value = {
            "success": True,
            "budget_amount": 30000.0,
            "previous_amount": 25000.0,
            "budget_month": "11-2026",
            "message": "Monthly budget updated successfully."
        }

        result = execute_budget_update_node(self.state)

        # Verify that the exact approved values were passed to the tool.
        mock_update_tool.invoke.assert_called_once_with({
            "budget_amount": 30000,
            "budget_month": "11-2026",
            "expected_current_amount": 25000
        })

        self.assertIsNone(result["pending_operation"])
        self.assertEqual(result["approval_status"], "not_required")
        self.assertEqual(result["approval_decision"], "unclear")
        self.assertIn("updated successfully", result["response"])
        self.assertIn("₹25,000.00", result["response"])
        self.assertIn("₹30,000.00", result["response"])

        print("PASS: Approved monthly budget update executed.")

    # Test that an update cannot execute without explicit approval.
    @patch("chatbot.graph.update_monthly_budget_tool")
    def test_budget_update_without_approval(self, mock_update_tool):

        self.state["approval_status"] = "pending"
        self.state["approval_decision"] = "unclear"

        result = execute_budget_update_node(self.state)

        # Verify that the update tool was never called.
        mock_update_tool.invoke.assert_not_called()

        self.assertIn("blocked", result["response"].lower())

        print("PASS: Budget update blocked without approval.")

    # Test that another operation cannot execute as a budget update.
    @patch("chatbot.graph.update_monthly_budget_tool")
    def test_invalid_pending_operation(self, mock_update_tool):

        self.state["pending_operation"]["operation"] = "create_budget"

        result = execute_budget_update_node(self.state)

        # Verify that the update tool was never called.
        mock_update_tool.invoke.assert_not_called()

        self.assertIn("No valid", result["response"])

        print("PASS: Invalid pending operation rejected.")

    # Test that a failed update is handled safely.
    @patch("chatbot.graph.update_monthly_budget_tool")
    def test_budget_update_failure(self, mock_update_tool):

        mock_update_tool.invoke.return_value = {
            "success": False,
            "changed": True,
            "message": (
                "The existing budget has changed since "
                "the proposal was prepared."
            )
        }

        result = execute_budget_update_node(self.state)

        # Verify that the failure message is returned.
        self.assertIn("changed since", result["response"])

        # Verify that the completed attempt is cleared.
        self.assertIsNone(result["pending_operation"])
        self.assertEqual(result["approval_status"], "not_required")

        print("PASS: Failed budget update handled safely.")

    # Test unexpected errors from the update tool.
    @patch("chatbot.graph.update_monthly_budget_tool")
    def test_unexpected_update_error(self, mock_update_tool):

        mock_update_tool.invoke.side_effect = Exception(
            "Unexpected database error"
        )

        result = execute_budget_update_node(self.state)

        self.assertIn("Something went wrong", result["response"])
        self.assertIsNone(result["pending_operation"])

        print("PASS: Unexpected update error handled safely.")


if __name__ == "__main__":

    # Run all monthly budget update execution tests.
    unittest.main(verbosity=2)
