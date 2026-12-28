from pydantic import BaseModel, ConfigDict, Field


class PositionCreate(BaseModel):
    instrument_id: int = Field(gt=0)

    # STOCK shares or MF units
    quantity: str | int | None = None

    # F&O lots
    lots: str | int | None = None


class PositionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    instrument_id: int
    quantity_scaled: int | None
    lots: int | None