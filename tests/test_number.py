import unittest

from phonelookup.number import (
    InvalidNumberError,
    _fallback_parse,
    parse_number,
)


class ParseNumberTests(unittest.TestCase):
    def test_normalizes_common_us_formats_to_the_same_e164(self):
        for raw in ("+1 415-555-2671", "(415) 555-2671", "415.555.2671", "1 415 555 2671"):
            with self.subTest(raw=raw):
                self.assertEqual(parse_number(raw, "US").e164, "+14155552671")

    def test_reads_the_00_international_prefix(self):
        self.assertEqual(parse_number("00442071838750", "US").e164, "+442071838750")

    def test_strips_an_extension(self):
        self.assertEqual(parse_number("415-555-2671 ext. 42", "US").e164, "+14155552671")

    def test_keeps_country_metadata(self):
        parsed = parse_number("+442071838750", "US")
        self.assertEqual(parsed.country_code, 44)
        self.assertEqual(parsed.country, "United Kingdom")
        self.assertTrue(parsed.valid)

    def test_bad_shape_number_parses_but_is_marked_invalid(self):
        self.assertFalse(parse_number("+1 111 111 1111", "US").valid)

    def test_rejects_non_numeric_input(self):
        for raw in ("who owns this", "", "   ", "abc123"):
            with self.subTest(raw=raw):
                with self.assertRaises(InvalidNumberError):
                    parse_number(raw, "US")


class FallbackParserTests(unittest.TestCase):
    """The parser used when the phonenumbers library is not installed."""

    def test_handles_national_and_international_forms(self):
        self.assertEqual(_fallback_parse("(415) 555-2671", "US").e164, "+14155552671")
        self.assertEqual(_fallback_parse("1-415-555-2671", "US").e164, "+14155552671")
        self.assertEqual(_fallback_parse("00442071838750", "US").e164, "+442071838750")

    def test_splits_multi_digit_country_codes(self):
        parsed = _fallback_parse("+442071838750", "US")
        self.assertEqual(parsed.country_code, 44)
        self.assertEqual(parsed.national_number, "2071838750")

    def test_flags_impossible_nanp_numbers(self):
        self.assertFalse(_fallback_parse("+1 015 555 2671", "US").valid)
        self.assertFalse(_fallback_parse("+1 415 055 2671", "US").valid)
        self.assertTrue(_fallback_parse("+1 415 555 2671", "US").valid)

    def test_unknown_region_without_country_code_is_rejected(self):
        with self.assertRaises(InvalidNumberError):
            _fallback_parse("5552671", "XX")


if __name__ == "__main__":
    unittest.main()
