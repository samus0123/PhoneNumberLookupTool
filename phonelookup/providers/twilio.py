"""Twilio Lookup v2 -- the provider that can actually name an owner.

The ``caller_name`` field is a CNAM (Caller ID Name) lookup: the name the
line's subscriber registered with their carrier. It is available for US
numbers, is a billed request, and is the closest thing to an authoritative
"who owns this number" answer that a telecom API exposes.
"""

from __future__ import annotations

import urllib.parse

from ..httpclient import HttpError, get_json
from ..models import OwnerRecord, ProviderResult
from ..number import ParsedNumber
from .base import Provider

ENDPOINT = "https://lookups.twilio.com/v2/PhoneNumbers"

_CALLER_TYPES = {"BUSINESS": "business", "CONSUMER": "consumer"}


class TwilioProvider(Provider):
    name = "twilio"
    returns_owner = True

    def __init__(self, account_sid: str | None = None, auth_token: str | None = None):
        self.account_sid = account_sid or self.env("TWILIO_ACCOUNT_SID")
        self.auth_token = auth_token or self.env("TWILIO_AUTH_TOKEN")

    def unavailable_reason(self) -> str | None:
        if not self.account_sid or not self.auth_token:
            return (
                "Twilio is not configured -- set TWILIO_ACCOUNT_SID and "
                "TWILIO_AUTH_TOKEN to resolve owner names."
            )
        return None

    def lookup(self, number: ParsedNumber) -> ProviderResult:
        reason = self.unavailable_reason()
        if reason:
            return ProviderResult(provider=self.name, error=reason)

        url = f"{ENDPOINT}/{urllib.parse.quote(number.e164)}"
        try:
            payload = get_json(
                url,
                params={"Fields": "caller_name,line_type_intelligence"},
                auth=(self.account_sid, self.auth_token),
            )
        except HttpError as exc:
            return ProviderResult(provider=self.name, error=f"Twilio lookup failed: {exc}")

        return self._parse(payload)

    def _parse(self, payload: dict) -> ProviderResult:
        result = ProviderResult(provider=self.name)

        caller_name = payload.get("caller_name") or {}
        if isinstance(caller_name, dict):
            error_code = caller_name.get("error_code")
            name = (caller_name.get("caller_name") or "").strip()
            if name:
                result.owner = OwnerRecord(
                    name=name,
                    source="Twilio Lookup (carrier CNAM record)",
                    confidence="high",
                    kind=_CALLER_TYPES.get(
                        str(caller_name.get("caller_type") or "").upper()
                    ),
                )
            elif error_code:
                result.error = f"Twilio returned no caller name (error {error_code})."

        line_type = payload.get("line_type_intelligence") or {}
        if isinstance(line_type, dict):
            result.carrier = (line_type.get("carrier_name") or "").strip() or None
            result.line_type = (line_type.get("type") or "").strip() or None

        country = payload.get("country_code")
        if isinstance(country, str) and country:
            result.region = country

        if payload.get("valid") is False:
            result.error = "Twilio reports this number is not valid."
        return result
