"""SaDealsClient.list_billing_plans must end even when the backend ignores ``page``."""

import asyncio

from api_clients.blazeup.admin.partner.sa_deals_client import SaDealsClient


class _Resp:
    def __init__(self, rows):
        self._rows = rows

    def json(self):
        return {"data": self._rows}


def _client(pages):
    client = SaDealsClient("https://example.invalid", token="t")
    calls = []

    async def fake_get(path, params=None, **_):
        calls.append(params["page"])
        return _Resp(pages(params["page"]))

    client.get = fake_get
    return client, calls


def test_a_backend_that_ignores_page_does_not_hang():
    same = [{"_id": f"p{i}"} for i in range(100)]
    client, calls = _client(lambda page: same)  # page 2 == page 1, forever
    rows = asyncio.run(client.list_billing_plans(status="published"))
    assert len(rows) == 100 and calls == [1, 2]


def test_real_paging_reads_every_page():
    data = [{"_id": f"p{i}"} for i in range(230)]
    client, calls = _client(lambda page: data[(page - 1) * 100 : page * 100])
    rows = asyncio.run(client.list_billing_plans())
    assert [r["_id"] for r in rows] == [r["_id"] for r in data] and calls == [1, 2, 3]
