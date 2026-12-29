from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator
)

from app.services.numeric_limits import SQLITE_MAX_INTEGER


class InstrumentBase(BaseModel):
    category: Literal["STOCK", "MF", "FNO"]

    name: str = Field(
        min_length=1,
        max_length=100
    )

    underlying: str | None = None

    contract_type: Literal["FUT", "CE", "PE"] | None = None

    strike: str | None = None

    expiry_date: date | None = None

    lot_size: int | None = Field(
        default=None,
        gt=0,
        le=SQLITE_MAX_INTEGER
    )

    @field_validator("name", "underlying", mode="before")
    @classmethod
    def strip_whitespace(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_instrument(self):

        if self.category != "FNO":
            if any([
                self.underlying,
                self.contract_type,
                self.strike,
                self.expiry_date,
                self.lot_size
            ]):
                raise ValueError(
                    "F&O fields are only allowed for FNO instruments"
                )

        if self.category == "FNO":

            if not all([
                self.underlying,
                self.contract_type,
                self.expiry_date,
                self.lot_size
            ]):
                raise ValueError(
                    "FNO requires underlying, contract type, "
                    "expiry date and lot size"
                )

            if self.contract_type in ("CE", "PE"):
                if self.strike is None:
                    raise ValueError(
                        "Options require a strike price"
                    )

            if self.contract_type == "FUT":
                if self.strike is not None:
                    raise ValueError(
                        "Futures cannot have a strike price"
                    )

        return self


class InstrumentCreate(InstrumentBase):
    pass


class InstrumentUpdate(BaseModel):

    category: Literal["STOCK", "MF", "FNO"] | None = None

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    underlying: str | None = None

    contract_type: Literal["FUT", "CE", "PE"] | None = None

    strike: str | None = None

    expiry_date: date | None = None

    lot_size: int | None = Field(
        default=None,
        gt=0,
        le=SQLITE_MAX_INTEGER
    )


class InstrumentRead(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    category: str
    name: str

    underlying: str | None = None

    contract_type: str | None = None

    strike_scaled: int | None = None

    expiry_date: date | None = None

    lot_size: int | None = None