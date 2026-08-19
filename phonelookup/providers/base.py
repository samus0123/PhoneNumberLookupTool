"""The provider interface every lookup backend implements."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod

from ..models import ProviderResult
from ..number import ParsedNumber


class Provider(ABC):
    """A source of information about a phone number.

    Providers are asked in order and each returns whatever it knows. A
    provider that is not configured reports so through :meth:`unavailable_reason`
    instead of raising, so the tool still works with none of them set up.
    """

    name: str = "provider"
    returns_owner: bool = False
    # True when the provider queries the live network rather than reading
    # static numbering-plan data. Live answers win when the two disagree.
    live: bool = True

    def unavailable_reason(self) -> str | None:
        """Return why this provider cannot run, or ``None`` if it can."""
        return None

    @property
    def available(self) -> bool:
        return self.unavailable_reason() is None

    @abstractmethod
    def lookup(self, number: ParsedNumber) -> ProviderResult:
        """Look ``number`` up. Implementations should not raise."""

    @staticmethod
    def env(key: str) -> str | None:
        value = os.environ.get(key, "").strip()
        return value or None
