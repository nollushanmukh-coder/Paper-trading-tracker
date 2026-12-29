import pytest

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.instrument import Instrument
from app.services.transactions import commit_transaction


def test_transaction_rollback(test_engine):
    with Session(test_engine) as db:

        invalid_instrument = Instrument(
            category="STOCK",
            name=None
        )

        db.add(invalid_instrument)

        with pytest.raises(IntegrityError):
            commit_transaction(db)

        assert db.query(Instrument).count() == 0

        valid_instrument = Instrument(
            category="STOCK",
            name="RELIANCE"
        )

        db.add(valid_instrument)

        commit_transaction(db)

        assert db.query(Instrument).count() == 1