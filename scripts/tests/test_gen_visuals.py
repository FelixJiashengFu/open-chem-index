"""Regression checks for the statistics drawn in the README figures."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gen_visuals as figures  # noqa: E402


class FigureStatsTests(unittest.TestCase):
    def test_overlap_follows_plot_order_without_counting_a_record_twice(self):
        # One three-field record adds three pairs but only one multi-field entry.
        multi, pairs = figures.field_overlap([0b101, 0b101, 0b111, 0b010], [2, 0, 1])
        self.assertEqual(multi, 3)
        self.assertEqual(pairs, {(0, 1): 3, (0, 2): 1, (1, 2): 1})

    def test_lorenz_preserves_ties_and_the_upper_tail(self):
        points, gini = figures.lorenz([1, 0, 0, 3])
        self.assertEqual(points, [(0, 0), (.5, 0), (.75, .25), (1, 1)])
        self.assertAlmostEqual(gini, .625)
        self.assertAlmostEqual(figures.lorenz([1] * 99 + [101])[1], .495)

    def test_equal_star_counts(self):
        points, gini = figures.lorenz([12, 12, 12])
        self.assertEqual(points, [(0, 0), (1, 1)])
        self.assertAlmostEqual(gini, 0)

    def test_count_axis_contains_the_largest_bar(self):
        for count in (1, 99, 100, 7654, 10_001):
            self.assertGreaterEqual(figures.nice_limit(count), count)
        self.assertEqual(figures.nice_limit(7654), 8000)


if __name__ == "__main__":
    unittest.main()
