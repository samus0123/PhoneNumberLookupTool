"""A very small JSON-over-HTTPS helper built on the standard library."""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_TIMEOUT = 10.0
USER_AGENT = "phonelookup/1.0 (+https://github.com/samus0123/PhoneNumberLookupTool)"


class HttpError(RuntimeError):
    """An HTTP request failed, or returned something that was not JSON."""

    def __init__(self, message: str, status: int | None = None, payload: Any = None):
        super().__init__(message)
        self.status = status
        self.payload = payload


def get_json(
    url: str,
    params: dict[str, Any] | None = None,
    auth: tuple[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """GET ``url`` and decode the JSON body.

    Raises :class:`HttpError` for transport failures, non-2xx responses and
    bodies that are not valid JSON objects.
    """
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"

    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        request.add_header("Authorization", f"Basic {token}")

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        payload = None
        try:
            payload = json.loads(detail)
        except ValueError:
            pass
        message = _error_message(payload) or f"HTTP {exc.code} {exc.reason}"
        raise HttpError(message, status=exc.code, payload=payload) from exc
    except urllib.error.URLError as exc:
        raise HttpError(f"Network error: {exc.reason}") from exc
    except TimeoutError as exc:
        raise HttpError(f"Request timed out after {timeout:g}s") from exc

    try:
        decoded = json.loads(body)
    except ValueError as exc:
        raise HttpError("Response was not valid JSON") from exc
    if not isinstance(decoded, dict):
        raise HttpError("Response was not a JSON object")
    return decoded


def _error_message(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    for key in ("message", "error_message", "detail"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    error = payload.get("error")
    if isinstance(error, dict):
        return _error_message(error) or error.get("info")
    if isinstance(error, str):
        return error
    return None
