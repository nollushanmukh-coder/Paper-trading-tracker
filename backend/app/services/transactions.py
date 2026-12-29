from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


def commit_transaction(db: Session):
    try:
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise