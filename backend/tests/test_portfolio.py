from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.services.portfolio import calculate_portfolio_summary


def create_stock_position(quantity, entry_price, latest_price):
    instrument = SimpleNamespace(
        category="STOCK"
    )

    prices = [
        SimpleNamespace(
            price_scaled=entry_price,
            price_date=date(2026, 1, 1),
            is_entry=True
        ),
        SimpleNamespace(
            price_scaled=latest_price,
            price_date=date(2026, 1, 2),
            is_entry=False
        )
    ]

    return SimpleNamespace(
        instrument=instrument,
        quantity_scaled=quantity,
        prices=prices
    )


def test_empty_portfolio():
    result = calculate_portfolio_summary([])

    assert result["total_positions"] == 0
    assert result["total_invested"] == Decimal("0")
    assert result["total_current"] == Decimal("0")
    assert result["total_profit_loss"] == Decimal("0")
    assert result["return_percentage"] is None


def test_profitable_portfolio():
    position = create_stock_position(
        10000, 1000000, 1500000
    )

    result = calculate_portfolio_summary([position])

    assert result["total_positions"] == 1
    assert result["profitable_positions"] == 1
    assert result["total_invested"] == Decimal("1000")
    assert result["total_current"] == Decimal("1500")
    assert result["total_profit_loss"] == Decimal("500")
    assert result["return_percentage"] == Decimal("50")


def test_loss_making_portfolio():
    position = create_stock_position(
        10000, 1000000, 800000
    )

    result = calculate_portfolio_summary([position])

    assert result["loss_positions"] == 1
    assert result["total_invested"] == Decimal("1000")
    assert result["total_current"] == Decimal("800")
    assert result["total_profit_loss"] == Decimal("-200")
    assert result["return_percentage"] == Decimal("-20")


def test_break_even_portfolio():
    position = create_stock_position(
        10000, 1000000, 1000000
    )

    result = calculate_portfolio_summary([position])

    assert result["break_even_positions"] == 1
    assert result["total_profit_loss"] == Decimal("0")
    assert result["return_percentage"] == Decimal("0")


def test_mixed_portfolio():
    positions = [
        create_stock_position(10000, 1000000, 1500000),
        create_stock_position(10000, 1000000, 800000),
        create_stock_position(10000, 1000000, 1000000)
    ]

    result = calculate_portfolio_summary(positions)

    assert result["total_positions"] == 3
    assert result["profitable_positions"] == 1
    assert result["loss_positions"] == 1
    assert result["break_even_positions"] == 1
    assert result["total_invested"] == Decimal("3000")
    assert result["total_current"] == Decimal("3300")
    assert result["total_profit_loss"] == Decimal("300")
    assert result["return_percentage"] == Decimal("10")

def test_mutual_fund_portfolio():
    position = create_stock_position(
        1125, 100000, 110000
    )

    position.instrument.category = "MF"

    result = calculate_portfolio_summary([position])

    assert result["total_invested"] == Decimal("11.25")
    assert result["total_current"] == Decimal("12.375")
    assert result["total_profit_loss"] == Decimal("1.125")
    assert result["return_percentage"] == Decimal("10")


def test_futures_portfolio():
    position = create_stock_position(
        1000, 1000000, 1200000
    )

    position.instrument = SimpleNamespace(
        category="FNO",
        contract_type="FUT",
        lot_size=50
    )

    position.lots = 2
    position.quantity_scaled = None

    result = calculate_portfolio_summary([position])

    assert result["futures_positions"] == 1
    assert result["total_invested"] == Decimal("0")
    assert result["total_current"] == Decimal("0")
    assert result["futures_profit_loss"] == Decimal("2000")
    assert result["total_profit_loss"] == Decimal("2000")
    assert result["return_percentage"] is None


def test_call_option_portfolio():
    position = create_stock_position(
        1000, 1000000, 1500000
    )

    position.instrument = SimpleNamespace(
        category="FNO",
        contract_type="CE",
        lot_size=50
    )

    position.lots = 2
    position.quantity_scaled = None

    result = calculate_portfolio_summary([position])

    assert result["total_invested"] == Decimal("10000")
    assert result["total_current"] == Decimal("15000")
    assert result["total_profit_loss"] == Decimal("5000")
    assert result["return_percentage"] == Decimal("50")


def test_put_option_portfolio():
    position = create_stock_position(
        1000, 1000000, 800000
    )

    position.instrument = SimpleNamespace(
        category="FNO",
        contract_type="PE",
        lot_size=50
    )

    position.lots = 2
    position.quantity_scaled = None

    result = calculate_portfolio_summary([position])

    assert result["total_invested"] == Decimal("10000")
    assert result["total_current"] == Decimal("8000")
    assert result["total_profit_loss"] == Decimal("-2000")
    assert result["return_percentage"] == Decimal("-20")


def test_portfolio_without_prices():
    position = SimpleNamespace(
        instrument=SimpleNamespace(category="STOCK"),
        quantity_scaled=10000,
        prices=[]
    )

    result = calculate_portfolio_summary([position])

    assert result["total_positions"] == 1
    assert result["unpriced_positions"] == 1
    assert result["total_invested"] == Decimal("0")
    assert result["total_current"] == Decimal("0")
    assert result["total_profit_loss"] == Decimal("0")
    assert result["return_percentage"] is None

def test_stock_and_futures_portfolio():
    stock = create_stock_position(
        10000, 1000000, 1500000
    )

    future = create_stock_position(
        1000, 1000000, 1200000
    )

    future.instrument = SimpleNamespace(
        category="FNO",
        contract_type="FUT",
        lot_size=50
    )

    future.lots = 2
    future.quantity_scaled = None

    result = calculate_portfolio_summary([stock, future])

    assert result["total_positions"] == 2
    assert result["profitable_positions"] == 2
    assert result["futures_positions"] == 1
    assert result["total_invested"] == Decimal("1000")
    assert result["total_current"] == Decimal("1500")
    assert result["investment_profit_loss"] == Decimal("500")
    assert result["futures_profit_loss"] == Decimal("2000")
    assert result["total_profit_loss"] == Decimal("2500")
    assert result["return_percentage"] == Decimal("50")


def test_partially_priced_portfolio():
    stock = create_stock_position(
        10000, 1000000, 1500000
    )

    unpriced = SimpleNamespace(
        instrument=SimpleNamespace(category="STOCK"),
        quantity_scaled=10000,
        prices=[]
    )

    result = calculate_portfolio_summary([stock, unpriced])

    assert result["total_positions"] == 2
    assert result["unpriced_positions"] == 1
    assert result["profitable_positions"] == 1
    assert result["total_invested"] == Decimal("1000")
    assert result["total_profit_loss"] == Decimal("500")
    assert result["return_percentage"] == Decimal("50")


def test_portfolio_price_precision():
    position = create_stock_position(
        10000, 1001234, 1001235
    )

    result = calculate_portfolio_summary([position])

    assert result["total_invested"] == Decimal("1001.234")
    assert result["total_current"] == Decimal("1001.235")
    assert result["total_profit_loss"] == Decimal("0.001")


def test_portfolio_weighted_return():
    positions = [
        create_stock_position(10000, 1000000, 1500000),
        create_stock_position(90000, 1000000, 900000)
    ]

    result = calculate_portfolio_summary(positions)

    assert result["total_invested"] == Decimal("10000")
    assert result["total_current"] == Decimal("9600")
    assert result["total_profit_loss"] == Decimal("-400")
    assert result["return_percentage"] == Decimal("-4")