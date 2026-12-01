"""Run the model and export the base projection and scenario comparison."""
import argparse
import csv
from dataclasses import replace
from pathlib import Path

from model import Policy, annual_claims, break_even_factor, load_mortality, monthly_cashflows, summarize, survival_curve


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sex", choices=["female", "male"], default="female")
    parser.add_argument("--monthly-lapse", type=float, default=0.0, help="Decimal probability, e.g. 0.005 for 0.5%%.")
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    args = parser.parse_args()

    q = load_mortality(args.sex)
    policy = Policy(monthly_lapse=args.monthly_lapse)
    rows = monthly_cashflows(q, policy)
    values = summarize(rows, policy)
    curve = survival_curve(q, policy.age)
    factor = break_even_factor(q, policy)
    print(f"UK {args.sex} population table, 2021–2023")
    print(f"Survival from 40 to 60: {curve[60]:.2%}")
    print(f"Expected complete years after 40, counted through age 101: {sum(list(curve.values())[1:]):.2f}")
    print(f"Net single premium, claims only with no lapses: £{annual_claims(q, policy):,.2f}")
    print(f"Expected claims with chosen lapse assumption: £{values['claims_pv']:,.2f}")
    monthly = values["break_even_monthly"]
    print("Break-even monthly premium: undefined" if monthly is None else f"Break-even monthly premium: £{monthly:,.2f}")
    print(f"Expected profit per policy at £9/month: £{values['profit_pv']:,.2f}")
    print("Break-even multiplier: no sign change on [0, 1]" if factor is None else f"Break-even multiplier: {factor:.2%} of population mortality")

    scenarios = []
    for lapse in sorted({0, 0.005, 0.01, policy.monthly_lapse}):
        scenario = replace(policy, monthly_lapse=lapse)
        scenarios.append({
            "monthly_lapse": lapse,
            **summarize(monthly_cashflows(q, scenario), scenario),
            "break_even_mortality_factor": break_even_factor(q, scenario),
        })
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "monthly_cashflows.csv", rows)
    write_csv(args.output / "lapse_scenarios.csv", scenarios)


if __name__ == "__main__":
    main()
