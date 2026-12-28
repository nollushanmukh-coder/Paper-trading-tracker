from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PriceEntryCreate(BaseModel):
    price_date: date
    price: str = Field(min_length=1)


class PriceEntryUpdate(BaseModel):
    price_date: date | None = None
    price: str | None = None


class PriceEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: int
    price_date: date
    price_scaled: int
    source: str
    is_entry: bool
    created_at: datetime