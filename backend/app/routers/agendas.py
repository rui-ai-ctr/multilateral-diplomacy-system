from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import Agenda, Conference, User
from app.schemas.diplomacy import AgendaCreate, AgendaOut, AgendaUpdate
from app.services.crud import get_or_404, log

router = APIRouter(prefix="/api/agendas", tags=["核心议题"])
editor = require_roles("admin", "diplomat")


@router.get("", response_model=list[AgendaOut], dependencies=[Depends(get_current_user)])
def list_agendas(conference_id: int | None = None, domain: str | None = None, db: Session = Depends(get_db)):
    query = select(Agenda).order_by(Agenda.id)
    if conference_id:
        query = query.where(Agenda.conference_id == conference_id)
    if domain:
        query = query.where(Agenda.domain == domain)
    return db.scalars(query).all()


@router.post("", response_model=AgendaOut, status_code=201)
def create_agenda(payload: AgendaCreate, db: Session = Depends(get_db), user: User = Depends(editor)):
    get_or_404(db, Conference, payload.conference_id, "会议")
    agenda = Agenda(**payload.model_dump())
    db.add(agenda)
    db.flush()
    log(db, user, "conference", agenda.conference_id, "CREATE_AGENDA", f"新增议题：{agenda.title}", new=agenda.code)
    db.commit()
    return agenda


@router.put("/{agenda_id}", response_model=AgendaOut)
def update_agenda(agenda_id: int, payload: AgendaUpdate, db: Session = Depends(get_db), user: User = Depends(editor)):
    agenda = get_or_404(db, Agenda, agenda_id, "议题")
    for key, value in payload.model_dump().items():
        setattr(agenda, key, value)
    log(db, user, "conference", agenda.conference_id, "UPDATE_AGENDA", f"修改议题：{agenda.title}", new=agenda.code)
    db.commit()
    return agenda


@router.delete("/{agenda_id}")
def delete_agenda(agenda_id: int, db: Session = Depends(get_db), user: User = Depends(editor)):
    """删除议题，其下成果文件与行动由外键级联删除。"""
    agenda = get_or_404(db, Agenda, agenda_id, "议题")
    log(db, user, "conference", agenda.conference_id, "DELETE_AGENDA", f"删除议题：{agenda.title}", old=agenda.code)
    db.delete(agenda)
    db.commit()
    return {"id": agenda_id}
