"""Exercise one-call Basic API workflows offline with the shared wire fixtures."""

import json
from pathlib import Path

import httpx
from zellwo import ApiError, Zellwo

CASES = Path(__file__).resolve().parents[1] / 'contract/cases'
sequence = iter(
    [
        'upsert_contact.inline',
        'upsert_product',
        'send_message',
        'record_conversation',
        'get_conversation.number',
        'update_conversation',
        'upsert_article',
        'list_conversations',
        'delete_product.feed',
        'send_message.invalid',
    ]
)


def mock_backend(request: httpx.Request) -> httpx.Response:
    """Reject unexpected methods and paths without any network access."""
    name = next(sequence)
    case = json.loads((CASES / f'{name}.json').read_text())
    assert (request.method, request.url.path) == (case['request']['method'], case['request']['path'])
    if name in ('upsert_contact.inline', 'record_conversation', 'update_conversation', 'upsert_article'):
        assert json.loads(request.content) == case['request']['body']
    response = case['responses'][0]
    return httpx.Response(response['status'], json=response['body'])


with Zellwo('acme', 'dummy', transport=httpx.MockTransport(mock_backend)) as client:
    client.contacts.upsert(
        external_id='shop-42',
        company={'external_id': 'shop', 'name': 'Shop'},
        crm_status='Customer',
        add_to_lists=['VIPs'],
        remove_from_lists=['Leads'],
    )
    client.products.upsert(sku='S/M & L', title='Blue shirt', price='49.90')
    # A live send can reach the customer. Save this key with the business action.
    sent = client.messages.send(
        contact={'external_id': 'shop-42'}, channel='email', subject='Order received', body='We received order 93.', idempotency_key='order:93:receipt'
    )
    if not sent['sent']:
        print(sent['reason'])
    record = client.conversations.record(
        contact={'external_id': 'shop-42'},
        external_reference='order:93',
        subject='Size',
        internal_note='Customer submitted a size check in My Orders.',
        message={'body': 'Size check'},
        idempotency_key='order:93:size',
    )
    assert record['message_id'] and record['note_id']
    thread = client.conversations.get(3363)
    client.conversations.update(conversation_id=thread['number'], priority=2, assignee=None)
    article = client.articles.upsert(
        external_id='article-1',
        title='Shipping',
        content='Courier delivery',
        category='delivery',
        language='en',
        published=True,
    )
    assert 'en' in article['available_languages']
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
