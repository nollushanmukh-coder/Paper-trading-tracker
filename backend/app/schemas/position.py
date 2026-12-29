from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.performance import PerformanceRead
from app.schemas.price_entry import PriceEntryRead


class PositionCreate(BaseModel):
    instrument_id: int = Field(gt=0)
    quantity: str | int | None = None
    lots: str | int | None = None


class PositionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    instrument_id: int
    quantity_scaled: int | None
    lots: int | None
    created_at: datetime


class PositionDetailRead(BaseModel):
    position: PositionRead
    price_history: list[PriceEntryRead]
    performance: PerformanceRead | None
    is_expired: bool
