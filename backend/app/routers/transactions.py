import csv
import io
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Transaction, User
from ..schemas import (CATEGORIES, INCOME_CATEGORIES, CategorizeRequest, CategorizeResult,
                       TransactionCreate, TransactionOut, TransactionUpdate)
from ..services.categorizer import categorize, normalize

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


def _memory(db: Session, user: User) -> dict[str, str]:
    """Descriptions the user categorised by hand -> their chosen category."""
    rows = db.execute(
        select(Transaction.description, Transaction.category)
        .where(Transaction.user_id == user.id, Transaction.category_source == "user",
               Transaction.kind == "expense")
        .order_by(Transaction.id)
    ).all()
    return {normalize(d): c for d, c in rows if normalize(d)}


def _valid_category(kind: str, category: str) -> str:
    allowed = CATEGORIES if kind == "expense" else INCOME_CATEGORIES
    if category not in allowed:
        raise HTTPException(422, f"Unknown category '{category}'. Use one of: {', '.join(allowed)}")
    return category


def _new_transaction(db: Session, user: User, body: TransactionCreate, memory: dict[str, str]) -> Transaction:
    t = Transaction(user_id=user.id, kind=body.kind, description=body.description.strip(),
                    amount=round(body.amount, 2), date=body.date)
    if body.category:
        t.category = _valid_category(body.kind, body.category)
        t.category_source, t.category_confidence = "user", 1.0
    elif body.kind == "income":
        t.category, t.category_source, t.category_confidence = "Salary" if "salary" in body.description.lower() else "Other Income", "ai", None
    else:
        p = categorize(body.description, body.amount, memory)
        t.category, t.category_source, t.category_confidence = p.category, p.source, p.confidence
    return t


@router.get("/categories")
def categories():
    return {"expense": CATEGORIES, "income": INCOME_CATEGORIES}


@router.post("/categorize", response_model=CategorizeResult)
def preview_category(body: CategorizeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = categorize(body.description, body.amount, _memory(db, user))
    return CategorizeResult(category=p.category, confidence=p.confidence, source=p.source, alternatives=p.alternatives)


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    kind: str | None = None,
    category: str | None = None,
    start: date | None = None,
    end: date | None = None,
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=200, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Transaction).where(Transaction.user_id == user.id)
    if kind:
        stmt = stmt.where(Transaction.kind == kind)
    if category:
        stmt = stmt.where(Transaction.category == category)
    if start:
        stmt = stmt.where(Transaction.date >= start)
    if end:
        stmt = stmt.where(Transaction.date <= end)
    if q:
        stmt = stmt.where(Transaction.description.ilike(f"%{q}%"))
    stmt = stmt.order_by(Transaction.date.desc(), Transaction.id.desc()).limit(limit)
    return db.scalars(stmt).all()


@router.post("", response_model=TransactionOut, status_code=201)
def create_transaction(body: TransactionCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    t = _new_transaction(db, user, body, _memory(db, user))
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


def _owned(db: Session, user: User, tx_id: int) -> Transaction:
    t = db.get(Transaction, tx_id)
    if not t or t.user_id != user.id:
        raise HTTPException(404, "Transaction not found")
    return t


@router.patch("/{tx_id}", response_model=TransactionOut)
def update_transaction(tx_id: int, body: TransactionUpdate, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    t = _owned(db, user, tx_id)
    data = body.model_dump(exclude_unset=True)
    if "category" in data and data["category"]:
        # a manual correction - remembered for similar future transactions
        t.category = _valid_category(t.kind, data.pop("category"))
        t.category_source, t.category_confidence = "user", 1.0
    data.pop("category", None)
    for key, value in data.items():
        setattr(t, key, value)
    db.commit()
    db.refresh(t)
    return t


@router.delete("/{tx_id}", status_code=204)
def delete_transaction(tx_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, user, tx_id))
    db.commit()


@router.post("/import")
async def import_csv(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Import a CSV with columns: date, description, amount[, type][, category].

    Negative amounts (or type=income/credit) are treated as income. Dates may be
    YYYY-MM-DD, DD-MM-YYYY or DD/MM/YYYY.
    """
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames:
        raise HTTPException(422, "The CSV file is empty")
    cols = {c.lower().strip(): c for c in reader.fieldnames}
    need = {"date", "description", "amount"}
    if not need <= cols.keys():
        raise HTTPException(422, f"CSV needs the columns: {', '.join(sorted(need))}")

    memory = _memory(db, user)
    created, errors = 0, []
    for i, row in enumerate(reader, start=2):
        try:
            d = _parse_date(row[cols["date"]])
            amount = float(row[cols["amount"]].replace(",", "").strip())
            kind_raw = (row.get(cols.get("type", ""), "") or "").lower()
            kind = "income" if amount < 0 or kind_raw in {"income", "credit", "cr"} else "expense"
            category = (row.get(cols.get("category", ""), "") or "").strip() or None
            if category and category not in (CATEGORIES if kind == "expense" else INCOME_CATEGORIES):
                category = None
            body = TransactionCreate(kind=kind, description=row[cols["description"]].strip() or "Unknown",
                                     amount=abs(amount), date=d, category=category)
            db.add(_new_transaction(db, user, body, memory))
            created += 1
        except Exception as exc:
            errors.append(f"Row {i}: {exc}")
    db.commit()
    return {"imported": created, "errors": errors[:20]}


def _parse_date(value: str) -> date:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date '{value}'")
