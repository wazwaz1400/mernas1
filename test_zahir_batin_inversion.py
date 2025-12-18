import unittest

from zahir_batin_inversion import (
    DualNatureProfile,
    calculate_divergence,
    derive_hidden_essence,
    mirror_chart_data,
)


class TestZahirBatinInversion(unittest.TestCase):
    def test_derive_hidden_essence_swaps_opposites(self) -> None:
        manifest = {"heat": 10, "cold": 20, "dryness": 30, "humidity": 40}
        hidden = derive_hidden_essence(manifest)
        self.assertEqual(hidden["cold"], 10)
        self.assertEqual(hidden["heat"], 20)
        self.assertEqual(hidden["humidity"], 30)
        self.assertEqual(hidden["dryness"], 40)

    def test_dual_profile_conserves_magnitude(self) -> None:
        manifest = {"heat": 1, "cold": 2, "dryness": 3, "humidity": 4}
        profile = DualNatureProfile.from_manifest(manifest)
        self.assertEqual(sum(profile.manifest_state_units.values()), sum(profile.hidden_state_units.values()))

    def test_calculate_divergence_flags_candidate(self) -> None:
        # Manifest: stone-like (cold+dryness > 80%)
        manifest = {"heat": 5, "cold": 80, "dryness": 10, "humidity": 5}
        # Hidden: life-like (heat+humidity > 80%) by inversion
        hidden = derive_hidden_essence(manifest)
        out = calculate_divergence(manifest, hidden, threshold=0.80)
        self.assertTrue(out["flagged"])
        self.assertEqual(out["label"], "Philosopher's Stone Candidate")

    def test_calculate_divergence_not_flagged(self) -> None:
        manifest = {"heat": 30, "cold": 30, "dryness": 20, "humidity": 20}
        hidden = derive_hidden_essence(manifest)
        out = calculate_divergence(manifest, hidden, threshold=0.80)
        self.assertFalse(out["flagged"])

    def test_mirror_chart_data_sign_convention(self) -> None:
        manifest = {"heat": 1, "cold": 2, "dryness": 3, "humidity": 4}
        hidden = derive_hidden_essence(manifest)
        data = mirror_chart_data(manifest, hidden)
        self.assertEqual(data["labels"], ["heat", "cold", "dryness", "humidity"])
        self.assertEqual(data["left"]["values"], [-1, -2, -3, -4])
        self.assertEqual(data["right"]["values"], [2, 1, 4, 3])


if __name__ == "__main__":
    unittest.main()
