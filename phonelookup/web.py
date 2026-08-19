"""A single-page web front end for the lookup, on the standard library only.

Run it with ``python -m phonelookup.web`` and open the printed URL. It binds
to localhost by default: the form has no authentication, so do not expose it
to a network you do not control.
"""

from __future__ import annotations

import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .lookup import lookup
from .models import LookupResult

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phone Number Owner Lookup</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
         margin: 0; padding: 2.5rem 1.25rem; display: flex; justify-content: center; }}
  main {{ width: 100%; max-width: 34rem; }}
  h1 {{ font-size: 1.4rem; margin: 0 0 1.5rem; }}
  form {{ display: flex; gap: .5rem; flex-wrap: wrap; }}
  input[type=tel] {{ flex: 1 1 16rem; padding: .6rem .75rem; font-size: 1rem;
                     border: 1px solid #8888; border-radius: .4rem;
                     background: transparent; color: inherit; }}
  button {{ padding: .6rem 1.1rem; font-size: 1rem; border: 0; border-radius: .4rem;
            background: #2f6feb; color: #fff; cursor: pointer; }}
  .card {{ margin-top: 1.5rem; border: 1px solid #8884; border-radius: .5rem;
           padding: 1rem 1.25rem; }}
  .owner {{ font-size: 1.25rem; font-weight: 600; margin: 0 0 .25rem; }}
  .muted {{ opacity: .7; font-size: .875rem; }}
  dl {{ display: grid; grid-template-columns: auto 1fr; gap: .3rem .9rem; margin: 1rem 0 0; }}
  dt {{ opacity: .7; }}
  dd {{ margin: 0; }}
  .note {{ margin-top: 1rem; font-size: .875rem; opacity: .8; }}
  .error {{ color: #c33; }}
  footer {{ margin-top: 2rem; font-size: .8rem; opacity: .65; }}
</style>
</head>
<body>
<main>
  <h1>Phone number owner lookup</h1>
  <form method="get" action="/">
    <input type="tel" name="number" value="{number}" placeholder="+1 415 555 2671"
           autofocus required aria-label="Phone number">
    <button type="submit">Look up</button>
  </form>
  {result}
  <footer>
    Owner names come from carrier caller-ID (CNAM) records. Use only for
    purposes you are permitted to -- identifying a caller, fraud checks,
    verifying your own contacts.
  </footer>
</main>
</body>
</html>
"""


def render_result(result: LookupResult) -> str:
    esc = html.escape

    if result.errors and not result.e164:
        problems = "".join(f"<li>{esc(e)}</li>" for e in result.errors)
        return f'<div class="card error"><strong>Could not read that number.</strong><ul>{problems}</ul></div>'

    if result.owner:
        kind = f" &middot; {esc(result.owner.kind)}" if result.owner.kind else ""
        head = (
            f'<p class="owner">{esc(result.owner.name)}</p>'
            f'<p class="muted">{esc(result.owner.source)} &middot; '
            f"{esc(result.owner.confidence)} confidence{kind}</p>"
        )
    else:
        head = (
            '<p class="owner">Owner not found</p>'
            '<p class="muted">No provider returned a name for this number.</p>'
        )

    rows = "".join(
        f"<dt>{label}</dt><dd>{esc(str(value))}</dd>"
        for label, value in (
            ("Number", result.e164),
            ("Country", result.country),
            ("Region", result.region),
            ("Carrier", result.carrier),
            ("Line type", result.line_type),
        )
        if value
    )
    if not result.valid:
        rows += "<dt>Validity</dt><dd>not valid in its numbering plan</dd>"

    notes = "".join(f'<p class="note">{esc(note)}</p>' for note in result.notes)
    return f'<div class="card">{head}<dl>{rows}</dl>{notes}</div>'


class LookupHandler(BaseHTTPRequestHandler):
    server_version = "phonelookup"

    def do_GET(self) -> None:  # noqa: N802 - name fixed by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        number = (query.get("number") or [""])[0].strip()

        if parsed.path == "/api/lookup":
            if not number:
                self._send_json({"error": "Missing 'number' query parameter."}, 400)
            else:
                self._send_json(lookup(number).to_dict())
            return

        if parsed.path not in ("/", "/index.html"):
            self.send_error(404, "Not found")
            return

        result_html = render_result(lookup(number)) if number else ""
        body = PAGE.format(number=html.escape(number, quote=True), result=result_html)
        self._send(body.encode("utf-8"), "text/html; charset=utf-8")

    def _send_json(self, payload: dict, status: int = 200) -> None:
        self._send(json.dumps(payload, indent=2).encode("utf-8"),
                   "application/json; charset=utf-8", status)

    def _send(self, body: bytes, content_type: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:  # keep the console quiet
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="phonelookup.web", description="Serve the phone lookup form."
    )
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port (default: 8000)")
    args = parser.parse_args(argv)

    server = ThreadingHTTPServer((args.host, args.port), LookupHandler)
    print(f"Serving on http://{args.host}:{args.port}/  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
