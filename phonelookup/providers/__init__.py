"""Provider registry. Ordered strongest source of owner data first."""

from __future__ import annotations

from .base import Provider
from .numverify import NumVerifyProvider
from .offline import OfflineProvider
from .twilio import TwilioProvider

REGISTRY: dict[str, type] = {
    "twilio": TwilioProvider,
    "numverify": NumVerifyProvider,
    "offline": OfflineProvider,
}

DEFAULT_ORDER = ("offline", "twilio", "numverify")


def build_providers(names=None):
    """Instantiate providers by name, defaulting to the full pipeline."""
    selected = list(names) if names else list(DEFAULT_ORDER)
    providers = []
    for name in selected:
        key = name.strip().lower()
        if key not in REGISTRY:
            known = ", ".join(sorted(REGISTRY))
            raise KeyError(f"Unknown provider {name!r}. Known providers: {known}.")
        providers.append(REGISTRY[key]())
    return providers


__all__ = [
    "Provider",
    "TwilioProvider",
    "NumVerifyProvider",
    "OfflineProvider",
    "REGISTRY",
    "DEFAULT_ORDER",
    "build_providers",
]
