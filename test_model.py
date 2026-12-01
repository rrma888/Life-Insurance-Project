import csv
import math
import unittest
from dataclasses import replace

from model import DATA, Policy, annual_claims, break_even_factor, load_mortality, monthly_cashflows, summarize, survival_curve


class MortalityTests(unittest.TestCase):
    def test_source_data(self):
        with DATA.open(newline="", encoding="utf-8") as source:
            rows = {int(row["age"]): row for row in csv.DictReader(source)}
        self.assertEqual(set(rows), set(range(101)))
        for sex in ("female", "male"):
            with self.subTest(sex=sex):
                q = load_mortality(sex)
                self.assertTrue(all(0 <= rate <= 1 for rate in q.values()))
                # qx and lx are published to different precisions.
                curve = survival_curve(q, 40)
                for age in range(41, 61):
                    ratio = float(rows[age][f"lx_{sex}"]) / float(rows[40][f"lx_{sex}"])
                    self.assertAlmostEqual(curve[age], ratio, delta=0.00002)

    def test_two_year_hand_calculation(self):
        q = {40: 0.002, 41: 0.003}
        policy = Policy(term_years=2)
        expected = 100_000 * (0.002 / 1.05 + 0.998 * 0.003 / 1.05**2)
        rows = monthly_cashflows(q, policy)
        self.assertEqual((rows[11]["age"], rows[11]["claim_year"]), (40, 1))
        self.assertEqual((rows[12]["age"], rows[12]["claim_year"]), (41, 2))
        self.assertAlmostEqual(rows[11]["active_end"], 0.998)
        self.assertAlmostEqual(rows[-1]["active_end"], 0.998 * 0.997)
        self.assertAlmostEqual(summarize(rows, policy)["claims_pv"], expected)
        self.assertAlmostEqual(annual_claims(q, policy), expected)

    def test_public_data_baseline(self):
        policy = Policy()
        q = load_mortality()
        rows = monthly_cashflows(q, policy)
        self.assertEqual(len(rows), 240)
        values = summarize(rows, policy)
        self.assertAlmostEqual(values["claims_pv"], annual_claims(q, policy))
        self.assertAlmostEqual(values["claims_pv"], 2647.02, places=2)

    def test_monthly_cash_flow_timing(self):
        policy = Policy(term_years=1, monthly_lapse=0.05)
        first = monthly_cashflows({40: 1 - 0.99**12}, policy)[0]
        self.assertAlmostEqual(first["claim_probability"], 0.01)
        self.assertAlmostEqual(first["active_end"], 0.99 * 0.95)
        self.assertAlmostEqual(first["premium_pv"], 9 * 0.99 * 0.95 / 1.05**(1/12))
        self.assertAlmostEqual(first["claims_pv"], 100_000 * 0.01 / 1.05)

    def test_lapses_and_probability_mass(self):
        q = load_mortality()
        base = Policy()
        policy = replace(base, monthly_lapse=0.01)
        rows = monthly_cashflows(q, policy)
        for row in rows:
            self.assertAlmostEqual(row["active_start"], row["claim_probability"] + row["lapse_probability"] + row["active_end"])
        for previous, following in zip(rows, rows[1:]):
            self.assertEqual(previous["active_end"], following["active_start"])
        start = summarize(monthly_cashflows(q, base), base)
        with_lapses = summarize(rows, policy)
        self.assertLess(with_lapses["premium_pv"], start["premium_pv"])
        self.assertLess(with_lapses["claims_pv"], start["claims_pv"])

    def test_break_even_price_and_mortality(self):
        q = load_mortality()
        policy = Policy(monthly_lapse=0.005)
        values = summarize(monthly_cashflows(q, policy), policy)
        break_even_policy = replace(policy, monthly_premium=values["break_even_monthly"])
        self.assertAlmostEqual(summarize(monthly_cashflows(q, break_even_policy), break_even_policy)["profit_pv"], 0)
        factor = break_even_factor(q, policy)
        self.assertTrue(0 < factor < 1)
        self.assertAlmostEqual(summarize(monthly_cashflows(q, policy, factor), policy)["profit_pv"], 0, places=6)

    def test_zero_interest_without_deaths_or_lapses(self):
        policy = Policy(term_years=1, annual_interest=0)
        q = {40: 0.0}
        values = summarize(monthly_cashflows(q, policy), policy)
        self.assertEqual(values["payment_factor"], 12)
        self.assertEqual(values["premium_pv"], 108)
        self.assertEqual(values["expenses_pv"], 112)
        self.assertEqual(values["claims_pv"], 0)
        self.assertTrue(math.isclose(values["break_even_monthly"], 112/12))
        self.assertIsNone(break_even_factor(q, policy))

    def test_bad_inputs(self):
        with self.assertRaisesRegex(ValueError, "missing age 41"):
            monthly_cashflows({40: 0.002})
        with self.assertRaises(ValueError):
            monthly_cashflows({40: 0.8}, Policy(term_years=1), factor=2)
        with self.assertRaises(ValueError):
            Policy(monthly_lapse=-1)


if __name__ == "__main__":
    unittest.main()
