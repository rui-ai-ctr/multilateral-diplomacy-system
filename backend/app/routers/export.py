from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import AuditLog, Conference, User
from app.services.docx_briefing import build_conference_briefing_docx

router = APIRouter(prefix="/api/export", tags=["外交简报导出"])


@router.get("/briefing/{conference_id}")
def export_conference_briefing(
    conference_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    conf = (
        db.query(Conference)
        .options(
            joinedload(Conference.mechanism),
            joinedload(Conference.host_country),
            joinedload(Conference.agendas),
            joinedload(Conference.outcome_docs),
            joinedload(Conference.action_items),
        )
        .filter(Conference.id == conference_id)
        .first()
    )
    if not conf:
        raise HTTPException(status_code=404, detail="会议不存在。")

    action_ids = [a.id for a in conf.action_items]
    logs = (
        db.query(AuditLog)
        .filter(
            ((AuditLog.entity_type == "conference") & (AuditLog.entity_id == conf.id))
            | ((AuditLog.entity_type == "action_item") & (AuditLog.entity_id.in_(action_ids or [-1])))
        )
        .order_by(AuditLog.created_at.desc())
        .limit(15)
        .all()
    )

    buf = build_conference_briefing_docx(conf, logs)
    filename = quote(f"外交简报_{conf.code}.docx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
