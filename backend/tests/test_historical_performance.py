
import pytest

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.services.historical_performance import calculate_price_history


def quote(day, price, entry=False):
    return SimpleNamespace(
        price_date=date(2026, 5, day),
        price_scaled=int(Decimal(price) * 10000),
        is_entry=entry,
    )


def test_empty_history():
    result = calculate_price_history([])

    assert result["rows"] == []
    assert result["highest_price"] is None
    assert result["worst_change_pct"] is None
    assert result["max_drawdown_pct"] is None


def test_entry_only():
    result = calculate_price_history([
        quote(10, "100.1234", True)
    ])

    row = result["rows"][0]

    assert row["price"] == Decimal("100.1234")
    assert row["change_pct"] is None
    assert row["from_high_pct"] == 0
    assert result["worst_change_pct"] is None
    assert result["max_drawdown_pct"] is None


def test_background_and_out_of_order_prices():
    result = calculate_price_history([
        quote(10, 100, True),
        quote(15, 90),
        quote(8, 500),
        quote(12, 120),
    ])

    rows = result["rows"]

    assert [r["classification"] for r in rows] == [
        "BACKGROUND",
        "ENTRY",
        "COUNTED",
        "COUNTED"
    ]

    assert [r["change_pct"] for r in rows] == [
        None, None, 20, -25
    ]

    assert [r["running_high"] for r in rows] == [
        None, 100, 120, 120
    ]

    assert rows[0]["from_high_pct"] is None
    assert result["highest_price"] == 120
    assert result["worst_change_pct"] == -25
    assert result["max_drawdown_pct"] == -25


def test_decline_and_recovery():
    result = calculate_price_history([
        quote(1, 100, True),
        quote(2, 90),
        quote(3, 81),
        quote(4, 110),
    ])

    assert result["worst_change_pct"] == -10
    assert result["max_drawdown_pct"] == -19
    assert result["rows"][-1]["from_high_pct"] == 0
    assert result["highest_price"] == 110


def test_rising_prices():
    result = calculate_price_history([
        quote(1, 100, True),
        quote(2, 120),
        quote(3, 132),
    ])

    assert result["worst_change_pct"] == 10
    assert result["max_drawdown_pct"] == 0

@pytest.mark.parametrize(
    "invalid_price",
    [0, -1, -100]
)
def test_invalid_historical_price(invalid_price):
    prices = [
        quote(1, 100, True),
        quote(2, invalid_price)
    ]

    with pytest.raises(
        ValueError,
        match="Price must be positive"
    ):
        calculate_price_history(prices)


def test_missing_entry_price():
    prices = [
        quote(1, 100),
        quote(2, 120)
    ]

    with pytest.raises(
        ValueError,
        match="Expected exactly one entry price"
    ):
        calculate_price_history(prices)


def test_multiple_entry_prices():
    prices = [
        quote(1, 100, True),
        quote(2, 120, True)
    ]

    with pytest.raises(
        ValueError,
        match="Expected exactly one entry price"
    ):
        calculate_price_history(prices)


def test_constant_prices():
    result = calculate_price_history([
        quote(1, 100, True),
        quote(2, 100),
        quote(3, 100),
        quote(4, 100)
    ])

    assert result["highest_price"] == 100
    assert result["worst_change_pct"] == 0
    assert result["max_drawdown_pct"] == 0


def test_continuous_decline():
    result = calculate_price_history([
        quote(1, 100, True),
        quote(2, 80),
        quote(3, 60),
        quote(4, 30)
    ])

    assert result["highest_price"] == 100
    assert result["worst_change_pct"] == -50
    assert result["max_drawdown_pct"] == -70


def test_historical_price_precision():
    result = calculate_price_history([
        quote(1, "1.0000", True),
        quote(2, "1.0001")
    ])

    assert result["highest_price"] == Decimal("1.0001")

    assert result["rows"][1]["change_pct"] == Decimal(
        "0.01"
    )

    assert result["max_drawdown_pct"] == 0


def test_multiple_background_prices():
    result = calculate_price_history([
        quote(1, 1000),
        quote(2, 2000),
        quote(3, 3000),
        quote(4, 100, True),
        quote(5, 120)
    ])

    rows = result["rows"]

    assert rows[0]["classification"] == "BACKGROUND"
    assert rows[1]["classification"] == "BACKGROUND"
    assert rows[2]["classification"] == "BACKGROUND"
    assert rows[3]["classification"] == "ENTRY"
    assert rows[4]["classification"] == "COUNTED"

    assert result["highest_price"] == 120
    assert result["worst_change_pct"] == 20
    assert result["max_drawdown_pct"] == 0


def test_historical_price_correction():
    prices = [
        quote(1, 100, True),
        quote(2, 200),
        quote(3, 100)
    ]

    before = calculate_price_history(prices)

    assert before["highest_price"] == 200
    assert before["max_drawdown_pct"] == -50

    prices[1].price_scaled = 800000

    after = calculate_price_history(prices)

    assert after["highest_price"] == 100
    assert after["max_drawdown_pct"] == -20
    assert after["worst_change_pct"] == -20
