
# Test monthly spending comparison using existing database functions

from database import (
    get_monthly_summary,
    get_category_summary,
    get_top_expenses
)


def test_monthly_comparison():

    # Define the two months being compared.
    months = {
        "October": {
            "budget_month": "10-2026",
            "start_date": "01-10-2026",
            "end_date": "31-10-2026"
        },
        "November": {
            "budget_month": "11-2026",
            "start_date": "01-11-2026",
            "end_date": "30-11-2026"
        }
    }

    results = {}

    # Retrieve spending information for both months.
    for month_name, dates in months.items():

        # Get total monthly spending.
        monthly_summary = get_monthly_summary(
            dates["budget_month"]
        )

        # Get category-wise spending.
        category_summary = get_category_summary(
            start_date=dates["start_date"],
            end_date=dates["end_date"]
        )

        # Get the five largest transactions.
        top_expenses = get_top_expenses(
            limit=5,
            start_date=dates["start_date"],
            end_date=dates["end_date"]
        )

        results[month_name] = {
            "total_spending": monthly_summary["total_spending"],
            "categories": category_summary,
            "top_expenses": top_expenses
        }

    # Display the results.
    for month_name, data in results.items():

        print(f"\n{'=' * 45}")
        print(f"{month_name.upper()} 2026")
        print(f"{'=' * 45}")

        print(
            f"Total Spending: ₹{data['total_spending']:,.2f}"
        )

        print("\nCategory Breakdown:")

        for category in data["categories"]:
            print(
                f"{category['category_name']}: "
                f"₹{category['total_spending']:,.2f}"
            )

        print("\nTop 5 Expenses:")

        for expense in data["top_expenses"]:
            print(
                f"{expense['expense_name']}: "
                f"₹{expense['amount']:,.2f}"
            )


if __name__ == "__main__":
    test_monthly_comparison()
