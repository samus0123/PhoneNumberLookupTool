"""Run a number through the provider pipeline and merge what comes back."""

from __future__ import annotations

import os

from .models import LookupResult, OwnerRecord
from .number import InvalidNumberError, parse_number
from .providers import build_providers


def default_region() -> str:
    return os.environ.get("PHONELOOKUP_DEFAULT_REGION", "US").strip().upper() or "US"


def lookup(
    raw_number: str,
    providers=None,
    region: str | None = None,
) -> LookupResult:
    """Find out who owns ``raw_number``.

    ``providers`` may be a list of provider names or ready-made provider
    objects; it defaults to the full pipeline. Invalid input comes back as a
    result carrying an error, not as an exception, so callers can render it.
    """
    result = LookupResult(input=raw_number)

    try:
        parsed = parse_number(raw_number, region or default_region())
    except InvalidNumberError as exc:
        result.errors.append(str(exc))
        return result

    result.e164 = parsed.e164
    result.valid = parsed.valid
    result.country = parsed.country
    result.country_code = parsed.country_code
    result.region = parsed.region
    result.carrier = parsed.carrier
    result.line_type = parsed.line_type

    if not parsed.valid:
        result.notes.append(
            f"{parsed.e164} is not a valid number in its country's numbering plan; "
            "any result below may be unreliable."
        )

    if providers is None or all(isinstance(p, str) for p in (providers or [])):
        provider_objects = build_providers(providers)
    else:
        provider_objects = list(providers)

    plan_carrier = parsed.carrier

    for provider in provider_objects:
        outcome = provider.lookup(parsed)
        result.providers_used.append(provider.name)

        if outcome.owner:
            result.candidates.append(outcome.owner)

        # A provider that queries the network sees the line as it is today, so
        # it overrides the numbering plan. The plan only allocates blocks, and
        # a ported number still sits in its original block.
        if getattr(provider, "live", False):
            result.carrier = outcome.carrier or result.carrier
            result.line_type = outcome.line_type or result.line_type
        else:
            result.carrier = result.carrier or outcome.carrier
            result.line_type = result.line_type or outcome.line_type
        result.region = result.region or outcome.region

        if outcome.error:
            result.errors.append(f"[{provider.name}] {outcome.error}")

    if plan_carrier and result.carrier and result.carrier != plan_carrier:
        result.notes.append(
            f"Carrier is {result.carrier}, but the number was allocated to "
            f"{plan_carrier} -- it has most likely been ported."
        )

    result.owner = _best_owner(result.candidates)

    if result.owner is None and not any(
        p.returns_owner and p.available for p in provider_objects
    ):
        result.notes.append(
            "No owner-name provider is configured, so only the number's carrier "
            "and region could be resolved. Set TWILIO_ACCOUNT_SID and "
            "TWILIO_AUTH_TOKEN to look up the registered caller-ID name."
        )
    return result


def _best_owner(candidates: list[OwnerRecord]) -> OwnerRecord | None:
    """Pick the highest-confidence name, keeping provider order as tiebreak."""
    if not candidates:
        return None
    return max(candidates, key=lambda owner: owner.rank())
