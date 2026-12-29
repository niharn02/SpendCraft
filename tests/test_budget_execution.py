
import unittest
from unittest.mock import patch

from chatbot.graph import execute_budget_creation_node


class TestBudgetExecution(unittest.TestCase):

    # Test successful budget creation after approval.
    @patch("chatbot.graph.create_monthly_budget_tool")
    def test_approved_budget_creation(self, mock_tool):

        mock_tool.invoke.return_value = {
            "success": True,
            "budget_amount": 15000.0,
            "budget_month": "11-2026"
        }

        state = {
            "approval_status": "approved",
            "approval_decision": "approved",
            "pending_operation": {
                "operation": "create_budget",
                "proposed": {
                    "budget_amount": 15000.0,
                    "budget_month": "11-2026"
                }
            }
        }

        result = execute_budget_creation_node(state)

        mock_tool.invoke.assert_called_once_with({
            "budget_amount": 15000.0,
            "budget_month": "11-2026"
        })

        self.assertIsNone(result["pending_operation"])
        self.assertEqual(result["approval_status"], "not_required")
        self.assertIn("created successfully", result["response"])

    # Test that execution is blocked without approval.
    @patch("chatbot.graph.create_monthly_budget_tool")
    def test_execution_without_approval(self, mock_tool):

        state = {
            "approval_status": "pending",
            "approval_decision": "unclear",
            "pending_operation": {
                "operation": "create_budget",
                "proposed": {
                    "budget_amount": 15000.0,
                    "budget_month": "11-2026"
                }
            }
        }

        result = execute_budget_creation_node(state)

        mock_tool.invoke.assert_not_called()
        self.assertIn("not created", result["response"])

    # Test that rejected budgets cannot be executed.
    @patch("chatbot.graph.create_monthly_budget_tool")
    def test_rejected_budget(self, mock_tool):

        state = {
            "approval_status": "rejected",
            "approval_decision": "rejected",
            "pending_operation": None
        }

        result = execute_budget_creation_node(state)

        mock_tool.invoke.assert_not_called()
        self.assertIn("not created", result["response"])

    # Test that the wrong operation cannot reach budget execution.
    @patch("chatbot.graph.create_monthly_budget_tool")
    def test_wrong_operation(self, mock_tool):

        state = {
            "approval_status": "approved",
            "approval_decision": "approved",
            "pending_operation": {
                "operation": "create_expense",
                "proposed": {}
            }
        }

        result = execute_budget_creation_node(state)

        mock_tool.invoke.assert_not_called()
        self.assertIn("not a monthly budget creation", result["response"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
