from decimal import Decimal, localcontext

from datetime import date, datetime
from zoneinfo import ZoneInfo


def calculate_performance(
    quantity_scaled: int,
    entry_price_scaled: int,
    latest_price_scaled: int
):
    if quantity_scaled <= 0:
        raise ValueError("Quantity must be positive")

    if entry_price_scaled <= 0:
        raise ValueError("Entry price must be positive")

    if latest_price_scaled <= 0:
        raise ValueError("Latest price must be positive")

    with localcontext() as context:
        context.prec = 50

        quantity = Decimal(quantity_scaled) / 1000

        entry_price = Decimal(entry_price_scaled) / 10000

        latest_price = Decimal(latest_price_scaled) / 10000

        invested_value = quantity * entry_price

        current_value = quantity * latest_price

        profit_loss = current_value - invested_value

        return_percentage = (
            profit_loss / invested_value
        ) * 100

        return {
            "quantity": quantity,
            "entry_price": entry_price,
            "latest_price": latest_price,
            "invested_value": invested_value,
            "current_value": current_value,
            "profit_loss": profit_loss,
            "return_percentage": return_percentage
        }

def calculate_fno_quantity(lots: int, lot_size: int) -> int:
    if type(lots) is not int or lots <= 0:
        raise ValueError("Lots must be a positive integer")

    if type(lot_size) is not int or lot_size <= 0:
        raise ValueError("Lot size must be a positive integer")

    return lots * lot_size

def get_entry_price(prices):
    for price in prices:
        if price.is_entry:
            return price.price_scaled

    return None


def get_latest_price(prices):
    if not prices:
        return None

    latest = max(
        prices,
        key=lambda price: price.price_date
    )

    return latest.price_scaled

def calculate_position_summary(position):
    instrument = position.instrument
    category = instrument.category

    if category not in ("STOCK", "MF", "FNO"):
        raise ValueError("Unsupported instrument category")

    prices = position.prices

    entry_price = get_entry_price(prices)
    latest_price = get_latest_price(prices)

    if entry_price is None or latest_price is None:
        return None

    if category in ("STOCK", "MF"):
        return calculate_performance(
            quantity_scaled=position.quantity_scaled,
            entry_price_scaled=entry_price,
            latest_price_scaled=latest_price
        )

    if category == "FNO":
        return calculate_fno_performance(
            lots=position.lots,
            lot_size=instrument.lot_size,
            entry_price_scaled=entry_price,
            latest_price_scaled=latest_price,
            contract_type=instrument.contract_type
        )

def calculate_fno_performance(
    lots: int,
    lot_size: int,
    entry_price_scaled: int,
    latest_price_scaled: int,
    contract_type: str
):
    if contract_type not in ("FUT", "CE", "PE"):
        raise ValueError("Invalid contract type")

    quantity = calculate_fno_quantity(lots, lot_size)

    result = calculate_performance(
        quantity_scaled=quantity * 1000,
        entry_price_scaled=entry_price_scaled,
        latest_price_scaled=latest_price_scaled
    )

    result["lots"] = lots
    result["lot_size"] = lot_size
    result["contract_type"] = contract_type

    if contract_type == "FUT":
        result["entry_contract_value"] = result["invested_value"]
        result["current_contract_value"] = result["current_value"]

        result["invested_value"] = None
        result["current_value"] = None
        result["return_percentage"] = None

    return result

def is_instrument_expired(
    instrument,
    today: date | None = None
) -> bool:

    if instrument.category != "FNO":
        return False

    if instrument.expiry_date is None:
        raise ValueError("FNO instrument requires an expiry date")

    if today is None:
        today = datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date()

    return today > instrument.expiry_date
