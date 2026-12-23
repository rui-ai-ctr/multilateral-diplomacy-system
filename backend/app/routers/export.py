from urllib.parse import quote

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.routers.conferences import conference_logs, load_conference_tree
from app.services.docx_briefing import build_conference_briefing_docx

router = APIRouter(prefix="/api/export", tags=["简报导出"], dependencies=[Depends(get_current_user)])


@router.get("/briefing/{conference_id}")
def export_conference_briefing(conference_id: int, db: Session = Depends(get_db)):
    conference = load_conference_tree(db, conference_id)
    buffer = build_conference_briefing_docx(conference, conference_logs(db, conference, 10))
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(f'外交简报_{conference.code}.docx')}"},
    )
