"""Command line front end: type a phone number, get its owner."""

from __future__ import annotations

import argparse
import json
import sys

from .lookup import default_region, lookup
from .models import LookupResult
from .providers import DEFAULT_ORDER, REGISTRY

PROMPT = "Phone number (blank to quit): "


def format_result(result: LookupResult, verbose: bool = False) -> str:
    lines: list[str] = []

    if result.errors and not result.e164:
        lines.append(f"Could not read {result.input!r}:")
        lines.extend(f"  - {error}" for error in result.errors)
        return "\n".join(lines)

    lines.append(f"Number:    {result.e164}")

    if result.owner:
        owner = result.owner
        kind = f" ({owner.kind})" if owner.kind else ""
        lines.append(f"Owner:     {owner.name}{kind}")
        lines.append(f"Source:    {owner.source} -- {owner.confidence} confidence")
    else:
        lines.append("Owner:     not found")

    for label, value in (
        ("Country", result.country),
        ("Region", result.region),
        ("Carrier", result.carrier),
        ("Line type", result.line_type),
    ):
        if value:
            lines.append(f"{label + ':':10} {value}")

    if not result.valid:
        lines.append("Validity:  not a valid number in its numbering plan")

    others = [c for c in result.candidates if c is not result.owner]
    if others:
        lines.append("Other names reported:")
        lines.extend(f"  - {c.name} ({c.source}, {c.confidence})" for c in others)

    for note in result.notes:
        lines.append(f"Note:      {note}")

    if verbose:
        if result.providers_used:
            lines.append(f"Providers: {', '.join(result.providers_used)}")
        for error in result.errors:
            lines.append(f"Warning:   {error}")

    return "\n".join(lines)


def run_one(number: str, args) -> LookupResult:
    result = lookup(number, providers=args.providers, region=args.region)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_result(result, verbose=args.verbose))
    return result


def interactive(args) -> int:
    print("Phone number owner lookup. Press Ctrl-C or enter a blank line to quit.\n")
    while True:
        try:
            number = input(PROMPT).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not number:
            return 0
        run_one(number, args)
        print()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="phonelookup",
        description="Look up the registered owner of a phone number.",
        epilog=(
            "With no NUMBER argument the tool prompts for numbers interactively. "
            "Owner names come from carrier caller-ID (CNAM) records via a "
            "configured provider; see README.md for setup and lawful use."
        ),
    )
    parser.add_argument("number", nargs="*", help="phone number(s) to look up")
    parser.add_argument(
        "--region",
        default=None,
        metavar="CC",
        help=(
            "two-letter country used to read numbers typed without a country "
            f"code (default: {default_region()})"
        ),
    )
    parser.add_argument(
        "--provider",
        dest="providers",
        action="append",
        choices=sorted(REGISTRY),
        help=f"provider to query, repeatable (default: {', '.join(DEFAULT_ORDER)})",
    )
    parser.add_argument("--json", action="store_true", help="print raw JSON")
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="show provider status and warnings"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if not args.number:
        if not sys.stdin.isatty():
            # Support: echo "+14155552671" | phonelookup
            numbers = [line.strip() for line in sys.stdin if line.strip()]
            if not numbers:
                print("No phone number given.", file=sys.stderr)
                return 2
            args.number = numbers
        else:
            return interactive(args)

    exit_code = 0
    for index, number in enumerate(args.number):
        if index and not args.json:
            print()
        result = run_one(number, args)
        if result.owner is None:
            exit_code = 1
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
