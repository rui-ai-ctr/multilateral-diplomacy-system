from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import Agenda, User
from app.schemas.diplomacy import AgendaCreate, AgendaOut

router = APIRouter(prefix="/api/agendas", tags=["核心议题"])


@router.get("", response_model=list[AgendaOut])
def list_agendas(
    conference_id: int | None = Query(default=None),
    domain: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Agenda)
    if conference_id:
        q = q.filter(Agenda.conference_id == conference_id)
    if domain:
        q = q.filter(Agenda.domain == domain)
    return q.order_by(Agenda.id.asc()).all()


@router.post("", response_model=AgendaOut, status_code=201)
def create_agenda(
    payload: AgendaCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "diplomat")),
):
    agenda = Agenda(**payload.model_dump())
    db.add(agenda)
    db.commit()
    db.refresh(agenda)
    return agenda
