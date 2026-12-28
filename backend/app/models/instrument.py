from sqlalchemy import Column, Integer, String, Date
from sqlalchemy.orm import relationship

from app.database.base import Base


class Instrument(Base):
    __tablename__ = "instrument"

    id = Column(Integer, primary_key=True, index=True)

    category = Column(String, nullable=False)

    name = Column(String, nullable=False)

    underlying = Column(String, nullable=True)

    contract_type = Column(String, nullable=True)

    strike_scaled = Column(Integer, nullable=True)

    expiry_date = Column(Date, nullable=True)

    lot_size = Column(Integer, nullable=True)

    positions = relationship(
        "Position",
        back_populates="instrument",
        passive_deletes="all"
    )