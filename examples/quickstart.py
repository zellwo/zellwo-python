"""Exercise a signup and purchase offline, using the public package."""

import json
import httpx
from zellwo import Zellwo


def mock_backend(request: httpx.Request) -> httpx.Response:
    """A synthetic workspace, with no external requests."""
    body = json.loads(request.content)
    if request.url.path == '/api/v1/contacts':
        assert body['email_verified'] is False
        return httpx.Response(201, json=body)
    assert request.url.path == '/api/v1/events' and body['external_id'] == 'shop-42'
    return httpx.Response(204)


with Zellwo('acme', 'dummy', transport=httpx.MockTransport(mock_backend)) as client:
    contact = client.contacts.upsert(external_id='shop-42', email='alex@example.com', email_verified=False)
    client.events.log(event='pageview', external_id=contact['external_id'])
    # Report a purchase only after the backend confirms payment.
    client.events.log(event='purchase', external_id=contact['external_id'], amount=49.95, currency='EUR', order_id='order-93')
