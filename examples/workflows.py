"""Run catalogue sync, a keyed email, an internal note and error handling against fixtures in the checkout."""

import json
from pathlib import Path

import httpx
from zellwo import ApiError, Zellwo

CASES = Path(__file__).resolve().parents[1] / 'contract/cases'
sequence = iter(
    [
        'upsert_company',
        'upsert_product',
        'send_message',
        'record_conversation',
        'reply_to_conversation',
        'list_conversations',
        'delete_product.feed',
        'send_message.invalid',
    ]
)


def mock_backend(request: httpx.Request) -> httpx.Response:
    """Reject unexpected methods and paths without any network access."""
    case = json.loads((CASES / f'{next(sequence)}.json').read_text())
    assert (request.method, request.url.path) == (case['request']['method'], case['request']['path'])
    response = case['responses'][0]
    return httpx.Response(response['status'], json=response['body'])


with Zellwo('acme', 'dummy', transport=httpx.MockTransport(mock_backend)) as client:
    client.companies.upsert(external_id='shop', name='Shop', tags=[])
    client.products.upsert(sku='S/M & L', title='Blue shirt', price='49.90')
    # A live send can reach the customer. Save this key with the business action.
    sent = client.messages.send(
        contact={'external_id': 'shop-42'}, channel='email', subject='Order received', body='We received order 93.', idempotency_key='order:93:receipt'
    )
    if not sent['sent']:
        print(sent['reason'])
    record = client.conversations.record(contact={'external_id': 'shop-42'}, message={'body': 'Size check'}, idempotency_key='order:93:size')
    client.conversations.reply(record['conversation']['id'], content='Size check', internal=True)
    page = client.conversations.list(external_id='shop-42', limit=10, offset=0)
    print(page['count'])
    try:
        # A real successful delete permanently removes a product.
        client.products.delete(sku='feed-1')
    except ApiError as error:
        if error.status != 409:
            raise
        print('Update this product in its catalogue feed.')
    try:
        client.messages.send(contact={'email': 'oops'}, body='Hello')
    except ApiError as error:
        if error.status != 422:
            raise
        print(error.field)
