import httpx
import pytest

from main import app
from repositories.ads import Items, Users

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    "verified,qty,expected", [(True, 0, False), (False, 0, True), (False, 2, False)]
)
async def test_lookup(db, verified, qty, expected):
    uid = await Users(db).create("Иван", "Иванов", verified)
    iid = await Items(db).create(uid, "Стол", "Дуб", 1, qty)
    ad = await Items(db).get(iid)
    assert ad.seller_id == uid and ad.is_verified_seller == verified
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        r = await client.post("/simple_predict", json={"item_id": iid})
        assert r.status_code == 200 and r.json() is expected


@pytest.mark.parametrize(
    "payload,status",
    [
        ({}, 400),
        ({"item_id": 0}, 400),
        ({"item_id": "1"}, 400),
        ({"item_id": 2**63}, 400),
        ({"item_id": 999}, 404),
    ],
)
async def test_missing(db, payload, status):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (
            await client.post("/simple_predict", json=payload)
        ).status_code == status
