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

    def test_request_accepts_any_success_and_any_json(self) -> None:
        requests = []

        def handle(request: httpx.Request) -> httpx.Response:
            requests.append((request.method, str(request.url), request.headers['authorization'], request.content, request.extensions['timeout']['read']))
            return next(replies)

        with Zellwo('acme', 'one', transport=httpx.MockTransport(handle)) as client:
            for reply, expected in (
                (httpx.Response(200, json={'id': 1}), {'id': 1}),
                (httpx.Response(202, json=[{'id': 1}]), [{'id': 1}]),
                (httpx.Response(204), None),
                (httpx.Response(200), None),
            ):
                with self.subTest(status=reply.status_code, expected=expected):
                    replies = iter([reply])
                    self.assertEqual(
                        client.request('GET', '/api/v1/contacts', query={'q': 'a+b', 'tag': ['x', None, 'y'], 'open': True, 'skip': None}, timeout=45), expected
                    )
                    self.assertEqual(requests.pop(), ('GET', 'https://acme.zellwo.com/api/v1/contacts?q=a%2Bb&tag=x&tag=y&open=true', 'Bearer one', b'', 45))
            replies = iter([httpx.Response(200, text='oops')])
            with self.assertRaises(InvalidResponse):
                client.request('GET', '/api/v1/contacts')

    def test_request_sends_a_write_once_and_keeps_the_refusal(self) -> None:
        for method, status, retries, attempts in (('POST', 503, None, 1), ('GET', 503, None, 3), ('GET', 503, 0, 1), ('POST', 409, None, 1)):
            with self.subTest(method=method, status=status, retries=retries), patch('zellwo.transport.time.sleep'):
                sent = []
                reply = lambda request: sent.append(request.content) or httpx.Response(status, json={'detail': 'Refused', 'field': 'email'})  # noqa: B023, E731
                with Zellwo('acme', 'one', transport=httpx.MockTransport(reply)) as client, self.assertRaises(ApiError) as caught:
                    client.request(method, '/api/v1/contacts', body={'id': 1}, retries=retries)
                self.assertEqual((caught.exception.status, caught.exception.detail, caught.exception.field), (status, 'Refused', 'email'))
                self.assertEqual(sent, [b'{"id":1}'] * attempts)

    def test_request_refuses_a_path_outside_the_workspace_api(self) -> None:
        with Zellwo('acme', 'one', transport=httpx.MockTransport(lambda request: self.fail('unexpected request'))) as client:
            for path in (
                'https://other.example.com/api/x',
                '//other.example.com/api/x',
                '/other',
                '/api',
                '/api/../admin',
                '/api/v1/..',
                '/api/%2e%2E/admin',
                '/api/v1/.%2e%2fadmin',
                '/api/x%5c..%5cadmin',
                '/api/x\\..\\admin',
                '/api/x?a=1',
                '/api/x#a',
                '/api/x y',
                '/api/x%2',
                '/api/x\n',
            ):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    client.request('GET', path)

    def test_invalid_configuration_and_batches(self) -> None:
        for workspace in ('', 'http://example.com', 'https://a@b', 'https://a/b', 'https://a?b', 'https://a#b', 'a/b'):
            with self.subTest(workspace=workspace), self.assertRaises(ValueError):
                Zellwo(workspace, 'one')
        with Zellwo('acme', 'one', transport=httpx.MockTransport(lambda request: self.fail('unexpected request'))) as client:
            for events in ([], [{'event': 'pageview'}] * 101):
                with self.assertRaises(ValueError):
                    client.events.log_batch(events)
