import math
import unittest

from stability_analyzer import StabilityAnalyzer


class TestStabilityAnalyzer(unittest.TestCase):
    def test_exact_harmonic_34_is_perfect(self) -> None:
        a = StabilityAnalyzer(k=0.5)
        # 34 degrees exactly
        r = a.analyze({"degrees": 34})
        self.assertTrue(r["is_harmonic"])
        self.assertAlmostEqual(float(r["deviation"]), 0.0, places=12)
        self.assertAlmostEqual(float(r["score"]), 1.0, places=12)
        self.assertEqual(r["class"], "Perfect Equilibrium (Iksir Grade)")

    def test_near_harmonic_half_degree(self) -> None:
        a = StabilityAnalyzer(k=0.5)
        r = a.analyze({"degrees": 34, "minutes": 30})  # +0.5 degree
        self.assertFalse(r["is_harmonic"])
        self.assertAlmostEqual(float(r["deviation"]), 0.5, places=12)
        self.assertAlmostEqual(float(r["score"]), math.exp(-0.5 * 0.5), places=12)

    def test_int_units_input(self) -> None:
        a = StabilityAnalyzer(k=0.5)
        # 17 degrees in fourth-units => perfect
        units = 17 * (60**4)
        r = a.analyze(int(units))
        self.assertTrue(r["is_harmonic"])
        self.assertAlmostEqual(float(r["score"]), 1.0, places=12)

    def test_gauge_has_zones(self) -> None:
        a = StabilityAnalyzer()
        r = a.analyze({"degrees": 1})
        g = r.get("gauge")
        self.assertIsInstance(g, dict)
        self.assertIn("zones", g)
        self.assertGreaterEqual(len(g["zones"]), 3)


if __name__ == "__main__":
    unittest.main()
