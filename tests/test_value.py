import math
import unittest

from aitw.models import load_assumptions, load_portfolio
from aitw.value import annual_benefit, net_annual_value, npv, payback_months, profile, roi_3y


class ValueModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assumptions = load_assumptions()
        cls.portfolio = load_portfolio()
        cls.case = next(c for c in cls.portfolio.use_cases if c.id == "UC-04")

    def test_gross_benefit_sums_the_drivers(self):
        expected = sum(d.volume * d.unit_value_eur for d in self.case.value_drivers)
        self.assertAlmostEqual(self.case.gross_annual_benefit, expected)

    def test_benefit_is_adoption_adjusted(self):
        self.assertAlmostEqual(
            annual_benefit(self.case),
            self.case.gross_annual_benefit * self.case.adoption_at_scale,
        )

    def test_net_value_deducts_run_cost(self):
        self.assertAlmostEqual(
            net_annual_value(self.case),
            annual_benefit(self.case) - self.case.run_cost_eur_yr,
        )

    def test_payback_in_months(self):
        monthly = net_annual_value(self.case) / 12
        self.assertAlmostEqual(payback_months(self.case), self.case.build_cost_eur / monthly)

    def test_payback_is_infinite_when_run_cost_exceeds_benefit(self):
        case = self.case
        case.run_cost_eur_yr = annual_benefit(case) + 1
        try:
            self.assertEqual(payback_months(case), math.inf)
        finally:
            case.run_cost_eur_yr = 450000

    def test_npv_is_below_undiscounted_total(self):
        undiscounted = -self.case.build_cost_eur + net_annual_value(self.case) * self.assumptions.npv_years
        self.assertLess(npv(self.case, self.assumptions), undiscounted)

    def test_npv_decreases_as_the_discount_rate_rises(self):
        high = load_assumptions()
        high.discount_rate = 0.25
        self.assertLess(npv(self.case, high), npv(self.case, self.assumptions))

    def test_roi_matches_definition(self):
        annual = net_annual_value(self.case)
        horizon = self.assumptions.npv_years
        benefit = sum(
            annual * self.assumptions.ramp_curve[min(y, len(self.assumptions.ramp_curve)) - 1]
            for y in range(1, horizon + 1)
        )
        cost = self.case.build_cost_eur + self.case.run_cost_eur_yr * horizon
        self.assertAlmostEqual(roi_3y(self.case, self.assumptions), benefit / cost - 1)

    def test_profile_breakdown_is_sorted_and_complete(self):
        prof = profile(self.case, self.assumptions)
        values = [value for _, value in prof.driver_breakdown]
        self.assertEqual(len(values), len(self.case.value_drivers))
        self.assertEqual(values, sorted(values, reverse=True))


if __name__ == "__main__":
    unittest.main()
