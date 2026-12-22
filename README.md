<p align="center">
  <a href="https://www.zellwo.com/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset=".github/zellwo-dark.svg">
      <img src=".github/zellwo.svg" width="133" alt="Zellwo">
    </picture>
  </a>
</p>

<h1 align="center">Python SDK</h1>

<p align="center">Manage contacts, conversations, articles and newsletters with the Zellwo Basic API.</p>
<p align="center">
  <a href="https://github.com/zellwo/zellwo-python/releases/tag/v0.3.0">v0.3.0</a> · Python 3.11+ · <a href="LICENSE">MIT</a>
</p>
<p align="center">
  <a href="https://www.zellwo.com/docs/sdk/">SDK guide</a> ·
  <a href="https://www.zellwo.com/docs/api/">API reference</a> ·
  <a href="examples/">Examples</a> ·
  <a href="https://github.com/zellwo/zellwo-python/releases">Changelog</a>
</p>

## What is Zellwo?

**TL;DR:** Zellwo runs support, sales and marketing for online shops in one place, on one customer profile.

- **Support:** an AI agent answers on chat, email and SMS from your catalogue, orders and help articles, and hands over to your team when it should.
- **Marketing:** segments, campaigns and newsletters to the right contacts, with ad audiences kept in sync.
- **CRM and analytics:** every conversation, order and visit lands on one contact, with traffic, conversions and revenue on top.
- **Connected:** shop apps, this SDK for your own backend, and MCP for assistants such as Claude and ChatGPT.

[See Zellwo](https://www.zellwo.com/)

## Installation

SDK 0.3.0 supports Zellwo Basic API 1.3.0 with 40 methods across 10 resources. Use a single request to save a signup, record a support form with a private note, publish an article or schedule a newsletter.

The typed methods call the Basic API. Each method sends one workspace request. Zellwo applies the same permissions, consent and delivery rules as the workspace UI. For a call without a typed method see [Any other API path](#any-other-api-path).

Python 3.11 or later is required. Install [`zellwo`](https://pypi.org/project/zellwo/) from PyPI in a virtual environment.

```sh
python -m pip install zellwo
```

From the source checkout, run `python examples/quickstart.py` and `python examples/workflows.py` offline using the included HTTPX mocks.

## Quickstart

For a real integration configure the workspace slug and a server-only integration token from Settings › API & MCP.

```python
import os
from zellwo import ApiError, Zellwo

with Zellwo(os.environ['ZELLWO_WORKSPACE'], os.environ['ZELLWO_TOKEN']) as client:
    try:
        # Writes a contact. Only mark an address verified when your backend has proved it.
        contact = client.contacts.upsert(external_id='shop-42', email='alex@example.com', email_verified=False)
        page = client.conversations.list(external_id='shop-42', limit=20, offset=0)
    except ApiError as error:
        print(error.status, error.field)
        raise
```

## One-call workflows

Each call below uses an initialized client. Recording a form submission can trigger the workspace's usual replies to the customer. The internal note stays private.

```python
record = client.conversations.record(
    contact={'external_id': 'shop-42'},
    external_reference='order:93',
    subject='Size',
    internal_note='Customer submitted a size check in My Orders.',
    message={'body': 'Size check'},
    idempotency_key='order:93:size',
)
```

Save one language at a time. To add a translation, send the same external ID with a different language and the translated title and content. Publishing makes all saved languages public.

```python
article = client.articles.upsert(
    external_id='article-1',
    title='Shipping',
    content='Courier delivery',
    category='delivery',
    language='en',
    published=True,
)
```

## Features

| Resource | Methods |
| --- | --- |
| `contacts` | `get`, `search`, `upsert`, `delete`, `add_to_list`, `remove_from_list` |
| `companies` | `get`, `search`, `upsert`, `delete` |
| `conversations` | `list`, `get`, `record`, `update`, `reply`, `set_status` |
| `messages` | `send` |
| `products` | `get`, `search`, `upsert`, `delete` |
| `events` | `list`, `log`, `log_batch` |
| `tasks` | `get`, `list`, `upsert`, `delete` |
| `articles` | `get`, `search`, `upsert`, `delete` |
| `campaigns` | `get`, `list`, `upsert`, `send` |
| `audiences` | `get`, `list`, `upsert`, `delete` |

Default integration tokens lack Tasks, Marketing and Knowledge access. Use a token with the required area grants. Named list changes require Marketing edit. `campaigns.upsert` saves a draft or pauses a newsletter with `paused=True`. Use `campaigns.send` with its name to send now or supply `send_at` to schedule. Check campaign status by name after a timeout. Never retry a launch automatically.

Use the conversation number without a prefix or the conversation UUID.

```python
with Zellwo(os.environ['ZELLWO_WORKSPACE'], os.environ['ZELLWO_TOKEN']) as client:
    client.messages.send(conversation_id=3363, body='Address checked with the warehouse.', internal=True)
```

All resources return typed dictionaries or None for 204. Use `zellwo.api` for model annotations. Pass JSON fields as keywords, UUIDs as strings, and a list to `events.log_batch`. For SKU updates omit unchanged fields and use decimal strings. The client uses a 10-second HTTPX timeout and retries transient reads twice. Set `retries=0` to disable. Writes are never automatically repeated. Inspect `sent` and `reason` on messages. Use stable keys for contact sends and conversation records. Check the thread before repeating an uncertain reply or note. Avoid replaying an uncertain event.

## Any other API path

`client.request` calls any API path the token may use, over the same connection, token and error types as the typed methods.

```python
page = client.request('GET', '/api/v1/contacts', query={'q': 'alex', 'limit': 20}, timeout=30)
```

Paths and answers called this way are not covered by SDK versioning. See the [API reference](https://www.zellwo.com/docs/api/). The path starts with `/api/` and carries no host, query, fragment or `..` segment. Percent-encode its values. The answer is the decoded JSON of any type, or None when it is empty. `timeout` and `retries` replace the client's for this call. Only GET is ever retried.

See the [Basic API reference](https://www.zellwo.com/docs/api/) for authentication and field definitions. This SDK is available under the [MIT license](LICENSE).

---

<p align="center"><strong>Zellwo SDKs on GitHub</strong></p>
<p align="center">
  <a href="https://github.com/zellwo/zellwo-python"><img alt="" src=".github/sdk/python.svg" width="20" height="20" align="absmiddle">&nbsp;Python</a>
  <a href="https://github.com/zellwo/zellwo-node"><img alt="" src=".github/sdk/typescript.svg" width="20" height="20" align="absmiddle">&nbsp;TypeScript</a>
  <a href="https://github.com/zellwo/zellwo-php"><img alt="" src=".github/sdk/php.svg" width="20" height="20" align="absmiddle">&nbsp;PHP</a>
  <a href="https://github.com/zellwo/zellwo-go"><img alt="" src=".github/sdk/go.svg" width="20" height="20" align="absmiddle">&nbsp;Go</a>
  <a href="https://github.com/zellwo/zellwo-dotnet"><img alt="" src=".github/sdk/csharp.svg" width="20" height="20" align="absmiddle">&nbsp;C#</a>
</p>
