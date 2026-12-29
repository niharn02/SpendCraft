
"""
Integration tests for the monthly budget approval workflow.

Tests the complete LangGraph flow without:
- Calling the Groq model.
- Writing to the actual financial database.
"""

import unittest
from unittest.mock import patch

from contextlib import ExitStack

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from chatbot.graph import build_chatbot_graph


class TestBudgetApprovalWorkflow(unittest.TestCase):

    def setUp(self):
        """
        Build a fresh graph with mocked external dependencies.
        """

        self.stack = ExitStack()

        # Mock the supervisor so tests do not call Groq.
        def fake_supervisor(state):

            # If a budget is awaiting approval, classify the latest reply.
            if state.get("approval_status") == "pending":

                latest_message = next(
                    (
                        message.content
                        for message in reversed(state.get("messages", []))
                        if isinstance(message, HumanMessage)
                    ),
                    ""
                )

                reply = str(latest_message).strip().lower()

                if reply in ("yes", "y", "approve", "approved"):
                    decision = "approved"

                elif reply in ("no", "n", "reject", "rejected"):
                    decision = "rejected"

                elif reply in ("cancel", "cancelled", "canceled"):
                    decision = "cancelled"

                else:
                    decision = "unclear"

                return {
                    "approval_decision": decision,
                    "needs_clarification": False
                }

            # First turn: prepare a new monthly budget.
            return {
                "intent": "create_budget",
                "entities": {
                    "budget_amount": 15000,
                    "budget_month": "11-2026"
                },
                "needs_clarification": False
            }

        # Patch dependencies before building the graph.
        self.stack.enter_context(
            patch(
                "chatbot.graph.supervisor_node",
                side_effect=fake_supervisor
            )
        )

        self.stack.enter_context(
            patch(
                "chatbot.graph.get_checkpointer",
                return_value=InMemorySaver()
            )
        )

        self.stack.enter_context(
            patch(
                "chatbot.graph.get_budget",
                return_value=None
            )
        )

        self.create_tool = self.stack.enter_context(
            patch("chatbot.graph.create_monthly_budget_tool")
        )

        self.create_tool.invoke.return_value = {
            "success": True,
            "budget_amount": 15000.0,
            "budget_month": "11-2026",
            "message": "Monthly budget created successfully."
        }

        # Build the graph after applying the mocks.
        self.graph = build_chatbot_graph()

        self.config = {
            "configurable": {
                "thread_id": "budget-approval-test"
            }
        }

    def tearDown(self):
        """Stop all mocks after each test."""
        self.stack.close()

    def prepare_budget(self):
        """
        Submit the initial budget request and return its proposal.
        """

        result = self.graph.invoke(
            {
                "messages": [
                    HumanMessage(content="Create a monthly budget")
                ]
            },
            config=self.config
        )

        self.assertEqual(
            result["approval_status"],
            "pending"
        )

        self.assertEqual(
            result["pending_operation"]["operation"],
            "create_budget"
        )

        return result

    def test_approved_budget_is_created(self):

        # Prepare the budget proposal.
        self.prepare_budget()

        # Explicitly approve the proposal.
        result = self.graph.invoke(
            {
                "messages": [
                    HumanMessage(content="Yes")
                ]
            },
            config=self.config
        )

        # Verify that the creation tool received the exact details.
        self.create_tool.invoke.assert_called_once_with({
            "budget_amount": 15000.0,
            "budget_month": "11-2026"
        })

        self.assertIsNone(result["pending_operation"])

        self.assertEqual(
            result["approval_status"],
            "not_required"
        )

        self.assertIn(
            "created successfully",
            result["response"].lower()
        )

    def test_rejected_budget_is_not_created(self):

        # Prepare the budget proposal.
        self.prepare_budget()

        # Reject the proposal.
        result = self.graph.invoke(
            {
                "messages": [
                    HumanMessage(content="No")
                ]
            },
            config=self.config
        )

        # Verify that no creation operation was executed.
        self.create_tool.invoke.assert_not_called()

        self.assertIsNone(result["pending_operation"])

        self.assertEqual(
            result["approval_status"],
            "rejected"
        )

        self.assertIn(
            "rejected",
            result["response"].lower()
        )

    def test_cancelled_budget_is_not_created(self):

        # Prepare the budget proposal.
        self.prepare_budget()

        # Cancel the proposal.
        result = self.graph.invoke(
            {
                "messages": [
                    HumanMessage(content="Cancel")
                ]
            },
            config=self.config
        )

        # Verify that no creation operation was executed.
        self.create_tool.invoke.assert_not_called()

        self.assertIsNone(result["pending_operation"])

        self.assertEqual(
            result["approval_status"],
            "cancelled"
        )

        self.assertIn(
            "cancelled",
            result["response"].lower()
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
