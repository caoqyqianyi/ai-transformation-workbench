import unittest

from aitw.models import load_assumptions, load_portfolio
from aitw.scoring import PAYBACK_CEILING_MONTHS, score_portfolio, summary


class ScoringTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assumptions = load_assumptions()
        cls.portfolio = load_portfolio()
        cls.rows = score_portfolio(cls.portfolio.use_cases, cls.assumptions)

    def test_every_case_is_scored_once(self):
        self.assertEqual(len(self.rows), len(self.portfolio.use_cases))
        self.assertEqual(len({r.use_case.id for r in self.rows}), len(self.rows))

    def test_ranks_are_dense_and_ordered_by_score(self):
        self.assertEqual([r.rank for r in self.rows], list(range(1, len(self.rows) + 1)))
        scores = [r.score for r in self.rows]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_scores_are_bounded(self):
        for row in self.rows:
            self.assertGreaterEqual(row.score, 0.0)
            self.assertLessEqual(row.score, 1.0)

    def test_nothing_with_negative_npv_is_funded(self):
        for row in self.rows:
            if row.npv <= 0:
                self.assertNotEqual(row.tier, "A", f"{row.use_case.id} funded despite negative NPV")

    def test_no_tier_a_case_breaks_the_payback_ceiling(self):
        for row in self.rows:
            if row.tier == "A":
                self.assertLessEqual(row.profile.payback_months, PAYBACK_CEILING_MONTHS)

    def test_tiers_use_only_declared_labels(self):
        for row in self.rows:
            self.assertIn(row.tier, self.assumptions.tier_labels)
            self.assertEqual(row.tier_label, self.assumptions.tier_labels[row.tier])

    def test_raising_the_bar_demotes_cases(self):
        stricter = load_assumptions()
        stricter.tiers = {"A": 0.99, "B": 0.98}
        rows = score_portfolio(self.portfolio.use_cases, stricter)
        self.assertEqual(sum(1 for r in rows if r.tier == "A"), 0)

    def test_value_component_is_monotone_in_npv(self):
        """Whatever the scaling, a bigger business case must never score lower on value."""
        ordered = sorted(self.rows, key=lambda r: r.npv)
        for lower, higher in zip(ordered, ordered[1:]):
            self.assertLessEqual(lower.components["value"], higher.components["value"])

    def test_summary_adds_up(self):
        stats = summary(self.rows)
        self.assertEqual(
            stats["tier_a_count"] + stats["tier_b_count"] + stats["tier_c_count"],
            stats["count"],
        )
        self.assertAlmostEqual(
            stats["tier_a_npv"],
            sum(r.npv for r in self.rows if r.tier == "A"),
        )


if __name__ == "__main__":
    unittest.main()
