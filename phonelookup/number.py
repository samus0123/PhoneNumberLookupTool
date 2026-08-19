"""Turn whatever the user typed into a canonical E.164 number.

Uses Google's ``phonenumbers`` library when it is installed, since it carries
the real numbering-plan metadata. Without it we fall back to a conservative
parser that only checks the shape of the number and names the country.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

try:  # pragma: no cover - exercised by whichever branch is installed
    import phonenumbers
    from phonenumbers import carrier as pn_carrier, geocoder as pn_geocoder
    from phonenumbers import number_type as pn_number_type, PhoneNumberType

    HAVE_PHONENUMBERS = True
except ImportError:  # pragma: no cover
    phonenumbers = None
    HAVE_PHONENUMBERS = False


class InvalidNumberError(ValueError):
    """Raised when the input cannot be read as a phone number at all."""


# Enough calling codes to name the country in fallback mode. The
# phonenumbers library covers every region when it is available.
CALLING_CODES: dict[int, str] = {
    1: "United States / Canada (NANP)",
    7: "Russia / Kazakhstan",
    20: "Egypt",
    27: "South Africa",
    30: "Greece",
    31: "Netherlands",
    32: "Belgium",
    33: "France",
    34: "Spain",
    36: "Hungary",
    39: "Italy",
    40: "Romania",
    41: "Switzerland",
    43: "Austria",
    44: "United Kingdom",
    45: "Denmark",
    46: "Sweden",
    47: "Norway",
    48: "Poland",
    49: "Germany",
    51: "Peru",
    52: "Mexico",
    53: "Cuba",
    54: "Argentina",
    55: "Brazil",
    56: "Chile",
    57: "Colombia",
    58: "Venezuela",
    60: "Malaysia",
    61: "Australia",
    62: "Indonesia",
    63: "Philippines",
    64: "New Zealand",
    65: "Singapore",
    66: "Thailand",
    81: "Japan",
    82: "South Korea",
    84: "Vietnam",
    86: "China",
    90: "Turkey",
    91: "India",
    92: "Pakistan",
    93: "Afghanistan",
    94: "Sri Lanka",
    95: "Myanmar",
    98: "Iran",
    212: "Morocco",
    213: "Algeria",
    216: "Tunisia",
    218: "Libya",
    220: "Gambia",
    221: "Senegal",
    233: "Ghana",
    234: "Nigeria",
    251: "Ethiopia",
    254: "Kenya",
    255: "Tanzania",
    256: "Uganda",
    260: "Zambia",
    263: "Zimbabwe",
    351: "Portugal",
    352: "Luxembourg",
    353: "Ireland",
    354: "Iceland",
    355: "Albania",
    358: "Finland",
    359: "Bulgaria",
    370: "Lithuania",
    371: "Latvia",
    372: "Estonia",
    375: "Belarus",
    380: "Ukraine",
    381: "Serbia",
    385: "Croatia",
    386: "Slovenia",
    420: "Czechia",
    421: "Slovakia",
    852: "Hong Kong",
    853: "Macau",
    855: "Cambodia",
    856: "Laos",
    880: "Bangladesh",
    886: "Taiwan",
    960: "Maldives",
    961: "Lebanon",
    962: "Jordan",
    963: "Syria",
    964: "Iraq",
    965: "Kuwait",
    966: "Saudi Arabia",
    967: "Yemen",
    968: "Oman",
    971: "United Arab Emirates",
    972: "Israel",
    973: "Bahrain",
    974: "Qatar",
    975: "Bhutan",
    976: "Mongolia",
    977: "Nepal",
    992: "Uzbekistan",
    994: "Azerbaijan",
    995: "Georgia",
    998: "Uzbekistan",
}

# Calling code for the regions we can interpret bare national numbers for
# without the phonenumbers library.
FALLBACK_REGION_CODES: dict[str, int] = {
    "US": 1,
    "CA": 1,
    "GB": 44,
    "AU": 61,
    "DE": 49,
    "FR": 33,
    "IN": 91,
    "NZ": 64,
    "IE": 353,
    "ZA": 27,
}

_ALLOWED_INPUT = re.compile(r"^[+()\-.\s\d]+$")
_EXTENSION = re.compile(r"\s*(?:x|ext\.?|extension)\s*\d+\s*$", re.IGNORECASE)


@dataclass
class ParsedNumber:
    """A phone number normalized to E.164 plus whatever offline metadata we have."""

    raw: str
    e164: str
    country_code: int
    national_number: str
    valid: bool
    country: str | None = None
    region: str | None = None
    carrier: str | None = None
    line_type: str | None = None

    def __str__(self) -> str:
        return self.e164


def _strip_formatting(raw: str) -> str:
    text = _EXTENSION.sub("", raw.strip())
    if not text:
        raise InvalidNumberError("No phone number was provided.")
    if not _ALLOWED_INPUT.match(text):
        raise InvalidNumberError(
            "A phone number may only contain digits, spaces and the "
            "characters + ( ) - ."
        )
    return text


def _normalize_idd(text: str) -> str:
    """Rewrite a leading 00 international prefix as a plus.

    00 is the international access prefix nearly everywhere and is how people
    commonly write foreign numbers, but it is not a valid national prefix, so
    reading it as one turns a good number into a broken E.164 string.
    """
    stripped = text.lstrip()
    if stripped.startswith("+"):
        return text
    digits = re.sub(r"\D", "", stripped)
    if digits.startswith("00") and len(digits) >= 10:
        return "+" + digits[2:]
    return text


def _split_country_code(digits: str) -> tuple[int, str]:
    """Greedily match the longest known calling code, 1 to 3 digits."""
    for size in (3, 2, 1):
        if len(digits) > size:
            candidate = int(digits[:size])
            if candidate in CALLING_CODES:
                return candidate, digits[size:]
    # Unknown calling code: assume a single leading digit so the caller still
    # gets a usable E.164 string.
    return int(digits[0]), digits[1:]


def _fallback_parse(raw: str, default_region: str) -> ParsedNumber:
    text = _normalize_idd(_strip_formatting(raw))
    has_plus = text.lstrip().startswith("+")
    digits = re.sub(r"\D", "", text)

    if not digits:
        raise InvalidNumberError("No digits found in the input.")

    if has_plus:
        country_code, national = _split_country_code(digits)
    else:
        region = (default_region or "US").upper()
        country_code = FALLBACK_REGION_CODES.get(region)
        if country_code is None:
            raise InvalidNumberError(
                f"Cannot interpret a number without a country code for region "
                f"{region!r}. Type it in full international form, e.g. +14155552671."
            )
        national = digits
        # NANP numbers are often written with a leading trunk '1'.
        if country_code == 1 and len(national) == 11 and national.startswith("1"):
            national = national[1:]

    e164 = f"+{country_code}{national}"
    total = len(str(country_code)) + len(national)
    valid = 8 <= total <= 15 and bool(national)
    if country_code == 1:
        # NANP: 3-digit area code + 7-digit subscriber number, and neither
        # an area code nor an exchange may start with 0 or 1.
        valid = len(national) == 10 and national[0] not in "01" and national[3] not in "01"

    return ParsedNumber(
        raw=raw,
        e164=e164,
        country_code=country_code,
        national_number=national,
        valid=valid,
        country=CALLING_CODES.get(country_code),
    )


_TYPE_NAMES = {
    "FIXED_LINE": "landline",
    "MOBILE": "mobile",
    "FIXED_LINE_OR_MOBILE": "landline or mobile",
    "TOLL_FREE": "toll-free",
    "PREMIUM_RATE": "premium rate",
    "SHARED_COST": "shared cost",
    "VOIP": "voip",
    "PERSONAL_NUMBER": "personal number",
    "PAGER": "pager",
    "UAN": "universal access number",
    "VOICEMAIL": "voicemail",
}


def _line_type_name(number) -> str | None:  # pragma: no cover - needs library
    value = pn_number_type(number)
    for label, enum_value in vars(PhoneNumberType).items():
        if label.isupper() and enum_value == value:
            return _TYPE_NAMES.get(label)
    return None


def parse_number(raw: str, default_region: str = "US") -> ParsedNumber:
    """Normalize ``raw`` to E.164 and attach offline metadata.

    Raises :class:`InvalidNumberError` if the input is not phone-number shaped.
    A number that parses but is not a real, dialable number comes back with
    ``valid=False`` rather than raising.
    """
    if not HAVE_PHONENUMBERS:
        return _fallback_parse(raw, default_region)

    text = _normalize_idd(_strip_formatting(raw))
    try:
        number = phonenumbers.parse(text, (default_region or "US").upper())
    except phonenumbers.NumberParseException as exc:  # pragma: no cover - thin wrapper
        raise InvalidNumberError(str(exc)) from exc

    valid = phonenumbers.is_valid_number(number)
    e164 = phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)
    region_code = phonenumbers.region_code_for_number(number)

    return ParsedNumber(
        raw=raw,
        e164=e164,
        country_code=number.country_code,
        national_number=str(number.national_number),
        valid=valid,
        country=pn_geocoder.country_name_for_number(number, "en")
        or CALLING_CODES.get(number.country_code),
        region=pn_geocoder.description_for_number(number, "en") or region_code,
        carrier=pn_carrier.name_for_number(number, "en") or None,
        line_type=_line_type_name(number),
    )
