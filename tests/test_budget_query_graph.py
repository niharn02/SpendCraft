
"""
Integration tests for the SpendCraft monthly budget query workflow.

These tests verify that the compiled LangGraph workflow:
1. Receives a monthly budget query.
2. Routes it to the budget_query node.
3. Returns the correct financial information.

The supervisor and budget tool are mocked to avoid Groq API calls
and changes to the actual financial database.
"""

import unittest
from unittest.mock import patch

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from chatbot.graph import build_chatbot_graph


class TestBudgetQueryGraph(unittest.TestCase):

    # Run a budget query through the compiled LangGraph workflow.
    def run_budget_query(self, summary):

        # Mock the supervisor, checkpointer and budget summary tool.
        with (
            patch("chatbot.graph.supervisor_node") as mock_supervisor,
            patch(
                "chatbot.graph.get_checkpointer",
                return_value=InMemorySaver()
            ),
            patch(
                "chatbot.graph.get_monthly_budget_summary_tool"
            ) as mock_summary
        ):

            # Make the supervisor classify the request as budget_query.
            mock_supervisor.return_value = {
                "intent": "budget_query",
                "entities": {
                    "budget_month": "11-2026"
                },
                "needs_clarification": False,
                "response": ""
            }

            # Provide the predetermined monthly budget summary.
            mock_summary.invoke.return_value = {
                "success": True,
                "summary": summary
            }

            # Build the actual compiled LangGraph workflow.
            chatbot = build_chatbot_graph()

            # Submit a monthly budget question to the graph.
            result = chatbot.invoke(
                {
                    "messages": [
                        HumanMessage(
                            content="How much of my November budget is remaining?"
                        )
                    ]
                },
                config={
                    "configurable": {
                        "thread_id": "budget-query-integration-test"
                    }
                }
            )

            # Return the graph response and mocked tool for assertions.
            return result, mock_summary

    # Test routing and response when the user is within budget.
    def test_budget_within_limit(self):

        # Prepare a monthly budget summary.
        summary = {
            "budget_exists": True,
            "budget_amount": 20000,
            "total_spending": 5000,
            "remaining_budget": 15000,
            "utilisation_percentage": 25.0
        }

        # Execute the compiled graph.
        result, mock_summary = self.run_budget_query(summary)

        # Verify that the budget summary tool was called.
        mock_summary.invoke.assert_called_once_with({
            "budget_month": "11-2026"
        })

        # Verify that the graph returned the correct information.
        self.assertIn("₹20,000.00", result["response"])
        self.assertIn("₹5,000.00", result["response"])
        self.assertIn("₹15,000.00", result["response"])
        self.assertIn("25.0%", result["response"])

        print("PASS: Graph routed and returned the within-budget summary.")

    # Test routing and response when the user exceeds the budget.
    def test_budget_overspending(self):

        # Prepare a summary showing that spending exceeds the budget.
        summary = {
            "budget_exists": True,
            "budget_amount": 20000,
            "total_spending": 22000,
            "remaining_budget": -2000,
            "utilisation_percentage": 110.0
        }

        # Execute the compiled graph.
        result, mock_summary = self.run_budget_query(summary)

        # Verify that the correct monthly summary was requested.
        mock_summary.invoke.assert_called_once_with({
            "budget_month": "11-2026"
        })

        # Verify that overspending is reported correctly.
        self.assertIn("₹22,000.00", result["response"])
        self.assertIn("110.0%", result["response"])
        self.assertIn("exceeded your monthly budget", result["response"])
        self.assertIn("₹2,000.00", result["response"])

        print("PASS: Graph routed and reported overspending correctly.")

    # Test routing when spending exists but no budget is set.
    def test_no_budget_with_spending(self):

        # Prepare a summary without an existing monthly budget.
        summary = {
            "budget_exists": False,
            "budget_amount": 0,
            "total_spending": 2500,
            "remaining_budget": -2500,
            "utilisation_percentage": None
        }

        # Execute the compiled graph.
        result, mock_summary = self.run_budget_query(summary)

        # Verify that the summary tool was called.
        mock_summary.invoke.assert_called_once_with({
            "budget_month": "11-2026"
        })

        # Verify that spending is still reported.
        self.assertIn("No monthly budget has been set", result["response"])
        self.assertIn("₹2,500.00", result["response"])

        print("PASS: Graph reported spending without an existing budget.")


if __name__ == "__main__":

    # Execute all integration tests.
    unittest.main(verbosity=2)
