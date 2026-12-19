import pytest
from fastapi.testclient import TestClient

from main import app
from services import moderation as service

client = TestClient(app, raise_server_exceptions=False)
DATA = {
    "seller_id": 1,
    "is_verified_seller": False,
    "item_id": 2,
    "name": "Стол",
    "description": "Дуб",
    "category": 1,
    "images_qty": 0,
}


@pytest.mark.parametrize(
    "verified,images,expected",
    [(False, 0, True), (False, 1, False), (True, 0, False), (True, 2, False)],
)
def test_predict(verified, images, expected):
    r = client.post(
        "/predict", json=dict(DATA, is_verified_seller=verified, images_qty=images)
    )
    assert r.status_code == 200 and r.json() is expected


@pytest.mark.parametrize("field", DATA)
def test_missing(field):
    payload = DATA.copy()
    del payload[field]
    assert client.post("/predict", json=payload).status_code == 400


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", " "),
        ("images_qty", -1),
        ("category", "1"),
        ("item_id", True),
        ("description", 42),
        ("seller_id", 0),
        ("is_verified_seller", 1),
    ],
)
def test_invalid(field, value):
    assert client.post("/predict", json={**DATA, field: value}).status_code == 400


def test_failure(monkeypatch):
    def broken(*args):
        raise RuntimeError("private")

    monkeypatch.setattr(service, "predict", broken)
    r = client.post("/predict", json=DATA)
    assert r.status_code == 500 and "private" not in r.text
