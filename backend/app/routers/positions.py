
from datetime import datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.instrument import Instrument
from app.models.position import Position
from app.models.price_entry import PriceEntry

from app.schemas.position import PositionCreate
from app.schemas.price_entry import PriceEntryCreate, PriceEntryUpdate


router = APIRouter()

INDIA_TZ = ZoneInfo("Asia/Kolkata")


def today_in_india():
    return datetime.now(INDIA_TZ).date()


def parse_decimal(value, field_name):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid {field_name}"
        )

    if not number.is_finite():
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} must be a finite number"
        )

    return number


def convert_quantity(value, category):
    number = parse_decimal(value, "quantity")

    if number <= 0:
        raise HTTPException(
            status_code=422,
            detail="Quantity must be greater than zero"
        )

    if category == "STOCK":
        if number != number.to_integral_value():
            raise HTTPException(
                status_code=422,
                detail="Stock shares must be whole numbers"
            )

    if category == "MF":
        try:
            has_excess_decimals = (
                number != number.quantize(Decimal("0.001"))
            )
        except InvalidOperation:
            has_excess_decimals = True

        if has_excess_decimals:
            raise HTTPException(
                status_code=422,
                detail="Mutual fund units allow maximum 3 decimals"
            )

    return int(number * 1000)


def convert_lots(value):
    number = parse_decimal(value, "lots")

    if number <= 0 or number != number.to_integral_value():
        raise HTTPException(
            status_code=422,
            detail="Lots must be positive whole numbers"
        )

    return int(number)


def convert_price(value):
    number = parse_decimal(value, "price")

    if number <= 0:
        raise HTTPException(
            status_code=422,
            detail="Price must be greater than zero"
        )

    try:
        has_excess_decimals = (
            number != number.quantize(Decimal("0.0001"))
        )
    except InvalidOperation:
        has_excess_decimals = True

    if has_excess_decimals:
        raise HTTPException(
            status_code=422,
            detail="Prices allow maximum 4 decimal places"
        )

    return int(number * 10000)


def validate_price_date(price_date, instrument):
    if price_date > today_in_india():
        raise HTTPException(
            status_code=422,
            detail="Future price dates are not allowed"
        )

    if (
        instrument.category == "FNO"
        and instrument.expiry_date is not None
        and price_date > instrument.expiry_date
    ):
        raise HTTPException(
            status_code=422,
            detail="Price date cannot be later than contract expiry"
        )


def get_position_or_404(position_id, db):
    position = db.query(Position).filter(
        Position.id == position_id
    ).first()

    if position is None:
        raise HTTPException(
            status_code=404,
            detail="Position not found"
        )

    return position


# --------------------------------------------------
# LIST POSITIONS
# --------------------------------------------------

@router.get("/")
def list_positions(db: Session = Depends(get_db)):
    return db.query(Position).order_by(Position.id).all()


# --------------------------------------------------
# CREATE POSITION
# --------------------------------------------------

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_position(
    data: PositionCreate,
    db: Session = Depends(get_db)
):
    instrument = db.query(Instrument).filter(
        Instrument.id == data.instrument_id
    ).first()

    if instrument is None:
        raise HTTPException(
            status_code=404,
            detail="Instrument not found"
        )

    if instrument.category in ("STOCK", "MF"):

        if data.quantity is None or data.lots is not None:
            raise HTTPException(
                status_code=422,
                detail="STOCK and MF positions require quantity only"
            )

        quantity_scaled = convert_quantity(
            data.quantity,
            instrument.category
        )

        lots = None

    elif instrument.category == "FNO":

        if data.lots is None or data.quantity is not None:
            raise HTTPException(
                status_code=422,
                detail="FNO positions require lots only"
            )

        lots = convert_lots(data.lots)
        quantity_scaled = None

    else:
        raise HTTPException(
            status_code=422,
            detail="Unsupported instrument category"
        )

    position = Position(
        instrument_id=instrument.id,
        quantity_scaled=quantity_scaled,
        lots=lots
    )

    db.add(position)
    db.commit()
    db.refresh(position)

    return position


# --------------------------------------------------
# GET POSITION AND PRICE HISTORY
# --------------------------------------------------

@router.get("/{position_id}")
def get_position(
    position_id: int,
    db: Session = Depends(get_db)
):
    position = get_position_or_404(position_id, db)

    prices = db.query(PriceEntry).filter(
        PriceEntry.position_id == position_id
    ).order_by(
        PriceEntry.price_date,
        PriceEntry.id
    ).all()

    return {
        "position": position,
        "price_history": prices
    }


# --------------------------------------------------
# DELETE POSITION
# --------------------------------------------------

@router.delete("/{position_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_position(
    position_id: int,
    db: Session = Depends(get_db)
):
    position = get_position_or_404(position_id, db)

    db.delete(position)
    db.commit()

    return None


# --------------------------------------------------
# ADD PRICE ENTRY
# --------------------------------------------------

@router.post(
    "/{position_id}/entries",
    status_code=status.HTTP_201_CREATED
)
def add_price_entry(
    position_id: int,
    data: PriceEntryCreate,
    db: Session = Depends(get_db)
):
    position = get_position_or_404(position_id, db)
    instrument = position.instrument

    validate_price_date(data.price_date, instrument)

    price_scaled = convert_price(data.price)

    existing_price = db.query(PriceEntry).filter(
        PriceEntry.position_id == position_id,
        PriceEntry.price_date == data.price_date
    ).first()

    if existing_price:
        raise HTTPException(
            status_code=409,
            detail="A price already exists for this date"
        )

    first_price = db.query(PriceEntry).filter(
        PriceEntry.position_id == position_id
    ).order_by(
        PriceEntry.id.asc()
    ).first()

    entry = PriceEntry(
        position_id=position_id,
        price_date=data.price_date,
        price_scaled=price_scaled,
        source="MANUAL",
        is_entry=(first_price is None)
    )

    db.add(entry)
    db.commit()
    db.refresh(entry)

    return entry


# --------------------------------------------------
# UPDATE PRICE ENTRY
# --------------------------------------------------

@router.patch("/{position_id}/entries/{entry_id}")
def update_price_entry(
    position_id: int,
    entry_id: int,
    data: PriceEntryUpdate,
    db: Session = Depends(get_db)
):
    position = get_position_or_404(position_id, db)

    entry = db.query(PriceEntry).filter(
        PriceEntry.id == entry_id,
        PriceEntry.position_id == position_id
    ).first()

    if entry is None:
        raise HTTPException(
            status_code=404,
            detail="Price entry not found"
        )

    new_date = (
        data.price_date
        if data.price_date is not None
        else entry.price_date
    )

    if entry.is_entry and new_date != entry.price_date:
        raise HTTPException(
            status_code=409,
            detail="The entry price date cannot be changed"
        )

    validate_price_date(new_date, position.instrument)

    if data.price is not None:
        entry.price_scaled = convert_price(data.price)

    if data.price_date is not None:
        duplicate = db.query(PriceEntry).filter(
            PriceEntry.position_id == position_id,
            PriceEntry.price_date == new_date,
            PriceEntry.id != entry_id
        ).first()

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="A price already exists for this date"
            )

        entry.price_date = new_date

    db.commit()
    db.refresh(entry)

    return entry


# --------------------------------------------------
# DELETE PRICE ENTRY
# --------------------------------------------------

@router.delete(
    "/{position_id}/entries/{entry_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_price_entry(
    position_id: int,
    entry_id: int,
    db: Session = Depends(get_db)
):
    get_position_or_404(position_id, db)

    entry = db.query(PriceEntry).filter(
        PriceEntry.id == entry_id,
        PriceEntry.position_id == position_id
    ).first()

    if entry is None:
        raise HTTPException(
            status_code=404,
            detail="Price entry not found"
        )

    if entry.is_entry:
        raise HTTPException(
            status_code=409,
            detail="The entry price cannot be deleted"
        )

    db.delete(entry)
    db.commit()

    return None
