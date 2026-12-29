from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.instrument import Instrument
from app.schemas.instrument import (
    InstrumentCreate,
    InstrumentUpdate,
    InstrumentRead
)
from app.services.numeric_limits import MAX_PRICE
from app.services.transactions import commit_transaction


router = APIRouter()


def convert_strike(strike):
    if strike is None:
        return None

    try:
        value = Decimal(strike)
    except InvalidOperation:
        raise HTTPException(
            status_code=422,
            detail="Invalid strike price"
        )

    if not value.is_finite() or value <= 0:
        raise HTTPException(
            status_code=422,
            detail="Strike price must be positive"
        )

    if value > MAX_PRICE:
        raise HTTPException(
            status_code=422,
            detail="Strike price exceeds the maximum supported value"
        )

    try:
        has_excess_decimals = (
            value != value.quantize(Decimal("0.0001"))
        )
    except InvalidOperation:
        has_excess_decimals = True

    if has_excess_decimals:
        raise HTTPException(
            status_code=422,
            detail="Maximum 4 decimal places allowed"
        )

    return int(value * 10000)

@router.get("/", response_model=list[InstrumentRead])
def list_instruments(db: Session = Depends(get_db)):
    return db.query(Instrument).order_by(Instrument.id).all()


@router.post(
    "/",
    status_code=201,
    response_model=InstrumentRead
)
def create_instrument(
    data: InstrumentCreate,
    db: Session = Depends(get_db)
):
    instrument = Instrument(
        category=data.category,
        name=data.name.strip(),
        underlying=data.underlying,
        contract_type=data.contract_type,
        strike_scaled=convert_strike(data.strike),
        expiry_date=data.expiry_date,
        lot_size=data.lot_size
    )

    db.add(instrument)
    commit_transaction(db)
    db.refresh(instrument)

    return instrument


@router.patch(
    "/{instrument_id}",
    response_model=InstrumentRead
)
def update_instrument(
    instrument_id: int,
    data: InstrumentUpdate,
    db: Session = Depends(get_db)
):
    instrument = db.query(Instrument).filter(
        Instrument.id == instrument_id
    ).first()

    if instrument is None:
        raise HTTPException(
            status_code=404,
            detail="Instrument not found"
        )

    if instrument.positions:
        raise HTTPException(
            status_code=409,
            detail="Instrument cannot be edited while positions exist"
        )

    updates = data.model_dump(exclude_unset=True)

    current = {
        "category": instrument.category,
        "name": instrument.name,
        "underlying": instrument.underlying,
        "contract_type": instrument.contract_type,
        "strike": (
            str(Decimal(instrument.strike_scaled) / 10000)
            if instrument.strike_scaled is not None
            else None
        ),
        "expiry_date": instrument.expiry_date,
        "lot_size": instrument.lot_size
    }

    current.update(updates)

    try:
        validated = InstrumentCreate.model_validate(current)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors()[0]["msg"]
        ) from exc

    instrument.category = validated.category
    instrument.name = validated.name.strip()
    instrument.underlying = validated.underlying
    instrument.contract_type = validated.contract_type
    instrument.strike_scaled = convert_strike(validated.strike)
    instrument.expiry_date = validated.expiry_date
    instrument.lot_size = validated.lot_size

    commit_transaction(db)
    db.refresh(instrument)

    return instrument


@router.delete("/{instrument_id}", status_code=204)
def delete_instrument(
    instrument_id: int,
    db: Session = Depends(get_db)
):
    instrument = db.query(Instrument).filter(
        Instrument.id == instrument_id
    ).first()

    if instrument is None:
        raise HTTPException(
            status_code=404,
            detail="Instrument not found"
        )

    if instrument.positions:
        raise HTTPException(
            status_code=409,
            detail="Delete all linked positions before deleting this instrument"
        )

    db.delete(instrument)
    commit_transaction(db)