from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database.connection import get_db
from app.models.position import Position
from app.schemas.portfolio import PortfolioSummaryRead
from app.services.portfolio import calculate_portfolio_summary


router = APIRouter()


@router.get(
    "/summary",
    response_model=PortfolioSummaryRead
)
def get_portfolio_summary(
    db: Session = Depends(get_db)
):
    positions = (
        db.query(Position)
        .options(
            joinedload(Position.instrument),
            selectinload(Position.prices)
        )
        .order_by(Position.id)
        .all()
    )

    return calculate_portfolio_summary(positions)