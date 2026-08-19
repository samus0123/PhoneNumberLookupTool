# Phone Number Lookup Tool

Type in a phone number, get back who the line is registered to, along with its
carrier, region and line type.

```
$ phonelookup
Phone number owner lookup. Press Ctrl-C or enter a blank line to quit.

Phone number (blank to quit): (415) 555-2671
Number:    +14155552671
Owner:     ACME PLUMBING LLC (business)
Source:    Twilio Lookup (carrier CNAM record) -- high confidence
Country:   United States
Region:    San Francisco, CA
Carrier:   Verizon Wireless
Line type: mobile
```

## What "owner" means here

There is no public database that maps a phone number to the person who holds
it. What carriers do publish is **CNAM** — the Caller ID Name the subscriber
registered with their carrier, the name that shows up on the handset of anyone
they call. That is what this tool resolves, and every answer is labeled with
the source it came from and how much to trust it.

So expect:

- **Business lines** to resolve well; the registered name is usually the
  company's.
- **Mobile and personal lines** to often resolve to a partial name, a stale
  name, the carrier's own name, or nothing at all. CNAM records are
  self-reported and frequently never updated.
- **Non-US numbers** to return no owner name. CNAM lookup is a North American
  service; for the rest of the world the tool returns carrier and region only.

If no owner-name provider is configured, the tool still works and returns
everything it can determine offline, and says so.

## Install

```bash
git clone https://github.com/samus0123/PhoneNumberLookupTool
cd PhoneNumberLookupTool
pip install -r requirements.txt      # or: pip install -e .
```

Python 3.10 or newer. The only dependency is
[`phonenumbers`](https://pypi.org/project/phonenumbers/) for offline parsing and
metadata; without it the tool falls back to a simpler built-in parser and keeps
working. Everything else runs on the standard library.

## Configure a provider

Owner names require an account with a lookup provider. Copy `.env.example` and
fill in what you have:

| Variable | Provider | Gives you |
| --- | --- | --- |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` | [Twilio Lookup v2](https://www.twilio.com/docs/lookup/v2-api) | **owner name (CNAM)**, live carrier, line type |
| `NUMVERIFY_API_KEY` | [NumVerify](https://numverify.com/) | carrier, region, line type |
| *(none)* | built-in offline data | country, region, allocated carrier, line type |

Both providers bill per request and neither is called until you configure it.

```bash
export TWILIO_ACCOUNT_SID=ACxxxxxxxx
export TWILIO_AUTH_TOKEN=xxxxxxxx
```

## Use it

**Interactive prompt** — run with no arguments and type numbers as you go:

```bash
phonelookup            # or: python -m phonelookup
```

**One-off lookups**, including several at once:

```bash
phonelookup "+1 415-555-2671"
phonelookup "(415) 555-2671" "+44 20 7183 8750" --verbose
```

**Piped input**, one number per line:

```bash
cut -d, -f2 contacts.csv | phonelookup --json > owners.json
```

**Web form** — a single page with the same input box, on localhost:

```bash
python -m phonelookup.web            # http://127.0.0.1:8000/
```

It also serves `GET /api/lookup?number=...` returning the same JSON as
`--json`. There is no authentication, so keep it bound to localhost.

### Options

| Flag | Effect |
| --- | --- |
| `--region CC` | Country used to read numbers typed without a country code (default `US`, or `PHONELOOKUP_DEFAULT_REGION`) |
| `--provider NAME` | Query only this provider; repeatable. One of `offline`, `twilio`, `numverify` |
| `--json` | Print the full result as JSON |
| `-v`, `--verbose` | Show which providers ran and any warnings |

The exit code is `0` when an owner was found, `1` when not, so shell scripts
can branch on it.

## Use as a library

```python
from phonelookup import lookup

result = lookup("+1 415-555-2671")
print(result.owner_name)     # "ACME PLUMBING LLC" or None
print(result.owner.source)   # where the name came from
print(result.carrier, result.region, result.line_type)
print(result.to_dict())      # JSON-ready
```

`lookup()` never raises on bad input; unreadable numbers come back with
`result.errors` populated and `owner` unset.

## Adding a provider

Subclass `Provider`, return a `ProviderResult`, and register it:

```python
# phonelookup/providers/mysource.py
class MyProvider(Provider):
    name = "mysource"
    returns_owner = True

    def unavailable_reason(self):
        return None if self.env("MYSOURCE_KEY") else "MYSOURCE_KEY is not set."

    def lookup(self, number):
        data = get_json("https://api.example.com/lookup", {"n": number.e164})
        return ProviderResult(
            provider=self.name,
            owner=OwnerRecord(data["name"], source="MySource", confidence="medium"),
        )
```

Add it to `REGISTRY` in `phonelookup/providers/__init__.py`. Providers must not
raise — report failures through `ProviderResult.error` so one dead provider
does not sink the lookup. Set `live = False` if you read static data rather
than the network; live providers win when carrier data disagrees.

## Tests

```bash
python -m unittest discover -s tests -t .
```

No network access needed — provider responses are mocked.

## Lawful use

Reverse phone lookup is regulated. Depending on where you are, using it to
identify a person can fall under the GDPR, the FCRA, or state anti-doxxing and
anti-stalking law, and provider terms of service add their own limits — Twilio's
CNAM data, for instance, may not be used for eligibility decisions covered by
the FCRA. Reasonable uses are things like screening an incoming call, verifying
a number you already hold, or fraud checks on your own customers. Do not use it
to locate, profile, or contact someone against their wishes.
