"""One backend connection pool per workspace."""

import math
import random
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

RETRY_STATUSES = {429, 500, 502, 503, 504}
SLUG = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', re.I | re.ASCII)


class ZellwoError(Exception):
    """Base for request failures. Configuration errors raise ValueError."""


class TransportError(ZellwoError):
    """No usable response. A write may already have reached the server."""


class RequestTimeout(TransportError):
    """The configured network timeout expired."""


class InvalidResponse(ZellwoError):
    """An unexpected status or malformed success body."""


class ApiError(ZellwoError):
    """An HTTP refusal. Detail and field can contain customer data."""

    def __init__(self, status: int, detail: str, field: str | None = None) -> None:
        super().__init__(f'Zellwo returned HTTP {status}')
        self.status = status
        self.detail = detail
        self.field = field


def workspace_origin(workspace: str) -> str:
    """Accept an ASCII workspace slug or a complete trusted HTTPS origin."""
    if SLUG.fullmatch(workspace):
        return f'https://{workspace}.zellwo.com'
    parsed = urlsplit(workspace)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None or parsed.path not in ('', '/'):
        raise ValueError('Expected a workspace slug or HTTPS origin')
    if not all(SLUG.fullmatch(label) for label in parsed.hostname.split('.')) or parsed.port == 0:
        raise ValueError('Invalid workspace host')
    if any(char in workspace for char in '?#') or not workspace.isascii() or not workspace.isprintable() or ' ' in workspace:
        raise ValueError('Invalid workspace origin')
    return workspace.rstrip('/')


def retry_delay(header: str | None, attempt: int) -> float:
    """Wait for the server hint, falling back to jitter when unavailable."""
    if header:
        try:
            if header.isascii() and header.isdigit():
                return float(header)
            return max(0.0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            pass
    return random.uniform(0.1, 0.25) * 2 ** min(attempt, 5)


def decode(response: httpx.Response, statuses: tuple[int, ...]) -> Any:
    """Decode only expected response types and keep HTTP errors useful without leaking HTML."""
    if response.status_code == 204 and 204 in statuses:
        return None
    try:
        body = response.json()
    except (ValueError, UnicodeError):
        body = None
    if not response.is_success:
        error = body if isinstance(body, dict) else {}
        detail, field = error.get('detail'), error.get('field')
        raise ApiError(response.status_code, detail if isinstance(detail, str) else 'Unexpected HTTP response', field if isinstance(field, str) else None)
    if response.status_code not in statuses or not isinstance(body, dict):
        raise InvalidResponse(f'Unexpected response for HTTP {response.status_code}')
    return body


class Connection:
    """Send JSON with bounded retries on reads only."""

    def __init__(self, workspace: str, token: str, timeout: float, retries: int, transport: httpx.BaseTransport | None) -> None:
        if not token or not token.isascii() or not token.isprintable() or any(char.isspace() for char in token):
            raise ValueError('Expected a non-empty bearer token')
        if not math.isfinite(timeout) or timeout <= 0 or not isinstance(retries, int) or not 0 <= retries <= 2:
            raise ValueError('Expected a positive timeout and retry count from zero to two')
        self.retries = retries
        self.timeout = timeout
        self.http = httpx.Client(
            base_url=workspace_origin(workspace),
            headers={'Authorization': f'Bearer {token}', 'User-Agent': 'zellwo-python/0.2.0', 'Accept': 'application/json'},
            follow_redirects=False,
            timeout=timeout,
            transport=transport,
        )

    def request(self, method: str, path: str, statuses: tuple[int, ...], *, query: dict[str, Any] | None = None, body: Any = None) -> Any:
        """Never automatically replay a write, including a keyed send."""
        attempts = self.retries if method == 'GET' else 0
        params = {name: value for name, value in (query or {}).items() if value is not None}
        for attempt in range(attempts + 1):
            try:
                response = self.http.request(method, path, params=params, json=body)
            except httpx.TransportError as error:
                if attempt == attempts or not isinstance(error, (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)):
                    kind = RequestTimeout if isinstance(error, httpx.TimeoutException) else TransportError
                    raise kind('Zellwo request failed') from None
                delay = retry_delay(None, attempt)
            else:
                if response.status_code not in RETRY_STATUSES or attempt == attempts:
                    return decode(response, statuses)
                delay = retry_delay(response.headers.get('Retry-After'), attempt)
                if delay > self.timeout:
                    return decode(response, statuses)
            time.sleep(delay)
        raise AssertionError('No request attempts')


class Resource:
    """A group of operations on a single workspace."""

    def __init__(self, connection: Connection) -> None:
        self.connection = connection
