"""Run with: python -m unittest discover -s tests -p "test_pei_core.py" """
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pei_core as c

START = c.Endpoint(100, 20, c.BLOCK_DERIVED)
END = c.Endpoint(200, 10, c.BLOCK_DERIVED)


class Equations(unittest.TestCase):
    def test_doubling_both_terms_quadruples_price(self):
        self.assertAlmostEqual(c.relative_price(20000, START, END), 80000)

    def test_expanded_and_compound_forms_agree(self):
        p, e = c.annual_rates(START, END)
        self.assertAlmostEqual(c.compound_price(20000, p, e), c.relative_price(20000, START, END))

    def test_mixed_hashrate_basis_is_refused(self):
        with self.assertRaisesRegex(ValueError, "mixed hashrate basis"):
            c.relative_price(20000, START, c.Endpoint(200, 10, c.DIFFICULTY_IMPLIED))
        with self.assertRaisesRegex(ValueError, "mixed hashrate basis"):
            c.annual_rates(START, c.Endpoint(200, 10, c.DIFFICULTY_IMPLIED))

    def test_lag_is_applied_once_at_the_target(self):
        p, e = c.annual_rates(START, END)
        self.assertAlmostEqual(c.prospective_price(20000, p, e), 80000 * 0.67195)

    def test_zero_lag_matches_unlagged_value(self):
        self.assertAlmostEqual(c.prospective_price(100, .2, .1, 0, .1), c.compound_price(100, .2, .1))

    def test_awareness_table(self):
        self.assertAlmostEqual(c.recognition_factor(1, .1, 16), .8147, places=4)
        self.assertAlmostEqual(c.recognition_factor(1, .1, 96), .999960, places=6)

    def test_divergence_sign(self):
        self.assertAlmostEqual(c.divergence(60000, 80000), -25)
        self.assertEqual(c.divergence(80000, 80000), 0)

    def test_constant_gap_tracks_the_index(self):
        self.assertAlmostEqual(c.implied_price(100, 30, .15, 0, 3), 30 * 1.15 ** 3)

    def test_invalid_inputs(self):
        for call in (
            lambda: c.divergence(1, 0),
            lambda: c.Endpoint(-1, 10, "x"),
            lambda: c.Endpoint(1, 10, ""),
            lambda: c.Endpoint(float("nan"), 10, "x"),
            lambda: c.compound_price(1, .1, 1),
            lambda: c.remaining_lag(1.1, .1, 1),
            lambda: c.remaining_lag(.5, .1, -1),
        ):
            with self.assertRaises(ValueError):
                call()


class PhysicalPrice(unittest.TestCase):
    day = date(2026, 12, 22)

    def series(self, **overrides):
        first = date(2022, 12, 22)
        prices = {first + timedelta(i): 100.0 for i in range((self.day - first).days)}
        prices.update(overrides.get("prices", {}))
        return list(prices.items())

    def test_earliest_minimum_wins(self):
        low, later = date(2022, 12, 31), date(2023, 1, 5)
        rows = self.series(prices={low: 50.0, later: 50.0})
        self.assertEqual(c.physical_price(rows, self.day), (low, 50.0))

    def test_valuation_date_is_excluded_and_start_included(self):
        rows = self.series() + [(self.day, 1.0)]
        self.assertEqual(c.physical_price(rows, self.day), (date(2022, 12, 22), 100.0))

    def test_incomplete_window_is_refused(self):
        with self.assertRaisesRegex(ValueError, "complete 48-month"):
            c.physical_price(self.series()[30:], self.day)
        with self.assertRaisesRegex(ValueError, "complete 48-month"):
            c.physical_price(self.series()[:-30], self.day)

    def test_leap_day(self):
        self.assertEqual(c.add_years(date(2024, 2, 29), -1), date(2023, 2, 28))
        self.assertEqual(c.add_years(date(2024, 2, 29), -4), date(2020, 2, 29))


class Singularity(unittest.TestCase):
    def test_years_to_one_joule_per_terahash(self):
        self.assertEqual(2025 + c.years_to_efficiency(9.5, .083), 2051)
        self.assertEqual(2026 + c.years_to_efficiency(8.9, .083), 2052)
        self.assertEqual(c.years_to_efficiency(1.0, .1), 0)
        self.assertEqual(c.years_to_efficiency(2.0, .5), 1)

    def test_break_even_tariff_zeroes_the_margin(self):
        revenue = c.daily_revenue(1, 1000, 50000, 3.125)
        tariff = c.break_even_tariff(1, 10, revenue)
        self.assertAlmostEqual(revenue, c.daily_electricity(1, 10, tariff))


class Published(unittest.TestCase):
    def test_published_figures_reproduce(self):
        rows = c.reproduce(c.load_data())
        self.assertGreater(len(rows), 30)
        for row in rows:
            with self.subTest(row["check"]):
                self.assertTrue(row["ok"], row)


if __name__ == "__main__":
    unittest.main()
