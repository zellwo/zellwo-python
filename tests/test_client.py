"""Replay shared wire cases via public methods, including failures and retry boundaries."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from zellwo import ApiError, InvalidResponse, RequestTimeout, Zellwo

CONTRACT = Path(__file__).resolve().parents[1] / 'contract'


class ClientTests(unittest.TestCase):
    def test_wire_cases(self) -> None:
        names = json.loads((CONTRACT / 'operations.json').read_text())
        for path in sorted((CONTRACT / 'cases').glob('*.json')):
            with self.subTest(case=path.stem):
                fixture = json.loads(path.read_text())
                request = fixture['request']
                group, method = names[fixture.get('binding', fixture['operationId'])].split('.')
                params = fixture['pathParams']
                body = request.get('body')
                query = {key: int(value) if key in ('limit', 'offset') else value for key, value in request['query'].items()}
                args = {'events': body} if isinstance(body, list) else body or query
                with Zellwo('acme', 'test-token', transport=httpx.MockTransport(self.respond)) as client:
                    self.fixture = fixture
                    self.attempts = 0
                    call = getattr(getattr(client, group), method)
                    response = fixture['responses'][-1]
                    if response['status'] >= 400:
                        with self.assertRaises(ApiError) as caught:
                            call(**params, **args)
                        error = caught.exception
                        self.assertEqual(
                            (error.status, error.detail, error.field), (response['status'], response['body']['detail'], response['body'].get('field'))
                        )
                    else:
                        self.assertEqual(call(**params, **args), response.get('body'))
                    self.assertEqual(self.attempts, fixture['expect']['attempts'])

    def respond(self, request: httpx.Request) -> httpx.Response:
        """Check the serialized request before returning a synthetic response."""
        expected = self.fixture['request']
        self.assertEqual((request.method, request.url.host, request.url.path), (expected['method'], 'acme.zellwo.com', expected['path']))
        self.assertEqual(dict(request.url.params), expected['query'])
        self.assertEqual(request.headers['authorization'], 'Bearer test-token')
        self.assertEqual(json.loads(request.content) if request.content else None, expected.get('body'))
        response = self.fixture['responses'][self.attempts]
        self.attempts += 1
        return httpx.Response(response['status'], json=response.get('body'))

    def test_backoff_for_reads_only(self) -> None:
        replies = iter([httpx.Response(429, headers={'Retry-After': '1'}), httpx.Response(502), httpx.Response(200, json={'future_field': 1})])
        with patch('zellwo.transport.time.sleep') as sleep, Zellwo('acme', 'one', transport=httpx.MockTransport(lambda request: next(replies))) as client:
            self.assertEqual(client.contacts.get(external_id='42'), {'future_field': 1})
            self.assertEqual(sleep.call_count, 2)
            self.assertEqual(sleep.call_args_list[0].args, (1.0,))

    def test_timeout_after_a_send(self) -> None:
        calls = []

        def timeout(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            raise httpx.ReadTimeout('unknown outcome')

        with Zellwo('acme', 'one', transport=httpx.MockTransport(timeout)) as client:
            with self.assertRaises(RequestTimeout):
                client.messages.send(contact={'external_id': '42'}, body='hello', idempotency_key='order:42')
            self.assertEqual(len(calls), 1)

    def test_isolation_redirects_and_malformed_responses(self) -> None:
        requests = []
        replies = iter([httpx.Response(302, headers={'Location': 'https://other.example.com/'}), httpx.Response(200, text='oops')])

        def handle(request: httpx.Request) -> httpx.Response:
            requests.append((request.url.host, request.headers['authorization']))
            return next(replies)

        with (
            Zellwo('acme', 'one', transport=httpx.MockTransport(handle)) as first,
            Zellwo('https://shop.example.com/', 'two', transport=httpx.MockTransport(handle)) as second,
        ):
            with self.assertRaises(ApiError) as caught:
                first.contacts.get(external_id='42')
            self.assertEqual(caught.exception.status, 302)
            with self.assertRaises(InvalidResponse):
                second.contacts.get(external_id='42')
            self.assertEqual(requests, [('acme.zellwo.com', 'Bearer one'), ('shop.example.com', 'Bearer two')])

    def test_invalid_configuration_and_batches(self) -> None:
        for workspace in ('', 'http://example.com', 'https://a@b', 'https://a/b', 'https://a?b', 'https://a#b', 'a/b'):
            with self.subTest(workspace=workspace), self.assertRaises(ValueError):
                Zellwo(workspace, 'one')
        with Zellwo('acme', 'one', transport=httpx.MockTransport(lambda request: self.fail('unexpected request'))) as client:
            for events in ([], [{'event': 'pageview'}] * 101):
                with self.assertRaises(ValueError):
                    client.events.log_batch(events)
