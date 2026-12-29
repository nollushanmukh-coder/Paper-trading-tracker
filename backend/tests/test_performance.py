from decimal import Decimal
from datetime import date
from types import SimpleNamespace
import pytest

from app.services.performance import (
    calculate_performance,
    calculate_fno_quantity,
    get_entry_price,
    get_latest_price,
    calculate_position_summary,
    calculate_fno_performance,
    is_instrument_expired
)
from sqlalchemy.orm import Session

from app.models.instrument import Instrument
from app.models.position import Position
from app.models.price_entry import PriceEntry
from app.services.transactions import commit_transaction

def test_profitable_position():
    result = calculate_performance(
        10000,
        1000000,
        1500000
    )

    assert result["quantity"] == Decimal("10")
    assert result["entry_price"] == Decimal("100")
    assert result["latest_price"] == Decimal("150")
    assert result["invested_value"] == Decimal("1000")
    assert result["current_value"] == Decimal("1500")
    assert result["profit_loss"] == Decimal("500")
    assert result["return_percentage"] == Decimal("50")


def test_loss_making_position():
    result = calculate_performance(
        10000,
        1000000,
        800000
    )

    assert result["invested_value"] == Decimal("1000")
    assert result["current_value"] == Decimal("800")
    assert result["profit_loss"] == Decimal("-200")
    assert result["return_percentage"] == Decimal("-20")


def test_break_even_position():
    result = calculate_performance(
        10000,
        1000000,
        1000000
    )

    assert result["invested_value"] == Decimal("1000")
    assert result["current_value"] == Decimal("1000")
    assert result["profit_loss"] == Decimal("0")
    assert result["return_percentage"] == Decimal("0")


def test_fractional_mutual_fund_units():
    result = calculate_performance(
        1125,
        100000,
        110000
    )

    assert result["quantity"] == Decimal("1.125")
    assert result["invested_value"] == Decimal("11.25")
    assert result["current_value"] == Decimal("12.375")
    assert result["profit_loss"] == Decimal("1.125")
    assert result["return_percentage"] == Decimal("10")


@pytest.mark.parametrize(
    "quantity, entry_price, latest_price",
    [
        (0, 1000000, 1500000),
        (-1000, 1000000, 1500000),
        (10000, 0, 1500000),
        (10000, -1000000, 1500000),
        (10000, 1000000, 0),
        (10000, 1000000, -1500000)
    ]
)
def test_invalid_performance_inputs(
    quantity,
    entry_price,
    latest_price
):
    with pytest.raises(ValueError):
        calculate_performance(
            quantity,
            entry_price,
            latest_price
        )

def test_four_decimal_price_precision():
    result = calculate_performance(
        10000,
        1001234,
        1001235
    )

    assert result["entry_price"] == Decimal("100.1234")
    assert result["latest_price"] == Decimal("100.1235")
    assert result["profit_loss"] == Decimal("0.001")

def test_minimum_mutual_fund_quantity():
    result = calculate_performance(
        1,
        1000000,
        1500000
    )

    assert result["quantity"] == Decimal("0.001")
    assert result["invested_value"] == Decimal("0.1")
    assert result["current_value"] == Decimal("0.15")
    assert result["profit_loss"] == Decimal("0.05")
    assert result["return_percentage"] == Decimal("50")

def test_large_investment():
    result = calculate_performance(
        1000000000,
        100000000,
        120000000
    )

    assert result["quantity"] == Decimal("1000000")
    assert result["invested_value"] == Decimal("10000000000")
    assert result["current_value"] == Decimal("12000000000")
    assert result["profit_loss"] == Decimal("2000000000")
    assert result["return_percentage"] == Decimal("20")

@pytest.mark.parametrize(
    "lots, lot_size, expected",
    [
        (1, 50, 50),
        (2, 50, 100),
        (5, 25, 125),
        (10, 75, 750),
        (100, 100, 10000)
    ]
)
def test_fno_quantity(lots, lot_size, expected):
    result = calculate_fno_quantity(lots, lot_size)

    assert result == expected


@pytest.mark.parametrize(
    "lots, lot_size",
    [
        (0, 50),
        (-1, 50),
        (2, 0),
        (2, -50),
        (1.5, 50),
        (2, 25.5)
    ]
)
def test_invalid_fno_quantity(lots, lot_size):
    with pytest.raises(ValueError):
        calculate_fno_quantity(lots, lot_size)

def create_price(price_date, price_scaled, is_entry=False):
    return SimpleNamespace(
        price_date=price_date,
        price_scaled=price_scaled,
        is_entry=is_entry
    )


def test_get_entry_price():
    prices = [
        create_price(date(2026, 1, 10), 15000000, True),
        create_price(date(2026, 1, 15), 16500000),
        create_price(date(2026, 1, 5), 14000000)
    ]

    assert get_entry_price(prices) == 15000000


def test_get_latest_price():
    prices = [
        create_price(date(2026, 1, 10), 15000000, True),
        create_price(date(2026, 1, 15), 16500000),
        create_price(date(2026, 1, 12), 15500000)
    ]

    assert get_latest_price(prices) == 16500000


def test_empty_entry_price():
    assert get_entry_price([]) is None


def test_empty_latest_price():
    assert get_latest_price([]) is None


def test_single_price():
    prices = [
        create_price(date(2026, 1, 10), 15000000, True)
    ]

    assert get_entry_price(prices) == 15000000
    assert get_latest_price(prices) == 15000000


def test_missing_entry_flag():
    prices = [
        create_price(date(2026, 1, 10), 15000000),
        create_price(date(2026, 1, 15), 16500000)
    ]

    assert get_entry_price(prices) is None

def create_db_position(db, category, quantity_scaled):
    instrument = Instrument(
        category=category,
        name="Example Instrument"
    )

    position = Position(
        instrument=instrument,
        quantity_scaled=quantity_scaled
    )

    db.add(position)
    commit_transaction(db)

    return position


def add_db_price(db, position, price_date, price_scaled, is_entry):
    entry = PriceEntry(
        position=position,
        price_date=price_date,
        price_scaled=price_scaled,
        source="MANUAL",
        is_entry=is_entry
    )

    db.add(entry)
    commit_transaction(db)

def test_db_stock_profit(test_engine):
    with Session(test_engine) as db:
        position = create_db_position(db, "STOCK", 10000)

        add_db_price(
            db, position, date(2026, 1, 1), 1000000, True
        )

        add_db_price(
            db, position, date(2026, 1, 2), 1500000, False
        )

        result = calculate_position_summary(position)

        assert result["invested_value"] == Decimal("1000")
        assert result["current_value"] == Decimal("1500")
        assert result["profit_loss"] == Decimal("500")
        assert result["return_percentage"] == Decimal("50")

def test_db_stock_loss(test_engine):
    with Session(test_engine) as db:
        position = create_db_position(db, "STOCK", 10000)

        add_db_price(
            db, position, date(2026, 1, 1), 1000000, True
        )

        add_db_price(
            db, position, date(2026, 1, 2), 800000, False
        )

        result = calculate_position_summary(position)

        assert result["profit_loss"] == Decimal("-200")
        assert result["return_percentage"] == Decimal("-20")

def test_db_position_without_prices(test_engine):
    with Session(test_engine) as db:
        position = create_db_position(db, "STOCK", 10000)

        result = calculate_position_summary(position)

        assert result is None

def test_db_mutual_fund_performance(test_engine):
    with Session(test_engine) as db:
        position = create_db_position(db, "MF", 1500)

        add_db_price(
            db, position, date(2026, 1, 1), 1000000, True
        )

        add_db_price(
            db, position, date(2026, 1, 2), 1200000, False
        )

        result = calculate_position_summary(position)

        assert result["quantity"] == Decimal("1.5")
        assert result["invested_value"] == Decimal("150")
        assert result["current_value"] == Decimal("180")
        assert result["profit_loss"] == Decimal("30")
        assert result["return_percentage"] == Decimal("20")

def test_db_single_entry_price(test_engine):
    with Session(test_engine) as db:
        position = create_db_position(db, "STOCK", 10000)

        add_db_price(
            db, position, date(2026, 1, 1), 1000000, True
        )

        result = calculate_position_summary(position)

        assert result["invested_value"] == Decimal("1000")
        assert result["current_value"] == Decimal("1000")
        assert result["profit_loss"] == Decimal("0")
        assert result["return_percentage"] == Decimal("0")


def test_db_unordered_prices(test_engine):
    with Session(test_engine) as db:
        position = create_db_position(db, "STOCK", 10000)

        add_db_price(
            db, position, date(2026, 1, 1), 1000000, True
        )

        add_db_price(
            db, position, date(2026, 1, 15), 1500000, False
        )

        add_db_price(
            db, position, date(2026, 1, 10), 1200000, False
        )

        result = calculate_position_summary(position)

        assert result["latest_price"] == Decimal("150")
        assert result["profit_loss"] == Decimal("500")
        assert result["return_percentage"] == Decimal("50")


def test_db_price_before_entry_date(test_engine):
    with Session(test_engine) as db:
        position = create_db_position(db, "STOCK", 10000)

        add_db_price(
            db, position, date(2026, 1, 10), 1000000, True
        )

        add_db_price(
            db, position, date(2026, 1, 5), 800000, False
        )

        result = calculate_position_summary(position)

        assert result["entry_price"] == Decimal("100")
        assert result["latest_price"] == Decimal("100")
        assert result["profit_loss"] == Decimal("0")


def test_db_independent_positions(test_engine):
    with Session(test_engine) as db:
        position1 = create_db_position(db, "STOCK", 10000)
        position2 = create_db_position(db, "STOCK", 5000)

        add_db_price(
            db, position1, date(2026, 1, 1), 1000000, True
        )

        add_db_price(
            db, position1, date(2026, 1, 2), 1500000, False
        )

        add_db_price(
            db, position2, date(2026, 1, 1), 2000000, True
        )

        add_db_price(
            db, position2, date(2026, 1, 2), 1500000, False
        )

        result1 = calculate_position_summary(position1)
        result2 = calculate_position_summary(position2)

        assert result1["profit_loss"] == Decimal("500")
        assert result2["profit_loss"] == Decimal("-250")

def test_futures_profit():
    result = calculate_fno_performance(
        2, 50, 250000000, 252000000, "FUT"
    )

    assert result["quantity"] == Decimal("100")
    assert result["entry_contract_value"] == Decimal("2500000")
    assert result["current_contract_value"] == Decimal("2520000")
    assert result["profit_loss"] == Decimal("20000")
    assert result["invested_value"] is None
    assert result["return_percentage"] is None


def test_futures_loss():
    result = calculate_fno_performance(
        2, 50, 250000000, 248000000, "FUT"
    )

    assert result["profit_loss"] == Decimal("-20000")
    assert result["return_percentage"] is None


def test_call_option_profit():
    result = calculate_fno_performance(
        2, 50, 1000000, 1500000, "CE"
    )

    assert result["invested_value"] == Decimal("10000")
    assert result["current_value"] == Decimal("15000")
    assert result["profit_loss"] == Decimal("5000")
    assert result["return_percentage"] == Decimal("50")


def test_put_option_loss():
    result = calculate_fno_performance(
        2, 50, 1000000, 800000, "PE"
    )

    assert result["invested_value"] == Decimal("10000")
    assert result["current_value"] == Decimal("8000")
    assert result["profit_loss"] == Decimal("-2000")
    assert result["return_percentage"] == Decimal("-20")


@pytest.mark.parametrize("contract_type", ["FUT", "CE", "PE"])
def test_fno_break_even(contract_type):
    result = calculate_fno_performance(
        2, 50, 1000000, 1000000, contract_type
    )

    assert result["profit_loss"] == Decimal("0")


@pytest.mark.parametrize("contract_type", ["STOCK", "MF", "INVALID"])
def test_invalid_fno_contract_type(contract_type):
    with pytest.raises(ValueError):
        calculate_fno_performance(
            2, 50, 1000000, 1500000, contract_type
        )

def create_db_fno_position(db, contract_type):
    instrument = Instrument(
        category="FNO",
        name="NIFTY",
        underlying="NIFTY",
        contract_type=contract_type,
        expiry_date=date(2030, 12, 26),
        lot_size=50,
        strike_scaled=(
            250000000
            if contract_type in ("CE", "PE")
            else None
        )
    )

    position = Position(
        instrument=instrument,
        lots=2,
        quantity_scaled=None
    )

    db.add(position)
    commit_transaction(db)

    return position

def test_db_futures_performance(test_engine):
    with Session(test_engine) as db:
        position = create_db_fno_position(db, "FUT")

        add_db_price(
            db, position, date(2026, 1, 1), 250000000, True
        )

        add_db_price(
            db, position, date(2026, 1, 2), 252000000, False
        )

        result = calculate_position_summary(position)

        assert result["quantity"] == Decimal("100")
        assert result["profit_loss"] == Decimal("20000")
        assert result["invested_value"] is None
        assert result["return_percentage"] is None

@pytest.mark.parametrize("contract_type", ["CE", "PE"])
def test_db_option_performance(test_engine, contract_type):
    with Session(test_engine) as db:
        position = create_db_fno_position(db, contract_type)

        add_db_price(
            db, position, date(2026, 1, 1), 1000000, True
        )

        add_db_price(
            db, position, date(2026, 1, 2), 1500000, False
        )

        result = calculate_position_summary(position)

        assert result["quantity"] == Decimal("100")
        assert result["invested_value"] == Decimal("10000")
        assert result["current_value"] == Decimal("15000")
        assert result["profit_loss"] == Decimal("5000")
        assert result["return_percentage"] == Decimal("50")

@pytest.mark.parametrize("contract_type", ["FUT", "CE", "PE"])
def test_db_fno_without_prices(test_engine, contract_type):
    with Session(test_engine) as db:
        position = create_db_fno_position(db, contract_type)

        result = calculate_position_summary(position)

        assert result is None

@pytest.mark.parametrize(
    "current_date, expected",
    [
        (date(2026, 6, 23), False),
        (date(2026, 6, 24), False),
        (date(2026, 6, 25), False),
        (date(2026, 6, 26), True),
        (date(2026, 6, 30), True)
    ]
)
def test_fno_expiry_status(current_date, expected):
    instrument = SimpleNamespace(
        category="FNO",
        expiry_date=date(2026, 6, 25)
    )

    result = is_instrument_expired(
        instrument,
        current_date
    )

    assert result is expected


@pytest.mark.parametrize("category", ["STOCK", "MF"])
def test_non_fno_never_expires(category):
    instrument = SimpleNamespace(
        category=category,
        expiry_date=None
    )

    result = is_instrument_expired(
        instrument,
        date(2035, 1, 1)
    )

    assert result is False


def test_fno_missing_expiry():
    instrument = SimpleNamespace(
        category="FNO",
        expiry_date=None
    )

    with pytest.raises(ValueError):
        is_instrument_expired(instrument)
