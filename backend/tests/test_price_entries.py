import pytest

from datetime import date, timedelta
from decimal import Decimal

INSTRUMENT_URL = "/api/instruments/"
POSITION_URL = "/api/positions/"


def create_stock_position(client):
    instrument_response = client.post(
        INSTRUMENT_URL,
        json={
            "category": "STOCK",
            "name": "RELIANCE"
        }
    )

    assert instrument_response.status_code == 201

    instrument_id = instrument_response.json()["id"]

    position_response = client.post(
        POSITION_URL,
        json={
            "instrument_id": instrument_id,
            "quantity": 10
        }
    )

    assert position_response.status_code == 201

    return position_response.json()


def add_price(client, position_id, price_date, price):
    response = client.post(
        f"{POSITION_URL}{position_id}/entries",
        json={
            "price_date": price_date,
            "price": price
        }
    )

    return response

def test_add_first_price(client):
    position = create_stock_position(client)

    response = add_price(
        client,
        position["id"],
        "2026-01-01",
        "1500"
    )

    assert response.status_code == 201

    data = response.json()

    assert data["position_id"] == position["id"]
    assert data["price_date"] == "2026-01-01"
    assert data["price_scaled"] == 15000000
    assert data["source"] == "MANUAL"
    assert data["is_entry"] is True

def test_add_second_price(client):
    position = create_stock_position(client)

    first = add_price(
        client,
        position["id"],
        "2026-01-01",
        "1500"
    )

    assert first.status_code == 201

    second = add_price(
        client,
        position["id"],
        "2026-01-02",
        "1550"
    )

    assert second.status_code == 201

    data = second.json()

    assert data["price_scaled"] == 15500000
    assert data["is_entry"] is False

def test_price_scaling(client):
    position = create_stock_position(client)

    response = add_price(
        client,
        position["id"],
        "2026-01-01",
        "1500.1234"
    )

    assert response.status_code == 201

    data = response.json()

    assert data["price_scaled"] == 15001234

def test_price_history_order(client):
    position = create_stock_position(client)

    first = add_price(
        client, position["id"], "2026-01-01", "1500"
    )

    second = add_price(
        client, position["id"], "2026-01-03", "1600"
    )

    third = add_price(
        client, position["id"], "2026-01-02", "1550"
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert third.status_code == 201

    response = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 200

    history = response.json()["price_history"]

    assert len(history) == 3

    assert history[0]["price_date"] == "2026-01-01"
    assert history[1]["price_date"] == "2026-01-02"
    assert history[2]["price_date"] == "2026-01-03"

    assert history[0]["is_entry"] is True
    assert history[1]["is_entry"] is False
    assert history[2]["is_entry"] is False

@pytest.mark.parametrize(
    "price",
    ["0", "-100", "abc", "NaN", "Infinity", "100.12345", ""]
)
def test_invalid_price(client, price):
    position = create_stock_position(client)

    response = add_price(
        client,
        position["id"],
        "2026-01-01",
        price
    )

    assert response.status_code == 422

def test_duplicate_price_date(client):
    position = create_stock_position(client)

    first = add_price(
        client, position["id"], "2026-01-01", "1500"
    )

    assert first.status_code == 201

    second = add_price(
        client, position["id"], "2026-01-01", "1600"
    )

    assert second.status_code == 409

    assert second.json()["detail"] == (
        "A price already exists for this date"
    )

    result = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert result.status_code == 200

    history = result.json()["price_history"]

    assert len(history) == 1
    assert history[0]["price_scaled"] == 15000000

from datetime import datetime
from zoneinfo import ZoneInfo

def test_future_price_date(client):
    position = create_stock_position(client)

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    tomorrow = today + timedelta(days=1)

    response = add_price(
        client,
        position["id"],
        tomorrow.isoformat(),
        "1500"
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        "Future price dates are not allowed"
    )

def test_price_nonexistent_position(client):
    response = add_price(
        client,
        9999,
        "2026-01-01",
        "1500"
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "Position not found"
    )

def create_two_prices(client):
    position = create_stock_position(client)

    first = add_price(
        client, position["id"], "2026-01-01", "1500"
    )

    second = add_price(
        client, position["id"], "2026-01-02", "1550"
    )

    assert first.status_code == 201
    assert second.status_code == 201

    return position, first.json(), second.json()

def test_update_entry_price_amount(client):
    position, first, second = create_two_prices(client)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{first['id']}",
        json={"price": "1525"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["price_scaled"] == 15250000
    assert data["is_entry"] is True
    assert data["price_date"] == "2026-01-01"

def test_change_entry_price_date(client):
    position, first, second = create_two_prices(client)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{first['id']}",
        json={"price_date": "2026-01-05"}
    )

    assert response.status_code == 409

    assert response.json()["detail"] == (
        "The entry price date cannot be changed"
    )

def test_delete_entry_price(client):
    position, first, second = create_two_prices(client)

    response = client.delete(
        f"{POSITION_URL}{position['id']}/entries/{first['id']}"
    )

    assert response.status_code == 409

    assert response.json()["detail"] == (
        "The entry price cannot be deleted"
    )

def test_update_historical_price(client):
    position, first, second = create_two_prices(client)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{second['id']}",
        json={"price": "1650"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["price_scaled"] == 16500000
    assert data["is_entry"] is False

def test_update_historical_price_date(client):
    position, first, second = create_two_prices(client)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{second['id']}",
        json={"price_date": "2026-01-04"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["price_date"] == "2026-01-04"
    assert data["is_entry"] is False

def test_delete_historical_price(client):
    position, first, second = create_two_prices(client)

    response = client.delete(
        f"{POSITION_URL}{position['id']}/entries/{second['id']}"
    )

    assert response.status_code == 204
    assert response.content == b""

    result = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert result.status_code == 200

    history = result.json()["price_history"]

    assert len(history) == 1
    assert history[0] == first

def test_update_duplicate_price_date(client):
    position, first, second = create_two_prices(client)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{second['id']}",
        json={"price_date": "2026-01-01"}
    )

    assert response.status_code == 409

    assert response.json()["detail"] == (
        "A price already exists for this date"
    )

@pytest.mark.parametrize(
    "price",
    ["0", "-100", "abc", "NaN", "Infinity", "12.12345"]
)
def test_invalid_price_update(client, price):
    position, first, second = create_two_prices(client)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{second['id']}",
        json={"price": price}
    )

    assert response.status_code == 422

    result = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert result.status_code == 200
    assert result.json()["price_history"] == [first, second]

def test_update_nonexistent_price(client):
    position = create_stock_position(client)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/9999",
        json={"price": "1600"}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Price entry not found"

def test_delete_nonexistent_price(client):
    position = create_stock_position(client)

    response = client.delete(
        f"{POSITION_URL}{position['id']}/entries/9999"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Price entry not found"

def test_cross_position_price_update(client):
    position, first, second = create_two_prices(client)

    another_position = create_stock_position(client)

    response = client.patch(
        f"{POSITION_URL}{another_position['id']}/entries/{second['id']}",
        json={"price": "9999"}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Price entry not found"

    result = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert result.status_code == 200
    assert result.json()["price_history"] == [first, second]

def create_fno_position(client):
    instrument_response = client.post(
        INSTRUMENT_URL,
        json={
            "category": "FNO",
            "name": "NIFTY FUT",
            "underlying": "NIFTY",
            "contract_type": "FUT",
            "expiry_date": "2026-06-25",
            "lot_size": 50
        }
    )

    assert instrument_response.status_code == 201

    instrument_id = instrument_response.json()["id"]

    position_response = client.post(
        POSITION_URL,
        json={
            "instrument_id": instrument_id,
            "lots": 2
        }
    )

    assert position_response.status_code == 201

    return position_response.json()

def test_price_before_expiry(client):
    position = create_fno_position(client)

    response = add_price(
        client, position["id"], "2026-06-24", "25000"
    )

    assert response.status_code == 201

def test_price_on_expiry(client):
    position = create_fno_position(client)

    response = add_price(
        client, position["id"], "2026-06-25", "25100"
    )

    assert response.status_code == 201

def test_price_after_expiry(client):
    position = create_fno_position(client)

    response = add_price(
        client, position["id"], "2026-06-26", "25200"
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        "Price date cannot be later than contract expiry"
    )

def test_update_price_after_expiry(client):
    position = create_fno_position(client)

    first = add_price(
        client, position["id"], "2026-06-23", "24900"
    )

    second = add_price(
        client, position["id"], "2026-06-24", "25000"
    )

    assert first.status_code == 201
    assert second.status_code == 201

    entry_id = second.json()["id"]

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{entry_id}",
        json={"price_date": "2026-06-26"}
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        "Price date cannot be later than contract expiry"
    )

def test_update_future_price_date(client):
    position, first, second = create_two_prices(client)

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    tomorrow = today + timedelta(days=1)

    response = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{second['id']}",
        json={"price_date": tomorrow.isoformat()}
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        "Future price dates are not allowed"
    )

def test_cross_position_price_delete(client):
    position, first, second = create_two_prices(client)

    another_position = create_stock_position(client)

    response = client.delete(
        f"{POSITION_URL}{another_position['id']}/entries/{second['id']}"
    )

    assert response.status_code == 404

    result = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert result.status_code == 200
    assert result.json()["price_history"] == [first, second]

from sqlalchemy.orm import Session
from app.models.price_entry import PriceEntry

def test_cascade_delete_position(client, test_engine):
    position, first, second = create_two_prices(client)

    with Session(test_engine) as db:
        count = db.query(PriceEntry).filter(
            PriceEntry.position_id == position["id"]
        ).count()

        assert count == 2

    response = client.delete(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 204

    with Session(test_engine) as db:
        count = db.query(PriceEntry).filter(
            PriceEntry.position_id == position["id"]
        ).count()

        assert count == 0

def test_delete_instrument_after_position(client):
    position = create_stock_position(client)

    instrument_id = position["instrument_id"]

    delete_position = client.delete(
        f"{POSITION_URL}{position['id']}"
    )

    assert delete_position.status_code == 204

    delete_instrument = client.delete(
        f"{INSTRUMENT_URL}{instrument_id}"
    )

    assert delete_instrument.status_code == 204

    result = client.get(INSTRUMENT_URL)

    assert result.status_code == 200
    assert result.json() == []

def test_price_overflow(client):
    position = create_stock_position(client)

    response = add_price(
        client,
        position["id"],
        "2026-01-01",
        "1000000000000000"
    )

    assert response.status_code == 422

def test_api_position_performance(client):
    position, first, second = create_two_prices(client)

    response = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 200

    performance = response.json()["performance"]

    assert Decimal(performance["quantity"]) == Decimal("10")
    assert Decimal(performance["entry_price"]) == Decimal("1500")
    assert Decimal(performance["latest_price"]) == Decimal("1550")
    assert Decimal(performance["invested_value"]) == Decimal("15000")
    assert Decimal(performance["current_value"]) == Decimal("15500")
    assert Decimal(performance["profit_loss"]) == Decimal("500")


def test_api_performance_without_prices(client):
    position = create_stock_position(client)

    response = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 200
    assert response.json()["performance"] is None


def test_api_stock_expiry_status(client):
    position = create_stock_position(client)

    response = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 200
    assert response.json()["is_expired"] is False


def test_api_performance_after_price_update(client):
    position, first, second = create_two_prices(client)

    update = client.patch(
        f"{POSITION_URL}{position['id']}/entries/{second['id']}",
        json={"price": "1600"}
    )

    assert update.status_code == 200

    response = client.get(
        f"{POSITION_URL}{position['id']}"
    )

    assert response.status_code == 200

    performance = response.json()["performance"]

    assert Decimal(performance["latest_price"]) == Decimal("1600")
    assert Decimal(performance["profit_loss"]) == Decimal("1000")
