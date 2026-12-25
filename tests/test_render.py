import re
import unittest

from aitw import geo, market, render, workplan
from aitw.models import load_assumptions, load_portfolio
from aitw.scoring import score_portfolio


class RenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.portfolio = load_portfolio()
        cls.assumptions = load_assumptions()
        cls.rows = score_portfolio(cls.portfolio.use_cases, cls.assumptions)
        shapes = geo.load_shapes()
        cls.markets = market.build_markets(shapes, cls.assumptions)
        cls.plans = workplan.schedule(cls.rows, cls.assumptions)
        cls.page = render.render(
            cls.portfolio, cls.assumptions, cls.rows, cls.plans,
            shapes, cls.markets, market.wave_counts(cls.markets),
        )

    def test_every_case_appears(self):
        for case in self.portfolio.use_cases:
            self.assertIn(f'id="{case.id}"', self.page)
            self.assertIn(render.esc(case.name), self.page)

    def test_page_is_self_contained(self):
        """No external requests: the brief has to open from a train with no signal."""
        external = re.findall(r'(?:src|href)="(?!#)([^"]+)"', self.page)
        self.assertEqual([e for e in external if e.startswith(("http", "//"))], [])

    def test_no_template_leftovers(self):
        self.assertNotIn("None", self.page)
        self.assertNotIn("€nan", self.page)
        # Tooltips travel as HTML inside an attribute, so they are escaped twice
        # on purpose; anything escaped three times is a bug.
        self.assertNotIn("&amp;amp;amp;", self.page)

    def test_numbers_are_formatted(self):
        self.assertNotIn("€nan", self.page)
        self.assertNotIn("inf", self.page)
        self.assertRegex(self.page, r"€\d+\.\d+m")

    def test_filters_and_tooltips_are_wired(self):
        self.assertIn('data-filter="A"', self.page)
        self.assertIn('aria-pressed="false"', self.page)
        self.assertGreater(self.page.count("data-tip="), 30)

    def test_all_sections_present(self):
        for section in ("portrait", "value", "geospatial", "cases", "roadmap", "method"):
            self.assertIn(f'id="{section}"', self.page)

    def test_interactive_controls_are_wired(self):
        for hook in ('id="case-data"', 'id="preset-data"', 'id="palette-data"',
                     'data-policy="', 'data-lens="wave"', 'id="rec-headline"'):
            self.assertIn(hook, self.page)
        self.assertIn("window.__brief", self.page)

    def test_geospatial_cases_carry_a_spatial_method(self):
        geo = [r for r in self.rows if r.use_case.geospatial]
        self.assertEqual(len(geo), 4)
        for row in geo:
            self.assertTrue(row.use_case.spatial_method, row.use_case.id)
            self.assertIn(render.esc(row.use_case.spatial_method), self.page)

    def test_every_case_has_a_division(self):
        for row in self.rows:
            self.assertTrue(row.use_case.division, row.use_case.id)

    def test_disclaimer_is_carried_through(self):
        self.assertIn(render.esc(self.portfolio.disclaimer), self.page)

    def test_print_styles_exist(self):
        self.assertIn("@media print", self.page)


if __name__ == "__main__":
    unittest.main()
