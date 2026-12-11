from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Holding, Transaction, User
from ..schemas import HoldingCreate, HoldingOut, HoldingUpdate
from ..services.portfolio import holding_metrics, portfolio_summary, recommendations

router = APIRouter(prefix="/api/investments", tags=["investments"])


def _out(h: Holding) -> HoldingOut:
    return HoldingOut.model_validate(h).model_copy(update=holding_metrics(h))


def _owned(db: Session, user: User, holding_id: int) -> Holding:
    h = db.get(Holding, holding_id)
    if not h or h.user_id != user.id:
        raise HTTPException(404, "Holding not found")
    return h


def _holdings(db: Session, user: User) -> list[Holding]:
    return list(db.scalars(select(Holding).where(Holding.user_id == user.id).order_by(Holding.id)))


@router.get("", response_model=list[HoldingOut])
def list_holdings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_out(h) for h in _holdings(db, user)]


@router.post("", response_model=HoldingOut, status_code=201)
def add_holding(body: HoldingCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    h = Holding(user_id=user.id, **body.model_dump())
    db.add(h)
    db.commit()
    db.refresh(h)
    return _out(h)


@router.patch("/{holding_id}", response_model=HoldingOut)
def update_holding(holding_id: int, body: HoldingUpdate, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    h = _owned(db, user, holding_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(h, key, value)
    db.commit()
    db.refresh(h)
    return _out(h)


@router.delete("/{holding_id}", status_code=204)
def delete_holding(holding_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, user, holding_id))
    db.commit()


@router.get("/summary")
def summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return portfolio_summary(_holdings(db, user))


@router.get("/recommendations")
def get_recommendations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    txs = list(db.scalars(select(Transaction).where(Transaction.user_id == user.id)))
    return recommendations(_holdings(db, user), txs, user.age, user.risk_profile)
