from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import OutcomeDoc, User
from app.schemas.diplomacy import OutcomeDocCreate, OutcomeDocOut

router = APIRouter(prefix="/api/docs", tags=["成果文件"])


@router.get("", response_model=list[OutcomeDocOut])
def list_outcome_docs(
    conference_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(OutcomeDoc)
    if conference_id:
        q = q.filter(OutcomeDoc.conference_id == conference_id)
    return q.order_by(OutcomeDoc.adopted_date.desc()).all()


@router.post("", response_model=OutcomeDocOut, status_code=201)
def create_outcome_doc(
    payload: OutcomeDocCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "diplomat")),
):
    doc = OutcomeDoc(**payload.model_dump())
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc
