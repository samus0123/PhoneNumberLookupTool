"""NumVerify (apilayer) -- carrier, region and line type. No owner name.

Included because it is a cheap way to enrich a number when Twilio is not set
up, and because knowing the carrier tells you where to send a lawful request
for subscriber details.
"""

from __future__ import annotations

from ..httpclient import HttpError, get_json
from ..models import ProviderResult
from ..number import ParsedNumber
from .base import Provider

ENDPOINT = "https://apilayer.net/api/validate"


class NumVerifyProvider(Provider):
    name = "numverify"
    returns_owner = False

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or self.env("NUMVERIFY_API_KEY")

    def unavailable_reason(self) -> str | None:
        if not self.api_key:
            return "NumVerify is not configured -- set NUMVERIFY_API_KEY."
        return None

    def lookup(self, number: ParsedNumber) -> ProviderResult:
        reason = self.unavailable_reason()
        if reason:
            return ProviderResult(provider=self.name, error=reason)

        try:
            payload = get_json(
                ENDPOINT,
                params={"access_key": self.api_key, "number": number.e164},
            )
        except HttpError as exc:
            return ProviderResult(provider=self.name, error=f"NumVerify lookup failed: {exc}")

        if payload.get("success") is False:
            info = (payload.get("error") or {}).get("info", "unknown error")
            return ProviderResult(provider=self.name, error=f"NumVerify error: {info}")

        location = (payload.get("location") or "").strip()
        country = (payload.get("country_name") or "").strip()
        region = ", ".join(part for part in (location, country) if part) or None

        return ProviderResult(
            provider=self.name,
            carrier=(payload.get("carrier") or "").strip() or None,
            line_type=(payload.get("line_type") or "").strip() or None,
            region=region,
        )
