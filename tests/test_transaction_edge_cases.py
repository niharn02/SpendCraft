
"""
Test edge cases for SpendCraft transaction search and resolution.

Tests:
1. Invalid numbered selection.
2. Unrecognised selection response.
3. Single matching transaction.

All database search results are mocked.
No financial records are modified or deleted.
"""

from uuid import uuid4

from langchain_core.messages import HumanMessage

import chatbot.graph as graph_module


# Mock three Zepto transactions.
MOCK_ZEPTO_TRANSACTIONS = [
    {
        "expense_id": 17,
        "expense_name": "Zepto",
        "amount": 220.0,
        "expense_date": "06-11-2026",
        "category_name": "Food",
        "payment_method": "UPI"
    },
    {
        "expense_id": 16,
        "expense_name": "Zepto",
        "amount": 500.0,
        "expense_date": "06-11-2026",
        "category_name": "Food",
        "payment_method": "UPI"
    },
    {
        "expense_id": 18,
        "expense_name": "Zepto",
        "amount": 130.0,
        "expense_date": "02-08-2026",
        "category_name": "Food",
        "payment_method": "UPI"
    }
]


# Mock the transaction search function.
# Return three transactions by default.
graph_module.search_transactions = lambda **filters: (
    MOCK_ZEPTO_TRANSACTIONS
)


# Build the chatbot graph once for all tests.
chatbot = graph_module.build_chatbot_graph()


def create_test_config():
    """
    Generate a separate conversation thread for each test.
    This prevents one test's checkpointed state from affecting another.
    """

    return {
        "configurable": {
            "thread_id": f"edge_test_{uuid4().hex}"
        }
    }


def start_transaction_search(config):
    """
    Start a new transaction search for Zepto.
    """

    return chatbot.invoke(
        {
            "messages": [
                HumanMessage(
                    content="I want to edit my Zepto transaction."
                )
            ]
        },
        config=config
    )


# --------------------------------------------------
# TEST 1: Invalid numbered selection
# --------------------------------------------------

print("\n========== TEST 1: INVALID SELECTION ==========")

config = create_test_config()

# First, retrieve the three matching transactions.
first_result = start_transaction_search(config)

# Confirm that all three transactions were retrieved.
assert len(first_result.get("matching_transactions", [])) == 3

# User selects option 5, which does not exist.
result = chatbot.invoke(
    {
        "messages": [
            HumanMessage(content="Number 5")
        ]
    },
    config=config
)

print("\nChatbot response:")
print(result.get("response"))

# Verify that no transaction was selected.
assert result.get("selected_transaction_id") is None

# The chatbot must continue waiting for a valid selection.
assert (
    result.get("transaction_resolution_status") == "needs_selection"
)

assert "not a valid selection" in result.get("response", "").lower()

print("\nPASS: Invalid selection handled correctly.")


# --------------------------------------------------
# TEST 2: Unrecognised selection response
# --------------------------------------------------

print("\n========== TEST 2: UNRECOGNISED SELECTION ==========")

config = create_test_config()

# Retrieve the matching Zepto transactions.
first_result = start_transaction_search(config)

assert len(first_result.get("matching_transactions", [])) == 3

# User responds without providing a numbered selection.
result = chatbot.invoke(
    {
        "messages": [
            HumanMessage(content="The expensive one")
        ]
    },
    config=config
)

print("\nChatbot response:")
print(result.get("response"))

# No transaction should be selected.
assert result.get("selected_transaction_id") is None

# The chatbot should still wait for a valid selection.
assert (
    result.get("transaction_resolution_status") == "needs_selection"
)

assert "select a transaction" in result.get("response", "").lower()

print("\nPASS: Unrecognised selection handled correctly.")


# --------------------------------------------------
# TEST 3: Single matching transaction
# --------------------------------------------------

print("\n========== TEST 3: SINGLE MATCHING TRANSACTION ==========")

config = create_test_config()

# Create a mock search that returns only one transaction.
single_transaction = [MOCK_ZEPTO_TRANSACTIONS[0]]

graph_module.search_transactions = lambda **filters: single_transaction

# Search for Zepto.
result = start_transaction_search(config)

print("\nChatbot response:")
print(result.get("response"))

# Verify that only one transaction was retrieved.
matches = result.get("matching_transactions", [])

assert len(matches) == 1

# The chatbot must not automatically select the transaction.
assert result.get("selected_transaction_id") is None

# It must still wait for the user's verification.
assert (
    result.get("transaction_resolution_status") == "needs_selection"
)

print("\nPASS: Single transaction requires user verification.")


# --------------------------------------------------
# FINAL RESULTS
# --------------------------------------------------

print("\n========== FINAL TEST RESULTS ==========")

print("Invalid selection: PASS")
print("Unrecognised selection: PASS")
print("Single transaction verification: PASS")

print("\nSUCCESS: All transaction edge-case tests passed.")
