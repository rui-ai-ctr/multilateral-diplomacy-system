from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import Agenda, OutcomeDoc, OutcomeInitiative, User
from app.schemas.diplomacy import OutcomeDocCreate, OutcomeDocOut, OutcomeDocUpdate
from app.services.crud import get_or_404, log

router = APIRouter(prefix="/api/docs", tags=["成果文件"])
editor = require_roles("admin", "diplomat")


def _sync_initiatives(doc: OutcomeDoc, initiative_ids: list[int] | None) -> None:
    """按提交结果增减关联。已有关联保留原来的关系类型。"""
    if initiative_ids is None:
        return
    keep = {link.initiative_id: link for link in doc.initiative_links if link.initiative_id in initiative_ids}
    doc.initiative_links = [keep.get(i) or OutcomeInitiative(initiative_id=i) for i in dict.fromkeys(initiative_ids)]


@router.get("", response_model=list[OutcomeDocOut], dependencies=[Depends(get_current_user)])
def list_outcome_docs(conference_id: int | None = None, db: Session = Depends(get_db)):
    query = select(OutcomeDoc).order_by(OutcomeDoc.adopted_date.desc())
    if conference_id:
        query = query.join(OutcomeDoc.agenda).where(Agenda.conference_id == conference_id)
    return db.scalars(query).all()


@router.post("", response_model=OutcomeDocOut, status_code=201)
def create_outcome_doc(payload: OutcomeDocCreate, db: Session = Depends(get_db), user: User = Depends(editor)):
    agenda = get_or_404(db, Agenda, payload.agenda_id, "议题")
    doc = OutcomeDoc(**payload.model_dump(exclude={"initiative_ids"}))
    _sync_initiatives(doc, payload.initiative_ids or [])
    db.add(doc)
    db.flush()
    log(db, user, "conference", agenda.conference_id, "CREATE_DOC", f"新增成果文件：{doc.title}", new=doc.doc_no)
    db.commit()
    return doc


@router.put("/{doc_id}", response_model=OutcomeDocOut)
def update_outcome_doc(doc_id: int, payload: OutcomeDocUpdate, db: Session = Depends(get_db), user: User = Depends(editor)):
    doc = get_or_404(db, OutcomeDoc, doc_id, "成果文件")
    for key, value in payload.model_dump(exclude={"initiative_ids"}).items():
        setattr(doc, key, value)
    _sync_initiatives(doc, payload.initiative_ids)
    log(db, user, "conference", doc.agenda.conference_id, "UPDATE_DOC", f"修改成果文件：{doc.title}", new=doc.doc_no)
    db.commit()
    return doc


@router.delete("/{doc_id}")
def delete_outcome_doc(doc_id: int, db: Session = Depends(get_db), user: User = Depends(editor)):
    doc = get_or_404(db, OutcomeDoc, doc_id, "成果文件")
    log(db, user, "conference", doc.agenda.conference_id, "DELETE_DOC", f"删除成果文件：{doc.title}", old=doc.doc_no)
    db.delete(doc)
    db.commit()
    return {"id": doc_id}
