
"""
End-to-end tests for the SpendCraft monthly budget update workflow.

These tests execute the actual LangGraph workflow while mocking
the budget update tool to protect the real financial database.
"""

import unittest
from unittest.mock import patch

from langchain_core.messages import HumanMessage

from chatbot.graph import build_chatbot_graph


class TestBudgetUpdateEndToEnd(unittest.TestCase):

    def setUp(self):
        # Prepare an existing budget update awaiting user approval.
        self.pending_operation = {
            "operation": "update_budget",
            "proposed": {
                "budget_amount": 30000.0,
                "budget_month": "11-2026",
                "expected_current_amount": 25000.0
            }
        }

    def run_graph_with_response(self, user_response):
        """
        Build and execute a fresh graph for one approval response.

        The checkpointer is disabled for isolated tests, and the
        financial update tool is mocked to prevent database changes.
        """

        # Mock the checkpointer so tests do not use saved conversations.
        with patch("chatbot.graph.get_checkpointer", return_value=None):

            # Mock the budget update tool to protect the real database.
            with patch(
                "chatbot.graph.update_monthly_budget_tool"
            ) as mock_update_tool:

                # Return a successful result if the update is approved.
                mock_update_tool.invoke.return_value = {
                    "success": True,
                    "budget_amount": 30000.0,
                    "previous_amount": 25000.0,
                    "budget_month": "11-2026",
                    "message": "Monthly budget updated successfully."
                }

                # Compile the actual SpendCraft LangGraph workflow.
                graph = build_chatbot_graph()

                # Supply the pending operation and the user's response.
                initial_state = {
                    "messages": [
                        HumanMessage(content=user_response)
                    ],
                    "intent": "edit_budget",
                    "entities": {},
                    "pending_operation": self.pending_operation.copy(),
                    "approval_status": "pending",
                    "approval_decision": "unclear",
                    "needs_clarification": False
                }

                # Run the complete graph.
                result = graph.invoke(initial_state)

                return result, mock_update_tool

    def test_approved_budget_update(self):
        # Explicit approval must execute the budget update tool.
        result, mock_tool = self.run_graph_with_response("Yes")

        self.assertEqual(
            mock_tool.invoke.call_count,
            1,
            "Approved update should execute the budget tool exactly once."
        )

        mock_tool.invoke.assert_called_once_with({
            "budget_amount": 30000.0,
            "budget_month": "11-2026",
            "expected_current_amount": 25000.0
        })

        # The completed operation must be cleared.
        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result.get("approval_status"), "not_required")

    def test_rejected_budget_update(self):
        # Rejection must never execute the budget update tool.
        result, mock_tool = self.run_graph_with_response("No")

        mock_tool.invoke.assert_not_called()

        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result.get("approval_status"), "rejected")
        self.assertEqual(result.get("approval_decision"), "rejected")

    def test_cancelled_budget_update(self):
        # Cancellation must never execute the budget update tool.
        result, mock_tool = self.run_graph_with_response("Cancel")

        mock_tool.invoke.assert_not_called()

        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result.get("approval_status"), "cancelled")
        self.assertEqual(result.get("approval_decision"), "cancelled")

    def test_unclear_budget_response(self):
        # An unclear answer must preserve the pending operation.
        result, mock_tool = self.run_graph_with_response("Maybe later")

        mock_tool.invoke.assert_not_called()

        self.assertEqual(
            result.get("pending_operation"),
            self.pending_operation
        )

        self.assertEqual(result.get("approval_status"), "pending")
        self.assertEqual(result.get("approval_decision"), "unclear")


if __name__ == "__main__":
    unittest.main(verbosity=2)
