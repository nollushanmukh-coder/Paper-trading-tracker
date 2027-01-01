from decimal import Decimal


PORTFOLIO_URL = "/api/portfolio/summary"
INSTRUMENT_URL = "/api/instruments/"
POSITION_URL = "/api/positions/"


def test_empty_portfolio_api(client):
    response = client.get(PORTFOLIO_URL)

    assert response.status_code == 200

    data = response.json()

    assert data["total_positions"] == 0
    assert data["profitable_positions"] == 0
    assert data["loss_positions"] == 0
    assert data["break_even_positions"] == 0
    assert data["unpriced_positions"] == 0
    assert data["futures_positions"] == 0

    assert Decimal(data["total_invested"]) == 0
    assert Decimal(data["total_current"]) == 0
    assert Decimal(data["investment_profit_loss"]) == 0
    assert Decimal(data["futures_profit_loss"]) == 0
    assert Decimal(data["total_profit_loss"]) == 0

    assert data["return_percentage"] is None


def test_portfolio_with_unpriced_position(client):
    instrument = client.post(
        INSTRUMENT_URL,
        json={
            "category": "STOCK",
            "name": "RELIANCE"
        }
    )

    assert instrument.status_code == 201

    position = client.post(
        POSITION_URL,
        json={
            "instrument_id": instrument.json()["id"],
            "quantity": 10
        }
    )

    assert position.status_code == 201

    response = client.get(PORTFOLIO_URL)

    assert response.status_code == 200

    data = response.json()

    assert data["total_positions"] == 1
    assert data["unpriced_positions"] == 1
    assert Decimal(data["total_invested"]) == 0
    assert Decimal(data["total_profit_loss"]) == 0
    assert data["return_percentage"] is None


def test_portfolio_response_fields(client):
    response = client.get(PORTFOLIO_URL)

    assert response.status_code == 200

    expected_fields = {
        "total_positions",
        "profitable_positions",
        "loss_positions",
        "break_even_positions",
        "unpriced_positions",
        "futures_positions",
        "total_invested",
        "total_current",
        "investment_profit_loss",
        "futures_profit_loss",
        "total_profit_loss",
        "return_percentage"
    }

    assert set(response.json()) == expected_fields

def create_test_position(client, name, quantity=10):
    instrument = client.post(
        INSTRUMENT_URL,
        json={
            "category": "STOCK",
            "name": name
        }
    )

    assert instrument.status_code == 201, instrument.text

    position = client.post(
        POSITION_URL,
        json={
            "instrument_id": instrument.json()["id"],
            "quantity": quantity
        }
    )

    assert position.status_code == 201, position.text

    return position.json()["id"]


def add_test_price(client, position_id, price_date, price):
    response = client.post(
        f"{POSITION_URL}{position_id}/entries",
        json={
            "price_date": price_date,
            "price": price
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


def get_portfolio(client):
    response = client.get(PORTFOLIO_URL)

    assert response.status_code == 200, response.text

    return response.json()


def test_profitable_portfolio_api(client):
    position_id = create_test_position(client, "RELIANCE")

    add_test_price(client, position_id, "2026-01-01", "100")
    add_test_price(client, position_id, "2026-01-02", "150")

    data = get_portfolio(client)

    assert data["total_positions"] == 1
    assert data["profitable_positions"] == 1
    assert Decimal(data["total_invested"]) == 1000
    assert Decimal(data["total_current"]) == 1500
    assert Decimal(data["total_profit_loss"]) == 500
    assert Decimal(data["return_percentage"]) == 50


def test_loss_portfolio_api(client):
    position_id = create_test_position(client, "TCS")

    add_test_price(client, position_id, "2026-01-01", "100")
    add_test_price(client, position_id, "2026-01-02", "80")

    data = get_portfolio(client)

    assert data["loss_positions"] == 1
    assert Decimal(data["total_invested"]) == 1000
    assert Decimal(data["total_current"]) == 800
    assert Decimal(data["total_profit_loss"]) == -200
    assert Decimal(data["return_percentage"]) == -20


def test_mixed_portfolio_api(client):
    first = create_test_position(client, "RELIANCE", 10)
    second = create_test_position(client, "TCS", 90)

    add_test_price(client, first, "2026-01-01", "100")
    add_test_price(client, first, "2026-01-02", "150")

    add_test_price(client, second, "2026-01-01", "100")
    add_test_price(client, second, "2026-01-02", "90")

    data = get_portfolio(client)

    assert data["total_positions"] == 2
    assert data["profitable_positions"] == 1
    assert data["loss_positions"] == 1
    assert Decimal(data["total_invested"]) == 10000
    assert Decimal(data["total_current"]) == 9600
    assert Decimal(data["total_profit_loss"]) == -400
    assert Decimal(data["return_percentage"]) == -4


def test_futures_portfolio_api(client):
    instrument = client.post(
        INSTRUMENT_URL,
        json={
            "category": "FNO",
            "name": "NIFTY FUT",
            "underlying": "NIFTY",
            "contract_type": "FUT",
            "expiry_date": "2030-12-26",
            "lot_size": 50
        }
    )

    assert instrument.status_code == 201, instrument.text

    position = client.post(
        POSITION_URL,
        json={
            "instrument_id": instrument.json()["id"],
            "lots": 2
        }
    )

    assert position.status_code == 201, position.text

    position_id = position.json()["id"]

    add_test_price(client, position_id, "2026-01-01", "100")
    add_test_price(client, position_id, "2026-01-02", "120")

    data = get_portfolio(client)

    assert data["futures_positions"] == 1
    assert Decimal(data["total_invested"]) == 0
    assert Decimal(data["total_current"]) == 0
    assert Decimal(data["futures_profit_loss"]) == 2000
    assert Decimal(data["total_profit_loss"]) == 2000
    assert data["return_percentage"] is None


def test_portfolio_after_new_price(client):
    position_id = create_test_position(client, "INFOSYS")

    add_test_price(client, position_id, "2026-01-01", "100")
    add_test_price(client, position_id, "2026-01-02", "150")

    before = get_portfolio(client)

    assert Decimal(before["total_profit_loss"]) == 500

    add_test_price(client, position_id, "2026-01-03", "80")

    after = get_portfolio(client)

    assert Decimal(after["total_profit_loss"]) == -200
    assert Decimal(after["return_percentage"]) == -20
    assert after["profitable_positions"] == 0
    assert after["loss_positions"] == 1

def test_break_even_portfolio_api(client):
    position_id = create_test_position(client, "RELIANCE")

    add_test_price(client, position_id, "2026-01-01", "100")
    add_test_price(client, position_id, "2026-01-02", "100")

    data = get_portfolio(client)

    assert data["break_even_positions"] == 1
    assert data["profitable_positions"] == 0
    assert data["loss_positions"] == 0
    assert Decimal(data["total_profit_loss"]) == 0
    assert Decimal(data["return_percentage"]) == 0


def test_portfolio_single_price_entry(client):
    position_id = create_test_position(client, "TCS")

    add_test_price(client, position_id, "2026-01-01", "200")

    data = get_portfolio(client)

    assert data["total_positions"] == 1
    assert data["unpriced_positions"] == 0
    assert data["break_even_positions"] == 1
    assert Decimal(data["total_invested"]) == 2000
    assert Decimal(data["total_current"]) == 2000
    assert Decimal(data["total_profit_loss"]) == 0


def test_portfolio_after_position_deletion(client):
    position_id = create_test_position(client, "INFOSYS")

    add_test_price(client, position_id, "2026-01-01", "100")
    add_test_price(client, position_id, "2026-01-02", "150")

    before = get_portfolio(client)

    assert before["total_positions"] == 1
    assert Decimal(before["total_profit_loss"]) == 500

    response = client.delete(
        f"{POSITION_URL}{position_id}"
    )

    assert response.status_code == 204

    after = get_portfolio(client)

    assert after["total_positions"] == 0
    assert Decimal(after["total_invested"]) == 0
    assert Decimal(after["total_current"]) == 0
    assert Decimal(after["total_profit_loss"]) == 0
    assert after["return_percentage"] is None


def test_partially_priced_portfolio_api(client):
    first = create_test_position(client, "RELIANCE")
    create_test_position(client, "TCS")

    add_test_price(client, first, "2026-01-01", "100")
    add_test_price(client, first, "2026-01-02", "150")

    data = get_portfolio(client)

    assert data["total_positions"] == 2
    assert data["unpriced_positions"] == 1
    assert data["profitable_positions"] == 1
    assert Decimal(data["total_invested"]) == 1000
    assert Decimal(data["total_current"]) == 1500
    assert Decimal(data["total_profit_loss"]) == 500
    assert Decimal(data["return_percentage"]) == 50


def test_stock_and_futures_portfolio_api(client):
    stock = create_test_position(client, "RELIANCE")

    add_test_price(client, stock, "2026-01-01", "100")
    add_test_price(client, stock, "2026-01-02", "150")

    instrument = client.post(
        INSTRUMENT_URL,
        json={
            "category": "FNO",
            "name": "NIFTY FUT",
            "underlying": "NIFTY",
            "contract_type": "FUT",
            "expiry_date": "2030-12-26",
            "lot_size": 50
        }
    )

    assert instrument.status_code == 201, instrument.text

    position = client.post(
        POSITION_URL,
        json={
            "instrument_id": instrument.json()["id"],
            "lots": 2
        }
    )

    assert position.status_code == 201, position.text

    future = position.json()["id"]

    add_test_price(client, future, "2026-01-01", "100")
    add_test_price(client, future, "2026-01-02", "120")

    data = get_portfolio(client)

    assert data["total_positions"] == 2
    assert data["futures_positions"] == 1
    assert data["profitable_positions"] == 2
    assert Decimal(data["total_invested"]) == 1000
    assert Decimal(data["total_current"]) == 1500
    assert Decimal(data["investment_profit_loss"]) == 500
    assert Decimal(data["futures_profit_loss"]) == 2000
    assert Decimal(data["total_profit_loss"]) == 2500
    assert Decimal(data["return_percentage"]) == 50


def test_multiple_profitable_positions_api(client):
    first = create_test_position(client, "RELIANCE")
    second = create_test_position(client, "TCS")

    add_test_price(client, first, "2026-01-01", "100")
    add_test_price(client, first, "2026-01-02", "120")

    add_test_price(client, second, "2026-01-01", "200")
    add_test_price(client, second, "2026-01-02", "240")

    data = get_portfolio(client)

    assert data["total_positions"] == 2
    assert data["profitable_positions"] == 2
    assert data["loss_positions"] == 0
    assert Decimal(data["total_invested"]) == 3000
    assert Decimal(data["total_current"]) == 3600
    assert Decimal(data["total_profit_loss"]) == 600
    assert Decimal(data["return_percentage"]) == 20

