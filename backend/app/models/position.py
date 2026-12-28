from sqlalchemy import Column, Integer, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.base import Base


class Position(Base):
    __tablename__ = "position"

    id = Column(Integer, primary_key=True, index=True)

    instrument_id = Column(
        Integer,
        ForeignKey("instrument.id"),
        nullable=False
    )

    quantity_scaled = Column(Integer, nullable=True)

    lots = Column(Integer, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    instrument = relationship(
        "Instrument",
        back_populates="positions"
    )

    prices = relationship(
        "PriceEntry",
        back_populates="position",
        cascade="all, delete-orphan",
        passive_deletes=True
    )