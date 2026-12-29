
"""
Integration tests for the SpendCraft monthly budget update workflow.

These tests use a temporary SQLite database so the real
financial database and user records remain untouched.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from langchain_core.messages import HumanMessage

from chatbot.graph import build_chatbot_graph


class TestBudgetUpdateDatabaseIntegration(unittest.TestCase):

    def setUp(self):
        # Create a separate temporary directory for the test database.
        self.temp_directory = tempfile.TemporaryDirectory()

        self.test_database_path = (
            Path(self.temp_directory.name) / "test_expenses.db"
        )

        # Redirect database connections to the temporary database.
        self.database_path_patcher = patch.object(
            database,
            "DATABASE_PATH",
            self.test_database_path
        )
        self.database_path_patcher.start()

        # Create the database tables and default categories.
        database.initialise_database()

        # Insert an existing monthly budget for testing.
        self.budget_month = "11-2026"
        self.original_amount = 25000.0

        database.create_budget(
            budget_amount=self.original_amount,
            budget_month=self.budget_month
        )

    def tearDown(self):
        # Restore the original database path.
        self.database_path_patcher.stop()

        # Remove the temporary database and directory.
        self.temp_directory.cleanup()

    def run_graph_with_response(self, user_response):
        """
        Execute the actual LangGraph workflow without mocking
        the monthly budget update tool.
        """

        # Disable persistent conversation memory for this test.
        with patch(
            "chatbot.graph.get_checkpointer",
            return_value=None
        ):
            graph = build_chatbot_graph()

            # Prepare the budget update awaiting approval.
            initial_state = {
                "messages": [
                    HumanMessage(content=user_response)
                ],
                "intent": "edit_budget",
                "entities": {},
                "pending_operation": {
                    "operation": "update_budget",
                    "proposed": {
                        "budget_amount": 30000.0,
                        "budget_month": self.budget_month,
                        "expected_current_amount": self.original_amount
                    }
                },
                "approval_status": "pending",
                "approval_decision": "unclear",
                "needs_clarification": False
            }

            # Run the real graph and database update workflow.
            return graph.invoke(initial_state)

    def test_approved_update_changes_database(self):
        # Approving the proposal must update the actual test database.
        result = self.run_graph_with_response("Yes")

        updated_budget = database.get_budget(self.budget_month)

        self.assertIsNotNone(updated_budget)
        self.assertEqual(
            float(updated_budget["budget_amount"]),
            30000.0
        )

        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result.get("approval_status"), "not_required")

        self.assertIn(
            "updated successfully",
            result.get("response", "").lower()
        )

    def test_rejected_update_does_not_change_database(self):
        # Rejecting the proposal must preserve the original budget.
        result = self.run_graph_with_response("No")

        current_budget = database.get_budget(self.budget_month)

        self.assertEqual(
            float(current_budget["budget_amount"]),
            self.original_amount
        )

        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result.get("approval_status"), "rejected")

    def test_cancelled_update_does_not_change_database(self):
        # Cancelling the proposal must preserve the original budget.
        result = self.run_graph_with_response("Cancel")

        current_budget = database.get_budget(self.budget_month)

        self.assertEqual(
            float(current_budget["budget_amount"]),
            self.original_amount
        )

        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result.get("approval_status"), "cancelled")

    def test_unclear_response_does_not_change_database(self):
        # An unclear response must not execute the update.
        result = self.run_graph_with_response("Maybe later")

        current_budget = database.get_budget(self.budget_month)

        self.assertEqual(
            float(current_budget["budget_amount"]),
            self.original_amount
        )

        self.assertIsNotNone(result.get("pending_operation"))
        self.assertEqual(result.get("approval_status"), "pending")
        self.assertEqual(result.get("approval_decision"), "unclear")

    def test_changed_budget_is_not_overwritten(self):
        # Simulate another update after the proposal was prepared.
        database.create_budget(
            budget_amount=26000.0,
            budget_month=self.budget_month
        )

        # The pending proposal still expects the original ₹25,000.
        result = self.run_graph_with_response("Yes")

        current_budget = database.get_budget(self.budget_month)

        # The newer ₹26,000 budget must remain unchanged.
        self.assertEqual(
            float(current_budget["budget_amount"]),
            26000.0
        )

        self.assertIn(
            "changed since the proposal",
            result.get("response", "").lower()
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
