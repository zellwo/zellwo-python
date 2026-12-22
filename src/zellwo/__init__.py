"""Server-side client for the Zellwo Basic API."""

from typing import Any, Self

import httpx

from .api import Articles, Audiences, Campaigns, Companies, Contacts, Conversations, Events, Messages, Products, Tasks
from .transport import ApiError, Connection, InvalidResponse, RequestTimeout, TransportError, ZellwoError, require_api_path

__all__ = ['Zellwo', 'ApiError', 'InvalidResponse', 'RequestTimeout', 'TransportError', 'ZellwoError']


class Zellwo:
    """Connect to one workspace using an integration token. Retries apply to GET only."""

    def __init__(self, workspace: str, token: str, *, timeout: float = 10, retries: int = 2, transport: httpx.BaseTransport | None = None) -> None:
        self.connection = Connection(workspace, token, timeout, retries, transport)
        self.contacts = Contacts(self.connection)
        self.audiences = Audiences(self.connection)
        self.articles = Articles(self.connection)
        self.tasks = Tasks(self.connection)
        self.campaigns = Campaigns(self.connection)
        self.companies = Companies(self.connection)
        self.products = Products(self.connection)
        self.events = Events(self.connection)
        self.messages = Messages(self.connection)
        self.conversations = Conversations(self.connection)

    def request(
        self, method: str, path: str, *, query: dict[str, Any] | None = None, body: Any = None, timeout: float | None = None, retries: int | None = None
    ) -> Any:
        """Call any API path the token may use and return its decoded JSON, or None for an empty answer.

        Paths and answers are not covered by SDK versioning. `timeout` and `retries` replace the client's for this call.
        """
        return self.connection.request(method, require_api_path(path), None, query=query, body=body, timeout=timeout, retries=retries)

    def close(self) -> None:
        """Release pooled connections."""
        self.connection.http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
