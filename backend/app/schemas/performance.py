from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class PerformanceRead(BaseModel):
    quantity: Decimal

    entry_price: Decimal
    latest_price: Decimal

    invested_value: Decimal | None
    current_value: Decimal | None

    profit_loss: Decimal
    return_percentage: Decimal | None

    lots: int | None = None
    lot_size: int | None = None

    contract_type: Literal["FUT", "CE", "PE"] | None = None

    entry_contract_value: Decimal | None = None
    current_contract_value: Decimal | None = None