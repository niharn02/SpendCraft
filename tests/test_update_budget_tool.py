
import unittest
from unittest.mock import patch

from chatbot.tools import update_monthly_budget_tool


class TestUpdateMonthlyBudgetTool(unittest.TestCase):

    @patch("chatbot.tools.create_budget")
    @patch("chatbot.tools.get_budget")
    def test_successful_update(self, mock_get, mock_create):

        mock_get.return_value = {"budget_amount": 10000}

        result = update_monthly_budget_tool.invoke({
            "budget_amount": 15000,
            "budget_month": "11-2026",
            "expected_current_amount": 10000
        })

        self.assertTrue(result["success"])
        self.assertEqual(result["previous_amount"], 10000)
        self.assertEqual(result["budget_amount"], 15000)
        mock_create.assert_called_once()

    @patch("chatbot.tools.create_budget")
    @patch("chatbot.tools.get_budget")
    def test_budget_does_not_exist(self, mock_get, mock_create):

        mock_get.return_value = None

        result = update_monthly_budget_tool.invoke({
            "budget_amount": 15000,
            "budget_month": "11-2026",
            "expected_current_amount": 10000
        })

        self.assertFalse(result["success"])
        mock_create.assert_not_called()

    @patch("chatbot.tools.create_budget")
    @patch("chatbot.tools.get_budget")
    def test_existing_budget_changed(self, mock_get, mock_create):

        mock_get.return_value = {"budget_amount": 12000}

        result = update_monthly_budget_tool.invoke({
            "budget_amount": 15000,
            "budget_month": "11-2026",
            "expected_current_amount": 10000
        })

        self.assertFalse(result["success"])
        self.assertTrue(result["changed"])
        mock_create.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
