from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class HistoricalPriceRead(BaseModel):
    price_date: date
    price: Decimal

    classification: Literal[
        "BACKGROUND",
        "ENTRY",
        "COUNTED"
    ]

    change_pct: Decimal | None
    running_high: Decimal | None
    from_high_pct: Decimal | None


class HistoricalPerformanceRead(BaseModel):
    rows: list[HistoricalPriceRead]

    highest_price: Decimal | None
    worst_change_pct: Decimal | None
    max_drawdown_pct: Decimal | None
