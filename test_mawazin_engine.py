import unittest

from mawazin_engine import MawazinEngine, compare_contexts


class TestMawazinEngine(unittest.TestCase):
    def test_dhahab_word(self) -> None:
        # "ذهب" = ذ + ه + ب
        # ذ (700) => 11°40'
        # ه (5)   => 0°05'
        # ب (2)   => 0°02'
        # Ref: Kitab al-Hasil, Page 3 (Law of Catalytic Increment)
        # Since ب follows ه (a زوائد letter), it receives +6 minutes => 0°08'.
        # Physical (base) totals: Heat 11°45', Cold 0°02'
        # With the Rank Scaling Law (Pages 43, 280), ranks are cyclical by position (1..5):
        #   ذ rank1 x1, ه rank2 x60, ب rank3 x3600
        # => Heat: 11°40' + (0°05' * 60)=5°00' => 16°40'
        # => Cold: (0°08' * 3600)=480°00'
        engine = MawazinEngine(strict=True)
        res = engine.total_balance("ذهب", detailed=True)

        self.assertEqual(res["physical_totals"]["heat"]["formatted"], "11° 45'")
        self.assertEqual(res["physical_totals"]["cold"]["formatted"], "0° 08'")
        self.assertEqual(res["physical_totals"]["dryness"]["formatted"], "0° 00'")
        self.assertEqual(res["physical_totals"]["humidity"]["formatted"], "0° 00'")
        self.assertEqual(res["physical_totals"]["grand_total"]["formatted"], "11° 53'")

        self.assertEqual(res["totals"]["heat"]["formatted"], "16° 40'")
        self.assertEqual(res["totals"]["cold"]["formatted"], "480° 00'")
        self.assertEqual(res["totals"]["dryness"]["formatted"], "0° 00'")
        self.assertEqual(res["totals"]["humidity"]["formatted"], "0° 00'")

        # Opposition law net force
        self.assertEqual(res["net_forces"]["heat_vs_cold"]["winner"], "cold")
        self.assertEqual(res["net_forces"]["heat_vs_cold"]["net"]["formatted"], "463° 20'")

    def test_rank5_exponential_multiplier(self) -> None:
        # Five letters to reach Rank 5 multiplier (60^4).
        # Use "ب" (2) repeatedly to avoid catalytic bonus ("ب" is not in ZAWAID_LETTERS).
        # Base: ب = 0°02'
        # Ranks: 1..5 multipliers => 1, 60, 3600, 216000, 12960000
        # Cold total = 0°02' * (1 + 60 + 3600 + 216000 + 12960000)
        #           = 0°02' * 131? -> 439322° 02'
        engine = MawazinEngine(strict=True)
        res = engine.total_balance("ببببب", detailed=False)
        self.assertEqual(res["totals"]["cold"]["formatted"], "439322° 02'")

    def test_zawaid_do_not_catalyze_each_other(self) -> None:
        # Exception (Page 3): catalyst letters do NOT catalyze other catalyst letters.
        # "اه": ا (catalyst) followed by ه (also catalyst) => NO +6 minutes on ه.
        # Heat physical total = 0°01' + 0°05' = 0°06'
        engine = MawazinEngine(strict=True)
        res = engine.total_balance("اه", detailed=True)
        self.assertEqual(res["physical_totals"]["heat"]["formatted"], "0° 06'")

        letters = res.get("letters")
        self.assertTrue(isinstance(letters, list) and len(letters) >= 2)
        # Second letter is ه, should NOT be catalyzed.
        self.assertFalse(bool(letters[1].get("catalyzed")))

    def test_kingdom_animal_boosts_heat_and_humidity(self) -> None:
        # Animal should scale heat & humidity by 1.2.
        engine = MawazinEngine(strict=True)
        plant = engine.total_balance("اد", detailed=False, kingdom="plant")
        animal = engine.total_balance("اد", detailed=False, kingdom="animal")

        plant_heat_u = plant["physical_totals"]["heat"]["value"].total_fourth_units
        plant_hum_u = plant["physical_totals"]["humidity"]["value"].total_fourth_units
        animal_heat_u = animal["physical_totals"]["heat"]["value"].total_fourth_units
        animal_hum_u = animal["physical_totals"]["humidity"]["value"].total_fourth_units

        self.assertEqual(animal_heat_u, int(round(plant_heat_u * 1.2)))
        self.assertEqual(animal_hum_u, int(round(plant_hum_u * 1.2)))

    def test_kingdom_mineral_suppresses_heat(self) -> None:
        # Mineral/stone should suppress heat by 0.8.
        engine = MawazinEngine(strict=True)
        plant = engine.total_balance("ا", detailed=False, kingdom="plant")
        mineral = engine.total_balance("ا", detailed=False, kingdom="mineral")
        stone = engine.total_balance("ا", detailed=False, kingdom="stone")

        plant_heat_u = plant["physical_totals"]["heat"]["value"].total_fourth_units
        mineral_heat_u = mineral["physical_totals"]["heat"]["value"].total_fourth_units
        stone_heat_u = stone["physical_totals"]["heat"]["value"].total_fourth_units

        self.assertEqual(mineral_heat_u, int(round(plant_heat_u * 0.8)))
        self.assertEqual(stone_heat_u, mineral_heat_u)

    def test_compare_contexts_shape(self) -> None:
        res = compare_contexts("ميزان", detailed=False)
        self.assertIn("contexts", res)
        ctx = res["contexts"]
        self.assertTrue(all(k in ctx for k in ("plant", "animal", "mineral")))
        # At least one nature should differ between contexts for non-trivial inputs.
        plant_heat = ctx["plant"]["physical_totals"]["heat"]["value"].total_fourth_units
        animal_heat = ctx["animal"]["physical_totals"]["heat"]["value"].total_fourth_units
        self.assertNotEqual(plant_heat, animal_heat)


if __name__ == "__main__":
    unittest.main()
