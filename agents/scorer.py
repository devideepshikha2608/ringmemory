"""Credit scorer used by the Scorer agent.

A small transparent scorecard so the demo runs anywhere. To use your own model
(for example the GBM from the credit-risk project), replace `score()` and keep
the return shape: (probability_of_default, [reason strings]).
"""

import math

AUTO_APPROVAL_LIMIT = 10_000


def score(app):
    income = float(app["stated_income"])
    debt = float(app["existing_debt"])
    amount = float(app["requested_amount"])
    history = int(app["credit_history_months"])

    debt_to_income = (debt + amount) / income
    loan_to_income = amount / income

    parts = {
        "High debt-to-income ratio": 2.5 * debt_to_income,
        "Short credit history": 1.0 if history < 12 else 0.5 if history < 24 else 0.0,
        "Large loan relative to income": 0.8 if loan_to_income > 0.3 else 0.0,
    }
    z = -3.0 + sum(parts.values())
    probability = 1 / (1 + math.exp(-z))
    reasons = [name for name, value in sorted(parts.items(), key=lambda x: -x[1]) if value > 0.3][:2]
    return round(probability, 3), reasons


def profile_signal(app):
    """Typology signal from the fraud playbook: thin file plus an amount just under the
    auto-approval limit. On its own this is one weak signal and never changes a decision."""
    amount = float(app["requested_amount"])
    return 0.95 * AUTO_APPROVAL_LIMIT <= amount < AUTO_APPROVAL_LIMIT and int(app["credit_history_months"]) < 24
