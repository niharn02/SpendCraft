"""
Combined SpendCraft chatbot workflow tests.

This file combines the previously separate tests for:
1. Transaction search and selection.
2. Invalid selection and recovery.
3. Single-result selection.
4. Ordinal selection.
5. Complete transaction retrieval.
6. Expense edit preparation and database safety.
7. Approval-response classification.

The transaction search function is mocked so the tests use predictable
search results. The selected transaction is retrieved from the real
SpendCraft database. These tests must not add, edit, or delete records.

Run from the SpendCraft project root:

    python test_chatbot_workflows.py
"""

from uuid import uuid4
from unittest.mock import patch

from langchain_core.messages import HumanMessage

import chatbot.graph as graph_module
from database import get_expense_by_id


# --------------------------------------------------
# 1. Shared test data and helpers
# --------------------------------------------------

# Use the same three search results used in the earlier transaction tests.
MOCK_ZEPTO_TRANSACTIONS = [
    {
        "expense_id": 17,
        "expense_name": "Zepto",
        "amount": 220.0,
        "category_id": 1,
        "category_name": "Food",
        "expense_date": "06-11-2026",
        "payment_method": "UPI",
        "notes": None
    },
    {
        "expense_id": 16,
        "expense_name": "Zepto",
        "amount": 500.0,
        "category_id": 1,
        "category_name": "Food",
        "expense_date": "06-11-2026",
        "payment_method": "UPI",
        "notes": None
    },
    {
        "expense_id": 18,
        "expense_name": "Zepto",
        "amount": 130.0,
        "category_id": 1,
        "category_name": "Food",
        "expense_date": "02-08-2026",
        "payment_method": "UPI",
        "notes": None
    }
]


def create_test_config():
    """
    Create a unique LangGraph conversation thread for an isolated test.

    A unique thread prevents one test's conversation state from affecting
    another test.
    """

    return {
        "configurable": {
            "thread_id": f"spendcraft_test_{uuid4().hex}"
        }
    }


def invoke_message(chatbot, config, message):
    """
    Send one user message to the chatbot using the existing conversation.

    LangGraph's message reducer appends this message to the thread history.
    """

    return chatbot.invoke(
        {
            "messages": [
                HumanMessage(content=message)
            ]
        },
        config=config
    )


def assert_selected_transaction(result, expected_id=16):
    """
    Verify that the requested transaction was selected successfully.
    """

    assert result.get("selected_transaction_id") == expected_id, (
        f"Expected transaction ID {expected_id}, "
        f"received {result.get('selected_transaction_id')}."
    )

    assert result.get("transaction_resolution_status") == "selected", (
        "Transaction resolution status should be 'selected'."
    )


def run_test(test_name, test_function, results):
    """
    Execute one test, report its result, and continue with the remaining tests.

    Continuing after a failure makes it easier to identify multiple issues
    in a single test run.
    """

    print(f"\n========== {test_name} ==========")

    try:
        test_function()
        results.append((test_name, True))
        print(f"PASS: {test_name}")

    except Exception as error:
        results.append((test_name, False))
        print(f"FAIL: {test_name}")
        print(f"Reason: {error}")

        # Print the full traceback to make debugging easier.
        import traceback
        traceback.print_exc()


# --------------------------------------------------
# 2. Transaction search and selection
# --------------------------------------------------

def test_transaction_search_and_selection(chatbot):
    """
    Test merchant search followed by numbered transaction selection.
    """

    config = create_test_config()

    # Mock only the search operation; transaction details still come
    # from the actual database when a result is selected.
    with patch.object(
        graph_module,
        "search_transactions",
        return_value=MOCK_ZEPTO_TRANSACTIONS
    ):

        # Ask the chatbot to find Zepto transactions.
        search_result = invoke_message(
            chatbot,
            config,
            "I want to edit my Zepto transaction."
        )

        matches = search_result.get("matching_transactions", [])

        print("\nSearch response:")
        print(search_result.get("response"))

        # Confirm that all three mocked transactions were returned.
        assert len(matches) == 3, (
            f"Expected 3 matching transactions, received {len(matches)}."
        )

        assert (
            search_result.get("transaction_resolution_status")
            == "needs_selection"
        ), "The chatbot should be waiting for a transaction selection."

        assert search_result.get("selected_transaction_id") is None, (
            "A transaction must not be selected before the user chooses one."
        )

        # Select the second displayed transaction.
        selection_result = invoke_message(
            chatbot,
            config,
            "Number 2"
        )

        print("\nSelection response:")
        print(selection_result.get("response"))

        # Option 2 should identify transaction ID 16.
        assert_selected_transaction(selection_result, expected_id=16)

        # The complete record should also have been retrieved.
        selected_record = selection_result.get("selected_transaction")

        assert selected_record is not None, (
            "The complete selected transaction record was not retrieved."
        )

        assert selected_record.get("expense_id") == 16, (
            "The retrieved record does not match the selected transaction."
        )


# --------------------------------------------------
# 3. Invalid selection and recovery
# --------------------------------------------------

def test_invalid_selection_and_recovery(chatbot):
    """
    Test an invalid number, an unclear reply, and a later valid selection.
    """

    config = create_test_config()

    with patch.object(
        graph_module,
        "search_transactions",
        return_value=MOCK_ZEPTO_TRANSACTIONS
    ):

        # Start by searching for the Zepto transactions.
        invoke_message(
            chatbot,
            config,
            "I want to edit my Zepto transaction."
        )

        # Try a number outside the available options.
        invalid_result = invoke_message(
            chatbot,
            config,
            "Number 5"
        )

        print("\nInvalid-selection response:")
        print(invalid_result.get("response"))

        assert (
            invalid_result.get("transaction_resolution_status")
            == "needs_selection"
        ), "The chatbot should retain the pending selection."

        assert "valid selection" in invalid_result.get(
            "response", ""
        ).lower(), "The chatbot should explain that the selection is invalid."

        # Send a response that does not identify a numbered option.
        unclear_result = invoke_message(
            chatbot,
            config,
            "The expensive one"
        )

        print("\nUnclear-selection response:")
        print(unclear_result.get("response"))

        assert (
            unclear_result.get("transaction_resolution_status")
            == "needs_selection"
        ), "The chatbot should continue waiting for a numbered selection."

        # Now provide a valid selection.
        valid_result = invoke_message(
            chatbot,
            config,
            "Number 2"
        )

        assert_selected_transaction(valid_result, expected_id=16)


# --------------------------------------------------
# 4. Single-result selection
# --------------------------------------------------

def test_single_result_selection(chatbot):
    """
    Test that one matching result is still shown for user verification.

    A single result must not be silently selected without user confirmation.
    """

    config = create_test_config()

    single_transaction = [MOCK_ZEPTO_TRANSACTIONS[1]]

    with patch.object(
        graph_module,
        "search_transactions",
        return_value=single_transaction
    ):

        # Search for an expense that returns only one result.
        search_result = invoke_message(
            chatbot,
            config,
            "I want to edit my Zepto transaction."
        )

        matches = search_result.get("matching_transactions", [])

        assert len(matches) == 1, "Expected exactly one matching transaction."

        assert (
            search_result.get("transaction_resolution_status")
            == "needs_selection"
        ), "The chatbot should still request user verification."

        assert search_result.get("selected_transaction_id") is None, (
            "A single result must not be selected automatically."
        )

        # Confirm the one displayed result explicitly.
        selection_result = invoke_message(
            chatbot,
            config,
            "Number 1"
        )

        assert_selected_transaction(selection_result, expected_id=16)


# --------------------------------------------------
# 5. Ordinal selection
# --------------------------------------------------

def test_ordinal_selection(chatbot):
    """
    Test that natural ordinal replies such as 'The second one' are recognised.
    """

    config = create_test_config()

    with patch.object(
        graph_module,
        "search_transactions",
        return_value=MOCK_ZEPTO_TRANSACTIONS
    ):

        # Display the matching transactions.
        invoke_message(
            chatbot,
            config,
            "I want to edit my Zepto transaction."
        )

        # Select using an ordinal phrase rather than a numeric option.
        result = invoke_message(
            chatbot,
            config,
            "The second one"
        )

        assert_selected_transaction(result, expected_id=16)


# --------------------------------------------------
# 6. Complete transaction retrieval
# --------------------------------------------------

def test_complete_transaction_retrieval(chatbot):
    """
    Verify that selecting a search result retrieves the full database record.
    """

    config = create_test_config()

    # Read the expected record before running the chatbot workflow.
    original_record = get_expense_by_id(16)

    assert original_record is not None, (
        "Transaction ID 16 must exist in the local database for this test."
    )

    with patch.object(
        graph_module,
        "search_transactions",
        return_value=MOCK_ZEPTO_TRANSACTIONS
    ):

        # Search for the Zepto transactions.
        invoke_message(
            chatbot,
            config,
            "I want to edit my Zepto transaction."
        )

        # Select transaction ID 16.
        result = invoke_message(
            chatbot,
            config,
            "Number 2"
        )

        retrieved_record = result.get("selected_transaction")

        print("\nRetrieved transaction:")
        print(retrieved_record)

        # Confirm that the complete record matches the database record.
        assert retrieved_record is not None, (
            "The chatbot did not store the complete transaction record."
        )

        assert retrieved_record["expense_id"] == original_record["expense_id"]
        assert retrieved_record["expense_name"] == original_record["expense_name"]
        assert retrieved_record["amount"] == original_record["amount"]
        assert retrieved_record["category_id"] == original_record["category_id"]
        assert retrieved_record["expense_date"] == original_record["expense_date"]
        assert retrieved_record["payment_method"] == original_record["payment_method"]
        assert retrieved_record.get("notes") == original_record.get("notes")


# --------------------------------------------------
# 7. Expense edit preparation and database safety
# --------------------------------------------------

def test_edit_preparation_and_database_safety(chatbot):
    """
    Test the full edit-preparation workflow without executing an update.

    The test selects a real database record, requests a new amount, verifies
    that unchanged fields are preserved, and confirms that the database
    amount remains unchanged.
    """

    config = create_test_config()

    # Retrieve the original database record before starting the workflow.
    original_record = get_expense_by_id(16)

    assert original_record is not None, (
        "Transaction ID 16 must exist in the local database for this test."
    )

    original_amount = float(original_record["amount"])

    # Choose a different valid amount so the test works even if the
    # original database amount changes in a future test environment.
    proposed_amount = (
        round(original_amount - 50, 2)
        if original_amount > 50
        else round(original_amount + 50, 2)
    )

    # Format the amount without unnecessary decimal places.
    amount_message = (
        f"Change the amount to ₹{proposed_amount:g}."
    )

    with patch.object(
        graph_module,
        "search_transactions",
        return_value=MOCK_ZEPTO_TRANSACTIONS
    ):

        # Stage 1: Search for the Zepto transaction.
        search_result = invoke_message(
            chatbot,
            config,
            "I want to edit my Zepto transaction."
        )

        assert len(search_result.get("matching_transactions", [])) == 3, (
            "The search should return three Zepto transactions."
        )

        # Stage 2: Select the second transaction.
        selection_result = invoke_message(
            chatbot,
            config,
            "Number 2"
        )

        assert_selected_transaction(selection_result, expected_id=16)

        # Stage 3: Ask to change only the amount.
        preparation_result = invoke_message(
            chatbot,
            config,
            amount_message
        )

        print("\nEdit-preparation response:")
        print(preparation_result.get("response"))

        # Retrieve the prepared operation from graph state.
        pending_operation = preparation_result.get("pending_operation")

        assert pending_operation is not None, (
            "The chatbot did not prepare a pending edit operation."
        )

        assert pending_operation.get("operation") == "update_expense", (
            "The pending operation should be an expense update."
        )

        assert pending_operation.get("expense_id") == 16, (
            "The prepared operation should target transaction ID 16."
        )

        # Confirm that the requested amount was extracted correctly.
        proposed_record = pending_operation.get("proposed", {})

        assert float(proposed_record.get("amount")) == proposed_amount, (
            f"Expected proposed amount {proposed_amount}, "
            f"received {proposed_record.get('amount')}."
        )

        # Verify that every unchanged field retains its original value.
        unchanged_fields = [
            "expense_name",
            "category_id",
            "expense_date",
            "payment_method",
            "notes"
        ]

        for field in unchanged_fields:
            assert proposed_record.get(field) == original_record.get(field), (
                f"Unchanged field '{field}' was not preserved."
            )

        # Only the amount should be listed as changed.
        assert pending_operation.get("changed_fields") == ["amount"], (
            "Only the amount should be listed in changed_fields."
        )

        # The proposal should be awaiting approval.
        assert preparation_result.get("approval_status") == "pending", (
            "The prepared edit should be awaiting user approval."
        )

        # Confirm that the complete original record was stored in the proposal.
        original_proposal = pending_operation.get("original", {})

        for field in [
            "expense_name",
            "amount",
            "category_id",
            "expense_date",
            "payment_method",
            "notes"
        ]:
            assert original_proposal.get(field) == original_record.get(field), (
                f"Original field '{field}' was not preserved in the proposal."
            )

    # Read the database again after the workflow has completed.
    current_record = get_expense_by_id(16)

    assert current_record is not None, (
        "The transaction should still exist in the database."
    )

    assert float(current_record["amount"]) == original_amount, (
        "The database amount changed during edit preparation."
    )

    # Check that no other database field was modified either.
    for field in [
        "expense_name",
        "category_id",
        "expense_date",
        "payment_method",
        "notes"
    ]:
        assert current_record.get(field) == original_record.get(field), (
            f"The database field '{field}' changed during edit preparation."
        )


# --------------------------------------------------
# 8. Approval-response classification
# --------------------------------------------------

def test_approval_response_classification():
    """
    Test the deterministic helper that classifies approval responses.

    This test does not execute any financial operation.
    """

    # Each input is paired with the expected classification.
    test_cases = [
        ("Yes", "approved"),
        ("Yes, confirm", "approved"),
        ("Go ahead", "approved"),
        ("Apply changes", "approved"),
        ("No", "rejected"),
        ("No thanks", "rejected"),
        ("Keep the original", "rejected"),
        ("Cancel", "cancelled"),
        ("Cancel this", "cancelled"),
        ("Discard it", "cancelled"),
        ("Maybe", "unclear"),
        ("I think so", "unclear"),
        ("Yes, but change it to 400", "unclear"),
        ("", "unclear")
    ]

    # Check every response against its expected classification.
    for message, expected in test_cases:

        actual = graph_module.classify_approval_response(message)

        assert actual == expected, (
            f"Message {message!r}: expected {expected!r}, "
            f"received {actual!r}."
        )


# --------------------------------------------------
# 9. Approval workflow integration and database safety
# --------------------------------------------------

def test_approval_workflow_integration(chatbot):
    """
    Test approval, rejection, cancellation and unclear responses
    through the complete LangGraph workflow.

    Each scenario uses a separate conversation thread and a pending
    operation for transaction ID 16. The database record is checked
    before and after to ensure no update is executed at this stage.
    """

    # Capture the real database record before running approval scenarios.
    original_record = get_expense_by_id(16)

    assert original_record is not None, (
        "Transaction ID 16 must exist for the database-safety test."
    )

    # Use a representative pending operation without executing it.
    pending_operation = {
        "operation": "update_expense",
        "expense_id": 16,
        "original": {
            "expense_name": original_record["expense_name"],
            "amount": original_record["amount"],
            "category_id": original_record["category_id"],
            "expense_date": original_record["expense_date"],
            "payment_method": original_record["payment_method"],
            "notes": original_record.get("notes")
        },
        "proposed": {
            "expense_name": original_record["expense_name"],
            "amount": 450.0,
            "category_id": original_record["category_id"],
            "expense_date": original_record["expense_date"],
            "payment_method": original_record["payment_method"],
            "notes": original_record.get("notes")
        },
        "changed_fields": ["amount"]
    }

    # Define the expected state after each explicit user response.
    scenarios = [
        {
            "message": "Yes",
            "expected_decision": "approved",
            "expected_status": "approved",
            "operation_should_remain": True
        },
        {
            "message": "No",
            "expected_decision": "rejected",
            "expected_status": "rejected",
            "operation_should_remain": False
        },
        {
            "message": "Cancel",
            "expected_decision": "cancelled",
            "expected_status": "cancelled",
            "operation_should_remain": False
        },
        {
            "message": "Maybe",
            "expected_decision": "unclear",
            "expected_status": "pending",
            "operation_should_remain": True
        }
    ]

    # Run every scenario in an isolated LangGraph conversation.
    for scenario in scenarios:

        config = create_test_config()

        # Start with an operation that is explicitly awaiting approval.
        initial_state = {
            "messages": [
                HumanMessage(content=scenario["message"])
            ],
            "intent": "edit_expense",
            "pending_operation": pending_operation.copy(),
            "approval_status": "pending"
        }

        # Invoke the actual graph, including supervisor and approval node.
        result = chatbot.invoke(
            initial_state,
            config=config
        )

        print(
            f"\nApproval response: {scenario['message']!r}"
        )
        print("Decision:", result.get("approval_decision"))
        print("Status:", result.get("approval_status"))
        print("Response:", result.get("response"))

        # Verify the supervisor classified the response correctly.
        assert (
            result.get("approval_decision")
            == scenario["expected_decision"]
        ), (
            f"Incorrect decision for {scenario['message']!r}: "
            f"{result.get('approval_decision')}"
        )

        # Verify the approval node applied the correct status.
        assert (
            result.get("approval_status")
            == scenario["expected_status"]
        ), (
            f"Incorrect approval status for {scenario['message']!r}: "
            f"{result.get('approval_status')}"
        )

        # Verify whether the pending operation was retained or cleared.
        operation_remains = result.get("pending_operation") is not None

        assert (
            operation_remains
            == scenario["operation_should_remain"]
        ), (
            f"Unexpected pending-operation state for "
            f"{scenario['message']!r}."
        )

    # Confirm that approval handling did not modify the real transaction.
    current_record = get_expense_by_id(16)

    assert current_record is not None, (
        "Transaction ID 16 should still exist after approval tests."
    )

    assert current_record == original_record, (
        "The database record changed during approval workflow tests."
    )


# --------------------------------------------------
# 10. Run the complete test suite
# --------------------------------------------------

def main():
    """
    Build the chatbot once and run every workflow test independently.
    """

    print("\n==============================================")
    print("       SPENDCRAFT CHATBOT WORKFLOW TESTS")
    print("==============================================")

    # Confirm that the real transaction required by the integration tests
    # exists before running the suite.
    database_record = get_expense_by_id(16)

    if database_record is None:
        raise RuntimeError(
            "Transaction ID 16 was not found. "
            "The integration tests require this existing database record."
        )

    print("\nOriginal database record used by the tests:")
    print(database_record)

    # Build the graph once. Each test uses a separate thread ID.
    chatbot = graph_module.build_chatbot_graph()

    # Store each test result for the final summary.
    results = []

    # Run all previously separate transaction workflow tests.
    run_test(
        "Transaction search and selection",
        lambda: test_transaction_search_and_selection(chatbot),
        results
    )

    run_test(
        "Invalid selection and recovery",
        lambda: test_invalid_selection_and_recovery(chatbot),
        results
    )

    run_test(
        "Single-result selection",
        lambda: test_single_result_selection(chatbot),
        results
    )

    run_test(
        "Ordinal selection",
        lambda: test_ordinal_selection(chatbot),
        results
    )

    run_test(
        "Complete transaction retrieval",
        lambda: test_complete_transaction_retrieval(chatbot),
        results
    )

    run_test(
        "Expense edit preparation and database safety",
        lambda: test_edit_preparation_and_database_safety(chatbot),
        results
    )

    # Test approval decisions through the complete LangGraph workflow.
    run_test(
        "Approval workflow integration and database safety",
        lambda: test_approval_workflow_integration(chatbot),
        results
    )

    # Include the approval-response helper test added in the current stage.
    run_test(
        "Approval-response classification",
        test_approval_response_classification,
        results
    )

    # Display a concise summary of all test results.
    print("\n==============================================")
    print("              FINAL TEST RESULTS")
    print("==============================================")

    for test_name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"{test_name}: {status}")

    passed_count = sum(1 for _, passed in results if passed)
    failed_count = len(results) - passed_count

    print("----------------------------------------------")
    print(f"Total tests: {len(results)}")
    print(f"Passed:      {passed_count}")
    print(f"Failed:      {failed_count}")

    if failed_count == 0:
        print("\nSUCCESS: All SpendCraft chatbot workflow tests passed.")
    else:
        print("\nATTENTION: One or more tests failed. Review the errors above.")


# Run the test suite when this file is executed directly.
if __name__ == "__main__":
    main()
