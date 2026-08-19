import unittest
from unittest import mock

from phonelookup.httpclient import HttpError
from phonelookup.number import parse_number
from phonelookup.providers import build_providers
from phonelookup.providers.numverify import NumVerifyProvider
from phonelookup.providers.offline import OfflineProvider
from phonelookup.providers.twilio import TwilioProvider

NUMBER = parse_number("+14155552671", "US")

TWILIO_PAYLOAD = {
    "valid": True,
    "country_code": "US",
    "caller_name": {"caller_name": "ACME PLUMBING LLC", "caller_type": "BUSINESS",
                    "error_code": None},
    "line_type_intelligence": {"carrier_name": "Verizon Wireless", "type": "mobile"},
}


class TwilioProviderTests(unittest.TestCase):
    def test_unconfigured_reports_instead_of_calling_out(self):
        provider = TwilioProvider(account_sid=None, auth_token=None)
        self.assertFalse(provider.available)
        with mock.patch("phonelookup.providers.twilio.get_json") as get_json:
            result = provider.lookup(NUMBER)
        get_json.assert_not_called()
        self.assertIn("not configured", result.error)

    def test_extracts_owner_carrier_and_line_type(self):
        provider = TwilioProvider("AC123", "token")
        with mock.patch("phonelookup.providers.twilio.get_json",
                        return_value=TWILIO_PAYLOAD) as get_json:
            result = provider.lookup(NUMBER)

        self.assertEqual(result.owner.name, "ACME PLUMBING LLC")
        self.assertEqual(result.owner.kind, "business")
        self.assertEqual(result.owner.confidence, "high")
        self.assertEqual(result.carrier, "Verizon Wireless")
        self.assertEqual(result.line_type, "mobile")
        self.assertIsNone(result.error)

        url, kwargs = get_json.call_args[0][0], get_json.call_args[1]
        self.assertTrue(url.endswith("/%2B14155552671"))
        self.assertEqual(kwargs["params"]["Fields"], "caller_name,line_type_intelligence")
        self.assertEqual(kwargs["auth"], ("AC123", "token"))

    def test_missing_cnam_record_is_reported_without_an_owner(self):
        payload = dict(TWILIO_PAYLOAD,
                       caller_name={"caller_name": None, "error_code": 60600})
        provider = TwilioProvider("AC123", "token")
        with mock.patch("phonelookup.providers.twilio.get_json", return_value=payload):
            result = provider.lookup(NUMBER)
        self.assertIsNone(result.owner)
        self.assertIn("60600", result.error)

    def test_http_failure_becomes_an_error_not_an_exception(self):
        provider = TwilioProvider("AC123", "token")
        with mock.patch("phonelookup.providers.twilio.get_json",
                        side_effect=HttpError("Authenticate", status=401)):
            result = provider.lookup(NUMBER)
        self.assertIsNone(result.owner)
        self.assertIn("Authenticate", result.error)


class NumVerifyProviderTests(unittest.TestCase):
    def test_maps_carrier_and_location(self):
        payload = {"valid": True, "carrier": "AT&T Mobility", "line_type": "mobile",
                   "location": "Novato", "country_name": "United States"}
        with mock.patch("phonelookup.providers.numverify.get_json", return_value=payload):
            result = NumVerifyProvider("key").lookup(NUMBER)
        self.assertEqual(result.carrier, "AT&T Mobility")
        self.assertEqual(result.region, "Novato, United States")
        self.assertIsNone(result.owner)

    def test_api_error_payload_is_surfaced(self):
        payload = {"success": False, "error": {"info": "Invalid access key."}}
        with mock.patch("phonelookup.providers.numverify.get_json", return_value=payload):
            result = NumVerifyProvider("key").lookup(NUMBER)
        self.assertIn("Invalid access key.", result.error)


class OfflineProviderTests(unittest.TestCase):
    def test_passes_through_parser_metadata_and_never_names_an_owner(self):
        result = OfflineProvider().lookup(NUMBER)
        self.assertIsNone(result.owner)
        self.assertEqual(result.region, NUMBER.region)


class RegistryTests(unittest.TestCase):
    def test_builds_the_default_pipeline(self):
        names = [p.name for p in build_providers()]
        self.assertEqual(names, ["offline", "twilio", "numverify"])

    def test_rejects_an_unknown_provider(self):
        with self.assertRaises(KeyError):
            build_providers(["nope"])


if __name__ == "__main__":
    unittest.main()
