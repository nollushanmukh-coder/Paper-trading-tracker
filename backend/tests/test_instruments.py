"""Instrument API tests using the client fixture from conftest.py."""

import pytest


URL = "/api/instruments/"


def fno_payload(contract_type, name):
    """Return a fresh dictionary so each test can change its own inputs."""
    return {
        "category": "FNO",
        "name": name,
        "underlying": "NIFTY",
        "contract_type": contract_type,
        "expiry_date": "2030-12-26",
        "lot_size": 50,
    }


def create_stock(client):
    response = client.post(URL, json={"category": "STOCK", "name": "RELIANCE"})
    assert response.status_code == 201, response.text
    return response.json()


def check_instruments(client, expected):
    response = client.get(URL)
    assert response.status_code == 200, response.text
    assert response.json() == expected


# List and create


def test_list_empty_instruments(client):
    check_instruments(client, [])


def test_create_stock(client):
    data = create_stock(client)
    assert data["category"] == "STOCK"
    assert data["name"] == "RELIANCE"
    assert data["id"] > 0
    check_instruments(client, [data])


def test_create_mutual_fund(client):
    payload = {"category": "MF", "name": "Example Growth Fund"}
    response = client.post(URL, json=payload)
    assert response.status_code == 201, response.text

    data = response.json()
    assert data["category"] == "MF"
    assert data["name"] == "Example Growth Fund"
    assert data["strike_scaled"] is None
    assert data["lot_size"] is None


def test_create_future(client):
    payload = fno_payload("FUT", "NIFTY FUT")
    response = client.post(URL, json=payload)
    assert response.status_code == 201, response.text

    data = response.json()
    assert data["category"] == "FNO"
    assert data["contract_type"] == "FUT"
    assert data["underlying"] == "NIFTY"
    assert data["lot_size"] == 50
    assert data["expiry_date"] == "2030-12-26"
    assert data["strike_scaled"] is None


def test_create_call_option(client):
    payload = fno_payload("CE", "NIFTY 25000 CE")
    payload["strike"] = "25000"
    response = client.post(URL, json=payload)
    assert response.status_code == 201, response.text

    data = response.json()
    assert data["contract_type"] == "CE"
    assert data["strike_scaled"] == 250_000_000
    assert data["lot_size"] == 50


def test_create_put_option(client):
    payload = fno_payload("PE", "NIFTY 24500 PE")
    payload["strike"] = "24500.1234"
    response = client.post(URL, json=payload)
    assert response.status_code == 201, response.text

    data = response.json()
    assert data["contract_type"] == "PE"
    assert data["strike_scaled"] == 245_001_234
    assert data["lot_size"] == 50


# Invalid creation requests


def test_invalid_category(client):
    payload = {"category": "CRYPTO", "name": "BITCOIN"}
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


def test_empty_instrument_name(client):
    payload = {"category": "STOCK", "name": ""}
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


def test_missing_fno_fields(client):
    payload = {"category": "FNO", "name": "NIFTY FUT"}
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


def test_option_without_strike(client):
    payload = fno_payload("CE", "NIFTY CE")
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("strike", ["0", "-100", "abc", "100.12345", "NaN"])
def test_invalid_strike_price(client, strike):
    payload = fno_payload("CE", "NIFTY CE")
    payload["strike"] = strike
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("lot_size", [0, -1, -50, 1.5])
def test_invalid_lot_size(client, lot_size):
    payload = fno_payload("FUT", "NIFTY FUT")
    payload["lot_size"] = lot_size
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


def test_future_with_strike(client):
    payload = fno_payload("FUT", "NIFTY FUT")
    payload["strike"] = "25000"
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


@pytest.mark.parametrize(
    "category, extra_field",
    [
        ("STOCK", {"strike": "25000"}),
        ("STOCK", {"lot_size": 50}),
        ("MF", {"contract_type": "CE"}),
    ],
    ids=["stock-strike", "stock-lot-size", "mf-contract-type"],
)
def test_non_fno_with_fno_fields(client, category, extra_field):
    payload = {"category": category, "name": "Example Instrument"}
    payload.update(extra_field)
    response = client.post(URL, json=payload)
    assert response.status_code == 422, response.text


# Update


def test_update_instrument(client):
    instrument_id = create_stock(client)["id"]
    response = client.patch(f"{URL}{instrument_id}", json={"name": "TCS"})
    assert response.status_code == 200, response.text

    data = response.json()
    assert data["id"] == instrument_id
    assert data["name"] == "TCS"
    assert data["category"] == "STOCK"
    check_instruments(client, [data])


def test_update_nonexistent_instrument(client):
    response = client.patch(f"{URL}9999", json={"name": "TCS"})
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Instrument not found"


# Delete


def test_delete_instrument(client):
    instrument_id = create_stock(client)["id"]
    response = client.delete(f"{URL}{instrument_id}")
    assert response.status_code == 204, response.text
    assert response.content == b""
    check_instruments(client, [])


def test_delete_nonexistent_instrument(client):
    response = client.delete(f"{URL}9999")
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Instrument not found"


@pytest.mark.parametrize(
    "updates",
    [
        {"name": ""},
        {"category": "CRYPTO"},
        {"category": "FNO"},
        {"strike": "25000"},
        {"lot_size": -10},
        {"contract_type": "CE"},
        {"name": None}
    ]
)
def test_invalid_instrument_update(client, updates):
    original = create_stock(client)

    instrument_id = original["id"]

    response = client.patch(
        f"{URL}{instrument_id}",
        json=updates
    )

    assert response.status_code == 422, response.text

    check_instruments(client, [original])

@pytest.mark.parametrize(
    "name",
    ["   ", "\t", "\n", "  \t  "]
)
def test_whitespace_instrument_name(client, name):
    payload = {
        "category": "STOCK",
        "name": name
    }

    response = client.post(
        "/api/instruments/",
        json=payload
    )

    assert response.status_code == 422

@pytest.mark.parametrize(
    "name",
    ["   ", "\t", "\n", "  \t  "]
)
def test_whitespace_instrument_update(client, name):
    original = create_stock(client)

    response = client.patch(
        f"{URL}{original['id']}",
        json={"name": name}
    )

    assert response.status_code == 422

    check_instruments(client, [original])

def test_strike_price_overflow(client):
    payload = fno_payload("CE", "NIFTY CE")

    payload["strike"] = "1000000000000000"

    response = client.post(URL, json=payload)

    assert response.status_code == 422

def test_lot_size_overflow(client):
    payload = fno_payload("FUT", "NIFTY FUT")

    payload["lot_size"] = 10000000000000000000

    response = client.post(URL, json=payload)

    assert response.status_code == 422

@pytest.mark.parametrize(
    "underlying",
    ["   ", "\t", "\n", "  \t  "]
)
def test_whitespace_underlying(client, underlying):
    payload = fno_payload("FUT", "NIFTY FUT")

    payload["underlying"] = underlying

    response = client.post(URL, json=payload)

    assert response.status_code == 422