from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import ActionItem, Conference, User
from app.schemas.diplomacy import ActionItemCreate, ActionItemOut, ActionProgressUpdate
from app.services.risk_engine import evaluate_action_state, update_action_progress

router = APIRouter(prefix="/api/actions", tags=["落实行动与进度追踪"])


@router.get("")
def list_actions(
    conference_id: int | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(ActionItem).options(
        joinedload(ActionItem.conference).joinedload(Conference.mechanism),
        joinedload(ActionItem.outcome_doc),
    )
    if conference_id:
        q = q.filter(ActionItem.conference_id == conference_id)
    if risk_level:
        q = q.filter(ActionItem.risk_level == risk_level)
    if status:
        q = q.filter(ActionItem.status == status)
    items = q.order_by(ActionItem.due_date.asc()).all()
    today = date.today()
    return [
        {
            "id": a.id,
            "code": a.code,
            "title": a.title,
            "lead_agency": a.lead_agency,
            "due_date": str(a.due_date),
            "days_remaining": (a.due_date - today).days,
            "progress_pct": a.progress_pct,
            "status": a.status,
            "risk_level": a.risk_level,
            "last_updated_by": a.last_updated_by,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None,
            "conference_id": a.conference_id,
            "conference_title": a.conference.title if a.conference else "",
            "mechanism_code": a.conference.mechanism.code if a.conference and a.conference.mechanism else "",
            "outcome_doc_title": a.outcome_doc.title if a.outcome_doc else "",
        }
        for a in items
    ]


@router.post("", response_model=ActionItemOut, status_code=201)
def create_action(
    payload: ActionItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "diplomat")),
):
    pct, st, risk = evaluate_action_state(payload.progress_pct, payload.due_date)
    item = ActionItem(
        **payload.model_dump(exclude={"progress_pct"}),
        progress_pct=pct,
        status=st,
        risk_level=risk,
        last_updated_by=current_user.username,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{action_id}/progress", response_model=ActionItemOut)
def patch_action_progress(
    action_id: int,
    payload: ActionProgressUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "diplomat")),
):
    action = db.query(ActionItem).filter(ActionItem.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="落实行动项不存在。")
    return update_action_progress(db, action, payload.progress_pct, current_user.username, payload.note)
