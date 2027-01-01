from decimal import Decimal

from pydantic import BaseModel, Field


class PortfolioSummaryRead(BaseModel):
    total_positions: int = Field(ge=0)
    profitable_positions: int = Field(ge=0)
    loss_positions: int = Field(ge=0)
    break_even_positions: int = Field(ge=0)
    unpriced_positions: int = Field(ge=0)
    futures_positions: int = Field(ge=0)

    total_invested: Decimal = Field(ge=0)
    total_current: Decimal = Field(ge=0)

    investment_profit_loss: Decimal
    futures_profit_loss: Decimal
    total_profit_loss: Decimal

    return_percentage: Decimal | None