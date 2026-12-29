
from analytics import (
    compare_monthly_spending,
    generate_monthly_comparison_insight
)


def test_monthly_spending_comparison():

    # Compare November 2026 against October 2026.
    result = compare_monthly_spending(
        current_month="11-2026",
        previous_month="10-2026"
    )

    print("\n========== MONTHLY COMPARISON ==========")

    print(
        f"Current Month: {result['current_month']}"
    )

    print(
        f"Previous Month: {result['previous_month']}"
    )

    print(
        f"Current Spending: ₹{result['current_total']:,.2f}"
    )

    print(
        f"Previous Spending: ₹{result['previous_total']:,.2f}"
    )

    print(
        f"Difference: ₹{result['spending_difference']:,.2f}"
    )

    print(
        f"Percentage Change: {result['percentage_change']:.2f}%"
        if result["percentage_change"] is not None
        else "Percentage Change: Not available"
    )

    print("\n========== CATEGORY COMPARISON ==========")

    print("\nCurrent Month:")

    for category in result["current_categories"]:
        print(
            f"{category['category_name']}: "
            f"₹{category['total_spending']:,.2f}"
        )

    print("\nPrevious Month:")

    for category in result["previous_categories"]:
        print(
            f"{category['category_name']}: "
            f"₹{category['total_spending']:,.2f}"
        )
    
    print("\n========== CATEGORY-WISE CHANGES ==========")

    # Display how each category changed between the two months.
    for category in result["category_changes"]:

        print(f"\nCategory: {category['category_name']}")

        print(
            f"Previous: ₹{category['previous_spending']:,.2f}"
        )

        print(
            f"Current: ₹{category['current_spending']:,.2f}"
        )

        print(
            f"Difference: ₹{category['difference']:,.2f}"
        )

        print(f"Status: {category['status']}")
    
    print("\n========== TRANSACTION ANALYSIS ==========")

    # Display the largest transactions for the previous month.
    print("\nPrevious Month Transactions:")

    for expense in result["previous_top_expenses"]:
        print(
            f"{expense['expense_name']}: "
            f"₹{expense['amount']:,.2f}"
        )

    print(
        f"Top Expenses Total: "
        f"₹{result['previous_top_expense_total']:,.2f}"
    )

    print(
        f"Share of Monthly Spending: "
        f"{result['previous_top_expense_percentage']:.2f}%"
    )

    # Display the largest transactions for the current month.
    print("\nCurrent Month Transactions:")

    for expense in result["current_top_expenses"]:
        print(
            f"{expense['expense_name']}: "
            f"₹{expense['amount']:,.2f}"
        )

    print(
        f"Top Expenses Total: "
        f"₹{result['current_top_expense_total']:,.2f}"
    )

    print(
        f"Share of Monthly Spending: "
        f"{result['current_top_expense_percentage']:.2f}%"
    )

    # Generate a readable explanation from the comparison results.
    insight = generate_monthly_comparison_insight(result)

    print("\n========== GENERATED INSIGHT ==========")
    print(insight)


        # Display the exact date ranges used for comparison.
    print("\n========== COMPARISON PERIOD ==========")

    print(
        f"Previous Period: "
        f"{result['previous_start_date']} to "
        f"{result['previous_end_date']}"
    )

    print(
        f"Current Period: "
        f"{result['current_start_date']} to "
        f"{result['current_end_date']}"
    )

if __name__ == "__main__":
    test_monthly_spending_comparison()
