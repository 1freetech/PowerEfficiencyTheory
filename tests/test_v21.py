"""Regression tests for V21; run python -m unittest discover -s tests -p test_v21.py."""
import importlib.util
import math
import os
from pathlib import Path
import sys
import unittest
from dataclasses import replace

path = Path(__file__).resolve().parents[1] / "PowerVTheory21.0.py"
spec = importlib.util.spec_from_file_location("pei_v21", path)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)

class ModelTests(unittest.TestCase):
    def setUp(self):
        self.inputs = m.SimulationInputs(start_year=2025, end_year=2040, projection_start_year=2027)

    def test_lexicon_search(self):
        self.assertEqual(len(m.PEI_DEFINITIONS), 69)
        self.assertEqual(len(m.MINING_LEXICON), 207)
        self.assertEqual(m.lexicon_search(" J/TH ")[0][0], "j/th")
        self.assertEqual(m.lexicon_search("INITIAL LAG")[0][2], "PEI")
        self.assertEqual(m.lexicon_search("no_such_term_xyz"), [])
        self.assertEqual(m.lexicon_search(""), [])
        self.assertLessEqual(len(m.lexicon_search("mining", 4)), 4)

    def test_foundational_terms_and_divergence(self):
        for query in ("physical price", "relative price", "actual price", "valuation divergence", "observation window", "recognition multiplier", "compounded power efficiency index", "four-year interval standard"):
            self.assertTrue(m.lexicon_search(query))
        self.assertAlmostEqual(m.valuation_divergence(150, 100), 50)
        self.assertAlmostEqual(m.valuation_divergence(50, 100), -50)
        self.assertEqual(m.valuation_divergence(100, 100), 0)
        for actual, relative in ((100,0), (100,-1), (-1,100), (float("nan"),100)):
            with self.assertRaises(ValueError):
                m.valuation_divergence(actual, relative)

    def test_growth_and_default_lag(self):
        self.assertEqual(self.inputs.lag_decay, .10)
        s = m.build_price_series(self.inputs)
        self.assertAlmostEqual(s["growth_ratio"], 1.15/.93)
        self.assertAlmostEqual(s["unlagged_values"][-1], 75000*(1.15/.93)**15)
        self.assertEqual(s["lag_factor"][:2], [1., 1.])
        self.assertAlmostEqual(s["lag_factor"][2], .5)
        self.assertAlmostEqual(s["lag_factor"][3], .55)
        self.assertEqual(s["raw_values"][:2], s["unlagged_values"][:2])

    def test_shocks_decay_only_in_forecast(self):
        shock = replace(self.inputs, contraction_severity=.20, contraction_decay=.15)
        s = m.build_price_series(shock)
        base = m.build_price_series(self.inputs)
        self.assertEqual(s["unlagged_values"], base["unlagged_values"])
        for y, factor in zip(s["years"], s["contraction_factor"]):
            self.assertAlmostEqual(factor, .8 if y == 2034 else 1.)
        self.assertAlmostEqual(m.projection_adjustment(2041, 2027, .5, .1, 7, .2, .15)[1], .83)

    def test_invalid_inputs(self):
        for params in [{"lag_start": 1.}, {"lag_decay": -0.1}, {"power_growth": float("nan")}, {"end_year": 2200}, {"efficiency_improvement": .8}, {"start_value": 0}]:
            with self.assertRaises(ValueError):
                m.build_price_series(replace(self.inputs, **params))

    def test_both_monte_carlo_modes(self):
        s = m.build_price_series(self.inputs)
        for f in (lambda: m.build_monte_carlo_overlay(self.inputs, 50, 42), lambda: m.build_quick_noise_overlay(s, 50, 42)):
            a = f()
            self.assertEqual(a, f())
            self.assertEqual(a["years"], s["years"])
            self.assertTrue(all(0 < x <= y <= z for x,y,z in zip(a["p10"],a["p50"],a["p90"])))

    def test_network_and_scenarios(self):
        n = m.NetworkRegimeSimulator(m.build_network_inputs_for_scenario(self.inputs, 25, 42))
        self.assertEqual(n.run(), n.run())
        matrix = m.run_scenario_matrix(self.inputs, 25)
        self.assertEqual(len(matrix["scenarios"]), 3)
        for row in matrix["scenarios"]:
            self.assertTrue(math.isfinite(row["final_value"]))
            self.assertLessEqual(row["p10_final"], row["p90_final"])

    @unittest.skipUnless(os.environ.get("PEI_GUI_TEST") == "1", "requires display")
    def test_gui_modes_and_quick_export(self):
        self.assertTrue(m.GUI_AVAILABLE)
        for cls in (m.QuickSimulator, m.PowerEfficiencySimulator):
            root = m.tk.Tk()
            try:
                root.withdraw()
                app = cls(root)
                root.update_idletasks()
                panel = app.lexicon
                self.assertTrue(panel.glossary.winfo_manager())
                panel.show_all.set(False)
                panel._toggle()
                self.assertFalse(panel.glossary.winfo_manager())
                panel.show_all.set(True)
                panel._toggle()
                self.assertTrue(panel.glossary.winfo_manager())
                panel.query.set("J/TH")
                self.assertIn("J/TH", panel.definition.get("1.0", "end"))
                self.assertEqual(panel.matches[0][0], "j/th")
                if cls is m.QuickSimulator:
                    self.assertIsNotNone(app.last_result)
                    self.assertEqual(app.last_result["inputs"]["lag_decay"], .10)
                    self.assertEqual(app.last_result["version"], "21.0")
                    app.quick_noise.set(True)
                    app.calculate()
                    self.assertEqual(app.last_result["monte_carlo"]["method"], "v7_independent_noise_sensitivity")
                    import tempfile, json
                    from unittest.mock import patch
                    with tempfile.TemporaryDirectory() as d:
                        out = Path(d) / "scenario.json"
                        with patch.object(m.filedialog, "asksaveasfilename", return_value=str(out)), patch.object(m.messagebox, "showinfo"):
                            app.save_validation()
                        self.assertEqual(json.loads(out.read_text()), app.last_result)
                else:
                    self.assertTrue(app.data["years"])
            finally:
                root.destroy()

if __name__ == "__main__":
    unittest.main()
