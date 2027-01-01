from decimal import Decimal


INSTRUMENT_URL = "/api/instruments/"
POSITION_URL = "/api/positions/"


def create_position(client):
    instrument = client.post(
        INSTRUMENT_URL,
        json={
            "category": "STOCK",
            "name": "RELIANCE"
        }
    )

    assert instrument.status_code == 201, instrument.text

    position = client.post(
        POSITION_URL,
        json={
            "instrument_id": instrument.json()["id"],
            "quantity": 10
        }
    )

    assert position.status_code == 201, position.text

    return position.json()["id"]


def add_price(client, position_id, price_date, price):
    response = client.post(
        f"{POSITION_URL}{position_id}/entries",
        json={
            "price_date": price_date,
            "price": price
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


def get_history(client, position_id):
    response = client.get(
        f"{POSITION_URL}{position_id}/history"
    )

    assert response.status_code == 200, response.text

    return response.json()


def test_empty_history_api(client):
    position_id = create_position(client)

    data = get_history(client, position_id)

    assert data["rows"] == []
    assert data["highest_price"] is None
    assert data["worst_change_pct"] is None
    assert data["max_drawdown_pct"] is None


def test_nonexistent_position_history_api(client):
    response = client.get(
        f"{POSITION_URL}9999/history"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Position not found"


def test_single_entry_history_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")

    data = get_history(client, position_id)

    assert len(data["rows"]) == 1

    row = data["rows"][0]

    assert row["classification"] == "ENTRY"
    assert Decimal(row["price"]) == 100
    assert row["change_pct"] is None
    assert Decimal(row["running_high"]) == 100
    assert Decimal(row["from_high_pct"]) == 0

    assert Decimal(data["highest_price"]) == 100
    assert data["worst_change_pct"] is None
    assert data["max_drawdown_pct"] is None


def test_profitable_history_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")
    add_price(client, position_id, "2026-01-02", "120")

    data = get_history(client, position_id)

    assert len(data["rows"]) == 2

    row = data["rows"][1]

    assert row["classification"] == "COUNTED"
    assert Decimal(row["change_pct"]) == 20
    assert Decimal(row["running_high"]) == 120
    assert Decimal(row["from_high_pct"]) == 0

    assert Decimal(data["highest_price"]) == 120
    assert Decimal(data["max_drawdown_pct"]) == 0


def test_drawdown_history_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")
    add_price(client, position_id, "2026-01-02", "120")
    add_price(client, position_id, "2026-01-03", "90")

    data = get_history(client, position_id)

    assert len(data["rows"]) == 3

    assert Decimal(data["highest_price"]) == 120
    assert Decimal(data["worst_change_pct"]) == -25
    assert Decimal(data["max_drawdown_pct"]) == -25

    last_row = data["rows"][2]

    assert Decimal(last_row["change_pct"]) == -25
    assert Decimal(last_row["running_high"]) == 120
    assert Decimal(last_row["from_high_pct"]) == -25

def test_background_price_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-10", "100")
    add_price(client, position_id, "2026-01-05", "500")
    add_price(client, position_id, "2026-01-15", "120")

    data = get_history(client, position_id)

    rows = data["rows"]

    assert rows[0]["classification"] == "BACKGROUND"
    assert rows[0]["change_pct"] is None
    assert rows[0]["running_high"] is None
    assert rows[0]["from_high_pct"] is None

    assert rows[1]["classification"] == "ENTRY"
    assert rows[2]["classification"] == "COUNTED"

    assert Decimal(data["highest_price"]) == 120
    assert Decimal(rows[2]["change_pct"]) == 20


def test_chronological_order_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")
    add_price(client, position_id, "2026-01-10", "150")
    add_price(client, position_id, "2026-01-05", "120")

    data = get_history(client, position_id)

    rows = data["rows"]

    assert rows[0]["price_date"] == "2026-01-01"
    assert rows[1]["price_date"] == "2026-01-05"
    assert rows[2]["price_date"] == "2026-01-10"

    assert Decimal(rows[1]["change_pct"]) == 20
    assert Decimal(rows[2]["change_pct"]) == 25


def test_history_after_price_update_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")

    entry = add_price(
        client, position_id, "2026-01-02", "200"
    )

    add_price(client, position_id, "2026-01-03", "100")

    before = get_history(client, position_id)

    assert Decimal(before["highest_price"]) == 200
    assert Decimal(before["max_drawdown_pct"]) == -50

    response = client.patch(
        f"{POSITION_URL}{position_id}/entries/{entry['id']}",
        json={"price": "80"}
    )

    assert response.status_code == 200

    after = get_history(client, position_id)

    assert Decimal(after["highest_price"]) == 100
    assert Decimal(after["max_drawdown_pct"]) == -20
    assert Decimal(after["worst_change_pct"]) == -20


def test_history_after_price_deletion_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")

    entry = add_price(
        client, position_id, "2026-01-02", "200"
    )

    add_price(client, position_id, "2026-01-03", "120")

    before = get_history(client, position_id)

    assert Decimal(before["max_drawdown_pct"]) == -40

    response = client.delete(
        f"{POSITION_URL}{position_id}/entries/{entry['id']}"
    )

    assert response.status_code == 204

    after = get_history(client, position_id)

    assert len(after["rows"]) == 2
    assert Decimal(after["highest_price"]) == 120
    assert Decimal(after["max_drawdown_pct"]) == 0
    assert Decimal(after["rows"][1]["change_pct"]) == 20


def test_history_recovery_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")
    add_price(client, position_id, "2026-01-02", "80")
    add_price(client, position_id, "2026-01-03", "120")

    data = get_history(client, position_id)

    assert Decimal(data["highest_price"]) == 120
    assert Decimal(data["worst_change_pct"]) == -20
    assert Decimal(data["max_drawdown_pct"]) == -20

    last_row = data["rows"][-1]

    assert Decimal(last_row["change_pct"]) == 50
    assert Decimal(last_row["from_high_pct"]) == 0

def test_history_decimal_precision_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "1.0000")
    add_price(client, position_id, "2026-01-02", "1.0001")

    data = get_history(client, position_id)

    assert Decimal(data["highest_price"]) == Decimal("1.0001")

    assert Decimal(
        data["rows"][1]["change_pct"]
    ) == Decimal("0.01")


def test_history_constant_prices_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")
    add_price(client, position_id, "2026-01-02", "100")
    add_price(client, position_id, "2026-01-03", "100")

    data = get_history(client, position_id)

    assert Decimal(data["highest_price"]) == 100
    assert Decimal(data["worst_change_pct"]) == 0
    assert Decimal(data["max_drawdown_pct"]) == 0


def test_history_entry_price_correction_api(client):
    position_id = create_position(client)

    entry = add_price(
        client, position_id, "2026-01-01", "100"
    )

    add_price(client, position_id, "2026-01-02", "150")

    before = get_history(client, position_id)

    assert Decimal(before["rows"][1]["change_pct"]) == 50

    response = client.patch(
        f"{POSITION_URL}{position_id}/entries/{entry['id']}",
        json={"price": "200"}
    )

    assert response.status_code == 200

    after = get_history(client, position_id)

    assert Decimal(after["highest_price"]) == 200
    assert Decimal(after["rows"][1]["change_pct"]) == -25
    assert Decimal(after["max_drawdown_pct"]) == -25


def test_history_position_isolation_api(client):
    first = create_position(client)
    second = create_position(client)

    add_price(client, first, "2026-01-01", "100")
    add_price(client, first, "2026-01-02", "150")

    add_price(client, second, "2026-01-01", "500")
    add_price(client, second, "2026-01-02", "250")

    first_data = get_history(client, first)
    second_data = get_history(client, second)

    assert len(first_data["rows"]) == 2
    assert len(second_data["rows"]) == 2

    assert Decimal(first_data["highest_price"]) == 150
    assert Decimal(second_data["highest_price"]) == 500

    assert Decimal(first_data["max_drawdown_pct"]) == 0
    assert Decimal(second_data["max_drawdown_pct"]) == -50


def test_history_after_position_deletion_api(client):
    position_id = create_position(client)

    add_price(client, position_id, "2026-01-01", "100")
    add_price(client, position_id, "2026-01-02", "150")

    response = client.delete(
        f"{POSITION_URL}{position_id}"
    )

    assert response.status_code == 204

    history = client.get(
        f"{POSITION_URL}{position_id}/history"
    )

    assert history.status_code == 404
    assert history.json()["detail"] == "Position not found"
