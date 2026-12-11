from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Holding, Transaction, User
from ..services.insights import ai_summary, build_insights
from ..services.portfolio import portfolio_summary

router = APIRouter(prefix="/api/insights", tags=["insights"])


@router.get("")
def get_insights(months: int = Query(default=6, ge=1, le=24), ai: bool = False,
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    txs = list(db.scalars(select(Transaction).where(Transaction.user_id == user.id)))
    holdings = list(db.scalars(select(Holding).where(Holding.user_id == user.id)))
    data = build_insights(txs, months)
    data["portfolio"] = portfolio_summary(holdings)
    data["ai_summary"] = ai_summary(data, data["portfolio"]) if ai else None
    return data
