<p align="center">
  <a href="https://www.zellwo.com/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset=".github/zellwo-dark.svg">
      <img src=".github/zellwo.svg" width="133" alt="Zellwo">
    </picture>
  </a>
</p>

<h1 align="center">Python SDK</h1>

<p align="center">Sync contacts, log events and manage conversations with the Zellwo Basic API.</p>
<p align="center">
  <a href="https://github.com/zellwo/zellwo-python/releases/tag/v0.1.0">v0.1.0</a> · Python 3.11+ · <a href="LICENSE">MIT</a>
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

Python 3.11 or later is required. Install [`zellwo`](https://pypi.org/project/zellwo/) from PyPI in a virtual environment.

```sh
python -m pip install zellwo
```

Run `python examples/quickstart.py` from the source checkout for an offline example with a mock HTTPX transport.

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

## Features

All 18 Basic API operations are available in v0.1.0. Use the [JavaScript widget](https://www.zellwo.com/docs/js/) for browser chat and tracking.

| Basic API methods |
| --- |
| **Find, create, update or delete a contact.**<br>`contacts.get` `contacts.upsert` `contacts.delete` |
| **Add a contact to a list or remove them.**<br>`contacts.add_to_list` `contacts.remove_from_list` |
| **Look up a company or sync its details.**<br>`companies.get` `companies.upsert` |
| **Read, sync or remove catalogue items.**<br>`products.get` `products.upsert` `products.delete` |
| **List conversations, read a thread or record a new conversation.**<br>`conversations.list` `conversations.get` `conversations.record` |
| **Reply to a thread or change its status.**<br>`conversations.reply` `conversations.set_status` |
| **Send an email or SMS.**<br>`messages.send` |
| **Log one event or a batch of up to 100.**<br>`events.log` `events.log_batch` |

## Working with the client

All resources return typed dictionaries or None for 204. Use `zellwo.api` for model annotations. Pass JSON fields as keywords, UUIDs as strings, and a list to `events.log_batch`. For SKU updates omit unchanged fields and use decimal strings. The client uses a 10-second HTTPX timeout and retries transient reads twice. Set `retries=0` to disable. Writes are never automatically repeated. Inspect `sent` and `reason` on messages. Use stable keys for deliberate replay of sends or conversation records. Never blindly retry a reply or event.

## License

[MIT](LICENSE) © Zellwo.

---

<p align="center"><strong>Zellwo SDKs on GitHub</strong></p>
<p align="center">
  <a href="https://github.com/zellwo/zellwo-python"><img alt="" src=".github/sdk/python.svg" width="20" height="20" align="absmiddle">&nbsp;Python</a>
  <a href="https://github.com/zellwo/zellwo-node"><img alt="" src=".github/sdk/typescript.svg" width="20" height="20" align="absmiddle">&nbsp;TypeScript</a>
  <a href="https://github.com/zellwo/zellwo-php"><img alt="" src=".github/sdk/php.svg" width="20" height="20" align="absmiddle">&nbsp;PHP</a>
  <a href="https://github.com/zellwo/zellwo-go"><img alt="" src=".github/sdk/go.svg" width="20" height="20" align="absmiddle">&nbsp;Go</a>
  <a href="https://github.com/zellwo/zellwo-dotnet"><img alt="" src=".github/sdk/csharp.svg" width="20" height="20" align="absmiddle">&nbsp;C#</a>
</p>
