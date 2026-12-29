
"""
Tests for SpendCraft monthly budget update approval handling.

Checks rejection, cancellation, unclear responses,
and approval routing without executing financial operations.
"""

import unittest

from langchain_core.messages import HumanMessage

from chatbot.graph import (
    approval_response_node,
    classify_approval_response,
    route_after_approval_response,
)


class TestBudgetUpdateApproval(unittest.TestCase):

    def setUp(self):
        # Prepare a pending budget update for each test.
        self.pending_operation = {
            "operation": "update_budget",
            "proposed": {
                "budget_amount": 30000.0,
                "budget_month": "11-2026",
                "expected_current_amount": 25000.0
            }
        }

    def test_rejection_classification(self):
        # A clear "No" must be recognised as rejection.
        self.assertEqual(
            classify_approval_response("No"),
            "rejected"
        )

    def test_cancellation_classification(self):
        # A clear "Cancel" must be recognised as cancellation.
        self.assertEqual(
            classify_approval_response("Cancel"),
            "cancelled"
        )

    def test_rejected_budget_update(self):
        # Rejection must clear the pending financial operation.
        result = approval_response_node({
            "messages": [HumanMessage(content="No")],
            "pending_operation": self.pending_operation,
            "approval_status": "pending",
            "approval_decision": "rejected"
        })

        self.assertEqual(result["approval_status"], "rejected")
        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result["approval_decision"], "rejected")

    def test_cancelled_budget_update(self):
        # Cancellation must also clear the pending operation.
        result = approval_response_node({
            "messages": [HumanMessage(content="Cancel")],
            "pending_operation": self.pending_operation,
            "approval_status": "pending",
            "approval_decision": "cancelled"
        })

        self.assertEqual(result["approval_status"], "cancelled")
        self.assertIsNone(result.get("pending_operation"))
        self.assertEqual(result["approval_decision"], "cancelled")

    def test_unclear_budget_response(self):
        # An unclear answer must preserve the pending operation.
        result = approval_response_node({
            "messages": [HumanMessage(content="Maybe later")],
            "pending_operation": self.pending_operation,
            "approval_status": "pending",
            "approval_decision": "unclear"
        })

        self.assertEqual(result["approval_status"], "pending")
        self.assertEqual(
            result.get("pending_operation"),
            self.pending_operation
        )

    def test_approved_budget_update_routing(self):
        # Only an approved update can reach the execution node.
        result = route_after_approval_response({
            "approval_status": "approved",
            "approval_decision": "approved",
            "pending_operation": self.pending_operation
        })

        self.assertEqual(result, "execute_budget_update")

    def test_rejected_budget_update_routing(self):
        # A rejected update must end without execution.
        result = route_after_approval_response({
            "approval_status": "rejected",
            "approval_decision": "rejected",
            "pending_operation": None
        })

        self.assertEqual(result, "end")


if __name__ == "__main__":
    unittest.main(verbosity=2)
