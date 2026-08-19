import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from phonelookup import lookup
from phonelookup.cli import format_result, main
from phonelookup.models import OwnerRecord, ProviderResult
from phonelookup.web import render_result


class FakeProvider:
    """Stands in for a network provider in tests."""

    live = True

    def __init__(self, name="fake", returns_owner=True, result=None):
        self.name = name
        self.returns_owner = returns_owner
        self.available = True
        self._result = result or ProviderResult(provider=name)
        self.calls = []

    def lookup(self, number):
        self.calls.append(number.e164)
        return self._result


def owner_provider(name, confidence, provider_name="fake"):
    return FakeProvider(
        name=provider_name,
        result=ProviderResult(
            provider=provider_name,
            owner=OwnerRecord(name=name, source=provider_name, confidence=confidence),
        ),
    )


class LookupTests(unittest.TestCase):
    def test_returns_the_owner_a_provider_reports(self):
        result = lookup("+1 415-555-2671", providers=[owner_provider("Jane Rivera", "high")])
        self.assertEqual(result.owner_name, "Jane Rivera")
        self.assertEqual(result.e164, "+14155552671")
        self.assertTrue(result.valid)

    def test_prefers_the_highest_confidence_name_and_keeps_the_rest(self):
        providers = [
            owner_provider("J RIVERA", "low", "guesser"),
            owner_provider("Jane Rivera", "high", "carrier"),
        ]
        result = lookup("+14155552671", providers=providers)
        self.assertEqual(result.owner_name, "Jane Rivera")
        self.assertEqual({c.name for c in result.candidates}, {"J RIVERA", "Jane Rivera"})

    def test_fills_metadata_gaps_from_later_providers(self):
        provider = FakeProvider(
            result=ProviderResult(provider="fake", carrier="Verizon", line_type="mobile")
        )
        result = lookup("+14155552671", providers=[provider])
        self.assertEqual(result.carrier, "Verizon")
        self.assertEqual(result.line_type, "mobile")

    def test_live_carrier_overrides_the_numbering_plan_and_notes_porting(self):
        # +14155552671 is allocated to a carrier in the offline database; a
        # live provider reporting a different one means the number was ported.
        provider = FakeProvider(result=ProviderResult(provider="fake", carrier="Twilio"))
        with mock.patch("phonelookup.number.pn_carrier.name_for_number", return_value="AT&T"):
            result = lookup("+14155552671", providers=[provider])
        self.assertEqual(result.carrier, "Twilio")
        self.assertTrue(any("ported" in note for note in result.notes))

    def test_invalid_input_is_returned_as_an_error_not_raised(self):
        result = lookup("not a phone number")
        self.assertIsNone(result.e164)
        self.assertTrue(result.errors)
        self.assertIsNone(result.owner)

    def test_impossible_number_is_flagged_but_still_looked_up(self):
        provider = owner_provider("Someone", "high")
        result = lookup("+1 111 111 1111", providers=[provider])
        self.assertFalse(result.valid)
        self.assertTrue(any("not a valid number" in note for note in result.notes))
        self.assertEqual(provider.calls, ["+11111111111"])

    def test_notes_when_no_owner_provider_is_configured(self):
        result = lookup("+14155552671", providers=["offline"])
        self.assertIsNone(result.owner)
        self.assertTrue(any("No owner-name provider" in note for note in result.notes))

    def test_provider_errors_are_collected(self):
        provider = FakeProvider(result=ProviderResult(provider="fake", error="boom"))
        result = lookup("+14155552671", providers=[provider])
        self.assertIn("[fake] boom", result.errors)

    def test_accepts_provider_names(self):
        result = lookup("+14155552671", providers=["offline"])
        self.assertEqual(result.providers_used, ["offline"])

    def test_region_argument_controls_bare_national_numbers(self):
        self.assertEqual(lookup("020 7183 8750", providers=["offline"], region="GB").e164,
                         "+442071838750")


class RenderingTests(unittest.TestCase):
    def test_cli_output_shows_owner_and_source(self):
        result = lookup("+14155552671", providers=[owner_provider("Jane Rivera", "high", "carrier")])
        text = format_result(result)
        self.assertIn("Owner:     Jane Rivera", text)
        self.assertIn("carrier", text)

    def test_cli_output_says_not_found_when_there_is_no_owner(self):
        self.assertIn("Owner:     not found", format_result(lookup("+14155552671", providers=["offline"])))

    def test_cli_output_explains_unreadable_input(self):
        self.assertIn("Could not read", format_result(lookup("nonsense")))

    def test_web_escapes_provider_supplied_names(self):
        provider = owner_provider("<script>alert(1)</script>", "high")
        html = render_result(lookup("+14155552671", providers=[provider]))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)


class CliTests(unittest.TestCase):
    def test_exit_code_is_1_when_no_owner_is_found(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(["+14155552671", "--provider", "offline"])
        self.assertEqual(code, 1)
        self.assertIn("+14155552671", buffer.getvalue())

    def test_json_output_is_machine_readable(self):
        import json

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            main(["+14155552671", "--provider", "offline", "--json"])
        self.assertEqual(json.loads(buffer.getvalue())["e164"], "+14155552671")

    def test_reads_numbers_from_stdin_when_not_a_tty(self):
        buffer = io.StringIO()
        stdin = io.StringIO("+14155552671\n+442071838750\n")
        stdin.isatty = lambda: False
        with redirect_stdout(buffer), mock.patch("sys.stdin", stdin):
            main(["--provider", "offline"])
        output = buffer.getvalue()
        self.assertIn("+14155552671", output)
        self.assertIn("+442071838750", output)


if __name__ == "__main__":
    unittest.main()
