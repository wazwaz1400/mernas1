import unittest

from rank_scaler import RankScaler


class TestRankScaler(unittest.TestCase):
    def test_ab_vs_ba_positional_decay(self) -> None:
        scaler = RankScaler(apply_zawaid_shift=False)

        # A-B: Alif at rank0 => 1 Degree; Ba at rank1 => 2 Minutes
        tokens_ab = [
            {"norm": "ا", "tag": "ROOT", "dropped": False},
            {"norm": "ب", "tag": "ROOT", "dropped": False},
        ]
        total_ab, _details_ab = scaler.scale_tokens(tokens_ab)

        # B-A: Ba at rank0 => 2 Degrees; Alif at rank1 => 1 Minute
        tokens_ba = [
            {"norm": "ب", "tag": "ROOT", "dropped": False},
            {"norm": "ا", "tag": "ROOT", "dropped": False},
        ]
        total_ba, _details_ba = scaler.scale_tokens(tokens_ba)

        self.assertNotEqual(total_ab, total_ba)

        # Expected exact atomic-units totals:
        # AB = 1*60^4 + 2*60^3
        # BA = 2*60^4 + 1*60^3
        self.assertEqual(total_ab, (1 * (60**4)) + (2 * (60**3)))
        self.assertEqual(total_ba, (2 * (60**4)) + (1 * (60**3)))

        self.assertEqual(scaler.format_result(total_ab), "1 Degree, 2 Minutes")
        self.assertEqual(scaler.format_result(total_ba), "2 Degrees, 1 Minute")


if __name__ == "__main__":
    unittest.main()
