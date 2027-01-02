
from sqlalchemy import (
    Column,
    Integer,
    Date,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.base import Base


def _supports_partial_entry_index(ddl, target, bind, **kw) -> bool:
    return bind is not None and bind.dialect.name in ("sqlite", "postgresql")


class PriceEntry(Base):
    __tablename__ = "price_entry"

    __table_args__ = (
        UniqueConstraint(
            "position_id",
            "price_date",
            name="uq_price_entry_position_date"
        ),
        Index(
            "uq_price_entry_one_entry_per_position",
            "position_id",
            unique=True,
            sqlite_where=text("is_entry = 1"),
            postgresql_where=text("is_entry IS TRUE"),
        ).ddl_if(callable_=_supports_partial_entry_index),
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
