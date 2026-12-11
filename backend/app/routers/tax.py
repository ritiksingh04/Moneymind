from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import settings
from ..database import get_db
from ..models import TaxDocument, User
from ..schemas import Form16Data, TaxComputeRequest
from ..services.form16 import extract_form16
from ..services.itr import build_itr1_draft
from ..services.tax_calc import compare_regimes

router = APIRouter(prefix="/api/tax", tags=["tax"])
ALLOWED = (".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")


@router.post("/form16")
async def upload_form16(file: UploadFile = File(...), user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    name = file.filename or "form16"
    if not name.lower().endswith(ALLOWED):
        raise HTTPException(415, "Upload a PDF or an image (PNG/JPG/TIFF) of your Form 16")
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {settings.MAX_UPLOAD_MB} MB")
    try:
        result = extract_form16(content, name)
    except Exception as exc:
        raise HTTPException(422, f"Could not read this file: {exc}")

    doc = TaxDocument(user_id=user.id, filename=name, extraction_method=result.method, extracted=result.fields)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return {
        "id": doc.id,
        "method": result.method,
        "fields": Form16Data(**result.fields).model_dump(),
        "found": result.found,
        "missing": result.missing,
        "text_preview": result.text_preview,
    }


@router.get("/documents")
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    docs = db.scalars(select(TaxDocument).where(TaxDocument.user_id == user.id).order_by(TaxDocument.id.desc()))
    return [{"id": d.id, "filename": d.filename, "method": d.extraction_method,
             "created_at": d.created_at, "fields": Form16Data(**d.extracted).model_dump()} for d in docs]


@router.post("/compute")
def compute(body: TaxComputeRequest, user: User = Depends(get_current_user)):
    return compare_regimes(body, user.age)


@router.post("/itr-draft")
def itr_draft(body: TaxComputeRequest, regime: str | None = None, user: User = Depends(get_current_user)):
    if regime not in (None, "old", "new"):
        raise HTTPException(422, "regime must be 'old' or 'new'")
    return build_itr1_draft(body, regime, user.age, user.name)
