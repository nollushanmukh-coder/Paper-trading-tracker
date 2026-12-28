from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.instrument import Instrument
from app.schemas.instrument import InstrumentCreate, InstrumentUpdate

router = APIRouter()


def convert_strike(strike):
    if strike is None:
        return None

    try:
        value = Decimal(strike)
    except InvalidOperation:
        raise HTTPException(422, "Invalid strike price")

    if not value.is_finite() or value <= 0:
        raise HTTPException(422, "Strike price must be positive")

    if value != value.quantize(Decimal("0.0001")):
        raise HTTPException(422, "Maximum 4 decimal places allowed")

    return int(value * 10000)


@router.get("/")
def list_instruments(db: Session = Depends(get_db)):
    return db.query(Instrument).order_by(Instrument.id).all()


@router.post("/", status_code=201)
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
    db.commit()
    db.refresh(instrument)

    return instrument


@router.patch("/{instrument_id}")
def update_instrument(
    instrument_id: int,
    data: InstrumentUpdate,
    db: Session = Depends(get_db)
):
    instrument = db.query(Instrument).filter(
        Instrument.id == instrument_id
    ).first()

    if instrument is None:
        raise HTTPException(404, "Instrument not found")

    if instrument.positions:
        raise HTTPException(
            409,
            "Instrument cannot be edited while positions exist"
        )

    updates = data.model_dump(exclude_unset=True)

    current = {
        "category": instrument.category,
        "name": instrument.name,
        "underlying": instrument.underlying,
        "contract_type": instrument.contract_type,
        "strike": (
            str(Decimal(instrument.strike_scaled) / 10000)
            if instrument.strike_scaled is not None else None
        ),
        "expiry_date": instrument.expiry_date,
        "lot_size": instrument.lot_size
    }

    current.update(updates)

    try:
        validated = InstrumentCreate.model_validate(current)
    except Exception as exc:
        raise HTTPException(422, str(exc))

    instrument.category = validated.category
    instrument.name = validated.name.strip()
    instrument.underlying = validated.underlying
    instrument.contract_type = validated.contract_type
    instrument.strike_scaled = convert_strike(validated.strike)
    instrument.expiry_date = validated.expiry_date
    instrument.lot_size = validated.lot_size

    db.commit()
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
        raise HTTPException(404, "Instrument not found")

    if instrument.positions:
        raise HTTPException(
            409,
            "Delete all linked positions before deleting this instrument"
        )

    db.delete(instrument)
    db.commit()