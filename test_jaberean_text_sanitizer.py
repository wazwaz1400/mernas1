import unittest

from jaberean_text_sanitizer import JabereanTextSanitizer, SanitizerConfig


class TestJabereanTextSanitizer(unittest.TestCase):
    def test_clean_text_strips_diacritics_and_non_arabic(self) -> None:
        s = JabereanTextSanitizer().clean_text("اَلْعِلْمُ!!! 123")
        self.assertEqual(s, "العلم")

    def test_clean_text_normalizes_alif_forms(self) -> None:
        s = JabereanTextSanitizer().clean_text("أإآٱ")
        self.assertEqual(s, "اااا")

    def test_ta_marbuta_mode_ta_default(self) -> None:
        s = JabereanTextSanitizer().clean_text("رحمة")
        self.assertEqual(s, "رحمت")

    def test_ta_marbuta_mode_ha(self) -> None:
        sanitizer = JabereanTextSanitizer(config=SanitizerConfig(ta_marbuta_mode="ha"))
        s = sanitizer.clean_text("رحمة")
        self.assertEqual(s, "رحمه")

    def test_isqat_alif_definite_article_level1(self) -> None:
        sanitizer = JabereanTextSanitizer(config=SanitizerConfig(esoteric_level=1))
        tokens = sanitizer.analyze_morphology("الكتاب")
        self.assertGreaterEqual(len(tokens), 2)
        self.assertEqual(tokens[0]["norm"], "ا")
        self.assertTrue(tokens[0]["dropped"])
        self.assertEqual(tokens[0]["tag"], "ZIYADA")

    def test_root_alif_preserved_when_hamzat_qat(self) -> None:
        # Begins with hamzat-qat in raw form; should not be treated as wasl.
        sanitizer = JabereanTextSanitizer(config=SanitizerConfig(esoteric_level=2))
        tokens = sanitizer.analyze_morphology("أخذ")
        self.assertGreaterEqual(len(tokens), 1)
        self.assertEqual(tokens[0]["norm"], "ا")
        self.assertFalse(tokens[0]["dropped"])

    def test_zawaid_affix_tagging(self) -> None:
        sanitizer = JabereanTextSanitizer(config=SanitizerConfig(esoteric_level=1))
        tokens = sanitizer.analyze_morphology("والعلم")
        self.assertGreaterEqual(len(tokens), 1)
        # leading waw is commonly an affix; should be tagged ZIYADA
        self.assertEqual(tokens[0]["norm"], "و")
        self.assertEqual(tokens[0]["tag"], "ZIYADA")


if __name__ == "__main__":
    unittest.main()
