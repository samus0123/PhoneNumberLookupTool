"""Metadata that comes from the local numbering-plan database, no network."""

from __future__ import annotations

from ..models import ProviderResult
from ..number import ParsedNumber


class OfflineProvider:
    """Reports what the parser already worked out from the number itself.

    This never yields an owner name -- a numbering plan says which carrier a
    block of numbers was allocated to, not who holds the line.
    """

    name = "offline"
    returns_owner = False
    live = False

    def unavailable_reason(self) -> str | None:
        return None

    @property
    def available(self) -> bool:
        return True

    def lookup(self, number: ParsedNumber) -> ProviderResult:
        return ProviderResult(
            provider=self.name,
            carrier=number.carrier,
            line_type=number.line_type,
            region=number.region,
        )
