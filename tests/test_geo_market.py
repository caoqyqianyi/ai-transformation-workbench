import unittest

from aitw import geo
from aitw.models import load_assumptions
from aitw.market import build_markets, top_markets, wave_counts


class GeoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shapes = geo.load_shapes()

    def test_shapes_load(self):
        self.assertGreater(len(self.shapes), 150)

    def test_antarctica_is_dropped(self):
        self.assertNotIn("010", {s.numeric_id for s in self.shapes})

    def test_germany_is_present(self):
        germany = next(s for s in self.shapes if s.numeric_id == "276")
        self.assertEqual(germany.name, "Germany")
        self.assertTrue(germany.rings)

    def test_projection_centre(self):
        x, y = geo.project(0.0, 0.0)
        self.assertAlmostEqual(x, geo.VIEW_WIDTH / 2)
        self.assertAlmostEqual(y, geo.VIEW_HEIGHT / 2)

    def test_projection_corners(self):
        self.assertAlmostEqual(geo.project(-180, 90)[0], 0.0)
        self.assertAlmostEqual(geo.project(180, -90)[1], geo.VIEW_HEIGHT)

    def test_antimeridian_is_split_not_drawn_across(self):
        ring = [(170.0, 0.0), (179.0, 0.0), (-179.0, 0.0), (-170.0, 0.0), (170.0, 0.0)]
        path = geo.ring_to_path(ring)
        # One "M" to open, plus one per jump across the antimeridian (there are two).
        self.assertEqual(path.count("M"), 3, "a ring crossing ±180° must not span the map")

    def test_path_has_no_nan(self):
        for shape in self.shapes[:20]:
            self.assertNotIn("nan", geo.shape_to_path(shape))


class MarketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assumptions = load_assumptions()
        cls.shapes = geo.load_shapes()
        cls.markets = build_markets(cls.shapes, cls.assumptions)

    def test_markets_are_assessed(self):
        self.assertGreater(len(self.markets), 100)

    def test_waves_cover_every_market(self):
        counts = wave_counts(self.markets)
        self.assertEqual(sum(counts.values()), len(self.markets))
        self.assertTrue(all(w in (1, 2, 3) for w in counts))

    def test_ranking_is_descending(self):
        priorities = [m.priority for m in self.markets]
        self.assertEqual(priorities, sorted(priorities, reverse=True))

    def test_wave_one_is_the_top_of_the_ranking(self):
        first_wave = [m for m in self.markets if m.wave == 1]
        rest = [m for m in self.markets if m.wave != 1]
        self.assertLessEqual(max(first_wave, key=lambda m: m.population).priority,
                             max(m.priority for m in self.markets))
        self.assertGreaterEqual(min(m.priority for m in first_wave),
                                max(m.priority for m in rest))

    def test_germany_is_an_anchor_market(self):
        germany = next(m for m in self.markets if m.iso3 == "DEU")
        self.assertEqual(germany.wave, 1)
        self.assertAlmostEqual(germany.lpi, 4.1, places=1)

    def test_only_markets_with_full_indicator_coverage(self):
        for market in self.markets:
            self.assertGreater(market.population, 0)
            self.assertGreater(market.lpi, 0)
            self.assertGreaterEqual(market.internet, 0)
            self.assertGreater(market.gdp_pc, 0)

    def test_top_markets_is_ordered(self):
        top = top_markets(self.markets, limit=5)
        self.assertEqual(len(top), 5)
        self.assertEqual([m.priority for m in top], sorted((m.priority for m in top), reverse=True))


if __name__ == "__main__":
    unittest.main()
