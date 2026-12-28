
from sqlalchemy import (
    Column,
    Integer,
    Date,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.base import Base


class PriceEntry(Base):
    __tablename__ = "price_entry"

    __table_args__ = (
        UniqueConstraint(
            "position_id",
            "price_date",
            name="uq_price_entry_position_date"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    position_id = Column(
        Integer,
        ForeignKey("position.id", ondelete="CASCADE"),
        nullable=False
    )

    price_date = Column(Date, nullable=False)

    price_scaled = Column(Integer, nullable=False)

    source = Column(String, nullable=False, default="MANUAL")

    is_entry = Column(Boolean, nullable=False, default=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    position = relationship(
        "Position",
        back_populates="prices"
    )
