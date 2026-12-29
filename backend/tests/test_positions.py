import pytest


INSTRUMENT_URL = "/api/instruments/"
POSITION_URL = "/api/positions/"


def create_instrument(client, category):
    payload = {
        "category": category,
        "name": "Example Instrument"
    }

    if category == "FNO":
        payload.update({
            "underlying": "NIFTY",
            "contract_type": "FUT",
            "expiry_date": "2030-12-26",
            "lot_size": 50
        })

    response = client.post(
        INSTRUMENT_URL,
        json=payload
    )

    assert response.status_code == 201, response.text

    return response.json()


def test_list_empty_positions(client):
    response = client.get(POSITION_URL)

    assert response.status_code == 200
    assert response.json() == []


def test_create_stock_position(client):
    instrument = create_instrument(client, "STOCK")

    payload = {
        "instrument_id": instrument["id"],
        "quantity": 10
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["id"] > 0
    assert data["instrument_id"] == instrument["id"]
    assert data["quantity_scaled"] == 10000
    assert data["lots"] is None


def test_create_mf_position(client):
    instrument = create_instrument(client, "MF")

    payload = {
        "instrument_id": instrument["id"],
        "quantity": "10.125"
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["instrument_id"] == instrument["id"]
    assert data["quantity_scaled"] == 10125
    assert data["lots"] is None


def test_create_fno_position(client):
    instrument = create_instrument(client, "FNO")

    payload = {
        "instrument_id": instrument["id"],
        "lots": 2
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["instrument_id"] == instrument["id"]
    assert data["lots"] == 2
    assert data["quantity_scaled"] is None


def test_position_nonexistent_instrument(client):
    payload = {
        "instrument_id": 9999,
        "quantity": 10
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Instrument not found"

@pytest.mark.parametrize(
    "quantity",
    [0, -1, -100, "1.5", "abc", "NaN"]
)
def test_invalid_stock_quantity(client, quantity):
    instrument = create_instrument(client, "STOCK")

    payload = {
        "instrument_id": instrument["id"],
        "quantity": quantity
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422

@pytest.mark.parametrize(
    "quantity",
    [0, -5, "1.1234", "abc", "NaN"]
)
def test_invalid_mf_quantity(client, quantity):
    instrument = create_instrument(client, "MF")

    payload = {
        "instrument_id": instrument["id"],
        "quantity": quantity
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422

@pytest.mark.parametrize(
    "lots",
    [0, -1, -10, "2.5", "abc", "NaN"]
)
def test_invalid_fno_lots(client, lots):
    instrument = create_instrument(client, "FNO")

    payload = {
        "instrument_id": instrument["id"],
        "lots": lots
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422

@pytest.mark.parametrize("category", ["STOCK", "MF"])
def test_non_fno_with_lots(client, category):
    instrument = create_instrument(client, category)

    payload = {
        "instrument_id": instrument["id"],
        "quantity": 10,
        "lots": 2
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422

def test_fno_with_quantity(client):
    instrument = create_instrument(client, "FNO")

    payload = {
        "instrument_id": instrument["id"],
        "lots": 2,
        "quantity": 100
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422

def create_stock_position(client):
    instrument = create_instrument(client, "STOCK")

    payload = {
        "instrument_id": instrument["id"],
        "quantity": 10
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 201, response.text

    return instrument, response.json()

@pytest.mark.parametrize("category", ["STOCK", "MF", "FNO"])
def test_missing_quantity_or_lots(client, category):
    instrument = create_instrument(client, category)

    payload = {
        "instrument_id": instrument["id"]
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422

def test_get_position(client):
    instrument, position = create_stock_position(client)

    response = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["position"] == position
    assert data["price_history"] == []

def test_get_nonexistent_position(client):
    response = client.get(
        f"{POSITION_URL}9999"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Position not found"

def test_delete_position(client):
    instrument, position = create_stock_position(client)

    response = client.delete(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 204
    assert response.content == b""

    result = client.get(POSITION_URL)

    assert result.status_code == 200
    assert result.json() == []

def test_delete_nonexistent_position(client):
    response = client.delete(
        f"{POSITION_URL}9999"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Position not found"

def test_update_instrument_with_position(client):
    instrument, position = create_stock_position(client)

    response = client.patch(
        f"{INSTRUMENT_URL}{instrument['id']}",
        json={"name": "TCS"}
    )

    assert response.status_code == 409

    assert response.json()["detail"] == (
        "Instrument cannot be edited while positions exist"
    )

def test_delete_instrument_with_position(client):
    instrument, position = create_stock_position(client)

    response = client.delete(
        f"{INSTRUMENT_URL}{instrument['id']}"
    )

    assert response.status_code == 409

    assert response.json()["detail"] == (
        "Delete all linked positions before deleting this instrument"
    )

@pytest.mark.parametrize("category", ["STOCK", "MF"])
def test_quantity_overflow(client, category):
    instrument = create_instrument(client, category)

    payload = {
        "instrument_id": instrument["id"],
        "quantity": "10000000000000000"
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422

def test_lots_overflow(client):
    instrument = create_instrument(client, "FNO")

    payload = {
        "instrument_id": instrument["id"],
        "lots": "10000000000000000000"
    }

    response = client.post(
        POSITION_URL,
        json=payload
    )

    assert response.status_code == 422