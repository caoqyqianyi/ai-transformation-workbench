import dataclasses
import unittest

from aitw.models import load_assumptions, load_portfolio
from aitw.scoring import score_portfolio
from aitw.workplan import PHASE_BLUEPRINT, build_workplan, schedule


class WorkplanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assumptions = load_assumptions()
        cls.portfolio = load_portfolio()
        cls.rows = score_portfolio(cls.portfolio.use_cases, cls.assumptions)
        cls.case = next(c for c in cls.portfolio.use_cases if c.id == "UC-01")
        cls.plan = build_workplan(cls.case, wave=1)

    def test_five_gates_in_order(self):
        self.assertEqual([p.gate for p in self.plan.phases], [g for g, _, _ in PHASE_BLUEPRINT])

    def test_phases_do_not_overlap(self):
        for earlier, later in zip(self.plan.phases, self.plan.phases[1:]):
            self.assertEqual(earlier.end_week, later.start_week)

    def test_total_weeks_matches_the_sum_of_phases(self):
        self.assertEqual(self.plan.total_weeks, sum(p.weeks for p in self.plan.phases))
        self.assertEqual(self.plan.end_week, self.plan.phases[0].start_week + self.plan.total_weeks)

    def test_every_phase_has_an_owner_and_an_exit_criterion(self):
        for phase in self.plan.phases:
            self.assertTrue(phase.owner)
            self.assertTrue(phase.exit_criteria)
            self.assertTrue(phase.deliverables)

    def test_weak_data_buys_a_longer_proof_phase(self):
        weak = dataclasses.replace(self.case, data_readiness=1, feasibility=1, id="WEAK")
        strong = dataclasses.replace(self.case, data_readiness=5, feasibility=5, id="STRONG")
        weak_plan = build_workplan(weak, wave=1)
        strong_plan = build_workplan(strong, wave=1)
        self.assertGreater(
            weak_plan.phases[1].weeks,
            strong_plan.phases[1].weeks,
            "a case with poor data readiness should not get the same proof phase",
        )
        self.assertGreater(weak_plan.total_weeks, strong_plan.total_weeks)

    def test_schedule_skips_parked_cases_by_default(self):
        plans = schedule(self.rows, self.assumptions)
        tiers = {row.use_case.id: row.tier for row in self.rows}
        planned = {plan.use_case_id for plan in plans}
        self.assertFalse(any(tiers[case_id] == "C" for case_id in planned))
        self.assertEqual(len(planned), len(plans), "a case was scheduled twice")

    def test_parked_cases_can_be_included(self):
        with_parked = schedule(self.rows, self.assumptions, include_parked=True)
        self.assertEqual(len(with_parked), len(self.rows))

    def test_schedule_is_deterministic(self):
        first = [(p.use_case_id, p.phases[0].start_week) for p in schedule(self.rows, self.assumptions)]
        second = [(p.use_case_id, p.phases[0].start_week) for p in schedule(self.rows, self.assumptions)]
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
