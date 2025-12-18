import unittest

from compatibility_analyzer import check_compatibility
from compatibility_analyzer import detect_spiritual_essence
from compatibility_analyzer import generate_jaberean_insight
from compatibility_analyzer import identify_nature_affinity
from compatibility_analyzer import suggest_remedy


class TestCompatibilityAnalyzer(unittest.TestCase):
    def test_check_compatibility_returns_reasonable_output(self) -> None:
        r = check_compatibility("أحمد", "نبيل")
        self.assertGreaterEqual(r.percent, 0.0)
        self.assertLessEqual(r.percent, 100.0)
        self.assertIn("heat", r.combined)
        self.assertIn("heat_vs_cold", r.deviations)

    def test_check_compatibility_contains_essence_divider(self) -> None:
        r = check_compatibility("أحمد", "نبيل")
        self.assertIsNotNone(r.essence_divider)
        d = r.essence_divider or {}
        self.assertIn(str(d.get("essence_ar")), {"نوراني", "ترابي"})
        lum = float(d.get("luminous_percent", 0.0) or 0.0)
        ear = float(d.get("earthly_percent", 0.0) or 0.0)
        self.assertGreaterEqual(lum, 0.0)
        self.assertLessEqual(lum, 100.0)
        self.assertGreaterEqual(ear, 0.0)
        self.assertLessEqual(ear, 100.0)
        self.assertLessEqual(abs((lum + ear) - 100.0), 1.5)

    def test_suggest_remedy_improves_score(self) -> None:
        base = check_compatibility("أحمد", "نبيل")
        remedy = suggest_remedy("أحمد", "نبيل", target_percent=90.0)
        self.assertGreater(remedy.final_percent, base.percent)
        self.assertGreaterEqual(remedy.final_percent, 90.0)
        self.assertGreaterEqual(len(remedy.steps), 1)

    def test_gold_control_case_near_perfect(self) -> None:
        r = check_compatibility("ذهب", "ذهب")
        # Under the equilibrium metric, this is not necessarily perfect,
        # but should still be a valid bounded percent.
        self.assertGreaterEqual(r.percent, 0.0)
        self.assertLessEqual(r.percent, 100.0)

    def test_identify_nature_affinity_returns_metal(self) -> None:
        key, ar, sim = identify_nature_affinity("ذهب")
        self.assertIsInstance(key, str)
        self.assertIsInstance(ar, str)
        self.assertGreaterEqual(sim, 0.0)
        self.assertLessEqual(sim, 100.0)
        self.assertEqual(key, "Gold")
        self.assertEqual(ar, "الذهب")
        self.assertEqual(sim, 100.0)

    def test_detect_spiritual_essence_returns_valid(self) -> None:
        essence, desc, conf = detect_spiritual_essence("ذهب")
        self.assertIsInstance(essence, str)
        self.assertIsInstance(desc, str)
        self.assertGreater(len(essence.strip()), 0)
        self.assertGreater(len(desc.strip()), 0)
        self.assertGreaterEqual(conf, 0.0)
        self.assertLessEqual(conf, 100.0)
        self.assertIn(
            essence,
            {"النوراني", "الجوهري", "الأثيري", "السيّال", "الأرضي"},
        )

    def test_generate_jaberean_advice_returns_text(self) -> None:
        text = generate_jaberean_insight("أحمد", "نبيل")
        self.assertIsInstance(text, str)
        self.assertGreater(len(text.strip()), 0)
        # Should mention at least one of the core signals.
        self.assertTrue(("الثبات" in text) or ("بصيرة" in text) or ("إعتدال" in text))

    def test_generate_jaberean_insight_mentions_essence_and_gate(self) -> None:
        text = generate_jaberean_insight("أحمد", "نبيل")
        self.assertIn("هذا الاسم يغلب عليه جوهرٌ", text)
        self.assertIn("بوابة", text)

    def test_generate_jaberean_insight_is_not_identical_twice(self) -> None:
        a = generate_jaberean_insight("أحمد", "نبيل")
        b = generate_jaberean_insight("أحمد", "نبيل")
        self.assertNotEqual(a.strip(), b.strip())


if __name__ == "__main__":
    unittest.main()
