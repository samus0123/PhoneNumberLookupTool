"""Data structures shared by the parser, the providers and the CLI."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


# Confidence levels, ordered weakest to strongest. A name from a carrier's
# CNAM database is authoritative; a name guessed from anything else is not.
CONFIDENCE_ORDER = ("low", "medium", "high")


@dataclass
class OwnerRecord:
    """A claim about who owns a number, always tied to where it came from."""

    name: str
    source: str
    confidence: str = "medium"
    kind: str | None = None  # "consumer", "business", or None if unknown

    def rank(self) -> int:
        try:
            return CONFIDENCE_ORDER.index(self.confidence)
        except ValueError:
            return 0


@dataclass
class ProviderResult:
    """What a single provider was able to say about a number."""

    provider: str
    owner: OwnerRecord | None = None
    carrier: str | None = None
    line_type: str | None = None
    region: str | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass
class LookupResult:
    """The merged answer handed back to the caller."""

    input: str
    e164: str | None = None
    valid: bool = False
    country: str | None = None
    country_code: int | None = None
    region: str | None = None
    carrier: str | None = None
    line_type: str | None = None
    owner: OwnerRecord | None = None
    candidates: list[OwnerRecord] = field(default_factory=list)
    providers_used: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def owner_name(self) -> str | None:
        return self.owner.name if self.owner else None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
