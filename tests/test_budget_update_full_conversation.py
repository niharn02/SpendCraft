
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import database
from langchain_core.messages import HumanMessage

from chatbot.graph import build_chatbot_graph, IntentResult


class TestBudgetUpdateFullConversation(unittest.TestCase):

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.test_database_path = (
            Path(self.temp_directory.name) / "test_expenses.db"
        )

        self.database_patcher = patch.object(
            database, "DATABASE_PATH", self.test_database_path
        )
        self.database_patcher.start()

        database.initialise_database()

        self.budget_month = "11-2026"
        self.original_amount = 25000.0
        self.new_amount = 30000.0

        database.create_budget(
            budget_amount=self.original_amount,
            budget_month=self.budget_month
        )

    def tearDown(self):
        self.database_patcher.stop()
        self.temp_directory.cleanup()

    def test_complete_budget_update_conversation(self):

        # Mock the supervisor's structured LLM classification.
        mock_model = Mock()
        mock_structured_model = Mock()

        mock_model.with_structured_output.return_value = (
            mock_structured_model
        )

        mock_structured_model.invoke.return_value = IntentResult(
            intent="edit_budget",
            entities={
                "budget_amount": self.new_amount,
                "budget_month": self.budget_month
            },
            needs_clarification=False
        )

        # Disable persistent memory to keep this test isolated.
        with (
            patch("chatbot.graph.get_checkpointer", return_value=None),
            patch("chatbot.graph.get_chat_model", return_value=mock_model)
        ):
            graph = build_chatbot_graph()

            # Turn 1: User requests a budget update.
            first_result = graph.invoke({
                "messages": [
                    HumanMessage(
                        content=(
                            "Increase my November 2026 budget "
                            "to ₹30,000."
                        )
                    )
                ]
            })

            # Verify that the chatbot prepared a proposal.
            self.assertEqual(
                first_result["approval_status"], "pending"
            )
            self.assertEqual(
                first_result["pending_operation"]["operation"],
                "update_budget"
            )
            self.assertIn(
                "25,000.00", first_result["response"]
            )
            self.assertIn(
                "30,000.00", first_result["response"]
            )

            # Confirm that the database has not changed yet.
            current_budget = database.get_budget(self.budget_month)
            self.assertEqual(
                float(current_budget["budget_amount"]),
                self.original_amount
            )

            # Turn 2: User explicitly approves the proposal.
            second_state = dict(first_result)
            second_state["messages"] = [
                *first_result["messages"],
                HumanMessage(content="Yes")
            ]

            second_result = graph.invoke(second_state)

        # Verify successful execution and database update.
        updated_budget = database.get_budget(self.budget_month)

        self.assertEqual(
            float(updated_budget["budget_amount"]),
            self.new_amount
        )
        self.assertIsNone(second_result.get("pending_operation"))
        self.assertEqual(
            second_result["approval_status"], "not_required"
        )
        self.assertIn(
            "updated successfully",
            second_result["response"].lower()
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
