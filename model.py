"""Monthly cash-flow model for level term life insurance."""
import csv
from dataclasses import dataclass
from math import expm1, isfinite, log1p
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "ons_uk_2021_2023.csv"


def load_mortality(sex="female", path=DATA):
    """Load annual death probabilities keyed by exact age."""
    if sex not in {"female", "male"}:
        raise ValueError("Choose the female or male population table.")
    rates = {}
    with open(path, newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            age = int(row["age"])
            rate = float(row[f"qx_{sex}"])
            if age < 0 or age in rates or not 0 <= rate <= 1:
                raise ValueError(f"Invalid mortality data at age {age}.")
            rates[age] = rate
    if not rates or set(rates) != set(range(min(rates), max(rates) + 1)):
        raise ValueError("The mortality table must have consecutive ages.")
    return rates


@dataclass(frozen=True)
class Policy:
    age: int = 40
    term_years: int = 20
    benefit: float = 100_000
    annual_interest: float = 0.05
    monthly_premium: float = 9
    monthly_lapse: float = 0
    setup_cost: float = 100
    monthly_admin: float = 1

    def __post_init__(self):
        if type(self.age) is not int or self.age < 0:
            raise ValueError("Starting age must be a nonnegative integer.")
        if type(self.term_years) is not int or self.term_years < 1:
            raise ValueError("Term must be a positive whole number of years.")
        amounts = (self.benefit, self.monthly_premium, self.setup_cost, self.monthly_admin)
        if any(not isfinite(amount) or amount < 0 for amount in amounts):
            raise ValueError("Cash amounts must be finite and nonnegative.")
        if not isfinite(self.annual_interest) or self.annual_interest <= -1:
            raise ValueError("Annual interest must be finite and greater than -100%.")
        if not 0 <= self.monthly_lapse <= 1:
            raise ValueError("Monthly lapse probability must be between 0 and 1.")


def _policy_rates(q, policy, factor):
    if not isfinite(factor) or factor < 0:
        raise ValueError("Mortality multiplier must be finite and nonnegative.")
    rates = []
    for age in range(policy.age, policy.age + policy.term_years):
        if age not in q:
            raise ValueError(f"The mortality table is missing age {age}.")
        rate = q[age]
        if not 0 <= rate <= 1 or factor * rate > 1:
            raise ValueError(f"Invalid annual death probability at age {age}.")
        rates.append(factor * rate)
    return rates


def survival_curve(q, start_age):
    """Survival to each birthday through the last possible lookup."""
    if start_age not in q:
        raise ValueError(f"The mortality table is missing age {start_age}.")
    survival = {start_age: 1.0}
    for age in range(start_age, max(q) + 1):
        if age not in q or not 0 <= q[age] <= 1:
            raise ValueError(f"Missing or invalid mortality rate at age {age}.")
        survival[age + 1] = survival[age] * (1 - q[age])
    return survival


def annual_claims(q, policy=Policy(), factor=1.0):
    """Independent annual calculation of the net single premium without lapses."""
    alive = 1.0
    claims = 0.0
    for year, death_probability in enumerate(_policy_rates(q, policy, factor), start=1):
        claims += policy.benefit * alive * death_probability / (1 + policy.annual_interest) ** year
        alive *= 1 - death_probability
    return claims


def monthly_cashflows(q, policy=Policy(), factor=1.0):
    """Project probabilities and present values per policy originally issued."""
    rates = _policy_rates(q, policy, factor)
    # Numerically stable form of 1 - (1 - qx) ** (1/12).
    monthly_deaths = [1.0 if r == 1 else -expm1(log1p(-r) / 12) for r in rates]
    growth = 1 + policy.annual_interest
    active = 1.0
    rows = []

    for month in range(1, policy.term_years * 12 + 1):
        year_index = (month - 1) // 12
        month_death = monthly_deaths[year_index]
        active_start = active
        claim = active_start * month_death
        survivors = active_start - claim
        lapse = survivors * policy.monthly_lapse
        active = survivors - lapse

        # Claims are paid at policy year-end. Premiums and admin occur at month-end.
        claim_discount = growth ** -(year_index + 1)
        payment_discount = growth ** -(month / 12)
        payment_factor = active * payment_discount
        rows.append({
            "month": month, "age": policy.age + year_index, "claim_year": year_index + 1,
            "active_start": active_start, "claim_probability": claim,
            "lapse_probability": lapse, "active_end": active,
            "payment_factor": payment_factor, "premium_pv": policy.monthly_premium * payment_factor,
            "claims_pv": policy.benefit * claim * claim_discount,
            "admin_pv": policy.monthly_admin * payment_factor,
        })
    return rows


def summarize(rows, policy=Policy()):
    """Combine monthly projections into pricing and profit figures."""
    payment_factor = sum(row["payment_factor"] for row in rows)
    premiums = sum(row["premium_pv"] for row in rows)
    claims = sum(row["claims_pv"] for row in rows)
    expenses = policy.setup_cost + sum(row["admin_pv"] for row in rows)
    return {
        "payment_factor": payment_factor,
        "premium_pv": premiums,
        "claims_pv": claims,
        "expenses_pv": expenses,
        "profit_pv": premiums - claims - expenses,
        "break_even_monthly": (claims + expenses) / payment_factor if payment_factor else None,
    }


def break_even_factor(q, policy=Policy(), low=0.0, high=1.0):
    """Find a break-even multiplier in a sign-changing bracket by bisection."""
    if low >= high:
        raise ValueError("Use an increasing search interval.")

    def profit(factor):
        return summarize(monthly_cashflows(q, policy, factor), policy)["profit_pv"]

    low_profit, high_profit = profit(low), profit(high)
    if abs(low_profit) < 1e-8:
        return low
    if abs(high_profit) < 1e-8:
        return high
    if (low_profit > 0) == (high_profit > 0):
        return None
    for _ in range(45):
        middle = (low + high) / 2
        middle_profit = profit(middle)
        if abs(middle_profit) < 1e-8:
            return middle
        if (middle_profit > 0) == (low_profit > 0):
            low, low_profit = middle, middle_profit
        else:
            high = middle
    return (low + high) / 2
