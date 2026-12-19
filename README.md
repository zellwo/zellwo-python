# Zellwo for Python

Python 3.11 or later is required. Install the release in a virtual environment.

```sh
python -m pip install https://github.com/zellwo/zellwo-python/releases/download/v0.1.0/zellwo-0.1.0-py3-none-any.whl
```

Run `python examples/quickstart.py` from the source checkout for an offline example with a mock HTTPX transport.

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

All resources return typed dictionaries or None for 204. Use `zellwo.api` for model annotations. Pass JSON fields as keywords, UUIDs as strings, and a list to `events.log_batch`. For SKU updates omit unchanged fields and use decimal strings. The client uses a 10-second HTTPX timeout and retries transient reads twice. Set `retries=0` to disable. Writes are never automatically repeated. Inspect `sent` and `reason` on messages. Use stable keys for deliberate replay of sends or conversation records. Never blindly retry a reply or event.

See the [Basic API](https://www.zellwo.com/docs/api/) for field definitions and [developer hub](https://www.zellwo.com/docs/) for MCP and the widget.

See the [Basic API reference](https://www.zellwo.com/docs/api/) for authentication and field definitions. This SDK is available under the [MIT license](LICENSE).
